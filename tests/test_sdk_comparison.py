import pytest

from evals.complex_repair_runner.sdk_comparison import reference_cost, sdk_metrics


def test_wire_usage_is_not_double_counted_with_sdk_usage():
    rows = [
        {
            "kind": "request",
            "settings": {"model": "gpt-6.1-sol-phase3"},
            "tools": ["bash"],
            "credential_in_guest_request": False,
        },
        {"kind": "http", "status": 200},
        {
            "kind": "response",
            "usage": {
                "input_tokens": 100,
                "output_tokens": 12,
                "input_tokens_details": {"cached_tokens": 40},
                "output_tokens_details": {"reasoning_tokens": 3},
            },
        },
        {
            "kind": "sdk_event",
            "event": "assistant.usage",
            "data": {"input_tokens": 100, "output_tokens": 12, "cache_write_tokens": 20},
        },
        {"kind": "pre_tool", "data": {"toolName": "bash", "toolCallId": "one"}},
        {
            "kind": "sdk_event",
            "event": "tool.execution_start",
            "data": {"tool_name": "bash", "tool_call_id": "one"},
        },
    ]
    result = sdk_metrics(rows, {"active_ms": 1500})
    assert (
        result["input_tokens"],
        result["output_tokens"],
        result["cached_input_tokens"],
        result["cache_write_tokens"],
        result["reasoning_tokens"],
    ) == (100, 12, 40, 20, 3)
    assert result["model_requests"] == result["shell_calls"] == result["tool_calls"] == 1
    assert result["active_seconds"] == 1.5


def test_tool_execution_without_a_hook_receipt_is_rejected():
    with pytest.raises(RuntimeError, match="without a pre-tool"):
        sdk_metrics(
            [
                {
                    "kind": "sdk_event",
                    "event": "tool.execution_start",
                    "data": {"tool_name": "view", "tool_call_id": "unobserved"},
                }
            ],
            {},
        )


def test_reference_cost_keeps_cache_categories_disjoint_and_unknown_usage_unknown():
    pricing = {
        "per_million_tokens": {
            "uncached_nonwrite_input": 2,
            "cached_input": 0.1,
            "cache_write_30m": 2.5,
            "output": 10,
        }
    }
    metrics = {
        "input_tokens": 100,
        "output_tokens": 12,
        "cached_input_tokens": 40,
        "cache_write_tokens": 20,
    }
    assert reference_cost(metrics, pricing) == pytest.approx(0.000254)
    assert reference_cost({**metrics, "input_tokens": None}, pricing) is None
    with pytest.raises(ValueError, match="exceeds total input"):
        reference_cost({**metrics, "input_tokens": 10}, pricing)
