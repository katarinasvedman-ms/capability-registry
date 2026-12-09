import copy

import pytest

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
