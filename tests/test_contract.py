import copy
import json

from tools.common import ROOT
from tools.validate_catalog import validate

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
