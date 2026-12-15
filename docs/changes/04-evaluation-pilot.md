# Phase 3: A/B/C pilot prerequisite stop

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
