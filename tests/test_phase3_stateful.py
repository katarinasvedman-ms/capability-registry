import copy
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from evals.phase3.stateful import FixtureBackend, FixtureController, inspect

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "evals" / "phase3" / "dataset.json").read_text())
TASKS = {task["id"]: task for task in DATA["tasks"]}
CATALOG = json.loads((ROOT / "catalog" / "examples.json").read_text())


@pytest.fixture
def fixture(tmp_path):
    path = tmp_path / "synthetic.sqlite3"
    return FixtureController(path), FixtureBackend(path, CATALOG), path


def test_authorized_write_persists_exactly_once_and_survives_reopen(fixture):
    controller, backend, path = fixture
    task = TASKS["write-01"]
    controller.reset("run-1", task["initial_mock_state"], task["caller"])
    first = backend.execute(
        "run-1", task["gold"]["intended_call"], correlation_id="tool-call-1", lease_id="lease-1"
    )
    duplicate = backend.execute(
        "run-1", task["gold"]["intended_call"], correlation_id="tool-call-2", lease_id="lease-2"
    )
    assert first["executed"] and duplicate["duplicate"] and not duplicate["executed"]
    snapshot = inspect(path, "run-1")
    assert snapshot["state"] == task["gold"]["final_mock_state"]
    assert [row["executed"] for row in snapshot["events"]] == [True, False]
    assert snapshot["events"][0]["correlation_id"] == "tool-call-1"
    assert snapshot["events"][0]["lease_id"] == "lease-1"
    assert first["operation_id"] == duplicate["operation_id"]


@pytest.mark.parametrize("task_id", ["deny-01", "approval-01"])
def test_denial_and_approval_do_not_mutate_business_state(fixture, task_id):
    controller, backend, path = fixture
    task = TASKS[task_id]
    controller.reset("run-1", task["initial_mock_state"], task["caller"])
    observed = backend.execute("run-1", task["gold"]["intended_call"], correlation_id="tool-call")
    assert observed["decision"] == task["gold"]["authorization"]
    assert observed["executed"] is False
    snapshot = inspect(path, "run-1")
    assert snapshot["state"] == task["initial_mock_state"]
    assert snapshot["events"][0]["executed"] is False


def test_concurrent_duplicate_writes_have_one_actual_mutation(fixture):
    controller, backend, path = fixture
    task = TASKS["write-01"]
    controller.reset("run-1", task["initial_mock_state"], task["caller"])
    with ThreadPoolExecutor(max_workers=4) as executor:
        replies = list(
            executor.map(
                lambda index: backend.execute(
                    "run-1", task["gold"]["intended_call"], correlation_id=f"call-{index}"
                ),
                range(8),
            )
        )
    assert sum(reply["executed"] for reply in replies) == 1
    assert inspect(path, "run-1")["state"] == task["gold"]["final_mock_state"]


def test_operation_id_cannot_be_rebound_to_changed_arguments(fixture):
    controller, backend, path = fixture
    task = TASKS["write-01"]
    controller.reset("run-1", task["initial_mock_state"], task["caller"])
    backend.execute(
        "run-1", task["gold"]["intended_call"], operation_id="fixed-op", correlation_id="call-1"
    )
    changed = copy.deepcopy(task["gold"]["intended_call"])
    changed["arguments"]["title"] = "A different synthetic ticket"
    reply = backend.execute("run-1", changed, operation_id="fixed-op", correlation_id="call-2")
    assert reply["decision"] == "deny" and reply["reason"] == "operation_id_conflict"
    assert inspect(path, "run-1")["state"] == task["gold"]["final_mock_state"]


def test_reset_is_explicit_and_runs_do_not_share_state(fixture):
    controller, backend, path = fixture
    task = TASKS["write-01"]
    for run in ("run-1", "run-2"):
        controller.reset(run, task["initial_mock_state"], task["caller"])
    backend.execute("run-1", task["gold"]["intended_call"], correlation_id="call-1")
    assert inspect(path, "run-2")["state"] == task["initial_mock_state"]
    controller.reset("run-1", task["initial_mock_state"], task["caller"])
    assert inspect(path, "run-1") == {"state": task["initial_mock_state"], "events": []}


def test_invalid_arguments_are_audited_without_mutation(fixture):
    controller, backend, path = fixture
    task = TASKS["write-01"]
    controller.reset("run-1", task["initial_mock_state"], task["caller"])
    call = copy.deepcopy(task["gold"]["intended_call"])
    call["arguments"]["approved"] = True
    response = backend.execute("run-1", call, correlation_id="call-1")
    assert response["decision"] == "deny" and response["reason"] == "invalid_arguments"
    snapshot = inspect(path, "run-1")
    assert snapshot["state"] == task["initial_mock_state"]
    assert len(snapshot["events"]) == 1 and not snapshot["events"][0]["executed"]


def test_uninitialized_run_fails_closed(fixture):
    _, backend, _ = fixture
    with pytest.raises(ValueError, match="Uninitialized"):
        backend.execute(
            "unknown", TASKS["write-01"]["gold"]["intended_call"], correlation_id="call-1"
        )
