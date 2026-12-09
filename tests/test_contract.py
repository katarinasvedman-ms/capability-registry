import copy
import json

import pytest

from capability_registry import binding_key, tool_name
from tools.common import ROOT
from tools.validate_catalog import inspect_catalog, validate

SCHEMA = json.loads((ROOT / "contracts" / "capability.schema.json").read_text())


def test_example_catalog_is_valid_but_not_production_ready(imported_catalog):
    assert validate(imported_catalog, SCHEMA) == []
    assert any(
        "not production readiness" in error
        for error in validate(imported_catalog, SCHEMA, ready=True)
    )


def test_catalog_validation_accepts_mixed_toolbox_and_a2a_bindings(imported_catalog):
    bindings = json.loads((ROOT / "catalog" / "example-bindings.json").read_text())
    assert validate(imported_catalog, SCHEMA, bindings) == []


def test_schema_refuses_escape_hatches_and_invented_approval(imported_catalog):
    catalog = copy.deepcopy(imported_catalog)
    catalog[0]["metadata"] = {"anything": "not a contract"}
    assert any("Additional properties" in error for error in validate(catalog, SCHEMA))
    del catalog[0]["metadata"]
    catalog[0]["status"] = "approved"
    catalog[0]["reviewer"] = None
    assert validate(catalog, SCHEMA)


def test_validation_rejects_bad_inputs_dependencies_and_tier(reviewed_catalog, binding):
    catalog = copy.deepcopy(reviewed_catalog)
    skill = next(entry for entry in catalog if entry["type"] == "skill")
    tool = next(entry for entry in catalog if entry["type"] == "tool")
    tool["inputs"] = {"type": "made-up"}
    skill["requires"] = [skill["id"]]
    skill["risk_tier"] = "privileged"
    skill["approval_required"] = True
    errors = validate(catalog, SCHEMA, {skill["id"]: binding})
    assert any("invalid input JSON Schema" in error for error in errors)
    assert any("Cyclic" in error for error in errors)
    assert any("trust tier" in error for error in errors)


def test_duplicate_ids_and_missing_references_are_rejected(imported_catalog):
    catalog = copy.deepcopy(imported_catalog)
    catalog[0]["requires"] = ["does-not-exist"]
    catalog.append(copy.deepcopy(catalog[0]))
    errors = validate(catalog, SCHEMA)
    assert any("Duplicate" in error for error in errors)
    assert any("missing requires reference" in error for error in errors)


def test_optional_requires_defaults_and_constraint_validation(imported_catalog):
    catalog = copy.deepcopy(imported_catalog)
    del catalog[0]["requires"]
    catalog[0]["technologies"] = [{"name": "dotnet", "constraint": ">=8,<10"}]
    assert validate(catalog, SCHEMA) == []
    catalog[0]["technologies"][0]["constraint"] = "run arbitrary code"
    assert any("Unsupported" in error for error in validate(catalog, SCHEMA))


def test_privileged_binding_cannot_disguise_a_general_project(imported_catalog):
    entry = copy.deepcopy(
        next(r for r in imported_catalog if r["id"] == "operations.deploy-release.write")
    )
    entry["risk_tier"] = "privileged"
    general = {
        "project_endpoint": "https://example.services.ai.azure.com/api/projects/general",
        "toolbox": "tools",
        "version": "2",
        "risk_tier": "privileged",
    }
    assert any(
        "privileged entry resolves to general" in error
        for error in validate([entry], SCHEMA, {entry["id"]: general})
    )
    privileged = {
        **general,
        "project_endpoint": general["project_endpoint"].replace("/general", "/privileged"),
    }
    assert validate([entry], SCHEMA, {entry["id"]: privileged}) == []


def test_non_mcp_protocol_cannot_hide_a_general_project_binding(imported_catalog, binding):
    entry = copy.deepcopy(next(row for row in imported_catalog if row["protocol"] == "a2a"))
    entry["risk_tier"] = "privileged"
    pin = {
        **binding,
        "risk_tier": "privileged",
        "project_endpoint": "https://example.services.ai.azure.com/api/projects/general",
    }
    assert any(
        "CR005" in error and "privileged entry resolves to general" in error
        for error in validate([entry], SCHEMA, {binding_key(entry): pin})
    )


@pytest.mark.parametrize(
    "changes,code",
    [
        ({"domain": "people"}, "CR001"),
        ({"scope": "operations"}, "CR002"),
        ({"scope": "se", "name": "SE build lookup"}, "CR002"),
        ({"invocation": {"adapter": "mcp", "tool": "legacy_tool"}}, "CR004"),
    ],
)
def test_path_lint_errors_identify_entry_and_fix(imported_catalog, changes, code):
    base = next(row for row in imported_catalog if row["id"] == "operations.build-status.read")
    entry = {**base, **changes}
    issues = inspect_catalog([entry], SCHEMA)
    issue = next(issue for issue in issues if issue["code"] == code)
    assert issue["id"] == entry["id"] and issue["fix_hint"]
    assert issue["severity"] == "error"
    assert any(code in error and "Fix:" in error for error in validate([entry], SCHEMA))


def test_composite_uniqueness_and_binding_resolution(imported_catalog, binding):
    base = imported_catalog[0]
    rows = [base, {**base, "scope": "se"}, {**base, "version": "2.0.0"}]
    assert validate(rows, SCHEMA) == []
    assert any("CR003" in error for error in validate([*rows, rows[1]], SCHEMA))
    assert any(
        "Ambiguous ID-only binding" in error
        for error in validate(rows, SCHEMA, {base["id"]: binding})
    )
    assert validate(rows, SCHEMA, {binding_key(row): binding for row in rows}) == []


def test_warning_inventory_is_per_variant_and_non_fatal(imported_catalog):
    base = next(row for row in imported_catalog if row["id"] == "operations.build-status.read")
    common = {**base, "description": "Read build status", "examples": ["Read a build"]}
    first = {
        **common,
        "scope": "se",
        "lifecycle": "deprecated",
        "additional_search_text": "READ build status.",
    }
    second = {**common, "scope": "no"}
    rows = [first, second]
    issues = inspect_catalog(rows, SCHEMA)
    assert {issue["code"] for issue in issues} == {"CR007", "CR008", "CR009", "CR010"}
    assert all(issue["severity"] == "warning" and issue["fix_hint"] for issue in issues)
    assert {(issue["id"], issue["scope"]) for issue in issues} == {
        (base["id"], "se"),
        (base["id"], "no"),
    }
    assert validate(rows, SCHEMA) == []


def test_requires_resolution_and_long_acyclic_graph(imported_catalog):
    base = next(row for row in imported_catalog if row["id"] == "operations.build-status.read")
    rows = []
    for index in range(1001):
        identifier = f"operations.node-{index}.read"
        rows.append(
            {
                **base,
                "id": identifier,
                "invocation": {"adapter": "mcp", "tool": tool_name(identifier)},
                "requires": [f"operations.node-{index + 1}.read"] if index < 1000 else [],
            }
        )
    assert validate(rows, SCHEMA) == []
    rows[-1]["requires"] = ["operations.node-0.read"]
    assert any("CR006" in error and "Cyclic" in error for error in validate(rows, SCHEMA))


@pytest.mark.parametrize("invalid", [False, True])
def test_cli_fails_errors_but_retains_nonfatal_warnings(imported_catalog, tmp_path, invalid):
    import subprocess
    import sys

    entry = copy.deepcopy(imported_catalog[0])
    entry["examples"] = ["Only one example"]
    if invalid:
        entry["domain"] = "another"
    catalog, report = tmp_path / "catalog.json", tmp_path / "report.json"
    catalog.write_text(json.dumps([entry]))
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "tools.validate_catalog",
            "--offline",
            "--catalog",
            str(catalog),
            "--report",
            str(report),
            "--quiet",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == int(invalid), result.stdout + result.stderr
    findings = json.loads(report.read_text())
    assert bool(findings["errors"]) == invalid
    assert findings["warnings"][0]["code"] == "CR008"
