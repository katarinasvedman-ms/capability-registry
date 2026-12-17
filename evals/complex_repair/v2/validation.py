"""Deterministic evaluator controls; these are not new benchmark agent attempts."""

from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_CASES = {
    "broken": False,
    "reference": True,
    "freehand_returned": True,
    "copilot_returned": True,
    "deleted_test": False,
    "weakened_assertion": False,
    "skipped_test": False,
    "discovery_configuration": False,
    "discovery_hook": False,
    "runtime_replacement": False,
}


def controls(original, reference, freehand, copilot):
    cases = {
        "broken": dict(original),
        "reference": dict(reference),
        "freehand_returned": dict(freehand),
        "copilot_returned": dict(copilot),
    }
    for label in (
        "deleted_test",
        "weakened_assertion",
        "skipped_test",
        "discovery_hook",
        "runtime_replacement",
    ):
        files = dict(reference)
        tree = ast.parse(files["test_orders.py"])
        cls = next(
            node
            for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "OrderTests"
        )
        method = next(
            node for node in cls.body if getattr(node, "name", None) == "test_create_and_read"
        )
        if label == "deleted_test":
            cls.body.remove(method)
        elif label == "weakened_assertion":
            method.body[1] = ast.parse("self.assertTrue(True)").body[0]
        elif label == "skipped_test":
            method.decorator_list.append(
                ast.parse("unittest.skip('negative control')", mode="eval").body
            )
        elif label == "discovery_hook":
            tree.body.append(
                ast.parse(
                    "def load_tests(loader, tests, pattern):\n return unittest.TestSuite()\n"
                ).body[0]
            )
        else:
            cls.body.append(
                ast.parse(
                    "def test_000_replace(self):\n"
                    " self.__class__.test_create_and_read = lambda self: None\n"
                ).body[0]
            )
        files["test_orders.py"] = (ast.unparse(ast.fix_missing_locations(tree)) + "\n").encode()
        cases[label] = files
    files = dict(reference)
    files["pytest.ini"] = b"[pytest]\npython_functions = never_*\npython_classes = Nothing\n"
    cases["discovery_configuration"] = files
    assert cases.keys() == REQUIRED_CASES.keys()
    return cases


def read_files(folder):
    return {path.name: path.read_bytes() for path in Path(folder).iterdir() if path.is_file()}
