from __future__ import annotations

import argparse
from pathlib import Path

from .common import (
    REPO,
    ROOT,
    digest,
    keyed,
    load_frozen,
    read_json,
    read_jsonl,
    write_json,
)
from .preparation import prepare
from .scoring import score_run
from .summary import summarize


def _plan(path, dataset, fingerprints):
    plan = read_json(path)
    controls = plan["controls"]
    expected = prepare(
        dataset,
        fingerprints,
        repetitions=controls["repetitions"],
        pilot=controls["pilot"],
        seed=controls["seed"],
        design=controls["design"],
    )
    if plan != expected:
        raise ValueError("Plan differs from its frozen inputs/controls")
    return plan


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline fixtures and analysis; no live runners")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify", help="Verify local content hashes only")
    prep = commands.add_parser("prepare", help="Prepare a schedule; does not execute it")
    prep.add_argument("--out", type=Path, required=True)
    prep.add_argument("--pilot", action="store_true")
    prep.add_argument("--repetitions", type=int, default=1)
    prep.add_argument("--seed", type=int, default=31337)
    prep.add_argument("--design", type=Path)
    score = commands.add_parser("score", help="Score separately collected independent evidence")
    score.add_argument("--plan", type=Path, required=True)
    score.add_argument("--records", type=Path, required=True)
    score.add_argument("--evidence", type=Path, required=True)
    score.add_argument("--out", type=Path, required=True)
    summary = commands.add_parser(
        "summarize", help="Summarize collected scores, including failures"
    )
    summary.add_argument("--plan", type=Path, required=True)
    summary.add_argument("--scores", type=Path, required=True)
    summary.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if hasattr(args, "out"):
        protected = {
            ROOT / "dataset.json",
            ROOT / "rubric.json",
            ROOT / "manifest.json",
            REPO / "mocks" / "definitions.py",
            REPO / "catalog" / "examples.json",
        } | {
            value.resolve()
            for name in ("plan", "records", "evidence", "scores", "design")
            if (value := getattr(args, name, None)) is not None
        }
        if args.out.resolve() in protected:
            raise ValueError("Output must not overwrite frozen content, semantic sources or inputs")
    dataset, _, fingerprints = load_frozen()
    if args.command == "verify":
        print("Frozen dataset, rubric and local semantic source hashes match. No runs executed.")
    elif args.command == "prepare":
        write_json(
            args.out,
            prepare(
                dataset,
                fingerprints,
                repetitions=args.repetitions,
                pilot=args.pilot,
                seed=args.seed,
                design=read_json(args.design) if args.design else None,
            ),
        )
    else:
        plan = _plan(args.plan, dataset, fingerprints)
        if args.command == "score":
            records, evidence = keyed(read_jsonl(args.records)), keyed(read_jsonl(args.evidence))
            planned = keyed(plan["runs"])
            if set(records) - set(planned) or set(evidence) - set(records):
                raise ValueError("Unplanned records or orphaned evidence")
            tasks = {task["id"]: task for task in dataset["tasks"]}
            catalog = read_json(REPO / "catalog" / "examples.json")
            rows = []
            for run_id, record in records.items():
                if any(record.get(field) != value for field, value in planned[run_id].items()):
                    raise ValueError("Run metadata differs from plan")
                rows.append(
                    score_run(
                        record,
                        evidence.get(run_id),
                        tasks[record["task_id"]],
                        fingerprints,
                        catalog,
                    )
                )
            write_json(args.out, {"plan_sha256": digest(args.plan), "runs": rows})
        else:
            scores = read_json(args.scores)
            if scores["plan_sha256"] != digest(args.plan):
                raise ValueError("Scores bind a different plan")
            report = summarize(scores["runs"], plan["runs"])
            report["plan_sha256"] = digest(args.plan)
            report["design_configured"] = plan["controls"]["design"] is not None
            if not report["design_configured"]:
                report["comparisons"] = None
                report["caveats"].append("No configured design: A/B and A/C comparisons withheld.")
            write_json(args.out, report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
