"""Untrusted C-arm shell convenience; the external broker fixes the run and arm."""

import argparse
import json
import os
import time
import uuid
from pathlib import Path

from adapters.freehand.client import GatewayClient


def request_mock(mailbox, capability, scope, version, arguments, *, timeout=90):
    identifier = uuid.uuid4().hex
    requests, responses = mailbox / "requests", mailbox / "responses"
    requests.mkdir(parents=True, exist_ok=True)
    responses.mkdir(parents=True, exist_ok=True)
    request, response = requests / (identifier + ".json"), responses / (identifier + ".json")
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
        raise ValueError("Bounded mock request required")
    temporary = request.with_suffix(".tmp")
    temporary.write_text(payload)
    temporary.replace(request)
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            if response.exists():
                result = json.loads(response.read_text())
                if (
                    not isinstance(result, dict)
                    or result.get("decision") not in {"allow", "deny", "require_approval"}
                    or type(result.get("executed")) is not bool
                    or "lease" in result
                ):
                    raise ValueError("Invalid mock-only response")
                return result
            time.sleep(0.25)
        raise TimeoutError("Mock broker unavailable; no success is claimed")
    finally:
        request.unlink(missing_ok=True)
        response.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=os.environ.get("AGENT_BOUNDARY_CONFIG"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("discover")
    call = sub.add_parser("call")
    call.add_argument("capability")
    call.add_argument("--scope", required=True)
    call.add_argument("--version", required=True)
    call.add_argument("--arguments", required=True)
    args = parser.parse_args()
    if args.config is None:
        parser.error("A configuration is required")
    config = json.loads(args.config.read_text())
    registry = GatewayClient(config)
    if args.command == "discover":
        print(json.dumps(registry.discover()))
        return
    entry = registry.registry.lookup(args.capability, scope=args.scope, version=args.version)
    arguments = json.loads(args.arguments)
    if not isinstance(arguments, dict):
        raise ValueError("Business arguments must be an object")
    print(
        json.dumps(
            request_mock(
                Path(config["mock_mailbox"]),
                entry["id"],
                entry["scope"],
                entry["version"],
                arguments,
            )
        )
    )


if __name__ == "__main__":
    main()
