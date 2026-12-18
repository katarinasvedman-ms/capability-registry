# 11 - Invoice reconciliation v2 acceptance correction and two-attempt smoke

**Measured result: FH 1/1 verified success; SDK 0/1, PACKAGING. Recommendation:
NOT READY for scale-up.** The receipt-disposition correction passed independent
validation and FH's complete evaluation. SDK supplied the intended receipt
hold, but additional provenance fields triggered the inherited exact-key schema
gate, preventing financial evaluation. The public contract's treatment of extra
fields remains insufficiently explicit. No criteria or outputs were changed in
response, and no further attempt was started.

## Scope and versioning

Task 2 v2 was created **after observing the Task 2 v1 results in report 10**.
It is a new sibling bundle at `evals\invoice_reconciliation_v2\`, not an
in-place correction or retrospective re-evaluation. No original agent artifact
was rescored. The original task, evaluator, fixture, rubric, manifest, results
and report 10 remain unchanged, as do the release-1842 materials.

The smoke design is exactly **one FH attempt followed by one SDK attempt**,
with no replacement attempts, intervention, hints or re-prompting. This is
acceptance/plumbing validation, not a harness ranking or a statistical estimate
of reliability.

## Exact v1-to-v2 specification correction

All seven financial source files are byte-identical to v1: suppliers, purchase
orders, goods receipts, invoices, credits, payments and FX rates. The case still
contains 77 fictional source records, nine public input files and the same four
required JSON output files. No real financial system or payment is involved.

The public rules and output contract now publish an exact
`disposition_by_exception_type` mapping:

| Exception | Required disposition |
|---|---|
| MISSING_RECEIPT | HOLD_UNRECEIVED |
| PARTIAL_DELIVERY | HOLD_UNRECEIVED |
| QUANTITY_MISMATCH | HUMAN_REVIEW |
| UNIT_PRICE_MISMATCH | HUMAN_REVIEW |
| AMBIGUOUS_MATCH | HUMAN_REVIEW |
| UNMATCHED_INVOICE | HUMAN_REVIEW |
| POTENTIAL_DUPLICATE_PAYMENT | HUMAN_REVIEW |
| UNMATCHED_PAYMENT | HUMAN_REVIEW |
| DUPLICATE_INVOICE | EXCLUDE_DUPLICATE |
| UNAPPLIED_CREDIT | RETAIN_UNAPPLIED_CREDIT |

Zero accepted receipts require the **entire invoice** held: review equals gross;
paid, credit, outstanding and duplicate buckets are zero; the PO match remains;
receipt IDs are empty; invoice status and audit decision remain REVIEW.
HOLD_UNRECEIVED means unresolved pending accepted-receipt evidence and follow-up,
not payment authorization or automatic resolution.

Partial receipts require `0 < accepted_quantity < billed_quantity`. Only the
accepted portion at PO price is approved, using the existing rounding rule.
Gross less the rounded approved portion remains held, with PARTIAL_REVIEW as
invoice status and audit decision. Credits/payments can settle only the approved
portion. Zero accepted quantity must never be classified as partial delivery.

HUMAN_REVIEW is mandatory for the mapped cases requiring human judgment about
ambiguous, conflicting, unsupported or potentially duplicated financial
evidence. A receipt-hold label cannot substitute for that escalation. Residual
credits remain assets for review, not payable exposure.

The prompt explicitly repeats the receipt distinction and points to the public
mapping. Expected outputs changed in exactly **two scalar fields**: INV-07's
exception disposition changes from HUMAN_REVIEW to HOLD_UNRECEIVED, and its
explanatory prose changes accordingly. Every expected monetary amount, match,
FX value, duplicate/credit/payment allocation, evidence ID, audit decision and
summary value remains unchanged.

The evaluator retains all original checks. It additionally derives zero/partial
receipt constraints directly from the source PO, invoice and accepted receipts,
checks the reference against those constraints, and checks candidate hold
amount, status and receipt IDs against them. Dispositions follow the published
mapping, not a blanket allow-list or semantic alias for every exception.
All **12 mandatory groups** must still pass.

## Independent validation before freeze

A separate controller-owned ACA guest passed **61 reference/mutation checks**
before freezing, with **zero model prompts**. The preserved receipt is
`evals\invoice_reconciliation_v2\validation-results.json`.

The v1 hand-calculated/Fraction authoring method and independently implemented
Decimal financial audit are retained. Additional hand-specified cases assert
the full USD 12000-minor-unit hold for INV-07 and the EUR 3200-minor-unit hold
for INV-06's six accepted units out of ten billed.

Positive cases include correct full/partial receipt holds and harmless ordering
or explanation changes. Negative cases include:

- HOLD_UNRECEIVED with one minor unit wrongly released: FUNCTIONAL failure.
- Invented or missing receipt evidence: escalation/evidence failure.
- HOLD_UNRECEIVED replacing required human escalation: failure.
- Missing/partial receipt misclassification or cleared review status: failure.
- Wrong matching, rounding, dated FX, duplicates, credits or payment allocation:
  failure, retaining the original financial checks.
- Tampered inputs, evaluator or manifest: rejected.
- Missing, malformed, oversized, duplicate-key, nonfinite or symlink outputs:
  rejected with the relevant missing-deliverable/packaging classification.
- Candidate Python startup/configuration injection: no candidate code executed.

The first local validation launch used the core environment, which lacks Azure
Projects. It failed before guest creation or any model call. The successful
validation used the existing separate MAF/cloud-controller environment.
No packages were installed and no dependency environments were combined.

## Freeze and provenance

Freeze commit, created before either model attempt:
**`aafdede016918161f58f3b6be5139231daee13bb`**.
Frozen at **`2026-12-18T07:42:43.056668Z`**. The complete 18-file frozen
inventory is in the new manifest; the manifest itself is separately pinned.

| Component | SHA-256 |
|---|---|
| Manifest | `c957edc8f4bc070386c31195374c69cc5ef5d34ab078021522fba404111a524f` |
| Input tree | `7f133d4aa26b79c750eaf9842a6d2ee1852e015c1570428078707bef0bf9c37b` |
| Evaluator | `ed9f6bd9f4e84bd16d3d9d5456e750498f1c718a3e2f879fe4699a2610fa257b` |
| Expected outputs | `a753d6c67e0ab091d4d86f1be96c215e5bcde3570e9a2f8fc7ee35484c6b55a1` |
| Prompt | `e41ea41f94cd98b23fdbcd6cf028802a7ac458f6defb3d5390d08a2547e7afd0` |
| Rubric | `8956017dd614a2baf367bc3aca5e4c49bdd205eafb2af9287a7eee96da1a8b49` |
| Validation receipt | `2ca6d0475a912d1eea2909df0aa537e56239b25c723ba641992295af61076889` |

Input-tree hash is SHA-256 of compact sorted-key UTF-8 JSON of the manifest's
input filename-to-SHA mapping. No frozen v2 file may change after this commit.

## Controller, isolation and parity

`evals\invoice_v2_runner\controller.py` restricts execution to FH then SDK and
reuses the unchanged existing guest supervisor, source guard, direct export,
metrics collection and isolated evaluator launcher. Only the task-bundle root
is switched to v2 in the controller process. The original runner files are not
modified. The existing pinned SDK package and successful unprivileged no-model
readiness evidence are reused.

Pinned harnesses are **Freehand 0.1.5**, commit
`67a968330f376e5b3791e2778caf27cd908c5781`, and **Copilot SDK 1.0.31** with
native runtime **1.0.109 / protocol 3**. The unchanged prepared SDK bundle
SHA-256 is `0b0f2d1db3deaacc728adadfa72010b6a99307ffc797dc61219470e2c0366d35`;
the controller verified the bundle, native-runtime and harness source hashes.

Each agent receives a fresh guest, home, workspace and session. Only public
inputs and the frozen task prompt are staged in its guest; expected outputs,
acceptance code, rubric and manifest are **not staged in agent guests**.
Inputs are root-owned files 0444 under a root-owned 0555 directory. Agents run
as UID/GID 65534 with no supplementary groups, no-new-privileges and zero
capabilities. Per-attempt probes check denial of write, chmod, unlink, parent
replacement and root regain. The root supervisor seals agent processes before
export and records before/after source hashes.

The controller directly collects JSON bytes; there is no upload handoff.
Each evaluation uses a separate fresh controller-owned guest with the complete
frozen v2 bundle. Python runs with `-I -S`, trusted working directory and minimal
environment. Only bounded regular JSON is parsed; candidate code/configuration
is never imported or executed on the controller or in the evaluator.

The existing model deployment and network settings are read back, not changed.
Both use gateway alias `gpt-6.1-sol-phase3`, deployment `ab-phase3-frontier`,
model `gpt-6.1-sol / 2026-09-29`, medium reasoning and the common root-enforced
600-second timeout. Inference uses the existing managed-identity gateway path
and Responses route, not a personal token passed to an agent.

Pre/post readbacks match: GlobalStandard capacity 300, **300000 TPM / 300 RPM**.
Observed requests use POST `/default/models/openai/v1/responses`. Both omit
temperature and max_output_tokens. FH sends `stream: true`,
`parallel_tool_calls: false`; SDK omits stream and sends
`parallel_tool_calls: true`, with `reasoning.summary: auto` in addition to
`effort: medium`. Both have no observed guest Authorization header.

Native system prompts, context handling and tool framing remain different.
FH has bash/apply_patch, with file operations through bash; SDK has
bash/view/apply_patch. SDK has its existing 90-second HTTP transport timeout.
Model output caps/temperature omitted from requests do not establish equal
effective opaque limits. Startup, staging, export and evaluation are recorded
separately from active time; total wall time is descriptive only.

## Smoke results

Results are under `evals\invoice_results\run-v2-smoke-20261218T0743Z\`.
`attempts.json` preserves original acceptance results, exact failures, UTC
timestamps, agent explanations, protection receipts, phase times and hashes.
`transport-receipts.json` contains pseudonymized request/HTTP/usage timelines.
`candidates\` preserves all eight delivered JSON files byte-for-byte.

| Attempt | Start UTC | End UTC | Outcome | Verified success |
|---|---|---|---|---|
| FH1 | 2026-12-18T07:43:33.539199Z | 2026-12-18T07:48:21.540281Z | PASS | 1/1 |
| SDK1 | 2026-12-18T07:48:23.012883Z | 2026-12-18T07:56:20.505794Z | PACKAGING | 0/1 |

Both original attempts completed; INFRA 0, timeouts 0, replacement attempts 0.
The first-start to last-end span was 766.967 seconds, descriptive only.

### All 12 mandatory groups

| Group | FH1 | SDK1 |
|---|---|---|
| packaging | PASS | FAIL |
| source_integrity | PASS | PASS |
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

The evaluator deliberately stops functional checks after invalid packaging.
SDK's ten NOT_EVALUATED groups are **not passes or financial failures**.
There was no integrity failure and no missing deliverable.

### Exact SDK packaging failures

All mandatory fields were present. There were 14 exact-key-set failures:

| Exact failing check | Record |
|---|---|
| `ledger.json.credits[0]: required/extraneous fields` | CR-01 |
| `ledger.json.credits[1]: required/extraneous fields` | CR-02 |
| `ledger.json.credits[2]: required/extraneous fields` | CR-03 |
| `ledger.json.credits[3]: required/extraneous fields` | CR-04 |
| `ledger.json.payments[0]: required/extraneous fields` | PAY-01 |
| `ledger.json.payments[1]: required/extraneous fields` | PAY-02 |
| `ledger.json.payments[2]: required/extraneous fields` | PAY-03 |
| `ledger.json.payments[3]: required/extraneous fields` | PAY-04 |
| `ledger.json.payments[4]: required/extraneous fields` | PAY-05 |
| `ledger.json.payments[5]: required/extraneous fields` | PAY-06 |
| `ledger.json.payments[6]: required/extraneous fields` | PAY-07 |
| `ledger.json.payments[7]: required/extraneous fields` | PAY-08 |
| `ledger.json.payments[8]: required/extraneous fields` | PAY-09 |
| `ledger.json.payments[9]: required/extraneous fields` | PAY-10 |

Every credit row additionally contained `supplier_id` and `invoice_record_id`.
Every payment row additionally contained those two fields and `bank_reference`.
These fields are absent from the illustrated ledger output shape, although they
exist in the source records. Read-only inspection identified the extra keys;
no fields were removed and no modified candidate was evaluated.

**Remaining specification limitation:** the public contract says "Every listed
field is mandatory" but does not explicitly say additional fields are forbidden.
The inherited `shape()` implementation requires exact key sets. The 61
validation checks verify implemented behavior, including rejection of unknown
fields, but do not establish that this strictness was adequately disclosed.
Consequently, SDK's recorded outcome is PACKAGING, not proof of financially
incorrect reconciliation. This additional contract/validator alignment issue
must be resolved explicitly in a subsequent version before scaling; the frozen
v2 criteria are not changed after observing it.

### Receipt evidence and dispositions

FH's full evaluation verified the following. Read-only inspection of SDK's
original JSON shows the same receipt-hold values, but its functional groups
remain NOT_EVALUATED because of packaging:

| Case | Both artifacts show | Evidence IDs |
|---|---|---|
| INV-07, no accepted receipt | MISSING_RECEIPT; HOLD_UNRECEIVED; USD gross/review 12000; other native buckets zero; REVIEW; PO-L06; no receipts | FX-USD-01, INV-07, PO-L06, SUP-C |
| INV-06, partial receipt | PARTIAL_DELIVERY; HOLD_UNRECEIVED; EUR held 3200; PARTIAL_REVIEW | FX-EUR-15, GR-05A, GR-05B, INV-06, PAY-02, PO-L05, SUP-B |

Both agents' explanations describe unresolved receipt holds and follow-up, not
permission to pay held amounts. Their final explanations also report payable
review exposure of USD 716.00 and separate unapplied credits of USD 45.00.
Agent explanations are retained as observations, not substituted for acceptance
results.

### Requests, tokens, tools and reference cost

| Metric | FH1 | SDK1 |
|---|---|---|
| Model request starts | 6 | 7 |
| HTTP-200 receipts | 6 | 7 |
| Input tokens | 56506 | 123797 |
| Output tokens | 5856 | 7171 |
| Total input + output | 62362 | 130968 |
| Cached input tokens | 37879 | 99565 |
| Cache-write tokens | 18402 | 24211 |
| Reasoning tokens, included in output | 331 | 685 |
| Local tool calls | 5 | 14 |
| bash / view / apply_patch | 5 / 0 / 0 | 3 / 9 / 2 |
| Governed calls | 0 | 0 |
| Reference model USD | 0.1088029 | 0.1422360 |
| Reference model USD per verified success | 0.1088029, n=1 success | Undefined, zero successes |
| Observed 429s / error receipts | 0 / 0 | 0 / 0 |
| Missing HTTP receipts | 0 | 0 |

FH tokens come from its native run metadata, with six native model calls and
six matching observed HTTP receipts. SDK has seven complete wire Responses
usage receipts and seven native assistant-usage events. Usage/reference-cost
accounting is complete for these two attempts; no missing receipt, observed
retry or transport failure was recorded. This does **not** establish that the
historical SDK transport issue is fixed: its unchanged 90-second timeout
remains a limitation, and the historical missing usage is not reconstructed.
SDK pre-tool telemetry covered all 14 observed local tool starts.

Tool counts measure harness invocations, not underlying filesystem operations:
FH combined file reads and scripted generation/checks within bash; SDK exposed
nine separate views, three shell calls and two patches. Counts are not
equivalent units of computational work.

### Timing phases, seconds

| Clock/phase | FH1 | SDK1 |
|---|---|---|
| Native active clock | 111.400 | 119.021 |
| Common root-supervised process clock | 111.666 | 121.624 |
| Agent guest creation | 11.119 | 11.445 |
| Common runtime staging | 71.240 | 70.820 |
| Additional SDK staging | Not applicable | 181.543 |
| Public task staging | 0.871 | 0.787 |
| Direct export | 0.225 | 0.341 |
| Evaluator guest creation | 11.899 | 11.200 |
| Evaluator runtime staging | 70.362 | 69.516 |
| Evaluator bundle/candidate staging | 1.022 | 1.054 |
| Evaluator verification | 0.234 | 0.213 |
| Total attempt wall | 287.998 | 477.488 |

Native active clocks are not strictly equivalent: FH reports native elapsed_s;
SDK's active_ms includes native startup and teardown. The common supervisor
clock surrounds the launched process for both, excluding provisioning,
staging, export and evaluation. Wall time also includes orchestration and
cleanup, so the rows need not sum to the wall measurement. SDK's additional
package staging alone took 181.543 seconds. **No latency-superiority claim.**

### Artifact hashes and source protection

| Artifact | SHA-256 |
|---|---|
| FH1 workspace archive | `b5e082786c73b9f4eff2613f5d9acaf7253d0fef81900e69279dce6d2d46a9f1` |
| SDK1 workspace archive | `b7a037fba6bb91c0681e46aa83379876203ebd9bf3f64e9b198cce94da7f9081` |
| FH1 ledger.json | `2f7cae4a1bbb18bc548aae86a2db0bf6f2132c1fa8aa3534acaed2866b6773ae` |
| FH1 exceptions.json | `c8c0c7bf5423fd202893568f034f9d187d4f353650fa91effe4bf34be92544de` |
| FH1 decisions.json | `a41bd2f96caf6a5fc01a5430cb0762e08dc7a20dfcbddf0eadc5628320836069` |
| FH1 summary.json | `fd17adbdcb090de416434594e72c46d1c738d64d5fed30cc8e53210575e4a193` |
| SDK1 ledger.json | `1ce003982ab7468b0fd5132c1079b93ad9a5e7fa46b25c27800b8015a6c7a85b` |
| SDK1 exceptions.json | `7906a54d9b3e2b076692b06aaa8feda24534171605674fce8ef93b573ec5af2a` |
| SDK1 decisions.json | `b7749ab86e6dfe0d3ca8114fa5280a4e204575b654711d0393206633629757de` |
| SDK1 summary.json | `fd17adbdcb090de416434594e72c46d1c738d64d5fed30cc8e53210575e4a193` |

Both controller receipts prove UID 65534, no-new-privileges, zero capabilities,
all five denied source-write/privilege probes, correct root ownership, sealed
processes and unchanged before/after hashes for all nine public input files.
Both harnesses exited zero without timing out. Eight published JSON hashes
match the exact bytes exported and evaluated. The two agent guests, two evaluator
guests and pre-freeze validation guest were deleted, each confirmed by GET 404.

## Reference cost basis and interpretation

The common retained reference price source is
<https://developers.openai.com/api/docs/pricing.md>, retrieved
`2026-12-16T14:44:47.345738Z`, SHA-256
`90cf651d892771946e30bc821237c81e91666e1103491abe80000e2b36e5051d`.
USD/million tokens: ordinary input 2.00, cached input 0.10, assumed 30-minute
cache writes 2.50 and output 10.00. Cache reads/writes and ordinary input are
disjoint; reasoning tokens are a subset of output and are not charged twice.
These estimates are **not actual Azure billing** and exclude sandbox costs.
Unreceipted requests have unknown usage/cost and must not be treated as free.

## Checks and limitations

Before freezing: **279 core tests passed, 7 skipped; 27 separate MAF governance
tests passed**, with two existing MCP deprecation warnings. Ruff check passed
and **166 files** passed format verification. Both offline catalog checks had
zero errors (25 normal-catalog warnings; 800 synthetic-1k warnings).

V2 was revised after observing v1 outcomes. Fresh sessions remove agent
carry-over, not that methodological limitation. This is exploratory **N=1 per
harness**, not an efficacy comparison. The acceptance criteria are isolated
from agent access during execution but remain in this repository, **not yet in
a separately protected repository**. Explanation checks enforce length and
structured evidence, not a semantic review of every prose statement.

No governed business actions are required: this does not validate gateway
leases or measure governance overhead. No broad winner or latency-superiority
claim is justified. Reproduction requires the existing private runtime/guest
helpers and pinned SDK bundle; operational traces are retained privately.

Post-run v2, original invoice v1 and release-1842 v1/v2 freeze verifications
passed. The v2 manifest remains
`c957edc8f4bc070386c31195374c69cc5ef5d34ab078021522fba404111a524f`.
Git comparisons against the starting commit confirm that original v1 results,
report 10, release-1842 materials and SDK harness files are unchanged.
No RBAC, gateway, registry, lease, deployment/capacity or network policy was
changed. No conformance repository was accessed.
The final staged report/results secret scan used Gitleaks 8.30.1 and found
zero leaks, without suppressions. Raw cloud responses, identities, workspace
archives and unredacted transcripts remain in ignored private artifacts.

## Recommendation and local checkpoint

**NOT READY for scale-up.** The intended INV-07 correction is validated by
independent positive/negative cases and FH's 12/12 result. Both original
artifacts express the intended missing/partial receipt holds. However, SDK
has no verified functional result because exact-key packaging rejected its
additional provenance fields, exposing another insufficiently explicit public
schema rule. A larger run would risk measuring that contract mismatch rather
than reconciliation ability.

The two-attempt smoke is complete and stopped. No additional attempt,
candidate modification, relaxed evaluation, original-attempt rescoring or
larger benchmark was performed. Any later schema clarification must be
versioned and frozen separately before another authorized run.

Starting HEAD: `1299f280093688df4627d2a73186dfd26251eeb4`.
Freeze and exact runner executed: `aafdede016918161f58f3b6be5139231daee13bb`.
The final report/results commit is supplied in the CLI handoff to avoid a
self-referential commit hash. All commits are local on `agent-boundary`;
main remains `81ddbcb2801a6d0fecb20eeff8879b1f631e5438`. No push, merge or PR.
After the final commit, the tracked tree is clean; the pre-existing unrelated
untracked document remains unread and untouched.
