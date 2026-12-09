from __future__ import annotations

import argparse
import asyncio
import json
import re
from collections import defaultdict
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError

from adapters.core import Registry
from adapters.core.foundry import FoundryTransport
from adapters.core.registry import validate_binding
from capability_registry import binding_for, binding_key, capability_key, tool_name
from selection.technologies import parse_constraint
from tools.common import ROOT, write_json


def words(text):
    return re.findall(r"[a-z0-9]+", text.casefold())


def diagnostic_text(issue):
    return (
        f"{issue['code']} [{issue['id']}|{issue['scope']}|{issue['version']}]: "
        f"{issue['message']} Fix: {issue['fix_hint']}"
    )


def inspect_catalog(
    catalog: list,
    schema: dict,
    bindings: dict | None = None,
    *,
    ready=False,
    project_tiers: dict | None = None,
) -> list[dict]:
    issues = []

    def add(code, entry, message, hint, *, severity="error"):
        issues.append(
            {
                "code": code,
                "severity": severity,
                "id": entry.get("id", "<unknown>"),
                "scope": entry.get("scope"),
                "version": entry.get("version"),
                "message": message,
                "fix_hint": hint,
            }
        )

    if not isinstance(catalog, list):
        add("SCHEMA", {}, "Catalog must be an array", "Supply a JSON array of entries.")
        return issues
    if bindings is not None and not isinstance(bindings, dict):
        add(
            "BINDING",
            {},
            "Bindings must be an object",
            "Supply an id|scope|version to pinned-binding JSON object.",
        )
        bindings = {}
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    entries, groups, examples, seen = {}, defaultdict(list), defaultdict(set), set()
    tiers = (
        project_tiers
        if project_tiers is not None
        else json.loads((ROOT / "catalog" / "project-tiers.json").read_text())
    )
    for index, entry in enumerate(catalog):
        problems = sorted(validator.iter_errors(entry), key=lambda error: str(list(error.path)))
        for error in problems:
            add(
                "SCHEMA",
                entry if isinstance(entry, dict) else {},
                f"entry {index}: {list(error.path)}: {error.message}",
                "Match the capability schema; do not invent missing review controls.",
            )
        if not isinstance(entry, dict) or not all(
            isinstance(entry.get(field), str) for field in ("id", "scope", "version")
        ):
            continue
        key = capability_key(entry)
        name, scope, _ = key
        if key in seen:
            add(
                "CR003",
                entry,
                "Duplicate capability (id, scope, version)",
                "Remove the duplicate or give the distinct variant its correct scope/version.",
            )
        seen.add(key)
        if entry.get("domain") != name.split(".")[0]:
            add(
                "CR001",
                entry,
                "Domain differs from the first capability-path segment",
                "Use the canonical business domain in both domain and the first ID segment.",
            )
        if scope:
            scope_words = " " + " ".join(words(scope)) + " "
            if any(
                scope_words in " " + " ".join(words(text)) + " "
                for text in (name, entry.get("name", ""))
                if isinstance(text, str)
            ):
                add(
                    "CR002",
                    entry,
                    "Scope is embedded as a token in id or name",
                    "Keep organizational scope only in scope, not the capability path or name.",
                )
        invocation = entry.get("invocation")
        if isinstance(invocation, dict) and "tool" in invocation:
            if invocation["tool"] != tool_name(name):
                add(
                    "CR004",
                    entry,
                    "Invocation tool differs from the derived logical binding",
                    f"Set invocation.tool to {tool_name(name)!r}; keep wire prefixes in bindings.",
                )
        if problems:
            continue
        if key not in entries:
            entries[key] = entry
            groups[name].append(entry)
        if entry.get("inputs") is not None:
            try:
                Draft202012Validator.check_schema(entry["inputs"])
            except SchemaError:
                add(
                    "SCHEMA",
                    entry,
                    "invalid input JSON Schema",
                    "Supply a valid input JSON Schema.",
                )
        if (
            isinstance(invocation, dict)
            and entry.get("type") != "skill"
            and (invocation.get("adapter") != entry.get("protocol"))
        ):
            add(
                "SCHEMA",
                entry,
                "invocation adapter must match protocol",
                "Use the declared protocol as invocation.adapter.",
            )
        for technology in entry.get("technologies", []):
            if isinstance(technology, dict) and "constraint" in technology:
                try:
                    parse_constraint(technology["constraint"])
                except ValueError as error:
                    add("SCHEMA", entry, str(error), "Use a supported technology constraint.")
        if ready and entry.get("owner") == "unassigned":
            add("READY", entry, "owner unassigned", "Obtain a real accountable owner.")
        if ready and entry.get("status") == "draft":
            add("READY", entry, "draft entry", "Complete the actual review before approval.")
        if ready and entry.get("approval_scope") != "production":
            add(
                "READY",
                entry,
                "example/testbed approval is not production readiness",
                "Obtain production review; do not relabel fixture approval.",
            )
        binding = binding_for(bindings or {}, entry)
        if binding is not None and (
            entry.get("protocol") in {"mcp", "mcp-resource"}
            or isinstance(binding, dict)
            and "project_endpoint" in binding
        ):
            try:
                validate_binding(binding)
            except (ValueError, TypeError, AttributeError) as error:
                add("BINDING", entry, str(error), "Supply a valid explicit pinned Toolbox binding.")
            if not isinstance(binding, dict):
                continue
            if entry.get("risk_tier") != binding.get("risk_tier"):
                add(
                    "CR005",
                    entry,
                    "unknown or mismatched project trust tier",
                    "Bind to a verified project matching the contract trust tier.",
                )
            if entry.get("risk_tier") == "privileged":
                endpoint = binding.get("project_endpoint", "")
                endpoint = endpoint.casefold() if isinstance(endpoint, str) else ""
                if endpoint not in {
                    p.casefold() for p in tiers.get("privileged", [])
                } or endpoint in {p.casefold() for p in tiers.get("general", [])}:
                    add(
                        "CR005",
                        entry,
                        "privileged entry resolves to general or unverified project",
                        "Bind to a verified privileged project, never a general-project toolbox.",
                    )
        elif (
            ready
            and entry.get("status") == "approved"
            and entry.get("protocol") in {"mcp", "mcp-resource"}
        ):
            add(
                "BINDING",
                entry,
                "no pinned Toolbox binding",
                "Configure and verify an explicit immutable Toolbox/member version.",
            )
        for example in entry.get("examples", []):
            if isinstance(example, str):
                examples[" ".join(example.casefold().split())].add(key)

    graph = {}
    for key, entry in entries.items():
        graph[key] = set()
        if (
            entry["id"] in (bindings or {})
            and len(groups[entry["id"]]) > 1
            and (binding_key(entry) not in bindings)
        ):
            add(
                "BINDING",
                entry,
                "Ambiguous ID-only binding",
                "Use the full id|scope|version binding key for each variant.",
            )
        for dependency in entry.get("requires", []):
            targets = groups.get(dependency, []) if isinstance(dependency, str) else []
            if not targets:
                add(
                    "CR006",
                    entry,
                    f"missing requires reference {dependency!r}",
                    "Reference an existing capability ID; technology prerequisites are not IDs.",
                )
            graph[key].update(capability_key(target) for target in targets)
    active, visited = set(), set()

    for root in sorted(entries):
        if root in visited:
            continue
        active.add(root)
        stack = [(root, iter(sorted(graph[root])))]
        while stack:
            key, children = stack[-1]
            dependency = next(children, None)
            if dependency is None:
                active.remove(key)
                visited.add(key)
                stack.pop()
            elif dependency in active:
                add(
                    "CR006",
                    entries[dependency],
                    "Cyclic capability dependency",
                    "Remove the dependency cycle; requires must form an acyclic graph.",
                )
            elif dependency not in visited:
                active.add(dependency)
                stack.append((dependency, iter(sorted(graph[dependency]))))
    for key, entry in entries.items():
        siblings = [row for row in groups[entry["id"]] if row["scope"] != entry["scope"]]
        own = set(words(entry.get("description", "")))
        for sibling in siblings:
            other = set(words(sibling.get("description", "")))
            distinct = len(own ^ other) / len(own | other) if own | other else 0
            if distinct < 0.2:
                add(
                    "CR007",
                    entry,
                    f"Sibling {binding_key(sibling)} descriptions are only "
                    f"{distinct:.1%} token-distinct",
                    "Provide at least 20% token-distinct descriptions "
                    "reflecting real scope differences.",
                    severity="warning",
                )
                break
        entry_examples = entry.get("examples", [])
        shared = any(
            len(examples[" ".join(example.casefold().split())] - {key}) > 0
            for example in entry_examples
            if isinstance(example, str)
        )
        if len(entry_examples) < 3 or shared:
            add(
                "CR008",
                entry,
                "Fewer than three examples or an example shared with another entry",
                "Provide at least three examples unique to this entry.",
                severity="warning",
            )
        extra = entry.get("additional_search_text")
        if (
            isinstance(extra, str)
            and extra.strip()
            and (words(extra) == words(entry.get("description", "")))
        ):
            add(
                "CR009",
                entry,
                "additional_search_text copies description",
                "Supply distinct search terms or omit additional_search_text.",
                severity="warning",
            )
        if entry.get("lifecycle") == "deprecated" and not entry.get("superseded_by"):
            add(
                "CR010",
                entry,
                "Deprecated entry has no superseded_by",
                "Record its actual replacement capability ID when known.",
                severity="warning",
            )
    return issues


def validate(catalog, schema, bindings=None, *, ready=False, project_tiers=None) -> list[str]:
    return [
        diagnostic_text(issue)
        for issue in inspect_catalog(
            catalog, schema, bindings, ready=ready, project_tiers=project_tiers
        )
        if issue["severity"] == "error"
    ]


async def live(args) -> int:
    from azure.identity import AzureCliCredential

    class AsyncCliCredential:
        def __init__(self):
            self.credential = AzureCliCredential(process_timeout=120)

        async def get_token(self, scope):
            return await asyncio.to_thread(self.credential.get_token, scope)

        async def close(self):
            await asyncio.to_thread(self.credential.close)

    transport = FoundryTransport(AsyncCliCredential())
    try:
        catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
        bindings = json.loads(args.bindings.read_text(encoding="utf-8"))
        registry = Registry(catalog, bindings, transport, lambda _: None)
        result = {"verified": True, "entries": {}}
        for entry in catalog:
            if entry["protocol"] not in {"mcp", "mcp-resource"}:
                continue
            try:
                await registry.resolve(entry)
                result["entries"][binding_key(entry)] = "verified"
            except Exception as error:
                result["verified"] = False
                result["entries"][binding_key(entry)] = (
                    str(error) if isinstance(error, ValueError) else type(error).__name__
                )
        result["http"] = transport.evidence
        write_json(args.evidence, result)
        print(f"Live pin validation verified={result['verified']}; output: {args.evidence}")
        return 0 if result["verified"] else 1
    finally:
        await transport.aclose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate capability contracts and optional deployment readiness"
    )
    parser.add_argument("--catalog", type=Path, default=ROOT / "catalog" / "catalog.json")
    parser.add_argument(
        "--schema", type=Path, default=ROOT / "contracts" / "capability.schema.json"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--live", action="store_true")
    parser.add_argument(
        "--ready", action="store_true", help="Require approvals and skill/tool pins"
    )
    parser.add_argument("--bindings", type=Path, help="id|scope|version to pinned binding map")
    parser.add_argument(
        "--report", type=Path, help="Write every error and per-entry warning as JSON"
    )
    parser.add_argument(
        "--quiet", action="store_true", help="Print summary only; requires --report"
    )
    parser.add_argument(
        "--project-tiers", type=Path, default=ROOT / "catalog" / "project-tiers.json"
    )
    parser.add_argument(
        "--evidence", type=Path, default=ROOT / ".artifacts" / "pin-validation.json"
    )
    args = parser.parse_args()
    if args.quiet and not args.report:
        parser.error("--quiet requires --report so no per-entry finding is lost")
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    bindings = json.loads(args.bindings.read_text(encoding="utf-8")) if args.bindings else {}
    if args.live and not (args.ready and args.bindings):
        parser.error("--live requires --ready and --bindings for every skill/tool entry")
    tiers = json.loads(args.project_tiers.read_text(encoding="utf-8"))
    issues = inspect_catalog(catalog, schema, bindings, ready=args.ready, project_tiers=tiers)
    errors = [issue for issue in issues if issue["severity"] == "error"]
    warnings = [issue for issue in issues if issue["severity"] == "warning"]
    if args.report:
        write_json(
            args.report,
            {
                "catalog": args.catalog.name,
                "entries": len(catalog) if isinstance(catalog, list) else 0,
                "errors": errors,
                "warnings": warnings,
            },
        )
    if not args.quiet:
        for issue in issues:
            print(diagnostic_text(issue))
    print(f"{len(errors)} errors; {len(warnings)} warnings")
    if errors:
        raise SystemExit(1)
    if args.live:
        raise SystemExit(asyncio.run(live(args)))
    print(f"{len(catalog)} entries structurally valid ({'ready' if args.ready else 'schema only'})")


if __name__ == "__main__":
    main()
