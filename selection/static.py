from __future__ import annotations

from dataclasses import dataclass

from capability_registry import CapabilityKey, capability_key

from .frontdoor import discovery_matches, search
from .technologies import applicable, constraints_met, matches_names
from .tiebreak import order_scored, visible

ROLES = {"architect", "planner", "coder", "reviewer", "tester"}
TASKS = {
    "architecture",
    "planning",
    "implementation",
    "review",
    "testing",
    "legacy",
    "api",
    "database",
}


class SelectionError(ValueError):
    pass


@dataclass(frozen=True)
class SelectionResult:
    candidate_ids: list[str]
    rationale: dict
    candidate_keys: list[CapabilityKey]


def select(context: dict, catalog: list[dict], policy: dict) -> SelectionResult:
    if context.get("role") is None and "goal" in context:
        try:
            entries, events = search(context, catalog, policy, explain=True)
        except ValueError as error:
            raise SelectionError(str(error)) from error
        return SelectionResult(
            [entry["id"] for entry in entries],
            {
                "criteria": "Approved discovery metadata, lexical score and current permissions",
                "tie_broken_by": events,
            },
            [capability_key(entry) for entry in entries],
        )
    role = context.get("role")
    if role not in ROLES:
        raise SelectionError("Provide a known role")
    allowed = set(policy.get("allowed_skills", []))
    if not allowed <= {entry["id"] for entry in catalog}:
        raise SelectionError("Policy allows a skill absent from the catalog")
    required = policy.get("required_skills", {})
    if not set(required) <= ROLES:
        raise SelectionError("Required skills reference an unknown role")
    tech = set(context.get("technologies", []))
    permissions = set(context.get("permissions", []))
    tiers = set(policy.get("risk_tiers", ["general"]))
    versions = context.get("technology_versions", {})
    mode = context.get("mode", "provider")
    if mode not in {"bridge", "provider"}:
        raise SelectionError("Unknown selection mode")
    domains = context.get("domains")
    operations = context.get("operations")

    def eligible(entry):
        return (
            entry["type"] == "skill"
            and entry["status"] == "approved"
            and entry["risk_tier"] in tiers
            and entry["permissions"] is not None
            and set(entry["permissions"]) <= permissions
            and entry["id"] in allowed
            and role in entry["roles"]
            and discovery_matches(context, entry, policy)
            and (domains is None or entry["domain"].lower() in {d.lower() for d in domains})
            and (operations is None or entry["operation"] in operations)
        )

    try:
        variants, variant_events = order_scored(
            [(0, entry) for entry in catalog if visible(context, entry) and eligible(entry)]
        )
    except ValueError as error:
        raise SelectionError(str(error)) from error
    entries = {entry["id"]: entry for _, entry in variants}
    tasks = set(context.get("tasks", []))
    if not tasks or not tasks <= TASKS:
        raise SelectionError("Provide known task categories")
    chosen, active = set(), set()

    def include(name):
        if name not in entries:
            raise SelectionError(f"Skill is missing or unauthorized: {name}")
        if name in active:
            raise SelectionError("Cyclic dependency")
        entry = entries[name]
        if not constraints_met(entry["technologies"], tech, versions):
            raise SelectionError(f"Unmet technology constraint: {name}")
        if name not in chosen:
            active.add(name)
            for dependency in entry.get("requires", []):
                include(dependency)
            active.remove(name)
            chosen.add(name)

    for name, entry in sorted(entries.items()):
        if (
            eligible(entry)
            and (
                matches_names(entry["technologies"], tech)
                if mode == "bridge"
                else applicable(entry["technologies"], tech, versions)
            )
            and ("*" in entry["tasks"] or tasks.intersection(entry["tasks"]))
        ):
            include(name)
    for name in required.get(role, []):
        include(name)
    if not chosen:
        raise SelectionError(f"No approved skills apply to role {role}")
    ordered, events = order_scored([(0, entries[name]) for name in sorted(chosen)])
    result = [entry["id"] for _, entry in ordered]
    if "permitted_skills" in policy:
        permitted = policy["permitted_skills"]
        if (
            not isinstance(permitted, dict)
            or role not in permitted
            or not set(permitted) <= ROLES
            or not isinstance(permitted[role], list)
            or len(permitted[role]) != len(set(permitted[role]))
            or not set(result) <= set(permitted[role])
        ):
            raise SelectionError("Metadata selection exceeds the explicit provider policy")
    return SelectionResult(
        result,
        {
            "criteria": "Approved role, domain, operation, technology, task and requires metadata",
            "tie_broken_by": [
                event
                for event in variant_events
                if event["winner"][0] == event["other"][0] and event["winner"][0] in chosen
            ]
            + events,
        },
        [capability_key(entry) for _, entry in ordered],
    )
