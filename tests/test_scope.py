import copy

import pytest

from selection.frontdoor import discovery_matches, search
from selection.static import SelectionError, select
from tests.test_contract import SCHEMA
from tools.validate_catalog import validate


def test_scope_required_and_nonempty(imported_catalog):
    rows = copy.deepcopy(imported_catalog)
    del rows[0]["scope"]
    assert validate(rows, SCHEMA)
    rows[0]["scope"] = ""
    assert validate(rows, SCHEMA)


def test_scope_is_exact_and_fails_closed_for_empty_membership(imported_catalog):
    row = copy.deepcopy(imported_catalog[0])
    row["scope"] = "se"
    assert not discovery_matches({}, row)
    assert not discovery_matches({"scopes": []}, row)
    assert not discovery_matches({"scopes": ["nordics", "global"]}, row)
    assert discovery_matches({"scopes": ["se"]}, row)
    row["scope"] = "global"
    assert discovery_matches({}, row)
    assert not discovery_matches({"scopes": ["se"]}, row)


def test_both_selection_paths_enforce_scope(reviewed_catalog):
    rows = copy.deepcopy(reviewed_catalog)
    for entry in rows:
        entry["scope"] = "bu-release"
    ctx = {"goal": "Test create_ticket", "permissions": ["operations.write"]}
    assert search(ctx, rows) == []
    assert "operations.create-ticket.write" in search({**ctx, "scopes": ["bu-release"]}, rows)
    skill_ctx = {
        "role": "coder",
        "tasks": ["implementation", "testing"],
        "technologies": ["dotnet", "copilot-sdk-python-1"],
        "permissions": [],
    }
    policy = {
        "allowed_skills": ["engineering.dotnet-development.read", "engineering.test-strategy.read"]
    }
    with pytest.raises(SelectionError, match="No approved"):
        select(skill_ctx, rows, policy)
    assert select({**skill_ctx, "scopes": ["bu-release"]}, rows, policy).candidate_ids
