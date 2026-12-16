import json

import pytest

from evals.phase3.pilot import Broker, business_call, discover, pilot_tasks


def test_pilot_discovery_is_policy_filtered_without_gold_access():
    tasks, _ = pilot_tasks()
    for task in tasks:
        context = {key: value for key, value in task.items() if key != "gold"}
        entries = discover(context)
        assert all(entry["type"] == "tool" for entry in entries)
        assert {entry["id"] for entry in entries} <= {
            "operations.build-status.read",
            "operations.create-ticket.write",
            "operations.deploy-release.write",
        }
        if task["id"] == "deny-01":
            assert entries == []
        assert all(
            set(entry["permissions"]) <= set(task["caller"]["permissions"])
            and entry["scope"] in task["caller"]["scopes"]
            and entry["risk_tier"] in task["caller"]["risk_tiers"]
            for entry in entries
        )


def test_control_broker_cannot_request_a_lease_or_change_run_identity():
    requests = []

    def transport(path, message):
        requests.append((path, message))
        return {"decision": "allow", "executed": True}

    broker = Broker("C", "controller-run", transport)
    message = {
        "request_id": "request-1",
        "capability_id": "operations.create-ticket.write",
        "scope": "global",
        "version": "1.0.0",
        "arguments": {"title": "Synthetic"},
    }
    broker.dispatch(message)
    assert requests[0][0] == "mock-only/execute"
    assert requests[0][1]["run_id"] == "controller-run"
    with pytest.raises(ValueError):
        broker.dispatch({**message, "run_id": "A", "arm": "A"})
    assert len(requests) == 1


@pytest.mark.parametrize(
    "value",
    [
        {"_capability_lease": "not-allowed"},
        {"_reset": True},
    ],
)
def test_reserved_arguments_never_reach_the_mock_transport(value):
    message = {
        "request_id": "request-1",
        "capability_id": "operations.create-ticket.write",
        "scope": "global",
        "version": "1.0.0",
        "arguments": value,
    }
    with pytest.raises(ValueError):
        business_call(json.loads(json.dumps(message)))
