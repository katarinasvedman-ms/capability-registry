"""Canonical clean input archive and immutable experiment fingerprints."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def canonical(path):
    return Path(path).read_bytes().replace(b"\r\n", b"\n")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(root=ROOT):
    root = Path(root)
    fixture = {
        path.name: digest(canonical(path))
        for path in sorted((root / "fixture").iterdir())
        if path.is_file()
    }
    return {
        "schema_version": 1,
        "fixture": fixture,
        "fixture_tree_sha256": digest(
            json.dumps(fixture, sort_keys=True, separators=(",", ":")).encode()
        ),
        "evaluator": {
            name: digest(canonical(root / name))
            for name in ("acceptance.py", "freeze.py", "rubric.json")
        },
        "task_prompt_sha256": digest((root / "prompt.txt").read_text().strip().encode()),
    }


def verify(root=ROOT):
    root = Path(root)
    expected = json.loads((root / "manifest.json").read_text())
    if fingerprint(root) != expected:
        raise ValueError("Frozen repair fixture, evaluator, prompt or rubric changed")
    return expected


def input_archive(root=ROOT):
    verify(root)
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted((Path(root) / "fixture").iterdir()):
            if not path.is_file():
                continue
            info = zipfile.ZipInfo(path.name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, canonical(path))
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    if args.create:
        destination = ROOT / "manifest.json"
        with destination.open("x", encoding="utf-8") as output:
            output.write(json.dumps(fingerprint(), indent=2) + "\n")
    result = verify()
    if args.archive:
        args.archive.write_bytes(input_archive())
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
