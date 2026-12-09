# Agent Boundary phase 1: rename, re-key, scope

**Status: migration accepted; explicit selector tiebreak and final acceptance
are in progress.**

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

## Parity stop: ordered front-door results diverged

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

## Checks and remaining work

Before the parity stop, existing core tests passed: **47 passed, 5 skipped**.
The separate MAF lease/gateway/profile/scope suite passed: **24 passed**,
including native MCP and independent A2A controls. Ruff checks passed.
These results do not establish migrated source parity.

Factory coder/tester source parity was not rerun after the front-door stop.
Neither byte-identical ordered front-door parity nor full phase acceptance is
claimed. CR001-CR010 implementation, lint acceptance on both catalogs,
per-entry warning inventories and focused composite-key/lint tests remain
pending; the old validator is not the requested scoped acceptance linter.
No successful lint result or absence of warnings is implied.

All work remains local to `agent-boundary`. No dependencies were added,
no cloud operations or pushes occurred, and no existing grants, deployed
bindings, Toolbox versions/defaults/member pins or original sources changed.
Resuming requires a decision addressing ordered-result parity under renamed
identifiers. The reference implementation and A/B/C comparison have not begun.
