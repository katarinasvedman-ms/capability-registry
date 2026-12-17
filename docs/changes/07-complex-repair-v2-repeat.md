# Exploratory Task 1 repeats: stopped at preflight

## Outcome

**No benchmark attempts were started.** Preflight step 3 failed: the read-only
Azure deployment query exited with a token-refresh transport error before
returning deployment capacity. The requested **300,000 TPM and actual RPM
could not be verified**. This does not establish a capacity mismatch.

The explicit instruction to stop on any preflight failure was applied. No
second deployment query, authentication recovery, agent invocation, sandbox
creation or infrastructure change followed the failure. There are no task
scores, artifacts, explanations, token/cost measurements or timing comparisons
to report. Unexecuted results are null, not failures or zero scores.

This was a planned **exploratory, N=5 per configuration** comparison, not a
completed N=5 experiment. The v2 evaluator was revised after the v1 results and
is not yet in a separately protected location. There is **no winner or latency
claim**.

## Preflight evidence

| Item | Observed |
|---|---|
| Branch | `agent-boundary` |
| HEAD | `c80f78513dc54aeb7535acd423f68479f72899db` |
| HEAD message | `Add frozen v2 deployment-repair evaluator` |
| Commit that froze v2 | `c80f78513dc54aeb7535acd423f68479f72899db` |
| Starting tree | Tracked files clean; dirty only because the unrelated `docs/Download Agent Boundary validation brief.md` was untracked |
| V1 freeze verification | Passed, exit 0; full JSON output retained |
| V2 freeze verification | Passed, exit 0; full JSON output retained |
| Capacity readback | Failed before returning deployment metadata |
| Observed TPM / RPM | Unknown / unknown |
| Gate and inference-setting preflight | No operational progression beyond failed step 3 |

The unrelated brief was not opened, staged or changed. Main was not checked
out or modified.

Both requested commands were executed and their complete outputs shown:

```powershell
.\.venv\Scripts\python.exe -m evals.complex_repair.freeze
.\.venv\Scripts\python.exe -m evals.complex_repair.v2.freeze
```

Full machine-readable evidence is under
[`run-20261217T095234Z`](../../evals/complex_repair/v2/results/run-20261217T095234Z/):
`preflight.json`, both `preflight-freeze-*.json` outputs, and both
`post-stop-freeze-*.json` outputs. The freezes were checked again after the
stopped preflight; the frozen files were not edited.

### Capacity query failure

The attempted operation was `az cognitiveservices account deployment show`
for the existing `ab-phase3-frontier`, requesting SKU, model, provisioning
state and rate limits. It was read-only.

The command exited 1 while Azure CLI/MSAL was refreshing its authentication
token:

```text
requests.exceptions.ConnectionError:
Connection aborted: RemoteDisconnected;
remote end closed connection without response.
```

No deployment response or model HTTP status was obtained. The owner's stated
300,000 TPM allocation is recorded as the required value, not as observed
capacity. Neither TPM nor RPM was inferred from an old snapshot or a SKU
conversion. Capacity, RBAC and all other infrastructure were left untouched.

### Existing conditional repeat gate

The definition is `evals/complex_repair/rubric.json`,
`execution.repeat_gate`:

> Both arms complete the native input/repair/export workflow and their outputs are independently inspectable.

`evals/complex_repair/v2/rubric.json` inherits that gate through its `unchanged`
requirement. This is a successful workflow/artifact-handoff condition, not a
requirement that every hidden test pass. The initial paired workflows must
provide inspectable outputs before conditional repeats proceed. No new pair
was run, so no fresh repeat gate was evaluated or declared open.

The inherited v1 execution block also records a maximum of four attempts per
arm, whereas this request proposes five. That sampling difference is recorded
explicitly; no frozen rubric was rewritten and no run-level sampling override
was exercised because preflight stopped. The frozen task timeout is 600
seconds, matching report 06; the 30-minute fallback was therefore unnecessary.

### Effective inference settings

There was no new inference request from either configuration. Consequently
no current effective reasoning effort, temperature, output-token limit or
active tool set was observed. Historical settings were not silently promoted
to current measurements.

| Requested configuration | Current attempt evidence |
|---|---|
| FH: official Freehand 0.1.5, pinned commit, native Responses through the existing gateway alias | Not measured; no guest or inference attempt started |
| CP: existing `agent-boundary-test:1` managed Copilot harness | Not measured; no new agent-definition query or conversation after the stop |

Managed Copilot's internal defaults remain opaque unless an actual supported
readback or request trace exposes them. They are not assumed equal to Freehand.

## Planned order and unexecuted attempts

| Position | Configuration | Status | Hidden groups / artifact / metrics |
|---|---|---|---|
| 1 | FH | Not run: preflight stopped | Null |
| 2 | CP | Not run: preflight stopped | Null |
| 3 | CP | Not run: preflight stopped | Null |
| 4 | FH | Not run: preflight stopped | Null |
| 5 | FH | Not run: preflight stopped | Null |
| 6 | CP | Not run: preflight stopped | Null |
| 7 | CP | Not run: preflight stopped | Null |
| 8 | FH | Not run: preflight stopped | Null |
| 9 | FH | Not run: preflight stopped | Null |
| 10 | CP | Not run: preflight stopped | Null |

For each configuration, executed attempts are zero. Verified success counts,
task-failure counts, per-attempt INFRA classifications, token/request/tool
statistics, median/range, cost per verified success and active execution times
are undefined. No pricing snapshot was applied and cost is unknown, not zero.
There is no total-workflow or active-time comparison.

The capacity query is a **preflight infrastructure failure**, not a
FUNCTIONAL, PACKAGING or INTEGRITY failure from an evaluated artifact. No
attempt reached any of the 11 hidden groups. No candidate code was executed,
on the controller or in a guest.

No model requests, model 429s or attempt retries occurred. Azure CLI's internal
authentication transport retries are not separately exposed by the failure
trace. No second readback was launched. The three-consecutive-INFRA-attempt
rule was not activated because no attempts existed.

## Checks and preservation

After stopping, existing local checks completed:

| Check | Result |
|---|---|
| Core/evaluation suite | 240 passed, 7 optional skips |
| MAF/governance suite | 27 passed; 2 existing MCP ping deprecation warnings |
| Ruff lint / format | Passed |
| Offline retained / synthetic catalogs | 0 errors; 25 / 800 existing warnings |
| Phase 3 frozen dataset/scorer verification | Passed; no runs executed |
| Both repair-suite freeze verifications, before/after stop | Passed |

Only new result/evidence files and this report are committed. The v1 historical
files and all frozen v2 evaluator, fixture, prompt, rubric and manifest files
remain unchanged. No registry, lease, policy, agent definition, model capacity,
AI Gateway, DNS, NSG, egress or sandbox-policy change was made.
`agent-boundary-conformance` was not read, cloned or modified. No PR, push or
merge was performed.

## Interpretation and limitations

The only new operational observation is an unavailable capacity readback caused
by an authentication transport disconnect. It says nothing about either
harness's software-repair ability, model cost, success rate or latency.

For a future run, different hosting, Agent Boundary governance, harness
defaults, Python builds and opaque Foundry resource limits remain confounds,
not controlled parity. The evaluator's post-v1 revision and its location in the
same implementation repository must remain explicit in any later analysis.

The request also ended mid-sentence after
`Stop conditions: any preflight failure; any need to`. No missing stop
conditions were invented. The already explicit preflight-failure condition was
sufficient to stop this run before any attempt or infrastructure mutation.
