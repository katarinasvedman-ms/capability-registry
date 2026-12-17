# 10 - Synthetic invoice reconciliation: FH and SDK

## Result and scope

**Exploratory, N=5 per harness. Frozen-criteria verified success: FH 0/5,
SDK 0/5.** All ten original attempts ran in the prescribed order, with no
replacement, re-prompting or human intervention. Nine delivered complete outputs
and passed 11/12 mandatory groups. Each of those nine failed exactly the same
disposition-label check, not a financial calculation. SDK4 reached the common
600-second deadline without the four required files.

The disposition mapping is an important specification limitation, discussed
below. These results do **not** establish poor financial reconciliation ability,
a broad winner, cost effectiveness per successful task, or latency superiority.
No governed business actions occurred: **no governance-overhead claim** is made.

Run: `2026-12-17T16:04:32.934891Z` to `2026-12-17T17:21:31.611716Z`.
Results: `evals\invoice_results\run-20261217T1604Z\`. Its `attempts.json`
contains every group result, exact failing check, UTC timestamps, phase timings,
observed settings, explanation and output hashes. `candidates\` preserves the
36 delivered JSON files byte-for-byte; SDK4 delivered none.

## Task, ground truth and freeze

The case contains **77 entirely fictional records**: four suppliers, 18 purchase
order lines, 18 accepted goods receipts, 18 invoice documents, four credit notes,
ten payment records and five dated FX rates. Nine protected input files include
the public rules and output contract. There are no real suppliers, financial
accounts, customer records or payment execution.

Cases cover an exact duplicate invoice, a same-number invoice from another
supplier that is not a duplicate, quantity and unit-price holds, partial and
missing receipts, a delivery-note-resolvable match, a genuinely unresolved
two-PO ambiguity, a potential duplicate posted payment, a void payment, capped
and unlinked credits, and an unsupported payment/invoice. The reporting currency
is USD; native currency exponents are USD/EUR 2, JPY 0 and KWD 3.

Each extended line is rounded once using ROUND_HALF_UP. Invoice buckets are
converted separately at the latest fixed rate not after the invoice date;
the USD rounding residual remains explicit. Unallocated credit/payment exposure
uses the source event date. This is operational reconciliation, not a statutory
tax, realized-FX, accrual or payment-execution system.

The reference was built from an explicit, hand-calculated native-money
partition table. A Fraction-based authoring implementation independently checked
line extensions and produced exact FX rounding. A separate Decimal-based
verifier recalculates source gross amounts, dated FX, allocation conservation,
native totals and USD aggregates; it does not import the reference generator or
candidate code. Matching/disposition expectations are frozen controller-owned
decisions, not inferred from an agent's answer.

For orientation, the reference has USD-cent totals: gross 147155 (including
duplicate documents), paid 36342, credit 5363, outstanding 33509, invoice review
59600, duplicate exclusion 12340, and rounding residual 1. Reconciled allocation
is 41705; payment review adds 12000; unapplied credit assets are separately 4500.

Before freezing, a fresh controller-owned guest passed **47 validation checks**:
the reference, acceptable ordering/prose changes, wrong arithmetic/FX/rounding,
duplicate and credit errors, unsupported matches, missing or invented
provenance, wrong escalation, missing/malformed/oversized/nonfinite/duplicate-key
JSON, symlinks, source and manifest tampering, timeout handling, and candidate
Python startup/configuration injection. The actual isolated CLI was exercised.
These checks do not establish that every natural-language policy mapping was
unambiguous.

Freeze commit: `128d64ca7bf6f5486600571b76ea4aadeda81560`.
Frozen at `2026-12-17T15:38:51.967517Z`, before any Task 2 model invocation.
The complete 18-file inventory is in
`evals\invoice_reconciliation\manifest.json`.

| Component | SHA-256 |
|---|---|
| Manifest | `eee3daa1276ff0ffc27608937d493b0ee333d13acbc65b98b0a80921e9d1e914` |
| Input tree | `fa29ab3dc60d484396109fa3af9085ef77d2c0536f8bd0e0a5631fb1c32579cb` |
| Evaluator | `92ecc350c21c0c5264dd5b4c04dff59210b05647d0c854a66bd23efb38c7b3d4` |
| Expected outputs | `a8183026683e33b89d85443ddd000cd520c50b357188f4e8f546c3983b6b902f` |
| Task prompt | `f76a8f00767b1c1d3ce26a9f4e5797a4a64f4ca8431d7fe7d90e2bf7a89273fa` |
| Scoring rubric | `2db42b6f769dffe3aea64053606633ee1ecf27fcc1e8f3fcc27b915273a2dc22` |
| Validation receipt | `c899405f31f12307c299e7983bb8d45613c1e4e144a82d17db48056330108d84` |

Input-tree hash means SHA-256 of UTF-8 compact, sorted-key JSON of the manifest's
filename-to-input-SHA mapping. No task, evaluator, fixture, prompt, rubric,
expected output or manifest was changed after freezing or after seeing outcomes.
The evaluator remains in this repository, **not yet in a separately protected
location**.

## Isolation, identity and execution

New code is confined to `evals\invoice_runner\`, the new frozen task,
post-processing/tests and these new results/report. Existing release-1842
fixtures, evaluators, results, reports and harness source remain unchanged.

Both agents run in fresh instances of the existing ACA Sandbox profile. Inputs
are root-owned 0444 files under a root-owned 0555 `/opt/invoice-inputs` directory.
Both harnesses and every descendant tool run as UID/GID 65534, with supplementary
groups removed, PR_SET_NO_NEW_PRIVS and zero effective/permitted/inheritable/
ambient capabilities. Workspaces/homes are writable; runtime files are
root-owned and not agent-writable.

The initial isolated guard probe and every attempt's preflight proved readable
inputs and denied write, chmod, unlink, parent-directory replacement and root
regain. Before/after source hashes and ownership checks passed on all ten.
A root-owned supervisor enforces the common 600-second cap, seals descendant
processes, then exports outputs directly. SDK4's 600.320-second supervised
interval includes termination/reaping overhead; its timeout was not extended.

Each returned artifact was checked in a **different fresh controller-owned
evaluator guest**, after the agent guest was removed. The complete frozen bundle
is hash-verified there. The verifier parses only bounded regular JSON files;
it never executes/imports candidate scripts or configuration. Its Python is
invoked with `-I -S`, a trusted working directory and a minimal environment.
Candidate files are never executed on the controller.

All ten agent guests and ten evaluator guests were removed with GET-404 cleanup
receipts. Retained raw evidence and complete workspace archives are private at
`.artifacts\agent-boundary\invoice-fh-sdk-run-20261217T1604Z\`.
`artifacts.json` records every archive SHA-256 and all delivered file hashes.
Operational ARM responses, resource identifiers and unredacted runtime traces
are not committed. `transport-receipts.json` publishes event times, usage and
statuses with pseudonymized correlations, without gateway request identifiers.

Both configurations used the existing alias `gpt-6.1-sol-phase3`, deployment
`ab-phase3-frontier`, model `gpt-6.1-sol` version `2026-09-29`, GlobalStandard,
**300000 TPM / 300 RPM**. Before/after routing, SKU and limits matched; existing
network checks passed. Model access uses the existing external proxy's managed
identity, as for FH. Guest model requests contained no Authorization header.
Operator Azure CLI authentication was used for management only, never supplied
to either agent for inference.

No RBAC, deployment/capacity, gateway registration/policy, registry, lease service,
Foundry agent, DNS, NSG or sandbox egress policy was changed. No conformance
repository was accessed.

## Harness parity and observed differences

FH is Freehand 0.1.5, commit
`67a968330f376e5b3791e2778caf27cd908c5781`. SDK is the existing self-hosted
GitHub Copilot SDK 1.0.31 with pinned native runtime 1.0.109/protocol 3, not
Foundry-managed Copilot. The previously verified SDK bundle and source hashes
were checked again. A new unprivileged start/status/stop readiness check sent
zero model prompts. An earlier no-model preparation probe exposed a local
Path.chown mistake, corrected to os.chown before the successful readiness check
and before any benchmark attempt.

Both received the same frozen prompt bytes, immutable input bytes, medium
reasoning effort and common attempt timeout, with fresh homes/sessions and no
carry-over. No artificial business calls or additional capabilities were added.
Existing local tools stay sandbox-contained; SDK pre-tool telemetry covered all
observed local tool starts. Business-call count was zero for both.

| Setting | FH observed | SDK observed |
|---|---|---|
| Model route | POST `/default/models/openai/v1/responses` | Same, guarded by existing SDK transport |
| Wire model | `gpt-6.1-sol-phase3` | Same |
| Reasoning | `effort: medium` | `effort: medium`, `summary: auto` |
| Temperature | Omitted | Omitted |
| Max output tokens | Omitted; FH configuration unset | Omitted; no explicit cap configured |
| Stream | `true` | Omitted |
| Parallel tool calls | `false` | `true`, existing native default |
| Local tools | bash, apply_patch; reads/writes through bash | bash, view, apply_patch |
| Prompt/context | Pinned FH system prompt and native context handling | SDK/native system instructions and context handling |

Omission does not establish an effective server temperature/output limit or
equality of opaque runtime limits. Native system instructions, tool-result
framing, context management and parallelism remain harness differences.
The existing SDK HTTP adapter has a 90-second I/O timeout; its unreceipted
requests are a major transport confound below. No latency superiority is claimed.

## Per-attempt measurements

All dates below are **2026-12-17 UTC**. Wall time includes provisioning, staging,
export, evaluation and cleanup; it is descriptive only. Active/native and the
common supervised process clock are separate measurements.

| Order | Attempt | UTC start - end | Outcome | Groups passed | Native active s | Supervised s | Wall s | shell/view/patch |
|---|---|---|---|---:|---:|---:|---:|---|
| 1 | FH1 | 16:04:32.935 - 16:09:16.943 | FUNCTIONAL | 11/12 | 93.700 | 94.117 | 284.003 | 5/0/0 |
| 2 | SDK1 | 16:09:17.760 - 16:18:49.570 | FUNCTIONAL | 11/12 | 218.956 | 221.830 | 571.806 | 3/9/1 |
| 3 | SDK2 | 16:18:50.436 - 16:29:16.299 | FUNCTIONAL | 11/12 | 269.809 | 272.852 | 625.858 | 4/9/1 |
| 4 | FH2 | 16:29:17.218 - 16:33:18.085 | FUNCTIONAL | 11/12 | 70.900 | 71.204 | 240.858 | 5/0/0 |
| 5 | FH3 | 16:33:18.996 - 16:37:24.989 | FUNCTIONAL | 11/12 | 72.800 | 73.042 | 245.988 | 4/0/0 |
| 6 | SDK3 | 16:37:25.583 - 16:47:02.085 | FUNCTIONAL | 11/12 | 221.711 | 224.725 | 576.497 | 2/9/1 |
| 7 | SDK4 | 16:47:05.026 - 17:02:53.885 | NO_DELIVERABLE; timeout | 1/12 | Unavailable | 600.320 | 948.853 | 2/9/0 |
| 8 | FH4 | 17:02:54.746 - 17:07:42.897 | FUNCTIONAL | 11/12 | 121.000 | 121.251 | 288.145 | 5/0/0 |
| 9 | FH5 | 17:07:43.741 - 17:11:49.890 | FUNCTIONAL | 11/12 | 78.100 | 78.388 | 246.141 | 5/0/0 |
| 10 | SDK5 | 17:11:50.734 - 17:21:31.612 | FUNCTIONAL | 11/12 | 233.177 | 235.717 | 580.870 | 3/9/1 |

SDK token/cost figures marked * are **known receipts only**, not complete totals.
Input includes cached and cache-write tokens; reasoning is a subset of output.
Requests count observed starts, including attempts lacking an HTTP receipt.

| Attempt | Requests | Input | Output | Cached input | Cache write | Reasoning | Reference USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| FH1 | 6 | 53714 | 5747 | 35498 | 17991 | 423 | 0.1064473 |
| SDK1 | 7 | 95414* | 7778* | 81189* | 14207* | 393* | 0.1214524* |
| SDK2 | 8 | 114556* | 9100* | 89097* | 25438* | 624* | 0.1635467* |
| FH2 | 6 | 52925 | 5354 | 34715 | 17985 | 412 | 0.1024240 |
| FH3 | 5 | 37987 | 5211 | 18938 | 18870 | 296 | 0.1015368 |
| SDK3 | 6 | 75858* | 8108* | 51378* | 24465* | 1013* | 0.1474103* |
| SDK4 | 9 | 27871* | 1247* | 21649* | 6213* | 842* | 0.0301854* |
| FH4 | 6 | 53279 | 5908 | 34408 | 18646 | 319 | 0.1095858 |
| FH5 | 6 | 55344 | 5665 | 36290 | 18829 | 301 | 0.1078015 |
| SDK5 | 7 | 98395* | 8864* | 73378* | 24999* | 538* | 0.1585113* |

Every attempt recorded zero governed calls. Full hashes, unrounded times and
per-group checks are in `attempts.json`, `artifacts.json` and
`transport-receipts.json`, rather than treating an agent's explanation as proof.

## Aggregate comparison and denominators

Values are median [minimum, maximum] over all five original attempts unless
otherwise indicated. SDK token/cost distributions remain partial observations.

| Measurement | FH | SDK |
|---|---|---|
| Verified success / scorable attempts | **0/5** | **0/5** |
| INFRA / attempted | 0/5 | 0/5 |
| Complete usage accounting / attempted | 5/5 | 0/5 |
| Input tokens | 53279 [37987, 55344] | 95414 [27871, 114556]* |
| Output tokens | 5665 [5211, 5908] | 8108 [1247, 9100]* |
| Cached input | 34715 [18938, 36290] | 73378 [21649, 89097]* |
| Cache writes | 18646 [17985, 18870] | 24465 [6213, 25438]* |
| Reasoning tokens | 319 [296, 423] | 624 [393, 1013]* |
| Request starts | 6 [5, 6] | 7 [6, 9] |
| Tool calls | 5 [4, 5] | 13 [11, 14] |
| Shell / view / patch medians | 5 / 0 / 0 | 3 / 9 / 1 |
| Governed calls | 0 [0, 0] | 0 [0, 0] |
| Reference USD per attempt | 0.1064473 [0.1015368, 0.1095858] | 0.1474103 [0.0301854, 0.1635467]* |
| Native active seconds | 78.100 [70.900, 121.000], n=5 | 227.444 [218.956, 269.809], **n=4** |
| Supervised seconds | 78.388 [71.204, 121.251], n=5 | 235.717 [221.830, 600.320], n=5 |
| Descriptive wall seconds | 246.141 [240.858, 288.145] | 580.870 [571.806, 948.853] |
| Reference cost per verified success | **Undefined: zero successes** | **Undefined: zero successes; complete cost also unknown** |

FH known reference spend was USD **0.5277954**. SDK known-receipt reference
subtotal was **0.6211061**; its complete inference reference cost is unknown.
The cost-per-success definition retains spend on every original attempt,
including any INFRA, divided by verified successes; there were no successes
and no INFRA here. A missing cost or zero-success denominator is not free work.

Tool counts are not filesystem-operation counts. FH batched reads, script
creation and output writes inside bash; SDK exposed nine separate view calls
per attempt and usually one apply_patch call, in addition to bash. This explains
much of the count difference without showing one agent did less substantive work.
Different native instruction/context and tool-response framing also limit
interpretation of request/token differences.

Provisioning and staging are excluded from both active clocks. Agent guest
creation took about 8.6-14.3 seconds and pinned Python/FH staging 67.8-81.2 seconds.
SDK additionally staged its existing offline runtime/dependencies in 171.1-178.4
seconds. Independent evaluator creation took 8.0-14.8 seconds and Python staging
67.8-70.5 seconds; task staging, export and verification are separately recorded.
Total run span was 4618.677 seconds; summed supervised process time was
1993.446 seconds. Wall time is not a model-latency measurement. Native clocks
also differ: FH reports elapsed_s; SDK active_ms includes native startup and
teardown, and SDK4 emitted no terminal native duration.

## All failures and classification

**FH1-FH5 and SDK1, SDK2, SDK3, SDK5:** one FUNCTIONAL finding each:

```text
group: escalation_and_evidence
check: MISSING_RECEIPT:INV-07.disposition
expected: HUMAN_REVIEW
actual: HOLD_UNRECEIVED
```

All nine otherwise passed packaging, source integrity, record coverage,
matching, native arithmetic, dated FX, duplicate detection, credits/balances,
exception classification, audit decisions and summary consistency. They kept
the full INV-07 amount in review; the failure was the disposition enum value.

**SDK4:** NO_DELIVERABLE findings `output.missing_file` for ledger.json,
exceptions.json, decisions.json and summary.json, plus FUNCTIONAL
`completion.within_timeout` (expected false timed_out, actual true).
Source integrity passed; packaging and completion/coverage failed; the other
nine groups were NOT_EVALUATED, not silently counted as financial failures.
Its workspace artifact and partial usage/tool evidence were retained.

There were no INTEGRITY findings, no other PACKAGING-classified findings and no
confirmed infrastructure failures. SDK4 remains the original timeout failure:
unreceipted requests alone do not prove an infrastructure cause and were not
used to retrospectively exclude it.

### Specification/evaluator alignment limitation

The public rules say a fully missing receipt holds the entire invoice. The
contract lists both HUMAN_REVIEW and HOLD_UNRECEIVED, but does not explicitly
reserve HOLD_UNRECEIVED for partial deliveries. The hidden reference chose
HUMAN_REVIEW for a completely missing receipt. All nine completed answers chose
HOLD_UNRECEIVED while retaining the correct review amount and evidence.

Consequently, strict 0/5 scores are the unchanged frozen outcome, but this
single-label distinction is not clean evidence of financially incorrect or
unsafe reconciliation. This ambiguity was identified after the run. **No
acceptance criteria, expected values, artifacts or scores were changed, and no
alternative-success rescoring or additional attempts were performed.**

## Transport, retries and throttling

FH recorded 29 starts and 29 HTTP-200 receipts. SDK recorded 37 starts but only
27 HTTP-200 receipts. There were **zero observed 429s**, no observed Retry-After
instructions, and no attempt flagged by the controller as having an observed
429. Ten SDK starts lack an HTTP receipt, so their status, usage, billing and
whether throttling occurred are unknown.

| Attempt | Starts / HTTP receipts | Unreceipted correlations |
|---|---|---|
| SDK1 | 7 / 6 | R3 |
| SDK2 | 8 / 7 | R1 |
| SDK3 | 6 / 5 | R1 |
| SDK4 | 9 / 3 | R3, R4, R5, R7, R8, R9 |
| SDK5 | 7 / 6 | R1 |

Every unreceipted start with a following start was followed about
91.095-91.352 seconds later. The existing adapter's 90-second HTTP timeout makes
transport timeout/retry behavior a plausible explanation, **not a verified
error code or cause**. The final SDK4 start has no following start before the
root deadline. Complete event times, observed usage, correlations and explicit
gaps are retained; missing response bodies, retry causes or token counts were
not reconstructed. These transport confounds preclude a latency or complete
cost-efficiency claim.

## Reference pricing, not actual billing

The same retained public OpenAI Standard short-context price snapshot was
applied to both harnesses:
<https://developers.openai.com/api/docs/pricing.md>, retrieved
`2026-12-16T14:44:47.345738Z`, source SHA-256
`90cf651d892771946e30bc821237c81e91666e1103491abe80000e2b36e5051d`.

USD per million tokens: ordinary input 2.00, cached input 0.10, 30-minute
cache writes 2.50, output 10.00. The common calculation treats ordinary,
cache-read and cache-write input as disjoint, and uses the 30-minute write-rate
assumption. Observed per-attempt input totals were below the short-context
threshold; missing SDK calls have no verified usage. The old Task 1-specific
claim about all requests being within that tier was not carried into these
results as a new measurement.

**These are reference estimates, not Azure tariffs, invoices or actual billed
amounts.** They exclude sandbox infrastructure and other charges. SDK BYOK
zero-valued native billing fields do not mean free inference. Complete SDK
reference cost and actual Azure cost are not available.

## Checks, reproducibility and repository status

Final checks: **273 passed, 7 skipped** in the core suite; **27 passed** in the
separate MAF suite, with two existing deprecation warnings. Ruff check passed;
**156 files** passed format check. Offline catalog checks had **0 errors**:
25 existing warnings for the normal catalog and 800 for the synthetic 1k case.
No dependencies or environments were combined or newly installed.

The Task 2 freeze verified before, throughout and after the benchmark, retaining
the manifest hash above. Both release-1842 v1/v2 freezes also verified before,
throughout and after. Their fixture tree remains
`b32d297c621cb79f99aa167d61f3f73f588c0307d32900a47fd533b6627ab14e`;
v2 hidden-test hash remains
`49790d86ee23f5774afcad3505c5ac8b7d60bdff6b028fa98600cd5eb8899f72`.
No original release-1842 result was changed or re-evaluated.

Local provenance:

- Starting checkpoint: `7c7846d00f1109f41df72365b0faf64a67b4e579`.
- Frozen task/validation: `128d64ca7bf6f5486600571b76ea4aadeda81560`.
- Controller executed for all ten attempts:
  `e8cc76b1b6aa75ddda43b93c97583f2f7893810d`.
- This report, reduced receipts, exact synthetic outputs and publication
  accounting are committed afterward; the final commit hash is reported in the
  CLI handoff rather than embedding a self-referential commit hash here.

All work is local on `agent-boundary`. Main remains
`81ddbcb2801a6d0fecb20eeff8879b1f631e5438`. No push, merge or PR was performed.
An unrelated, pre-existing untracked document remains unread and untouched.
After the final commit, the tracked working tree is clean; that pre-existing
untracked document is the only remaining status entry.
Credential-scan results and final preservation checks accompany the results.

This is one synthetic task, exploratory N=5 per configuration, with a known
disposition-specification ambiguity, incomplete SDK transport accounting,
different native defaults/tool granularity and a non-separately-protected
evaluator. **No broad winner, latency-superiority or governance-overhead claim.**
