"""Create-once v2 manifest, gated by independently executed evaluator controls."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from evals.complex_repair.freeze import canonical, digest
from evals.complex_repair.freeze import verify as verify_v1
from evals.complex_repair.v2.integrity import inventory
from evals.complex_repair.v2.validation import REQUIRED_CASES

ROOT = Path(__file__).resolve().parent
VERSION = "2"
SOURCES = (
    "__init__.py",
    "acceptance.py",
    "integrity.py",
    "public_runner.py",
    "freeze.py",
    "validation.py",
)


def fingerprint(root=ROOT):
    root = Path(root)
    parent = root.parent
    v1 = verify_v1(parent)
    v1_files = {
        str(path.relative_to(parent)).replace("\\", "/"): digest(canonical(path))
        for path in sorted(parent.rglob("*"))
        if path.is_file()
        and root not in path.parents
        and "__pycache__" not in path.parts
        and path.suffix != ".pyc"
    }
    sources = {name: digest(canonical(root / name)) for name in SOURCES}
    return {
        "evaluator_version": VERSION,
        "v1": {
            "version": "v1",
            "baseline_commit": "1c7ec9381aa0db082472aa42bea5237abccdcacf",
            "files_sha256": v1_files,
        },
        "fixture_tree_sha256": v1["fixture_tree_sha256"],
        "task_prompt_sha256": v1["task_prompt_sha256"],
        "evaluator_sources_sha256": sources,
        "hidden_test_sha256": digest(
            json.dumps(
                {"v1_acceptance": v1["evaluator"]["acceptance.py"], "v2": sources},
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ),
        "scoring_rubric_sha256": digest(canonical(root / "rubric.json")),
        "expected_test_inventory": inventory(parent / "fixture"),
        "validation_report_sha256": digest(canonical(root / "validation-results.json")),
        "change_from_v1": (
            "Allow additive imports preserving bindings and original ASTs; verify exact original "
            "discovery/execution receipts. All v1 functional/packaging checks are inherited "
            "unchanged. Prior runs are not rescored."
        ),
    }


def verify(root=ROOT):
    root = Path(root)
    expected = json.loads((root / "manifest.json").read_text())
    if expected != fingerprint(root):
        raise ValueError("Frozen v2 evaluator, controls, fixture, rubric or v1 history changed")
    return expected


def create(root=ROOT):
    root = Path(root)
    report = json.loads((root / "validation-results.json").read_text())
    cases = report["cases"]
    if cases.keys() != REQUIRED_CASES.keys():
        raise ValueError("Missing or unexpected evaluator controls")
    for label, expected in REQUIRED_CASES.items():
        actual = cases[label]
        if (
            actual["success"] is not expected
            or actual["tests_run"] != 11
            or actual["skipped"] != 0
            or (expected and (actual["failures"] or actual["errors"]))
            or (not expected and not (actual["failures"] or actual["errors"]))
        ):
            raise ValueError(f"Evaluator control failed: {label}")
    result = fingerprint(root)
    if report["evaluator_sources_sha256"] != result["evaluator_sources_sha256"]:
        raise ValueError("Evaluator changed since independent validation")
    with (root / "manifest.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    return verify(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    args = parser.parse_args()
    print(json.dumps(create() if args.create else verify(), indent=2))


if __name__ == "__main__":
    main()
