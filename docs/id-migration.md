# Agent Boundary ID migration

**Catalogs migrated; phase acceptance blocked by ordered front-door parity.**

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
preservation checks and incomplete acceptance work.
[The parity counterexample](../catalog/migration-parity.json) records the first
ordered-result divergence. Do not treat this partial migration as accepted or
infer that CR001-CR010 or byte-identical source parity have passed.
