import argparse
import json
import os
from pathlib import Path

from adapters.freehand.client import GatewayClient, GatewayError, request_lease


def main():
    parser = argparse.ArgumentParser(
        description="Registry metadata and leased MCP from bash",
        epilog=(
            "Invocation: agent-boundary call CAPABILITY_ID --scope SCOPE --version VERSION "
            "--arguments JSON [--lease-file LEASE_FILE]. "
            "Use the exact id, scope and version returned by discover. "
            "A lease file overrides the external trusted-controller handoff."
        ),
    )
    parser.add_argument("--config", type=Path, default=os.environ.get("AGENT_BOUNDARY_CONFIG"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("discover", help="List policy-filtered capability metadata")
    invoke = commands.add_parser("call", help="Invoke an exact registry capability")
    invoke.add_argument("capability")
    invoke.add_argument("--scope", required=True)
    invoke.add_argument("--version", required=True)
    invoke.add_argument("--arguments", required=True, help="Business arguments as a JSON object")
    invoke.add_argument(
        "--lease-file",
        type=Path,
        help="Use this lease file instead of the trusted-controller handoff",
    )
    args = parser.parse_args()
    if args.config is None:
        parser.error("--config or AGENT_BOUNDARY_CONFIG is required")
    try:
        config = json.loads(args.config.read_text())
        client = GatewayClient(config)
        if args.command == "discover":
            result = client.discover()
        else:
            arguments = json.loads(args.arguments)
            lease = args.lease_file.read_text().strip() if args.lease_file else None
            if lease is None and config.get("lease_mailbox"):
                lease = request_lease(
                    Path(config["lease_mailbox"]),
                    args.capability,
                    args.scope,
                    args.version,
                    arguments,
                )
            result = client.call(args.capability, args.scope, args.version, arguments, lease=lease)
        print(json.dumps(result))
        return 0
    except (GatewayError, ValueError, OSError):
        print(json.dumps({"error": "Request denied or unavailable; no success is claimed"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
