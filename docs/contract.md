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
when unambiguous. Callers must select scope and version explicitly when needed;
there is no implicit latest version or geographic fallback.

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
