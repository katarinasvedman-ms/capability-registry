# Agent Boundary phase 1: rename, re-key, scope

**Status: phase 1 complete under the accepted migration and documented selector
tiebreak. CR001-CR006 pass on both catalogs; no unexplained parity changes.**

The original domain/protocol stop was resolved by the user's revised
constraints. The user subsequently accepted migration set parity and the
arbitrary ID-order finding in case 566. This report supersedes the earlier
blocked preflights in place.

## Starting point and preservation

`agent-boundary` started at `main` commit `81ddbcb`, the cleaned accelerator
with 12 synthetic examples, not the November testbed. `main` remains unchanged.
The requested 28-entry catalog and 1,000-entry synthetic catalog were read
from the private recovery archive, without restoring source checkouts or
internal investigations into the public tree.

| Retained input | Entries | SHA-256 |
| --- | ---: | --- |
| Pre-cleanup capability catalog | 28 | `06f52fbe0bcda71f5f2581425440674c69a555b7b42b18caf8244adcf2ef1fe5` |
| Synthetic catalog, seed `20261118` | 1,000 | `29e32ea7bef4287506a064f88becdd756e700e1d8bd846fc4c9a63fef49d571b` |

All 615 frozen working-tree archive members still match their recorded hashes.
The retained synthetic file is committed byte-for-byte as
`catalog/catalog-synthetic-1k.v1.json`; Git attributes preserve its CRLF bytes.
No frozen H1-H12 report, evaluation input or result was rewritten.

A separate check found seven generated `orders/obj` cache/build-output files
in the moved private checkout differ from the archive, with modification times
09:54 on December 9, before this phase began. They were not changed or restored
by this phase. The other 444 retained baseline/evaluation copies checked match
the archive, including the front-door source used for parity. The frozen
archive, rather than those generated caches, remains the preservation record.

## Migration summary

- **28 entries re-keyed** in `catalog/catalog.json`; all old/new IDs, domains,
  scopes and versions are in `catalog/id-migration.json`.
- **15 domain normalizations:** `Operations` to `operations` (8), `People` to
  `people` (5), `Supply` to `supply` (2). Every affected mapping has
  `reason: "domain-normalised"`. None changes business-domain attribution.
- **One `review: true` item:** `operations.get_case` becomes
  `operations.case.read`. Its source name says "service request or case";
  `case` is source vocabulary, but this alias deserves review.
- **No invented-vocabulary re-keys.** Skill capability segments preserve
  original skill names. Other segments use nouns/actions already carried by
  source names or identifiers.
- **28-entry scope exceptions:** none; all remain `global`.
- **Two legacy application handoffs:** `operations.open_case` and
  `operations.open_expenses` retain handoff kind and are labeled `deeplink`,
  not converted to A2A. Their invocation adapters follow that label. The
  frozen original routes are not edited.
- **1,000 synthetic entries regenerated deterministically from the retained
  seed-20261118 rows and frozen generated wording:** 40 families of 20 scoped
  siblings share IDs; 200 singletons remain. No paraphrasing/model calls occurred.
- **Synthetic-only normalization:** 100 `specialty-XX` domains lose punctuation
  to meet the domain-token grammar; 40 country scopes `it` become `italy` to
  avoid CR002 collisions with business domain `it`. The same 20 geographies
  remain represented per family. Corresponding scope wording is updated.
- **Synthetic approval correction:** 100 privileged read entries previously
  had approval disabled; regenerated entries require approval under the new
  invariant. These are not changes to the restricted 28-entry source.

The cleaned accelerator's separate 12-entry demonstration catalog is retained
and re-keyed as `catalog/examples.json`, with its own mappings and placeholder
`example-bindings.json`. Reference runtime defaults use these examples, so
restoring the 28 does not remove the demonstration's synthetic A2A capability
or redirect reference applications to retained deployment endpoints.

## Identity, bindings and naming

The distribution is `agent-boundary`; the new runtime-independent
`capability_registry` package owns composite-key helpers. There was no package
with that name in the cleaned starting tree. Registry storage uses
`(id, scope, version)` and JSON bindings encode this as `id|scope|version`.
Ambiguous ID-only resolution fails closed; scope/version selection is explicit.
The selector returns selected composite keys after its documented tiebreak;
registry lookup never guesses a variant from an ambiguous ID.

Logical tool names derive from IDs by replacing dots with underscores.
Catalog invocations, dependency references, local mock advertisements and
dependent fixtures use migrated identities. Fixture constants were transformed
through the migration map rather than individually re-keyed by hand.
Skills preserve their resource URIs and actual pinned member names.

Retained immutable Toolbox bindings keep their exact advertised wire names,
versions and endpoints; these may be legacy aliases of the new logical names.
Factory manifests and pins are not republished or edited. The SDK adapter
maps catalog identity to the original resource/member name at final loading.
The schema retains non-production `testbed` approval compatibility rather than
inventing new reviews.

README, distribution metadata and relevant documentation headings name Agent
Boundary. No GitHub repository rename or other remote operation occurred.
There is no managed Azure tagging/provisioning code in this cleaned tree to
update; captured code is read-only. Existing wire metadata namespaces and
deployed resource names are unchanged.

## Case 566: accepted selector finding

The retained front-door Catalog was loaded read-only under Python `-B`, using
local/mock configuration. Its original query matrix was compared against
migrated metadata ranking, translating result IDs back through the map.
The first 565 cases matched. Case 566 failed:

| Field | Value |
| --- | --- |
| Goal | `Ask Employee Self-Service about HR leave policy` |
| Domain | `Operations` |
| Permissions | All seven source fixture permissions |
| Maximum results | 5 |
| Both result scores | 6 |
| Expected original order | `operations.create_service_request`, `operations.get_case` |
| Actual order, translated back | `operations.get_case`, `operations.create_service_request` |

The set is identical, but the order is not. Both implementations break equal
scores by ID. The new IDs `operations.case.read` and
`operations.service-request.write` sort in the opposite order.
The minimal reproducible counterexample is committed as
`catalog/migration-parity.json`. This comparison is raw source discovery,
not a claim that draft entries are executable. Excluding drafts from the
comparison would weaken the existing full-metadata parity requirement.

Parity holds on set equality in case 566; order changed because the selector
broke an exact tie on ID string order, which is an arbitrary rule. The user
accepted this migration finding and authorized an explicit metadata tiebreak.
No migration mapping is changed in response.

For the later A/B/C design, a frontier profile choosing directly from the
permitted set does not observe a retrieval-order tie; the ranked small-model
profile needs the tiebreak at its ranking/shortlist boundary. This is a design
distinction, not a measured claim about either model's decisions.

## Explicit selection tiebreak

Static discovery now orders equal scores by narrower explicitly permitted
scope, then active lifecycle, then newer numeric version, then ascending ID.
The scope ordering is exact caller scope before `nordics` before `global`;
it never grants an unlisted scope. Role selection uses the same ordering for
its unscored candidate set. Version comparison is numeric, not lexical.

The structured rationale records `tie_broken_by`, with deciding field, score
and both composite keys. Empty lists mean no tie was encountered. Static
consumer selection logs retain this rationale, and the core audit preserves
it for execution. Tests pass the chosen scoped key through registry execution
and verify the recorded rationale. BM25 scoring/model behavior is unchanged.

Equally specific variants of the same ID with no remaining discriminator fail
closed rather than using an undocumented geographic rule. This is separate
from the final ascending-ID fallback between distinct capabilities.

## Order-sensitive parity results

There are two explicit comparisons: retained source against the accepted
migration, and accepted migration (`14ed1f6`) against the new selector.
They must not be conflated into a claim of universal legacy-order equality.

| Comparison | Result |
| --- | --- |
| Factory provider and bridge, coder/tester | 12 cases; successful ordered arrays canonically byte-identical after ID translation; rejection outcomes match |
| Front door, accepted migration versus new selector | 5,600 raw plus 5,600 governed comparisons; all 11,200 ordered outputs byte-identical |
| Front door, retained source versus migrated identities | Seven raw exact-ID-tie exceptions; governed results all match; score sequences match in every case |

Full evidence: [factory](../../catalog/parity-factory.json) and
[front door](../../catalog/parity-frontdoor.json). The accepted/new ordered
front-door streams have identical SHA-256:
`bf82c90358a4389b405f7b56414d00a2c1f6eb21c1bfa963c22ffc5bfd511bbf`.
The runner is `tools.verify_migration`; it reads supplied frozen baselines
without editing them and requires no cloud credentials or model calls.

All legacy-order exceptions are listed below. Every case uses all seven
source fixture permissions; complete contexts and both result lists are in the
front-door evidence. The deciding field is the final `id` fallback, not a
change in score, eligibility or business metadata.

| Case | Goal | Domain | Deciding field | Effect relative to old IDs |
| --- | --- | --- | --- | --- |
| 566 | Ask Employee Self-Service about HR leave policy | Operations | `id` | Order only; set equal |
| 2382 | Employee Self-Service (simulated) | Any | `id` | Order only; set equal |
| 2386 | Employee Self-Service (simulated) | Operations | `id` | Order only; set equal |
| 4342 | Request a laptop | Any | `id` | Order only; set equal |
| 4346 | Request a laptop | Operations | `id` | Order only; set equal |
| 4482 | Request annual leave | Any | `id` | Equal-score top-five cutoff membership changes |
| 4486 | Request annual leave | Operations | `id` | Order only; set equal |

In case 4482, the fifth item changes from `operations.create_service_request`
to `operations.get_case` after translation back to old IDs: two tied items
straddle the cutoff. Thus set parity holds for case 566, **not universally
for truncated legacy results**. This additional accepted-migration effect is
reported rather than hidden by comparing unordered full result sets.
The new selector remains byte-identical to the accepted migration in this case.

No frozen-matrix case changes because of the newly explicit metadata priorities:
its eligible front-door entries are active, global and version `1.0`.
Three disposable equal-score fixtures exercise each intentional exception
against the former ID-only ordering; each changes `a,z` to `z,a`:

| Case | Deciding field | Why `operations.z.read` wins |
| --- | --- | --- |
| `tiebreak-scope` | `scope` | `se` precedes `global` |
| `tiebreak-lifecycle` | `lifecycle` | Active precedes explicitly included deprecated |
| `tiebreak-version` | `version` | `1.0.10` is newer than `1.0.9` |

These fixtures and their complete metadata are in the same parity evidence;
they are not new approvals or changes to frozen capabilities. No case changes
for a reason other than the documented tiebreak.

## CR001-CR010 lint results

All six error rules are implemented with ID/scope/version and a fix hint.
Schema, binding and readiness errors also fail validation. Warning-only runs
exit successfully. Both migrated catalogs are checked by CI.

| Catalog | Entries | Errors | CR007 | CR008 | CR009 | CR010 | Full per-entry inventory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Retained catalog | 28 | 0 | 0 | 24 | 0 | 1 | [25 warnings](../../catalog/lint-catalog.json) |
| Regenerated synthetic | 1,000 | 0 | 720 | 0 | 0 | 80 | [800 warnings](../../catalog/lint-synthetic.json) |
| Reference examples | 12 | 0 | 0 | 12 | 0 | 0 | [12 warnings](../../catalog/lint-examples.json) |

Every warning is retained with its entry ID, scope, version, message and fix
hint, not merely a summary count. No warning was resolved by inventing example
requests or successor capabilities. CR007 uses symmetric token difference
divided by token union, requiring at least 20%; one offending sibling pair is
reported per entry. CR008 normalizes case/whitespace and CR009 also ignores
punctuation. Dependency cycles are checked conservatively across all matching
composite variants. Missing synthetic bindings are not invented.

The 28 pass without changing source fields beyond the authorized ID, scope,
invocation, requires, domain normalization and two handoff protocol labels.
Offline success is structural evidence, **not production readiness or fresh
live pin verification**. Existing testbed reviews remain testbed-only.

## Final checks and boundary

Core suite: **65 passed, 5 skipped** for optional runtime dependencies.
Separate MAF lease/gateway/profile/scope suite: **24 passed**, including native
MCP and independent A2A controls. Its two existing SDK legacy-ping deprecation
warnings are unrelated to catalog lint. Ruff lint and formatting both pass.
Focused tests cover all error rules, nonfatal warning inventories, CLI exits,
composite binding uniqueness, a 1,001-node dependency graph, ordering priorities,
score precedence, scope denial and selection rationale in execution audit.

Final preservation checks reverified all 615 frozen archive hashes, synthetic
v1 bytes in Git, and byte-identical accepted migration data since `f8c8338`.
All 14 retained binding pins still match their original values apart from new
catalog keys and the explicit original skill-member-name field.

All work remains local to `agent-boundary`. No dependencies were added,
no cloud operations or pushes occurred, and no existing grants, deployed
bindings, Toolbox versions/defaults/member pins or original sources changed.
`main` remains `81ddbcb`. No next-phase reference implementation or A/B/C work
was started; this phase does not make model-quality or latency claims.
