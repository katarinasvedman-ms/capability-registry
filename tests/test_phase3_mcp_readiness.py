import io
import json
import urllib.error

import pytest

from evals.phase3.mcp_readiness import sequence

URL = "https://gateway.example/default/toolservers/synthetic/mcp"


class Reply(io.BytesIO):
    status = 200

    def __init__(self, value, headers=None):
        super().__init__(value)
        self.headers = headers or {}


def transport(monkeypatch, *, fail=None, malformed=None, sse=False):
    calls = []

    class Opener:
        def open(self, request, timeout):
            message = json.loads(request.data)
            method = message["method"]
            calls.append((message, dict(request.header_items()), timeout))
            if fail == method:
                raise urllib.error.HTTPError(
                    URL, 504, "Timed out", {}, io.BytesIO(b'{"statusCode":504}')
                )
            if method == "notifications/initialized":
                reply = Reply(b"")
                reply.status = 202
                return reply
            result = (
                {"protocolVersion": "2025-03-26", "serverInfo": {"name": "synthetic"}}
                if method == "initialize"
                else {"tools": []}
            )
            value = {"jsonrpc": "2.0", "id": message["id"], "result": result}
            if malformed == method:
                value["result"] = None
            encoded = json.dumps(value).encode()
            return Reply(
                b"event: message\ndata: " + encoded + b"\n\n" if sse else encoded,
                {"Mcp-Session-Id": "synthetic-session"},
            )

    monkeypatch.setattr("urllib.request.build_opener", lambda *_: Opener())
    return calls


@pytest.mark.parametrize("sse", [False, True])
def test_sequence_negotiates_and_preserves_session(monkeypatch, sse):
    calls = transport(monkeypatch, sse=sse)
    result = sequence(URL, cold=True)
    assert result["ok"] and result["cold"]
    assert [row["method"] for row in result["calls"]] == [
        "initialize",
        "notifications/initialized",
        "tools/list",
    ]
    assert "Mcp-session-id" not in calls[0][1]
    assert calls[1][1]["Mcp-session-id"] == "synthetic-session"
    assert calls[2][1]["X-ms-client-request-id"] == result["correlation_id"]
    assert all(row[2] == 25 for row in calls)
    assert all(row["elapsed_ms"] >= 0 for row in result["calls"])


@pytest.mark.parametrize("method", ["initialize", "notifications/initialized", "tools/list"])
def test_failures_are_kept_without_hidden_retry(monkeypatch, method):
    calls = transport(monkeypatch, fail=method)
    result = sequence(URL, cold=False)
    assert not result["ok"]
    assert result["calls"][-1]["http_status"] == 504
    assert result["calls"][-1]["response"] == {"statusCode": 504}
    assert len(calls) == len(result["calls"])


@pytest.mark.parametrize("method", ["initialize", "tools/list"])
def test_malformed_success_response_is_failure(monkeypatch, method):
    transport(monkeypatch, malformed=method)
    result = sequence(URL, cold=False)
    assert not result["ok"]
    assert result["calls"][-1]["http_status"] == 200


def test_transport_timeout_is_kept(monkeypatch):
    class Opener:
        def open(self, *_args, **_kwargs):
            raise TimeoutError()

    monkeypatch.setattr("urllib.request.build_opener", lambda *_: Opener())
    result = sequence(URL, cold=True)
    assert not result["ok"]
    assert result["calls"][0]["error_type"] == "TimeoutError"
    assert result["calls"][0]["http_status"] is None


@pytest.mark.parametrize(
    "url",
    [
        "http://gateway.example/mcp",
        "https://user:password@gateway.example/mcp",
        "https://gateway.example/mcp?token=synthetic",
        "https://gateway.example/mcp#fragment",
        "https://gateway.example/model",
    ],
)
def test_rejects_non_mcp_and_credential_urls(url):
    with pytest.raises(ValueError):
        sequence(url, cold=False)
