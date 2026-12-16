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
    SandboxPlane,
    deny_egress_policy,
    dns_probe_command,
    gateway_egress_policy,
    main,
    responses_egress_policy,
    sandbox_spec,
    validate_dns_policy,
    validate_dns_probe,
    validate_isolation,
)

HOST = "synthetic.swedencentral-01.ai.gateway.azure.com"


def test_management_token_request_pins_the_supplied_subscription(monkeypatch):
    from types import SimpleNamespace

    commands = []

    def run(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(stdout='{"accessToken":"synthetic-unused-token"}')

    monkeypatch.setattr("tools.sandbox_isolation.subprocess.run", run)
    SandboxPlane(
        "https://management.synthetic.azuredevcompute.io",
        "synthetic-subscription",
        "synthetic-group",
        "synthetic-sandbox",
    )
    command = commands[0]
    assert command[command.index("--subscription") + 1] == "synthetic-subscription"


def dns_configuration():
    policy_id = "/synthetic/providers/Microsoft.Network/dnsResolverPolicies/boundary"
    vnet_id = "/synthetic/providers/Microsoft.Network/virtualNetworks/sandbox"
    lists, rules = [], []
    for action, priority, domains in [("Allow", 100, [HOST]), ("Block", 200, ["."])]:
        list_id = "/synthetic/domainLists/" + action
        lists.append(
            {"id": list_id, "properties": {"domains": domains, "provisioningState": "Succeeded"}}
        )
        rules.append(
            {
                "id": policy_id + "/dnsSecurityRules/" + action,
                "properties": {
                    "action": {"actionType": action},
                    "priority": priority,
                    "dnsSecurityRuleState": "Enabled",
                    "provisioningState": "Succeeded",
                    "dnsResolverDomainLists": [{"id": list_id}],
                },
            }
        )
    return {
        "vnet_id": vnet_id,
        "gateway_names": [HOST],
        "domain_lists": lists,
        "rules": rules,
        "link": {
            "id": policy_id + "/virtualNetworkLinks/sandbox",
            "properties": {
                "virtualNetwork": {"id": vnet_id},
                "provisioningState": "Succeeded",
            },
        },
    }


def test_controlled_dns_requires_exact_gateway_and_explicit_cname_allowlist():
    config = dns_configuration()
    validate_dns_policy(**config)
    cname = "synthetic.apps.swedencentral.adcapps.io"
    config["domain_lists"][0]["properties"]["domains"].append(cname)
    with pytest.raises(ValueError, match="exactly"):
        validate_dns_policy(**config)
    config["gateway_names"].append(cname)
    validate_dns_policy(**config)
    config["domain_lists"][0]["properties"]["domains"] = [HOST + ".", cname + "."]
    validate_dns_policy(**config)


@pytest.mark.parametrize(
    "change",
    [
        "wrong-vnet",
        "pending-link",
        "wrong-policy",
        "disabled",
        "wide-domain",
        "no-root-block",
        "missing-list",
        "pending-list",
        "remote-list",
        "reversed-priority",
        "extra-rule",
    ],
)
def test_dns_boundary_rejects_unlinked_incomplete_or_widened_policy(change):
    config = dns_configuration()
    if change == "wrong-vnet":
        config["link"]["properties"]["virtualNetwork"]["id"] += "-other"
    elif change == "pending-link":
        config["link"]["properties"]["provisioningState"] = "Updating"
    elif change == "wrong-policy":
        config["rules"][0]["id"] = "/another/dnsSecurityRules/Allow"
    elif change == "disabled":
        config["rules"][1]["properties"]["dnsSecurityRuleState"] = "Disabled"
    elif change == "wide-domain":
        config["domain_lists"][0]["properties"]["domains"].append("azure.com")
    elif change == "no-root-block":
        config["domain_lists"][1]["properties"]["domains"] = ["example.com"]
    elif change == "missing-list":
        config["domain_lists"].pop()
    elif change == "pending-list":
        config["domain_lists"][1]["properties"]["provisioningState"] = "Updating"
    elif change == "remote-list":
        config["domain_lists"][0]["properties"]["domainsUrl"] = "https://untrusted.example/domains"
    elif change == "reversed-priority":
        config["rules"][0]["properties"]["priority"] = 300
    elif change == "extra-rule":
        config["rules"].append(copy.deepcopy(config["rules"][0]))
    with pytest.raises(ValueError):
        validate_dns_policy(**config)


def policy():
    return responses_egress_policy(
        HOST,
        addresses=["93.184.216.34"],
        mcp_path="/default/toolservers/general/mcp",
    )


def test_responses_reference_policy_replaces_only_the_exact_model_path():
    current = policy()
    previous = gateway_egress_policy(
        HOST,
        addresses=["93.184.216.34"],
        mcp_path="/default/toolservers/general/mcp",
        model_path="/default/models/openai/v1/chat/completions",
        managed_identity=True,
    )
    model = next(rule for rule in current["http"]["rules"] if rule["name"] == "model")
    assert model["match"]["path"] == "/default/models/openai/v1/responses"
    assert model["match"]["methods"] == ["POST"]
    model["match"]["path"] = "/default/models/openai/v1/chat/completions"
    assert current == previous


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


def test_preview_read_model_requires_trusted_fresh_creation_evidence():
    request = sandbox_spec()
    readback = copy.deepcopy(request)
    del readback["environment"]
    with pytest.raises(ValueError, match="environment"):
        validate_isolation(readback, deny_egress_policy())
    validate_isolation(readback, deny_egress_policy(), creation_request=request)
    request["environment"] = {"AZURE_CLIENT_SECRET": "synthetic-not-a-secret"}
    with pytest.raises(ValueError, match="environment"):
        validate_isolation(readback, deny_egress_policy(), creation_request=request)
    readback["environment"] = request["environment"]
    with pytest.raises(ValueError, match="environment"):
        validate_isolation(readback, deny_egress_policy(), creation_request=sandbox_spec())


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


@pytest.mark.parametrize("environment_returned", [True, False])
def test_cli_persists_bypass_evidence_and_disposes_only_its_new_sandbox(
    monkeypatch, tmp_path, capsys, environment_returned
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
                assert content["vnetConnectionName"] == "controlled"
                body = {"id": "new-diagnostic-sandbox"}
                status = 201
            elif method == "GET" and path.endswith("new-diagnostic-sandbox"):
                body = sandbox_spec()
                body["id"] = "new-diagnostic-sandbox"
                body["vnetConnectionName"] = "controlled"
                if not environment_returned:
                    del body["environment"]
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
            "--vnet-connection",
            "controlled",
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


@pytest.mark.parametrize(
    "change,error",
    [
        ({"id": "another-sandbox"}, "different sandbox"),
        ({"vnetConnectionName": "uncontrolled"}, "VNet connection differs"),
    ],
)
def test_cli_rejects_mismatched_fresh_guest_or_vnet(monkeypatch, tmp_path, change, error):
    class Plane:
        def __init__(self, *_):
            pass

        def request(self, method, path, content=None):
            if method == "POST" and path == "/sandboxes":
                body = {"id": "fresh"}
            elif method == "GET" and path == "/sandboxes/fresh":
                body = {
                    **sandbox_spec(),
                    "id": "fresh",
                    "vnetConnectionName": "controlled",
                    **change,
                }
            else:
                assert not path.endswith("/executeCommand")
                body = {"value": []}
            return {"status": 201 if method == "POST" else 200, "body": body}

    monkeypatch.setattr("tools.sandbox_isolation.SandboxPlane", Plane)
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *_: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    )
    output = tmp_path / "evidence.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "sandbox_isolation",
            "--endpoint",
            "https://management.example.azuredevcompute.io",
            "--subscription",
            "synthetic",
            "--resource-group",
            "synthetic",
            "--group",
            "synthetic",
            "--output",
            str(output),
            "--create",
            "--vnet-connection",
            "controlled",
            "--dns-probe-hostname",
            "nonce.probe.example.com",
        ],
    )
    assert main() == 1
    assert error in json.loads(output.read_text())["error"]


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
