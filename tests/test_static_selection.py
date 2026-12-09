import copy

import pytest

from adapters.core import Registry
from capability_registry import binding_key
from selection import SelectionError, select


def context(role="coder", technologies=("dotnet",), **kwargs):
    return {
        "role": role,
        "technologies": [*technologies, "copilot-sdk-python-1"],
        "tasks": ["implementation", "testing"],
        **kwargs,
    }


def test_role_selection_uses_applicability_metadata(reviewed_catalog):
    policy = {
        "allowed_skills": [entry["id"] for entry in reviewed_catalog if entry["type"] == "skill"]
    }
    metadata_only_policy = {"allowed_skills": policy["allowed_skills"]}
    selected = {
        role: select(
            context(role),
            reviewed_catalog,
            metadata_only_policy,
        ).candidate_ids
        for role in ("coder", "tester")
    }
    assert selected == {
        "coder": ["engineering.dotnet-development.read", "engineering.test-strategy.read"],
        "tester": ["engineering.dotnet-development.read", "engineering.test-strategy.read"],
    }


def test_unknown_controls_fail_closed(imported_catalog):
    imported_catalog = copy.deepcopy(imported_catalog)
    for entry in imported_catalog:
        entry["risk_tier"] = None
    skills = [entry["id"] for entry in imported_catalog if entry["type"] == "skill"]
    with pytest.raises(SelectionError, match="No approved"):
        select(
            context(),
            imported_catalog,
            {"allowed_skills": skills},
        )


def test_existing_provider_policy_remains_a_ceiling(reviewed_catalog):
    allowed = [entry["id"] for entry in reviewed_catalog if entry["type"] == "skill"]
    with pytest.raises(SelectionError, match="exceeds"):
        select(
            context(technologies=["java"]),
            reviewed_catalog,
            {
                "allowed_skills": allowed,
                "permitted_skills": {"coder": ["engineering.test-strategy.read"]},
            },
        )


def test_cycles_permissions_and_privileged_entries_are_not_bypassed(reviewed_catalog):
    catalog = copy.deepcopy(reviewed_catalog)
    skill = next(entry for entry in catalog if entry["id"] == "engineering.dotnet-development.read")
    skill["requires"] = ["engineering.dotnet-development.read"]
    ctx = context()
    policy = {"allowed_skills": ["engineering.dotnet-development.read"]}
    with pytest.raises(SelectionError, match="Cyclic"):
        select(ctx, catalog, policy)
    skill["requires"] = []
    skill["risk_tier"] = "privileged"
    with pytest.raises(SelectionError, match="No approved"):
        select(ctx, catalog, policy)
    skill["risk_tier"] = "general"
    skill["permissions"] = ["secret.read"]
    with pytest.raises(SelectionError, match="No approved"):
        select(ctx, catalog, policy)


@pytest.mark.parametrize("role", ["coder", "tester"])
def test_bridge_and_provider_enforce_required_technology_presence(reviewed_catalog, role):
    policy = {
        "allowed_skills": ["engineering.dotnet-development.read", "engineering.test-strategy.read"],
        "required_skills": {role: ["engineering.dotnet-development.read"]},
    }
    for mode in ("bridge", "provider"):
        assert select(context(role, mode=mode), reviewed_catalog, policy).candidate_ids == [
            "engineering.dotnet-development.read",
            "engineering.test-strategy.read",
        ]
        with pytest.raises(SelectionError, match="constraint"):
            select(context(role, technologies=["java"], mode=mode), reviewed_catalog, policy)
        with pytest.raises(SelectionError):
            select(
                {**context(role, mode=mode), "technologies": ["dotnet"]}, reviewed_catalog, policy
            )


@pytest.mark.parametrize(
    ("version", "accepted"),
    [("7.0", False), ("8", True), ("9.1", True), ("10", False), (None, False)],
)
def test_technology_constraints_and_forced_requirements(reviewed_catalog, version, accepted):
    catalog = copy.deepcopy(reviewed_catalog)
    skill = next(entry for entry in catalog if entry["id"] == "engineering.dotnet-development.read")
    skill["technologies"].append({"name": "dotnet", "constraint": ">=8,<10"})
    policy = {"allowed_skills": ["engineering.dotnet-development.read"]}
    ctx = context(technology_versions={"dotnet": version})
    if accepted:
        assert select(ctx, catalog, policy).candidate_ids == ["engineering.dotnet-development.read"]
    else:
        with pytest.raises(SelectionError):
            select(ctx, catalog, policy)
        policy["required_skills"] = {"coder": ["engineering.dotnet-development.read"]}
        with pytest.raises(SelectionError, match="constraint"):
            select(ctx, catalog, policy)


def test_domain_operation_and_missing_requires_are_enforced(reviewed_catalog):
    catalog = copy.deepcopy(reviewed_catalog)
    policy = {"allowed_skills": ["engineering.dotnet-development.read"]}
    for scope in ({"domains": ["hr"]}, {"operations": ["write"]}):
        with pytest.raises(SelectionError):
            select(context(**scope), catalog, policy)
    skill = next(entry for entry in catalog if entry["id"] == "engineering.dotnet-development.read")
    skill["requires"] = ["missing"]
    with pytest.raises(SelectionError, match="missing"):
        select(context(), catalog, policy)


@pytest.mark.parametrize(
    "field,winner_changes,other_changes",
    [
        ("scope", {"scope": "se", "version": "1.0.0"}, {"version": "9.0.0"}),
        ("lifecycle", {"version": "1.0.0"}, {"lifecycle": "deprecated", "version": "9.0.0"}),
        ("version", {"version": "1.0.10"}, {"version": "1.0.9"}),
        ("id", {"id": "operations.a.read"}, {"id": "operations.z.read"}),
    ],
)
def test_equal_score_tiebreak_and_audit_reason(
    imported_catalog, field, winner_changes, other_changes
):
    base = next(row for row in imported_catalog if row["id"] == "operations.build-status.read")
    winner = {**base, "id": "operations.z.read", **winner_changes}
    other = {**base, "id": "operations.a.read", **other_changes}
    ctx = {"goal": base["name"], "permissions": [], "scopes": ["se", "nordics", "global"]}
    policy = {"include_deprecated": True}
    result = select(ctx, [other, winner], policy)
    assert result.candidate_ids == [winner["id"], other["id"]]
    assert result.rationale["tie_broken_by"][0]["field"] == field
    assert result == select(ctx, [winner, other], policy)


def test_tiebreak_does_not_override_score_or_authorize_scope(imported_catalog):
    base = next(row for row in imported_catalog if row["id"] == "operations.build-status.read")
    stronger = {
        **base,
        "id": "operations.z.read",
        "name": "unique",
        "description": "unique",
        "examples": [],
        "tags": [],
    }
    weaker = {**stronger, "id": "operations.a.read", "scope": "se", "description": "Other"}
    ctx = {"goal": "unique", "permissions": [], "scopes": ["se", "global"]}
    result = select(ctx, [weaker, stronger], {})
    assert result.candidate_ids == [stronger["id"], weaker["id"]]
    assert result.rationale["tie_broken_by"] == []
    assert select({**ctx, "scopes": ["global"]}, [weaker], {}).candidate_ids == []


async def test_scoped_variant_keys_reach_execution_and_audit(imported_catalog, binding, transport):
    base = next(row for row in imported_catalog if row["id"] == "operations.build-status.read")
    regional = {**base, "scope": "se", "version": "1.0.0"}
    nordics = {**base, "scope": "nordics", "version": "5.0.0"}
    global_entry = {**base, "version": "9.0.0"}
    entries = [global_entry, nordics, regional]
    result = select(
        {"goal": base["name"], "permissions": [], "scopes": ["global", "nordics", "se"]},
        entries,
        {},
    )
    assert result.candidate_ids == [base["id"]]
    assert result.candidate_keys == [(base["id"], "se", "1.0.0")]
    assert select(
        {"goal": base["name"], "permissions": [], "scopes": ["nordics", "global"]},
        entries,
        {},
    ).candidate_keys == [(base["id"], "nordics", "5.0.0")]
    audit = []
    registry = Registry(
        entries, {binding_key(entry): binding for entry in entries}, transport, audit.append
    )
    assert registry.filter(result.candidate_keys) == [regional]
    assert (
        await registry.execute(
            result.candidate_keys,
            result.candidate_keys[0],
            "caller",
            result.rationale,
            lambda entry, pin: entry["scope"],
        )
        == "se"
    )
    assert audit[0]["scope"] == "se"
    assert audit[0]["selection_rationale"]["tie_broken_by"][0]["field"] == "scope"


def test_same_id_version_selection_and_ambiguous_scopes(imported_catalog):
    base = next(row for row in imported_catalog if row["id"] == "operations.build-status.read")
    newer = {**base, "version": "1.0.10"}
    older = {**base, "version": "1.0.9"}
    ctx = {"goal": base["name"], "permissions": []}
    result = select(ctx, [older, newer], {})
    assert result.candidate_keys == [(base["id"], "global", "1.0.10")]
    assert result.rationale["tie_broken_by"][0]["field"] == "version"
    scoped = [{**base, "scope": scope} for scope in ("se", "no")]
    with pytest.raises(SelectionError, match="Ambiguous"):
        select({**ctx, "scopes": ["se", "no"]}, scoped, {})
