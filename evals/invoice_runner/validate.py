"""Run pre-freeze evaluator validation in a fresh controller-owned guest."""

import argparse
import importlib
import json
import sys
import tarfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--helpers", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(args.helpers.resolve()))
    runtime = importlib.import_module("run_experiment")
    foundry = importlib.import_module("foundry")
    runtime.ROOT = foundry.ROOT = args.output.resolve()
    kit = Path("evals") / "invoice_reconciliation"
    bundle = args.output / "validation-bundle.tar.gz"
    with tarfile.open(bundle, "w:gz") as archive:
        for path in sorted(kit.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                archive.add(path, arcname="invoice-validation/" + path.relative_to(kit).as_posix())
    with runtime.guest("invoice-evaluator-validation") as (execute, timing, _):
        runtime.upload(execute, bundle, "invoice-validation")
        result = execute(
            "import subprocess,json,os\n"
            "p=subprocess.run(['/opt/agent-boundary/python/bin/python3.13','-I','-S',"
            "'/opt/agent-boundary/invoice-validation/validate.py'],"
            "cwd='/opt/agent-boundary/invoice-validation',"
            "env={'PATH':'/opt/agent-boundary/python/bin:/usr/bin:/bin','HOME':'/tmp'},"
            "capture_output=True,text=True,timeout=120)\n"
            "print(json.dumps({'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr}))"
        )
        (args.output / "validation-command.json").write_text(json.dumps(result, indent=2))
        if result["exit_code"] != 0:
            raise RuntimeError(result)
        validation = json.loads(result["stdout"])
        if not validation["all_passed"] or not validation["isolated_sandbox_verified"]:
            raise RuntimeError(validation)
        validation["guest_timing"] = timing
        print(
            json.dumps(
                {
                    "case_count": validation["case_count"],
                    "all_passed": True,
                    "isolated_sandbox_verified": True,
                }
            )
        )
        (kit / "validation-results.json").write_text(
            json.dumps(validation, indent=2, sort_keys=True) + "\n", newline="\n"
        )


if __name__ == "__main__":
    main()
