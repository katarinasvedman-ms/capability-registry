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
`example` approvals are only for synthetic examples. `production` records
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
