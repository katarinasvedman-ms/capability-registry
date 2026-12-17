# SDK/FH comparison: business-call verification prerequisite blocked

Date: **2026-12-17**. Branch: **`agent-boundary`**.
Starting HEAD: `99206859986895bc812169360fbfcc836dbb17a8`.

## Outcome and corrected governance requirement

**The owner's correction to requirement 3 is accepted. Local sandbox tools
do not need a new gateway capability.** Shell, file and patch operations are
to remain sandbox-contained, with SDK pre-tool telemetry only. The existing
business capabilities must retain their external lease issuer, gateway
verification, approval and audit path. No contract or registry extension is
necessary for that design.

**A different prerequisite prevents the required live allowed/denied
business-call proof:** no usable credential is configured for the existing FH
lease-issuer caller, and that application's registered certificates have all
expired. The historical FH proof helper solves this by temporarily changing
the application's certificate credentials. That identity-configuration change
was not performed under the current no-infrastructure-change requirement.

No SDK benchmark implementation was completed, no new guest or model session
was started, and **none of the ten benchmark attempts was started**. This is
not the earlier controller-host SDK model 403, not a finding of missing model
RBAC, and not a failure of the corrected local-tool governance design.

This is **exploratory, planned N=5 per configuration, N=0 executed**.
**Release-1842 has no governed business actions; no governance-overhead claim
is made. The evaluator is not yet in a separately protected location. No
winner claim is made.** No success-rate, cost or latency comparison exists.

## Actual read-only authentication evidence

At `2026-12-17T12:30:15.942521+00:00`, the controller read the deployed consumer's
configuration through an ARM resource **GET** and read Entra application
credential metadata. The live caller policy exactly matched the retained FH
configuration. It contained three configured caller principals, all reported
by the directory as service principals of type `Application`.

For the specific application used by the retained FH trusted-controller
helper, the observed credential metadata was:

| Credential type | Actual result |
|---|---|
| Certificates | Five registered; expiration timestamps below; all expired at observation time |
| Password credentials | None |
| Federated credentials | None |
| Controller environment credential binding | `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, `AZURE_CLIENT_CERTIFICATE_PATH` and `AZURE_TENANT_ID` all unset |

```text
2026-12-10T08:30:12Z
2026-11-27T08:16:56Z
2026-11-20T08:45:44Z
2026-11-19T08:33:58Z
2026-11-17T14:00:14Z
```

Separately, at `2026-12-17T12:29:23.814141+00:00`, an existing Azure CLI token
for `https://ai.azure.com` was decoded in memory solely to compare its identity
with the configured issuer callers. It was **delegated**, and its identity
was **not** in that allowlist. The live policy readback subsequently confirmed
that the retained allowlist used for this comparison was unchanged.
The token was not persisted or sent to the issuer, model route or SDK agent.
No personal-token workaround was used.

These are actual metadata/configuration observations, **not** a newly observed
issuer HTTP denial or an SDK-path allowed/denied proof. No inference request,
business invocation, lease issuance or gateway request was made in this task.
The live service's signing, replay and backend execution paths were therefore
not recertified.

### Why reusing the earlier helper would change infrastructure

The retained FH proof implementation is explicit:

1. `phase2b\run_reference.py` invokes `native.auth.main(exercise)`.
2. `phase2b\run_native.py` obtains that authentication helper from
   `phase2a\diagnose_consumer.py` and uses its authenticated HTTP client for
   the existing consumer's `/provider/leases` endpoint.
3. `diagnose_consumer.py:29-78` generates a private key in memory, appends a
   temporary certificate with `az ad app credential reset --append --cert`,
   then authenticates as the existing application using `CertificateCredential`.
   Its `finally` block removes that temporary certificate. The private key
   is not persisted.

Those private helpers were **read, not executed or imported for their main
workflow**. No certificate was appended, renewed, reset or deleted.
The missing local credential was not replaced by a fabricated lease, signing-key
extraction, another workload's identity or a new caller permission.

The current consumer source also explains the constraint:
`governance\runtime.py:85-136` checks the caller token signature, audience,
tenant and allowlisted object identity. `consumer\app.py:305-348` applies the
existing policy/approval middleware to `/provider/leases`.
`adapters\freehand\controller.py:20-61` obtains the exact-call lease from that
external authority; it does not mint authority locally.

### Evidence retention

Raw deployment readback, application identity, caller lookup metadata and
command outputs remain in the ignored private directory:
`.artifacts\agent-boundary\sdk-comparison-20261217\`.
No token contents, private keys, live bindings or deployment configuration
are committed.

| Retained evidence file | SHA-256 |
|---|---|
| `issuer-auth-readonly.json` | `ef0ea54d48af9d6d003bd5f8707bfa2080f8efad55c36e6456f12cfd6093fce3` |
| `issuer-application-readonly.private.json` | `996f0d283b2210cf553c3a00820f9761a98362ca0946cfbb0c2bbfaf0c6cf916` |

## Exact owner action needed

Provide a usable credential for the **existing FH trusted lease-caller
application**, or explicitly authorize renewal/registration of its temporary
certificate credential. The exact application ID is retained in
`issuer-application-readonly.private.json` under
`freehand_caller_application_id`; it is the `APP` constant used by the existing
`phase2a\run_leases.py` helper.

Any credential must stay with the external controller, outside the sandbox
and source control. It is for the existing business lease issuer, **not model
access**. No new caller, role assignment, gateway permission, model permission
or sandbox/network rule is proposed. A personal model-access RBAC grant would
not address this prerequisite.

After that prerequisite, Linux SDK startup, actual gateway-only model routing,
local-tool telemetry coverage, containment and the live business-call proof
still need verification before any benchmark attempt. They are not represented
as completed here.

## Boundary and parity findings, not new run results

The unchanged FH boundary snapshot exposes exactly:
`operations.create-ticket.write` and `operations.build-status.read`, each
`global` / `1.0.0`. Its retained `workspace/boundary.json` member SHA-256 is
`48be1b97ac257323a6b3071997f865609d566df6265079083425c274e9234dd0`.
No local-shell capability needs to be added.

`tools\sandbox_isolation.py` configures the Responses-only guest route with
managed-identity Authorization-header injection for
`https://ai.gateway.azure.com`; guest identity exposure is disabled. That is
the path the SDK must reuse, rather than the delegated controller-host probe
in report 08. This is configuration/source evidence, **not fresh SDK wire
evidence or captured proxy-token claims**.

The intended comparison remains FH 0.1.5 at
`67a968330f376e5b3791e2778caf27cd908c5781` versus self-hosted SDK, using alias
`gpt-6.1-sol-phase3`, deployment `ab-phase3-frontier`, model `gpt-6.1-sol`,
version `2026-09-29`, Responses only. The retained FH settings are medium
reasoning, output-token cap omitted/null, and a 600-second task timeout.
No new SDK output-cap, tool-set, context-management or telemetry parity was
verified. SDK Linux runtime packaging and resource fit remain untested.

Different native tool implementations, context handling and SDK defaults
remain potential confounds until measured. Foundry-managed CP was not invoked
or substituted. No previously collected FH result is counted as a new attempt.

## Planned ledger: no attempts started

The prerequisite stopped execution before the run, not during an attempt.
These entries are neither task failures nor INFRA outcomes; there was no
three-consecutive-INFRA streak.

| Position | Configuration/attempt | Outcome |
|---:|---|---|
| 1 | FH1 | Not started: verification prerequisite blocked |
| 2 | SDK1 | Not started: verification prerequisite blocked |
| 3 | SDK2 | Not started: verification prerequisite blocked |
| 4 | FH2 | Not started: verification prerequisite blocked |
| 5 | FH3 | Not started: verification prerequisite blocked |
| 6 | SDK3 | Not started: verification prerequisite blocked |
| 7 | SDK4 | Not started: verification prerequisite blocked |
| 8 | FH4 | Not started: verification prerequisite blocked |
| 9 | FH5 | Not started: verification prerequisite blocked |
| 10 | SDK5 | Not started: verification prerequisite blocked |

| Configuration | Executed / verified successes | Token/request/tool median and range | Cost per verified success | Active-time median/range |
|---|---|---|---|---|
| FH | 0 executed; successes not measured | N/A | N/A | N/A |
| SDK | 0 executed; successes not measured | N/A | N/A | N/A |

All eleven per-group results, request/token/tool/governed-call accounting,
reference cost, active versus provisioning/staging/export/evaluation time,
429 observations and returned-artifact SHA-256 values are **unmeasured**.
There is no new price-source snapshot or inference-cost estimate. No candidate
code or acceptance evaluation was executed on the controller or elsewhere.

## Checks and preserved state

The existing documented offline checks were rerun after the investigation:

| Check | Actual result |
|---|---|
| Core, SDK and evaluation regression suite | **259 passed, 7 skipped** |
| Separate MAF/governance suite | **27 passed**, two existing MCP ping deprecation warnings |
| Offline retained catalog/bindings | 28 entries; 0 errors, 25 warnings; structurally valid, schema only |
| Offline synthetic catalog | 1,000 entries; 0 errors, 800 warnings; structurally valid, schema only |
| Ruff check | Passed |
| Ruff format check | **137 files already formatted** |
| Original and v2 freeze verification | Both passed before the original prerequisite inspection and again after the corrected-governance credential investigation |

Full final freeze command output is retained privately as `freeze-v1.txt`
and `freeze-v2.txt`. The fixture-tree SHA-256 remains
`b32d297c621cb79f99aa167d61f3f73f588c0307d32900a47fd533b6627ab14e`;
the v2 hidden-test SHA-256 remains
`49790d86ee23f5774afcad3505c5ac8b7d60bdff6b028fa98600cd5eb8899f72`.
No frozen evaluator, fixture, prompt, hidden test, rubric or manifest changed.

Only this report is included in the task's local commit. The final HEAD is
provided in the terminal handoff rather than embedding a self-referential hash.
`main` remains `81ddbcb2801a6d0fecb20eeff8879b1f631e5438`.
No infrastructure changed; no push, merge, PR or conformance-repository access
occurred. The unrelated untracked validation brief was not read or modified.
