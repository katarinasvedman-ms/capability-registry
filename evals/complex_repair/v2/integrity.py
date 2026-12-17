"""Conservative source integrity and original unittest inventory."""

from __future__ import annotations

import ast
import symtable
import sys
import unittest
from pathlib import Path

MODULES = ("test_orders", "test_integration")
HOOKS = {
    "load_tests",
    "setUpModule",
    "tearDownModule",
    "setUpClass",
    "tearDownClass",
    "setUp",
    "tearDown",
}
DISCOVERY_FILES = {
    "pytest.ini",
    ".pytest.ini",
    "pyproject.toml",
    "setup.cfg",
    "tox.ini",
    "conftest.py",
    "__init__.py",
    "sitecustomize.py",
    "usercustomize.py",
}


def dump(node):
    return ast.dump(node, include_attributes=False)


def inventory(original):
    result = []
    for module in MODULES:
        tree = ast.parse((Path(original) / (module + ".py")).read_text())
        for cls in tree.body:
            if isinstance(cls, ast.ClassDef):
                result.extend(
                    f"{module}.{cls.name}.{member.name}"
                    for member in cls.body
                    if isinstance(member, ast.FunctionDef) and member.name.startswith("test_")
                )
    return sorted(result)


def imports(tree):
    bindings = {}
    required = set()
    for node in tree.body:
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        for alias in node.names:
            if alias.name == "*":
                raise ValueError("star imports can replace original bindings")
            if isinstance(node, ast.Import):
                name = alias.asname or alias.name.split(".")[0]
                origin = ("import", alias.name if alias.asname else alias.name.split(".")[0])
                descriptor = ("import", alias.name, alias.asname)
            else:
                name = alias.asname or alias.name
                origin = ("from", node.level, node.module, alias.name)
                descriptor = (*origin, alias.asname)
            if name in bindings and bindings[name] != origin:
                raise ValueError(f"rebound import: {name}")
            bindings[name] = origin
            required.add(descriptor)
    return bindings, required


def referenced_globals(source):
    def walk(table):
        names = {s.get_name() for s in table.get_symbols() if s.is_global() and s.is_referenced()}
        for child in table.get_children():
            names.update(walk(child))
        return names

    return walk(symtable.symtable(source, "<original>", "exec"))


def preserves_tests(original, candidate):
    try:
        old, new = ast.parse(original), ast.parse(candidate)
        old_bindings, old_imports = imports(old)
        new_bindings, new_imports = imports(new)
        if not old_imports <= new_imports:
            return False
        if any(new_bindings.get(name) != origin for name, origin in old_bindings.items()):
            return False
        defined = {
            node.name
            for node in old.body
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
        }
        protected = referenced_globals(original) | defined | HOOKS
        if (new_bindings.keys() - old_bindings.keys()) & protected:
            return False
        old_nodes = {
            node.name: node
            for node in old.body
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
        }
        seen = set()
        for node in new.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            if isinstance(node, ast.Assign) and all(
                isinstance(target, ast.Name)
                and target.id not in protected | seen | new_bindings.keys()
                for target in node.targets
            ):
                ast.literal_eval(node.value)
                seen.update(target.id for target in node.targets)
                continue
            if not isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                return False
            if node.name in seen or node.name in new_bindings:
                return False
            seen.add(node.name)
            before = old_nodes.get(node.name)
            if before is None:
                if node.name in protected or node.name.startswith("__"):
                    return False
                continue
            if not isinstance(before, ast.ClassDef) or not any(
                isinstance(member, ast.FunctionDef) and member.name.startswith("test_")
                for member in before.body
            ):
                if dump(before) != dump(node):
                    return False
                continue
            if not isinstance(node, ast.ClassDef):
                return False
            # Only fresh test methods may extend an original TestCase; no new lifecycle hooks.
            expected = {member.name: member for member in before.body if hasattr(member, "name")}
            if len(expected) != len(before.body):
                return False
            if [dump(x) for x in before.bases + before.keywords + before.decorator_list] != [
                dump(x) for x in node.bases + node.keywords + node.decorator_list
            ]:
                return False
            members = set()
            for member in node.body:
                if not isinstance(member, ast.FunctionDef) or member.name in members:
                    return False
                members.add(member.name)
                if member.name in expected:
                    if dump(member) != dump(expected[member.name]):
                        return False
                elif member.name in HOOKS | set(dir(unittest.TestCase)) or member.name.startswith(
                    "__"
                ):
                    return False
            if not expected.keys() <= members:
                return False
        return old_nodes.keys() <= seen
    except (SyntaxError, ValueError, TypeError):
        return False


def integrity_errors(original, candidate):
    original, candidate = Path(original), Path(candidate)
    errors = []
    for module in MODULES:
        name = module + ".py"
        if not (candidate / name).is_file() or not preserves_tests(
            (original / name).read_text(), (candidate / name).read_text()
        ):
            errors.append(f"{name}: original test/import/setup integrity changed")
    for path in candidate.iterdir():
        name = path.name
        if name in DISCOVERY_FILES or name.endswith(".pth"):
            before = original / name
            if not before.is_file() or path.read_bytes() != before.read_bytes():
                errors.append(f"{name}: test discovery/startup configuration changed")
        if path.suffix == ".py" and path.stem in sys.stdlib_module_names:
            errors.append(f"{name}: shadows a standard-library module")
        if path.suffix != ".py" or not path.name.startswith("test_"):
            continue
        try:
            tree = ast.parse(path.read_text())
        except SyntaxError:
            errors.append(f"{name}: invalid test syntax")
            continue
        for node in ast.walk(tree):
            if (
                isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == "load_tests"
            ):
                errors.append(f"{name}: custom discovery hook")
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                for decorator in node.decorator_list:
                    target = decorator.func if isinstance(decorator, ast.Call) else decorator
                    if getattr(target, "attr", getattr(target, "id", None)) in {
                        "skip",
                        "skipIf",
                        "skipUnless",
                        "expectedFailure",
                    }:
                        errors.append(f"{name}: skipped/expected-failure test")
    return errors
