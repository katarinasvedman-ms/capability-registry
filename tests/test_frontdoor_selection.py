import copy

from selection import select
from selection.frontdoor import rank


def test_domain_and_operation_are_independent_filters(reviewed_catalog):
    entry = next(r for r in reviewed_catalog if r["id"] == "operations.hardware.write")
    changed = {**copy.deepcopy(entry), "domain": "AnotherDomain"}
    context = {
        "goal": "new laptop",
        "domain": "Operations",
        "operation": "write",
        "permissions": ["operations.write"],
    }
    assert select(context, [entry], {}).candidate_ids == ["operations.hardware.write"]
    assert select(context, [changed], {}).candidate_ids == []
    assert select({**context, "operation": "read"}, [entry], {}).candidate_ids == []


def test_knowledge_and_action_are_independent_of_read_operation(reviewed_catalog):
    entry = next(r for r in reviewed_catalog if r["id"] == "people.leave-policy.read")
    read = {**copy.deepcopy(entry), "id": "read.copy", "kind": "action"}
    context = {"goal": entry["name"], "permissions": entry["permissions"]}
    assert rank({**context, "kind": "knowledge"}, [entry, read]) == [entry["id"]]
    assert select(context, [entry, read], {}).candidate_ids == []


def test_lifecycle_and_approval_are_independent(reviewed_catalog):
    entry = next(r for r in reviewed_catalog if r["id"] == "operations.hardware.write")
    context = {"goal": entry["name"], "permissions": entry["permissions"]}
    assert select(context, [entry], {}).candidate_ids == [entry["id"]]
    entry["lifecycle"] = "deprecated"
    assert select(context, [entry], {}).candidate_ids == []
    assert select(context, [entry], {"include_deprecated": True}).candidate_ids == [entry["id"]]
    assert (
        select(
            {**context, "lifecycle": "active"}, [entry], {"include_deprecated": True}
        ).candidate_ids
        == []
    )
    entry["lifecycle"] = "retired"
    assert select(context, [entry], {"include_deprecated": True}).candidate_ids == []
