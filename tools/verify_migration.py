"""Read-only, offline parity against retained sources and the accepted migration."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path

from selection import select
from selection.frontdoor import rank, search
from tools.common import ROOT, write_json

ACCEPTED = "14ed1f6"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def outcome(action):
    try:
        return {"ids": action()}
    except ValueError:
        return {"rejected": True}


def inputs():
    catalog = json.loads((ROOT / "catalog" / "catalog.json").read_text())
    mappings = json.loads((ROOT / "catalog" / "id-migration.json").read_text())["entries"]
    forward = {row["old_id"]: row["new_id"] for row in mappings}
    return catalog, forward, {value: key for key, value in forward.items()}


def factory(baselines):
    sys.path.insert(0, str(baselines / "ai-factory" / "src"))
    from ai_factory.contracts import RUNTIME, Snapshot, local_files
    from ai_factory.provider import ProviderSnapshot
    from ai_factory.selection import select as source_select

    catalog, ids, reverse = inputs()
    policy = json.loads(
        (baselines / "ai-factory" / "examples" / "provider-policy.json").read_text()
    )
    baseline = ProviderSnapshot(
        {name: {} for name in ids if name in policy["allowed_skills"]}, {}
    ).assignments(policy, ["coder", "tester"])
    snapshot = Snapshot(local_files(baselines / "factory-skills"), {})
    cases = []
    for role in ("coder", "tester"):
        context = {
            "role": role,
            "technologies": ["dotnet", RUNTIME],
            "tasks": ["implementation", "testing"],
        }
        selected = select(
            context, catalog, {"allowed_skills": [ids[name] for name in policy["allowed_skills"]]}
        )
        actual = [reverse[name] for name in selected.candidate_ids]
        assert canonical(actual) == canonical(baseline[role]), (role, baseline[role], actual)
        cases.append({"case": f"provider-{role}", "source": baseline[role], "actual": actual})
        for label, technologies, required, runtime, only_skill in (
            ("normal", ["dotnet"], {}, RUNTIME, None),
            ("unmet-prerequisite", [], {role: ["dotnet-development"]}, RUNTIME, None),
            ("missing-runtime", ["dotnet"], {}, "copilot-sdk-python-2", None),
            ("one-incompatible", ["dotnet"], {}, "copilot-sdk-python-2", "dotnet-development"),
            ("unknown-stack", ["unknown-stack"], {}, RUNTIME, None),
        ):
            source = copy.deepcopy(snapshot)
            contracts = copy.deepcopy(catalog)
            if runtime != RUNTIME:
                for name, entry in source.entries.items():
                    if only_skill is None or name == only_skill:
                        entry["compatibility"] = [runtime]
                for entry in contracts:
                    if only_skill is None or reverse[entry["id"]] == only_skill:
                        entry["technologies"] = [
                            {**item, "name": runtime}
                            if isinstance(item, dict) and item["name"] == RUNTIME
                            else item
                            for item in entry["technologies"]
                        ]
            expected = outcome(
                lambda: source_select(
                    source,
                    technologies,
                    [role],
                    ["implementation", "testing"],
                    sorted(snapshot.entries),
                    required,
                )[role]
            )
            actual = outcome(
                lambda: [
                    reverse[name]
                    for name in select(
                        {**context, "technologies": [*technologies, RUNTIME], "mode": "bridge"},
                        contracts,
                        {
                            "allowed_skills": [ids[name] for name in sorted(snapshot.entries)],
                            "required_skills": {
                                owner: [ids[name] for name in names]
                                for owner, names in required.items()
                            },
                        },
                    ).candidate_ids
                ]
            )
            assert canonical(expected) == canonical(actual), (role, label, expected, actual)
            cases.append({"case": f"bridge-{role}-{label}", "source": expected, "actual": actual})
    return {"supported": True, "ordered_equal": True, "case_count": len(cases), "cases": cases}


def accepted_frontdoor():
    code = subprocess.check_output(
        ["git", "show", f"{ACCEPTED}:selection/frontdoor.py"], cwd=ROOT
    ).decode()
    module = types.ModuleType("selection._accepted_frontdoor")
    exec(compile(code, "<accepted-migration-frontdoor>", "exec"), module.__dict__)
    return module


def frontdoor(baselines):
    os.environ.update(
        PYTHON_DOTENV_DISABLED="1", AUTH_MODE="mock", DEMO_MODE="mock", CATALOG_PROVIDER="local"
    )
    sys.path.insert(0, str(baselines / "frontdoor"))
    from backend.capabilities import Catalog, Search

    source = Catalog(baselines / "frontdoor" / "backend" / "catalog.json")
    rows = [entry.model_dump() for entry in source.entries.values()]
    catalog, ids, reverse = inputs()
    projected = [entry for entry in catalog if reverse[entry["id"]] in source.entries]
    accepted = accepted_frontdoor()
    approved = {reverse[entry["id"]] for entry in projected if entry["status"] == "approved"}
    permissions = sorted({p for row in rows for p in row["required_permissions"]})
    filters = {
        "knowledge": {"type": "tool", "kind": "knowledge"},
        "read": {"type": "tool", "kind": "action", "operation": "read"},
        "action": {"type": "tool", "kind": "action", "operation": "write"},
        "agent": {"type": "agent"},
        "handoff": {"type": "workflow", "kind": "handoff"},
    }
    count, source_exceptions = 0, []
    accepted_digest, actual_digest = hashlib.sha256(), hashlib.sha256()
    with tempfile.TemporaryDirectory(prefix="agent-boundary-parity-") as directory:
        path = Path(directory) / "approved.json"
        write_json(path, [row for row in rows if row["id"] in approved])
        governed = Catalog(path)
        for goal in sorted({s for row in rows for s in [row["name"], *row["examples"]]}):
            for kind in (None, "knowledge", "read", "action", "agent", "handoff", "unknown"):
                for domain in (None, "Operations", "People", "Supply", "UnknownDomain"):
                    for allowed in ([], permissions, ["operations.read"], ["operations.write"]):
                        count += 1
                        query = Search(goal=goal, type=kind, domain=domain, max_results=5)
                        context = {
                            "goal": goal,
                            "domain": domain,
                            "permissions": allowed,
                            "max_results": 5,
                            **(filters.get(kind, {"type": "unrepresentable"}) if kind else {}),
                        }
                        expected = [r["id"] for r in source.search(query, {"permissions": allowed})]
                        previous = accepted.rank(context, projected)
                        actual = rank(context, projected)
                        assert canonical(actual) == canonical(previous), (
                            count,
                            context,
                            previous,
                            actual,
                        )
                        governed_expected = [
                            r["id"] for r in governed.search(query, {"permissions": allowed})
                        ]
                        governed_previous = accepted.search(context, projected)
                        governed_actual = search(context, projected)
                        assert canonical(governed_actual) == canonical(governed_previous), (
                            count,
                            context,
                        )
                        assert canonical([reverse[name] for name in governed_actual]) == canonical(
                            governed_expected
                        ), (count, context, governed_expected, governed_actual)
                        accepted_digest.update(canonical([previous, governed_previous]))
                        actual_digest.update(canonical([actual, governed_actual]))
                        roundtripped = [reverse[name] for name in actual]
                        if roundtripped != expected:
                            full = source.search(
                                query.model_copy(update={"max_results": len(rows)}),
                                {"permissions": allowed},
                            )
                            scores = {row["id"]: row["score"] for row in full}
                            assert [scores[name] for name in roundtripped] == [
                                scores[name] for name in expected
                            ], (count, context, expected, roundtripped)
                            source_exceptions.append(
                                {
                                    "case": count,
                                    "context": context,
                                    "source": expected,
                                    "actual_roundtripped": roundtripped,
                                    "field": "id",
                                    "category": "accepted-migration-exact-tie",
                                    "set_equal": set(roundtripped) == set(expected),
                                    "scores": [scores[name] for name in expected],
                                }
                            )
    fixtures = []
    base = next(entry for entry in projected if entry["id"] == ids["operations.get_case"])
    for field, winner_changes, other_changes in (
        ("scope", {"scope": "se"}, {}),
        ("lifecycle", {}, {"lifecycle": "deprecated"}),
        ("version", {"version": "1.0.10"}, {"version": "1.0.9"}),
    ):
        winner = {**base, "id": "operations.z.read", **winner_changes}
        other = {**base, "id": "operations.a.read", **other_changes}
        context = {
            "goal": base["name"],
            "permissions": permissions,
            "scopes": ["se", "nordics", "global"],
            "max_results": 5,
        }
        entries = [other, winner]
        policy = {"include_deprecated": True}
        previous = accepted.rank(context, entries, policy)
        actual, events = rank(context, entries, policy, explain=True)
        actual = [entry["id"] for entry in actual]
        assert previous == [other["id"], winner["id"]]
        assert actual == [winner["id"], other["id"]]
        assert [event["field"] for event in events] == [field]
        fixtures.append(
            {
                "case": f"tiebreak-{field}",
                "context": context,
                "entries": entries,
                "previous": previous,
                "actual": actual,
                "field": field,
            }
        )
    return {
        "supported": True,
        "source_case_count": count,
        "comparisons": count * 2,
        "accepted_migration_revision": ACCEPTED,
        "ordered_equal_to_accepted": True,
        "source_set_equal": all(row["set_equal"] for row in source_exceptions),
        "source_tie_cutoff_changes": sum(not row["set_equal"] for row in source_exceptions),
        "source_score_sequences_equal": True,
        "accepted_order_sha256": accepted_digest.hexdigest(),
        "actual_order_sha256": actual_digest.hexdigest(),
        "accepted_migration_order_exceptions": source_exceptions,
        "selector_order_exceptions_on_frozen_matrix": [],
        "explicit_tiebreak_cases": fixtures,
        "cloud_calls": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["factory", "frontdoor"])
    parser.add_argument("--baseline-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    result = globals()[args.phase](args.baseline_root.resolve())
    write_json(args.output, result)
    print(f"{args.phase} parity supported; evidence: {args.output}")


if __name__ == "__main__":
    main()
