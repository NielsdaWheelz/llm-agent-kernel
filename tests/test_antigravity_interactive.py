from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest
from provider_runtime.agent_runtime.antigravity_acp import AcpPermission, AcpPermissionOption

from llm_agent_kernel import interactive
from llm_agent_kernel.interactive import InteractiveRequest, run_interactive


@pytest.mark.parametrize(
    "case",
    [
        "ok",
        "child",
        "duplicate",
        "no_finish",
        "stale_tool",
        "lost",
        "mid_write",
        "permission",
        "expired",
        "lost_cancel",
    ],
)
async def test_turn_uses_private_mcp_and_publishes_only_its_root_finish(
    tmp_path, monkeypatch, case
):
    observations = []
    app_calls = []
    armed = False
    entered = asyncio.Event()
    release_tool = asyncio.Event()
    recorded = asyncio.Event()
    cancelled = asyncio.Event()
    permission_expired = asyncio.Event()

    async def arm(session_id):
        nonlocal armed
        assert session_id == "original-session"
        assert not armed
        armed = True

    async def require_current():
        assert armed

    async def call_tool(call):
        app_calls.append(call)
        if case == "mid_write":
            entered.set()
            await release_tool.wait()
        recorded.set()
        return {"content": [{"type": "text", "text": "draft-uuid"}]}

    async def validate_finish(arguments):
        assert arguments == {"text": "saved"}
        assert len(app_calls) == 1
        return arguments["text"]

    async def observe(session_id, update):
        observations.append((session_id, update))

    async def choose_permission(permission):
        assert permission.action == "edit"
        assert permission.target == "outline.md"
        assert permission.options == (("a", "allow"),)
        if case in ("expired", "lost_cancel"):
            try:
                await asyncio.Event().wait()
            finally:
                permission_expired.set()
        return "a"

    @asynccontextmanager
    async def open_(*args, mcp_servers, **kwargs):
        assert kwargs["session_id"] == "original-session"
        (decl,) = mcp_servers
        proc = await asyncio.create_subprocess_exec(
            decl["command"],
            *decl["args"],
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
        )
        stdin, stdout = proc.stdin, proc.stdout
        assert stdin is not None and stdout is not None

        async def rpc(request_id, method, params):
            frame = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
            stdin.write(json.dumps(frame).encode() + b"\n")
            await stdin.drain()
            return json.loads(await asyncio.wait_for(stdout.readline(), 4))

        await rpc(0, "initialize", {"protocolVersion": "2025-11-25"})
        rejected = await rpc(7, "tools/call", {"name": "draft", "arguments": {}})
        assert "error" in rejected

        async def prompt(content, *, on_update, on_permission, on_prompt_written):
            assert armed and content == ({"type": "text", "text": "save a draft"},)
            on_prompt_written()
            assert {t["name"] for t in (await rpc(1, "tools/list", {}))["result"]["tools"]} == {
                "finish",
                "draft",
            }
            if case in ("permission", "expired", "lost_cancel"):
                native = AcpPermission(
                    "original-session",
                    1,
                    {"title": "edit", "locations": [{"path": "outline.md"}]},
                    (AcpPermissionOption("a", "allow", "allow_once"),),
                )
                if case == "permission":
                    assert await on_permission(native) == "a"
                else:
                    assert await on_permission(native) is None
                    await cancelled.wait()
                    if case == "lost_cancel":
                        await asyncio.Event().wait()
                    return "cancelled"
            if case == "mid_write":
                stdin.write(
                    b'{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"draft"}}\n'
                )
                await stdin.drain()
                await entered.wait()
                stdin.close()
                await asyncio.Event().wait()
            result = await rpc(2, "tools/call", {"name": "draft", "arguments": {}})
            assert result == await rpc(2, "tools/call", {"name": "draft", "arguments": {}})
            assert "error" in await rpc(2, "tools/call", {"name": "draft", "arguments": {"x": 1}})
            if case == "lost":
                raise interactive.AcpDisconnected("lost")
            await on_update(
                "original-session", {"sessionUpdate": "subagent_update", "sessionId": "child"}
            )
            if case == "no_finish":
                return "end_turn"
            finish = {"name": "finish", "arguments": {"text": "saved"}}
            answer = await rpc(3, "tools/call", finish)
            token = answer["result"]["content"][0]["text"]
            assert answer == await rpc(3, "tools/call", finish)
            if case == "duplicate":
                await rpc(4, "tools/call", finish)
            if case == "stale_tool":
                rejected = await rpc(5, "tools/call", {"name": "draft", "arguments": {}})
                assert rejected["result"]["isError"] is True
            who = "child" if case == "child" else "original-session"
            for chunk in (token[:5], token[5:]):
                await on_update(
                    who,
                    {
                        "sessionUpdate": "agent_message_chunk",
                        "content": {"type": "text", "text": chunk},
                    },
                )
            return "end_turn"

        async def cancel():
            cancelled.set()

        try:
            yield SimpleNamespace(session_id="original-session", prompt=prompt, cancel=cancel)
        finally:
            stdin.close()
            await asyncio.wait_for(proc.wait(), 3)
            release_tool.set()

    monkeypatch.setattr(interactive, "open_or_resume", open_)
    # macos's normal pytest paths can exceed sockaddr_un's 104-byte limit.
    with tempfile.TemporaryDirectory(dir="/tmp") as sockets:
        request = InteractiveRequest(
            turn_id="test-turn",
            session_id="original-session",
            cwd=tmp_path,
            selection=interactive.AcpSelection("carbon", "high"),
            content=({"type": "text", "text": "save a draft"},),
            instructions="",
            client_name="test",
            client_version="1",
            bridge_directory=Path(sockets),
            relay_command=(sys.executable, "-m", "llm_agent_kernel.mcp_stdio"),
            tools=(
                {"name": "draft", "description": "save a draft", "inputSchema": {"type": "object"}},
            ),
            finish_schema={"type": "object"},
            permission_seconds=0.04 if case in ("expired", "lost_cancel") else 1,
            interrupt_seconds=0.04,
        )
        app = SimpleNamespace(
            arm=arm,
            require_current=require_current,
            call_tool=call_tool,
            validate_finish=validate_finish,
            observe=observe,
            choose_permission=choose_permission,
        )
        unused_launch = interactive.AcpLaunch(tmp_path / "unused", "0" * 64, tmp_path)
        result = await asyncio.wait_for(
            run_interactive(
                unused_launch, request, cast(interactive.InteractiveApp, app), asyncio.Event()
            ),
            5,
        )
        assert not list(Path(sockets).iterdir())
    if case in ("lost", "lost_cancel", "mid_write"):
        assert result.status == "unknown"
    elif case == "expired":
        assert result.status == "cancelled"
    elif case in ("ok", "permission"):
        assert result.status == "completed" and result.value == "saved"
    else:
        assert result.status == "failed" and result.value is None
    if case in ("expired", "lost_cancel"):
        assert permission_expired.is_set() and cancelled.is_set() and not app_calls
    else:
        assert len(app_calls) == 1 and recorded.is_set()
    assert all(update.get("sessionUpdate") != "agent_message_chunk" for _, update in observations)


async def test_real_acp_wire_with_separate_mcp_stdio_process(tmp_path):
    from hashlib import sha256

    executable = tmp_path / "agy"
    executable.write_text(
        f"#!{sys.executable}\n"
        + """import json, subprocess, sys

def output(payload):
    print(json.dumps({"jsonrpc": "2.0", **payload}), flush=True)

model, effort = "neon", "low"
relay = None
for line in sys.stdin:
    request = json.loads(line)
    ident, method, params = request.get("id"), request["method"], request.get("params", {})
    if method == "initialize":
        result = {
            "protocolVersion": 1,
            "agentCapabilities": {"_meta": {"antigravity": {"systemPrompt": {"append": True}}}},
            "authMethods": [{"id": "oauth-personal"}],
        }
    elif method in ("session/new", "session/set_config_option"):
        if method == "session/new":
            (decl,) = params["mcpServers"]
            relay = subprocess.Popen(
                [decl["command"], *decl["args"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            )
            instructions = params["_meta"]["antigravity"]["systemPrompt"]["append"]
            assert instructions.splitlines()[0] == "app role"
            assert "send its receipt verbatim as your entire reply" in instructions
        elif params["configId"] == "model":
            model = params["value"]
        else:
            effort = params["value"]
        result = {"sessionId": "native", "configOptions": [
            {"id": "model", "category": "model", "type": "select", "currentValue": model,
             "options": [{"value": "neon"}, {"value": "carbon"}]},
            {"id": "effort", "category": "thought_level", "type": "select", "currentValue": effort,
             "options": [{"value": "low"}, {"value": "high"}]},
        ]}
    elif method == "session/prompt":
        assert relay is not None and model == "carbon" and effort == "high"
        assert params == {"sessionId": "native", "prompt": [{"type": "text", "text": "current note"}]}
        for rid, name, options in [
            (1, "initialize", {"protocolVersion": "2025-11-25"}),
            (2, "tools/call", {"name": "finish", "arguments": {"text": "answer"}}),
        ]:
            relay.stdin.write(json.dumps({"jsonrpc": "2.0", "id": rid, "method": name,
                                         "params": options}).encode() + b"\\n")
            relay.stdin.flush()
            result = json.loads(relay.stdout.readline())["result"]
        output({"method": "session/update", "params": {"sessionId": "native", "update": {
            "sessionUpdate": "agent_message_chunk", "content": result["content"][0],
        }}})
        relay.stdin.close()
        assert relay.wait(timeout=2) == 0
        result = {"stopReason": "end_turn"}
    else:
        raise ValueError(method)
    output({"id": ident, "result": result})
"""
    )
    executable.chmod(0o700)
    profile = tmp_path / "profile"
    settings = profile / ".gemini/antigravity-cli/settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text(
        json.dumps(
            {
                "useG1Credits": False,
                "enableTerminalSandbox": True,
                "toolPermission": "request-review",
                "agentMode": "",
            }
        )
    )
    armed = []

    async def arm(native_id):
        armed.append(native_id)

    async def require_current():
        assert armed == ["native"]

    async def validate_finish(arguments):
        return arguments["text"]

    app = SimpleNamespace(arm=arm, require_current=require_current, validate_finish=validate_finish)
    with tempfile.TemporaryDirectory(dir="/tmp") as sockets:
        request = InteractiveRequest(
            "wire-test",
            None,
            tmp_path,
            interactive.AcpSelection("carbon", "high"),
            ({"type": "text", "text": "current note"},),
            "app role",
            "test",
            "1",
            Path(sockets),
            (Path(sys.executable).as_posix(), "-m", "llm_agent_kernel.mcp_stdio"),
            (),
            {"type": "object"},
            1,
        )
        launch = interactive.AcpLaunch(
            executable, sha256(executable.read_bytes()).hexdigest(), profile
        )
        # Relay inherits the interpreter, not PYTHONPATH. Run tests from an installed kernel.
        result = await asyncio.wait_for(
            run_interactive(
                launch, request, cast(interactive.InteractiveApp, app), asyncio.Event()
            ),
            10,
        )
    assert result == interactive.InteractiveResult("completed", "end_turn", "answer")


async def test_bridge_teardown_owns_socket_before_client_task_does(tmp_path, monkeypatch):
    entered = asyncio.Event()

    async def delayed_client(self, reader, writer):
        entered.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(interactive._Bridge, "serve", delayed_client)
    with tempfile.TemporaryDirectory(dir="/tmp") as sockets:
        request = InteractiveRequest(
            "close-test",
            None,
            tmp_path,
            interactive.AcpSelection("carbon", "high"),
            (),
            "",
            "test",
            "1",
            Path(sockets),
            (sys.executable,),
            (),
            {"type": "object"},
            1,
        )
        bridge = interactive._Bridge(request, cast(interactive.InteractiveApp, object()))
        peer = None
        try:
            async with asyncio.timeout(0.5):
                async with bridge.listen():
                    read, peer = await asyncio.open_unix_connection(bridge.path)
                    await entered.wait()
                assert await read.read() == b""
        finally:
            if peer is not None:
                peer.close()
                await peer.wait_closed()
