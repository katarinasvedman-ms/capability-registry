# 13 - Frozen official invoice v3 FH and SDK findings

Both official invoice v3 observations passed all 12 mandatory groups, with one
completed attempt per harness. This is an indicative N=1 comparison, not a speed,
cost, reliability or scale-up winner claim. No new model run or rescore was
performed to publish these findings.

The frozen publication is
`evals\invoice_results\run-v3-sdk-official-20261218T0914Z\`.
`comparison.json` preserves the previously recorded table, provenance,
percentage differences and comparability qualifications. `acceptance.json`
preserves the original SDK evaluator response. The remaining files are explicitly
reduced metadata, not replacements for the original private artifacts.
`findings-manifest.json` binds the published files, this report and the related
management-GET retry fix by SHA-256. It freezes findings, not new task criteria.

## Which attempts

FH is the original FH1 from report 12 and
`evals\invoice_results\run-v3-smoke-20261218T0826Z\`.
Its private source folder is
`.artifacts\agent-boundary\invoice-v3-smoke-20261218T0826Z\`.
Report 12 and its original SDK pre-launch INFRA result remain unchanged.

SDK is the separately authorized official, once-only attempt from
`.artifacts\agent-boundary\invoice-v3-sdk-official-20261218T0914Z\`.
Its designation was fixed in an immutable prelaunch plan. The 0847Z follow-up,
which needed export recovery and special readiness warm-up, remains supporting
evidence only and is not substituted into this comparison.

| Metric | FH 0.1.5 | SDK 1.0.31 |
|---|---:|---:|
| Mandatory groups passed | 12/12 | 12/12 |
| Completed official attempts compared | 1 | 1 |
| Native active seconds | 105.200 | 142.865 |
| Supervised agent seconds | 105.459 | 145.473 |
| Recorded controller/slot wall seconds | 281.473 | 535.899 |
| Model requests | 6 | 7 |
| Input tokens | 60504 | 132845 |
| Cached input tokens | 39661 | 105252 |
| Cache-write tokens | 20618 | 27572 |
| Output tokens | 6103 | 9342 |
| Reasoning tokens | 361 | 627 |
| Tool calls | 5 bash | 3 bash, 9 view, 2 apply_patch |
| Reference model USD | 0.1169911 | 0.1729172 |
| Usage/reference-cost logs complete | Yes | Yes |
| Model 429s / timeouts | 0 / 0 | 0 / 0 |
| Governed business calls | 0 | 0 |
| Recovery required | No | No |

SDK-versus-FH descriptive differences, using FH as denominator: native active
+35.80%, supervised process +37.94%, recorded wall +90.39%, requests +16.67%,
input +119.56%, cached input +165.38%, cache writes +33.73%, output +53.07%,
reasoning +73.68%, and reference cost +47.80%. These are not causal estimates.

## Shared conditions and differences

Both retain criteria manifest
`5a3d42e76cea5a1573bfcf3bc2db8a29875cd926fe81dc9bf65d781cb6926967`
from freeze commit `5473ab2e540ab0055d404a0e4db1a09d459e1d63`,
the same nine public input hashes, model `gpt-6.1-sol/2026-09-29`,
deployment `ab-phase3-frontier`, alias `gpt-6.1-sol-phase3`, Responses route,
medium reasoning and 600-second supervisor timeout. Complete retained agent
and evaluator sandbox creation requests match. Both used standard staging,
without the supporting follow-up's special TLS/status warm-up.

Pricing values match the same retained snapshot and formula. FH's serialized
pricing copy is not byte-identical to the SDK-plan-pinned source file.
Reference USD is not actual Azure billing, and non-model infrastructure costs
are unavailable.

Operational controllers differ: FH used the original frozen v3 controller;
SDK used HEAD `c510b88e208d5c9223561ae4af415faed0d455c6` plus the private source
snapshot pinned in its plan. SDK uses one active budgeted GET retry loop,
additional SDK package staging, no staging-write retries and manifest/file
export with a pre-evaluation accounting gate. Zero live retries occurred.
Its 18-file export, including manifest, totaled 910740 bytes; every hash matched
on download and in the independent evaluator. The greater-than-1-MiB transfer
path was validated separately with a synthetic 4000001-byte log.

FH advertises bash and performs file I/O inside it. SDK advertises bash, view,
apply_patch and two unused governed business functions. Native system/context
framing differs. FH requests serial tools and model streaming; SDK requests
parallel tools, a reasoning summary and the non-streaming default. Native
retry/HTTP defaults differ. See `comparison.json` for the full difference list.

Supervised times have the same trusted-supervisor definition, and token/request
totals and common-formula costs are comparable as descriptive observations.
Native clocks have different boundaries. SDK's total clock includes global
readbacks excluded from FH's per-slot clock, as well as different staging/export
work. Tool calls have different granularity; cache/service conditions were not
controlled. No pure harness-overhead or tool-efficiency estimate is supported.
Neither attempt exercised governed business-tool leases.

## Earlier attempt-count clarification

Reports 09 and 10 each recorded five scheduled attempts per harness: five repair
attempts plus five invoice-v1 attempts equals ten earlier scheduled attempts per
harness across two task types. This does not mean ten distinct tasks or ten
invoice-v3 attempts. Contract versions and diagnostic follow-ups are not pooled;
historical results are not retrospectively rescored.

## Preservation, verification and publication boundary

SDK's separate agent and evaluator sandboxes were both deleted: DELETE 204,
then GET 404. The original source-integrity group passed; all 467 hashed
historical private files were unchanged at completion. The plan was unchanged.
Reduced cleanup receipts and source-artifact hashes are in `artifacts.json`.

The relevant management GET connection-retry fix and its 19 offline tests are
published alongside the findings. This shared helper is not the official
budgeted implementation: the latter explicitly unwraps it before installing its
single retry loop. The private export/controller code remains private; hashes
identify it, not a claim of self-contained public cloud reproducibility.

The resumed checks passed: export 6, official budgeted retries 12, shared
controller retries 19, core plus plan test 309 (7 skipped), and separate MAF
27. Ruff reported zero findings. No cloud/model benchmark was rerun for
publication. All v1/v2/v3 and release-1842 frozen material is unchanged.

Raw ARM responses, sandbox IDs, absolute workstation paths, native transcripts,
archives and the original full run plan stay in ignored private storage.
Only curated results, non-secret source digests and reduced receipts are
published. Gitleaks scans cover the staged patch and complete outgoing commit
range before push; scan output is redacted and retained privately. Any
remaining detector finding must be individually verified as non-secret before
publication proceeds. No scanner rule or path is suppressed.
