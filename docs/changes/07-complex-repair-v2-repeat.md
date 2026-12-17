# Exploratory Task 1 v2 repeats: stopped at the artifact-handoff gate

## Outcome

The resumed comparison executed the first **FH, CP** pair, then stopped.
**FH1 passed all 11 independently executed v2 acceptance groups. CP1 is INFRA,
not a task failure:** its complete-release upload returned HTTP 400. Only a
six-file modified-source ZIP was downloadable; the complete corrected release
was not. The existing conditional repeat gate therefore remained closed.

The remaining eight scheduled attempts were **not run**. CP's hidden results
are null, not zero scores. No agent was re-prompted, repaired by the controller,
replaced or reexecuted. In particular, the controller did not manufacture a
complete CP release by overlaying its partial ZIP on the initial fixture.

This is **exploratory, planned N=5 per configuration**, with only one executed
attempt per configuration. **V2 was revised after the v1 results. The evaluator
is not yet in a separately protected location. No winner or latency claim is
made.** This is not a completed N=5 comparison.

## Baseline and resumed preflight

| Item | Verified evidence |
|---|---|
| Branch | `agent-boundary` |
| Starting HEAD | `7927ea1c7a88a8163d21511d527cbc74a5b0e65d` |
| HEAD message | `Record stopped exploratory v2 repeat preflight` |
| V2 freeze commit | `c80f78513dc54aeb7535acd423f68479f72899db` |
| Starting tree | Tracked files clean; unrelated untracked validation brief left unread and untouched |
| Frontier | `ab-phase3-frontier` / `gpt-6.1-sol` / `2026-09-29`; `NoAutoUpgrade` |
| Actual capacity | **300,000 TPM / 300 RPM**, each with a 60-second renewal period |
| SKU | `GlobalStandard`, capacity 300 |
| Gateway | Existing alias and registration advertise only `/openai/v1/responses`, pointing to the required deployment |
| Freehand | Official `0.1.5`, commit `67a968330f376e5b3791e2778caf27cd908c5781`; clean checkout |
| Copilot | Existing `agent-boundary-test:1`, `kind=prompt`, `microsoft_copilot_preview`; expected principal verified |
| Network | Protected VNet, NSG and DNS readbacks matched before and after |
| Freeze checks | Both original commands passed before and after execution |

The owner's capacity setting was read back, not inferred from the SKU. No
capacity or other infrastructure setting was changed. The earlier failed
token-refresh preflight remains separately recorded under
[`run-20261217T095234Z`](../../evals/complex_repair/v2/results/run-20261217T095234Z/)
and commit `7927ea1`; it was not counted as an attempt.

During local controller preparation, Windows `az.cmd` executable resolution and
a comparison of Azure CLI-added nullable serialization fields were corrected.
Neither correction changed an actual model identifier, frozen evaluator,
runtime, infrastructure setting or agent attempt. The successful resumed
preflight was recorded at `2026-12-17T10:12:46.421163Z`.

The required verification commands and their full output were shown:

```powershell
.\.venv\Scripts\python.exe -m evals.complex_repair.freeze
.\.venv\Scripts\python.exe -m evals.complex_repair.v2.freeze
```

### Conditional repeats and budget

`evals/complex_repair/rubric.json`, `execution.repeat_gate`, requires:

> Both arms complete the native input/repair/export workflow and their outputs are independently inspectable.

The v2 rubric inherits this requirement in `unchanged`. It is an artifact-handoff
condition, not a requirement that every hidden test pass. FH1 supplied an
inspectable complete release; CP1 did not. Thus position 3 was not started,
although the separate three-consecutive-INFRA rule was not triggered.

The inherited metadata describes the older four-attempt schedule. This new
request explicitly specified N=5 and its ten-position order; that run-level
sampling difference was recorded without modifying either frozen rubric.
Conditional repeats never began. The original **600-second task budget** was
retained; no attempt timed out.

## Actual model and inference evidence

The live alias, model registration, deployment and agent definition matched.
Scoped model-resource audit and billing records then independently matched
**all 16 repair-model requests**, plus four CP preparation requests, to the
same model/version. API/native token totals reconciled exactly with those
records. The managed agent definition and identity were unchanged afterward.

| Setting | FH1 actual observation | CP1 actual observation |
|---|---|---|
| Model transport | Eight `POST /default/models/openai/v1/responses`, all HTTP 200 | Agent Responses invocation; matched `create_response` and `responses` model operations |
| Reasoning effort | `medium` in every outbound model body | Not exposed; definition's `summary=detailed` is not an effort setting |
| Temperature | Omitted on the wire; effective provider default unknown | Internal effective value not exposed |
| Maximum output tokens | Omitted on the wire; provider limit not assumed | Internal effective limit not exposed |
| Streaming | `true` in actual requests | Responses SSE observed |
| Model tools | Native `bash` function | Native shell, `view`, `apply_patch`, Foundry file upload observed |
| Parallel tools | `false` on the wire | Internal setting not exposed |

The managed literal upstream HTTP URL is not exposed and is not reconstructed
from the public endpoint. External `tools: []` in the agent definition did not
disable its observed native tools. FH preserved its native shell, memory and
meter. Its meter's unknown-cost numeric zero was not treated as free inference.

Both task inputs matched all 16 frozen initial-file hashes. FH used a fresh ACA
guest; CP used a fresh conversation/workspace, with native staging verified
before the frozen outcome-only task. No evaluator or controller credential was
provided to either agent workspace. Only v2 acceptance ran, in a separate,
fresh controller-owned evaluator guest, with the complete frozen bundle:

```text
python -m evals.complex_repair.v2.acceptance <candidate-directory>
```

Bundle hashes were checked before and after execution. No candidate code ran on
the controller. No v1 or pre-freeze evaluation was used.

## Attempt ledger

UTC timestamps below bound each entire attempt, including observable overhead;
they are not active-execution comparisons.

| Order | Attempt | Start UTC | End UTC | Outcome | Hidden groups |
|---:|---|---|---|---|---|
| 1 | FH1 | 10:15:58.117 | 10:20:28.588 | Verified success | 11/11 pass |
| 2 | CP1 | 10:20:29.288 | 10:22:54.582 | INFRA: complete-release upload HTTP 400 | Not executed; null |
| 3 | CP2 | -- | -- | Not run: gate closed | Null |
| 4 | FH2 | -- | -- | Not run: gate closed | Null |
| 5 | FH3 | -- | -- | Not run: gate closed | Null |
| 6 | CP3 | -- | -- | Not run: gate closed | Null |
| 7 | CP4 | -- | -- | Not run: gate closed | Null |
| 8 | FH4 | -- | -- | Not run: gate closed | Null |
| 9 | FH5 | -- | -- | Not run: gate closed | Null |
| 10 | CP5 | -- | -- | Not run: gate closed | Null |

All timestamps are on **2026-12-17**. Exact timestamps, the 11 individual group
names/results, actual test-command fragments, both final agent explanations,
tool counts, artifact/file hashes and correlation ledgers are in
[`results.json`](../../evals/complex_repair/v2/results/run-20261217T100635Z/results.json).

### Verified outcomes and failures

FH1's money, currency, invalid-input/fail-closed, legacy, idempotency, live
HTTP/SQLite, integrity, public-suite, startup and reproducible-release groups
all passed. Its native public suite ran 14 tests. No hidden FUNCTIONAL,
PACKAGING or INTEGRITY failure was observed.

CP1's native complete-release upload returned exactly:
`Failed to upload file: HTTP 400.` The agent subsequently exported only
`release-1842.1-modified-files.zip` (5,369 bytes, six source/documentation files).
There was no tarball in it. The controller's failing handoff check was
`INFRA: missing or ambiguous exported corrected release`; inspection established
that the complete release was missing, not ambiguous.

This is an **INFRA handoff failure**, not a fabricated packaging-test failure.
CP's statement that 17 tests passed, and its visible native test commands, do
not establish independent hidden-test success. No hidden group was executed or
assigned a failure for CP1. The partial ZIP was downloaded again read-only for
evidence; the missing release was neither recreated nor requested from the agent.

| Captured output | SHA-256 |
|---|---|
| FH1 complete release | `9d35926ad6ce1f21dda936396d5a0162424f55212ebec7b1c4210cb67db53ac5` |
| CP1 partial modified-files ZIP | `7927ca7a53ac6facd0b65bfc3d116d9621821cd8fd7ce3e226acfe8c7d2e17b4` |

`FH1.patch` is the complete downloaded source-release diff.
`CP1-partial.patch` covers only actually exported modified files and is not a
reconstructed complete release. Applying the FH patch to a clean frozen
snapshot reproduced all 17 downloaded source-file hashes, without executing
candidate code. Binary exports and raw traces stay in ignored local artifacts.

## Measured accounting

Task-only model usage below excludes CP's separately measured preparation turn.
Reasoning tokens are already part of output tokens, not added a second time.

| Measure | FH1 | CP1, retained INFRA attempt |
|---|---:|---:|
| Repair-model requests | 8 | 8 |
| Input tokens | 43,413 | 139,900 |
| Cached input tokens | 30,856 | 128,790 |
| Output tokens | 4,056 | 5,309 |
| Reasoning tokens | 434 | 998 |
| 30-minute cache-write tokens | 10,623 | 11,086 |
| Native tools: shell / file / apply_patch / governed | 7 / 0 / 0 / 0 | 4 / 18 / 1 / 0 |
| Task reference cost, USD | 0.0740711 | 0.093732 |
| Native active time, seconds | 90.600 | Not separately observable |
| Controller task-response envelope, seconds | 91.183 | 101.634, includes native export |
| Whole-attempt wall time, seconds, descriptive only | 270.474 | 145.293 |

CP preparation additionally consumed four model requests, 39,520 input tokens,
28,685 cached input tokens and 659 output tokens, at **USD 0.036540** reference
cost. CP's preparation-plus-task reference total is **USD 0.130272**.
Its API-reported cache-write field was zero; billing records, not that zero,
supplied the actual cache-write accounting above.

The fixed pricing snapshot was retrieved **2026-12-16T14:44:47Z** from
<https://developers.openai.com/api/docs/pricing.md>, and reused before these
attempts. USD per million tokens: uncached nonwrite input 2.00, cached input
0.10, 30-minute writes 2.50, 12-hour writes 5.00, output 10.00. Every request
was below the snapshot's 272,000-input-token short-context threshold.
[`pricing.json`](../../evals/complex_repair/v2/results/run-20261217T100635Z/pricing.json)
retains the source digest/date. These are **OpenAI reference-price estimates,
not an Azure tariff or invoice**. Actual Azure cost is unknown.

### Descriptive summaries, not N=5 estimates

Each median and range below has only **one observed attempt**. CP's INFRA usage
is retained, not dropped from accounting or counted as a task failure.

| Configuration | Scored / verified successes / INFRA | Total tokens median [range] | Requests | Tools | Task reference cost/success | Active seconds |
|---|---|---|---|---|---|---|
| FH | 1 / 1 / 0 | 47,469 [47,469-47,469] | 8 [8-8] | 7 [7-7] | USD 0.0740711 | 90.600 [90.600-90.600] |
| CP | 0 / 0 / 1 | 145,209 [145,209-145,209] | 8 [8-8] | 23 [23-23] | Undefined | Not observable |

CP has no task-success rate or scored task failure. Zero verified successes is
a count, not a zero task score. Missing attempts are excluded from all summaries.

### Overhead and timing limits

FH provisioning took 11.007 s, runtime staging 70.882 s, fixture staging
0.350 s and controller artifact export 0.153 s. The separate evaluator's
provisioning/runtime staging took 12.606 / 70.443 s; hidden execution took
5.382 s. Other controller handoff/cleanup time remains in descriptive total wall.

CP input upload plus agent readback took 13.237 s; its native preparation
response took 19.382 s. Managed sandbox provisioning and exclusive native file
export time are not separately exposed. Buffered SSE item arrival times were
not substituted for a native execution clock, nor subtracted to manufacture a
comparable active-time measurement. The 101.634 s response envelope is therefore
not presented as CP active-only latency. Follow-up partial-ZIP recollection is
outside the original attempt's wall interval.

No model 429 was observed in either attempt or CP preparation. All matched model
operations were HTTP 200. FH recorded zero throttle waits/restarts/crashes.
CP's internal retry policy/count is opaque; no retry count is inferred from
successful model operations. One native file upload failed HTTP 400, followed by
a successful upload of a different, partial artifact. No task retry or re-prompt
occurred. Model-diagnostic ingestion lag was handled by later read-only queries,
not new model requests.

## Preservation, checks and limitations

Both owned ACA guests were deleted and independently returned GET 404. The
managed conversation is retained as synthetic trace evidence. Protected
network readbacks and the existing agent definition/identity matched afterward.
No registry, lease, gateway policy, RBAC, model capacity, DNS, NSG, egress,
sandbox policy or frozen evaluator/fixture/prompt/rubric/manifest was changed.
No new live negative-network probes are claimed for this pair; current policy
readbacks and existing offline security regressions provide preservation
evidence.

Core/evaluation: **240 passed, 7 optional skips**. MAF/governance: **27 passed**,
with two existing MCP ping deprecation warnings. Ruff lint/format passed.
Offline catalog checks had **0 errors**, with the existing **25 / 800 warnings**.
The existing Phase 3 freeze and both repair-suite freezes passed. No protected
conformance repository was accessed. No main change, PR, push, merge, Task 2 or
full 30-task evaluation occurred.

Different hosting, Agent Boundary availability, native system prompts, context
and cache behavior, Python builds, opaque managed limits and unobservable
managed active/export timing remain confounds. Both used Python 3.13.18, but
different compiler/build dates; cgroup limits were not exposed in either
guest filesystem. Fresh guests/conversations do not imply cold provider prompt
caches; those caches were not reset or controlled. Governance tools were available in FH's existing configuration
but no governed business action occurred in this software-repair task.

The supported conclusion is an **artifact-delivery compatibility blocker in
this CP attempt**, not a software-repair or harness-performance ranking. The
predeclared handoff gate, rather than a favorable functional result from one
arm, determined the stop.
