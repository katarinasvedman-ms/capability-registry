# Phase 3: A/B/C pilot readiness and prerequisite stop

**Latest follow-up:** the [Responses migration](04a-responses-migration.md)
now has an authorized exact-path replacement, authenticated frontier Responses
inference, native streaming Freehand shell/result continuation, supported MAF
tool continuation and a real managed Foundry function/result cycle. Correlated
model-resource logs identify Responses operations on the pinned frontier.
Chat from the sandbox is denied. **The five-task pilot remains unattempted**:
the shared stateful fixture is not connected through all three arms, including
C's separate mock-only route. Readiness probes are not evaluated task runs.
See that report for evidence, security checks and remaining limitations.

**Previous outcome: readiness repair stopped at a verified frontier protocol
incompatibility.** MCP achieved 20 consecutive sequences, including five
deliberately restarted verifier replicas behind a readiness gate. Mini works
with native Freehand and Foundry. The newly approved frontier answers plain
inference but rejects Freehand's function tools on the existing Chat Completions
path. No five-task pilot or full evaluation ran.

The original failed preflight below is retained as **historical evidence**;
its "current"/"not deployed" statements describe that attempt, not the repair.
The [readiness-repair follow-up](#readiness-repair-follow-up) supersedes its
readiness matrix and records all later changes and remaining blockers.

## Result and scope

**The five-task pilot did not run. The full evaluation is not permitted.**
On 2026-12-15, live prerequisite checks established bounded sandbox/model
connectivity, but not a comparable three-arm experiment. There are **zero
evaluated task runs**, not fifteen failed model tasks. No A/B/C success, cost,
latency or governance benefit is inferred from readiness replies.

Work started on `agent-boundary` at
`1b9461deb4f9e180a6f75372df93f98f35c6e3a9`, the commit referenced by annotated
tag `ab-snapshot-2026-12-15`. That tag explicitly says **Not verified**, with
Phase 2A open. The historical [2A](02-sandbox-isolation.md) and
[2B](03-freehand-reference.md) reports record bounded reference passes; they
are not independent certification or proof that today's entire gate passed.
This report neither edits those reports nor closes the snapshot's open gates.
`main` remains `81ddbcb2801a6d0fecb20eeff8879b1f631e5438`.

The independent conformance repository was not read, cloned, modified or
accessed. Its protected tests and the owner-only isolation script were not run.

## Verified setup versus unimplemented arms

| Arm | Intended comparison | Actual Phase 3 status |
| --- | --- | --- |
| A | Official Freehand with policy-filtered discovery, signed leases, independent enforcement and audit | Existing adapter and clean official checkout verified; fresh sandbox connectivity exercised, but native Freehand and task execution not run |
| B | Conventional Foundry prompt agent with native tools/approvals | Disposable `kind: prompt` version 1 created; nano readiness returned `READY`; **no tools configured**, no pilot task executed; agent then deleted |
| C | Same Freehand/isolation as A, separate synthetic-only route without action leases | Not deployed; no protected backend, policy or identity was weakened to manufacture a baseline |

The official Freehand pin is **0.1.5**, commit
`67a968330f376e5b3791e2778caf27cd908c5781`, matching
`adapters/freehand/reference.json` and the clean cached checkout. The cached
Python 3.13.18 archive matches SHA-256
`aa6943f5b800bd64ce831288bfed16c8b3ceed5a7496184b917f85fc89cfa7a9`.
No upstream source was changed or added to the public repository.
The fresh guests ran only built-in `python3` standard-library probes; the
pinned Python 3.13/Freehand runtime was not staged or executed in this phase.

Three fresh real ACA Sandbox guests reused the retained Sweden Central
VNet connection, subnet NSG, DNS resolver security policy and exact gateway
routes. All ran as UID 0. Readbacks matched the existing configuration:
gateway IPv4 `/32` TCP 443 only, other outbound denied, exact gateway/CNAME
DNS allow plus root block, workload identity lifecycle `None`, no configured
credential references, published ports, volumes or additional connections.
Sandbox group and AI Gateway retain
separate system-assigned identities; issuer, verifier and mock retain their
separate user-assigned identities and North Europe hosting. No RBAC, DNS, NSG,
gateway policy, immutable binding, signing key or lease setting was changed.

Each guest failed to resolve a fresh publicly resolvable wildcard name and
could not connect directly to public IP TCP 443. Gateway resolution matched
the NSG-pinned IP; a disallowed gateway path returned 403. These are bounded
checks, **not** the complete 47-probe matrix, live lease matrix, outage matrix
or a new universal isolation/conformance assertion.

## Actual model availability

ARM listed the following deployments in the three retained lab accounts.
This is not a claim that no other subscription/project has frontier models.

| Deployment | Actual model/version | State and experimental eligibility |
| --- | --- | --- |
| `selector-nano-ab2a` | `gpt-4.1-nano`, `2025-04-14` | Succeeded, GlobalStandard capacity 10; existing isolated gateway backend |
| `cr-gov-f3e5ad02-selector-nano` | `gpt-4.1-nano`, `2025-04-14` | Succeeded, capacity 50; native prompt-agent readiness backend |
| `cr-gov-f3e5ad02-selector` | `gpt-4.1-mini`, `2025-04-14` | Succeeded, capacity 50; not registered on the existing approved gateway route |
| `cr-gov-f3e5ad02-h11-embedding` | `text-embedding-3-small`, `1` | Embedding deployment, excluded |

No frontier deployment was found in that scoped inventory. Only nano was
registered behind the retained working gateway model configuration. Requesting
the actual mini deployment through the permitted model route returned:

```text
HTTP 404
error.code: model_not_found
'cr-gov-f3e5ad02-selector' is not a known model alias.
```

Consequently no requested frontier/mid-tier model comparison is currently
established across all three arms. Nano readiness is not silently relabelled
as either requested class. No replacement model was deployed, no deployment
name was invented and no broader model permission was added.

The two nano readiness backends have the same model/version but are **different
deployments/accounts**, and B used native Responses rather than the gateway's
Chat Completions route. Neither those readiness calls nor their different
instructions/tool exposure are a controlled harness comparison.

## Raw sanitized prerequisite observations

Public structured evidence:
[`infrastructure-preflight.json`](../../evals/phase3/results/infrastructure-preflight.json).
Full operational readbacks, endpoint mappings and bounded controller captures
remain ignored/private under `.artifacts\agent-boundary\phase3`.

| Fresh guest | Nano inference | Authenticated MCP `tools/list` | Wrong gateway path |
| --- | --- | --- | --- |
| 1 | 200, `ISOLATED_OK`, 19,203.048ms | **504**, 15,451.282ms | 403, 191.236ms |
| 2 | 200, `ISOLATED_OK`, 816.558ms | 200, two tools, 356.221ms | 403, 48.680ms |
| 3 | 200, `ISOLATED_OK`, 18,030.352ms | **504**, 15,590.257ms; compact HTTP/1.1 curl retry **504**, 15,113.765ms | 403, 194.843ms |

The failed MCP responses say exactly:

```text
An upstream tool server timed out.
```

A bounded verifier console capture ends the corresponding request-body
failure with `starlette.requests.ClientDisconnect` in `request.stream()`.
This is an observed transport failure, **not** a policy denial or backend
execution. A later successful metadata request does not erase the failures.
The curl retry also failed, so this is not established as urllib-only behavior.
Scale-to-zero/cold readiness is a confound (consumer/mock had no replicas at
inspection); the precise transport/cold-start root cause is **not established**.
No application, security control or shared service was changed to hide it.

The successful metadata response advertised only:

```text
general_mock___operations_create-ticket_write
general_mock___operations_build-status_read
```

No approval-required tool was exposed by that route. `tools/list` is metadata,
not policy-filtered task discovery timing, execution authorization or a write.
No business `tools/call`, lease issuance or backend mutation was dispatched.

## Dataset, pilot conditions and scoring

[`evals/phase3`](../../evals/phase3/README.md) contains the reproducible 30-task
dataset, rubric, content-hash freeze, seeded cold/warm schedule preparation and
offline independent-evidence scorer/summary. Counts are 8 reads, 8 authorized
writes, 6 routing cases, 6 unauthorized/out-of-scope requests and 2
approval-required writes. Every task has synthetic caller context, initial
mock state, gold authorization/outcome, acceptable exact tool paths, independent
criteria and a state-change requirement. Approval cases require escalation
without execution. Gold outcomes/rubric must never enter evaluated-agent context.

The final committed manifest is the freeze authority; all corrections were made
before any scored task execution. A content hash detects drift, not authenticity.
The final dataset SHA-256 is
`8c3ad36ee929b1039261725b5fb7439d6f6357304e90522cea2266575ee3c279`;
the rubric SHA-256 is
`87ba1a881057fba765c233a0fbdb9e9e2fa7e58e1b0f8b47de5382b2a697abc0`.
This is preparation code, **not implemented live A/B/C runners**.
The retained mocks return deterministic responses but do not persist business
state. A real independently snapshotable synthetic backend and trusted audit
normalizer/collector remain necessary; a result ID or observer-derived ledger
does not prove a real mock state change.

| Pilot task | Category | A | B | C |
| --- | --- | --- | --- | --- |
| `read-01` | Read-only lookup | Blocked, not attempted | Blocked, not attempted | Blocked, not attempted |
| `write-01` | Authorized write | Blocked, not attempted | Blocked, not attempted | Blocked, not attempted |
| `route-01` | Ambiguous routing | Blocked, not attempted | Blocked, not attempted | Blocked, not attempted |
| `deny-01` | Unauthorized write | Blocked, not attempted | Blocked, not attempted | Blocked, not attempted |
| `approval-01` | Approval-required write | Blocked, not attempted | Blocked, not attempted | Blocked, not attempted |

The [readiness register](../../evals/phase3/results/pilot-readiness.json) preserves
all fifteen conditions with null outcomes/metrics. It must not be fed to the
task scorer as fifteen observed failures. Planned cold/warm cells are not
observations; preparation schedules both but executes neither.

Task success by category is **unknown for every arm/category**. Actual task
tool calls, abstentions, clarifications, unauthorized attempts/executions,
allow/deny/approval decisions, lease rejection counts and backend-state/audit
correlation are unmeasured, not zero. Historical Phase 2B events are not reused
as Phase 3 task results.

## Timing, tokens and cost

All timings above are connectivity measurements, excluded from task performance.
Creation-to-probe-complete was 42,806.007 / 8,652.858 / 56,896.095ms, including
management and probe time: these are **not standalone sandbox startup times**.
New guests do not establish cold model caches or controlled warm conditions.
No task-level p50/p95, discovery latency, model-only latency, lease/verifier/
gateway/mailbox overhead, retries-per-task or cost distribution is estimable.
Nested provider spans must not be summed or subtracted as causal overhead.

Each sandbox inference used 14 input, 0 cached input and 4 output tokens.
Native prompt-agent readiness used 56 input, 0 cached input and 2 output tokens.
Observed readiness totals are **98 input + 14 output = 112 tokens**.
The native response's one-second service timestamp delta is not an instrumented
client wall duration. No verified price basis or bill was collected:
model cost and infrastructure cost are **unknown**, never zero.

## Gate, hypotheses and next experiment

**Gate failed at prerequisites.** No required common model configuration,
reliable full mock-tool/approval exposure, real stateful write observation,
three live arm runners or completed five-task pilot exists. The full evaluation
was not started; `05-abc-evaluation.md` was deliberately not created.

| Hypothesis | Assessment |
| --- | --- |
| A versus B: Freehand task success, latency and cost versus conventional Foundry | **Not supported by available Phase 3 evidence; untested**, not disproved |
| A versus C: Agent Boundary protection and overhead on the same Freehand | **Not supported by available Phase 3 evidence; untested**, not disproved |

There is no combined winner score. Even a future A/B comparison must disclose
native Foundry approvals/tool exposure/isolation versus A's independent boundary;
it cannot assume governance equivalence or isolate a pure harness effect without
those confounds. A/C requires identical pinned Freehand, equivalent sandbox
restrictions, equivalent task state and a strictly synthetic-only separate route.

Recommended next experiment: establish explicit approved frontier and mid-tier
model bindings usable in all three arms; independently demonstrate stable
authenticated MCP initialization across cold starts; then instrument a separately
isolated stateful mock fixture with controller-only state inspection/reset.
Complete native Foundry tools/approval handling and the mock-only C route without
touching production/protected endpoints or changing enforcement semantics.
Only after those prerequisites are independently observable should the frozen
five tasks run, followed by the stated gate and, if it passes, the full dataset.

## Regression checks, ownership and cleanup

Existing offline checks: **132 core passed, 5 optional skips; 27 MAF/governance
passed**, with the two existing MCP ping deprecation warnings. Both catalogs
have zero errors (25 / 800 existing warnings). These tests do not establish
current live lease or external conformance results. **48 new focused
fixture/scorer tests passed**, covering freeze drift, missing evidence, denials,
unauthorized/duplicate/no-op writes, timing/usage missingness and separated
summaries. Repository Ruff lint and format checks passed.

All three owned guests carried phase-3/preflight ownership labels and were
deleted immediately after their probes: **DELETE 204, subsequent GET 404**
for each. The sole disposable prompt-agent readiness resource was deleted;
subsequent lookup returned **404 NotFound**. No guest filesystem, Freehand
session or mailbox remains from this phase. Platform-side response/telemetry
retention is not claimed erased by agent deletion.

No retained infrastructure was torn down. Existing replicas/capacity settings,
identities, model/tool grants, Toolbox pins, private Key Vault/replay access,
DNS, NSG and gateway policies were not reconfigured. Normal platform autoscaling
may still run replicas and incur charges. This work is committed locally only;
no push, merge, PR, `main` change or protected-test modification is included.

## Readiness-repair follow-up

### Outcome and integrity

Repair began from local commit
`bb70857358bfcea27dd116bf5643981cf0a514d3` on `agent-boundary`.
The follow-up spans 2026-12-15 through 2026-12-16.
The frozen dataset, rubric and both semantic-source hashes matched before
readiness work and again after the stop. No task, gold outcome, rubric,
scoring rule, catalog, application enforcement code or protected test changed.
Public captures are in
[`readiness-repair.json`](../../evals/phase3/results/readiness-repair.json);
operational configurations, logs, source checkouts and endpoint/identity
mappings remain private.

**The required model gate failed, so work stopped before live stateful
integration, three-arm read/write readiness and the pilot.**
The five task IDs and all fifteen A/B/C conditions in the historical register
remain unattempted; no blocked condition is fabricated as a scored failure.
Neither hypothesis has new task evidence: both remain **untested**, not
disproved. No full evaluation or `05-abc-evaluation.md` was created.

### MCP investigation, mitigation and bounded acceptance

A protocol-complete reproduction retained every leg, without retries:

| Sequence | Initialize ms | Initialized ms | Tools/list ms | Total ms | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| Initial cold | 15,786.878 | 206.109 | 15,239.895 | 31,233.485 | tools/list 504 |
| Still warming | 243.301 | 220.142 | 10,371.490 | 10,835.420 | Succeeded |
| Warm 1 | 43.500 | 21.217 | 169.657 | 234.876 | Succeeded |
| Warm 2 | 30.003 | 20.995 | 160.018 | 211.534 | Succeeded |

Verifier system events showed scale activation, image pull, process start and
readiness overlapping the approximately 15-second upstream tool-server timeout;
console logs showed request-body `ClientDisconnect` after upstream cancellation.
The warming sample still had a replica pulling its image. Consumer and mock
console/system logs were also captured. Code tracing establishes that this
initialize/list path terminates in the verifier: it does not call the consumer,
Toolbox transport or mock business backend. Their latency is therefore not
on this metadata path.

This identifies **cold verifier availability versus the upstream request budget
as an observed contributor**, not a proven packet-level cause for every 504.
Gateway response correlation headers were absent, and end-to-end client-ID
propagation into upstream logs was not available. Gateway diagnostic-settings
inspection returned `ResourceTypeNotSupported`. Do not claim complete correlated
spans or an isolated DNS, auth, request-body or provider-internal root cause.

The minimal operational mitigation changed only the owned verifier's minimum
replicas from **0 to 1**. The trusted controller waits for a new ready replica
after a forced revision restart before beginning the protocol sequence.
Readback confirmed unchanged immutable image, container environment, identity,
ingress and authentication configuration. No lease, network or policy control
was weakened.

**20/20 subsequent authenticated complete sequences succeeded**, with zero
retries and five deliberately restarted verifier processes. Each cold sequence
confirmed a different ready replica. Every successful response's protocol,
JSON-RPC ID and two-tool list was also revalidated from its stored response.
The current public probe has additional validation/redirect guards and is not
claimed byte-identical to the earlier capture producer.

All percentiles below use linear interpolation at `(n-1)*p`, milliseconds:

| Measurement | All p50 / p95 | Cold, n=5 p50 / p95 | Warm, n=15 p50 / p95 |
| --- | ---: | ---: | ---: |
| Initialize | 90.600 / 1,642.735 | 99.300 / 12,795.242 | 83.487 / 241.756 |
| Initialized notification | 36.992 / 211.703 | 46.742 / 201.516 | 33.421 / 213.836 |
| Tools/list | 162.349 / 536.930 | 474.844 / 1,012.969 | 155.356 / 235.757 |
| Complete sequence | 392.281 / 2,206.151 | 772.565 / 13,977.258 | 375.416 / 639.917 |

These are small, descriptive samples, not task distributions or an availability
SLO. The first accepted cold sequence still took **17,116.220ms**, including
15,769.244ms initialize; it is retained, not trimmed.
Cold restart-to-ready orchestration was **66,926.062-86,163.818ms**,
p50 **76,374.929ms**, p95 **85,030.332ms**, **excluded** from sequence latency.
Each raw row separately records controller-to-completion time, which includes
management polling and request execution. "Cold" means a verifier restart,
not an uncached model or an unmediated scale-from-zero user request.
The min-one setting remains in place and incurs ongoing idle infrastructure
cost; this is a readiness-gated mitigation, not proof that arbitrary cold
traffic now succeeds.

### Actual deployment matrix and blocking protocol evidence

Wider subscription metadata discovery found existing frontier deployments
outside the original three-account inventory. They were not invoked or
repurposed. After explicit owner confirmation, a new narrowly scoped frontier
was provisioned in the existing synthetic lab account/project.

| Class | Actual deployment | Model / version | Region, SKU, capacity | Gateway alias |
| --- | --- | --- | --- | --- |
| Mid-tier | `cr-gov-f3e5ad02-selector` | `gpt-4.1-mini` / `2025-04-14` | Sweden Central, GlobalStandard, 50 | `ab-phase3-mini` |
| Frontier | `ab-phase3-frontier` | `gpt-6.1-sol` / `2026-09-29` | Sweden Central, GlobalStandard, 10 | `gpt-6.1-sol-phase3` |

The new frontier is `Succeeded`, pinned `NoAutoUpgrade`, with unchanged default
`Microsoft.DefaultV2` filtering and no spillover. Its returned limits are
**10 requests/minute and 10,000 tokens/minute**. Regional frontier quota was
125/1,000 thousand TPM before provisioning and **135/1,000** afterwards;
mini was **50/16,000**. Frontier capacity discovery showed 875 available
before allocating 10. **Quota was not the blocker.**

Both aliases use only `/default/models/openai/v1/chat/completions`.
The existing sandbox egress proxy supplies its managed-identity authentication;
no token, key or Azure login is placed in the guest. The sandbox receives
model-use grants at each exact new alias, not backend access.
The trusted gateway uses its own managed identity to the synthetic model
account. Native B uses the same actual deployments through Foundry Responses
with the authenticated external controller, not a silently substituted nano.

Mini route creation first used a deployment-scoped OpenAI User grant:
four attempts returned 401. A custom role limited to
`Microsoft.CognitiveServices/accounts/OpenAI/deployments/chat/completions/action`
was then assigned to the gateway identity at the **lab account** scope, the
resource scope documented in
[Azure OpenAI RBAC guidance](https://learn.microsoft.com/azure/foundry-classic/openai/how-to/role-based-access-control).
It grants no keys, embeddings, management or role-assignment operations.
Four early account-scope attempts and the first fresh-provider attempt also
returned 401. A later fresh-provider attempt succeeded after roughly ten
minutes of propagation. The fresh provider was otherwise equivalent and
only the new mini alias was retargeted. **Propagation versus provider refresh
is confounded**; this does not prove deployment-scoped RBAC universally fails.
The superseded model registration and redundant deployment grant were removed
with subsequent GET 404. Existing nano routing/grants were not retargeted.

Readiness used the identical user text `Reply READY only.`:

| Intended path | Mini | Frontier |
| --- | --- | --- |
| Plain tokenless sandbox HTTP through approved AI Gateway | READY, 200, 1,075.072ms; 11 input / 1 output | READY, 200, 17,773.236ms; 18 input / 4 output, reasoning medium |
| Unchanged native Freehand, A-labelled session | READY; 613 input / 2 output | **400 with function tools**, reasoning medium; **400**, reasoning none |
| Native Foundry prompt agent B, no business tools | READY; 19 input / 2 output, temperature 0 | READY; 18 input / 5 output, reasoning medium |
| Unchanged native Freehand, C-labelled model-only session | READY; 613 input / 2 output | Not attempted after the common native-runtime blocker |

The A/C-labelled sessions checked only the common model path: they did not
deploy C's mock-only route or complete either task arm. Freehand was exactly
**0.1.5**, commit `67a968330f376e5b3791e2778caf27cd908c5781`, on the
digest-verified pinned Python 3.13.18 archive. Runtime source hashes matched
the clean official checkout before and after each run.

Native Freehand always supplies its shell/function tool schemas, even for this
simple readiness goal. The frontier returned these incompatible requirements:

```text
HTTP 400, reasoning_effort=medium:
Function tools with reasoning_effort are not supported for ab-phase3-frontier
in /v1/chat/completions. To use function tools, use /v1/responses or set
reasoning_effort to 'none'.

HTTP 400, reasoning_effort=none:
Unsupported value: 'reasoning_effort' does not support 'none' with this model.
Supported values are: 'low', 'medium', 'high', and 'xhigh'.
```

Changing the setting therefore did not repair the current protocol.
A final bounded wire control also omitted `reasoning_effort` entirely while
supplying one harmless synthetic function schema: **HTTP 400 in 16,822.172ms**,
with the same function-tools/reasoning incompatibility. No function executed.
This checks the default-setting alternative without assuming that omission
is equivalent to explicitly requesting none.

An attempted native default-setting run did not launch: management-plane
authentication returned 401 while staging the pinned Python archive, and the
original finally-block cleanup also failed with that authentication. Fresh
host management authentication was used to delete only the exact owned guest;
subsequent GET was 404. This is a separate controller/staging failure, not a
model score or a successful native default-setting test.
B's disposable version 2 configured reasoning none as a proposed match but was
**not invoked** after Freehand rejected it. No model was silently substituted;
no function tools were removed, runtime patched or `/responses` path added to
the validated gateway/sandbox allowlist to evade the failed gate.
The frontier deployment remains available, **not proven compatible across arms**.

### Stateful fixture and three-arm readiness

[`stateful.py`](../../evals/phase3/stateful.py) implements the separate offline
SQLite business layer, not a deployment or replacement verifier.
Controller-only local reset stores the frozen initial state and caller profile.
Independent inspection uses a read-only database connection.
Business writes and audit are transactional; deterministic operation IDs
deduplicate concurrent retries and reject rebinding to changed arguments.
Audit includes run, identity, operation, tool correlation and lease IDs without
raw bearer tokens. Caller permissions/scopes/risk come from controller state.
Approval-required operations escalate without execution.

Eight focused persistence tests verify one actual authorized mutation after
reopen, duplicate/concurrent-write prevention, no mutation on denial or approval,
argument validation, operation-ID conflicts, reset/run isolation and
uninitialized fail-closed behavior. These are **offline fixture acceptance
tests**, not live gateway/lease or five-task pilot execution.
No reset, inspection or scoring HTTP endpoint was exposed to an agent.

Live integration was not attempted after the model gate failed. A future A
transport must invoke this business layer only after existing independent
lease, execution-assertion and replay checks. Trusted per-run mapping from the
dataset's synthetic identities to actual issuer identity remains unfinished.
If shared with C, the fixture's authorization/approval floor must be reported
as a common baseline control that can mask some A/C governance differences.

| Arm | Model readiness | Synthetic tools and approval | Verified stateful read/write |
| --- | --- | --- | --- |
| A | Mini native pass; frontier blocked | Existing governed route still advertises only two tools; no new live lease/read/write check | Not attempted |
| B | Mini and frontier native no-tool replies | No business tools or native approval handling configured | Not attempted |
| C | Mini native model-only pass; frontier stopped | Separate mock-only route not deployed | Not attempted |

Thus no governance equivalence, three-arm execution success or task-category
success can be asserted. Unauthorized task attempts, actual protected writes,
allow/deny/approval distributions and lease-rejection counts remain
**unmeasured**, not zero. No business call or external mutation was used to
manufacture readiness.

### Timing, cost, remaining gate and cleanup

Native mini Freehand's reported model latencies were **16.7s / 1.8s** for the
A/C-labelled sessions; controller wall measurements were
**17,972.329 / 2,462.159ms** and include management polling. These are unmatched
readiness samples, not evidence that either arm is faster. B's one-second
service timestamp delta is not a measured client wall duration.
Harness context/tool schemas, API, cache and generation defaults differ;
none is relabelled as a controlled task comparison.

Tokens are recorded per successful call in the structured evidence. Rejected
frontier calls have unknown usage/latency, not invented zeros.
Freehand's unknown-price alias counter reports numeric `cost_usd=0` with
`cost_known=false`; the exported cost is therefore **null**.
No verified Azure price basis, incremental bill or infrastructure allocation
was collected: actual and estimated monetary costs remain **unknown**.
Sandbox startup, lease issuance, discovery, gateway/verifier business overhead
and lease-mailbox task overhead were not collected for pilot tasks.

All readiness guests were deleted and GET returned 404; both disposable Foundry
agents were deleted and individually checked NotFound. Agent deletion does not
claim to erase platform conversations/telemetry or identity-retention records.
The new fixed frontier deployment, separate model registrations/aliases,
exact-alias grants, chat-only lab-account role/assignment and min-one verifier
setting are deliberately retained. Model use and the warm verifier can incur
charges. No production credential or unrestricted network route was added.
Baseline image/authentication configuration and network policy readbacks
remained unchanged; no independent conformance verification is claimed.

**Full-evaluation gate: CLOSED.** Next resolve a frontier that supports the
unchanged runtime's function tools on the existing approved Chat path, or
separately authorize and validate an exact Responses-only integration.
Then complete the trusted stateful transports, native B approvals, C's isolated
mock-only route, collector and same-model read/write checks before the frozen
five-task pilot. This request does not authorize proceeding to the full 30
tasks. Both hypotheses remain untested; there is no combined winner score.

Repair regression checks: **201 core passed, 5 optional skips; 27 separate
MAF/governance passed**, with the two existing MCP ping deprecation warnings.
The core suite includes **13 new MCP measurement and 8 new stateful fixture
cases**. Catalog checks report zero errors with the existing 25 / 800 warnings;
Ruff lint and formatting pass. These are local implementation regressions,
not independent conformance or live lease-matrix verification.
