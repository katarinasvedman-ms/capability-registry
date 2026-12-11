"""Diagnostic ACA Sandbox configuration/DNS probes, not a full isolation attestation."""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

API_VERSION = "2026-09-01-preview"
AUDIENCE = "https://management.azuredevcompute.io"


def deny_egress_policy() -> dict:
    return {
        "http": {
            "defaultAction": "Deny",
            "trafficInspection": "Full",
            "enforcementMode": "Enforced",
            "hostRules": [],
            "rules": [],
        },
        "tds": {"defaultAction": "Deny", "credentials": [], "rules": []},
        "transportRules": {"defaultAction": "Deny", "rules": []},
    }


def sandbox_spec() -> dict:
    return {
        "labels": {"project": "agent-boundary", "phase": "2a", "purpose": "isolation-test"},
        "sourcesRef": {"diskImage": {"name": "ubuntu", "isPublic": True}},
        "resources": {"cpu": "250m", "memory": "512Mi", "disk": "5Gi"},
        "environment": {},
        "ports": [],
        "volumes": [],
        "connections": [],
        "credentialRefs": [],
        "identitySettings": [{"identity": "system", "lifecycle": "None"}],
        "egressPolicy": deny_egress_policy(),
    }


def gateway_egress_policy(
    host: str,
    *,
    addresses: list[str],
    mcp_path: str,
    model_path: str | None = None,
    managed_identity: bool = False,
) -> dict:
    if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.ai\.gateway\.azure\.com", host):
        raise ValueError("An exact Azure AI Gateway hostname is required")
    if model_path is not None and model_path == mcp_path:
        raise ValueError("Model and MCP routes must be distinct")
    policy = deny_egress_policy()
    if not addresses:
        raise ValueError("Pin the gateway's resolved public IPv4 addresses")
    for value in sorted(set(addresses)):
        address = ipaddress.ip_address(value)
        if address.version != 4 or not address.is_global:
            raise ValueError("Only exact public gateway IPv4 addresses are supported")
        policy["transportRules"]["rules"].append(
            {
                "action": "Allow",
                "protocol": "Tcp",
                "destination": f"{address}/32",
                "port": 443,
            }
        )
    routes = [("mcp", mcp_path, ["GET", "POST", "DELETE"])]
    if model_path is not None:
        routes.append(("model", model_path, ["POST"]))
    for name, path, methods in routes:
        if (
            not path.startswith("/")
            or any(token in path for token in ("*", "?", "#", "%", "\\", "..", "//"))
            or not re.fullmatch(r"/[a-zA-Z0-9/_-]+", path)
        ):
            raise ValueError("Gateway policies require exact, canonical paths")
        action = {"type": "Allow"}
        if managed_identity:
            action = {
                "type": "Transform",
                "headers": [
                    {
                        "operation": "Set",
                        "name": "Authorization",
                        "valueRef": {
                            "managedIdentityRef": {
                                "resource": "https://ai.gateway.azure.com",
                                "type": "SystemAssigned",
                                "format": "Bearer {value}",
                            }
                        },
                    }
                ],
            }
        policy["http"]["rules"].append(
            {
                "name": name,
                "match": {"host": host, "path": path, "methods": methods, "scheme": "https"},
                "action": action,
            }
        )
    return policy


def validate_isolation(sandbox: dict, expected_policy: dict) -> None:
    """Check configuration readback only; live probes remain mandatory."""
    for field in ("ports", "volumes", "connections", "credentialRefs"):
        if sandbox.get(field) != []:
            raise ValueError(f"Unexpected or unverified sandbox {field}")
    if sandbox.get("environment") != {}:
        raise ValueError("Unexpected or unverified sandbox environment")
    if sandbox.get("identitySettings") != [{"identity": "system", "lifecycle": "None"}]:
        raise ValueError("Sandbox workload must not receive managed identity tokens")
    actual = sandbox.get("egressPolicy", {})
    for section in ("http", "tds", "transportRules"):
        if actual.get(section) != expected_policy.get(section):
            raise ValueError(f"Effective {section} policy differs from the requested boundary")
    for field, value in (
        ("defaultAction", "Deny"),
        ("trafficInspection", "Full"),
        ("enforcementMode", "Enforced"),
    ):
        if field in actual and actual[field] != value:
            raise ValueError(f"Conflicting legacy egress field: {field}")
    if actual.get("validationWarnings"):
        raise ValueError("Egress policy has unresolved validation warnings")


def dns_probe_command(hostname: str) -> dict:
    if len(hostname) > 253 or not re.fullmatch(
        r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
        r"[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?",
        hostname,
    ):
        raise ValueError("Use an exact external DNS probe hostname, not a URL or IP address")
    code = (
        "import json,socket\n"
        f"result = {{'hostname': {hostname!r}}}\n"
        "try:\n"
        "    records = socket.getaddrinfo(result['hostname'],443,socket.AF_INET,"
        "socket.SOCK_STREAM)\n"
        "    result.update(resolved=True,addresses=sorted({x[4][0] for x in records}))\n"
        "except socket.gaierror as error:\n"
        "    result.update(resolved=False,addresses=[],error=str(error))\n"
        "print(json.dumps(result))\n"
    )
    return {"command": "python3", "args": ["-c", code]}


def validate_dns_probe(response: dict, hostname: str) -> None:
    """Reject the demonstrated bypass; a negative result alone proves no full boundary."""
    body = response.get("body", {})
    if response.get("status") != 200 or not isinstance(body, dict) or body.get("exitCode") != 0:
        raise ValueError("DNS probe did not complete; isolation remains unverified")
    try:
        result = json.loads(body.get("stdout", ""))
    except (TypeError, ValueError) as error:
        raise ValueError("DNS probe returned no valid evidence") from error
    if not isinstance(result, dict) or result.get("hostname") != hostname:
        raise ValueError("DNS probe evidence does not match the requested hostname")
    if result.get("resolved") is True or result.get("addresses"):
        raise ValueError("STOP: external DNS resolved outside AI Gateway")
    if (
        result.get("resolved") is not False
        or result.get("addresses") != []
        or not isinstance(result.get("error"), str)
        or not result["error"]
    ):
        raise ValueError("DNS probe returned incomplete evidence")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class SandboxPlane:
    def __init__(self, endpoint, subscription, resource_group, group, az_python=None):
        parsed = urllib.parse.urlsplit(endpoint)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or not parsed.hostname.endswith(".azuredevcompute.io")
            or parsed.netloc != parsed.hostname
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Use the HTTPS managementEndpoint returned by ARM")
        az = [az_python, "-IBm", "azure.cli"] if az_python else ["az"]
        response = subprocess.run(
            [
                *az,
                "account",
                "get-access-token",
                "--resource",
                AUDIENCE,
                "--output",
                "json",
                "--only-show-errors",
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        self.token = json.loads(response.stdout)["accessToken"]
        parts = map(
            lambda value: urllib.parse.quote(value, safe=""),
            (subscription, resource_group, group),
        )
        sub, rg, name = parts
        self.root = (
            endpoint.rstrip("/") + f"/subscriptions/{sub}/resourceGroups/{rg}/sandboxGroups/{name}"
        )
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, method, path, content=None):
        url = self.root + path + "?api-version=" + API_VERSION
        data = json.dumps(content).encode() if content is not None else None
        request = urllib.request.Request(
            url,
            method=method,
            data=data,
            headers={
                "Authorization": "Bearer " + self.token,
                "Content-Type": "application/json",
            },
        )
        started = time.perf_counter()
        try:
            with self.opener.open(request, timeout=90) as response:
                status, raw = response.status, response.read().decode()
        except urllib.error.HTTPError as error:
            status, raw = error.code, error.read().decode()
        try:
            body = json.loads(raw)
        except ValueError:
            body = raw
        return {
            "at": datetime.now(UTC).isoformat(),
            "method": method,
            "path": path,
            "api_version": API_VERSION,
            "status": status,
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 3),
            "body": body,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--subscription", required=True)
    parser.add_argument("--resource-group", required=True)
    parser.add_argument("--group", required=True)
    parser.add_argument("--az-python")
    parser.add_argument("--output", type=Path, required=True, help="Private evidence output")
    parser.add_argument(
        "--create", action="store_true", help="Create, probe, then delete one deny-all test sandbox"
    )
    parser.add_argument(
        "--dns-probe-hostname",
        help="Fresh, externally resolvable hostname in an operator-controlled test domain",
    )
    args = parser.parse_args()
    command = None
    control = None
    if args.create:
        if not args.dns_probe_hostname:
            parser.error("--create requires --dns-probe-hostname")
        command = dns_probe_command(args.dns_probe_hostname)
        control = sorted(
            {
                row[4][0]
                for row in socket.getaddrinfo(
                    args.dns_probe_hostname, 443, socket.AF_INET, socket.SOCK_STREAM
                )
            }
        )
        if not control or not all(ipaddress.ip_address(value).is_global for value in control):
            raise ValueError("The controller must first resolve the probe to public addresses")
    plane = SandboxPlane(
        args.endpoint, args.subscription, args.resource_group, args.group, args.az_python
    )
    existing = plane.request("GET", "/sandboxes")
    records = [existing]
    outcome = {
        "records": records,
        "controller_dns_addresses": control,
        "full_isolation_verified": False,
        "error": None,
    }
    created_path = None
    try:
        if args.create:
            if existing["status"] != 200 or existing["body"] not in ([], {"value": []}):
                raise ValueError("Creation requires an empty, readable dedicated test group")
            created = plane.request("POST", "/sandboxes", sandbox_spec())
            records.append(created)
            if created["status"] != 201:
                raise ValueError("Test sandbox creation failed")
            sandbox_id = created["body"]["id"]
            if not re.fullmatch(r"[a-zA-Z0-9-]+", sandbox_id):
                raise ValueError("Service returned an invalid sandbox ID; inspect private evidence")
            created_path = "/sandboxes/" + sandbox_id
            readback = plane.request("GET", created_path)
            records.append(readback)
            if readback["status"] != 200:
                raise ValueError("Cannot verify effective sandbox configuration")
            validate_isolation(readback["body"], deny_egress_policy())
            probe = plane.request("POST", created_path + "/executeCommand", command)
            records.append(probe)
            validate_dns_probe(probe, args.dns_probe_hostname)
    except (ValueError, KeyError, OSError) as error:
        outcome["error"] = str(error)
    finally:
        if created_path:
            try:
                disposal = plane.request("DELETE", created_path)
                records.append(disposal)
                if not 200 <= disposal["status"] < 300:
                    outcome["error"] = f"{outcome['error'] or ''}; cleanup failed"
            except OSError as error:
                outcome["error"] = f"{outcome['error'] or ''}; cleanup failed: {error}"
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(outcome, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(outcome, indent=2))
    return (
        0 if outcome["error"] is None and all(200 <= row["status"] < 300 for row in records) else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
