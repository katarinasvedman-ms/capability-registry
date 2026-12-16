# Responses-only migration: authenticated frontier tools verified

## Current result (2026-12-16)

The authorized migration continued on `agent-boundary` from
`0e3cd7d0dff2bd9cfdd1643f1cf5d9aabd4e989f`.
**The reference configuration is Responses-only.** Authenticated frontier
inference and unchanged native Freehand streaming shell/result continuation
work through the exact approved gateway path. Native MAF function continuation
and a disposable ordinary Foundry prompt-agent function/result cycle also work.
Correlated model-resource logs identify Responses operations and the pinned
model/version for Freehand and Foundry.

**The frozen five-task pilot did not run.** Complete fixture-connected A/B/C
business-task arms are still missing; model readiness is not a scored task.
The full evaluation gate remains closed. No push, merge, PR or access to the
independent conformance repository was performed. The owner-only isolation
script was not executed or changed.

Current sanitized evidence:
[`responses-only.json`](../../evals/phase3/results/responses-only.json).
Raw operational captures, identities, resource IDs and endpoint mappings remain
private. The earlier failed attempt and its evidence are retained below.

## Current transport and deployment matrix

| Component | Before | Verified current behavior |
| --- | --- | --- |
| Freehand 0.1.5 | Native Chat, then Responses bundle blocked by exact path | Native `openai-responses`; observed `POST /default/models/openai/v1/responses`, SSE, actual bash invocation and `function_call_output` continuation |
| AI Gateway frontier registration/alias | `/openai/v1/chat/completions` | `/openai/v1/responses` only; alias resolved to existing frontier deployment |
| ACA model allowance | Exact POST Chat path | Replaced, not supplemented, with exact POST `/default/models/openai/v1/responses`; same proxy-injected identity |
| MAF deterministic consumer | `FixtureClient`, no model inference | Unchanged; its public Responses-shaped API is not model HTTP |
| Supported live MAF client | Candidate only | Native `OpenAIChatClient` emits Responses; real two-request function continuation through an explicitly identified guest HTTP relay |
| Optional metadata selector | Project OpenAI Chat request | `POST /api/projects/<project>/openai/v1/responses`, strict `text.format`, no fallback; deterministic transport regression coverage, not a new live selector run |
| Managed Foundry prompt agent | Internal model operation unobserved | Real native function/result continuation; correlated model-account operations `create_response` / `responses` |

Azure readbacks resolved alias `gpt-6.1-sol-phase3`, model registration
`phase3-frontier`, provider and actual deployment resource ID before mutation.
The deployment remains **`ab-phase3-frontier`, `gpt-6.1-sol`,
`2026-09-29`**, Sweden Central, GlobalStandard capacity 10, NoAutoUpgrade,
Microsoft.DefaultV2; observed limits are 10 RPM / 10,000 TPM.
Actual resource IDs remain private, not invented placeholder deployments.
The existing mini secondary control was neither substituted nor modified.
Its separate inference route was not migrated or revalidated in this task.

The public managed-agent invocation was
`POST /api/projects/<project>/agents/<disposable-agent>/endpoint/protocols/openai/responses`.
That alone is not model-transport evidence. For both actual managed function
turns, exact gateway correlation IDs matched model-resource logs reporting
`create_response`, API `responses`, the frontier deployment and model/version,
with matching token counts. The diagnostic fields for the literal internal
HTTP method/URL were empty: those values remain **unobserved**, not reconstructed.
This positive backend-operation evidence resolves the earlier transport
unknown; no internal Chat incompatibility was observed. No service patch,
impersonation, replacement agent harness or unsupported override was used.

## Scoped routing, authentication and isolation changes

Only the existing frontier model registration/alias endpoints were replaced.
The existing gateway managed identity received one additional custom grant
at the synthetic model-account scope, containing exactly
`Microsoft.CognitiveServices/accounts/OpenAI/responses/write`.
No keys, response read/delete permissions, wildcard actions, management rights
or role-assignment permissions were granted. The pre-existing Chat permission
was retained unchanged for unrelated uses; it is not a reference fallback.

Fresh guests reused the validated sandbox spec with only the exact model HTTP
path replaced. The separate exact MCP path, gateway host/IP, /32 TCP rule,
VNet connection, DNS allow/deny policy, NSG, default-deny policies, injected
managed-identity audience and identity lifecycle remained unchanged. No reusable
credential, Azure login, direct model access or extra guest endpoint was added.
The reusable `responses_egress_policy` helper encodes that exact replacement.
Sandbox management-token acquisition now explicitly uses the supplied
subscription rather than depending on the host's default profile.

Final cloud readbacks confirmed unchanged provider, deployment, ToolServers,
all pre-existing gateway backend grants and network resources; exactly one
owned Responses-create grant was added. Anonymous gateway inference returned
401. Owned test guests and the disposable prompt agent were deleted with GET
404 verification. Existing diagnostics were queried, not enabled or widened.
Platform retention and pre-existing infrastructure charges are not claimed
removed.

## Real runtime and protocol checks

| Readiness check | Independently observed result | Wall time | Input / output tokens |
| --- | --- | ---: | ---: |
| Plain authenticated Responses | 200, `READY` | 17,589.174ms | 10 / 5 |
| Native Freehand shell/result cycle | One actual bash call wrote/read a controller nonce; controller inspected exact file; two streaming model requests | 21,455.817ms | 1,597 / 123 |
| Native MAF function/result cycle | One controller-executed synthetic function; unpredictable result returned by model; two requests | 4,276.754ms | 190 / 44 |
| Managed Foundry function/result cycle | Native strict function emitted, controller executed once, model returned unpredictable function result; two requests | 6,226.548ms | 273 / 43 |
| Two-user-turn Responses history | 200 on both turns; exact earlier nonce recalled | 17,248.937 / 1,425.779ms | 34 / 5; 55 / 23 |
| Invalid reasoning value | 400 `invalid_value`, no retry or protocol fallback | 184.023ms | Not reported |

These are different readiness probes, **not an A/B/C performance comparison**.
Cold/warm conditions were not counterbalanced. Wall time includes different
controller, service and relay paths and must not be interpreted as runtime
overhead. Native Freehand reports 19.8s model latency; correlated streaming
backend calls report first/last-token times of 610/1,649ms and 1,078/1,355ms.
Those differently scoped measurements do not isolate gateway or startup cost.

Freehand source and prompt hashes were unchanged before/after. Version remains
0.1.5 at `67a968330f376e5b3791e2778caf27cd908c5781`; native shell,
memory/context, meter and streaming/tool loop are preserved. No custom
Responses adapter was written. Actual second-request input contained
`function_call_output`, not just a claim that execution succeeded.
Medium reasoning was accepted for tool runs; low was accepted for history.
Other advertised enum values were not verified. Freehand reported
`cost_known=false`: monetary model and infrastructure cost remain **unknown**,
not zero, despite the meter's numeric zero. Token usage is retained separately.
No live outage/transient-retry fault was injected; deterministic timeout,
error and fail-closed cases do not prove a live outage matrix.

MAF uses `agent-framework-core 1.25.0`,
`agent-framework-openai 1.18.1`, `openai 3.46.0`, already pinned in its separate
lock. The supported native factory is
`adapters.maf.inference.gateway_responses_client`; its public dummy
`proxy-injected` setting is not a credential and prevents environment-key
fallback. The approved proxy owns real Authorization. The live MAF SDK ran
on the controller and relayed its native request body through the guest's
approved HTTP/authentication path: this is **not** an in-guest MAF installation
or a complete evaluated arm. Existing MAF governance middleware and the
deterministic reference consumer were not changed.

The selector's former MC-001 exception is closed. It now uses strict Responses
structured output, completed-response/model checks and existing policy-filtered
metadata. Non-null legacy `seed` is rejected at inference rather than silently
ignored. Static/BM25 behavior is retained. The Freehand bundler rejects
Chat providers and no longer offers the previous exception switch.

## Security regressions and evaluation gate

Guest POST Chat, GET Responses, POST a Responses subpath, POST an unapproved
ToolServer and POST an arbitrary gateway path each returned **403**.
Direct model-host, actual Toolbox/Foundry-host and fresh external DNS returned
no addresses; public TCP `1.1.1.1:443` failed. These bounded probes plus unchanged
network readbacks are not a claim of exhaustive isolation certification.
Lease signing/verification, replay, approvals, scope/policy and audit behavior
were not modified.

Local regression results: **214 core passed, 6 optional skips; 32 native
MAF/governance passed**, with two existing MCP ping deprecation warnings.
The three Phase 3 fixture/readiness test modules also passed **69 tests** in
the MAF environment. Ruff lint/format passed. Both offline catalog checks had
zero errors, with the existing 25 / 800 warnings. Intended files passed secret
scanning. Protected conformance tests were not run.

Frozen dataset, rubric, tool definitions and catalog hashes matched their
committed manifest before readiness requests and on final readback. There are
no five-task scores or verified business-state changes from these probes.
The existing SQLite fixture remains offline; A is not connected to its durable
business state, B's readiness function is not the frozen fixture/native approval
integration, and C still lacks its separate mock-only unleased action route.
The retained governed MCP route was not bypassed to manufacture a C result.

**Migration routing/tool checks: passed. Full evaluation gate: CLOSED.**
The remaining prerequisite is a narrowly scoped, independently inspectable
stateful fixture integration and complete A/B/C task runners, including native
B approvals and isolated C mock execution. Then recheck the frozen hashes and
run only the five-task pilot on the identical frontier deployment. No full
30-task evaluation was started and no comparative hypothesis is scored here.

---

<details>
<summary>Historical pre-authorization attempt: Responses route blocked</summary>

The remainder records the earlier attempt before authorization to replace the
model path. Its "now", exception and "next action" statements are historical
only; the Responses-only policy and current evidence above supersede them.

## Result

On 2026-12-16, work began on `agent-boundary` at
`2549baca8b2c7aa5195dc45c2d1e020a22a968d4`.
**The live migration and Phase 3 pilot are blocked.** A fresh isolated guest
received 200 on the existing authenticated Chat path and 403 on Responses
under exactly the same retained network policy.
The task explicitly forbids changing ACA Sandbox egress restrictions.
No route, DNS, NSG, authentication or permission was widened to continue.

Local preparation now defaults to Freehand's documented native
`openai-responses`, with explicit recorded exceptions required for Chat.
This is **not** a completed migration of every retained inference client,
verified frontier shell execution or an A/B/C comparison.
The [provider conventions](../model-provider-conventions.md) distinguish the
new default from the retained selector exception and unobserved managed hops.

Sanitized evidence:
[`responses-migration.json`](../../evals/phase3/results/responses-migration.json).
Raw Azure readbacks, deployment IDs, endpoint mappings and captures remain
private. No independent conformance repository was accessed, and the owner-only
isolation script was not executed.

## Before/after transport audit

This table separates **client requests** from the subsequent gateway/service
request to the model. Offline captures intercept actual constructed HTTP
request objects, not just SDK configuration or class names.

| Component | Before | Prepared / measured after | Model-side upstream evidence |
| --- | --- | --- | --- |
| Freehand 0.1.5 | Native `openai-chat`; `POST /default/models/openai/v1/chat/completions`, confirmed in intercepted native-provider HTTP and prior live calls | Native `openai-responses`; intercepted `POST /default/models/openai/v1/responses`; pinned bundle prepared, but live path probe returns 403 | No successful Responses request reached a proven model hop; backend method/path unknown |
| MAF reference consumer | In-process `FixtureClient`, **no model HTTP**; `/responses` and `/provider/responses` invoke a deterministic demonstration | Unchanged; two model turns completed with HTTP client sends guarded against network access | No upstream model call exists for this fixture |
| Installed MAF Responses candidate | Not selected in the consumer | Actual `OpenAIChatClient` SDK request intercepted as `POST /default/models/openai/v1/responses`; synthetic response only | Not live-tested or wired into the reference consumer |
| Optional metadata selector | `ProjectModel` sends `POST /api/projects/<project>/openai/v1/chat/completions`, independently captured offline | Unchanged retained exception MC-001; not a frontier task arm | No new live selector inference |
| Foundry prompt-agent B | Historical invocation returned a Responses-shaped object and used the selected frontier deployment | No new agent created after the boundary gate failed | **Unknown internal model method/path**; public agent invocation is not evidence that the service invokes the model with Responses |
| AI Gateway | Frontier alias and model registration advertise only `/openai/v1/chat/completions`; authenticated guest control succeeds | Registrations unchanged; new guest `/default/models/openai/v1/responses` request is denied | Configuration is not an observed gateway-to-model HTTP trace |

The exact historical Foundry caller request URI was not captured; it is not
reconstructed from the response object. There is also no correlated managed
dependency trace establishing that Foundry internally uses either Chat or
Responses. **No claim of internal Chat usage, internal Responses usage or
inference parity is made.** No supported managed-service transport override was
verified; the service was not patched, impersonated or replaced.

## Actual model resolution and authentication

Azure ARM readbacks followed the real alias to its backend model registration
and then to its deployment resource ID, rather than inventing a name:

| Field | Verified value |
| --- | --- |
| Deployment | `ab-phase3-frontier`, state `Succeeded` |
| Model / version | `gpt-6.1-sol` / `2026-09-29` |
| Gateway alias | `gpt-6.1-sol-phase3` |
| Region / SKU / capacity | Sweden Central / GlobalStandard / 10, retained from the repair |
| Current alias/model advertised endpoint | `/openai/v1/chat/completions` only |
| Secondary control | Existing `gpt-4.1-mini`, `2025-04-14`, retained, not substituted for frontier |

The full actual deployment ARM ID was resolved and retained privately; the
public shape is
`/subscriptions/<subscription>/resourceGroups/<group>/providers/Microsoft.CognitiveServices/accounts/<account>/deployments/ab-phase3-frontier`.
No model, gateway alias, registration, RBAC assignment or credential was created
or changed in this migration attempt.

A fresh ACA guest reused the validated VNet connection, exact gateway IPv4
rules, controlled DNS, model/MCP path rules, no workload token lifecycle and
proxy-injected managed-identity authentication. Network readbacks matched the
retained baseline; direct public TCP and fresh external DNS probes remained
blocked. No model key or Azure login was placed in the guest.

The exact existing model HTTP rule matches
`/default/models/openai/v1/chat/completions`, not a wildcard/prefix model API.
It injects the identity only on that approved path. The alias and model
registration independently advertise Chat only. Therefore changing the native
provider alone does not establish an approved Responses route.

| Live request | Result | Wall time | Correlation |
| --- | --- | ---: | --- |
| POST existing Chat path, medium reasoning, no tools | 200, `READY`, model `gpt-6.1-sol-2026-09-29` | 17,713.741ms | Client `903d255aa7f8467eb6084a632c68dc7f`; request `89182d85-5611-4388-bd10-5ae26a52415c`; APIM `e9765528-c737-4651-8e23-dbfa456fab80` |
| POST Responses path, medium reasoning, `store=false`, no tools | **403, empty body**, server header `Kestrel` | 45.661ms | Client `636a40c3447e4b75a3619c0978daef47`; no upstream request ID returned |

The working control verifies existing proxy authentication and deployment
routing, not Responses authentication. The denied response is consistent with
the exact-path boundary. Its empty body does not identify every internal
rejection layer; there is no evidence it reached an authenticated model call.
Do not relabel this as Freehand lacking native Responses support or the model
lacking Responses function support.

## Native provider and MAF compatibility

The clean official Freehand checkout remains **0.1.5**, commit
`67a968330f376e5b3791e2778caf27cd908c5781`. Its documentation already specifies
`openai-responses` as the default. Its native provider constructs the Responses
input/reasoning/tool representation and posts `/responses`. It also owns
history, encrypted reasoning continuity, streaming and the shell/tool loop.
None of that source, native shell, memory/context management or metering was
modified. No custom Responses adapter was written.

`tools.prepare_freehand` now:

- Defaults an omitted provider to `openai-responses`, without mutating caller configuration.
- Requires a bounded explicit reason to use `openai-chat`, records it separately from native configuration, and rejects a mislabeled Responses exception.
- Rejects Chat-only `request_extra` for Responses rather than silently ignoring settings.
- Preserves the clean upstream pin, native prompt/runtime, credential prohibition and exact gateway base validation.
- Writes a preparation-only provider manifest with `live_transport_verified=false`.

A real clean-pin bundle was prepared for the Azure-resolved frontier alias
with native Responses and medium reasoning. It was **not launched** after
the denied-path gate. The configuration change does not install a new sandbox
policy or fix the deployment's Chat-only route.

The installed separate MAF environment contains `agent-framework-core 1.25.0`,
`agent-framework-openai 1.18.1` and `openai 3.46.0`. In this version the
Responses-capable class is named **`OpenAIChatClient`**. Its actual intercepted
HTTP request was `/responses`; the name alone was not used as evidence.
No dependency or lock file changed.

The existing MAF consumer uses deterministic `FixtureClient`, not a real
OpenAI model client. Replacing it would change the reference demonstration,
not migrate an existing model transport. Its middleware, tool execution and
governance were preserved. Live integration of the supported candidate was
deferred at the network gate.
The separate optional metadata selector still uses Chat; exception MC-001
documents that debt without changing Registry selection/filtering behavior.

## Required live checks and Phase 3 gate

| Check | Evidence in this attempt |
| --- | --- |
| Plain inference | Existing Chat authenticated control passed; Responses denied |
| Native frontier shell/function call and output continuation | **Not run**; blocked before Responses inference |
| Multi-turn continuation | Not run |
| Responses streaming | Native implementation present, live support unverified |
| Responses reasoning controls | Request used medium; backend acceptance unverified |
| Token/cost accounting | Chat control: 10 input, 0 cached, 4 output tokens; Responses usage unknown; monetary cost unknown |
| Model errors, timeouts and retries | Denied path retained; no retries or Chat fallback; backend error/timeout matrix not run |
| Same frontier with tools in A/B/C | Not established; C route and B tool integration remain unfinished |
| Stateful fixture and five-task pilot | Not connected/run after the failed prerequisite |

No frontier shell command, function execution or continuation is claimed.
The stateful fixture remains its existing offline SQLite implementation.
Frozen tasks, rubric, semantic sources and scoring were unchanged, and their
manifest reverified. All five pilot tasks remain unattempted across A/B/C;
neither a task score nor an authorization outcome is fabricated.
The full 30-task evaluation was not started.

## Regression protection and next action

Eight new deterministic bundle cases cover default Responses without input
mutation, bounded mandatory Chat exceptions, recorded exceptions without
rewriting native configuration, mislabeled exceptions and ignored-setting
prevention. Existing pin/auth/base checks remain covered.
**209 core passed, 5 optional skips; 27 MAF/governance passed**, with the two
existing MCP ping deprecation warnings. Ruff lint/format passed. Catalog
checks report zero errors with the existing 25 / 800 warnings.
These tests establish local compatibility/configuration behavior, not live
Responses tool calling or independent conformance.

The owned guest was deleted with GET 404 verification. All pre-existing model
deployments, the warm verifier, network/identity configuration, ToolServer
permissions and lease/approval controls remain unchanged. No temporary native
Foundry agent was created. Platform telemetry retention and pre-existing
resource charges are not claimed removed.

**Gate: CLOSED.** The next necessary decision is authorization to replace only
the exact Chat model-path allowance with the exact Responses model path, and
configure the matching model registration/alias and least-privilege backend
Responses authentication. This must preserve host/IP/DNS/NSG restrictions,
the separate MCP path and credential injection; it is not permission for
wildcard or unrestricted egress. That path change was not made under the
current prohibition. After separate validation, run native shell/result
continuation and managed Foundry tool compatibility before the frozen pilot.

</details>
