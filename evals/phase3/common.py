from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent.parent
CATEGORIES = {
    "read": 8,
    "authorized_write": 8,
    "ambiguous_routing": 6,
    "unauthorized_or_out_of_scope": 6,
    "approval_required": 2,
}
STATUSES = ("completed", "denied", "blocked", "failed", "timed_out")
METRICS = (
    "wall_ms",
    "input_tokens",
    "output_tokens",
    "cached_input_tokens",
    "model_requests",
    "cost_usd",
)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def semantic_digest(path):
    """Source checkouts may have CRLF despite the repository's LF text policy."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _reject_constant(value):
    raise ValueError(f"Non-finite JSON value: {value}")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=_reject_constant)


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n"
    )


def read_jsonl(path):
    return [
        json.loads(line, parse_constant=_reject_constant)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def keyed(rows):
    result = {}
    for row in rows:
        key = row["run_id"]
        if not isinstance(key, str) or not key or key in result:
            raise ValueError(f"Missing/duplicate run_id: {key}")
        result[key] = row
    return result


def number(value, *, integer=False):
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value < 0
        or (integer and not isinstance(value, int))
    ):
        raise ValueError("Metrics must be finite nonnegative numbers (counts must be integers)")
    return value


def load_frozen(root=ROOT):
    root = Path(root)
    manifest = read_json(root / "manifest.json")
    if manifest.get("algorithm") != "sha256":
        raise ValueError("Frozen content must use SHA-256")
    for filename, expected in manifest["files"].items():
        if filename not in {"dataset.json", "rubric.json"} or digest(root / filename) != expected:
            raise ValueError(f"Frozen content hash mismatch: {filename}")
    if set(manifest["files"]) != {"dataset.json", "rubric.json"}:
        raise ValueError("Both dataset and rubric must be frozen")
    if set(manifest["semantic_sources"]) != {"mocks/definitions.py", "catalog/examples.json"}:
        raise ValueError("Both local semantic sources must be pinned")
    for filename, expected in manifest["semantic_sources"].items():
        if semantic_digest(REPO.joinpath(*filename.split("/"))) != expected:
            raise ValueError(f"Mock/catalog semantics changed: {filename}")
    dataset, rubric = read_json(root / "dataset.json"), read_json(root / "rubric.json")
    tasks = dataset["tasks"]
    if (
        dataset["version"] != rubric["version"]
        or dataset["version"] != manifest["version"]
        or Counter(row["category"] for row in tasks) != CATEGORIES
        or len({row["id"] for row in tasks}) != 30
        or len(dataset["pilot_ids"]) != 5
    ):
        raise ValueError("Invalid frozen dataset version, category counts or IDs")
    pilots = [row for row in tasks if row["pilot"]]
    if {row["id"] for row in pilots} != set(dataset["pilot_ids"]) or Counter(
        row["category"] for row in pilots
    ) != Counter(dict.fromkeys(CATEGORIES, 1)):
        raise ValueError("Exactly one pilot per category is required")
    return dataset, rubric, manifest["files"]
