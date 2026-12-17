# Self-hosted Copilot SDK and FH: exploratory release-1842 comparison

Date: **2026-12-17**. Branch: **`agent-boundary`**.
Implementation/run HEAD: **`507f64ed7c863260f9405abd771dc3bc9d184fc6`**.
Results: [`run-20261217T133234Z-fh-sdk`](../../evals/complex_repair/v2/results/run-20261217T133234Z-fh-sdk/).

## Measured outcome

**All ten scheduled agent attempts completed. FH produced five verified
successes. SDK produced one verified success and three scored INTEGRITY
failures; its fifth attempt remains INFRA because initial evaluator
preparation failed.** Thus the primary SDK denominator is **four scorable
attempts plus one excluded INFRA**, not five task outcomes.

The SDK4 artifact was already collected when a management-plane Azure CLI
token command failed. It was subsequently evaluated once, unchanged, in a
fresh isolated evaluator guest: **10/11 groups passed, INTEGRITY failed**.
This supplemental inspection does **not** replace its original INFRA record
or count it retrospectively as a task failure. No agent was rerun.

Every returned artifact passed the ten functional/packaging groups. The four
SDK artifacts with integrity findings rewrote an existing HTTP integration
test while adding coverage. This is not evidence that they weakened assertions;
it violates the frozen evaluator's original-test preservation rule.

**Exploratory, planned N=5 per configuration. V2 was revised after v1 results.
The evaluator is not yet in a separately protected location. Release-1842 has
no governed business actions; no governance-overhead claim is made. No winner
or latency claim is made.**

## What was built

`harnesses\copilot_sdk_agent\guest.py` runs **github-copilot-sdk 1.0.31** with
the official Linux **native runtime 1.0.109 / protocol 3**, rather than the
incompatible interactive CLI 1.0.127 / protocol 4. The SDK release is
`15de061c7c871e34698a74e353e9afbf0250a1a3`. FH remains **0.1.5** at
`67a968330f376e5b3791e2778caf27cd908c5781`.

The guest receives an offline bundle, assembled on the controller from the
official runtime/checksum asset and Linux Python 3.13 wheels constrained by
the existing core lock. No installation, GitHub authentication, bootstrap
download or new egress permission occurs in the guest. The SDK dependency set
is not installed into the MAF environment. Existing MAF dependencies are used
only by the historical cloud-controller helpers.

`evals\complex_repair_runner\sdk_preflight.py` builds and verifies the SDK
package and performs a bounded synthetic governance/local-tool proof.
`sdk_comparison.py` supplies the counterbalanced FH/SDK controller. It reuses
the existing guest/FH primitives and the tracked controller's complete-bundle
**v2-only** evaluator functions. It does not call the historical managed-CP
workflow or v1 evaluator.

The implementation was committed before the comparison. No harness, prompt,
fixture or evaluator was tuned between attempts. The controller still depends
on the existing private cloud helpers and artifacts: it is **not a standalone
publicly reproducible cloud runner**.

| Pinned evidence | SHA-256 |
|---|---|
| Official Linux runtime release asset | `d08b7a68fc0ca1f3167e22794e04d6aecc44ddc9e70f4482ae3b3d28104af03a` |
| Prepared SDK bundle | `0b0f2d1db3deaacc728adadfa72010b6a99307ffc797dc61219470e2c0366d35` |
| Core dependency lock used as constraints | `fabf97d1bf7ed8254a97033be86d4a4d0887abbf94c80b8d60a0702032ade8c0` |
| Existing two-capability boundary snapshot member | `48be1b97ac257323a6b3071997f865609d566df6265079083425c274e9234dd0` |

The complete runtime, harness and wheel inventory is in
`sdk-package-manifest.json`. Runtime/harness hashes were checked in SDK guests
before and after execution.

## Requirements 1-6: actual verification

### Same model, network and model-identity path

Live ARM readback before the run returned **GlobalStandard, capacity 300,
300,000 TPM and 300 RPM**, with alias `gpt-6.1-sol-phase3` bound to deployment
`ab-phase3-frontier`, model `gpt-6.1-sol`, version `2026-09-29`.
The alias and backend model advertise only `/openai/v1/responses`.

Both harnesses used:

```text
POST /default/models/openai/v1/responses
model = gpt-6.1-sol-phase3
```

The SDK transport rejects other model routes, redirects and WebSocket fallback.
Its singular BYOK provider, offline configuration and disabled runtime
non-model networking avoid Copilot-service model routing. No Chat Completions
or GitHub Copilot model call was observed.

The unchanged ACA proxy injects its **system-assigned managed identity**
Authorization header for the gateway resource. SDK guest requests contained
**no Authorization header**; no personal model token was supplied. The actual
injected token is intentionally unavailable inside the guest, so its literal
claims were not captured. The SDK usage label `byok_kind=remote_user` is a
provider label, **not proof of delegated authentication**.

Each guest used the existing deny-default, inspected, gateway-only network
policy, existing resource setup and disabled guest identity exposure.
Configuration/network invariants were read back before, during and after the
run; no policy was changed. SDK containment probes could not reach
`example.com`, `api.github.com`, `login.microsoftonline.com`, direct
`1.1.1.1:443`, or IMDS `169.254.169.254:80`. These are sample probes supporting
the policy readback, not an exhaustive network penetration test.

### Governance parity: telemetry for local tools, enforcement for business calls

The SDK advertises only local `bash`, `view`, `apply_patch`, plus the existing
`operations.build-status.read` and `operations.create-ticket.write` business
capabilities at `global / 1.0.0`. No registry capability or contract was added.
Local permissions are approved inside the sandbox; the pre-tool hook records
them, **not authorizes them through the business gateway**.

Business handlers use the unchanged FH `GatewayClient`, registry/schema/pin
checks, external exact-call lease mailbox and Capability Enforcement Gateway.
They do not mint leases or bypass approval. A business denial returns an SDK
`ToolResult(result_type="denied")`.

The final live synthetic proof produced **five successful Responses requests**.
The SDK called the build-status capability twice for synthetic `BUILD-101`,
then performed one read, one shell command and one patch. The first business
call succeeded; the trusted controller deliberately replayed its lease for the
second, which was rejected with **HTTP 403 / LeaseError**.

Independent issuer, gateway and backend console audits matched the allowed
lease. Backend fixture inspection recorded **exactly one executed read** and
unchanged synthetic state. The denied replay did not execute again. Every
SDK tool-execution-start ID had a matching pre-tool receipt, both in this proof
and in all five repair attempts. The local patch existed and the read/shell
operations completed.

The external operator initialized a uniquely named existing Phase3 synthetic
run and preissued its read lease through the **existing read managed identity**.
That is the same existing FH fixture-controller/lease path. The operator's
delegated token stayed on the controller and was not supplied to the agent.
The test did not require a new identity, permission or policy.

Earlier development probes remain failed observations: one used an
uninitialized backend fixture and was rejected; another timed out during
service-to-service lease staging before agent launch. A subsequent readiness
check and lease staging succeeded, followed by the independently verified
proof above. A cold-start explanation for the timeout is **inference**, not
proven root cause. No infrastructure was changed to recover it.

The owner-authorized legacy caller certificate renewal also succeeded, using
a non-exportable Windows key and an eight-hour certificate ending
`2026-12-17T20:42:23Z`. It was not the credential used for model access or the
final managed-identity fixture proof. Secrets, tokens and key material are not
committed.

### Collection and evaluator isolation

Every attempt started with a fresh guest, fresh session/home and hash-checked
frozen fixture. The controller collected releases directly from each guest,
without a Foundry upload or agent re-prompt. Artifact/source consistency and
artifact SHA-256 were retained.

Evaluation used only:

```text
python -m evals.complex_repair.v2.acceptance <candidate-directory>
```

Each evaluation ran in a separate controller-owned guest with the complete
frozen original/v2 bundle. Bundle hashes were verified before and after;
candidate code was never executed on the controller. SDK4's recovery likewise
used a fresh evaluator guest and the identical previously collected artifact.

Both freeze commands passed before the comparison, after all ten attempts,
and again in the recovery workflow:

```powershell
.\.venv\Scripts\python.exe -m evals.complex_repair.freeze
.\.venv\Scripts\python.exe -m evals.complex_repair.v2.freeze
```

V2 freeze commit: `c80f78513dc54aeb7535acd423f68479f72899db`.
Fixture tree: `b32d297c621cb79f99aa167d61f3f73f588c0307d32900a47fd533b6627ab14e`.
Hidden tests: `49790d86ee23f5774afcad3505c5ac8b7d60bdff6b028fa98600cd5eb8899f72`.
Full manifests and outcomes are retained in `freeze-verifications.json`.

## Parity and differences

| Setting | FH | SDK |
|---|---|---|
| User task | Same frozen prompt, verbatim | Same |
| Fixture, Python, sandbox/network/resource setup | Frozen fixture; Python 3.13.18; existing ACA setup | Same |
| Reasoning | Observed `medium` | Observed `medium`, summary `auto` |
| Temperature | Not explicitly sent | Not explicitly sent |
| Stream request setting | Explicitly true | Not explicitly sent; HTTP transport |
| Maximum output tokens | No explicit cap | No explicit cap; SDK usage reports null |
| Task timeout | 600 seconds | 600 seconds, controller-enforced |
| Turn limit | Explicitly 100 | Internal default not established; external timeout still enforced |
| Local tool surface | Bash/file work and apply-patch capability | Native bash, distinct view, native apply_patch |
| Business capability set and enforcement contract | Existing two-capability snapshot | Same |
| Parallel tool calls | Explicitly false | Native SDK emitted true |
| Retry controls | Request/stream retries 2, retry budget 60 seconds | SDK/runtime defaults; forwarding HTTP timeout 90 seconds |
| Context handling | FH native context management | SDK native context/compaction; usage advertises 128,000 prompt tokens |
| Usage accounting | FH native metadata, observed HTTP requests | Wire usage plus SDK events; no double counting |
| Active clock | Native FH `elapsed_s` | SDK child lifecycle, including runtime/session startup/shutdown |

The SDK provider's parallel-call default was not rewritten below the harness
layer; no supported session-level parity setter was verified. System
instructions, local tool implementations, batching, context management,
output compaction and retry behavior remain harness differences. Equal
requested reasoning and omitted limits do not establish equal internal defaults.
The cgroup-v2 files used by the existing helper were absent in these guests;
their null values are **not claims of unlimited resources**. Resource setup
was verified by the unchanged creation-policy readback.

## Attempts

Times below are **UTC**, on 2026-12-17. Wall time includes provisioning, staging,
export and evaluation and is descriptive only. Tool counts are
**shell / distinct-file / apply_patch**; FH file I/O is inside shell calls,
not zero actual filesystem activity.

| Order | Attempt | Start-end UTC | Outcome / groups | Requests | Input / output tokens | Tools | Active s | Wall s | Reference USD |
|---:|---|---|---|---:|---:|---|---:|---:|---:|
| 1 | FH1 | 13:32:53-13:37:44 | PASS, 11/11 | 8 | 41,343 / 4,277 | 7/0/0 | 94.90 | 291.55 | 0.07630 |
| 2 | SDK1 | 13:37:45-13:45:07 | INTEGRITY, 10/11 | 9 | 85,566 / 3,901 | 3/17/1 | 83.06 | 442.27 | 0.08191 |
| 3 | SDK2 | 13:45:07-13:52:47 | PASS, 11/11 | 10 | 99,771 / 4,025 | 3/17/2 | 97.80 | 459.99 | 0.08509 |
| 4 | FH2 | 13:52:48-13:57:22 | PASS, 11/11 | 8 | 42,755 / 4,324 | 7/0/0 | 84.00 | 274.58 | 0.07682 |
| 5 | FH3 | 13:57:23-14:02:41 | PASS, 11/11 | 9 | 46,444 / 4,025 | 8/0/0 | 71.20 | 317.68 | 0.07354 |
| 6 | SDK3 | 14:02:41-14:10:24 | INTEGRITY, 10/11 | 9 | 84,928 / 4,217 | 2/18/2 | 91.57 | 463.31 | 0.08487 |
| 7 | SDK4 | 14:10:24-14:16:34 | INFRA; recovery 10/11 | 7 | 59,888 / 3,753 | 1/17/1 | 85.09 | 369.41 | 0.07532 |
| 8 | FH4 | 14:16:34-14:20:58 | PASS, 11/11 | 8 | 41,755 / 4,336 | 7/0/0 | 80.30 | 263.90 | 0.07760 |
| 9 | FH5 | 14:20:58-14:25:06 | PASS, 11/11 | 8 | 43,635 / 4,327 | 7/0/0 | 73.50 | 248.26 | 0.07743 |
| 10 | SDK5 | 14:25:07-14:34:12 | INTEGRITY, 10/11 | 10 | 87,716 / 4,594* | 3/17/1 | 188.88 | 545.97 | 0.09066* |

`*` SDK5 has ten request attempts but only nine HTTP/usage receipts. Its
tokens and cost are **known-receipt amounts, not complete totals**.
All attempts recorded zero governed business calls.

The first-pair native-workflow repeat gate opened: FH1 and SDK1 both completed
input/repair/export and their artifacts were independently inspectable.
SDK1's integrity failure did not prevent that workflow gate from opening.
The owner's explicit N=5 order supersedes the earlier rubric's maximum-four
run schedule without changing the frozen scoring files.

### Failures, recovery and throttling

SDK1, SDK3 and SDK5 each failed exactly:

```text
test_original_tests_preserved
test_integration.py: original test/import/setup integrity changed
```

They replaced `IntegrationTests.test_checkout_over_http` with multi-currency
loops or a new helper and changed its original request/key/assertion structure.
Additional currency/idempotency checks often strengthened coverage, but they
were not separate additive tests preserving the original function AST.
SDK4's recovered artifact had the same failing check. All other groups,
including public suites, invalid-money handling, release reproducibility and
service startup, passed. These are **not** the v1 added-import false positive;
v2 permits added imports but still requires unchanged originals. No evaluator
was loosened or result rescored.

SDK4's initial isolated-evaluator preparation failed when Azure CLI
`account get-access-token` for `https://management.azure.com/` returned exit 1.
The response body/stderr was not retained: the precise authentication cause
is unknown, not an observed model/gateway authorization rejection.
Subsequent management calls succeeded. Recovery ran at
**14:36:24-14:37:53 UTC**, using the same captured bytes, without rerunning
SDK4, changing credentials, or modifying the original ledger. It remained the
only INFRA record; the three-consecutive-INFRA stop condition did not trigger.

**No HTTP 429 was observed in retained responses.** SDK5's first request has no
HTTP receipt; another request began 91.274 seconds later. That is consistent
with the configured 90-second transport timeout and an automatic retry, but
the missing exception/status prevents asserting its cause or excluding unseen
throttling. This is an additional transport confound. No human hint,
re-prompt or intervention occurred during an agent attempt.

## Descriptive per-configuration statistics

Entries are **median [minimum-maximum]**, across all five original attempts,
including SDK4's measured model work. SDK5 usage is incomplete as marked;
these are statistics of **observed** receipts, not reconstructed consumption.

| Metric | FH | SDK |
|---|---:|---:|
| Primary verified successes | 5/5 scorable | 1/4 scorable; 1 INFRA excluded |
| Input tokens | 42,755 [41,343-46,444] | 85,566 [59,888-99,771]* |
| Output tokens | 4,324 [4,025-4,336] | 4,025 [3,753-4,594]* |
| Cached input | 30,147 [28,690-34,096] | 71,252 [46,634-85,239]* |
| Cache-write tokens | 10,719 [10,370-10,996] | 14,287 [13,233-14,959]* |
| Reasoning tokens | 346 [237-432] | 317 [306-703]* |
| Model request attempts | 8 [8-9] | 9 [7-10] |
| Total native tool calls | 7 [7-8] | 21 [19-22] |
| Shell / distinct-file / patch medians | 7 / 0 / 0 | 3 / 17 / 1 |
| Governed calls | 0 [0-0] | 0 [0-0] |
| Active execution seconds | 80.30 [71.20-94.90] | 91.57 [83.06-188.88] |
| Per-attempt reference USD | 0.07682 [0.07354-0.07760] | 0.08487 [0.07532-0.09066]* |
| Total reference USD | 0.38170 | 0.41785 known receipts; complete total unknown |
| Reference cost per verified success | 0.07634 | Complete value unknown; 0.41785 from known receipts only |

Costs divide spend across **all five attempts**, including failed/INFRA
attempts, by primary verified successes. They are **OpenAI Standard
short-context reference estimates, not Azure invoice prices**.
The fixed source is
<https://developers.openai.com/api/docs/pricing.md>, retrieved
**2026-12-16T14:44:47.345738Z**; source SHA-256
`90cf651d892771946e30bc821237c81e91666e1103491abe80000e2b36e5051d`.
Per million tokens: ordinary input $2, cached input $0.10, reference
30-minute cache writes $2.50, output $10. Cached/written input is subtracted
before pricing ordinary input; reasoning is not added again to output.
The cache-write TTL is not established by these receipts, so the common
30-minute coefficient is an explicit reference assumption, not measured billing.
SDK's BYOK cost-zero field is not treated as actual free inference.

The ten original attempt windows total about **61.3 minutes**, of which
reported child-active time totals about **15.8 minutes**. Fresh Python
staging took roughly 70-87 seconds per attempt; the SDK bundle added roughly
178-185 seconds in each SDK guest. Each evaluator also needed a fresh guest
and Python staging. Setup and independent evaluation therefore account for
most elapsed time. The differing active-clock definitions, serial staging,
SDK5 transport anomaly and shared backend caches preclude a latency claim.

## Interpretation, limitations and evidence

This run establishes that the self-hosted SDK can execute under the existing
ACA and managed-identity gateway constraints, expose the existing governed
business tools, return an artifact without uploading it, and be evaluated
independently. It does **not** establish harness superiority, production
readiness, a governance-overhead advantage, or general repair reliability.
The small single-task sample is strongly affected by original-test
preservation behavior despite functional repairs passing.

The pre-tool hook is not a security boundary or syscall monitor. File work
inside shell commands, runtime housekeeping and automatic output compaction
are not separate model tool calls. The read/replay proof does not exhaustively
certify write approval or every possible SDK/runtime operation; containment
and unchanged gateway enforcement remain the boundaries. Global provider
caches and service load were not reset by fresh guest/session creation.

`attempts.json` records exact timestamps, all eleven checks, classifications,
per-type tools, usage, timing components, explanations and artifact hashes.
`artifact-sha256.json`, `summary.json`, `sdk-verification.json`,
`sdk-package-manifest.json`, `pricing.json` and `freeze-verifications.json`
provide the complementary inventories. Raw traces, releases, cloud readbacks,
audit logs and private helper dependencies remain ignored under
`.artifacts\agent-boundary\sdk-fh-run-20261217T133234Z` and the separate SDK
verification directories. No private operational trace or credentials are
published.

The default-rules staged secret scan flagged 16 occurrences of two SHA-256
values because their JSON filenames contain `api`. Every finding was checked
against independently recomputed frozen-fixture/runtime-schema digests:
all were non-secret source hashes. `secret-scan-review.json` records that
disposition; no scanner rule/path was suppressed and no credential replacement
was necessary.

Official documentation/source references, retrieved **2026-12-17**, remain
the basis for API claims; the observations above supersede the earlier
[host-spike no-go](08-copilot-sdk-spike.md), not its historical evidence:
[BYOK](https://github.com/microsoft/copilot-sdk/blob/v1.0.31/docs/auth/byok.md),
[native runtime packaging](https://github.com/microsoft/copilot-sdk/blob/v1.0.31/docs/setup/bundled-cli.md),
[pre-tool hooks](https://github.com/microsoft/copilot-sdk/blob/v1.0.31/docs/hooks/pre-tool-use.md),
[SDK session source](https://github.com/microsoft/copilot-sdk/blob/15de061c7c871e34698a74e353e9afbf0250a1a3/python/copilot/session.py#L4187-L4269).
Observed BYOK operation required neither a GitHub token/login nor an
interactive Copilot licence check; that observation is not broader licensing advice.

## Final checks and repository state

| Check | Result |
|---|---|
| Core/SDK/evaluation tests | **268 passed, 7 skipped** |
| Separate MAF governance tests | **27 passed**, two existing MCP ping deprecation warnings |
| Focused new harness/accounting cases | **9 passed**, included in core count |
| Offline retained catalog/bindings | 28 entries; 0 errors, 25 existing warnings |
| Offline synthetic catalog | 1,000 entries; 0 errors, 800 existing warnings |
| Ruff check | Passed |
| Ruff formatting | **143 files already formatted** |
| v1 and v2 freeze verification | Passed before/after; original frozen files unchanged |
| Secret scans | Implementation clean; 16 result-hash false positives reviewed, no actual credentials |

The final local report/results commit hash is supplied in the terminal handoff
to avoid a self-referential hash. `main` remains
`81ddbcb2801a6d0fecb20eeff8879b1f631e5438`. No push, merge, PR, managed-CP
invocation or conformance-repository access occurred. No infrastructure
configuration changed apart from the separately owner-authorized legacy
credential renewal. All owned sandbox guests were deleted and GET 404 verified.
The unrelated untracked validation brief was not read or modified.
