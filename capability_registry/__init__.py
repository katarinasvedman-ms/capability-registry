"""Runtime-independent capability identity for Agent Boundary."""

from collections.abc import Mapping

CapabilityKey = tuple[str, str, str]


def capability_key(entry: dict) -> CapabilityKey:
    return entry["id"], entry["scope"], entry["version"]


def binding_key(entry: dict) -> str:
    """JSON object key encoding of the catalog's three-field primary key."""
    return "|".join(capability_key(entry))


def tool_name(capability_id: str) -> str:
    return capability_id.replace(".", "_")


def binding_for(bindings: Mapping, entry: dict) -> dict | None:
    return bindings.get(binding_key(entry), bindings.get(entry["id"]))


def visible_index(catalog: list[dict], context: dict) -> dict[str, dict]:
    """Reject ambiguous variants rather than silently choosing a scope or version."""
    keys, entries = set(), {}
    scopes = context.get("scopes", ["global"])
    versions = context.get("capability_versions", {})
    for entry in catalog:
        key = capability_key(entry)
        if key in keys:
            raise ValueError(f"Duplicate catalog key: {key}")
        keys.add(key)
        if entry["scope"] not in scopes:
            continue
        if entry["id"] in versions and entry["version"] != versions[entry["id"]]:
            continue
        if entry["id"] in entries:
            raise ValueError(f"Ambiguous capability scope/version: {entry['id']}")
        entries[entry["id"]] = entry
    return entries
