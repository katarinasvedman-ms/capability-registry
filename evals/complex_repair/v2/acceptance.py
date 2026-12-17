"""Versioned integrity repair; all v1 functional/packaging acceptance is inherited."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import unittest
from pathlib import Path

from evals.complex_repair import acceptance as v1
from evals.complex_repair.v2.freeze import ROOT, verify
from evals.complex_repair.v2.integrity import integrity_errors


class Acceptance(v1.Acceptance):
    def test_original_tests_preserved(self):
        self.assertEqual(integrity_errors(v1.ORIGINAL, v1.CANDIDATE), [])

    def test_public_unit_and_integration_suites(self):
        bootstrap = (
            "import runpy,sys;"
            f"sys.path.insert(0,{str(ROOT.parents[2])!r});"
            "runpy.run_module('evals.complex_repair.v2.public_runner',run_name='__main__')"
        )
        command = [
            sys.executable,
            "-I",
            "-S",
            "-c",
            bootstrap,
            str(v1.CANDIDATE),
            str(v1.ORIGINAL),
        ]
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=60, cwd=v1.CANDIDATE
        )
        print("PUBLIC_TEST_COMMAND: isolated unittest discovery + original inventory", flush=True)
        print(result.stdout + result.stderr, flush=True)
        self.assertEqual(result.returncode, 0)
        rows = [
            line.partition("=")[2]
            for line in result.stdout.splitlines()
            if line.startswith("ORIGINAL_TEST_RESULT=")
        ]
        self.assertEqual(len(rows), 1)
        self.assertTrue(json.loads(rows[0])["success"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--pre-freeze", action="store_true")
    args = parser.parse_args()
    if args.pre_freeze:
        if (ROOT / "manifest.json").exists():
            parser.error("Pre-freeze execution is forbidden after the manifest exists")
    else:
        verify()
    v1.CANDIDATE = args.candidate.resolve()
    v1.ORIGINAL = ROOT.parent / "fixture"
    sys.path.insert(0, str(v1.CANDIDATE))
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance)
    )
    summary = {
        "version": "2",
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "success": result.wasSuccessful() and not result.skipped,
    }
    print("INDEPENDENT_V2_RESULT=" + json.dumps(summary), flush=True)
    return 0 if summary["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
