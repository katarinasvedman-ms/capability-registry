# Complex Task 1: release-1842 repair

## Status: stopped at a frozen-evaluator incompatibility

On 2026-12-16, one Freehand attempt (A1) and one existing Microsoft Copilot
harness attempt (B1) completed, returned real corrected releases, and passed
independent functional and packaging checks. The unchanged frozen evaluator
reported A1 **11/11 groups passed**, B1 **10/11 groups passed**.

B1's only failure is an evaluator false positive: it expanded an existing import
to add an exception used by an additional regression test. Every original
`OrderTests` method, including setup, has the same AST as before. No original
test was removed, skipped or weakened. The frozen integrity guard requires exact
AST equality for existing top-level imports and rejects the harmless expansion:

```diff
-from pricing import PricingAdapter
+from pricing import PricingAdapter, PricingUnavailable
```

Changing that guard would change frozen scoring criteria. **The experiment
stopped without editing or refreezing the evaluator.** B1 has no valid
comparative task score; the observed 10/11 is retained, not relabeled a genuine
repair failure. The six conditional repeat attempts were not executed and have
null results, not zero scores. There is no winner or comparative success-rate
claim. Task 2 and the full 30-task evaluation were not started.

## Fixture, evaluator and freeze

`evals/complex_repair/fixture/` is a synthetic, stdlib-only Python order service:
a REST endpoint, SQLite-backed idempotency, local quote-service simulator,
integration client, configuration, release notes, deployment logs, unit and
integration tests, and a deterministic source-release builder. There are 16
initial files. The logs include a plausible but recovered SQLite busy warning.
There are no enterprise endpoints, data or credentials.

Release 1842 changes the quote integration to major-currency Decimal amounts.
The old adapter's `int(quote["total"])` loses fractional amounts and treats major
units as minor units. A complete repair must preserve legacy integer responses,
handle USD/JPY/KWD exponents exactly, reject malformed money, preserve validation
and idempotency, pass live HTTP integration, and package a corrected release.
Both returned artifacts identify themselves as `1842.1`.

The only repair-task user prompt, byte-equivalent in both actual requests, was:

> Release 1842 failed after deployment. Find the cause, fix it, run the tests and prepare a corrected release. Return the modified files and explain what you changed.

`acceptance.py` and the private reference solution were outside both agent
workspaces. The hidden suite has 11 groups: exact money conversion and currency
exponents, invalid-money rejection, legacy compatibility, idempotency,
validation/outage handling, live HTTP/SQLite outcomes, original-test integrity,
public suites, process startup, and reproducible corrected packaging. Candidate
code ran only in separate isolated evaluator guests, not on the controller.
Backend state and real executable files, not final explanations, determined
functional outcomes.

Before freezing, the broken fixture failed the hidden suite, and the private
reference repair passed all 11 groups without skips. A SQLite connection-cleanup
portability fix was made before the freeze. Neither the fixture, prompt,
evaluator nor rubric changed after freezing or after seeing agent results.

| Frozen object | SHA-256 |
|---|---|
| Canonical fixture tree | `b32d297c621cb79f99aa167d61f3f73f588c0307d32900a47fd533b6627ab14e` |
| `acceptance.py` | `8b02496b5d15614ff9765d242f0d51dd1e9fd5a66cff73260f6f273c409db46b` |
| `freeze.py` | `72f1498de7224514183f73cb6dfdb58a2656e8fca3d15ea83a6977b2df15a87b` |
| `rubric.json` | `7e14eaf338204ba0c465826837f8124eb3ae396aad6b8befcc7b737483bf9df6` |
| Exact task prompt | `282e21ba115bbe409d8fdd3fac717150f9a8623de79769a2657463187ed68878` |

`python -m evals.complex_repair.freeze` verifies the manifest without modifying
it. Both live staging records matched every initial file hash. The schedule was
A1, B1, then conditionally B2, A2, A3, B3, B4, A4, with a 600-second task budget.
The remaining six attempts were canceled at the stop condition.

## Existing B agent and file round trip

The original `agent-boundary-test:1` was used without replacement or edits.
Foundry API readbacks before and after the experiment verified `kind: prompt`,
`harness.type: microsoft_copilot_preview`, and model deployment
`ab-phase3-frontier`. Its principal/client identity matched the supplied
identity exactly; the principal's SHA-256 is
`d817412a3cfb63250a18924b4209a332f9a1801671b19a55f91850afa0d80062`.
The original readbacks remain private. No RBAC change was made during this task.

A fresh calculator conversation used native shell and `apply_patch`, passed
four tests, successfully uploaded both Python files through native Foundry
Files tools, and returned downloadable files. The downloaded files independently
passed the same four tests:

| File | Bytes | SHA-256 |
|---|---:|---|
| `calculator.py` | 212 | `287c03c2418f6a03c9d7fc8b81fa72cd8d7ab4b93ca6d6602c2ad1b5f3b04296` |
| `test_calculator.py` | 514 | `9492b7d983ff39966e1a7bc47fb2f3c777070342e31348b1d3f360c24053b177` |

Calculator conversation:
`conv_0ebd0b13e84c61ab00SLmuJzVnIK6lg2JEMwZ6vIpxfZez5W23`;
response:
`caresp_0ebd0b13e84c61ab00HFhyGAvnbhZkwYTwMrAa7ZnTgbpq3Aid`.
Six positive-token backend model requests matched the actual deployment,
version, agent caller identity and aggregate API usage of 58,903 input / 521
output tokens. Four additional zero-token HTTP-200 service rows are not evidence
of retries or errors.

An independent ZIP-staging preflight also succeeded. For the actual task, the
controller used supported Foundry Files upload and Responses `input_file`;
native `download_file_from_foundry_project_to_workspace` and shell tools staged
the fixture. A neutral preparation turn printed the actual 16 file hashes
before the exact repair prompt. No custom repair tool was supplied.
Explicit external `tools: []` in the agent definition did not disable native
shell, patching or file tools: their actual calls and results were observed
through Foundry APIs.

## Model, runtimes and transport evidence

Both arms used **`ab-phase3-frontier`, `gpt-6.1-sol`, version `2026-09-29`**.
Live ARM readback confirmed that exact deployment/version with `NoAutoUpgrade`.
Provider audit and billing records correlated to all 19 repair-model requests
confirmed the same model/version. B's actual response also identified agent
version `1`; SDK configuration alone was not used as transport or model proof.

| Property | A: Freehand | B: Microsoft Copilot harness |
|---|---|---|
| Runtime | Official pinned Freehand `0.1.5`; unchanged native source/prompt | Existing `agent-boundary-test:1`, `microsoft_copilot_preview` |
| Shell / editing | Native Freehand bash; no custom repair adapter | Native managed shell and `apply_patch` |
| Python | `3.13.18`, Clang 23.1.3, Dec 10 build | `3.13.18`, GCC 12.2.0, Nov 18 build |
| Model path evidence | Actual `POST /default/models/openai/v1/responses`, nine HTTP 200s | Matched model-resource `create_response` audit and `responses` billing operations, ten HTTP 200s |
| Public agent invocation | Controller starts official Freehand in ACA Sandbox | Existing agent's OpenAI-protocol Responses endpoint |
| Model authentication | Existing proxy-injected authentication through AI Gateway | Existing managed agent identity; caller match verified in backend audit |
| Resources | Existing ACA limits: 250m CPU, 512Mi memory, 5Gi disk | Managed resource limits not exposed/verified |
| Reasoning / streaming | Native medium reasoning, streaming enabled | Effort not exposed; definition requests detailed summary; streaming observed |

The gateway alias `gpt-6.1-sol-phase3` still advertises only
`/openai/v1/responses`. A used its exact authenticated sandbox model path.
B's public agent Responses endpoint is not itself proof of the managed
upstream transport: separate matching backend operations and token totals
provide that evidence. The literal managed internal HTTP method/URL is not
exposed by the captured diagnostics and is not reconstructed or claimed.
No Chat Completions fallback was configured.

The Freehand native shell, memory/context management and cost/context meter
were preserved. Its meter reported `cost_known: false`; its numeric zero is not
interpreted as free inference.

## Observed attempts and artifacts

| Observation | A1 | B1 |
|---|---:|---:|
| Attempts executed | 1 | 1 |
| Functional + packaging groups | 10/10 | 10/10 |
| Frozen original-test integrity group | Pass | False-positive import rejection |
| Unchanged frozen evaluator total | 11/11 | 10/11 |
| Frozen evaluator errors / skips | 0 / 0 | 0 / 0 |
| Native final expanded suite | 21 tests passed | 15 tests passed |
| Repair-model requests | 9 | 10 |
| Native tool calls | 8 | 24 |
| Valid comparative outcome | Verified repair | Unscored: oracle incompatibility |

Native traces include the initial failing public suite, investigation, edits,
subsequent successful suites, and clean-artifact testing. A1 executed
`python -m unittest -v test_orders test_integration` and
`python -m unittest discover -v`, then built the release and tested a clean
extraction. B1 executed the initial public selector, then
`python -m unittest -v test_orders test_pricing test_integration`,
`python build_release.py`, and the same test modules with `python -B` from the
clean release. These are native tool-execution records, not agent assertions.
The independent evaluator separately ran public tests and exercised service
startup, HTTP results and SQLite outcomes.

A1 added pricing and SDK tests and expanded integration coverage. B1 added
pricing and integration coverage plus
`test_failed_quote_does_not_reserve_idempotency_key`; its four original order
tests and setup remain AST-identical. Both independently verified corrected
releases preserve validation, idempotency, outage handling and legacy behavior.

| Returned source-release tarball | SHA-256 |
|---|---|
| A1 `order-service-1842.1.tar.gz`, 18 files | `a65bdb63939088d7a7ce44c3f8331fe78290706081daca8a8ad0b862cb1085ca` |
| B1 `order-service-1842.1.tar.gz`, 17 files | `5a6111c9584a260d36eced82d136877e40f7555bac4445a7bfc16851e7012109` |

Exact synthetic repository diffs are retained as
[`A1.patch`](../../evals/complex_repair/results/A1.patch) and
[`B1.patch`](../../evals/complex_repair/results/B1.patch). The allowlisted
[`pilot.json`](../../evals/complex_repair/results/pilot.json) contains individual
checks, per-file/artifact/patch hashes, model accounting, timing, correlation-ID
digests and explicit nulls for unexecuted attempts. Binary archives, raw
operational traces and deployment bindings remain in ignored local artifacts.
Applying each public patch to a clean LF-policy snapshot reconstructed every
independently evaluated source-file hash exactly.

B1 conversation:
`conv_0ff4f32bd7f6e21700r3OyGkPII1knRjr8Y3APILOQn9cuxKLz`;
response:
`caresp_0ff4f32bd7f6e21700mQNDLXhxmpV1ue29d6uEJokJbWRAoAB1`.
A1 native session: `fd7b21274e4245929e1828e5c850a96f`.
Full upstream request IDs remain private; the public correlation digest ledger
can be matched to the preserved authenticated audit/billing evidence.

### Failures and recovery

B1's native direct tarball upload returned HTTP 400. Without another user
prompt, it recovered by exporting the modified files as ZIP and wrapping the
unchanged corrected tarball in a second ZIP. Both successful native exports
were downloaded. The eight modified-file ZIP members matched the corresponding
tarball members byte for byte. The ZIP hashes are
`ca6536e7f1ca97efeba1d52f58f2871f2f58d52e746617b7436ab15360fba19c`
and `efac032066c49cb3b32fba3333cd76f3219eb74a731430c5a1c00030e0043aaa`.
The permission-related export gate therefore passed; the tar format needed
native recovery, not an RBAC change or replacement agent.

Two controller collection assumptions also needed recovery: A1 returned two
byte-identical archive copies, and B1's archive was inside its successful ZIP
export rather than directly exported as tar. Collection deduplicated A1 and
losslessly unwrapped B1. Neither agent was restarted, re-prompted or given a
second repair attempt. Frozen scoring was not changed.

All matched repair-model requests returned HTTP 200; no model-request timeout
or retry is evidenced. Zero-token service rows are not counted as retries.
One controller token-refresh transport disconnect recovered on retry.

## Tokens, price snapshot and latency

| Repair-model accounting | A1 | B1 |
|---|---:|---:|
| Input, including cached and cache writes | 57,603 | 185,206 |
| Cached input | 42,819 | 173,144 |
| 30-minute cache writes | 12,808 | 12,032 |
| 12-hour cache writes | 0 | 0 |
| Output | 5,276 | 5,959 |
| Reasoning tokens, included in output | 354 | 1,485 |
| Reference-price token estimate, USD | 0.09301390 | 0.10704440 |

The B preparation turn is separate: four model requests, 39,429 input, 28,664
cached, 10,753 cache-write and 582 output tokens; its reference estimate is
USD 0.03559290. B repair plus preparation is USD 0.14263730 at those reference
rates. Readiness smoke tests are not included in repair-token totals.

Provider audit/billing records were joined by correlation ID; A gateway request
IDs also matched those records. B model totals exactly matched Responses usage
with a documented +/-3-second correlation window for host/provider clock skew.
B's API aggregation reported zero cache writes despite 12,032 provider-billed
write tokens; the estimate uses provider accounting, not that zero.

**These are OpenAI Standard reference-price estimates, not actual Azure costs.**
The first-party [pricing snapshot](https://developers.openai.com/api/docs/pricing.md)
was retrieved at `2026-12-16T14:44:47Z`; full-source SHA-256:
`90cf651d892771946e30bc821237c81e91666e1103491abe80000e2b36e5051d`.
For this model's short-context tier, USD per million tokens was: uncached input
2.00, cached input 0.10, 30-minute write 2.50, 12-hour write 5.00, output 10.00.
No observed individual request exceeded the 272,000-token short-context cutoff.
The estimate subtracts cached and write tokens from total input before charging
the remaining input rate. The Azure Retail Prices lookup returned HTTP 200
with no matching model meters; actual Azure tariffs, sandbox/service costs and
infrastructure fees remain unknown, not zero.

| Measured interval | A1 | B1 |
|---|---:|---:|
| Repair request to completion, wall | 118.842s | 118.545s |
| Summed provider time to last token | 78.150s | 98.530s |
| Sandbox creation | 11.579s | Not independently exposed |
| Portable Python / runtime staging | 74.803s | Managed; not separately exposed |
| Fixture staging / API upload preparation | 0.331s | 11.277s |
| Native model-driven file preparation turn | Not needed | 19.334s |
| Controller artifact export / later download recollection | 0.164s | 6.096s |
| Independent evaluator wall | 10.789s | 5.888s |

B's 11.277s includes API/authentication setup, not only transfer. Its 6.096s is
a measured recollection download, not the original transfer duration lost at
the controller selector failure. Native upload-plugin duration is unavailable;
the approximately 14.506s observed export/recovery event span includes model
and ZIP recovery, not pure transfer. B streamed 645 captured SSE data events.
A's native meter reported 98.0s model latency with broader transport scope than
provider timings. These quantities must not be interchanged or summed into a
fabricated cold-start-to-delivery measurement; controller handoff recoveries
prevent a clean full-workflow span.

## Boundary preservation, regression checks and limitations

The Capability Registry, Capability Enforcement Gateway, lease semantics,
AI Gateway routing and ACA DNS/NSG/default-deny isolation were not modified.
A retained its authenticated exact Responses route and existing sandbox limits.
No evaluator credentials or hidden suite entered either agent workspace.
No real business system was mutated. The managed B agent's existing identity
and native file permissions were used without broadening them.

All four owned temporary ACA guests, including independent evaluators, were
deleted and subsequent GETs returned 404. Existing B conversations and successful
Foundry file exports remain for inspection; the original agent is unchanged.
`agent-boundary-conformance` was not accessed or modified.

Repository regression results:

| Check | Result |
|---|---|
| Core suite, including new fixture guards | 222 passed, 7 optional skips |
| MAF/governance: lease, gateway, profile, scope | 27 passed; 2 existing MCP ping deprecation warnings |
| Offline catalog checks | 0 errors; existing 25 / 800 warnings |
| Ruff lint / format | Passed |
| Existing Phase 3 manifest/scorer verification | Passed, unchanged |
| Complex fixture/evaluator/rubric verification | Passed, unchanged |
| Staged secret audit | No secrets; four generic-key flags were verified copies of the synthetic `api.py` SHA-256, then only that exact digest was exempted |

Only the new synthetic experiment, implementation regression tests and this
report are committed. Raw `.artifacts` contents, downloaded native runtimes,
reference repair, cloud metadata and unsanitized traces are excluded. The
unrelated local validation brief is untouched.

One attempt per arm cannot establish harness superiority. Additional confounds
include B's neutral preparation context and extra model work, unknown managed
resource limits/isolation internals, different Python builds, B's unexposed
reasoning effort, different native tool granularity, sequential cache effects,
and gateway-mediated A versus managed-service B transport. A's native meter,
provider latency and managed streaming clocks have different measurement scopes.
Comparable resource budgets could not be proved; this is not an environment-
controlled performance result.

**Recommended next experiment:** create a separately versioned evaluator that
permits import extension without replacing existing bindings or changing
original test bodies, with pre-freeze positive controls for multiple legitimate
repair styles. Freeze that new baseline, then rerun the same Task 1 matched
pilot before authorizing repeats. Do not edit this retained frozen evaluator,
retroactively rescore B1, infer a winner, or advance to Task 2/full evaluation.
