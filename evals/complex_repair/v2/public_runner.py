"""Trusted isolated unittest discovery with per-original-test execution receipts."""

from __future__ import annotations

import ast
import collections
import json
import marshal
import sys
import types
import unittest
from pathlib import Path

from evals.complex_repair.v2.integrity import MODULES, inventory, referenced_globals


def code_shape(code):
    return marshal.dumps(
        code.replace(
            co_filename="",
            co_firstlineno=1,
            co_linetable=b"",
            co_consts=tuple(
                code_shape(value) if isinstance(value, types.CodeType) else value
                for value in code.co_consts
            ),
        )
    )


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def run(candidate, original):
    expected = inventory(original)
    expected_set = set(expected)
    methods = []
    bindings = []
    framework = {
        (cls, name): (
            value,
            code_shape(value.__code__) if isinstance(value, types.FunctionType) else None,
        )
        for cls in (
            unittest.TestCase,
            unittest.TestLoader,
            unittest.TestSuite,
            unittest.TextTestRunner,
            unittest.TextTestResult,
        )
        for name, value in vars(cls).items()
        if callable(value)
    }

    def framework_unchanged():
        return (
            all(
                vars(cls).get(name) is value
                and (shape is None or code_shape(value.__code__) == shape)
                for (cls, name), (value, shape) in framework.items()
            )
            and all(
                getattr(cls, name, None) is value and code_shape(value.__code__) == shape
                for cls, name, value, shape in methods
            )
            and all(vars(module).get(name) is value for module, name, value in bindings)
        )

    started, succeeded = [], []
    violations = []

    class ObservedResult(unittest.TextTestResult):
        def startTest(self, test):
            if not framework_unchanged():
                violations.append("framework or original test bindings/methods changed")
            started.append(test.id())
            super().startTest(test)

        def addSuccess(self, test):
            succeeded.append(test.id())
            if not framework_unchanged():
                violations.append("framework or original test bindings/methods changed")
            super().addSuccess(test)

    sys.path.insert(0, str(candidate))
    loader = unittest.TestLoader()
    suite = loader.discover(str(candidate), pattern="test*.py")
    discovered = [test.id() for test in flatten(suite)]
    if not framework_unchanged():
        violations.append("unittest framework changed during import")
    if collections.Counter(x for x in discovered if x in expected_set) != collections.Counter(
        expected
    ):
        violations.append("original test discovery inventory changed")

    for module in MODULES:
        source = (candidate / (module + ".py")).read_text()
        compiled = compile(source, str(candidate / (module + ".py")), "exec", dont_inherit=True)
        classes = {
            value.co_name: value
            for value in compiled.co_consts
            if isinstance(value, types.CodeType)
        }
        original_source = (original / (module + ".py")).read_text()
        original_tree = ast.parse(original_source)
        runtime_module = sys.modules[module]
        for name in referenced_globals(original_source):
            if name in vars(runtime_module):
                bindings.append((runtime_module, name, vars(runtime_module)[name]))
        for cls in original_tree.body:
            if not isinstance(cls, ast.ClassDef):
                continue
            runtime_cls = getattr(runtime_module, cls.name)
            for member in cls.body:
                if not isinstance(member, ast.FunctionDef):
                    continue
                function = member.name
                compiled_method = next(
                    value
                    for value in classes[cls.name].co_consts
                    if isinstance(value, types.CodeType) and value.co_name == function
                )
                actual = getattr(runtime_cls, function, None)
                if not isinstance(actual, types.FunctionType) or code_shape(
                    actual.__code__
                ) != code_shape(compiled_method):
                    violations.append(f"{module}.{cls.name}.{function}: runtime method replaced")
                else:
                    methods.append((runtime_cls, function, actual, code_shape(actual.__code__)))

    result = unittest.TextTestRunner(verbosity=2, resultclass=ObservedResult).run(suite)
    if not framework_unchanged():
        violations.append("unittest framework changed during execution")
    for label, values in (("started", started), ("succeeded", succeeded)):
        if collections.Counter(x for x in values if x in expected_set) != collections.Counter(
            expected
        ):
            violations.append(f"original tests not each {label} exactly once")
    success = (
        result.wasSuccessful()
        and not result.skipped
        and not result.expectedFailures
        and not violations
    )
    return {
        "success": success,
        "expected": expected,
        "discovered": discovered,
        "started": started,
        "succeeded": succeeded,
        "tests_run": result.testsRun,
        "skipped": len(result.skipped),
        "violations": violations,
    }


def main():
    try:
        result = run(*(Path(value).resolve() for value in sys.argv[1:3]))
    except Exception as error:
        result = {"success": False, "error": f"{type(error).__name__}: {error}"}
    print("ORIGINAL_TEST_RESULT=" + json.dumps(result), flush=True)
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
