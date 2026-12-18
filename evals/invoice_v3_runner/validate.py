"""No-model reference/mutation validation in a separate controller-owned guest."""

import argparse
import json
import tarfile
from pathlib import Path

from evals.invoice_runner import controller as base

from .controller import KIT, preserved, runtime_at


def main(args):
    preserved()
    if (KIT / "manifest.json").exists():
        raise RuntimeError("Pre-freeze validation cannot replace an existing frozen receipt")
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    runtime = runtime_at(args.helpers, args.output)
    bundle = args.output / "validation-bundle.tar.gz"
    with tarfile.open(bundle, "w:gz") as archive:
        for path in KIT.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                archive.add(path, arcname="invoice-evaluator/" + path.relative_to(KIT).as_posix())
    with runtime.guest("invoice-v3-validation") as (execute, timing, _):
        runtime.upload(execute, bundle, "invoice-v3-validation")
        result = execute(
            "import subprocess,json\n"
            "p=subprocess.run(['/opt/agent-boundary/python/bin/python3.13','-I','-S',"
            "'/opt/agent-boundary/invoice-evaluator/validate.py'],"
            "cwd='/opt/agent-boundary/invoice-evaluator',"
            "env={'PATH':'/opt/agent-boundary/python/bin:/usr/bin:/bin','HOME':'/tmp'},"
            "capture_output=True,text=True,timeout=120)\n"
            "print(json.dumps({'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr}))"
        )
        base.save(args.output / "validation-command.json", result)
        if result["exit_code"] != 0:
            raise RuntimeError(result["stderr"])
        receipt = json.loads(result["stdout"])
        if not receipt["all_passed"] or not receipt["isolated_sandbox_verified"]:
            raise RuntimeError("Independent isolated validation failed")
        base.save(args.output / "validation-results.json", receipt)
        base.save(args.output / "timing.json", timing)
    (KIT / "validation-results.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", newline="\n"
    )
    preserved()
    print(
        json.dumps({"all_passed": True, "cases": receipt["case_count"], "model_prompts_sent": 0}),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--helpers", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
