import base64
import json
from types import SimpleNamespace

import httpx
import pytest

pytest.importorskip("copilot")

from harnesses.copilot_sdk_spike.probe import (  # noqa: E402
    ALIAS,
    ObservedGateway,
    isolated_environment,
    token_claims,
    tool_decision,
    validate_request,
)

BASE = "https://example.ai.gateway.azure.com/default/models/openai/v1"


@pytest.mark.parametrize(
    ("base", "method", "url", "model"),
    [
        (BASE, "POST", BASE + "/chat/completions", ALIAS),
        (BASE, "POST", BASE + "/responses", "different-model"),
        (BASE, "GET", BASE + "/responses", ALIAS),
        (BASE, "POST", BASE + "/responses?redirect=1", ALIAS),
        (BASE, "POST", BASE.replace("example.", "other.") + "/responses", ALIAS),
        (BASE.replace("https:", "http:"), "POST", BASE + "/responses", ALIAS),
        (BASE.replace("example.", "user@example."), "POST", BASE + "/responses", ALIAS),
        (BASE + "?query=1", "POST", BASE + "/responses", ALIAS),
    ],
)
def test_route_guard_rejects_non_equivalent_inference(base, method, url, model):
    with pytest.raises(ValueError):
        validate_request(base, httpx.Request(method, url), {"model": model})


async def test_gateway_observer_forwards_only_responses_and_captures_error_without_credentials():
    calls = []

    def transport(request):
        calls.append(request)
        return httpx.Response(403, json={"message": "Access denied"})

    gateway = ObservedGateway(BASE)
    await gateway.http.aclose()
    gateway.http = httpx.AsyncClient(transport=httpx.MockTransport(transport))
    try:
        body = {"model": ALIAS, "reasoning": {"effort": "medium"}, "tools": []}
        request = httpx.Request(
            "POST",
            BASE + "/responses",
            json=body,
            headers={"Authorization": "Bearer synthetic-private-marker"},
        )
        response = await gateway.send_request(request, SimpleNamespace(request_id="synthetic"))
        assert response.status_code == 403
        assert len(calls) == 1
        assert gateway.rows[0]["authorization_present"]
        assert gateway.rows[0]["settings"]["reasoning"] == {"effort": "medium"}
        assert "synthetic-private-marker" not in json.dumps(gateway.rows)
        bad_request = httpx.Request("POST", BASE + "/chat/completions", json=body)
        with pytest.raises(ValueError):
            await gateway.send_request(bad_request, SimpleNamespace(request_id="blocked"))
        assert len(calls) == 1
    finally:
        await gateway.http.aclose()


def test_scratch_policy_allows_and_denies_read_shell_and_patch(tmp_path):
    assert tool_decision(tmp_path, "view", {"path": str(tmp_path / "allowed.txt")}) == "allow"
    assert tool_decision(tmp_path, "view", {"path": str(tmp_path / "denied.txt")}) == "deny"
    assert tool_decision(tmp_path, "view", {"path": str(tmp_path.parent / "allowed.txt")}) == "deny"
    assert (
        tool_decision(tmp_path, "powershell", {"command": "Write-Output 'SDK_ALLOWED'"}) == "allow"
    )
    assert (
        tool_decision(
            tmp_path,
            "powershell",
            {"command": "Write-Output 'SDK_ALLOWED'; Get-Content secret.txt"},
        )
        == "deny"
    )
    allowed = "*** Begin Patch\n*** Add File: allowed-write.txt\n+ok\n*** End Patch"
    assert tool_decision(tmp_path, "apply_patch", {"input": allowed}) == "allow"
    escape = allowed.replace("allowed-write.txt", "../allowed-write.txt")
    assert tool_decision(tmp_path, "apply_patch", {"input": escape}) == "deny"
    mixed = allowed.replace("*** End Patch", "*** Add File: elsewhere.txt\n+no\n*** End Patch")
    assert tool_decision(tmp_path, "apply_patch", {"input": mixed}) == "deny"
    moved = allowed.replace("+ok", "*** Move to: elsewhere.txt\n+ok")
    assert tool_decision(tmp_path, "apply_patch", {"input": moved}) == "deny"
    assert tool_decision(tmp_path, "unknown-tool", {}) == "deny"


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("view", None),
        ("view", {"path": None}),
        ("bash", {"command": []}),
        ("apply_patch", {"input": {}}),
    ],
)
def test_malformed_tool_arguments_are_not_allowed(tmp_path, tool, arguments):
    assert tool_decision(tmp_path, tool, arguments) == "deny"


def test_child_environment_does_not_inherit_credentials_or_runtime_injection(monkeypatch, tmp_path):
    names = (
        "GITHUB_TOKEN",
        "GH_TOKEN",
        "AZURE_CLIENT_SECRET",
        "OPENAI_API_KEY",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "OTEL_EXPORTER_OTLP_HEADERS",
        "NODE_OPTIONS",
        "CUSTOM_ISSUER_CREDENTIAL",
        "COPILOT_PROVIDER_BEARER_TOKEN",
    )
    for name in names:
        monkeypatch.setenv(name, "synthetic-private-marker")
    monkeypatch.setenv("PATH", "synthetic-system-path")
    env = isolated_environment(tmp_path)
    assert all(name not in env for name in names)
    assert "synthetic-private-marker" not in json.dumps(env)
    assert env["PATH"] == "synthetic-system-path"
    assert env["HOME"] == str(tmp_path)
    assert env["APPDATA"] == str(tmp_path / "appdata" / "roaming")


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        ({"scp": "Data.All"}, "delegated"),
        ({"roles": ["example-role"]}, "unknown"),
        ({"idtyp": "app"}, "app-only"),
        ({}, "unknown"),
    ],
)
def test_authentication_observer_keeps_only_requested_non_secret_claims(extra, expected):
    payload = {"aud": "https://ai.gateway.azure.com", "private_marker": "do-not-record", **extra}
    encoded = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    observed = token_claims("Bearer synthetic." + encoded + ".synthetic")
    assert observed == {
        "aud": payload["aud"],
        "scp": extra.get("scp"),
        "roles": extra.get("roles"),
        "type": expected,
    }
    assert "private_marker" not in json.dumps(observed)
