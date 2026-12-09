# Agent Boundary capability contract

`contracts/capability.schema.json` describes skills, tools, agents and workflows
without requiring a particular consumer runtime.

| Group | Fields |
| --- | --- |
| Identity and routing | `id`, `type`, `version`, `protocol`, `invocation` |
| Discovery | `name`, `description`, `examples`, `tags`, `domain`, `kind`, `scope` |
| Applicability | `roles`, `technologies`, `tasks`, `requires` |
| Governance | `owner`, `status`, `lifecycle`, `operation`, `risk_tier`, `permissions` |
| Review and execution | `approval_required`, `reviewer`, `approved_at`, `approval_scope`, `inputs` |

`type` is skill/tool/agent/workflow. `kind` distinguishes knowledge, action and
handoff independently of whether the operation is read, write or handoff.
Approval status is independent of lifecycle: deprecated entries are hidden
by default, while retired entries are never eligible for new execution.
Pinned metadata may still be resolved for audit without authorizing execution.

Toolbox exposes native names, descriptions, input schemas and resource URIs.
The contract holds organizational scope, ownership, approval and applicability
metadata; it does not depend on custom Toolbox-version metadata.

## Capability identity

The primary key is `(id, scope, version)`, not `id` alone. IDs have exactly
three lowercase segments, `domain.capability.operation`, with the first
segment equal to the canonical domain. Type, geography and versions belong in
their own fields. Runtime code treats IDs as opaque identifiers; only lint
checks the path structure. Domains are canonical lowercase tokens; the
migration records source spelling changes without reassigning business domains.

Scopes such as `global`, `nordics` and `se` are required platform metadata.
Siblings share an ID and differ in scope. An ID-only lookup is permitted only
when unambiguous. Registry lookup never infers a scope or latest version.
Selection resolves eligible variants using the documented tiebreak and returns
explicit `candidate_keys` alongside IDs, for exact registry resolution.

The logical tool binding is derived by replacing dots with underscores:
`people.leave.request` becomes `people_leave_request`. This is a binding
transformation, not runtime interpretation of the ID. Skills retain their
original resource URIs and immutable member names; changing a catalog ID does
not rename pinned skill content.

Skills require null inputs, read operation and knowledge kind. Privileged
entries require explicit approval. Handoffs leave the agent and may use
`a2a`, `deeplink` or `human`; handoff kind does not imply A2A.

## Applicability and dependencies

Discovery requires exact membership in a caller's trusted `scopes`; no
hierarchy or wildcard is implied. Omitted scopes mean `["global"]` for
compatibility. An explicit empty list sees nothing. Selection never grants
execution access.

## Selection tiebreak

Static discovery orders by descending lexical score. Exact score ties use,
in order: explicit caller scope before `nordics` before `global`; active
lifecycle before any other lifecycle; newer numeric semantic version; then
ID ascending as the final deterministic fallback. Versions compare numerically,
so `1.0.10` is newer than `1.0.9`; `1.0` and `1.0.0` are equivalent.
Role selection has no relevance score, so its selected entries use the same
ordering as an equal-score group.

Only scopes explicitly present in trusted `scopes` are eligible. Ordering never
adds regional/global access, revives retired entries, bypasses approval or
widens permissions. Deprecated entries are eligible only under the existing
explicit policy. Multiple eligible variants of one ID resolve after scoring,
and the selected composite keys must be used for execution. Equally specific
variants with identical remaining priorities require explicit scope/version
selection rather than an undocumented geographic fallback.

The structured selection rationale contains `tie_broken_by`: an empty list
when no tie occurs, otherwise score, winning/other composite keys and deciding
field (`scope`, `lifecycle`, `version` or `id`). Static consumer selection logs
retain this rationale, and core audit preserves it as `selection_rationale`.
This change does not alter BM25 scoring or model behavior.

`technologies` accepts string alternatives and constrained objects. A string
`"*"` applies to any stack; an object such as
`{"name":"dotnet","constraint":">=8,<10"}` requires both technology presence
and a matching version in trusted `technology_versions`. Object constraint
`"*"` requires presence without asserting a numeric version. Supported
operators are `==`, `!=`, `>=`, `<=`, `>` and `<`, joined by commas.

`requires` contains capability IDs, not technology names. Every reference
must resolve; cycles and missing dependencies are rejected.

## Approval and readiness

Draft entries may have unknown controls. Approved entries require explicit
risk, permissions, approval policy, reviewer, timestamp and approval scope.
`example` approvals are only for synthetic examples. Retained `testbed`
approvals preserve historical fixture reviews and are also non-production.
`production` records
must reflect real organizational review; changing the string is not a review.

`tools.validate_catalog --offline` checks schema and cross-entry consistency.
`--ready` additionally rejects draft entries, unassigned owners, example
approvals and missing bindings for approved Toolbox skills/tools. Privileged
bindings must resolve to a project explicitly listed in the configured
privileged project set, never a general project.

Bindings pin Toolbox versions separately from capability semantic versions.
Skill bindings additionally pin member versions. Tool bindings preserve
the exact service-advertised name and input schema. The core rejects changed
pins, schema mismatches and attempts to weaken the backend's approval floor.

## Catalog lint

Every diagnostic identifies `id`, `scope`, `version` and a fix hint. Schema,
binding and readiness errors also fail validation; warnings do not.

| Code | Severity | Requirement |
| --- | --- | --- |
| CR001 | Error | Domain equals the first ID segment |
| CR002 | Error | Scope is not a token/phrase in ID or name |
| CR003 | Error | `(id, scope, version)` is unique |
| CR004 | Error | Invocation's logical tool name is ID with dots replaced by underscores |
| CR005 | Error | Pinned trust tier matches; privileged bindings use verified non-general projects |
| CR006 | Error | Dependencies resolve and contain no possible cycle |
| CR007 | Warning | Scoped siblings have at least 20% token-distinct descriptions |
| CR008 | Warning | At least three examples, none shared with another entry |
| CR009 | Warning | Additional search text does not copy the description |
| CR010 | Warning | Deprecated entries name their actual `superseded_by` replacement |

CR007 uses symmetric token difference divided by token union, with lowercase
alphanumeric tokens. One offending sibling comparison is reported per entry.
CR008 normalizes case and whitespace; CR009 also ignores punctuation.
Dependency references are opaque IDs; cycle detection conservatively checks all
matching scope/version variants without choosing a runtime policy.
Skill resource URIs are not MCP tool names and are exempt from CR004.
Immutable wire aliases remain in bindings, not logical invocations.

`--report <path>` retains every finding as JSON. `--quiet` requires a report,
so no per-entry warning is silently discarded. Both migrated catalogs are
checked in CI. Offline success is structural evidence, not proof of live pins
or production readiness; synthetic entries without bindings remain unprovisioned.
