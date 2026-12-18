"""Exactly FH then SDK, using the existing isolated guest and export machinery."""

import argparse
import importlib
import json
import subprocess
import sys
import tarfile
import time
from pathlib import Path

from evals.controller_transport import retrying_arm
from evals.invoice_reconciliation.freeze import verify as invoice_v1
from evals.invoice_reconciliation_v2.freeze import verify as invoice_v2
from evals.invoice_reconciliation_v3.evaluate import verify_bundle
from evals.invoice_reconciliation_v3.freeze import ROOT as KIT
from evals.invoice_runner import controller as base

BASELINE = "58acb0820c6ea18fac4d3526479741decf136f26"
PROTECTED = (
    "evals/complex_repair",
    "evals/invoice_reconciliation",
    "evals/invoice_reconciliation_v2",
    "evals/invoice_v2_runner",
    "evals/invoice_runner",
    "evals/invoice_results/run-20261217T1604Z",
    "evals/invoice_results/run-v2-smoke-20261218T0743Z",
    "harnesses/copilot_sdk_agent",
    "docs/changes/10-invoice-reconciliation-benchmark.md",
    "docs/changes/11-invoice-reconciliation-v2-smoke.md",
)


def preserved(manifest_sha=None):
    if base.git("branch", "--show-current") != "agent-boundary":
        raise base.HardRequirementError("agent-boundary development branch required")
    if base.git("rev-parse", "main") != "81ddbcb2801a6d0fecb20eeff8879b1f631e5438":
        raise base.HardRequirementError("Main changed")
    subprocess.run(["git", "diff", "--exit-code", BASELINE, "--", *PROTECTED], check=True)
    invoice_v1()
    invoice_v2()
    base.release_v1()
    base.release_v2()
    if manifest_sha:
        verify_bundle(KIT, manifest_sha)


def runtime_at(helpers, output):
    sys.path.insert(0, str(helpers.resolve()))
    runtime = importlib.import_module("run_experiment")
    foundry = importlib.import_module("foundry")
    runtime.ROOT = foundry.ROOT = output
    runtime.c.OUT = output
    runtime.c.r.net.Arm = retrying_arm(runtime.c.r.net.Arm)
    return runtime


def bundle_at(output):
    manifest = json.loads((KIT / "manifest.json").read_text())
    bundle = output / "frozen-evaluator.tar.gz"
    with tarfile.open(bundle, "w:gz") as archive:
        for name in ("manifest.json", *manifest["files"]):
            archive.add(KIT / name, arcname="invoice-evaluator/" + name, recursive=False)
    return bundle


def main(args):
    preserved()
    rubric = json.loads((KIT / "rubric.json").read_text())
    if (
        rubric["version"] != "3"
        or rubric["order"] != ["FH", "SDK"]
        or rubric["attempts_per_harness"] != 1
        or rubric["timeout_seconds"] != 600
    ):
        raise base.HardRequirementError("Only the frozen two-attempt v3 smoke design is permitted")
    manifest_sha = base.digest((KIT / "manifest.json").read_bytes())
    anchor = base.git(
        "log",
        "--diff-filter=A",
        "-1",
        "--format=%H",
        "--",
        "evals/invoice_reconciliation_v3/manifest.json",
    )
    if not anchor:
        raise base.HardRequirementError("Commit the v3 freeze before model attempts")
    committed = subprocess.check_output(
        ["git", "show", anchor + ":evals/invoice_reconciliation_v3/manifest.json"]
    )
    if base.digest(committed) != manifest_sha:
        raise base.HardRequirementError("Manifest differs from the original committed v3 freeze")
    preserved(manifest_sha)
    proof = json.loads(args.readiness_evidence.read_text())
    package = json.loads((args.package / "sdk-package-manifest.json").read_text())
    guard = proof["guard"]
    if (
        proof["package"] != package
        or proof["model_prompts_sent"] != 0
        or guard["agent_uid"] != 65534
        or not guard["no_new_privs"]
        or guard["exit_code"] != 0
        or guard["timed_out"]
        or guard["before"] != guard["after"]
        or not guard["processes_sealed"]
    ):
        raise base.HardRequirementError("Existing unprivileged SDK readiness/package mismatch")
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    runtime = runtime_at(args.helpers, args.output)
    model = base.routing(runtime, args.output / "routing-before")
    previous = json.loads(
        (Path("evals/invoice_results/run-20261217T1604Z") / "preflight.json").read_text()
    )
    if model != previous["model"]:
        raise base.HardRequirementError("Model deployment/settings differ from Task 2 v1")
    runtime.c.verify_network("invoice-v3-preflight")
    base.save(args.output / "pricing.json", json.loads(args.pricing.read_text()))
    base.save(
        args.output / "preflight.json",
        {
            "recorded_at": base.utc(),
            "head": base.git("rev-parse", "HEAD"),
            "main": base.git("rev-parse", "main"),
            "frozen_commit": anchor,
            "manifest_sha256": manifest_sha,
            "model": model,
            "order": rubric["order"],
            "timeout_seconds": 600,
            "prompt_sha256": base.digest((KIT / "task_prompt.txt").read_bytes()),
            "revision": (
                "Task 2 v3 created after observing v2 smoke; no historical attempts rescored"
            ),
        },
    )
    bundle = bundle_at(args.output)
    # Reuse the unchanged v1 supervisor/export functions with only the task root replaced.
    base.KIT = KIT
    rows = []
    try:
        for position, configuration in enumerate(("FH", "SDK"), 1):
            preserved(manifest_sha)
            label = configuration + "1"
            row = {
                "position": position,
                "configuration": configuration,
                "label": label,
                "start_utc": base.utc(),
                "status": "RUNNING",
            }
            rows.append(row)
            base.save(args.output / "attempts.json", rows)
            print("START", position, label, row["start_utc"], flush=True)
            started = time.perf_counter()
            try:
                agent, export = base.attempt(runtime, args, configuration, label, 600)
                row.update(agent)
                row["metrics"]["reference_cost_usd"] = base.reference_cost(
                    row["metrics"], json.loads(args.pricing.read_text())
                )
                acceptance, timing = base.evaluate(
                    runtime, args, label, export, bundle, manifest_sha
                )
                row.update(
                    acceptance=acceptance, evaluator_timings=timing, status=acceptance["outcome"]
                )
                if acceptance["groups"]["source_integrity"]["status"] != "PASS":
                    raise base.HardRequirementError("Source protection failed; stop")
                receipt = agent["receipt"]
                http = agent["metrics"]["http_receipts"]
                if (
                    not acceptance["verified_success"]
                    and receipt["exit_code"] != 0
                    and not receipt["timed_out"]
                    and http
                    and http[-1].get("status") in (429, 500, 502, 503, 504)
                ):
                    row["status"] = "INFRA"
                    row["infra_reason"] = (
                        "Observed model service error and unsuccessful harness exit"
                    )
            except base.HardRequirementError:
                raise
            except Exception as error:
                row.update(status="INFRA", error_type=type(error).__name__, infra_reason=str(error))
                partial = args.output / (label + "-agent.json")
                if partial.exists():
                    row.update(json.loads(partial.read_text()))
            finally:
                row["end_utc"] = base.utc()
                row["total_wall_seconds"] = time.perf_counter() - started
                base.save(args.output / "attempts.json", rows)
                preserved(manifest_sha)
            print("END", label, row["status"], row["end_utc"], flush=True)
        base.save(args.output / "completed.json", {"attempts": 2, "completed_at": base.utc()})
    except Exception as error:
        base.save(
            args.output / "stop.json",
            {"at": base.utc(), "type": type(error).__name__, "error": str(error)},
        )
        raise
    finally:
        runtime.c.OUT = args.output
        runtime.c.verify_network("invoice-v3-after")
        after = base.routing(runtime, args.output / "routing-after")
        base.save(
            args.output / "routing-comparison.json",
            {"before": model, "after": after, "unchanged": model == after},
        )
        preserved(manifest_sha)
        if model != after:
            raise base.HardRequirementError("Deployment/model limits changed externally")
        print("FINAL", [(r["label"], r["status"]) for r in rows], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("helpers", "output", "package", "pricing", "readiness-evidence"):
        parser.add_argument("--" + name, type=Path, required=True)
    main(parser.parse_args())
