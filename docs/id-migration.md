# Agent Boundary ID migration

**Migration accepted; phase-one lint and documented selector parity complete.**

`catalog/id-migration.json` records all 28 retained entry mappings, the 12
accelerator example mappings, and 1,000 synthetic mappings. Each records old/new
ID, scope and domain plus the capability version. Domain spelling changes use
`reason: "domain-normalised"`; `review: true` marks the source case/request alias.
Frozen evidence continues to use old IDs and is not rewritten.

Catalog identity is `(id, scope, version)`. IDs are opaque three-segment
capability paths; scope and version must not be inferred from them. New JSON
bindings use `id|scope|version`. Skill resource URIs/member names and immutable
service-advertised wire names are preserved separately from logical identity.

The regenerated synthetic catalog keeps the retained seed and sibling families;
`catalog/catalog-synthetic-1k.v1.json` preserves the old bytes. The regenerated
country scope `italy` maps from `it`, avoiding collision with business domain
`it` under CR002 without changing geography.

See [the phase-one report](changes/01-rekey.md) for all judgement calls,
preservation checks, lint inventories and the complete ordered-parity results.
[Case 566](../catalog/migration-parity.json) is an accepted exact-ID-tie finding,
not a migration failure. The selector now applies explicit scope, lifecycle,
numeric version and ID priorities, with `tie_broken_by` in its rationale.

All 11,200 frozen front-door comparisons are byte-identical to the accepted
migration; seven legacy-ID tie effects are listed separately, including one
top-five cutoff membership change. Do not infer universal set/order equality
with old truncated results, production readiness or live pin verification.
