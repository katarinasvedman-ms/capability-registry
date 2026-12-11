from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from adapters.core import Registry
from capability_registry import binding_key
from tools.sandbox_isolation import NoRedirect


class GatewayError(ValueError):
    pass


class GatewayClient:
    """Untrusted shell convenience, never an authorization boundary."""

    def __init__(self, config: dict, *, opener=None):
        parsed = urllib.parse.urlsplit(config["gateway_url"])
        if (
            parsed.scheme != "https"
            or not re.fullmatch(
                r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.ai\.gateway\.azure\.com", parsed.hostname or ""
            )
            or parsed.netloc != parsed.hostname
            or not re.fullmatch(r"/[a-zA-Z0-9_-]+/toolservers/[a-zA-Z0-9_-]+/mcp", parsed.path)
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("An exact HTTPS Azure AI Gateway MCP endpoint is required")
        self.config = config
        self.registry = Registry(config["catalog"], config["bindings"], None, lambda _: None)
        self.opener = opener or urllib.request.build_opener(NoRedirect())

    def discover(self):
        return self.registry.list()

    def call(self, capability, scope, version, arguments, *, lease=None):
        entry = self.registry.lookup(capability, scope=scope, version=version)
        if not isinstance(arguments, dict) or "_capability_lease" in arguments:
            raise ValueError("Use business arguments only")
        message = {
            "jsonrpc": "2.0",
            "id": uuid.uuid4().hex,
            "method": "tools/call",
            "params": {
                "name": self.config["wire_names"][binding_key(entry)],
                "arguments": {**arguments, **({"_capability_lease": lease} if lease else {})},
            },
        }
        request = urllib.request.Request(
            self.config["gateway_url"],
            data=json.dumps(message, separators=(",", ":"), allow_nan=False).encode(),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
            },
            method="POST",
        )
        try:
            with self.opener.open(request, timeout=40) as response:
                payload = json.load(response)
        except urllib.error.HTTPError as error:
            raise GatewayError(f"Gateway refused the request (HTTP {error.code})") from None
        except ValueError:
            raise GatewayError("Gateway returned an invalid response") from None
        if (
            not isinstance(payload, dict)
            or payload.get("jsonrpc") != "2.0"
            or payload.get("id") != message["id"]
        ):
            raise GatewayError("Gateway returned an invalid response")
        result = payload.get("result")
        if (
            "error" in payload
            or not isinstance(result, dict)
            or result.get("isError")
            or not isinstance(result.get("content"), list)
        ):
            raise GatewayError("Gateway rejected the call; no success is claimed")
        return result


def request_lease(mailbox: Path, capability, scope, version, arguments, *, timeout=45):
    """Ask the external trusted controller for a lease, not credentials or approval authority."""
    identifier = uuid.uuid4().hex
    requests, responses = mailbox / "requests", mailbox / "responses"
    requests.mkdir(parents=True, exist_ok=True)
    responses.mkdir(parents=True, exist_ok=True)
    request = requests / (identifier + ".json")
    response = responses / (identifier + ".json")
    payload = json.dumps(
        {
            "request_id": identifier,
            "capability_id": capability,
            "scope": scope,
            "version": version,
            "arguments": arguments,
        },
        allow_nan=False,
    )
    if len(payload.encode()) > 16000:
        raise ValueError("Lease request exceeds the bounded handoff size")
    temporary = request.with_suffix(".tmp")
    fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        file.write(payload)
    temporary.replace(request)
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            if response.exists():
                value = json.loads(response.read_text())
                token = value.get("lease") if isinstance(value, dict) else None
                if not isinstance(token, str) or not token or len(token) > 16000:
                    raise GatewayError("Trusted issuer did not grant an exact-call lease")
                return token
            time.sleep(0.25)
        raise GatewayError("Lease authority unavailable; no call dispatched")
    finally:
        request.unlink(missing_ok=True)
        response.unlink(missing_ok=True)
