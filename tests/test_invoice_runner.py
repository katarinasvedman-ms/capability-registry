import json

from evals.invoice_runner.controller import measured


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
