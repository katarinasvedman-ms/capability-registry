import json
from types import SimpleNamespace

import httpx
import pytest

pytest.importorskip("copilot")

from harnesses.copilot_sdk_agent import guest  # noqa: E402

BASE = "https://synthetic.ai.gateway.azure.com/default/models/openai/v1"


@pytest.mark.parametrize(
    ("url", "model"),
    [
        (BASE + "/chat/completions", guest.ALIAS),
        (BASE.replace("synthetic.", "other.") + "/responses", guest.ALIAS),
        (BASE + "/responses", "not-the-pinned-alias"),
    ],
)
async def test_guest_route_guard_rejects_before_network(tmp_path, url, model):
    transport = guest.GatewayTransport(BASE, guest.Journal(tmp_path / "events.jsonl"))
    try:
        with pytest.raises(RuntimeError, match="pinned gateway alias"):
            await transport.send_request(
                httpx.Request("POST", url, json={"model": model}),
                SimpleNamespace(request_id="synthetic"),
            )
        assert not (tmp_path / "events.jsonl").exists()
    finally:
        await transport.http.aclose()


async def test_guest_stream_observes_usage_across_chunks_without_recording_content(tmp_path):
    class Stream(httpx.AsyncByteStream):
        closed = False

        async def __aiter__(self):
            yield b'data: {"type":"response.output_text.delta","delta":"private-content"}\n\n'
            yield b'data: {"type":"response.completed","response":{"status":"completed",'
            yield b'"model":"synthetic","usage":{"input_tokens":10,"output_tokens":2}}}\n\n'

        async def aclose(self):
            self.closed = True

    original = Stream()
    path = tmp_path / "events.jsonl"
    stream = guest.ObservedStream(original, guest.Journal(path), "synthetic-request")
    received = b"".join([part async for part in stream])
    await stream.aclose()
    assert b"private-content" in received
    assert "private-content" not in path.read_text()
    event = json.loads(path.read_text())
    assert event["usage"] == {"input_tokens": 10, "output_tokens": 2}
    assert original.closed


async def test_guest_observes_json_usage_without_logging_authentication(tmp_path):
    path = tmp_path / "events.jsonl"
    transport = guest.GatewayTransport(BASE, guest.Journal(path))
    await transport.http.aclose()
    transport.http = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, json={"status": "completed", "usage": {"input_tokens": 10, "output_tokens": 2}}
            )
        )
    )
    try:
        response = await transport.send_request(
            httpx.Request(
                "POST",
                BASE + "/responses",
                json={"model": guest.ALIAS},
                headers={"Authorization": "Bearer synthetic-private-marker"},
            ),
            SimpleNamespace(request_id="synthetic"),
        )
        assert response.json()["status"] == "completed"
        rows = [json.loads(row) for row in path.read_text().splitlines()]
        assert rows[-1]["usage"] == {"input_tokens": 10, "output_tokens": 2}
        assert "synthetic-private-marker" not in path.read_text()
    finally:
        await transport.http.aclose()


async def test_business_tool_preserves_exact_lease_contract_and_reports_denial(
    monkeypatch, tmp_path
):
    entries = [
        {
            "id": "operations.build-status.read",
            "scope": "global",
            "version": "1.0.0",
            "description": "Synthetic status",
            "inputs": {"type": "object", "properties": {"build_id": {"type": "string"}}},
        },
        {
            "id": "operations.create-ticket.write",
            "scope": "se",
            "version": "2.0.0",
            "description": "Synthetic ticket",
            "inputs": {"type": "object", "properties": {"title": {"type": "string"}}},
        },
    ]
    leases, calls = [], []

    def lease(mailbox, capability, scope, version, arguments):
        leases.append((capability, scope, version, arguments))
        return "synthetic-lease"

    class Bridge:
        def __init__(self, config):
            pass

        def discover(self):
            return entries

        def call(self, capability, scope, version, arguments, *, lease):
            calls.append((capability, scope, version, arguments, lease))
            if capability == entries[1]["id"]:
                raise guest.GatewayError("Gateway rejected the call; no success is claimed")
            return {"content": [{"type": "text", "text": "allowed"}]}

    monkeypatch.setattr(guest, "GatewayClient", Bridge)
    monkeypatch.setattr(guest, "request_lease", lease)
    tools = guest.business_tools(
        {"lease_mailbox": str(tmp_path / "mailbox")}, guest.Journal(tmp_path / "events.jsonl")
    )
    allowed = await tools[0].handler(SimpleNamespace(arguments={"build_id": "BUILD-42"}))
    denied = await tools[1].handler(SimpleNamespace(arguments={"title": "Synthetic ticket"}))
    assert allowed.result_type == "success"
    assert denied.result_type == "denied"
    assert leases == [
        (entries[0]["id"], "global", "1.0.0", {"build_id": "BUILD-42"}),
        (entries[1]["id"], "se", "2.0.0", {"title": "Synthetic ticket"}),
    ]
    assert [row[-1] for row in calls] == ["synthetic-lease", "synthetic-lease"]
    assert "synthetic-lease" not in (tmp_path / "events.jsonl").read_text()
