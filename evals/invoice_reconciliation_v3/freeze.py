"""Create once, or verify, the immutable Task 2 v3 bundle."""

import argparse
import datetime
import hashlib
import json
from pathlib import Path

from .evaluate import gold_audit, input_hashes, verify_bundle

ROOT = Path(__file__).parent


def create():
    manifest = ROOT / "manifest.json"
    if manifest.exists():
        raise RuntimeError("Manifest already exists; frozen criteria cannot be replaced")
    validation = json.loads((ROOT / "validation-results.json").read_text())
    if not validation["all_passed"] or not validation["isolated_sandbox_verified"]:
        raise RuntimeError("Reference and mutation validation must pass in isolation first")
    if (
        not validation["public_specification"]["all_passed"]
        or validation["public_specification"]["cases"] < 20
    ):
        raise RuntimeError("Independent public-specification validation must pass before freeze")
    gold_audit(ROOT)
    files = {
        path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(ROOT.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }
    if validation["validated_files"] != {
        name: digest for name, digest in files.items() if name != "validation-results.json"
    }:
        raise RuntimeError("Bundle changed after isolated validation; validate again before freeze")
    value = {
        "task": "complex-invoice-reconciliation",
        "version": "3",
        "revision_disclosure": "Created after Task 2 v2 smoke; no historical attempt rescoring.",
        "frozen_at": datetime.datetime.now(datetime.UTC).isoformat(),
        "files": files,
        "inputs": input_hashes(ROOT),
        "acceptance_groups": 12,
        "synthetic_only": True,
    }
    manifest.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", newline="\n")


def verify():
    manifest = ROOT / "manifest.json"
    digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
    value = verify_bundle(ROOT, digest)
    gold_audit(ROOT)
    return {
        "verified": True,
        "manifest_sha256": digest,
        "files": len(value["files"]),
        "inputs": value["inputs"],
        "frozen_at": value["frozen_at"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    if parser.parse_args().create:
        create()
    print(json.dumps(verify(), indent=2))
