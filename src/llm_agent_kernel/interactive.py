"""One owner-issued ACP prompt and its revocable host-tool authority."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
from collections.abc import AsyncIterator, Awaitable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, cast
from uuid import uuid4

from provider_runtime.agent_runtime.antigravity_acp import (
    AcpDisconnected,
    AcpError,
    AcpLaunch,
    AcpPermission,
    AcpSelection,
    open_or_resume,
)

type Object = dict[str, object]
type RpcId = str | int


@dataclass(frozen=True, slots=True)
class InteractiveRequest:
    turn_id: str
    session_id: str | None
    cwd: Path
    selection: AcpSelection
    content: tuple[Object, ...]
    instructions: str
    client_name: str
    client_version: str
    bridge_directory: Path
    relay_command: tuple[str, ...]
    tools: tuple[Object, ...]
    finish_schema: Object
    permission_seconds: float
    interrupt_seconds: float = 5
    bridge_gid: int | None = None
    preapprove_published_tools: bool = False


@dataclass(frozen=True, slots=True)
class InteractiveToolCall:
    turn_id: str
    bridge_id: str
    request_id: RpcId
    name: str
    arguments: Object
    argument_digest: str


@dataclass(frozen=True, slots=True)
class InteractivePermission:
    id: str
    action: str
    target: str | None
    options: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class InteractiveResult:
    status: Literal["completed", "failed", "cancelled", "unknown"]
    stop_reason: str | None = None
    value: object = None
    failure: str | None = None


class InteractiveApp(Protocol):
    async def arm(self, session_id: str) -> None:
        """Record possibly_sent and its binding before ACP receives the prompt."""
        ...

    async def require_current(self) -> None:
        """Raise if this owner and turn no longer hold their app grants."""
        ...

    async def call_tool(self, call: InteractiveToolCall) -> Object:
        """Dispatch through the app. Commit write intent and reply before returning."""
        ...

    async def validate_finish(self, arguments: Object) -> object:
        """Return the accepted value or raise FinishRejected with a public correction."""
        ...

    async def choose_permission(self, permission: InteractivePermission) -> str | None:
        """Publish this live request and wait for the owner. Clear it on exit."""
        ...

    async def observe(self, session_id: str, update: Object) -> None: ...


class InteractiveAppError(RuntimeError):
    """The app must recover any possibly-sent attempt after this callback defect."""


class FinishRejected(ValueError):
    """An app-authored correction safe to return to the agent on this turn."""


async def _app_call[T](operation: Awaitable[T]) -> T:
    try:
        return await operation
    except Exception as error:
        raise InteractiveAppError("interactive app callback failed") from error


class _Bridge:
    def __init__(self, request: InteractiveRequest, app: InteractiveApp) -> None:
        self.request = request
        self.app = app
        self.id = uuid4().hex[:24]
        self.server_name = f"app{self.id}" if request.preapprove_published_tools else "app"
        self.path = request.bridge_directory / self.id
        self.armed = False
        self.lost = asyncio.Event()
        self.app_error: InteractiveAppError | None = None
        self.effect: asyncio.Task[Object] | None = None
        self.clients: dict[asyncio.Task[None], asyncio.StreamWriter] = {}
        self.connected = False
        self.used_live = False
        self.calls: dict[RpcId, tuple[str, Object]] = {}
        self.receipt: str | None = None
        self.finish_id: RpcId | None = None
        self.invalid_finish = False
        self.candidate: object = None
        self.reply_written = False
        self.tools: dict[str, Object] = {}
        for tool in request.tools:
            name = tool.get("name")
            if not isinstance(name, str) or not name or name in self.tools or name == "finish":
                raise ValueError("tool names must be nonempty, unique and distinct from finish")
            self.tools[name] = tool
        self.tools["finish"] = {
            "name": "finish",
            "description": "Submit the final answer and its app evidence.",
            "inputSchema": request.finish_schema,
        }

    @asynccontextmanager
    async def listen(self) -> AsyncIterator[Object]:
        accepting = True

        def connect(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            if not accepting:
                writer.transport.abort()
                return
            task = asyncio.create_task(self.serve(reader, writer))
            self.clients[task] = writer
            task.add_done_callback(lambda done: self.clients.pop(done, None))

        server = await asyncio.start_unix_server(
            connect, self.path, limit=2 * 1024 * 1024, start_serving=False
        )
        try:
            if self.request.bridge_gid is not None:
                os.chown(self.path, -1, self.request.bridge_gid)
            self.path.chmod(0o600 if self.request.bridge_gid is None else 0o660)
            await server.start_serving()
            yield {
                "name": self.server_name,
                "command": self.request.relay_command[0],
                "args": [*self.request.relay_command[1:], str(self.path)],
                "env": [],
            }
        finally:
            accepting = False
            server.close()
            clients = dict(self.clients)
            for client, writer in clients.items():
                writer.transport.abort()
                client.cancel()
            await asyncio.gather(*clients, return_exceptions=True)
            await server.wait_closed()
            self.path.unlink(missing_ok=True)
            if self.effect is not None:
                # Revocation prevents new effects. The entered action must
                # still record its result or uncertainty in the app.
                await asyncio.gather(self.effect, return_exceptions=True)

    async def serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        if self.connected or self.used_live:
            writer.transport.abort()
            return
        self.connected = True
        in_flight = False
        queue: asyncio.Queue[Object] = asyncio.Queue(maxsize=16)

        async def receive() -> None:
            while line := await reader.readline():
                frame = json.loads(line)
                if not isinstance(frame, dict) or frame.get("jsonrpc") != "2.0":
                    raise ValueError("invalid MCP frame")
                queue.put_nowait(frame)

        async def reply() -> None:
            nonlocal in_flight
            while True:
                frame = await queue.get()
                ident = frame.get("id")
                if type(ident) not in (int, str):
                    continue
                in_flight = frame.get("method") == "tools/call"
                try:
                    result = await self.dispatch(frame, cast(RpcId, ident))
                except InteractiveAppError as error:
                    self.app_error = error
                    raise
                writer.write(json.dumps({"jsonrpc": "2.0", "id": ident, **result}).encode() + b"\n")
                if ident == self.finish_id and "result" in result and self.receipt is not None:
                    self.reply_written = True
                await writer.drain()
                in_flight = False

        tasks = (asyncio.create_task(receive()), asyncio.create_task(reply()))
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            if self.armed and (in_flight or any(t.exception() is not None for t in done)):
                self.armed = False
                self.lost.set()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            self.connected = False
            writer.transport.abort()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def dispatch(self, frame: Object, ident: RpcId) -> Object:
        method, params = frame.get("method"), frame.get("params", {})
        if not isinstance(params, dict):
            return _error(-32602, "invalid params")
        if method == "initialize":
            requested = params.get("protocolVersion")
            version = (
                requested
                if requested in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
                else "2025-11-25"
            )
            return {
                "result": {
                    "protocolVersion": version,
                    "capabilities": {"tools": {}},
                    "serverInfo": {
                        "name": self.request.client_name,
                        "version": self.request.client_version,
                    },
                }
            }
        if method == "ping":
            return {"result": {}}
        if method == "tools/list":
            return {"result": {"tools": list(self.tools.values())}}
        if method != "tools/call":
            return _error(-32601, "unknown MCP method")
        if not self.armed:
            return _error(-32000, "the app turn is no longer active")
        self.used_live = True
        await _app_call(self.app.require_current())
        if not self.armed:
            return _error(-32000, "the app turn is no longer active")
        name, args = params.get("name"), params.get("arguments", {})
        if not isinstance(name, str) or not isinstance(args, dict) or name not in self.tools:
            return {"result": _text("unknown tool or invalid arguments", error=True)}
        digest = hashlib.sha256(
            json.dumps([name, args], sort_keys=True, allow_nan=False).encode()
        ).hexdigest()
        prior = self.calls.get(ident)
        if prior is not None:
            return prior[1] if prior[0] == digest else _error(-32602, "conflicting tool replay")
        if self.receipt is not None:
            self.invalid_finish = True
            return {"result": _text("finish already submitted", error=True)}
        result: Object
        if name == "finish":
            try:
                self.candidate = await self.app.validate_finish(args)
            except FinishRejected as error:
                result = {"result": _text(str(error)[:512] or "invalid final answer", error=True)}
            except ValueError:
                result = {"result": _text("invalid final answer", error=True)}
            except Exception as error:
                raise InteractiveAppError("final-answer validation failed") from error
            else:
                self.finish_id = ident
                self.receipt = uuid4().hex
                result = {"result": _text(self.receipt)}
        else:
            call = InteractiveToolCall(self.request.turn_id, self.id, ident, name, args, digest)

            async def dispatch_live() -> Object:
                if not self.armed:
                    return _text("the app turn is no longer active", error=True)
                return await _app_call(self.app.call_tool(call))

            self.effect = asyncio.create_task(dispatch_live())
            result = {"result": await asyncio.shield(self.effect)}
            self.effect = None
        self.calls[ident] = (digest, result)
        return result


def _error(code: int, message: str) -> Object:
    return {"error": {"code": code, "message": message}}


def _text(value: str, *, error: bool = False) -> Object:
    return {"content": [{"type": "text", "text": value}], "isError": error}


async def run_interactive(
    launch: AcpLaunch,
    request: InteractiveRequest,
    app: InteractiveApp,
    stop: asyncio.Event,
) -> InteractiveResult:
    """Run one prompt. The app settles the result after process and tool revocation."""
    bridge = _Bridge(request, app)
    armed = False
    try:
        async with (
            bridge.listen() as server,
            open_or_resume(
                launch,
                session_id=request.session_id,
                cwd=request.cwd,
                selection=request.selection,
                mcp_servers=(server,),
                instructions=(
                    f"{request.instructions}\n\nSubmit your final answer with the app's finish tool. "
                    "After it succeeds, use no further tools and send its receipt verbatim as your entire reply."
                ),
                client_name=request.client_name,
                client_version=request.client_version,
            ) as session,
        ):
            if stop.is_set():
                return InteractiveResult("cancelled")
            await _app_call(app.arm(session.session_id))
            armed = True
            if stop.is_set():
                return InteractiveResult("cancelled")
            root = session.session_id
            announced = {root}
            preapproved = (
                {f"mcp_{bridge.server_name}_{name}" for name in bridge.tools}
                if request.preapprove_published_tools
                else set()
            )
            echo = ""
            lane = asyncio.Lock()
            budget = request.permission_seconds
            expired = asyncio.Event()

            def prompt_written() -> None:
                bridge.armed = not stop.is_set()

            async def update(session_id: str, frame: Object) -> None:
                nonlocal echo
                if session_id not in announced:
                    return
                kind, content = frame.get("sessionUpdate"), frame.get("content")
                if kind == "subagent_update" and isinstance(child := frame.get("sessionId"), str):
                    announced.add(child)
                if bridge.reply_written and kind == "agent_message_chunk":
                    if (
                        session_id == root
                        and isinstance(content, dict)
                        and content.get("type") == "text"
                        and isinstance(text := content.get("text"), str)
                    ):
                        # Longer text cannot be the receipt, and never needs buffering.
                        echo = (echo + text)[:33]
                    elif session_id == root:
                        bridge.invalid_finish = True
                    return
                await _app_call(app.observe(session_id, frame))

            async def permission(native: AcpPermission) -> str | None:
                nonlocal budget
                async with lane:
                    if (
                        stop.is_set()
                        or expired.is_set()
                        or not bridge.armed
                        or native.session_id not in announced
                    ):
                        return None
                    await _app_call(app.require_current())
                    if (
                        native.session_id == root
                        and native.pending_mcp_tool in preapproved
                        and not stop.is_set()
                        and not bridge.lost.is_set()
                        and bridge.armed
                        and bridge.receipt is None
                    ):
                        once = [item.id for item in native.options if item.kind == "allow_once"]
                        return once[0] if len(once) == 1 else None
                    options = tuple(
                        (item.id, item.label)
                        for item in native.options
                        if item.kind in ("allow_once", "reject_once")
                    )
                    if not options:
                        return None
                    title = native.tool_call.get("title")
                    locations = native.tool_call.get("locations", [])
                    target = None
                    if isinstance(locations, list):
                        paths = [
                            item["path"]
                            for item in locations
                            if isinstance(item, dict) and isinstance(item.get("path"), str)
                        ]
                        target = ", ".join(paths) or None
                    prompt = InteractivePermission(
                        uuid4().hex,
                        title if isinstance(title, str) else "tool request",
                        target,
                        options,
                    )
                    started = asyncio.get_running_loop().time()
                    try:
                        async with asyncio.timeout(max(0, budget)):
                            choice = await _app_call(app.choose_permission(prompt))
                        if stop.is_set() or bridge.lost.is_set() or choice is None:
                            return None
                        await _app_call(app.require_current())
                        if (
                            bridge.armed
                            and not stop.is_set()
                            and any(choice == opt for opt, _ in options)
                        ):
                            return choice
                        return None
                    except TimeoutError:
                        expired.set()
                        return None
                    finally:
                        budget -= asyncio.get_running_loop().time() - started

            prompt_task = asyncio.create_task(
                session.prompt(
                    request.content,
                    on_update=update,
                    on_permission=permission,
                    on_prompt_written=prompt_written,
                )
            )
            stopping = asyncio.create_task(stop.wait())
            lost = asyncio.create_task(bridge.lost.wait())
            permission_deadline = asyncio.create_task(expired.wait())
            waits = (prompt_task, stopping, lost, permission_deadline)
            try:
                await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
                if bridge.app_error is not None:
                    raise bridge.app_error
                if bridge.lost.is_set():
                    return InteractiveResult("unknown", failure="tool_connection_lost")
                if not prompt_task.done():
                    bridge.armed = False
                    try:
                        async with asyncio.timeout(request.interrupt_seconds):
                            await session.cancel()
                            reason = await asyncio.shield(prompt_task)
                    except TimeoutError:
                        return InteractiveResult("unknown", failure="cancel_unacknowledged")
                else:
                    reason = await prompt_task
            finally:
                bridge.armed = False
                for task in waits:
                    task.cancel()
                await asyncio.gather(*waits, return_exceptions=True)
            if reason == "cancelled":
                return InteractiveResult("cancelled", reason)
            if (
                reason == "end_turn"
                and echo
                and echo == bridge.receipt
                and not bridge.invalid_finish
            ):
                return InteractiveResult("completed", reason, bridge.candidate)
            return InteractiveResult(
                "failed", reason, failure="missing_final_answer" if reason == "end_turn" else reason
            )
    except (AcpDisconnected, TimeoutError, OSError):
        return InteractiveResult("unknown" if armed else "failed", failure="agent_connection_lost")
    except AcpError:
        return InteractiveResult("unknown" if armed else "failed", failure="agent_request_failed")
