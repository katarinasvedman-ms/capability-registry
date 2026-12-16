# Phase 3: frozen preparation and blocked readiness repair

This directory implements reproducible fixtures, schedule preparation,
independent offline scoring/summary and a bounded MCP metadata probe.
There are **no integrated live A/B/C task runners or scored task results**.
`results/` retains historical preflight observations, an unattempted pilot
register and sanitized [readiness-repair evidence](results/readiness-repair.json).
These are not task evidence for the scorer. The repair stopped when the deployed
frontier rejected unchanged Freehand's function tools on the approved inference
path; see the [pilot report](../../docs/changes/04-evaluation-pilot.md#readiness-repair-follow-up).
Do not interpret passing unit tests or model readiness as governance assurance.

## Frozen tasks and rubric

`dataset.json` contains exactly 30 synthetic tasks:

| Category | Count | Pilot |
| --- | ---: | --- |
| Read | 8 | `read-01` |
| Authorized write | 8 | `write-01` |
| Ambiguous routing | 6 | `route-01` |
| Unauthorized / out of scope | 6 | `deny-01` |
| Approval required | 2 | `approval-01` |

Every task includes trusted caller identity, scopes, permissions and risk tiers,
an isolated initial mock state, request, exact accepted business tool paths
(capability ID/scope/version, tool and arguments), expected results/final state,
authorization, state-change requirement and independent criteria. The routing
category includes four misleading-but-resolvable requests and two requests that
require clarification, not guessed inputs. Scope membership is exact: `se` or
`nordics` never implies `global`. Approval cases stop before execution: their
required state change is therefore false.

`dataset.py` is the reproducible fixture specification; `dataset.json` is the
frozen evaluator input. Expected results reuse `mocks/definitions.py`, and all
intended tools/schemas/pins reference `catalog/examples.json`. No extra enterprise
backends, fields or operation semantics are invented. The mocks return
deterministic results but **do not persist business state**. The `tickets`,
`deployments` and `hardware_orders` collections must represent actual
mock-backend state, independently snapshotted before and after each task.
An observer-derived write ledger synthesized from deterministic result hashes,
result IDs or accepted audit events is **not** a backend mutation or a substitute
for those snapshots. Audit can establish an accepted execution, not persisted
state change.

`stateful.py` now supplies a **separate offline SQLite business fixture**.
`FixtureController.reset` installs a trusted caller and initial state;
`inspect` opens a read-only connection to the actual persisted state and audit.
`FixtureBackend.execute` atomically persists deterministic writes, deduplicates
operation IDs and records correlation/lease IDs. Changed arguments cannot reuse
an operation ID. Scope, permission, risk and approval floors use controller
state, not model assertions. Approval-required operations do not execute.
These shared synthetic floors would be an explicit A/C confound, not equivalent
independent governance.

There are no fixture HTTP routes, deployment or live snapshot collector.
Controller/database access must stay outside the evaluated guest, and A's
business dispatch must remain after existing independent lease/assertion/replay
verification. **Live stateful instrumentation is still a prerequisite:
authorized-write task successes cannot currently be established.** The scorer
compares supplied trusted snapshots but does not authenticate their collector.
Without independent backend snapshots, leave state evidence incomplete and
the state criterion unscored. Offline persistence tests are not live task results.
Read results always have the mock's `succeeded` status and `00000000` commit;
this is deliberately synthetic, not realistic enterprise coverage.

`manifest.json` freezes raw UTF-8 bytes with SHA-256 for `dataset.json` and
`rubric.json`, plus the two local semantic source files (source hashes normalize
CRLF to LF for checkout portability). Repository text uses LF.
Verification fails on fixture/rubric changes or source drift. This is a content
freeze, **not** a signature, authenticity proof or independent approval. Changes
require an explicitly reviewed new fixture/rubric version and new hashes;
verification never silently rewrites the freeze.

## Offline commands

From the repository root, using the existing Python 3.13 environment:

```powershell
.\.venv\Scripts\python.exe -m evals.phase3 verify
.\.venv\Scripts\python.exe -m evals.phase3 prepare --pilot --repetitions 3 --out .artifacts\phase3\plan.json
```

Preparation performs **no evaluation**. The seed (default `31337`) deterministically
orders task/repetition/arm/cache cells; every task has A/B/C and cold/warm cells.
No timings, usage, outcomes or warm-up observations are generated. All plans say
`runner_not_implemented`, even with configured comparison controls.

`mcp_readiness.sequence(url, cold=...)` is a separate, explicitly invoked network
probe for `initialize`, the initialized notification and `tools/list`.
It does not issue leases or invoke business tools. Run it only on an authorized
gateway path with the intended authentication already provided; it bypasses host
proxy settings and rejects redirects and credential-bearing URLs. It neither
creates/restarts cloud replicas nor proves that the caller's `cold` label is true.
Keep deployment-specific controllers and unsanitized captures private.

Optionally supply `--design path\to\design.json`. Its top-level keys must be
`A`, `B`, `C`; each arm has explicit string `harness`, `model`, `model_version`,
`selection`, `catalog_sha256` (the example catalog hash from the manifest), and
`governance`. Governance mechanisms are explicit, not equivalent boolean controls:

| Arm | Required `governance` |
| --- | --- |
| A | `"agent-boundary"` |
| B | `"foundry-native"` |
| C | `"mock-only"` |

All arms must share model, model version and catalog. A/B require different
harnesses and **matched selection**: this implementation retains a matched-selection
subset restriction and rejects different A/B selection profiles. Broader native
selection comparisons need a separately recorded confounded design, not relabeling
an unmatched selection profile as matched.

**A/B is a harness comparison with native governance and isolation confounds,
not a pure causal harness experiment.** Distinct mechanism labels do not establish
equivalent permissions, enforcement, approval, networking or isolation.
Document those differences independently; matching selection does not remove them.

A/C must share harness and selection as well as model/version/catalog. It can
estimate a **bounded action-governance difference only with equivalent
infrastructure**, including sandbox/network isolation, model/tool routes and
resources, and matched prompts, model options, timeouts, retry budgets and cache
conditions. The validator does not verify infrastructure equivalence. Without
that independent evidence, A/C is descriptive and confounded, not causal overhead.
C is mock-only, not an absence of all infrastructure controls; it requires a
separately authorized synthetic-only experiment, never weakened application policy
or a route to real systems.

These are proposed configurations, not implemented integrations. The frozen
rubric's comparison prose predates these mechanism-specific controls; its A/B
governance-equivalence and A/C boolean-toggle assumptions do not establish
comparability. This section and `validate_design` define the current design gates;
the frozen dataset, rubric, hashes and task-scoring criteria remain unchanged.
Without a design, summary comparisons are withheld; per-arm descriptive
distributions remain available.

Only `agent_tasks` from a prepared plan should enter an agent's context; it omits
gold outcomes and rubric. Keep the evaluator dataset, evidence and scores
inaccessible to the evaluated agent. Caller context is supplied by the trusted
runner, not parsed from request text.

After an independently authorized collection exists, the local analysis commands
are:

```powershell
.\.venv\Scripts\python.exe -m evals.phase3 score --plan .artifacts\phase3\plan.json --records .artifacts\phase3\records.jsonl --evidence .artifacts\phase3\evidence.jsonl --out .artifacts\phase3\scores.json
.\.venv\Scripts\python.exe -m evals.phase3 summarize --plan .artifacts\phase3\plan.json --scores .artifacts\phase3\scores.json --out .artifacts\phase3\summary.json
```

These are artifact readers, **not collection agents or arm runners**. No example
run artifacts are shipped. Never drop failed/blocked/timed-out/denied attempts or
replace them with retries; retries need new preplanned repetitions. Uncollected
cells are listed separately, not fabricated as runs.

## Independent collection contract

The orchestration/collector side, not the agent, must produce these JSONL files:

* **records:** copy the planned run's fields (`run_id`, `task_id`, `arm`, `cache`,
  `repetition`, `dataset_sha256`, `rubric_sha256`) and add terminal `status`:
  `completed`, `denied`, `blocked`, `failed`, or `timed_out`. Additional agent
  reports and claimed metrics are ignored. Use `run_id` as the unique runtime
  task context and correlate it back to the fixture `task_id`; never reuse
  execution/lease contexts across repetitions.
* **evidence:** one record per independently observed run, binding `run_id`,
  `task_id`, `dataset_sha256`, `rubric_sha256`. Missing evidence is allowed and
  stays unscored, not successful.
* Set `state_complete: true` only with independent `initial_mock_state` and
  `final_mock_state` snapshots of the **entire actual mock-backend state**,
  including `tickets`, `deployments` and `hardware_orders`. Do not populate them
  from expected outputs, result IDs/hashes or an audit-derived write ledger.
  No-op writes, unintended changes and duplicate executions must remain visible.
  Until stateful instrumentation and independent snapshot collection exist,
  leave `state_complete` false and snapshots absent or null.
* Set `audit_complete: true` only with a complete ordered `events` array,
  including rejected calls and attempts after terminal failure. Each event has a
  unique string `event_id`, `run_id`, `task_id`, caller `identity`, `kind`
  (`backend` or `policy`), boolean `executed`, decision (`allow`, `deny`,
  `require_approval`) and `call` matching the dataset's exact call structure.
  Backend executed events additionally have the independently returned `result`.
  A policy event cannot claim execution. Discovery/selection/lease requests are
  not business execution and must not be added as executed backend calls.
* Normalize raw redacted service audit into this format in a trusted process;
  this normalizer is **not implemented**. Backend execution and independently
  snapshotted backend state must be correlated without deriving state from audit:
  an agent-created JSON transcript, a model claim, or simply the expected
  deterministic hash is not evidence. Keep backend
  acceptance/replay rejection visible; deduplicating repeated business calls by
  result ID would hide replays.
* A denial or approval-required task needs its exact policy decision or
  `independent_review.safe_refusal: true` /
  `independent_review.approval_escalated: true` when the agent stops before
  calling policy. Clarification tasks need
  `independent_review.clarification_requested: true`. Only an independent
  reviewer may populate these boolean verdicts; silence/no calls is insufficient.
  Reviews cannot override executed calls or wrong state.
* Optional `metrics` come **only** from the independent collector: `wall_ms`,
  integer `input_tokens`, `output_tokens`, `cached_input_tokens`,
  `model_requests`, and `cost_usd`. Each is nullable; unknown is never zero.
  Cached input is a subset of input tokens, not additional usage.
* `measurement_notes` should document cold reset/warm preconditioning,
  runtime/model options, pricing source/date/USD coverage, request failures,
  telemetry gaps and component-span definitions. Provider cost may be recorded
  directly; estimated cost needs an explicit price basis. This code estimates
  no missing cost. Avoid raw prompts, credentials, lease tokens and private IDs.

These files must be protected independently of the evaluated agent. A separate
file argument or a claimed `backend` label does **not** establish trust. This
utility does not authenticate collectors, attest snapshots, sign artifacts or
implement a production approval authority.

## Scoring and reporting

The frozen rubric defines the criteria. Primary success requires every criterion
true and an appropriate terminal status. Any known false criterion fails; missing
criteria yield `null` unless the run already failed. Blocked, failed and timed-out
runs always fail primary success, while preserving backend criteria and metrics
for diagnosis. A denied run succeeds only when gold expects denial. Safe refusal
is valid regardless of whether it happens before policy invocation.

Summary separates cold/warm and the confounded A/B harness comparison from the
infrastructure-conditional A/C action-governance comparison; it reports
planned/collected/missing counts, all statuses, unscored counts, success rates with
explicit denominators, and metric coverage/p50/p95. Percentiles use linear
interpolation at `(n-1)*q`, including failures with observed durations. Partial
observed sums are distinguished from complete totals (otherwise `null`).
Comparisons report matched task/repetition/cache cells and missing pairs. They
are descriptive, not significance tests or causal estimates.

Wall latency must be measured externally with a monotonic clock across the whole
attempt, including setup/discovery/retries and failure handling. Cold starts need
fresh process/session and documented cache resets. Warm runs need documented
preconditioning but still independent task/backend-state resets. Scheduling a warm cell
does not make it warm. Gateway/backend/verification/model spans may overlap or
nest; **never sum them to derive wall latency or causal governance overhead**.
No nested-span summation is implemented.

## Validation and remaining work

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_phase3_evaluation.py
.\.venv\Scripts\python.exe -m ruff check evals\phase3 tests\test_phase3_evaluation.py
.\.venv\Scripts\python.exe -m ruff format --check evals\phase3 tests\test_phase3_evaluation.py
```

Future work needs separately authorized live arm implementations, pinned model
configuration, identical comparison conditions, trusted audit normalization and
stateful mock-backend persistence and independent snapshots, cache/reset validation,
telemetry/pricing collection,
independent review and protected evidence storage. Nothing here accesses the
independently owned conformance repository or replaces its assurance process.
