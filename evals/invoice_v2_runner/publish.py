"""Publish only the two new v2 attempts, using the established evidence whitelist."""

import argparse
import contextlib
import io
import json
from pathlib import Path

from evals.invoice_runner import publish as original


def publish(source, output):
    rows = json.loads((source / "attempts.json").read_text())
    if [r["configuration"] for r in rows] != ["FH", "SDK"]:
        raise RuntimeError("Only the two original v2 smoke attempts may be published")
    with contextlib.redirect_stdout(io.StringIO()):
        original.publish(source, output)
    summary = json.loads((output / "summary.json").read_text())
    for configuration in ("FH", "SDK"):
        summary[configuration]["scheduled"] = 1
    original.save(output / "summary.json", summary)
    original.save(
        output / "version.json",
        {
            "task_version": "2",
            "attempts": 2,
            "original_v1_attempts_rescored": False,
            "revision_disclosure": "Created after observing Task 2 v1 outcomes in report 10.",
        },
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    publish(args.source, args.output)
