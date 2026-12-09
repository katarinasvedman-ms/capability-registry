# Agent Boundary phase 1: re-key preflight

**Status: stopped at the explicit field-change gate. No migration applied.**

## Starting point and inputs

Work is on `agent-boundary`, created from `main` at `81ddbcb`. That commit is
the cleaned accelerator with 12 synthetic sample entries, not the November
testbed. `main` has not been reverted or otherwise changed.

The requested 28-entry catalog and 1,000-entry synthetic catalog remain
available in the private recovery archive. They were inspected read-only;
neither was restored over the accelerator's current catalog.

| Input | Entries | SHA-256 |
| --- | ---: | --- |
| Retained pre-cleanup capability catalog | 28 | `06f52fbe0bcda71f5f2581425440674c69a555b7b42b18caf8244adcf2ef1fe5` |
| Retained synthetic catalog, seed `20261118` | 1,000 | `29e32ea7bef4287506a064f88becdd756e700e1d8bd846fc4c9a63fef49d571b` |

All 615 working-tree archive members were checked against their recorded
SHA-256 hashes. Frozen reports, source captures, catalog inputs and evaluation
evidence were not edited.

## Stop condition: CR001 requires a forbidden domain edit

The requested ID pattern permits only lowercase segments:

```text
^[a-z][a-z0-9]*(\.[a-z][a-z0-9-]*){2}$
```

CR001 also requires exact equality between `domain` and the first ID segment.
However, 15 source entries have capitalized domains:

| Source ID | Unchanged source domain | Required domain normalization |
| --- | --- | --- |
| `operations.admin_report` | `Operations` | `operations` |
| `operations.create_service_request` | `Operations` | `operations` |
| `operations.get_case` | `Operations` | `operations` |
| `operations.get_hardware_order` | `Operations` | `operations` |
| `operations.old_inventory` | `Operations` | `operations` |
| `operations.open_case` | `Operations` | `operations` |
| `operations.open_expenses` | `Operations` | `operations` |
| `operations.order_hardware` | `Operations` | `operations` |
| `people.employee_self_service` | `People` | `people` |
| `people.get_leave_request` | `People` | `people` |
| `people.leave_balance` | `People` | `people` |
| `people.leave_policy` | `People` | `people` |
| `people.request_leave` | `People` | `people` |
| `supply.assess_risk` | `Supply` | `supply` |
| `supply.check_inventory` | `Supply` | `supply` |

No choice of `id`, `scope`, `invocation` or `requires` can satisfy both
requirements while leaving these `domain` values unchanged. Therefore
CR001-CR006 cannot all pass on the 28 under the permitted field edits.
This triggers the third stop condition before implementation.

Case-insensitive comparison would weaken CR001; silently lowercasing `domain`
would exceed the permitted changes. Neither workaround was used.

## Additional contract conflict

Two entries also conflict with the new `kind: handoff` implies `protocol: a2a`
rule:

| Source ID | Kind | Source protocol |
| --- | --- | --- |
| `operations.open_case` | `handoff` | `handoff` |
| `operations.open_expenses` | `handoff` | `handoff` |

Changing only their invocation adapter would not change their protocol and
would break adapter/protocol consistency. Converting these existing workflow
handoffs to A2A is a routing change, not an ID-only migration. No such change
was made.

## Migration, lint and parity results

- **Migrated entries:** 0; neither catalog was re-keyed.
- **Mappings and `review: true` items:** not assigned. No completed migration
  map is claimed, and no synthetic path vocabulary was invented.
- **28-entry scope exceptions:** none; all retained entries explicitly carry
  `scope: global`.
- **CR001 preflight:** impossible for the 15 entries listed above under the
  permitted edits. This is a source-field constraint check, not an implemented
  linter's output.
- **CR002-CR010:** not run. No lint acceptance or warning-free result is
  claimed for either catalog. Per-entry warning inventories remain pending.
- **Factory coder/tester and front-door migrated parity:** not run because
  there are no migrated outputs. Byte-identical parity is not claimed.
- **Rename, tuple-key runtime changes, regeneration and updated fixtures:**
  not started after the stop condition was established.

## Judgement calls and resume boundary

The field-change restriction was applied literally to the retained 28-entry
source, not to the unrelated 12-entry accelerator sample. Input absence on
current `main` was resolved through read-only archive inspection rather than
by reverting `main`, inventing missing entries or changing frozen evidence.

Only this preflight report and its migration-status companion are committed.
There are no implementation-section commits, pull requests, pushes, repository
renames, cloud operations, tag updates or changes to deployed resources.
There is currently no `capability_registry` Python package in the cleaned
starting tree; the requested stable module name is recorded as a later
implementation requirement rather than silently assumed to exist.

Resuming requires an explicit revision permitting the necessary domain
normalization and resolving the two non-A2A handoffs, or a revision of the
conflicting contract requirements. Until then, the requested phase remains
blocked and the reference implementation and A/B/C comparison have not begun.
