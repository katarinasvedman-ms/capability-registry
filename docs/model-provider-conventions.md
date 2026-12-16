# Model provider conventions

## Default protocol and verification

**Responses is the default interface for OpenAI-compatible inference.**
Use a runtime's supported native Responses provider/client, not a custom
translation layer. Chat Completions requires an explicit, documented
compatibility exception; never silently fall back after a Responses failure.
An exception must identify its client, reason, model/version constraints and
verification limits. It does not authorize changing security controls.

SDK abstractions are allowed. Names such as `ChatClient`, `ChatResponse` or
an agent's public `/responses` endpoint do **not** establish model transport.
Capture the actual outbound HTTP method/path at the relevant boundary.
Distinguish offline intercepted requests, live client-to-gateway requests and
gateway/managed-service-to-model requests. Mark an unobserved hop unknown.
Configuration, advertised supported endpoints and response object shapes are
not substitutes for a wire capture or correlated dependency trace.

This convention is not a claim that every retained client is already migrated.
See the [migration report](changes/04a-responses-migration.md) for the blocked
live route and the remaining compatibility exception.

## Freehand preparation

Keep the official version/commit in `adapters/freehand/reference.json`.
`tools.prepare_freehand` defaults an omitted `provider` to
`openai-responses`. An explicit `openai-chat` requires a nonempty bounded
`--chat-completions-exception` reason, or the corresponding
`chat_completions_exception` keyword when calling `build_bundle`.
The generated `model-provider.json` records this choice and exception; its
`live_transport_verified` is always false because preparation performs no
network verification.

Use the native provider's settings. `request_extra` is Chat-only in the pinned
Freehand release: preparation rejects nonempty values for Responses rather
than silently dropping generation controls. A Chat exception cannot be attached
to a Responses configuration.

Preserve native shell execution, model-managed context/memory and the native
cost/context meter. Do not patch the upstream runtime or infer Azure prices
from an OpenAI price table. Unknown prices/costs remain unknown, not zero.
No reusable model credential belongs in the bundle or guest.

The configured base remains the approved AI Gateway model base, with proxy
identity injection. Preparing a Responses bundle does not permit its path
through an existing Chat-only egress policy. Do not change DNS, NSG, egress,
identity grants or ToolServer permissions as an automatic compatibility fix.

## MAF and managed Foundry

The reference MAF `FixtureClient` is deterministic and has no model HTTP
transport. Keep its middleware and governed execution behavior unchanged.
For a separately integrated live MAF model client, prefer a Responses-capable
client and verify its requests. In the installed SDK used by the migration
audit, `agent_framework.openai.OpenAIChatClient` actually constructs
`POST .../responses`; `Chat` in that name does not mean Chat Completions.
That offline observation is not live gateway compatibility or a conversion
of the deterministic reference consumer.

Foundry prompt-agent invocation and managed model inference are separate
hops. A Responses-shaped agent response establishes neither the internal model
API nor successful function execution. Require correlated managed-service
dependency evidence before claiming its upstream API. If that evidence or a
supported configuration is unavailable, document the exception/unknown; do
not patch or impersonate the managed service.

### Retained exception MC-001: optional metadata selector

`selection.model.ProjectModel`, explicitly used by the consumer's optional
model-selection mode, still sends Chat Completions. This is a **retained
legacy metadata-selection exception**, not the MAF fixture's model client and
not an approved frontier task-arm configuration. Its existing seed, structured
output and response-validation behavior have not been migrated or silently
discarded. The routing/policy filters and selector code remain unchanged.

This exception records migration debt, not proof that Responses is unsupported.
Do not extend this client to new inference use cases. A separate verified
transport migration is required before claiming that all retained providers
implement the default convention.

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
