# Model provider conventions

## Default protocol and verification

**Responses is the required interface for OpenAI-compatible inference.**
Use a runtime's supported native Responses provider/client, not a custom
translation layer. Chat Completions is not a supported reference provider,
compatibility exception or fallback. Fail closed on Responses errors; do not
silently change protocols or models.

SDK abstractions are allowed. Names such as `ChatClient`, `ChatResponse` or
an agent's public `/responses` endpoint do **not** establish model transport.
Capture the actual outbound HTTP method/path at the relevant boundary.
Distinguish offline intercepted requests, live client-to-gateway requests and
gateway/managed-service-to-model requests. Mark an unobserved hop unknown.
Configuration, advertised supported endpoints and response object shapes are
not substitutes for a wire capture or correlated dependency trace.

See the [migration report](changes/04a-responses-migration.md) for measured
transport evidence and the remaining Phase 3 fixture/arm readiness gate.

## Freehand preparation

Keep the official version/commit in `adapters/freehand/reference.json`.
`tools.prepare_freehand` defaults an omitted `provider` to
`openai-responses` and rejects any other provider. The earlier Chat exception
option has been removed. The generated `model-provider.json` records this choice; its
`live_transport_verified` is always false because preparation performs no
network verification.

Use the native provider's settings. `request_extra` is Chat-only in the pinned
Freehand release: preparation rejects nonempty values for Responses rather
than silently dropping generation controls.

Preserve native shell execution, model-managed context/memory and the native
cost/context meter. Do not patch the upstream runtime or infer Azure prices
from an OpenAI price table. Unknown prices/costs remain unknown, not zero.
No reusable model credential belongs in the bundle or guest.

The configured base remains the approved AI Gateway model base, with proxy
identity injection. `tools.sandbox_isolation.responses_egress_policy` generates
the exact POST-only `/default/models/openai/v1/responses` rule, a separate exact
MCP rule and existing default-deny policies. It does not provision anything.
Do not widen DNS, NSG, egress or permissions as an automatic compatibility fix.

## MAF and managed Foundry

The reference MAF `FixtureClient` is deterministic and has no model HTTP
transport. Keep its middleware and governed execution behavior unchanged.
For live MAF inference, use
`adapters.maf.inference.gateway_responses_client(base_url, model)`.
It configures the native Responses client for the exact approved gateway base,
with no protocol fallback. Keep the existing Agent tool/governance middleware.
In the installed SDK used by the migration
audit, `agent_framework.openai.OpenAIChatClient` actually constructs
`POST .../responses`; `Chat` in that name does not mean Chat Completions.
The SDK requires a key-shaped setting: the literal public `proxy-injected`
placeholder is not a credential. The sandbox proxy must replace Authorization
with its managed identity on the exact allowed route. Never supply a real model
key, copy a host token into the guest, or use this proxy-only client outside that
boundary. Its native HTTP/tool continuation is covered by deterministic tests
and a separately identified live guest-relay check, not an in-guest MAF installation.
Supported per-agent options include `store: false`, `reasoning: {"effort":"medium"}`
and `max_tokens`; the native SDK maps those options to Responses.

Foundry prompt-agent invocation and managed model inference are separate
hops. A Responses-shaped agent response establishes neither the internal model
API nor successful function execution. Require correlated managed-service
dependency evidence before claiming its upstream API. If that evidence or a
supported configuration is unavailable, document the blocker/unknown; do
not patch or impersonate the managed service.

### Closed legacy exception MC-001: optional metadata selector

`selection.model.ProjectModel`, explicitly used by the consumer's optional
model-selection mode, now sends `POST .../openai/v1/responses` with
`text.format` strict JSON Schema and `store: false`. It accepts only completed,
expected-model responses and extracts the structured assistant output.
A legacy non-null `seed` is explicitly rejected when inference is requested:
Responses does not support it. Static/BM25 selection is unaffected.
Policy filtering, metadata-only shortlisting and post-selection validation
remain unchanged. A selector transport migration is not an execution grant.

## Inference is not capability execution

Responses carries model inference and model tool-call proposals.
External capability discovery/execution continues over MCP/A2A through the
Capability Registry and Capability Enforcement Gateway. A function call emitted
by a model is not a capability permission, approval or signed lease.
Preserve scope filtering, exact-call binding, independent verification, replay
protection, audit redaction and fail-closed behavior.

Live compatibility requires real function/shell invocation, result submission
and continuation, multi-turn history, supported reasoning/streaming, usage
capture and bounded error/retry checks. Plain inference success, intercepted
synthetic responses or offline bundle tests do not satisfy that gate.
