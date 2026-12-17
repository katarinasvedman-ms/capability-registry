import json

import pytest

from evals.invoice_runner.controller import measured
from evals.invoice_runner.publish import summarize, transport_receipts


def test_fh_retries_and_independent_process_clock_are_not_double_counted():
    export = {
        "session": {
            ".state/meta.json": json.dumps(
                {"model_calls": 1, "elapsed_s": 8, "input_tokens": 100, "output_tokens": 10}
            ),
            "wire.jsonl": "\n".join(
                json.dumps(row)
                for row in [
                    {"kind": "request", "guest_authorization_header": False},
                    {"kind": "http", "status": 429, "retry_after": "1"},
                    {"kind": "request", "guest_authorization_header": False},
                    {"kind": "http", "status": 200},
                ]
            ),
        },
        "receipt": {"process_seconds": 10},
        "governed_mailbox_requests": 0,
    }
    metrics, _ = measured(export, "FH")
    assert metrics["model_requests"] == 2
    assert metrics["native_model_calls"] == 1
    assert len(metrics["throttles"]) == 1
    assert metrics["confounded_by_429"]
    assert metrics["usage_complete"]
    assert metrics["active_seconds"] == 8
    assert metrics["supervised_process_seconds"] == 10


def test_missing_sdk_http_receipt_marks_cost_and_usage_incomplete():
    rows = [
        {"kind": "request", "settings": {}, "tools": [], "credential_in_guest_request": False},
        {"kind": "http", "status": 200},
        {
            "kind": "response",
            "usage": {
                "input_tokens": 100,
                "output_tokens": 10,
                "input_tokens_details": {"cached_tokens": 20},
                "output_tokens_details": {"reasoning_tokens": 5},
            },
        },
        {"kind": "request", "settings": {}, "tools": [], "credential_in_guest_request": False},
    ]
    export = {
        "session": {
            "telemetry.jsonl": "\n".join(json.dumps(row) for row in rows),
            "outcome.json": '{"active_ms":1000,"explanation":"Synthetic result"}',
        },
        "receipt": {"process_seconds": 2},
        "governed_mailbox_requests": 0,
    }
    metrics, explanation = measured(export, "SDK")
    assert metrics["model_requests"] == 2
    assert metrics["input_tokens"] == 100
    assert metrics["cached_input_tokens"] == 20
    assert metrics["reasoning_tokens"] == 5
    assert metrics["http_receipt_gap"] == 1
    assert not metrics["usage_complete"]
    assert not metrics["reference_cost_complete"]
    assert explanation == "Synthetic result"


def test_summary_keeps_infra_spend_but_excludes_infra_from_task_failures():
    rows = [
        {
            "configuration": "FH",
            "status": status,
            "metrics": {"reference_cost_usd": cost, "reference_cost_complete": True},
        }
        for status, cost in [("PASS", 0.1), ("FUNCTIONAL", 0.2), ("INFRA", 0.3)]
    ]
    summary = summarize(rows)["FH"]
    assert summary["success_fraction"] == "1/2"
    assert summary["infra"] == 1
    assert summary["cost_per_verified_success_usd"] == pytest.approx(0.6)


def test_summary_does_not_present_partial_reference_cost_as_complete():
    rows = [
        {
            "configuration": "SDK",
            "status": "PASS",
            "metrics": {"reference_cost_usd": 0.2, "reference_cost_complete": False},
        }
    ]
    summary = summarize(rows)["SDK"]
    assert summary["cost_per_verified_success_usd"] is None
    assert summary["known_receipt_cost_per_success_usd"] == 0.2
    assert not summary["all_attempt_reference_cost_complete"]


def test_transport_publication_preserves_gaps_without_exposing_operational_ids(tmp_path):
    source, output = tmp_path / "source", tmp_path / "output"
    source.mkdir()
    (source / "attempts.json").write_text(json.dumps([{"label": "SDK1", "configuration": "SDK"}]))
    events = [
        {"kind": "request", "request_id": "private-correlation-one", "at": 1},
        {
            "kind": "http",
            "request_id": "private-correlation-one",
            "at": 2,
            "status": 200,
            "gateway_request_id": "private-gateway-correlation",
        },
        {
            "kind": "response",
            "request_id": "private-correlation-one",
            "at": 3,
            "usage": {"input_tokens": 10, "output_tokens": 2},
        },
        {"kind": "request", "request_id": "private-correlation-two", "at": 4},
    ]
    (source / "SDK1-private.json").write_text(
        json.dumps({"session": {"telemetry.jsonl": "\n".join(map(json.dumps, events))}})
    )
    transport_receipts(source, output)
    text = (output / "transport-receipts.json").read_text()
    published = json.loads(text)["SDK1"]
    assert published["observed_request_starts"] == 2
    assert published["observed_http_receipts"] == 1
    assert [row["correlation"] for row in published["events"]] == ["R1", "R1", "R1", "R2"]
    assert published["events"][2]["usage"] == {"input_tokens": 10, "output_tokens": 2}
    assert "private-correlation" not in text
    assert "private-gateway-correlation" not in text
