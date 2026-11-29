# llm-agent-kernel specification

this is the current reusable contract. [native supervision](docs/native-agent-spec.md)
is normative detail; [adr 0010](docs/decisions/0010-native-agent-supervision.md)
supersedes the former conversational step loop, session cache and capacity
admission. [adr 0013](docs/decisions/0013-borrowed-native-workspaces.md)
adds explicit native authority and borrowed workspaces while retaining isolated
containment. [evidence](docs/native-agent-evidence.md) distinguishes implemented
behavior, controlled proof and installed live qualification.

## 1. goals

one shared supervisor for jarvis and nexus; truthful provider evidence, durable
(or explicitly transient) acceptance before actions, responsive control and useful
work after cold restart. keep application authority and canonical state in the
application. codapt supplies native supervision semantics; byte parity and its machine/billing infrastructure are excluded. native workspace
authority is an explicit provider configuration under adr 0013.
[adr 0014](docs/decisions/0014-interactive-acp-supervision.md) defines the
interactive entry point for acp providers with connection-local prompt evidence.

## 2. dependencies and implementation gate

python 3.12+. `pyproject.toml` and `uv.lock` name exact immutable provider-runtime
and llm-tools revisions. install the frozen lock. no sibling-source import is an
installed qualification. contained execution requires the stock codex version and startup catalog
declared by the pinned provider-runtime. consumer manifests pin that binary.
host activation still requires real account/worker qualification.

any unsupported exact capability fails
before arm/submission; never substitute another model, effort, tool or route.

provider-runtime owns SDK integration, structured-output lowering, native callback
transport, native identities, authoritative submission/finality and per-turn
control. llm-tools owns prompt rendering, declarations, frozen profiles/plans,
pure validation, execution, budgets, durable position/replay contracts and results.
the kernel must use these public mechanisms rather than copy their internals.

## 3. ownership

| owner | responsibility |
| --- | --- |
| provider-runtime | prepare exact wire request; classify send facts; correlate native events/callbacks/control; preserve original terminal |
| llm-tools | schemas/plans and one executor/recorder/accounting contract |
| kernel | validate effective authority; supervise callback/input/control ordering; enforce host journal boundaries |
| application | requests/context, owner permits, transactions, action identity/consent/reconciliation, publication/outbox |
| native host | account state, persistent stock server, private socket and configured workspace access |

the kernel owns no application table, migration, queue, scheduler, credential
store, memory service, delivery transport, approval policy or action ledger.

## 4. core values

`NativeDefinition` binds exact `ProviderConfiguration` (Codex) or
`AntigravityProviderConfiguration` (SDK), `AgentRole`, provider
output contract, maximum frozen profile, compatibility revision and finite
`NativeControl`. its fingerprint includes complete containment, exact schemas,
base instruction identity, tool authority and control bounds.

`NativeRequest` binds stable attempt, scope, operation, ordered canonical input
ids, canonical/submitted prompt sections, frozen plan, recovery policy, absolute
optional deadline and thread checkpoint. its fingerprint excludes renewable owner
token; ownership renewal cannot change immutable work identity. `OwnerPermit`
proves current application ownership and explicit parent invocation for an
isolated gate. native call ids identify proposals; they never authorize effects.

`NativeInvocationProposal` freezes original arguments, call/tool identity,
input/checkpoint lineage and all plan/binding revisions. `InvocationRecord`
identifies host acceptance and immutable `NativeReply`. `DispatchCompleted`
contains the original llm-tools result, required host-rendered `model_text` and
optional host receipt reference. the kernel submits that text unchanged;
`DispatchSuspended` is an existing durable host wait, not execution success.
its unresolved outcome does not establish whether execution has begun or an
effect occurred. retain the original reference and await host resolution without
proposing the action again.

`run_native` takes a host `NativeJournal` or the explicit `TransientNative`
marker ([adr 0012](docs/decisions/0012-transient-native-attempts.md)). the marker
selects per-call kernel memory with the same acceptance, duplicate and reply
order and no durability or recovery claim. there is no default.

## 5. exact provider surface and containment

`AgentRuntime.prepare_turn` prepares native work; `prepare_observed_turn`
prepares bounded isolated observation and rejects declared callbacks. both share
provider evidence and prepare before the journal arms them. immutable
`AgentAttempt` includes exact request digest. `AgentTurnRef` identifies the
accepted native session/turn. unsupported schema/model/callback composition is a
preflight refusal, not a route fallback.

isolated definitions require disabled native tools/web/network/MCP and the
existing complete containment policy. their cwd is private, empty and read-only;
a native tool/permission event fences that session. a stock refusal of an
unpublished function that executes nothing remains a model error, not native
authority ([provider decision](https://github.com/NielsdaWheelz/llm-calling/blob/e0c30b31b0d507f77f676c2b9e4f18a7c7331815/docs/decisions/2026-10-13-codex-refused-unpublished-calls.md)).

native definitions carry an explicit frozen `PermissionPolicy` and route-specific
authority. Codex uses `CodexNativeOptions`. Antigravity uses explicit
`workspace_tools` under jarvis adr 0111. true permits the qualified offline
workspace sandbox and native children. false permits only the frozen host tools.
provider-runtime validates requested and effective authority. declared native tool
observations stay separate from host callback receipts; only denied permission
outcomes under `approval=deny` and enabled built-ins are accepted. unknown or
undeclared activity still fails. native commands have no callback/action replay
contract. the native base instruction requires inspection of available evidence
before continuing interrupted native effects.

antigravity child evidence is an `AgentChildObserved` bound to the exact accepted
root and its recorded initial delivery. the optional awaited `run_native`
observer commits this typed evidence under the current owner. it receives no
child transcript.

a provider configuration's `cwd=None` creates a disposable directory. a configured
normalized non-root absolute cwd borrows an existing readable/traversable directory;
`additional_dirs` is an immutable tuple of normalized absolute provider roots.
the kernel never creates, chmods, empties or removes a borrowed cwd. one internal
lease ownership fact governs cleanup on every path. application uid write access
is not required: actual native host access is a separate qualification boundary.
isolated `AgentDefinition` rejects borrowed cwd, additional directories or widened
policy/native options. definition identities include configured paths and complete
policy/native/instructions, excluding generated directories and mutable files.
`cwd_scope` is removed without a compatibility alias.

the contained host retains credentials. native definitions can select a local
account reference or a managed host reference validated by the pinned provider.
isolated definitions require local account references. worker state is empty
and accountless. tool network authority remains an independent policy.

antigravity leases are single-attempt and disposed after each turn. stock native
leases retain exact healthy owner/definition/plan reuse. the host may select
`CodexNativeOptions.archive_internal` to keep disposable
cognition outside native memory capture. this selection changes the definition
fingerprint. the provider owns internal marking and persistence exclusion;
isolated native options keep their exact containment posture.

## 6. structured model protocol

native main uses the provider's native reasoning loop, declared callbacks and
exact text or strict JSON output contract. completed public commentary may precede
terminal. applications decode their declared message schema into brief owner-facing
prose; final dispositions belong only to a final response. commentary cannot settle
a request or action.

isolated `run_one_shot` retains one closed `call_tool` or `finish` value and
serial read-only host tools for real gate/context/memory roles. `say`,
`run_thread`, conversational session/cache/CAS and capacity reservations are
removed. validate the complete step and pure arguments before dispatch.

## 7. tool boundary

prove exact plan/catalog consistency and tightening of definition maximum before
rendering or I/O. publish and execute the same declarations and frozen revisions.
one callback dispatch at a time; finite overlap buffers queue arrival order.
unknown tools never execute; known invalid arguments retain original evidence and
a bounded typed rejection, with zero handler entry.

the host journal accepts immutable invocation before dispatch. writes require
host-created effect identity; `InvocationPosition` equals `EffectId`. reads and
isolated gates retain their own original invocation identities. commit the
original executor result, then immutable callback reply, before sending that
reply. duplicate identical callbacks replay; changed bytes/revisions fail closed.
an entered unknown action never becomes fresh merely because a model changes
call id. domain reconciliation remains application-owned.

## 8. context and steering

canonical host context cold-bootstraps useful work; native history is disposable.
isolated bootstrap order is role instructions, stable context, the proved frozen
host-tool plan, host source sections, then operative inputs and clocks. stable
definitions and tools precede changing historical views and tasks; continuations
append only their new material.
`tool_observation_section` exposes the same isolated observation frame used by
the kernel, so hosts can budget result paging with the actual `llm-tools`
renderer and its escaping. it creates prompt data and grants no tool authority.
the observation's `model_reply` body is a json string encoding the original
arbitrary host text. decode that presentation layer once; do not parse or
reconstruct the host reply during rendering. canonical receipts and native
callback reply bytes remain unchanged. the isolated base instruction names this
presentation and includes its revision in definition fingerprints.
`input_batch` exposes the same timestamp/as_of frame used for steering, so a
host renders an initial native batch without copying kernel presentation.
`native_request_fit(definition, sections, *, operation="start"|"steer")` renders the
actual prompt and returns its provider's `NativeRequestFit`. `actual_chars` counts
the lowered text. `wire_bytes` measures the backend's input envelope. stock
includes fixed-width native identities and the largest legal rpc id. `fits`
requires both inclusive limits. hosts own selection and admission. antigravity
accepts start fit only and rejects input the SDK would rewrite.

new input is polled while reasoning and callbacks wait. antigravity leaves
appended input pending for the next host turn and still honors preemption.
stock uses its existing steer contract. `NativeDelivery` retains
prepared/sent/queued/recorded/rejected facts. queued acknowledgment does not prove
recorded input or model attention. later steer cannot reattribute an accepted
invocation to newer inputs. ambiguous delivery never silently resends an action.

`NativeMessagePort` commits completed commentary and delivery outbox atomically
and idempotently. partial network deltas are not completed public messages. host
request settlement keeps earlier unfinished work when another topic arrives.

## 9. checkpoint, settlement, and recovery

native arm precedes provider submission. preserve writer non-entry, correlated
stock size refusal, acceptance and uncertain submission distinctly. an exact
native terminal seals the outcome. contradictory acceptance and refusal revoke
authority. the journal atomically fences the conflict with any validated seal
before the host quarantines the attempt. protocol faults use the stable
`native_protocol_fault` fence, and transport loss uses `native_loss`.
a solicited interruption retains its own fence. on exit, revoke and settle any
already prepared steer through its bounded original rpc to retain proof of
writer non-entry or possible transmission.

native terminal/usage/raw payload commit before cleanup or application decoding,
resolution and publication. local stop/fence/cancel acknowledgment is separate
from native finality. an original safe failure or valid terminal survives later
cleanup/product failure. native `turn/completed` evidence may preserve a failed
or interrupted turn with unfinished callbacks; successful completion requires a
valid resolved native lifecycle.

### 9.3 run admission

`OwnerPort.require_current` fences provider/effect entry and settlement authority.
there are no capacity reservations or fabricated token charges. an explicitly
serial isolated gate uses the current owner's permit and parent invocation; its
wait cannot block transport/control reading. no unused input is automatically
rearmed by cleanup.

## 10. limits and cancellation

no task-wide native usage/call/elapsed quota is required. jarvis main has no
arbitrary elapsed cutoff. nexus owns its job deadlines. tool deadlines, individual
input/output bounds, in-flight serialization and transport buffers remain finite.
`llm_tools.RunLimits` may omit each cumulative quota; use the shared budget algebra
and never double-account reservation, settlement or replay. provider context/output
policy is admission/reservation, not an invented native inner-loop token ceiling.

stop promptly revokes callback authority, records control independently and
interrupts only the affected turn. stopping cancels never-entered approval/action
work in the host. entered effects still settle truthfully or require reconciliation.
a callback that settles after stop records its reply, never sends it, and the turn
still ends with its stop terminal. a stalled callback or withheld start
acknowledgment cannot starve control.

## 11. run algorithms

`run_native`: validate -> require owner -> recover own sealed truth if present ->
prepare exact provider request -> durably arm -> submit -> supervise input,
commentary and serial callbacks -> commit original terminal -> cleanup. each
callback is validation -> host acceptance -> dispatch -> durable result -> durable
reply -> wire reply. the transport reader remains independent of effect execution.
recoverable native work supplies `NativeJournal`; disposable native work explicitly
selects `TransientNative`, which keeps that order in memory, recovers nothing and
loses the attempt with its process.

`run_one_shot`: validate frozen read-only plan -> require owner -> recover or arm
exact model decision -> stream provider turn -> commit original evidence -> decode
whole step -> dispatch at accepted isolated position -> continue or finish.
recoverable paid inference explicitly selects `DurableIsolatedDecisions`;
disposable inference explicitly selects `TransientModelDecisions`.

## 12. outcomes

native execution returns provider `AgentTerminal` with mandatory
`NativeTerminalEvidence` or `LocalStopEvidence`. only exact own native seal can
produce `NativeRecovery` for the original definition and plan; local stop and
transient work never supply it.
`AgentNotSubmitted` proves writer non-entry. `AgentSubmissionRejected` retains
the typed stock size refusal and its measurements. neither incurs a model turn.
the kernel never redispatches. with a `NativeJournal`, `NativeUncertain` preserves
the armed unresolved attempt and is never redispatch permission. under
`TransientNative` it preserves nothing: failing or rerunning from scratch is
explicit host policy that accepts duplicate paid work and owns its effect
identity ([adr 0012](docs/decisions/0012-transient-native-attempts.md)). isolated
outcomes remain `OneShotCompleted` or `OneShotStopped`, with original accepted
decision/usage retained.

## 13. observability and privacy

use existing redacted kernel events/diagnostics. do not persist private raw
transcripts or credentials for qualification. public fixtures may retain exact
receipts. raw provider evidence belongs to the host's durable journal, or for
transient work only to the returned terminal; product text is its separately
derived projection. XML-like prompt structure establishes provenance, not a
security boundary.

isolated configuration catches emit best-effort payload-free outcome metadata
before accounting or cleanup: fixed catch site, allowlisted caught kind/code and
at most two installed-owned coordinates from at most four explicit causes.
cause coordinates never replace the caught failure's classification.

isolated budget stops emit a closed `budget_limit` on the existing outcome event
at the decision, before later accounting or cleanup: `provider_turns`,
`cooperative_seconds`, `provider_input_tokens`, `provider_output_tokens`, or
`native_turn_timeout`. preserve original predicate order and boundaries, public
outcomes and metrics. the timeout tag identifies the existing typed failed-terminal
`turn_timeout` mapping; it does not prove a remote native server reported it.
quota failures remain distinct. no private provider prose is included.

## 14. required conformance

[native acceptance](docs/native-agent-spec.md#9-delivery-and-acceptance) assigns
N001–N021 exactly once. required verification includes controlled transport faults,
actual recorder/store transactions, owner/process loss, real selected model plus
research tools and strict JSON, containment and installed immutable artifacts.
[the delivery plan](docs/native-agent-plan.md) specifies red/green/refactor and
owner-requested deletion of new temporary feature tests after final proof.
existing applicable conformance stays. static checks do not prove live behavior.

## 15. explicitly deferred

host-owned program execution, parallel tools, delegation graph, application workflow engines,
memory redesign, native workspace orchestration, compatibility lanes and new
multi-user infrastructure. ordinary native authority and borrowed directories
are admitted explicitly under adr 0013. do not add abstractions for hypothetical consumers.

## 16. shared generation protocol

`llm_agent_kernel.generation.run_generation` serves the retained raw API generation
lane. `GenerationTurn` carries exact generation/model-turn identity;
`GenerationProposal` may contain ordered API-native multi-call proposals whose
results execute serially through the application's canonical tools.

### 16.2 durable decisions and acknowledgment

`GenerationLifecyclePort` arms each child and commits its original terminal before
`resolve_terminal` performs product validation. the lifecycle owns authoritative
continuation evidence; a product rejection cannot erase a successful provider
terminal or authorize another paid call. API continuation may reopen only its
exact sealed original successor identity and persisted continuation.

### 16.3 cancellation and limits

`GenerationControlPort` polls at safe boundaries; no generic timeout destroys
host cleanup/settlement. `max_turns` is optional, with configured per-turn and
host/tool bounds preserved. native callback execution calls `run_native` directly;
do not nest journals or a second generation loop around its native inner loop.

## 17. durable paid decisions

host-backed `ModelDecisionJournal` stores the exact request and arm. it records
writer non-entry, a typed refusal, a submission conflict with any original seal,
or the original terminal before interpreting a model choice. recover
paid decisions from their original record, never by regenerating a similar choice.

### 17.1 explicit recovery contract

`DurableIsolatedDecisions` supplies journal and `IsolatedDecisionScope`;
`TransientModelDecisions` marks disposable work explicitly; native work chooses
`NativeJournal` or `TransientNative` the same way. supplied resume state must
match exact definition, run/step, plan and request identity. accepted action
records, original arguments/revisions and effect identity remain host authority.

### 17.2 recovery and uncertainty

own native seal permits local product replay with zero provider/catalog calls.
exact original-attempt non-submission proof permits local failure settlement.
reopening a refused or conflicting isolated decision returns a configuration
error without provider entry. a conflicting seal stays fenced from replay.
missing proof, local stop, parent outcome or exception naming stays uncertain.
jarvis may restart reasoning in a fresh thread only after fencing the old attempt;
original action barriers survive. journal-backed nexus generation never redispatches
when uncertain. under `TransientNative` no uncertain record survives the call;
nexus fails or reruns from scratch by its own policy, accepting that the lost
attempt may have been charged (adr 0012).

## 18. native agent target requirements

[the accepted detailed contract](docs/native-agent-spec.md) governs jarvis/nexus
composition, schemas, content requirements and N001–N021. implementation status and
exact qualified artifacts live in [evidence](docs/native-agent-evidence.md), with
[metadata handoff](docs/integrations/nexus-metadata.md). historical ADRs describe
former decisions; they cannot reactivate deleted runtime paths.
