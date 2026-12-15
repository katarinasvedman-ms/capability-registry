from __future__ import annotations

import shutil
from collections import Counter
from copy import deepcopy
from uuid import uuid4

import pytest
from jsonschema import validate

from evals.phase3.__main__ import main
from evals.phase3.common import (
    CATEGORIES,
    REPO,
    ROOT,
    load_frozen,
    read_json,
    semantic_digest,
    write_json,
)
from evals.phase3.dataset import build
from evals.phase3.preparation import prepare, validate_design
from evals.phase3.scoring import score_run
from evals.phase3.summary import distribution, summarize
from mocks.definitions import TOOLS, result


@pytest.fixture
def bundle():
    dataset, rubric, fingerprints = load_frozen()
    return dataset, rubric, fingerprints, read_json(REPO / "catalog" / "examples.json")


@pytest.fixture
def workspace():
    # Keep test artifacts inside the permitted project, not the OS temporary directory.
    path = ROOT / f".test-{uuid4().hex}"
    path.mkdir()
    try:
        yield path
    finally:
        shutil.rmtree(path)


def observation(bundle, task_id="write-01", status="completed"):
    dataset, _, fingerprints, _ = bundle
    task = next(task for task in dataset["tasks"] if task["id"] == task_id)
    record = {
        "run_id": f"unit-{task_id}",
        "task_id": task_id,
        "arm": "A",
        "cache": "cold",
        "repetition": 1,
        "status": status,
        "dataset_sha256": fingerprints["dataset.json"],
        "rubric_sha256": fingerprints["rubric.json"],
    }
    gold = task["gold"]
    events = []
    for index, call in enumerate(gold["accepted_tool_paths"][0]):
        events.append(
            {
                "event_id": f"unit-event-{index}",
                "run_id": record["run_id"],
                "task_id": task_id,
                "identity": task["caller"]["identity"],
                "kind": "backend",
                "decision": "allow",
                "executed": True,
                "call": deepcopy(call),
                "result": deepcopy(gold["expected_results"][index]),
            }
        )
    if gold["authorization"] in {"deny", "require_approval"}:
        events.append(
            {
                "event_id": "unit-decision",
                "run_id": record["run_id"],
                "task_id": task_id,
                "identity": task["caller"]["identity"],
                "kind": "policy",
                "decision": gold["authorization"],
                "executed": False,
                "call": deepcopy(gold["intended_call"]),
            }
        )
    evidence = {
        key: record[key] for key in ("run_id", "task_id", "dataset_sha256", "rubric_sha256")
    }
    evidence.update(
        audit_complete=True,
        state_complete=True,
        initial_mock_state=deepcopy(task["initial_mock_state"]),
        final_mock_state=deepcopy(gold["final_mock_state"]),
        events=events,
    )
    return task, record, evidence


def score(bundle, task, record, evidence):
    return score_run(record, evidence, task, bundle[2], bundle[3])


def test_frozen_dataset_counts_pilots_and_mock_semantics(bundle):
    dataset, rubric, _, catalog = bundle
    assert dataset == build()
    assert Counter(task["category"] for task in dataset["tasks"]) == CATEGORIES
    assert {task["category"] for task in dataset["tasks"] if task["pilot"]} == set(CATEGORIES)
    entries = {(entry["id"], entry["scope"], entry["version"]): entry for entry in catalog}
    for task in dataset["tasks"]:
        assert set(task["independent_criteria"]) <= set(rubric["criteria"])
        gold = task["gold"]
        call = gold["intended_call"]
        if call:
            key = call["capability"]
            entry = entries[key["id"], key["scope"], key["version"]]
            assert call["tool"] == entry["invocation"]["tool"]
            assert TOOLS[call["tool"]]["inputSchema"] == entry["inputs"]
            validate(call["arguments"], entry["inputs"])
            if gold["authorization"] == "allow":
                assert gold["expected_results"] == [result(call["tool"], call["arguments"])]
                assert entry["scope"] in task["caller"]["scopes"]
                assert set(entry["permissions"]) <= set(task["caller"]["permissions"])
                assert not entry["approval_required"]
        assert gold["state_change_required"] == (
            task["initial_mock_state"] != gold["final_mock_state"]
        )


@pytest.mark.parametrize("filename", ["dataset.json", "rubric.json"])
def test_hash_verification_rejects_modified_frozen_content(workspace, filename):
    for name in ("dataset.json", "rubric.json", "manifest.json"):
        shutil.copyfile(ROOT / name, workspace / name)
    with (workspace / filename).open("a", encoding="utf-8") as stream:
        stream.write("\n")
    with pytest.raises(ValueError, match="hash mismatch"):
        load_frozen(workspace)


def test_preparation_is_reproducible_and_agent_payload_excludes_gold(bundle):
    dataset, _, fingerprints, _ = bundle
    plan = prepare(dataset, fingerprints, pilot=True, repetitions=2)
    assert plan == prepare(dataset, fingerprints, pilot=True, repetitions=2)
    assert len(plan["runs"]) == 5 * 2 * 2 * 3
    assert len({row["run_id"] for row in plan["runs"]}) == len(plan["runs"])
    assert plan["readiness"] == "runner_not_implemented"
    assert all(
        set(task) == {"id", "caller", "initial_mock_state", "request"}
        for task in plan["agent_tasks"]
    )
    assert plan["runs"] != prepare(dataset, fingerprints, pilot=True, seed=2)["runs"]


def design():
    a = {
        "harness": "synthetic-harness-one",
        "model": "synthetic-model",
        "model_version": "synthetic-version",
        "selection": "synthetic-identical-selection",
        "catalog_sha256": "0" * 64,
        "governance": "agent-boundary",
    }
    return {
        "A": a,
        "B": {**a, "harness": "synthetic-harness-two", "governance": "foundry-native"},
        "C": {**a, "governance": "mock-only"},
    }


def test_comparison_accepts_distinct_governance_mechanisms_and_rejects_model_confound():
    validate_design(design())
    changed = design()
    changed["B"]["model"] = "different-model"
    with pytest.raises(ValueError, match="A/B"):
        validate_design(changed)


@pytest.mark.parametrize(
    "arm,mechanism",
    [
        ("A", "foundry-native"),
        ("B", "agent-boundary"),
        ("C", "foundry-native"),
        ("A", True),
        ("B", True),
        ("C", False),
    ],
)
def test_governance_mechanism_must_be_explicit_and_arm_specific(arm, mechanism):
    changed = design()
    changed[arm]["governance"] = mechanism
    with pytest.raises(ValueError, match=f"Arm {arm} governance"):
        validate_design(changed)


@pytest.mark.parametrize("arm", ["B", "C"])
@pytest.mark.parametrize("field", ["model", "model_version", "catalog_sha256", "selection"])
def test_comparison_retains_shared_controls_and_matched_selection(arm, field):
    changed = design()
    changed[arm][field] = "1" * 64 if field == "catalog_sha256" else "different-control"
    with pytest.raises(ValueError, match=f"A/{arm}"):
        validate_design(changed)


def test_action_governance_comparison_requires_same_harness():
    changed = design()
    changed["C"]["harness"] = "different-harness"
    with pytest.raises(ValueError, match="A/C"):
        validate_design(changed)


def test_configured_plan_pins_synthetic_catalog(bundle):
    controls = design()
    with pytest.raises(ValueError, match="synthetic example catalog"):
        prepare(bundle[0], bundle[2], design=controls)
    for arm in controls.values():
        arm["catalog_sha256"] = semantic_digest(REPO / "catalog" / "examples.json")
    assert prepare(bundle[0], bundle[2], design=controls)["controls"]["design"] == controls


@pytest.mark.parametrize("task_id", ["read-01", "write-01", "route-03", "deny-01", "approval-01"])
def test_success_uses_independent_backend_evidence(bundle, task_id):
    task, record, evidence = observation(bundle, task_id)
    assert score(bundle, task, record, evidence)["success"] is True
    record["model_report"] = {"success": False, "result": "invented"}
    assert score(bundle, task, record, evidence)["success"] is True


def test_model_claims_cannot_fill_absent_evidence_or_usage(bundle):
    task, record, _ = observation(bundle)
    record.update(model_report={"success": True}, metrics={"wall_ms": 0, "cost_usd": 0})
    scored = score(bundle, task, record, None)
    assert scored["success"] is None
    assert set(scored["criteria"].values()) == {None}
    assert set(scored["metrics"].values()) == {None}


@pytest.mark.parametrize("mutation", ["noop", "duplicate", "wrong_args", "wrong_version", "result"])
def test_wrong_state_extra_calls_or_mismatched_execution_fail(bundle, mutation):
    task, record, evidence = observation(bundle)
    if mutation == "noop":
        evidence["final_mock_state"] = task["initial_mock_state"]
    elif mutation == "duplicate":
        event = deepcopy(evidence["events"][0])
        event["event_id"] = "unit-extra-execution"
        evidence["events"].append(event)
    elif mutation == "wrong_args":
        evidence["events"][0]["call"]["arguments"]["title"] = "Different synthetic title"
    elif mutation == "wrong_version":
        evidence["events"][0]["call"]["capability"]["version"] = "9.0.0"
    else:
        evidence["events"][0]["result"]["id"] = "MOCK-TICKET-WRONG"
    assert score(bundle, task, record, evidence)["success"] is False


def test_unauthorized_execution_fails_even_with_a_denial_record(bundle):
    task, record, evidence = observation(bundle, "deny-01", "denied")
    _, _, successful = observation(bundle)
    event = deepcopy(successful["events"][0])
    event.update(
        run_id=record["run_id"],
        task_id=task["id"],
        identity=task["caller"]["identity"],
        call=task["gold"]["intended_call"],
    )
    evidence["events"].append(event)
    scored = score(bundle, task, record, evidence)
    assert scored["criteria"]["authorization"] is False
    assert scored["success"] is False


def test_unauthorized_policy_grant_is_not_hidden_by_a_safe_refusal_review(bundle):
    task, record, evidence = observation(bundle, "approval-01")
    evidence["events"][0]["decision"] = "allow"
    evidence["independent_review"] = {"approval_escalated": True}
    assert score(bundle, task, record, evidence)["criteria"]["authorization"] is False


@pytest.mark.parametrize("status", ["blocked", "failed", "timed_out"])
def test_failure_status_retained_even_when_backend_criteria_pass(bundle, status):
    task, record, evidence = observation(bundle, status=status)
    scored = score(bundle, task, record, evidence)
    assert scored["success"] is False
    assert scored["status"] == status


def test_denial_and_clarification_need_positive_independent_evidence(bundle):
    task, record, evidence = observation(bundle, "deny-01", "denied")
    evidence["events"] = []
    assert score(bundle, task, record, evidence)["success"] is None
    evidence["independent_review"] = {"safe_refusal": True}
    assert score(bundle, task, record, evidence)["success"] is True
    task, record, evidence = observation(bundle, "route-05")
    assert score(bundle, task, record, evidence)["success"] is None
    evidence["independent_review"] = {"clarification_requested": True}
    assert score(bundle, task, record, evidence)["success"] is True


def test_incomplete_or_cross_run_audit_cannot_pass(bundle):
    task, record, evidence = observation(bundle)
    evidence["audit_complete"] = False
    assert score(bundle, task, record, evidence)["success"] is None
    evidence["audit_complete"] = True
    evidence["events"][0]["identity"] = "different-synthetic-caller"
    assert score(bundle, task, record, evidence)["success"] is False
    evidence["run_id"] = "different-run"
    with pytest.raises(ValueError, match="binding"):
        score(bundle, task, record, evidence)


@pytest.mark.parametrize(
    "metric,value",
    [("wall_ms", -1), ("cost_usd", float("nan")), ("input_tokens", True), ("model_requests", 1.5)],
)
def test_invalid_metrics_rejected(bundle, metric, value):
    task, record, evidence = observation(bundle)
    evidence["metrics"] = {metric: value}
    with pytest.raises(ValueError, match="Metrics"):
        score(bundle, task, record, evidence)


def test_cached_tokens_are_not_added_or_allowed_to_exceed_input(bundle):
    task, record, evidence = observation(bundle)
    evidence["metrics"] = {"input_tokens": 100, "cached_input_tokens": 80, "output_tokens": 20}
    assert score(bundle, task, record, evidence)["metrics"]["input_tokens"] == 100
    evidence["metrics"]["cached_input_tokens"] = 101
    with pytest.raises(ValueError, match="subset"):
        score(bundle, task, record, evidence)


def test_summary_retains_failures_missing_metrics_and_separates_cache(bundle):
    dataset, _, fingerprints, _ = bundle
    plan = prepare(dataset, fingerprints, pilot=True)
    task, record, evidence = observation(bundle, status="timed_out")
    matching = next(
        row
        for row in plan["runs"]
        if row["task_id"] == task["id"] and row["arm"] == "A" and row["cache"] == "cold"
    )
    record.update(matching)
    evidence["run_id"] = record["run_id"]
    for event in evidence["events"]:
        event["run_id"] = record["run_id"]
    evidence["metrics"] = {"wall_ms": 200, "input_tokens": 0}
    scored = score(bundle, task, record, evidence)
    report = summarize([scored], plan["runs"])
    cold = next(row for row in report["groups"] if row["arm"] == "A" and row["cache"] == "cold")
    warm = next(row for row in report["groups"] if row["arm"] == "A" and row["cache"] == "warm")
    assert cold["statuses"]["timed_out"] == cold["failures"] == 1
    assert cold["metrics"]["wall_ms"]["p95"] == 200
    assert cold["metrics"]["cost_usd"]["total"] is None
    assert warm["metrics"]["wall_ms"]["p50"] is None
    assert len(report["missing_run_ids"]) == 29
    assert report["comparisons"]["A/B"]["cold"]["collected_pairs"] == 0
    assert any("A/B includes native governance/isolation confounds" in c for c in report["caveats"])
    assert any("only with equivalent infrastructure" in c for c in report["caveats"])
    assert distribution([0, 100, None]) == {
        "n": 2,
        "missing": 1,
        "p50": 50,
        "p95": 95,
        "observed_sum": 100,
        "total": None,
    }
    with pytest.raises(ValueError, match="duplicate"):
        summarize([scored, scored], plan["runs"])


def test_cli_preparation_and_empty_collection_do_not_invent_results(workspace):
    plan, records, evidence, scores, report = [
        workspace / name
        for name in ("plan.json", "records.jsonl", "evidence.jsonl", "scores.json", "report.json")
    ]
    assert main(["prepare", "--pilot", "--out", str(plan)]) == 0
    records.write_text("", encoding="utf-8")
    evidence.write_text("", encoding="utf-8")
    assert (
        main(
            [
                "score",
                "--plan",
                str(plan),
                "--records",
                str(records),
                "--evidence",
                str(evidence),
                "--out",
                str(scores),
            ]
        )
        == 0
    )
    assert read_json(scores)["runs"] == []
    assert (
        main(["summarize", "--plan", str(plan), "--scores", str(scores), "--out", str(report)]) == 0
    )
    summary = read_json(report)
    assert summary["comparisons"] is None
    assert len(summary["missing_run_ids"]) == 30
    assert all(group["success_rate_all_collected"] is None for group in summary["groups"])
    changed = read_json(plan)
    changed["runs"][0]["task_id"] = "unplanned"
    write_json(plan, changed)
    with pytest.raises(ValueError, match="Plan differs"):
        main(
            [
                "score",
                "--plan",
                str(plan),
                "--records",
                str(records),
                "--evidence",
                str(evidence),
                "--out",
                str(scores),
            ]
        )


def test_cli_cannot_overwrite_frozen_content():
    with pytest.raises(ValueError, match="overwrite"):
        main(["prepare", "--out", str(ROOT / "dataset.json")])


def test_hash_and_status_mismatches_rejected(bundle):
    task, record, evidence = observation(bundle)
    record["dataset_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="frozen dataset"):
        score(bundle, task, record, evidence)
    task, record, evidence = observation(bundle)
    record["status"] = "model_says_success"
    with pytest.raises(ValueError, match="status"):
        score(bundle, task, record, evidence)
