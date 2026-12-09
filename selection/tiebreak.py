from __future__ import annotations

from collections import defaultdict

from capability_registry import capability_key

FIELDS = ("scope", "lifecycle", "version", "id")


def priority(entry):
    scope = entry["scope"]
    version = tuple(int(part) for part in entry["version"].split("."))
    version += (0,) * (3 - len(version))
    return (
        2 if scope == "global" else 1 if scope == "nordics" else 0,
        entry["lifecycle"] != "active",
        tuple(-part for part in version),
        entry["id"],
    )


def order_scored(scored):
    """Resolve equal scores without interpreting capability identifiers."""
    groups, keys, events = defaultdict(list), set(), []
    for score, entry in scored:
        key = capability_key(entry)
        if key in keys:
            raise ValueError(f"Duplicate catalog key: {key}")
        keys.add(key)
        groups[entry["id"]].append((score, entry))

    def order(rows):
        return sorted(rows, key=lambda row: (-row[0], priority(row[1])))

    def record(winner, other):
        if winner[0] != other[0]:
            return
        left, right = priority(winner[1]), priority(other[1])
        field = next((name for name, a, b in zip(FIELDS, left, right) if a != b), None)
        if field is None:
            raise ValueError("Ambiguous capability variants; specify scope or capability_versions")
        events.append(
            {
                "score": winner[0],
                "winner": list(capability_key(winner[1])),
                "other": list(capability_key(other[1])),
                "field": field,
            }
        )

    winners = []
    for rows in groups.values():
        ordered = order(rows)
        winners.append(ordered[0])
        for other in ordered[1:]:
            record(ordered[0], other)
    winners = order(winners)
    for left, right in zip(winners, winners[1:]):
        record(left, right)
    events.sort(key=lambda event: (-event["score"], event["winner"], event["other"]))
    return winners, events


def visible(context, entry):
    return entry["scope"] in context.get("scopes", ["global"]) and (
        entry["id"] not in context.get("capability_versions", {})
        or entry["version"] == context["capability_versions"][entry["id"]]
    )
