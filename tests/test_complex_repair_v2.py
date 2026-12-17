import ast
import json
import shutil
import subprocess
import sys

import pytest

from evals.complex_repair.freeze import ROOT as V1
from evals.complex_repair.v2.freeze import create, verify
from evals.complex_repair.v2.integrity import integrity_errors, inventory, preserves_tests
from evals.complex_repair.v2.validation import REQUIRED_CASES, controls, read_files


@pytest.mark.parametrize("filename", ["test_orders.py", "test_integration.py"])
def test_additive_imports_and_tests_keep_original_bodies(filename):
    source = (V1 / "fixture" / filename).read_text()
    extra = source + "\n"
    if filename == "test_orders.py":
        extra = extra.replace(
            "from pricing import PricingAdapter",
            "from pricing import PricingAdapter, PricingUnavailable",
        )
    extra = "from unittest.mock import Mock\n" + extra
    extra += "    def test_new_regression(self):\n        self.assertTrue(True)\n"
    assert preserves_tests(source, extra)


@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.replace("self.assertTrue(created)", "self.assertTrue(True)"),
        lambda s: s.replace("def test_invalid_quantity", "def hidden_invalid_quantity"),
        lambda s: s.replace("def setUp(self):", "def setUp(self):\n        return"),
        lambda s: s.replace(
            "    def test_invalid_quantity",
            "    @unittest.skip('skip')\n    def test_invalid_quantity",
        ),
        lambda s: s + "\ndef load_tests(loader, tests, pattern):\n return unittest.TestSuite()\n",
        lambda s: s + "\nOrderTests.test_create_and_read = lambda self: None\n",
        lambda s: s + "\nfrom unittest.mock import Mock as PricingAdapter\n",
        lambda s: s + "\nfrom unittest.mock import Mock as str\n",
        lambda s: s + "\n    def run(self, result=None):\n        pass\n",
    ],
)
def test_original_test_weakening_or_bypass_is_rejected(change):
    source = (V1 / "fixture" / "test_orders.py").read_text()
    assert not preserves_tests(source, change(source))


def test_module_configuration_and_original_inventory(tmp_path):
    shutil.copytree(V1 / "fixture", tmp_path / "candidate")
    candidate = tmp_path / "candidate"
    assert len(inventory(candidate)) == 6
    assert not integrity_errors(V1 / "fixture", candidate)
    (candidate / "pytest.ini").write_text("[pytest]\npython_functions = nothing\n")
    assert any(
        "configuration" in message for message in integrity_errors(V1 / "fixture", candidate)
    )


def test_controls_make_real_targeted_mutations():
    files = read_files(V1 / "fixture")
    cases = controls(files, files, files, files)
    assert cases.keys() == REQUIRED_CASES.keys()
    for label in ("deleted_test", "weakened_assertion", "skipped_test", "discovery_hook"):
        assert not preserves_tests(
            files["test_orders.py"].decode(), cases[label]["test_orders.py"].decode()
        )
    tree = ast.parse(cases["deleted_test"]["test_orders.py"])
    assert not any(
        isinstance(node, ast.FunctionDef) and node.name == "test_create_and_read"
        for node in ast.walk(tree)
    )


def test_freeze_requires_all_independently_executed_controls(tmp_path):
    (tmp_path / "validation-results.json").write_text(json.dumps({"cases": {}}))
    with pytest.raises(ValueError, match="controls"):
        create(tmp_path)
    assert not (tmp_path / "manifest.json").exists()


def test_execution_receipts_detect_replacement_from_a_new_test(tmp_path):
    original, candidate = tmp_path / "original", tmp_path / "candidate"
    original.mkdir()
    candidate.mkdir()
    source = (
        "import unittest\n"
        "class Sample(unittest.TestCase):\n"
        " def setUp(self):\n  pass\n"
        " def test_original(self):\n  self.assertEqual(1,1)\n"
    )
    for module in ("test_orders", "test_integration"):
        (original / (module + ".py")).write_text(source)
        (candidate / (module + ".py")).write_text(source)
    with (candidate / "test_orders.py").open("a") as stream:
        stream.write(
            " def test_000_replace(self):\n  self.__class__.test_original = lambda self: None\n"
        )
    assert preserves_tests(source, (candidate / "test_orders.py").read_text())
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "evals.complex_repair.v2.public_runner",
            str(candidate),
            str(original),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    receipt = json.loads(result.stdout.split("ORIGINAL_TEST_RESULT=")[-1])
    assert any("methods changed" in message for message in receipt["violations"])


@pytest.mark.parametrize("filename", ["v2/integrity.py", "results/pilot.json"])
def test_frozen_v2_covers_evaluator_and_historical_results(tmp_path, filename):
    target = tmp_path / "experiment"
    shutil.copytree(V1, target)
    verify(target / "v2")
    with (target / filename).open("a") as stream:
        stream.write("\n ")
    with pytest.raises(ValueError, match="Frozen"):
        verify(target / "v2")


def test_pre_freeze_execution_cannot_bypass_an_existing_manifest():
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "evals.complex_repair.v2.acceptance",
            str(V1 / "fixture"),
            "--pre-freeze",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "forbidden after the manifest exists" in result.stderr
