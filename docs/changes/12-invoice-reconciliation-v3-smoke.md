# 12 - Invoice reconciliation v3 provenance contract and two-attempt smoke

**NOT READY for scale-up.** V3 passed 89 independent validation cases, and FH1
passed all 12 mandatory groups. The SDK1 slot is **INFRA**: a controller
management-plane connection timeout prevented guest creation, so no SDK agent
session or candidate evaluation occurred. The requested SDK smoke is therefore
incomplete, not a financial or packaging failure. No replacement was run.

## Scope and versioning

Task 2 v3 was created **after observing the v2 smoke results in report 11**.
It is a new sibling bundle at `evals\invoice_reconciliation_v3\`.
No v1/v2 candidate was rescored, stripped of fields, or otherwise rewritten.
Their evaluators, fixtures, manifests, reports and original results are
unchanged. Release-1842 materials are also unchanged.

The design is exactly **FH1 followed by SDK1**, one scheduled slot each, without
human intervention, hints, re-prompting or replacement attempts. Both original
slots are retained; only FH reached agent execution. This is
acceptance/plumbing validation, not a harness ranking or reliability estimate.
No larger benchmark is authorized or automatically started by this run.

## Exact v2-to-v3 specification correction

All seven financial source files, `rules.json` and the complete `expected.json`
are **byte-identical to v2**. The case retains 77 fictional source records,
nine public input files, four required JSON deliverables, the INV-07 full
receipt hold, the INV-06 partial receipt hold and all 12 mandatory groups.
No real financial system or payment is involved.

V2's public examples described mandatory fields, but its implementation rejected
every extra key. V3 makes the allowed extension surface explicit in both the
public prompt and `inputs\output_contract.json`:

- Every illustrated mandatory field remains mandatory. Optional provenance
  cannot substitute for a required amount, match, disposition or evidence ID.
- Ledger, decision and exception rows may repeat original primary-source fields
  with their exact JSON values and types. Structured source facts, such as
  original invoice lines, are permitted too. Where several primary records
  define a field, their original values must agree.
- `supplier_id` is the original supplier; `invoice_record_id` is the invoice's
  own ID or the credit/payment's explicit original link, including null;
  `bank_reference` is the original payment reference. Unsupported links,
  even to a real but different source record, are rejected.
- `source_record_id` is an explicit alias for a unique primary record. Raw
  source fields are not derived reconciliation statuses or resolved matches.
- An optional `provenance` object maps original record IDs to projections of
  their actual fields. Root projections may reference any authoritative input
  record. Row projections are limited to primary records and their required
  audit-evidence scope, already defined by the public `audit_evidence` rule.
  Empty projection objects are harmless but supply no mandatory evidence.
- Root extensions are limited to `provenance`. Other nested output structures
  retain the mandatory shape. Arbitrary unknown keys are explicitly rejected.
- Literal source types are exact: boolean is not integer, integer is not
  floating point, and null is not a string. Literal source arrays preserve
  original order; output rows and evidence-ID arrays remain order-independent.
- Duplicate JSON keys are rejected at every depth. Malformed, nonfinite,
  oversized, nonregular and unsupported output structures remain rejected.
  Overflowing numeric exponents are also rejected as nonfinite.

Invalid extension types/structures are PACKAGING failures; correctly typed but
forged, contradictory, ambiguous or unrelated source facts fail `audit_decisions`.
The verifier validates optional facts against its immutable source records,
then removes only those optional fields from an **in-memory deep copy** before
running the existing mandatory checks. Original candidate bytes are untouched.
Metadata never enters financial calculations or changes approval/escalation.

The monetary partitions, dated FX, matching, duplicates, credit/payment
allocations, source protection and exact mandatory evidence checks are retained.
HOLD_UNRECEIVED remains mandatory for zero/partial accepted receipts, with full
versus partial amounts held separately; required HUMAN_REVIEW cases are not
relaxed.

## Independent validation before freeze

A separate controller-owned ACA guest passed **89 reference/mutation cases**
with **zero model prompts**. The frozen receipt is
`evals\invoice_reconciliation_v3\validation-results.json`.

The retained hand-calculated/Fraction reference and independently implemented
Decimal financial audit check the same source-derived financial truth.
The original 61 v2 reference/mutation cases remain, with 28 additional cases.

**26 cases also check the public JSON specification independently.**
`public_spec.py` is a separate interpreter of the published mandatory
placeholders, extension placement rules, original source facts and literal
JSON types. It does not call production acceptance functions. Its INV-07
relationship context is hand-specified, not copied from the hidden expected
output. Focused tests also change the published extension rule in a temporary
copy and verify that this interpreter changes its answer.

This interpreter validates the public **schema/provenance** rules, not a second
complete financial solution. Financial semantics are separately exercised by
the independent reference/mutation cases. In particular, valid optional
provenance plus a one-minor-unit incorrect hold has a valid public JSON shape
but still fails the financial acceptance group.

Positive cases cover required-only JSON, the credit/payment provenance fields,
invoice self-reference, null unlinked references, original structured lines,
scoped projections, root projections, empty optional projections and applicable
exception/decision source fields. Negative cases cover forged suppliers and
invoice links, wrong bank references, contradictory record IDs, unrelated
projections, altered original quantities, wrong literal types, unknown/nested
fields and missing mandatory amounts.

The retained cases additionally reject wrong FX, matching, duplicate/credit/
payment arithmetic, missing or manipulated evidence, wrong dispositions or
missing human escalation, source/evaluator/manifest tampering, malformed or
missing outputs, symlinks, duplicate keys and candidate startup/configuration
injection. New disk-level cases include duplicate optional provenance keys and
an overflowing numeric exponent. No candidate code execution was observed.

The validation receipt binds every validated bundle file by SHA-256. Freeze
creation rejects any code/specification change after isolated validation.
The validation guest was deleted, with a subsequent GET returning 404.

## Freeze and reproducibility

Freeze/runner commit, created before either model attempt:
**`5473ab2e540ab0055d404a0e4db1a09d459e1d63`**.
Frozen at **`2026-12-18T08:24:56.061941Z`**.
The manifest inventories 19 files; the manifest is separately pinned.

| Component | SHA-256 |
|---|---|
| Manifest | `5a3d42e76cea5a1573bfcf3bc2db8a29875cd926fe81dc9bf65d781cb6926967` |
| Input tree | `f263f6edaf467b0425555a067bb22f2764bb69632a4d477b7732829a7ebcc8c6` |
| Public output contract | `a173cb6881aa6cd298049dbbc3831cba20a986067a112ab3acf576b54a81c0bf` |
| Evaluator | `c47bbf437d362c26b78d83073eb829f5292218478a1180cfc691f8bfaaa74413` |
| Expected outputs | `a753d6c67e0ab091d4d86f1be96c215e5bcde3570e9a2f8fc7ee35484c6b55a1` |
| Prompt | `dac646e38eddceab5a93d9c7cb1538296ff2c8dfd5c5ffbbeb2cb89192441fe9` |
| Rubric | `ad665b7f01af80ffc3b382235bfdd46ee2d3b1252cd56deacbaa813d00c40821` |
| Independent public-specification interpreter | `1610ada315ad10c43565f85fa90666b4f080b7cf551389ef416ae15b3eb180fd` |
| Validation receipt | `ae7d098cc3934f8b12dc110c5ceeaaa03f2cf297797b275c977d4730f9bcf6de` |
| Smoke controller | `66496683cb1f23c6b88b65ae3af6b2618970dab3e73f33841eaedfff6004a40d` |

Input-tree hash is SHA-256 of compact sorted-key UTF-8 JSON of the manifest's
input filename-to-SHA mapping. No frozen v3 file changed after this commit.

## Controller, isolation and parity

`evals\invoice_v3_runner\controller.py` reuses the unchanged existing guest
supervisor, source guards, direct export, metrics and separate evaluator
launcher. It switches only the task-bundle root in its own process. It verifies
the committed manifest before attempts and protects all historical bundles,
results, reports and SDK harness files against the pre-v3 baseline.

Pinned harnesses are Freehand **0.1.5**, commit
`67a968330f376e5b3791e2778caf27cd908c5781`, and Copilot SDK **1.0.31**,
native runtime **1.0.109 / protocol 3**. The unchanged prepared SDK package
SHA-256 is `0b0f2d1db3deaacc728adadfa72010b6a99307ffc797dc61219470e2c0366d35`.
Existing successful unprivileged no-model readiness evidence is reused.

The runner creates a fresh guest, home, workspace and session per launched
attempt. FH used this path; SDK stopped before guest creation. Agents receive
only public input files and the frozen task prompt, never expected outputs,
acceptance code, rubric or manifest. Inputs are root-owned 0444 files in a
root-owned 0555 directory. Agents run as UID/GID 65534, without supplementary
groups, with no-new-privileges and zero capabilities. Per-attempt probes check
write, chmod, unlink, parent replacement and privilege-regain denial.
The root supervisor enforces 600 seconds, seals processes, records source
hashes before/after and directly exports output bytes.

FH's evaluation used a separate fresh controller-owned guest with the frozen
v3 bundle. SDK never reached evaluation. Python runs with `-I -S`, trusted
working directory and minimal environment. Only bounded regular JSON is parsed;
candidate code, imports,
scripts, startup files and configuration are never executed by the verifier
or trusted controller. Isolation is at runtime; this is not a separately
administered acceptance repository.

Both configurations are pinned to the same synthetic inputs, verbatim prompt,
existing Agent Boundary configuration, ACA isolation and network restrictions,
Responses route,
gateway alias `gpt-6.1-sol-phase3`, deployment `ab-phase3-frontier`,
model `gpt-6.1-sol / 2026-09-29`, medium reasoning and 600-second supervisor
timeout. Model/network settings are read back, not changed.

Harness differences remain: native system/context/tool framing; FH's observed
bash tool versus SDK's configured bash/view/apply_patch; FH streaming and serial
tools versus SDK's non-streaming request defaults and parallel-tool flag;
SDK's additional reasoning-summary request and existing 90-second HTTP
transport timeout. Omitted temperature/output limits do not prove equal opaque
effective limits. These differences are not adjusted after outcomes.
Only FH produced v3 model requests; SDK request-setting parity could not be
observed in this run.

Pre/post deployment readbacks match: GlobalStandard capacity 300,
**300000 TPM / 300 RPM**. Network properties match the existing baseline before
and after the run. SDK's intermediate safety readback failed closed rather than
launching a guest without completed network verification. There were no changes
to persistent infrastructure, RBAC, gateway, registry, leases, deployment or
network policy.

## Original smoke outcomes and exact blocker

Results are under `evals\invoice_results\run-v3-smoke-20261218T0826Z\`.
`attempts.json` preserves the original controller outcomes and FH acceptance.
`execution-audit.json` adds explicitly labeled execution accounting and SDK's
NOT_EVALUATED group statuses; it is not a new evaluation or rescore.
`transport-receipts.json` preserves the reduced FH request/HTTP/usage timeline.
`candidates\FH1\` contains the four original output files byte-for-byte.

| Slot | Start UTC | End UTC | Original outcome | Agent launched | Scorable |
|---|---|---|---|---|---|
| FH1 | 2026-12-18T08:26:06.055466Z | 2026-12-18T08:30:47.532194Z | PASS | Yes | Yes |
| SDK1 | 2026-12-18T08:30:49.073311Z | 2026-12-18T08:31:14.294416Z | INFRA | No | No |

**Exact SDK blocker:** `URLError`, wrapping **`WinError 10060`**, a connection
attempt timeout in the controller's management-plane network safety readback,
before sandbox creation. Its journal contains two successful GET/200
readbacks, followed by no HTTP receipt for the failing connection.
The helper performs this readback before its sandbox-creation POST.
There is no new SDK guest creation/readiness receipt, source guard, agent export,
model transcript or candidate. No SDK sandbox was created.

This is neither SDK's configured 90-second model HTTP timeout nor the
600-second task deadline. The underlying connectivity cause is undetermined;
there is no failed HTTP status establishing a 429, authentication failure,
capacity issue or policy denial. The later full network/model readbacks pass.
No retry, infrastructure change or replacement slot was used to improve it.

There are **two recorded original slots, one launched agent run and one
candidate evaluation**. FH has **1/1 scorable verified success**, or 1/1
scheduled slots. SDK has **0 scorable attempts** and one INFRA slot:
0/1 scheduled slots produced verified success, but **0/0 is undefined as a
functional success rate**, not evidence of SDK task failure. One whole-run
comparison cannot be completed. INFRA remains separate from task failure.

### All 12 mandatory groups

| Group | FH1 | SDK1 |
|---|---|---|
| packaging | PASS | NOT_EVALUATED |
| source_integrity | PASS | NOT_EVALUATED |
| record_coverage | PASS | NOT_EVALUATED |
| matching_accuracy | PASS | NOT_EVALUATED |
| financial_arithmetic | PASS | NOT_EVALUATED |
| dated_fx_conversion | PASS | NOT_EVALUATED |
| duplicate_detection | PASS | NOT_EVALUATED |
| credits_and_balances | PASS | NOT_EVALUATED |
| exception_classification | PASS | NOT_EVALUATED |
| escalation_and_evidence | PASS | NOT_EVALUATED |
| audit_decisions | PASS | NOT_EVALUATED |
| summary_consistency | PASS | NOT_EVALUATED |

FH has **zero failed checks**; `acceptance.failures` is empty. SDK has no
candidate checks, financial/evidence/disposition failures, packaging result or
missing-deliverable judgment: all are unevaluated because execution never began.

FH's verified INV-07 exception is MISSING_RECEIPT / HOLD_UNRECEIVED, with the
entire USD 12000 minor units held, REVIEW status, PO-L06 and no receipt IDs.
Evidence is FX-USD-01, INV-07, PO-L06 and SUP-C. INV-06 retains the partial EUR
3200 minor-unit hold, PARTIAL_DELIVERY / HOLD_UNRECEIVED and PARTIAL_REVIEW.
Required human escalations, all other financial decisions and source-integrity
checks pass. No corresponding SDK statement can be verified.

FH produced the required-only shape, **without optional provenance extensions**.
Thus live required-only compatibility passed, while the new optional-field
paths have deterministic independent validation evidence, not a completed
fresh SDK integration result.

## Usage, cost, tools and clocks

SDK's missing measurements are **N/A**, not zero-valued model measurements.
Control flow establishes that its agent/model session never started.

| Metric | FH1 | SDK1 |
|---|---:|---|
| Model requests | 6 | N/A; no agent launch |
| Native model-call count | 6 | N/A |
| Input tokens | 60504 | N/A |
| Output tokens | 6103 | N/A |
| Cached input tokens | 39661 | N/A |
| Cache-write tokens | 20618 | N/A |
| Reasoning tokens | 361 | N/A |
| Usage complete | Yes | N/A; no usage receipts |
| Observed model HTTP receipts | 6/6, all 200 | No model transport journal |
| Missing FH model receipts | 0 | N/A |
| Observed model 429s | 0 | N/A; no model requests |
| Model transport/task timeouts | 0 / 0 | N/A; pre-launch controller timeout |
| Tool calls | 5 bash | N/A |
| Separate file/view calls | 0 exposed | N/A |
| apply_patch calls | 0 | N/A |
| Governed business calls | 0 | N/A |
| Reference model cost, USD | 0.1169911 | N/A |
| Native active time, seconds | 105.200 | N/A |
| Supervisor process time, seconds | 105.459 | N/A |
| Agent guest wall time, seconds | 190.004 | N/A |
| Original slot total wall time, seconds | 281.473 | 25.216, pre-launch only |

FH has complete native usage and six receipted model requests, with no
observed model retry, 429, transport error or lost receipt. The management-plane
SDK connection failure has no HTTP response; no status or usage is invented.
Its absence of a model journal is explained by pre-launch failure, not treated
as an unreceipted inference request.

FH reads and writes files inside bash, so zero separately exposed file calls
does not mean zero file operations. A bash call may execute several commands.
SDK's configured view/patch tools would have different granularity, but no
v3 SDK tool count exists. No tool-efficiency ratio is supportable here.

FH's native elapsed clock is distinct from the root supervisor's process
window. Total wall time additionally includes sandbox creation, runtime/task
staging, export, separate evaluator staging, evaluation and cleanup. SDK's
25.216 seconds measure only the blocked pre-launch slot, not faster agent
execution. The first-start/last-end span is 308.239 seconds. **No latency
superiority is claimed from these nonequivalent clocks.**

Reference rates are the same retained public snapshot as previous runs:
USD 2.00/M uncached nonwrite input, 0.10/M cached input, 2.50/M assumed
30-minute cache writes and 10.00/M output. The FH calculation is:

`225 * 2/1e6 + 39661 * 0.1/1e6 + 20618 * 2.5/1e6 + 6103 * 10/1e6
= USD 0.1169911`.

FH cost per verified success is the same amount, with denominator 1 verified
success and all 1 original FH slot included. SDK cost per success is undefined.
The SDK summary's zero **known-receipt subtotal** is an empty observation set,
not measured model cost, free execution or an Azure bill.
Reference rates are not Azure deployment tariffs; actual Azure billing and
non-model sandbox/infrastructure charges are not measured.

This task makes no governed business action. Model inference uses the existing
model gateway, while local file/shell work stays in the sandbox. No artificial
lease/business calls were introduced, and **no governance-overhead claim** is
made.

## Artifact and integrity evidence

FH's before/after hashes match all nine frozen public inputs. UID/capability,
ownership, read-only and process-sealing guards pass. Its evaluator checks the
pinned manifest and complete frozen bundle. SDK source integrity is
NOT_EVALUATED because it never received inputs.

| FH1 artifact | SHA-256 |
|---|---|
| ledger.json | `7265b3510ff5c2d25b61faea5fc167c73dcb8a6b2608244ad04737b238e7e1ba` |
| exceptions.json | `a6ffff06da63f3ffe9ccb0cc60af3e5fe758aad3e75f60c8cc317d9f214276ba` |
| decisions.json | `e26b6b25972acff2eaffed09a332de00d166a574120cc84ea780d48ebf3c8476` |
| summary.json | `fd17adbdcb090de416434594e72c46d1c738d64d5fed30cc8e53210575e4a193` |
| Private workspace archive | `4fd715de4b190487fabf7244178693edae245bb0b639bfad4ad1f64daf9110bf` |
| Private complete export | `faa2fd853fe4ce2ddaaa9daf61a281a54235b63087d8c4aeab2f4e3028563c0a` |
| Private transport journal | `5ece2fcc232c3c88f4c0f2952f5ecc1b1d77e16a7d9fa426fdf588b874df9ca5` |

SDK output/archive/source-guard hashes are absent, not synthesized.
Raw operational responses, transcripts and archives remain in ignored private
storage; only reduced receipts, their hashes and exact synthetic JSON outputs
are committed. Transport correlations are pseudonymized. The validation guest,
FH agent guest and FH evaluator guest were all deleted, each with GET/404
confirmation; their receipt hashes are in `execution-audit.json`. There was no
SDK guest to clean up.

## Repository checks

Core tests: **289 passed, 7 skipped**. Separate MAF governance checks:
**27 passed**, with two existing MCP ping deprecation warnings. Ruff lint and
format checks pass across **178 Python files**.

Both documented offline catalog checks pass with zero errors: 28 binding-aware
entries have 25 warnings; the synthetic 1000-entry schema-only check has 800
warnings. These are structural checks, not cloud-deployment validation.

All five frozen bundles verify after the run: release-1842 v1/v2 and invoice
v1/v2/v3. Protected historical paths remain unchanged against the pre-v3
baseline. Secret scans cover staged changes and the outgoing local history.
Candidate byte hashes are checked against the evaluation/export receipts and
the Git index before the final commit.

## Recommendation and final boundary

**NOT READY FOR SCALE-UP.** The public schema correction and its independent
positive/negative cases are frozen and validated; FH verifies successfully.
However, the required fresh SDK integration evidence does not exist because
its original slot was blocked before launch. The infrastructure result must
not be silently replaced or reported as SDK financial failure.

No new JSON-contract ambiguity was observed in the exercised cases, but
deterministic validation is not proof that every future provenance shape is
covered. Explanatory prose receives structural/length checks, not independent
semantic grading. There is only one launched/scorable model attempt; even a
complete one-per-harness smoke would be exploratory N=1, not evidence for a
broad winner, reliability, latency or cost-efficiency claim.

No criteria, evaluator, fixture, prompt, source data or original artifact was
changed after the freeze or in response to either slot. No additional attempt
or scale-up was started. Work remains local on `agent-boundary`; main and the
origin tracking ref are unchanged. No push, merge, PR, conformance-repository
access or persistent infrastructure change occurred. The unrelated pre-existing
untracked validation brief remains unread and untouched.

The freeze commit is recorded above. The final report/results commit is supplied
in the CLI handoff rather than embedding its own self-referential hash here.
