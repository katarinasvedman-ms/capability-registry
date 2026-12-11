import io
import json
import threading
import urllib.error

import pytest

from adapters.freehand.client import GatewayClient, GatewayError, request_lease
from adapters.freehand.controller import LeaseController

HOST = "synthetic.swedencentral-01.ai.gateway.azure.com"


def configuration():
    from pathlib import Path

    root = Path(__file__).parents[1]
    return {
        "gateway_url": "https://" + HOST + "/default/toolservers/general/mcp",
        "catalog": json.loads((root / "catalog" / "examples.json").read_text()),
        "bindings": json.loads((root / "catalog" / "example-bindings.json").read_text()),
        "wire_names": {
            "operations.create-ticket.write|global|1.0.0": (
                "general_mock___operations_create-ticket_write"
            )
        },
    }


def test_shell_adapter_uses_exact_registry_binding_without_credentials_or_id_parsing():
    captured = []

    class Opener:
        def open(self, request, timeout):
            captured.append(request)
            return io.BytesIO(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": json.loads(request.data)["id"],
                        "result": {
                            "isError": False,
                            "content": [],
                            "structuredContent": {"ok": True},
                        },
                    }
                ).encode()
            )

    client = GatewayClient(configuration(), opener=Opener())
    assert any(e["id"] == "operations.create-ticket.write" for e in client.discover())
    assert client.call(
        "operations.create-ticket.write",
        "global",
        "1.0.0",
        {"title": "Synthetic"},
        lease="synthetic-single-use",
    )["structuredContent"]["ok"]
    request = captured[0]
    assert not request.has_header("Authorization")
    assert not request.has_header("Api-key")
    payload = json.loads(request.data)
    assert payload["params"]["name"] == "general_mock___operations_create-ticket_write"
    assert payload["params"]["arguments"]["_capability_lease"] == "synthetic-single-use"
    with pytest.raises(ValueError):
        client.call("operations.create-ticket.write", "se", "1.0.0", {"title": "Synthetic"})
    assert len(captured) == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"result": {"isError": True, "_meta": {"upstreamStatusCode": 403}}},
        {"error": {"code": -32602, "message": "Unknown tool"}},
        {"unexpected": "response"},
        [],
        {"result": {}},
        {"result": {"isError": False}},
    ],
)
def test_http_200_is_not_lease_or_execution_success(payload):
    class Opener:
        def open(self, request, **kwargs):
            envelope = (
                {"jsonrpc": "2.0", "id": json.loads(request.data)["id"], **payload}
                if isinstance(payload, dict)
                else payload
            )
            return io.BytesIO(json.dumps(envelope).encode())

    client = GatewayClient(configuration(), opener=Opener())
    with pytest.raises(GatewayError):
        client.call("operations.create-ticket.write", "global", "1.0.0", {})


def test_http_denial_is_not_retried_or_exposed_with_response_secrets():
    class Opener:
        calls = 0

        def open(self, request, **kwargs):
            self.calls += 1
            raise urllib.error.HTTPError(
                request.full_url, 403, "synthetic-sensitive-response", {}, None
            )

    opener = Opener()
    client = GatewayClient(configuration(), opener=opener)
    with pytest.raises(GatewayError, match="HTTP 403") as error:
        client.call("operations.create-ticket.write", "global", "1.0.0", {})
    assert "sensitive" not in str(error.value)
    assert opener.calls == 1


def test_out_of_band_handoff_is_single_use_and_never_asks_agent_for_approval(tmp_path):
    def authority():
        while not list((tmp_path / "requests").glob("*.json")):
            threading.Event().wait(0.01)
        path = next((tmp_path / "requests").glob("*.json"))
        message = json.loads(path.read_text())
        assert set(message) == {"request_id", "capability_id", "scope", "version", "arguments"}
        (tmp_path / "responses" / path.name).write_text('{"lease":"synthetic-single-use"}')

    worker = threading.Thread(target=authority, daemon=True)
    worker.start()
    assert (
        request_lease(
            tmp_path,
            "operations.create-ticket.write",
            "global",
            "1.0.0",
            {"title": "Synthetic"},
            timeout=2,
        )
        == "synthetic-single-use"
    )
    worker.join(timeout=2)
    assert not list((tmp_path / "requests").iterdir())
    assert not list((tmp_path / "responses").iterdir())


def test_missing_handoff_authority_fails_closed_and_cleans_request(tmp_path):
    with pytest.raises(GatewayError, match="unavailable"):
        request_lease(tmp_path, "operations.create-ticket.write", "global", "1.0.0", {}, timeout=0)
    assert not list((tmp_path / "requests").iterdir())


def test_external_handoff_never_accepts_guest_approval_identity_task_or_url():
    issued = []
    controller = LeaseController(
        GatewayClient(configuration()).registry,
        lambda value: (
            issued.append(value) or {"lease": "synthetic", "private_issuer_details": "hidden"}
        ),
        lambda entry, args: False,
        "trusted-task",
    )
    request = {
        "request_id": "a" * 32,
        "capability_id": "operations.create-ticket.write",
        "scope": "global",
        "version": "1.0.0",
        "arguments": {"title": "Synthetic"},
    }
    for field in ("approved", "identity", "task_id", "url"):
        with pytest.raises(ValueError):
            controller.handle({**request, field: "untrusted"})
    assert not issued
    assert controller.handle(request) == {"lease": "synthetic"}
    assert issued == [
        {
            "capability_id": request["capability_id"],
            "arguments": request["arguments"],
            "task_id": "trusted-task",
            "approved": False,
        }
    ]
    assert "error" in controller.handle(request)
    assert len(issued) == 1


def test_configured_shell_cli_does_not_require_an_injected_config_argument(
    tmp_path, monkeypatch, capsys
):
    from adapters.freehand.__main__ import main

    config = tmp_path / "boundary.json"
    config.write_text(json.dumps(configuration()))
    monkeypatch.setenv("AGENT_BOUNDARY_CONFIG", str(config))
    monkeypatch.setattr("sys.argv", ["agent-boundary", "discover"])
    assert main() == 0
    assert any(
        e["id"] == "operations.create-ticket.write" for e in json.loads(capsys.readouterr().out)
    )
