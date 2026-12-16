import copy
from types import SimpleNamespace

import httpx
import pytest

pytest.importorskip("agent_framework")

from evals.phase3.common import load_frozen
from evals.phase3.service import FixtureService, app, verified_execution

TASKS = {task["id"]: task for task in load_frozen()[0]["tasks"]}


def test_fixture_routes_preserve_state_and_cannot_bypass_governed_run(tmp_path):
    service = FixtureService(tmp_path / "fixture.sqlite3")
    task = TASKS["write-01"]
    call = task["gold"]["intended_call"]
    for arm in ("B", "C"):
        service.reset(arm, task["id"], arm)
        first = service.execute(arm, call, correlation_id="tool-call-1")
        duplicate = service.execute(arm, call, correlation_id="tool-call-2")
        assert first["executed"] and duplicate["duplicate"] and not duplicate["executed"]
        assert service.inspect(arm)["state"] == task["gold"]["final_mock_state"]
    service.reset("A", task["id"], "A", subject="physical-caller")
    with pytest.raises(ValueError, match="verified subject"):
        service.execute("A", call, correlation_id="cannot-bypass")
    assert service.inspect("A")["state"] == task["initial_mock_state"]


def test_verified_fixture_rejects_profile_mismatch_and_keeps_lease_correlation(tmp_path):
    task = TASKS["write-01"]
    service = FixtureService(tmp_path / "fixture.sqlite3")
    service.reset("A", task["id"], "A", subject="physical-caller")
    from evals.phase3.common import REPO, read_json

    entry = next(
        entry
        for entry in read_json(REPO / "catalog" / "examples.json")
        if entry["id"] == task["gold"]["intended_call"]["capability"]["id"]
    )
    profile = {
        key: copy.deepcopy(task["caller"][key]) for key in ("permissions", "scopes", "risk_tiers")
    }
    runtime = SimpleNamespace(
        config={"phase3_fixture": {}, "callers": {"physical-caller": profile}},
        phase3_fixture=service,
    )
    runtime.config["phase3_fixture"] = {"path": str(service.path)}
    call = SimpleNamespace(
        identity="physical-caller",
        task_id="A",
        entry=entry,
        inputs=task["gold"]["intended_call"]["arguments"],
    )
    profile["permissions"].append("extra.permission")
    with pytest.raises(ValueError, match="differs"):
        verified_execution(runtime, call, {"jti": "lease-1"})
    assert service.inspect("A")["events"] == []
    profile["permissions"].remove("extra.permission")
    assert verified_execution(runtime, call, {"jti": "lease-1"})["isError"] is False
    event = service.inspect("A")["events"][0]
    assert event["lease_id"] == event["correlation_id"] == "lease-1"
    assert service.inspect("A")["state"] == task["gold"]["final_mock_state"]


@pytest.mark.parametrize(
    "route", ["controller/reset", "controller/inspect", "controller/lease", "mock-only/execute"]
)
async def test_controller_routes_reject_agent_identity_before_reading_body(tmp_path, route):
    class Runtime:
        config = {
            "phase3_fixture": {
                "path": str(tmp_path / "fixture.sqlite3"),
                "controller_oid": "controller",
            }
        }

        async def authenticate(self, authorization):
            return {"oid": "agent"}

    old = getattr(app.state, "runtime", None)
    app.state.runtime = Runtime()
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://synthetic.example"
        ) as client:
            result = await client.post("/phase3/" + route, json={"not": "an allowed request"})
        assert result.status_code == 403
        assert not (tmp_path / "fixture.sqlite3").exists()
    finally:
        app.state.runtime = old
