# Copilot SDK feasibility spike: blocked before successful inference

Date: **2026-12-17**. Branch: **`agent-boundary`**.

## Outcome and evidence standard

**No-go for the controlled comparison under the current constraints.** The
self-hosted SDK starts without GitHub login and sends the requested alias to
the gateway's Responses route. The controller caller receives an explicit
gateway **HTTP 403 authorization denial**. No successful model answer or native
shell/file/patch hook demonstration was obtained. No alternative endpoint,
model, credential identity, gateway key or managed Foundry agent was substituted.

This is a feasibility investigation, not a benchmark attempt. No CP conversation
was started or re-prompted. No RBAC, agent, model, capacity, gateway, registry,
lease, network or sandbox policy was changed. No conformance repository was
accessed. There was no PR, push, merge or change to `main`.

The [08a authentication addendum](08a-sdk-gateway-authentication.md) records the
literal token claims, the distinction between caller and backend identities,
and why the observed 403 is an authorization result rather than the earlier
401 token/scope failure.

Throughout this report, **observed** means local command output or retained
HTTP evidence; **documented** means the linked official documentation/source;
**proposed** means unimplemented work. Documentation retrieval date is
2026-12-17. Failed setup probes remain in ignored local artifacts.

## Part A: tracked historical controller

The requested separate commit is
**`8905046bdf54f0bd16c25fb259691cf099e02bd0`**, with subject:

> Track complex-repair benchmark controller (az.cmd resolution, CLI field comparison)

The final location is **`evals\complex_repair_runner\controller.py`**.
It is the historical FH/Foundry-managed-CP controller, not an FH/SDK runner.

| SHA-256 | Value |
|---|---|
| Original private controller | `cecae6b1b80121a1c1652e29a7e49c0f12c6c240147e121cd1faec20758b9fcd` |
| Sanitized, formatted tracked controller | `5f1957bdcb15a3acf3950baab988028858ac1a99011b0c95dd0f76dedee95c94` |

The following are all nine configuration replacements. No original deployment
identifiers, tenant/subscription values or personal paths are reproduced here.

| Replaced value or location dependency | Required configuration |
|---|---|
| Private helper-script directory | `AB_COMPLEX_REPAIR_HELPERS_DIR` |
| Results root formerly derived from script location | `AB_COMPLEX_REPAIR_RESULTS_DIR` |
| Expected development HEAD | `AB_COMPLEX_REPAIR_EXPECTED_HEAD` |
| Expected `main` HEAD | `AB_COMPLEX_REPAIR_EXPECTED_MAIN` |
| Expected Foundry principal | `AB_FOUNDRY_PRINCIPAL_ID` |
| Foundry resource group | `AB_FOUNDRY_RESOURCE_GROUP` |
| Foundry resource account | `AB_FOUNDRY_ACCOUNT` |
| Subscription | `AZURE_SUBSCRIPTION_ID` |
| Private pricing-snapshot path | `AB_COMPLEX_REPAIR_PRICING_SNAPSHOT` |

After mapping those reads back to their original expressions, normalized
executable AST comparison passed. Other changes were the module description,
import/unused-import cleanup and Ruff formatting. The existing `shutil.which("az")`
resolution and required-field-only Azure CLI model comparison were retained.
The controller was **not imported or executed**. This is source-equivalence
evidence, not a new verification of its cloud workflow.

**Important dependency limitation:** the controller still explicitly loads
the existing private `foundry` and `run_experiment` helpers from the configured
helper directory. It is not a self-contained distributable runner. Those
helpers and their private deployment artifacts were not copied into Git.

### Frozen-tree layout correction

The first copy used the suggested `evals\complex_repair\runner` location.
Validation correctly rejected that layout: v2's unchanged `fingerprint()`
inventories every parent-tree file outside v2, including newly added runner
files. Two copy/freeze regression cases consequently failed.

The controller was moved byte-for-byte outside that inventory in separate
commit **`e7bd96a7c84fd7e00fa8808ec7b5924c58f64625`**:

```text
evals/{complex_repair/runner => complex_repair_runner}/controller.py
100% identical; 0 insertions, 0 deletions
```

Its SHA-256 remained unchanged. No evaluator, historical result, fixture,
prompt, rubric or manifest was edited to accommodate the controller. Both
freeze checks and the full core suite then passed.

The sanitized controller was scanned for credentials, keys, tokens, connection
strings, SAS material, identifiers and personal paths. A complete-content
Gitleaks directory scan reported **21,813 bytes scanned; no leaks found**.

## Part B.2: model access and actual routing

### Versions and provenance

| Component | Evidence |
|---|---|
| Installed Python SDK | `github-copilot-sdk==1.0.31`; existing environment, no install |
| Official SDK release | `v1.0.31`, commit `15de061c7c871e34698a74e353e9afbf0250a1a3` |
| Installed `session.py` provenance | Git blob `453e9b9a928417b751376ad8a58298bb1dc4f6da`, matching that release |
| Working native runtime | `status.get`: version `1.0.109`, protocol `3`, host error reporting disabled |
| Native Windows launcher SHA-256 | `543d6c996cd9af613682d4d128ee5f60c6552bdda84fa935826c9b7e596a29a2` |
| Installed interactive CLI | `1.0.127`, protocol `4`; incompatible with this SDK |
| Existing FH reference | `0.1.5`, commit `67a968330f376e5b3791e2778caf27cd908c5781` |
| Target model configuration | Alias `gpt-6.1-sol-phase3`; `ab-phase3-frontier` / `gpt-6.1-sol` / `2026-09-29` |

The official SDK repository redirects to `microsoft/copilot-sdk`. Tagged
sources, not a newer indexed default-branch revision, were used for API claims.
The working runtime was already cached. Neither the global CLI nor dependency
locks were changed. No runtime was downloaded.

The existing alias/deployment readbacks establish the intended target
configuration. **A successful inference response identifying the actual backend
model was not obtained in this spike.** The SDK's canonical model label alone
is not treated as backend model-identity proof.

### Observed commands and failures

The host probe is `harnesses\copilot_sdk_spike\probe.py`. It uses a fresh private
scratch directory/home and an explicitly selected cached native runtime.
The only submitted model prompt was:

> Return exactly SDK_SPIKE_OK. Do not use any tools.

| Retained probe | Actual result |
|---|---|
| `model-20261217` | Startup BYOK configuration required an explicit model; no model HTTP request |
| `model-02` | Interactive CLI protocol 4 incompatible with SDK protocol 3; no model HTTP request |
| `model-03` | Hostless runtime rejected interactive-only flags; no model HTTP request |
| `model-04` | Runtime/session started; three Responses requests returned 401 without gateway auth |
| `model-05` | Three requests returned 401 using the Foundry rather than gateway token audience |
| `model-06` | Correct gateway token resource; one Responses request returned 403 |
| `model-07-claims` | One Responses request returned 403; actual outbound claim allowlist captured |
| `startup-offline` | Successful runtime startup/status with system-only PATH; no model requests |

Earlier 401 bodies said:

> Unauthorized. Missing or invalid Entra ID token, or missing Data.All scope.

The final 403 body instead said:

> Access denied. You do not have permission to access the requested resource.
> Ask an administrator to grant the required Azure role.

Representative command, with the local cached runtime supplied by the operator:

```powershell
.\.venv\Scripts\python.exe -m harnesses.copilot_sdk_spike.probe `
  --cli-path $cachedNativeRuntime `
  --output .artifacts\agent-boundary\copilot-sdk-spike\model-07-claims `
  --model-only --azure-cli-auth
```

`AB_SPIKE_GATEWAY_BASE_URL` supplied the existing gateway's
`/default/models/openai/v1` base. No hostname or credential is embedded in the
tracked probe. The host-only Azure CLI bearer callback is not a proposed guest
credential mechanism.

All **eight observed model HTTP requests** were:

```text
POST /default/models/openai/v1/responses
model = gpt-6.1-sol-phase3
reasoning = {"effort":"medium","summary":"auto"}
max_output_tokens = 4096
tools = []
temperature and stream absent from the observed request body
```

The 4,096-token cap is a trivial-probe setting, **not** a frozen or parity
benchmark setting. No successful answer, usage receipt or native tool execution
was obtained. Model token/cost measurements are unavailable, not measured zeros.

### Documented capabilities versus proof

[BYOK][sdk-byok] supports OpenAI-compatible custom endpoints, explicit
`wire_api="responses"`, separate canonical and wire model identities, and
bearer-token callbacks. A singular whole-session `provider` avoids configuring
an additive provider list alongside Copilot-service models.

The probe's model HTTP callback forwards only the exact configured HTTPS gateway,
Responses path and wire alias. It rejects redirects, WebSockets and other
routes, and has a 32-request ceiling. No Chat Completions or Copilot-service
model request was observed.

Its runtime network callback rejected any non-model target presented to it;
**zero such callbacks were observed**. This is not a packet capture or a proof
that every startup/OS/broker network path is intercepted. In particular,
registration timing and documented proxy/loopback exceptions prevent treating
that callback as a replacement for ACA egress isolation.

## Part B.3: interception and deny coverage

**Documented:** [pre-tool hooks][sdk-pre] can return `allow`, `deny` or `ask`,
and inspect/modify tool arguments. [Lifecycle hooks][sdk-hooks] also expose
post-tool success/failure, pre-MCP-call and subagent events. Permission handlers
can approve or reject permission requests.

**Observed:** both native allow/deny and native exception probes were blocked
before execution by model authorization. Actual native pre-tool callbacks:
**0**. Actual permission callbacks: **0**. Therefore the required native
shell/read/write/patch interception demonstration remains **unverified**.
The local guard tests demonstrate only our policy and request-observer behavior,
not native CLI dispatch.

**Source-verified limitation:** installed/tagged
[`CopilotSession._handle_hooks_invoke`][sdk-session] catches callback exceptions
and returns `None`; the pre-tool documentation says `None` permits normal
execution. A hook-only authorization design must not assume callback exceptions
deny execution. This path was source-inspected, not demonstrated with a live
native operation. The prepared exception case is restricted to reading one
synthetic scratch file and was not reached.

No evidence supports an exhaustive "every operation" guarantee. Known coverage
boundaries include filesystem work inside an allowed shell subprocess, automatic
context/config/session I/O that is not a model tool call, and permission requests
the runtime resolves without asking the SDK callback. Parent tool exclusions
also must not be assumed to cover separately configured subagents.
MCP/subagent/internal tool coverage requires independent runtime testing.

The scratch probe's permission approval callback is **not production policy**.
Its native-tool list, temporary allowlist and deliberate exception case are
diagnostic configuration, not the Agent Boundary authorization mechanism.

## Part B.4: existing gateway contract and unimplemented integration

The existing contract is in `adapters\freehand\controller.py` and
`adapters\freehand\client.py`; neither was changed.

1. A selected operation identifies the exact capability, scope, immutable
   version and schema-valid business arguments. A fresh request ID identifies
   the exact call; the controller rejects duplicates.
2. The guest writes the existing bounded lease-mailbox request. The external
   controller supplies trusted task/caller context and real approval state to
   the existing issuer. Guest/model statements cannot manufacture approval.
3. The guest receives only the short-lived exact-call lease. Existing
   `GatewayClient.call` sends pinned JSON-RPC `tools/call` to the registered
   gateway MCP endpoint, adding `_capability_lease` to the business arguments.
4. The independent verifier/backend enforce signature, version, arguments,
   permissions, expiry and replay rejection. Existing redacted audit remains
   authoritative. Lookup/schema/approval/lease failures must not produce an
   ungoverned fallback.

**Proposed, not implemented:** SDK tool dispatch could use the same bridge and
mailbox for governed capability operations, with pre-tool hooks denying unknown
or bypassing dispatches and recording correlation metadata. Existing gateway
verification remains the enforcement point even if a hook fails.

There are material contract gaps in a hook-only approach. There is no reliable
generic mapping from arbitrary shell text to a business capability. A pre-hook
does not provide an atomic "replace this native tool with this governed result"
contract: executing a consequential gateway action inside it and then allowing
the original tool could duplicate the action. An explicit dispatcher/custom
capability tool or the unchanged shell bridge needs a separate design.
Hook approval is not trusted human approval.

Native local file/shell work is not universally leased in FH. Adding leases to
every SDK local file edit while leaving FH unchanged would not establish a
controlled harness comparison. The same business-operation boundary, authority,
approval and independent verifier must apply to both.

## Part B.5: ACA sandbox fit

**Observed host-only:** the cached native Windows runtime started with PATH
restricted to the Windows system directory, no externally available Node/git
command in that PATH, private runtime state, offline configuration, no GitHub
credentials and no model request. `status.get` returned `1.0.109` / protocol 3.
This proves that limited startup case, not Linux tools or full workflow support.

**Documented:** [Python's bundled-runtime setup][sdk-bundle] downloads the pinned
runtime when it is absent. The pinned release has a Linux x64 package
`github-copilot-1.0.109-linux-x64.tgz` of **104,126,196 bytes**. The complete
platform runtime/assets/native dependencies, compatible Python wheels and
license notices must be available; copying a Windows launcher is insufficient.

**Check stopped:** default first-use bootstrap would need GitHub/package-host
egress, which is not the existing gateway-only policy. No such download, guest
bootstrap, policy exception or new sandbox was attempted. Offline controller
prestaging of an approved complete Linux bundle is a proposed alternative,
not an implemented deployment.

Linux loader compatibility, native bash/patch availability, startup telemetry,
all background calls, memory use under the existing 512-MiB/250m-CPU limits,
and operation through the existing authenticated egress proxy remain unverified.

The host probe deliberately uses a direct HTTP client and a minimal child
environment. **Do not copy its `trust_env=False` forwarding or environment
scrubbing into the guest:** that could discard the existing authenticated
proxy binding. Future SDK guest transport must preserve exactly that approved
binding; it must not receive the controller's Azure CLI, issuer or evaluator
credentials. No direct Foundry or GitHub fallback is acceptable.

## Part B.6: parity

FH observations below come from the retained successful FH1 runtime/wire
records, not the older phase-2 starting bundle's configuration.

| Dimension | Existing FH | SDK spike / prospective parity |
|---|---|---|
| Model tools | One native model-visible `bash` tool; local file/patch work through shell programs | Canonical GPT identity documents native `view`/`apply_patch`; shell is platform-specific. Linux native availability unverified. Capabilities can align; schemas/prompts are different harness behavior. |
| Reasoning | Actual wire effort `medium` | Actual denied-request body `medium`; can configure the same value |
| Temperature | Omitted; backend default unknown | Omitted; no typed `temperature` parameter in the inspected session API. Identical omission is not proof of effective defaults. |
| Output cap | `null` configuration; omitted on wire | Probe explicitly sends 4096. Both can receive a common explicit cap in a future approved run; existing defaults/omission are not equalized here. |
| Streaming | Actual request `stream=true` | HTTP Responses transport verified; `stream` absent in denied body. Successful streaming behavior not demonstrated. |
| Context | Native FH context estimation/compaction | SDK exposes context/output budgets and automatic compaction. Algorithms/system context cannot be made identical without changing the harness comparison. |
| Requests/retries | Native wire journal and model diagnostics | HTTP callback sees attempted model requests; do not count only successful turns |
| Tokens | FH tracks input/output/cache/reasoning from provider usage | SDK event types expose input/output/cache/reasoning and endpoint/model fields, but none were populated by a successful response here |
| Tools/accounting | Native journal and independent outputs | SDK pre/post/events and independent outputs could reconcile counts; native demonstration blocked |
| Identity/isolation | Existing ACA authenticated route and boundary | Must use that same route/authority/guest policy; controller-user auth is not parity |

[SDK events][sdk-events] and [telemetry][sdk-otel] support request correlation
and usage fields. The installed `AssistantUsageData` exposes `api_endpoint`,
`input_tokens`, `output_tokens`, `cache_read_tokens`, `reasoning_tokens`,
`api_call_id` and `response_model`, among others. This is API availability,
not measured token telemetry.

Automatic/manual SDK compaction can dispatch additional model calls without an
additional `assistant.usage` event. Future accounting must include all model HTTP
requests and provider usage/diagnostics, including compaction and retries.
Neither unknown native costs nor missing events justify zero-dollar inference.
Any future OTel evidence must remain local/content-minimized under current
egress policy. No OTel endpoint was added.

## Part B.7: licensing and GitHub authentication

**Documented:** the [SDK FAQ][sdk-readme] exempts BYOK from the Copilot-subscription
requirement and permits no GitHub authentication. The SDK source has an
[MIT license][sdk-license]. The native CLI/runtime has
[separate license terms][cli-license], including conditions for redistributing
unmodified runtime copies and retaining notices. SDK MIT licensing does not
relicense that binary.

**Observed:** private runtime home, GitHub-token exclusion,
`use_logged_in_user=False`, offline configuration and disabled built-in GitHub
MCP integrations allowed startup, session creation and gateway requests without
a GitHub login prompt. Successful inference without GitHub auth remains blocked
by gateway authorization; no subscription entitlement check was independently
performed.

The tagged README's older "BYOK key-based only" note conflicts with the specific
BYOK bearer-callback reference and installed implementation. The actual probe
invoked that callback and forwarded an Entra bearer credential. This verifies
bearer transport, not successful authorization or a complete workflow.

## Proposed configuration and decision

**Design only; not implemented in the sandbox or benchmark controller:**

1. Prestage the pinned SDK and complete approved Linux runtime offline; launch
   it by explicit path over local stdio inside the existing ACA guest.
2. Use a singular OpenAI-compatible provider, HTTP Responses only, canonical
   `gpt-6.1-sol`, wire alias `gpt-6.1-sol-phase3`, and the existing authenticated
   sandbox gateway route. Preserve the existing workload authority.
3. Disable GitHub login/fallback, external discovery, MCP/web/plugins/subagents
   not required by the agreed tool set, and external telemetry. Verify actual
   native tools and all model/background paths, rather than assuming filters
   cover every runtime activity.
4. Preserve native local tools and use the exact existing lease/bridge/verifier
   contract for business capabilities. Fail closed on integration errors;
   never treat a hook return alone as authority.
5. In a separately approved follow-up, demonstrate successful model identity,
   native allow/deny/error behavior, offline same-guest operation and complete
   artifact/accounting round-trip before any benchmark. Agree run-level
   inference/resource budgets without touching frozen evaluation inputs.

BYOK and the architectural pieces are documented, but this evidence is **not
permission to start the comparison**. Missing runtime authorization and the
unverified native/sandbox coverage prevent a feasibility pass.

## Local validation and exclusions

| Check | Final result |
|---|---|
| Full core `python -m pytest -q`, including SDK, Phase 3 and evaluation tests | **259 passed, 7 skipped** |
| Documented isolated MAF/governance selector | **27 passed**, two existing MCP ping deprecation warnings |
| Offline retained catalog/bindings | **28 entries**, 0 errors, 25 warnings; structurally valid, schema only |
| Offline synthetic catalog | **1,000 entries**, 0 errors, 800 warnings; structurally valid, schema only |
| Ruff check | Passed |
| Ruff format check | **136 files already formatted** |
| New host-probe guard tests, included in core | **19 passed**; not native-hook proof |
| Original freeze | Passed; fixture tree `b32d297c621cb79f99aa167d61f3f73f588c0307d32900a47fd533b6627ab14e` |
| V2 freeze | Passed; hidden-test hash `49790d86ee23f5774afcad3505c5ac8b7d60bdff6b028fa98600cd5eb8899f72` |

The initial two freeze-related core failures were resolved solely by the
controller relocation described above. No protected check was changed.
Catalog warnings are reported, not suppressed or interpreted as production
readiness.

Raw SDK runtime state, scratch files, failed-probe traces, gateway bindings and
freeze outputs remain ignored under
`.artifacts\agent-boundary\copilot-sdk-spike`. Existing FH/CP raw artifacts remain
private and unchanged. The unrelated untracked validation brief was not read,
staged or modified. The historical benchmark controller and new benchmark
attempts were not run; the local regression suites above were executed.

[sdk-byok]: https://github.com/microsoft/copilot-sdk/blob/v1.0.31/docs/auth/byok.md
[sdk-pre]: https://github.com/microsoft/copilot-sdk/blob/v1.0.31/docs/hooks/pre-tool-use.md
[sdk-hooks]: https://github.com/microsoft/copilot-sdk/blob/v1.0.31/docs/hooks/hooks-overview.md
[sdk-session]: https://github.com/microsoft/copilot-sdk/blob/15de061c7c871e34698a74e353e9afbf0250a1a3/python/copilot/session.py#L4187-L4269
[sdk-bundle]: https://github.com/microsoft/copilot-sdk/blob/v1.0.31/docs/setup/bundled-cli.md
[sdk-events]: https://github.com/microsoft/copilot-sdk/blob/v1.0.31/docs/features/streaming-events.md
[sdk-otel]: https://github.com/microsoft/copilot-sdk/blob/v1.0.31/docs/observability/opentelemetry.md
[sdk-readme]: https://github.com/microsoft/copilot-sdk/blob/v1.0.31/README.md#faq
[sdk-license]: https://github.com/microsoft/copilot-sdk/blob/v1.0.31/LICENSE
[cli-license]: https://github.com/github/copilot-cli/blob/main/LICENSE.md
