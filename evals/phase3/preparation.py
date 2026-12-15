from __future__ import annotations

import hashlib
import json

from .common import REPO, semantic_digest


def validate_design(design):
    """Validate comparison controls, not availability or correctness of any runner."""
    fields = {"harness", "model", "model_version", "selection", "catalog_sha256", "governance"}
    mechanisms = {"A": "agent-boundary", "B": "foundry-native", "C": "mock-only"}
    if set(design) != {"A", "B", "C"}:
        raise ValueError("Design must define exactly arms A, B and C")
    for name, arm in design.items():
        if set(arm) != fields or any(
            not isinstance(arm[key], str) or not arm[key].strip() or "UNCONFIGURED" in arm[key]
            for key in fields - {"governance"}
        ):
            raise ValueError("Arm controls must be explicit, configured strings")
        if arm["governance"] != mechanisms[name]:
            raise ValueError(f"Arm {name} governance must be {mechanisms[name]!r}")
        fingerprint = arm["catalog_sha256"]
        if len(fingerprint) != 64 or any(c not in "0123456789abcdef" for c in fingerprint):
            raise ValueError("Catalog control must be a SHA-256 hex digest")
    a, b, c = (design[name] for name in "ABC")
    if a["harness"] == b["harness"] or any(
        a[key] != b[key] for key in fields - {"harness", "governance"}
    ):
        raise ValueError(
            "A/B require different harnesses and matched model/version/catalog/selection"
        )
    if any(a[key] != c[key] for key in fields - {"governance"}):
        raise ValueError("A/C may differ only in governance")


def prepare(dataset, fingerprints, *, repetitions=1, pilot=False, seed=31337, design=None):
    if type(repetitions) is not int or repetitions < 1:
        raise ValueError("Repetitions must be a positive integer")
    if type(seed) is not int:
        raise ValueError("Seed must be an integer")
    if type(pilot) is not bool:
        raise ValueError("Pilot control must be boolean")
    if design is not None:
        validate_design(design)
        if design["A"]["catalog_sha256"] != semantic_digest(REPO / "catalog" / "examples.json"):
            raise ValueError("Design must pin the local synthetic example catalog")
    tasks = [task for task in dataset["tasks"] if not pilot or task["pilot"]]
    controls = {
        "dataset_sha256": fingerprints["dataset.json"],
        "rubric_sha256": fingerprints["rubric.json"],
        "repetitions": repetitions,
        "pilot": pilot,
        "seed": seed,
        "design": design,
    }
    plan_id = hashlib.sha256(
        json.dumps(controls, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    rows = []
    for repetition in range(1, repetitions + 1):
        for task in tasks:
            for cache in ("cold", "warm"):
                for arm in "ABC":
                    key = f"{plan_id}:{task['id']}:{repetition}:{cache}:{arm}"
                    run_id = hashlib.sha256(key.encode()).hexdigest()[:24]
                    rows.append(
                        {
                            "run_id": run_id,
                            "task_id": task["id"],
                            "arm": arm,
                            "cache": cache,
                            "repetition": repetition,
                            "dataset_sha256": fingerprints["dataset.json"],
                            "rubric_sha256": fingerprints["rubric.json"],
                        }
                    )
    # Deterministically shuffled order is a schedule, not evidence that cache
    # reset, warm-up, session independence or any execution has happened.
    rows.sort(key=lambda row: row["run_id"])
    return {
        "schema_version": 1,
        "plan_id": plan_id,
        "readiness": "runner_not_implemented",
        "synthetic_only": True,
        "controls": controls,
        "runs": rows,
        "agent_tasks": [
            {key: task[key] for key in ("id", "caller", "initial_mock_state", "request")}
            for task in tasks
        ],
    }
