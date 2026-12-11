import copy
import json
import socket
import sys
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from tools.sandbox_isolation import (
    NoRedirect,
    deny_egress_policy,
    dns_probe_command,
    gateway_egress_policy,
    main,
    sandbox_spec,
    validate_dns_probe,
    validate_isolation,
)

HOST = "synthetic.swedencentral-01.ai.gateway.azure.com"


def policy():
    return gateway_egress_policy(
        HOST,
        addresses=["93.184.216.34"],
        mcp_path="/default/toolservers/general/mcp",
        model_path="/default/models/openai/v1/chat/completions",
        managed_identity=True,
    )


@pytest.mark.parametrize(
    "section,field,value",
    [
        ("http", "defaultAction", "Allow"),
        ("http", "trafficInspection", "Partial"),
        ("http", "enforcementMode", "Audit"),
        ("tds", "defaultAction", "Allow"),
        ("transportRules", "defaultAction", "Allow"),
        (
            "transportRules",
            "rules",
            [{"action": "Allow", "protocol": "Tcp", "destination": "0.0.0.0/0", "port": 443}],
        ),
    ],
)
def test_effective_policy_must_not_silently_widen(section, field, value):
    expected = policy()
    sandbox = sandbox_spec()
    sandbox["egressPolicy"] = copy.deepcopy(expected)
    validate_isolation(sandbox, expected)
    sandbox["egressPolicy"][section][field] = value
    with pytest.raises(ValueError, match="policy differs"):
        validate_isolation(sandbox, expected)


@pytest.mark.parametrize("field", ["ports", "volumes", "connections", "credentialRefs"])
def test_no_exposed_ports_shared_storage_or_credential_bindings(field):
    sandbox = sandbox_spec()
    sandbox[field] = [{"unexpected": "binding"}]
    with pytest.raises(ValueError, match=field):
        validate_isolation(sandbox, deny_egress_policy())


def test_environment_cannot_smuggle_workload_credentials():
    sandbox = sandbox_spec()
    sandbox["environment"] = {"AZURE_CLIENT_SECRET": "synthetic-not-a-secret"}
    with pytest.raises(ValueError, match="environment"):
        validate_isolation(sandbox, deny_egress_policy())


@pytest.mark.parametrize("lifecycle", ["Main", "All", None])
def test_workload_cannot_inherit_group_credentials(lifecycle):
    sandbox = sandbox_spec()
    sandbox["identitySettings"][0]["lifecycle"] = lifecycle
    with pytest.raises(ValueError, match="identity tokens"):
        validate_isolation(sandbox, deny_egress_policy())


@pytest.mark.parametrize(
    "host,path,addresses",
    [
        ("*.ai.gateway.azure.com", "/default/toolservers/general/mcp", ["93.184.216.34"]),
        (HOST + ".example.com", "/default/toolservers/general/mcp", ["93.184.216.34"]),
        (HOST, "https://example.com/", ["93.184.216.34"]),
        (HOST, "/default/*", ["93.184.216.34"]),
        (HOST, "/default/../privileged/mcp", ["93.184.216.34"]),
        (HOST, "/default/%2e%2e/privileged/mcp", ["93.184.216.34"]),
        (HOST, "/default/toolservers/general/mcp", ["0.0.0.0/0"]),
        (HOST, "/default/toolservers/general/mcp", ["127.0.0.1"]),
        (HOST, "/default/toolservers/general/mcp", []),
    ],
)
def test_gateway_rules_reject_wildcards_aliases_and_unbounded_routes(host, path, addresses):
    with pytest.raises(ValueError):
        gateway_egress_policy(host, addresses=addresses, mcp_path=path)


def test_model_and_mcp_rules_are_distinct_and_credentials_stay_in_proxy():
    result = policy()
    mcp, model = result["http"]["rules"]
    assert mcp["match"]["path"] != model["match"]["path"]
    assert model["match"]["methods"] == ["POST"]
    assert "CONNECT" not in mcp["match"]["methods"]
    for rule in (mcp, model):
        assert rule["match"]["scheme"] == "https"
        header = rule["action"]["headers"][0]
        assert header["operation"] == "Set"
        assert "value" not in header
        assert header["valueRef"]["managedIdentityRef"]["resource"] == (
            "https://ai.gateway.azure.com"
        )
    serialized = json.dumps(result)
    assert "secretRef" not in serialized
    assert "api-key" not in serialized
    with pytest.raises(ValueError, match="must be distinct"):
        gateway_egress_policy(
            HOST,
            addresses=["93.184.216.34"],
            mcp_path="/same-route",
            model_path="/same-route",
        )


def test_conflicting_legacy_fields_and_policy_warnings_fail_closed():
    for change in (
        {"defaultAction": "Allow"},
        {"trafficInspection": "None"},
        {"enforcementMode": "Audit"},
        {"validationWarnings": [{"message": "Unenforced rule"}]},
    ):
        sandbox = sandbox_spec()
        sandbox["egressPolicy"].update(change)
        with pytest.raises(ValueError):
            validate_isolation(sandbox, deny_egress_policy())


def test_valid_configuration_does_not_hide_external_dns_resolution(monkeypatch, capsys):
    validate_isolation(sandbox_spec(), deny_egress_policy())
    hostname = "nonce.probe.example.com"
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *_: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    )
    exec(dns_probe_command(hostname)["args"][-1])
    response = {"status": 200, "body": {"exitCode": 0, "stdout": capsys.readouterr().out}}
    with pytest.raises(ValueError, match="STOP: external DNS resolved"):
        validate_dns_probe(response, hostname)


def test_negative_dns_probe_must_complete_and_match_the_query(monkeypatch, capsys):
    hostname = "nonce.probe.example.com"

    def denied(*_):
        raise socket.gaierror(socket.EAI_AGAIN, "DNS resolution unavailable")

    monkeypatch.setattr(socket, "getaddrinfo", denied)
    exec(dns_probe_command(hostname)["args"][-1])
    response = {"status": 200, "body": {"exitCode": 0, "stdout": capsys.readouterr().out}}
    validate_dns_probe(response, hostname)
    with pytest.raises(ValueError, match="does not match"):
        validate_dns_probe(response, "another.probe.example.com")
    response["body"]["exitCode"] = 1
    with pytest.raises(ValueError, match="did not complete"):
        validate_dns_probe(response, hostname)


@pytest.mark.parametrize("stdout", ["", "null", "[]", '{"hostname":"nonce.probe.example.com"}'])
def test_missing_or_malformed_dns_output_is_not_a_pass(stdout):
    with pytest.raises(ValueError):
        validate_dns_probe(
            {"status": 200, "body": {"exitCode": 0, "stdout": stdout}},
            "nonce.probe.example.com",
        )


def test_cli_persists_bypass_evidence_and_disposes_only_its_new_sandbox(
    monkeypatch, tmp_path, capsys
):
    calls = []
    hostname = "nonce.probe.example.com"
    output = tmp_path / "private-evidence.json"

    class Plane:
        def __init__(self, *_):
            pass

        def request(self, method, path, content=None):
            calls.append((method, path))
            if method == "POST" and path == "/sandboxes":
                body = {"id": "new-diagnostic-sandbox"}
                status = 201
            elif method == "GET" and path.endswith("new-diagnostic-sandbox"):
                body = sandbox_spec()
                status = 200
            elif path.endswith("/executeCommand"):
                body = {
                    "exitCode": 0,
                    "stdout": json.dumps(
                        {"hostname": hostname, "resolved": True, "addresses": ["93.184.216.34"]}
                    ),
                }
                status = 200
            else:
                body = {"value": []}
                status = 204 if method == "DELETE" else 200
            return {"status": status, "body": body}

    monkeypatch.setattr("tools.sandbox_isolation.SandboxPlane", Plane)
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *_: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "sandbox_isolation",
            "--endpoint",
            "https://management.example.azuredevcompute.io",
            "--subscription",
            "synthetic-subscription",
            "--resource-group",
            "synthetic-group",
            "--group",
            "synthetic-sandbox-group",
            "--output",
            str(output),
            "--create",
            "--dns-probe-hostname",
            hostname,
        ],
    )
    assert main() == 1
    evidence = json.loads(output.read_text())
    assert "external DNS resolved" in evidence["error"]
    assert evidence["full_isolation_verified"] is False
    assert evidence["records"][-2]["body"]["exitCode"] == 0
    assert calls[-1] == ("DELETE", "/sandboxes/new-diagnostic-sandbox")
    assert capsys.readouterr().err == ""


def test_authenticated_controller_does_not_follow_redirects():
    visited = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            visited.append(self.path)
            self.send_response(302)
            self.send_header("Location", "/credential-sink")
            self.end_headers()

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        request = urllib.request.Request(
            f"http://127.0.0.1:{server.server_port}/original",
            headers={"Authorization": "Bearer synthetic-test-token"},
        )
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.build_opener(NoRedirect()).open(request, timeout=5)
        assert error.value.code == 302
        assert visited == ["/original"]
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)
