# Responses migration: preparation complete, live route blocked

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
