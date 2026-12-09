"""Deterministic, offline migration of explicitly supplied retained inputs."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile

from capability_registry import binding_key, tool_name
from tools.common import ROOT, write_json

SEED = 20261118
CAPABILITIES = {
    "mock.create_ticket": "create-ticket",
    "mock.deploy_release": "deploy-release",
    "mock.get_build_status": "build-status",
    "operations.admin_report": "admin-report",
    "operations.create_service_request": "service-request",
    "operations.get_case": "case",
    "operations.get_hardware_order": "hardware-order",
    "operations.old_inventory": "inventory",
    "operations.open_case": "case",
    "operations.open_expenses": "expenses",
    "operations.order_hardware": "hardware",
    "people.employee_self_service": "employee-self-service",
    "people.get_leave_request": "leave-request",
    "people.leave_balance": "leave-balance",
    "people.leave_policy": "leave-policy",
    "people.request_leave": "leave",
    "supply.assess_risk": "product-supply-risk",
    "supply.check_inventory": "inventory",
    "mock.action_agent": "action-assistant",
}


def canonical_domain(domain):
    return re.sub("[^a-z0-9]", "", domain.lower())


def migrate(rows, *, synthetic=False):
    result, mappings = [], []
    for original in rows:
        entry = copy.deepcopy(original)
        old_id = entry["id"]
        entry["domain"] = canonical_domain(entry["domain"])
        if synthetic:
            title = entry["name"]
            if " dossier " in title:
                title = title.removeprefix(original["domain"] + " ")
            capability = re.sub("[^a-z0-9]+", "-", title.lower()).strip("-")
            # Country IT and the business domain IT must not share a scope token.
            if entry["scope"] == "it":
                entry["scope"] = "italy"
                entry["description"] = entry["description"].replace("scope: it.", "scope: italy.")
                entry["examples"] = [
                    re.sub(r"\bit\b", "italy", example) for example in entry["examples"]
                ]
            if entry["risk_tier"] == "privileged":
                entry["approval_required"] = True
        else:
            capability = entry["name"] if entry["type"] == "skill" else CAPABILITIES[old_id]
        entry["id"] = f"{entry['domain']}.{capability}.{entry['operation']}"
        if entry["protocol"] == "handoff":
            entry["protocol"] = "deeplink"
        if entry["type"] != "skill":
            entry["invocation"] = {
                "adapter": entry["protocol"],
                "tool": tool_name(entry["id"]),
            }
        mapping = {
            "old_id": old_id,
            "new_id": entry["id"],
            "old_scope": original["scope"],
            "new_scope": entry["scope"],
            "version": entry["version"],
            "old_domain": original["domain"],
            "new_domain": entry["domain"],
            "reason": "domain-normalised"
            if original["domain"] != entry["domain"]
            else "capability-path",
            "review": old_id == "operations.get_case",
        }
        if original["protocol"] != entry["protocol"]:
            mapping["protocol_change"] = {
                "old": original["protocol"],
                "new": entry["protocol"],
                "reason": "existing-application-handoff",
            }
        result.append(entry)
        mappings.append(mapping)
    ids = {row["old_id"]: row["new_id"] for row in mappings}
    for entry in result:
        entry["requires"] = [ids[name] for name in entry.get("requires", [])]
    return result, mappings


def migrate_bindings(rows, mappings, bindings, *, derived=False):
    names = {row["old_id"]: row["new_id"] for row in mappings}
    entries = {row["id"]: row for row in rows}
    result = {}
    for old_id, binding in bindings.items():
        entry = entries[names[old_id]]
        pin = copy.deepcopy(binding)
        if entry["type"] == "skill":
            pin["skill_name"] = old_id
        elif derived and "tool_name" in pin:
            pin["tool_name"] = "mock___" + entry["invocation"]["tool"]
        result[binding_key(entry)] = pin
    return result


def run(archive_path, synthetic_path, examples_path, example_bindings_path):
    with ZipFile(archive_path) as archive:
        raw = archive.read("catalog/catalog.json")
        original = json.loads(raw)
        catalog, mappings = migrate(original)
        assert len(catalog) == 28
        allowed = {"id", "scope", "invocation", "requires", "domain", "protocol"}
        for before, after in zip(original, catalog, strict=True):
            assert {k for k in before if before[k] != after[k]} <= allowed
        bindings = migrate_bindings(
            catalog, mappings, json.loads(archive.read("catalog/bindings.json"))
        )
    sample, sample_map = migrate(json.loads(examples_path.read_text()))
    sample_bindings = migrate_bindings(
        sample, sample_map, json.loads(example_bindings_path.read_text()), derived=True
    )
    frozen = synthetic_path.read_bytes()
    synthetic, synthetic_map = migrate(json.loads(frozen), synthetic=True)
    assert len(synthetic) == 1000
    manifest = {
        "format": 1,
        "seed": SEED,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "synthetic_v1_sha256": hashlib.sha256(frozen).hexdigest(),
        "entries": mappings,
        "examples": sample_map,
        "synthetic": synthetic_map,
    }
    write_json(ROOT / "catalog" / "id-migration.json", manifest)
    write_json(ROOT / "catalog" / "catalog.json", catalog)
    write_json(ROOT / "catalog" / "bindings.json", bindings)
    write_json(ROOT / "catalog" / "examples.json", sample)
    write_json(ROOT / "catalog" / "example-bindings.json", sample_bindings)
    (ROOT / "catalog" / "catalog-synthetic-1k.v1.json").write_bytes(frozen)
    write_json(ROOT / "catalog" / "catalog-synthetic-1k.json", synthetic)
    tiers = json.loads((ROOT / "catalog" / "project-tiers.json").read_text())
    for pin in bindings.values():
        endpoints = tiers[pin["risk_tier"]]
        if pin["project_endpoint"] not in endpoints:
            endpoints.append(pin["project_endpoint"])
    write_json(ROOT / "catalog" / "project-tiers.json", tiers)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--synthetic", required=True, type=Path)
    parser.add_argument("--examples", required=True, type=Path)
    parser.add_argument("--example-bindings", required=True, type=Path)
    args = parser.parse_args()
    run(args.archive, args.synthetic, args.examples, args.example_bindings)


if __name__ == "__main__":
    main()
