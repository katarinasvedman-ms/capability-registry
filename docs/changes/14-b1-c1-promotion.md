# B1/C1 production promotion

**Recommendation: READY FOR REVIEW.** Two focused implementation commits were
extracted onto local `promote/gateway-reads-responses`, based on fetched
`origin/main` at `81ddbcb2801a6d0fecb20eeff8879b1f631e5438`.
No merge, rebase, push, PR, model call, sandbox or infrastructure operation
was performed. Validation used mocked transports and local test services.

## Sources and local implementation commits

Read `13-main-promotion-assessment.md` before extraction. Fetched source branch
`origin/agent-boundary` was
`d7dabfe60d0283d7fd2c4082c20df7631dbb8e6b`. Neither existing local branch
was moved; the new branch was created directly from `origin/main`, with no
upstream configured.

| Improvement | Source commit | Final local implementation commit |
|---|---|---|
| B1: signed gateway-profile reads | `1a2884a247d8090a5e587e629ae3745edf0a03ad` | `6b61762b1334e55630ddbb2c783d51b34b9b0aff` |
| C1: Responses selector | `3ecdd35cab86ab1299c6ddcfbd7d93e63cf19915` | `6dd01bc2c4abe2de3f6b1117af0587d6792f4df7` |

This report is committed separately after those two code commits so it can
record both immutable hashes. The report-only commit is the final local HEAD;
its exact hash is supplied in the completion handoff.

## Exact extracted changes

| File | Change |
|---|---|
| `governance\middleware\maf.py` | Add `require_lease=False`; combine that trusted profile floor with the existing policy lease decision. Keep policy/approval checks before signing and canonical argument checks before/after dispatch. |
| `consumer\app.py` | Enable the floor only for `/provider/leases` and profile-mode fixture execution. Ordinary `/leases` and reference execution retain existing policy. |
| `mocks\secured.py` | Verify leases, distinct execution assertions and replay consumption for all gateway-profile calls, including reads. Preserve the ordinary dispatcher and policy-first denial. |
| `tests\test_gateway_profile.py` | Adapt source read cases to main's `mock.get_build_status` ID. Cover signed versus ordinary read issuance, independent backend assertions, missing/malformed/invalid-signature leases, changed arguments, revoked scope, replay and audit redaction. Add pre-signing denials for scope, permission, required approval and schema-invalid read inputs. |
| `selection\model.py` | Use the trusted project `/openai/v1/responses` endpoint with `instructions`, `input`, `max_output_tokens`, strict `text.format` and `store=false`. Reject non-null `seed` before authentication; validate completed status and deployment/model identity. No retry or Chat fallback was added. |
| `tests\test_model_selection.py` | Retain main's policy-shortlist tests and IDs. Add positive Responses/model-alias/reasoning cases and negative malformed response/output/selection, refusal, mixed-refusal, missing/extra/wrong-type fields, outside-shortlist ID, unsupported-setting HTTP 400, HTTP 429 and timeout cases. Assert one request/evidence receipt and no credential in evidence. |
| `docs\setup.md` | Document the Responses project base, deployment capabilities, supported generation settings, model identity, seed migration and fail-closed behavior. |

B1's production logic matches the selected source hunks without importing
its runtime adoption. C1 additionally validates parsed selection JSON against
the requested response schema using the **existing** `jsonschema` dependency
and explicitly rejects malformed envelopes and mixed refusal/text output.
These directly coupled checks close malformed-output cases required by this
promotion; they do not change the Capability Registry schema or selection
permissions. Normal Responses reasoning items remain supported.

## Validation results

Python 3.13; existing core and MAF environments and lock files kept separate.
No dependency installation or manifest/lock change was needed.

| Check | Passed | Failed | Skipped |
|---|---:|---:|---:|
| MAF/governance: `test_governance_lease.py`, `test_governance_gateway.py`, `test_gateway_profile.py`, `test_gateway_scope.py` | 31 | 0 | 0 |
| Focused selector: `tests\test_model_selection.py` | 29 | 0 | 0 |
| Full core: `.\.venv\Scripts\python.exe -m pytest -q` | 73 | 0 | 5 |
| Offline sample catalog with `catalog\bindings.json` | 12 entries valid | 0 | 0 |
| Ruff lint, repository-wide | 0 findings | 0 | 0 |
| Ruff format check, repository-wide | 63 files formatted | 0 | 0 |

Focused selector cases are included in the core total, not additional
independent runs. Core skips are optional dependency paths; the four
governance modules were separately exercised in the MAF environment.
The MAF run emitted two existing native-MCP legacy-ping deprecation warnings.
No test failed. Initial format checks requested mechanical wrapping in the two
edited test files; the formatter applied it and final lint/format checks passed.

The MAF command was
`.\.venv-maf\Scripts\python.exe -m pytest -q tests\test_governance_lease.py tests\test_governance_gateway.py tests\test_gateway_profile.py tests\test_gateway_scope.py`.
Catalog validation used
`.\.venv\Scripts\python.exe -m tools.validate_catalog --offline --bindings catalog\bindings.json`.
Ruff used the core environment's `ruff check .` and `ruff format --check .`.

## Diff and secret review

Reviewed all seven implementation/test/setup files against `origin/main`.
The report is the only additional promoted file. Gitleaks 8.30.1 used default
rules, fully redacted output, no baseline/path suppressions and
`--ignore-gitleaks-allow`. B1 and C1 staged scans both found **zero leaks**;
the outgoing range `origin/main..HEAD` containing both implementation commits
also found **zero leaks**. The report's staged patch and final three-commit
outgoing range likewise passed with **zero leaks**.
No findings required suppression or exception.

No credentials, real deployment endpoints, private bindings, resource identities
or environment-specific configuration were introduced. New endpoint strings
are synthetic test hosts or the existing public placeholder naming pattern;
test access tokens and signing keys are generated locally, not committed.

Intentional exclusions: no `evals\`, `harnesses\`, benchmark/invoice fixtures,
results, controllers, Freehand adoption, SDK adoption, MAF inference factory,
`phase3_fixture` hook, retained catalogs, re-keying, schema/identity changes,
package rename, Dockerfile change or experimental runtime dependency.
Main's catalog, bindings, dependency manifests/locks and lease/signature formats
remain byte-identical to the base. Existing main adapters were not removed.
The earlier assessment and pre-existing untracked validation brief were not
staged or incorporated into this promotion.

## Migration and compatibility

Gateway-profile executable reads now receive and verify the signed lease that
the verifier already requires. Ordinary reference reads remain lease-free.
Callers must use the matching profile issuer and transport binding; do not
weaken the gateway to accommodate an unsigned read. Existing approval rules,
canonical input validation, replay protection and redacted audit remain in force.
The reference synthetic approval flag is still not a production approval system.

Selector model mode now requires a Responses-capable trusted Foundry project
and deployment supporting strict JSON Schema, `store=false`,
`max_output_tokens` and the configured `temperature`. Use the project base
without a trailing slash; keep deployment/model/version settings aligned.
Remove non-null `seed`; omitted or null seed is not sent. Chat-only settings
and endpoints are not compatibility fallbacks. HTTP failures/timeouts,
unexpected models, incomplete/refused responses or malformed structured output
fail closed. Static/BM25 selection and policy filtering are unchanged.

No unresolved implementation/test blocker was observed. Live deployment support
was deliberately not tested or changed; operator verification remains a rollout
prerequisite, not a claim established by these offline checks. The final branch
is local-only with no upstream; its tracked working tree is clean after the
report commit. Main and agent-boundary retain their original commits above.
