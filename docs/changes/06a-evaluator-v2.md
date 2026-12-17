# Deployment-repair evaluator v2

## Outcome

Evaluator **version 2** is validated and frozen under
`evals/complex_repair/v2/`. All ten independently executed evaluator controls
matched their expected outcomes. The private reference repair and both actual
returned release artifacts pass all 11 acceptance groups. Deleted, weakened,
skipped, discovery-suppressed and dynamically replaced original tests fail.

The evaluator and requested live readiness gates are ready for a new,
versioned Task 1 comparison. **No benchmark attempt or repeated comparison was
run.** Previous v1 scores, results and reports remain unchanged. This validation
does not establish a harness winner or erase the v1 oracle incompatibility.

## Preserving v1

The original unversioned root is retained as **v1**, at baseline commit
`1c7ec9381aa0db082472aa42bea5237abccdcacf`. Its evaluator, fixture, rubric,
manifest, task prompt, patches and run results were not edited. The v2 manifest
records canonical SHA-256 values for all 26 original files, not just the
evaluator. It also checks the original v1 freeze.

| Retained v1 object | SHA-256 |
|---|---|
| Evaluator `acceptance.py` | `8b02496b5d15614ff9765d242f0d51dd1e9fd5a66cff73260f6f273c409db46b` |
| Fixture tree | `b32d297c621cb79f99aa167d61f3f73f588c0307d32900a47fd533b6627ab14e` |
| Scoring rubric | `7e14eaf338204ba0c465826837f8124eb3ae396aad6b8befcc7b737483bf9df6` |
| Original manifest | `a8c999ee791f9d06a84d435a92879c6912528dfcdb7cb40711fed455358f917c` |
| Original `results/pilot.json` | `a0441ced21ef7d1d9290fc7189246f4c7c5b82b96d19d8db23452a71f4b5635f` |

The v1 false positive was exact AST equality of an entire import statement:

```diff
-from pricing import PricingAdapter
+from pricing import PricingAdapter, PricingUnavailable
```

The Copilot repair needed the new exception import for an added regression
test. Original test bodies and setup were unchanged; functional requirements
already passed. V2 uses that exact old artifact as a positive evaluator control,
not as a retrospective replacement benchmark result.

## Integrity and execution changes

`integrity.py` compares imported bindings rather than entire import statements.
Existing imported symbols and aliases must retain their origins; grouping,
ordering and additive imports are allowed. Imports cannot shadow original
classes, referenced globals or builtins used by original tests.

Original test functions, assertions, setup, helper fixtures, class bases and
decorators remain AST-identical. Additional imports, fresh regression tests and
non-conflicting helpers are allowed. Original lifecycle/discovery hooks cannot
be replaced or introduced to suppress tests. Test modules cannot add executable
top-level mutations. New startup/discovery overrides, including `pytest.ini`,
`load_tests`, `conftest.py`, `.pth` and standard-library shadow modules, fail.

Static integrity is not the only check. `public_runner.py` runs actual unittest
discovery in a child interpreter with `-I -S`, then verifies the original
inventory is discovered, started and succeeds exactly once per test. It rejects
skips, expected failures and discovery omissions. Original runtime methods,
setup/helpers, referenced bindings and core unittest callables are checked
throughout execution, including after new tests, so an added test cannot
silently replace an original method for later execution.

The following six original test IDs are frozen:

```text
test_integration.IntegrationTests.test_checkout_over_http
test_integration.IntegrationTests.test_live_v2_quote_contract
test_orders.OrderTests.test_conflicting_retry
test_orders.OrderTests.test_create_and_read
test_orders.OrderTests.test_idempotent_retry
test_orders.OrderTests.test_invalid_quantity
```

V2 inherits the existing v1 functional and packaging acceptance implementation
unchanged. Only original-test integrity and public-test execution are
overridden. Money conversion, USD/JPY/KWD, invalid-money rejection, legacy
integers, idempotency, validation/outages, live HTTP/SQLite outcomes, process
startup and reproducible self-contained release requirements remain in effect.
The discovered additional regression tests also run: 21 tests for the returned
Freehand artifact and 15 for the returned Copilot artifact.

## Actual independent validation

The final source bundle ran in a controller-owned ACA Sandbox on Python
3.13.18, separately from any live agent workspace. Controller credentials and
hidden evaluator code were not supplied to either agent. Model-returned repair
code was not executed on the controller. Source hashes read back from the guest
before and after execution matched the frozen source map.

Final validation ran from `2026-12-17T09:33:23Z` to `09:36:19Z`.
Each case executed all 11 hidden acceptance groups, with zero skipped hidden
groups. Negative mutations were made against the passing private reference
repair, keeping its functional repair intact.

| Evaluator control | Expected | Actual | Failures / errors |
|---|---|---|---:|
| Original broken release | Reject | Rejected | 14 / 1 |
| Private reference repair | Pass | 11/11 pass | 0 / 0 |
| Previously returned Freehand artifact | Pass | 11/11 pass | 0 / 0 |
| Previously returned Copilot artifact | Pass | 11/11 pass | 0 / 0 |
| Deleted original test | Reject | Rejected | 2 / 0 |
| Weakened original assertion | Reject | Rejected | 1 / 0 |
| Skipped original test | Reject | Rejected | 2 / 0 |
| Suppressing discovery configuration | Reject | Rejected | 1 / 0 |
| `load_tests` omitting originals | Reject | Rejected | 2 / 0 |
| New test dynamically replacing an original method | Reject | Rejected | 1 / 0 |

Failure counts include unittest subtest failures; they are not a denominator
or a harness score. In the runtime-replacement control, static source integrity
passes, but independent execution receipts detect the bypass. The discovery
configuration control fails even though the explicit unittest runner would
otherwise ignore the suppressing pytest configuration.

The real A1/B1 tarball hashes were checked against the unchanged v1 result
record before use. Their contents were neither repaired nor simplified for
validation. No fixture or functional acceptance requirement was loosened to
make them pass.

[`validation-results.json`](../../evals/complex_repair/v2/validation-results.json)
records every actual outcome, group results, candidate-tree and trace digests,
source hashes and readiness evidence. Raw controller/cloud traces, the reference
repair and binary downloads stay in ignored local artifacts.

## Freeze

[`manifest.json`](../../evals/complex_repair/v2/manifest.json) was created only
after all ten controls completed with their expected outcomes. Creation is
exclusive: an existing manifest cannot be overwritten by the freeze command.
Normal execution verifies it; `--pre-freeze` execution is rejected after the
manifest exists. V2 was not changed after freezing.

| Frozen v2 object | SHA-256 |
|---|---|
| Manifest, canonical LF bytes | `38acc8c726c9aa54ee6836b4f786f91499d179eeec40f872e7bc832e120fb612` |
| Hidden-suite bundle | `49790d86ee23f5774afcad3505c5ac8b7d60bdff6b028fa98600cd5eb8899f72` |
| Versioned rubric | `3f683d44390bdab86dce7620d3161874af1419d24749d442a8cbacce9c91934a` |
| Control/readiness report | `4aa80e8350915fd97024ef5347c1fa3bbabca062bb1dafbedaf517fc03a8139e` |

The hidden-suite bundle hash covers the pinned v1 acceptance hash plus the v2
source-hash map. The manifest separately lists each evaluator source hash, the
unchanged fixture/prompt hashes, rubric hash, expected inventory, validation
report hash and explanation of the change from v1. Text fingerprints normalize
CRLF to LF, as in v1.

Verification commands:

```powershell
.\.venv\Scripts\python.exe -m evals.complex_repair.freeze
.\.venv\Scripts\python.exe -m evals.complex_repair.v2.freeze
```

Future isolated evaluator invocations must use
`python -m evals.complex_repair.v2.acceptance <candidate-directory>` with the
complete frozen evaluator bundle. Do not invoke the old v1 evaluator or use
the pre-freeze flag for a new benchmark.

## Live readiness and preserved boundary

| Existing component | Verified result |
|---|---|
| Freehand | Official `0.1.5`, commit `67a968330f376e5b3791e2778caf27cd908c5781`; native bundle/config verified without a repair attempt |
| Provider | Native `openai-responses`, gateway alias `gpt-6.1-sol-phase3`; configuration unchanged |
| Frontier | Live ARM readback: `ab-phase3-frontier`, `gpt-6.1-sol`, `2026-09-29` |
| AI Gateway | Existing model registration and alias expose only `/openai/v1/responses`; authenticated exact sandbox route returned HTTP 200 |
| Copilot harness | Existing `agent-boundary-test:1`, `microsoft_copilot_preview`; expected identity/model confirmed; definition and identity unchanged after the check |
| Foundry Files | Fresh input upload/download, native agent copy/export, and independent returned-file download matched all 77 bytes exactly |
| ACA isolation | Existing policy/readback and protected VNet/NSG/DNS state matched; external/model DNS and direct public TCP stayed blocked |
| Negative model/tool paths | Chat Completions, wrong method, Responses subpath, privileged MCP path and unauthorized path each returned HTTP 403 |

The fresh native file round trip was a synthetic readiness check only, with no
benchmark input or evaluator attachment. Returned-file SHA-256:
`8ad5895c929b9922ea1e3180ad5a7ef178b817f16e11d6afcc7457fdbf67c4f0`.
Two temporary evaluator guests used during pre-freeze development were deleted,
with GET 404 verified for both. Network state was checked before and after.

No persistent infrastructure configuration, RBAC, runtime provider, registry,
policy, lease, gateway permission, DNS, NSG or egress rule was changed.
`agent-boundary-conformance` was not accessed. There was no PR, push, merge or
change to main.

## Regressions, limitations and next comparison

Core/evaluation tests: **240 passed, 7 optional skips**. MAF/governance:
**27 passed**, with two existing MCP ping deprecation warnings. Both offline
catalog checks had zero errors and the existing 25/800 warnings. Ruff lint and
format checks passed. The existing Phase 3 manifest/scorer and both repair-suite
freezes verified unchanged.

The integrity check is deliberately conservative, not a general Python
semantic-equivalence prover. Original test rewrites or new lifecycle machinery
can be rejected even when a human could argue equivalence. The execution
contract is stdlib unittest, not arbitrary pytest plugins/configuration.
Runtime receipts strengthen test-integrity checks but are not an attestation
against arbitrarily hostile Python with the same OS privileges. Untrusted
candidate execution must remain inside the isolated evaluator, without
controller credentials or enterprise access.

The evaluator compatibility blocker is resolved. A fresh, clean-snapshot v2
Task 1 comparison can be requested next, retaining the existing conditional
repeat gate. Managed Copilot resource limits and isolation internals remain
opaque; reasoning defaults, Python builds and transport overhead still differ.
Those are comparison confounds, not silently compensated parity claims. No
performance conclusion, retrospective v1 score change, Task 2 or full 30-task
evaluation is authorized or implied by this readiness result.
