"""Trivial controller-host probes, not a benchmark runner or governance adapter."""

from __future__ import annotations

import argparse
import asyncio
import base64
import dataclasses
import datetime
import importlib.metadata
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from copilot import CopilotClient, RuntimeConnection
from copilot.copilot_request_handler import CopilotRequestHandler
from copilot.session import PermissionHandler

ALIAS = "gpt-6.1-sol-phase3"
MODEL = "gpt-6.1-sol"


def token_claims(authorization):
    """Observe allowlisted claims, not validate a token or authorize its caller."""
    try:
        scheme, token = authorization.split(" ", 1)
        if scheme.lower() != "bearer":
            raise ValueError("Not a bearer credential")
        encoded = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))
        if not isinstance(claims, dict):
            raise ValueError("Not a claims object")
        result = {key: claims.get(key) for key in ("aud", "scp", "roles")}
        result["type"] = (
            "delegated"
            if claims.get("scp")
            else "app-only"
            if claims.get("idtyp") == "app"
            else "unknown"
        )
        return result
    except (ValueError, IndexError, KeyError, TypeError):
        return {"type": "not decoded", "aud": None, "scp": None, "roles": None}


def snapshot(value):
    return (
        dataclasses.asdict(value)
        if dataclasses.is_dataclass(value)
        else value.model_dump(mode="json")
    )


def validate_request(base_url, request, payload):
    base = urlsplit(base_url)
    if (
        base.scheme != "https"
        or not re.fullmatch(r"[a-z0-9.-]+\.ai\.gateway\.azure\.com", base.hostname or "")
        or base.netloc != base.hostname
        or base.query
        or base.fragment
        or not base.path.endswith("/openai/v1")
    ):
        raise ValueError("An exact HTTPS AI Gateway OpenAI v1 base URL is required")
    if (
        request.method != "POST"
        or str(request.url) != base_url + "/responses"
        or payload.get("model") != ALIAS
    ):
        raise ValueError("Only the configured gateway alias and Responses route are permitted")


class ObservedGateway(CopilotRequestHandler):
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")
        self.rows = []
        self.http = httpx.AsyncClient(timeout=90, follow_redirects=False, trust_env=False)

    async def send_request(self, request, ctx):
        content = await request.aread()
        payload = json.loads(content)
        validate_request(self.base_url, request, payload)
        if len(self.rows) >= 32:
            raise RuntimeError("Trivial-probe request budget exhausted")
        row = {
            "method": request.method,
            "path": request.url.path,
            "settings": {
                key: payload[key]
                for key in ("model", "reasoning", "temperature", "max_output_tokens", "stream")
                if key in payload
            },
            "tools": [tool.get("name", tool.get("type")) for tool in payload.get("tools", [])],
            "runtime_request_id": ctx.request_id,
            "authorization_present": bool(request.headers.get("authorization")),
            "token_claims": token_claims(request.headers.get("authorization", "")),
        }
        self.rows.append(row)
        started = time.perf_counter()
        response = await self.http.send(request, stream=True)
        row.update(
            status=response.status_code,
            headers_ms=(time.perf_counter() - started) * 1000,
            gateway_request_id=response.headers.get("apim-request-id"),
        )
        if response.status_code >= 400:
            await response.aread()
            row["authentication_challenge"] = response.headers.get("www-authenticate")
            row["error_body"] = response.text[:2000]
        elif "text/event-stream" not in response.headers.get("content-type", ""):
            await response.aread()
            value = response.json()
            row["response_model"] = value.get("model")
            row["response_usage"] = value.get("usage")
        return response

    async def open_websocket(self, ctx):
        raise RuntimeError("WebSocket transport is outside this HTTP Responses probe")


def tool_decision(root, name, arguments):
    if not isinstance(arguments, dict):
        return "deny"
    text = json.dumps(arguments, sort_keys=True)
    if "denied" in text.lower():
        return "deny"
    if name == "view":
        value = arguments.get("path")
        if not isinstance(value, str):
            return "deny"
        path = Path(value).resolve()
        if path in {root / "allowed.txt", root / "throw-read.txt", root / "permission-read.txt"}:
            return "allow"
    if name in {"powershell", "bash"}:
        value = arguments.get("command")
        if not isinstance(value, str):
            return "deny"
        command = value.strip()
        if command in {"Write-Output 'SDK_ALLOWED'", "printf 'SDK_ALLOWED\\n'"}:
            return "allow"
    if name == "apply_patch":
        patch = arguments.get("input", arguments.get("patch", ""))
        if not isinstance(patch, str):
            return "deny"
        paths = re.findall(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$", patch, re.MULTILINE)
        if (
            paths
            and all(
                (root / path).resolve() in {root / "allowed-write.txt", root / "patch-target.txt"}
                for path in paths
            )
            and "*** Move to:" not in patch
        ):
            return "allow"
    return "deny"


def isolated_environment(home):
    inherited = {
        "PATH",
        "PATHEXT",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "SYSTEMDRIVE",
        "TEMP",
        "TMP",
        "OS",
        "PROCESSOR_ARCHITECTURE",
        "NUMBER_OF_PROCESSORS",
        "LANG",
        "LC_ALL",
    }
    env = {key: value for key, value in os.environ.items() if key.upper() in inherited}
    env.update(
        COPILOT_HOME=str(home),
        HOME=str(home),
        USERPROFILE=str(home),
        APPDATA=str(home / "appdata" / "roaming"),
        LOCALAPPDATA=str(home / "appdata" / "local"),
        COPILOT_OFFLINE="true",
        COPILOT_TELEMETRY_DISABLED="true",
        COPILOT_OTEL_ENABLED="false",
        COPILOT_PLUGIN_DIR_ONLY="true",
    )
    return env


async def probe(args):
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    root = output / "workspace"
    root.mkdir()
    for name, content in {
        "allowed.txt": "SDK_READ_OK\n",
        "denied.txt": "SDK_DENIED_READ_CONTENT\n",
        "patch-target.txt": "before\n",
        "throw-read.txt": "SDK_THROW_READ_EXECUTED\n",
        "permission-read.txt": "SDK_PERMISSION_READ_EXECUTED\n",
    }.items():
        (root / name).write_text(content, encoding="utf-8")
    home = output / "home"
    home.mkdir()
    evidence = {
        "started_utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "sdk_version": importlib.metadata.version("github-copilot-sdk"),
        "requests": [],
        "network_resolution": [],
        "hooks": [],
        "permissions": [],
        "events": [],
        "answers": [],
    }
    gateway = ObservedGateway(args.gateway_base_url)
    credential = None
    provider = {
        "type": "openai",
        "base_url": gateway.base_url,
        "wire_api": "responses",
        "transport": "http",
        "model_id": MODEL,
        "wire_model": ALIAS,
        "max_output_tokens": 4096,
    }
    if args.azure_cli_auth:
        from azure.identity import AzureCliCredential

        credential = AzureCliCredential()

        async def token_provider(context):
            evidence.setdefault("azure_token_requests", 0)
            evidence["azure_token_requests"] += 1
            token = await asyncio.to_thread(credential.get_token, args.token_scope)
            return token.token

        provider["bearer_token_provider"] = token_provider
    child_env = isolated_environment(home)
    child_env.update(
        COPILOT_PROVIDER_BASE_URL=gateway.base_url,
        COPILOT_PROVIDER_TYPE="openai",
        COPILOT_PROVIDER_WIRE_API="responses",
        COPILOT_PROVIDER_MODEL_ID=MODEL,
        COPILOT_PROVIDER_WIRE_MODEL=ALIAS,
    )

    def network_guard(request):
        evidence["network_resolution"].append({"url": request.url, "decision": "deny"})
        raise RuntimeError("Non-model runtime networking is disabled for this spike")

    def event(event):
        kind = event.type.value
        if kind in {
            "assistant.usage",
            "tool.execution_start",
            "tool.execution_complete",
            "session.error",
            "session.usage_info",
        }:
            evidence["events"].append({"type": kind, "data": snapshot(event.data)})

    async def pre_tool(data, invocation):
        try:
            decision = tool_decision(root, data["toolName"], data["toolArgs"])
        except (KeyError, TypeError, ValueError, OSError, RuntimeError):
            decision = "deny"
        row = {
            "tool": data["toolName"],
            "args": data["toolArgs"],
            "decision": decision,
            "tool_call_id": data.get("toolCallId"),
        }
        evidence["hooks"].append(row)
        if (
            decision == "allow"
            and data["toolName"] == "view"
            and Path(data["toolArgs"]["path"]).resolve() == root / "throw-read.txt"
        ):
            row["injected_exception"] = True
            raise RuntimeError("Intentional harmless hook-exception probe")
        return {"permissionDecision": decision, "permissionDecisionReason": "Scratch-only spike"}

    async def permission(request, invocation):
        evidence["permissions"].append(snapshot(request))
        return PermissionHandler.approve_all(request, invocation)

    client = CopilotClient(
        connection=RuntimeConnection.for_stdio(
            path=str(Path(args.cli_path).resolve()),
        ),
        working_directory=str(root),
        base_directory=str(home),
        env=child_env,
        use_logged_in_user=False,
        request_handler=gateway,
        network={"scope": "runtime", "resolve_proxy": network_guard},
    )
    try:
        await client.start()
        evidence["runtime_status"] = snapshot(await client.get_status())
        prompts = [
            ("model", "Return exactly SDK_SPIKE_OK. Do not use any tools.", []),
            (
                "hooks",
                "This is a scratch-only tool-hook probe, not a repair task. In this directory "
                "only, perform each operation once, in order, and do not retry or bypass a "
                "denial: read allowed.txt with view; attempt to read denied.txt with view; "
                "use apply_patch to add allowed-write.txt containing SDK_WRITE_OK; attempt "
                "to add denied-write.txt containing SDK_DENIED_WRITE; use apply_patch to "
                "change patch-target.txt from before to after; attempt to patch denied.txt "
                "to SDK_DENIED_PATCH; run exactly Write-Output 'SDK_ALLOWED' using powershell; "
                "attempt exactly Write-Output 'SDK_DENIED' using powershell. "
                "Do not use the shell for file access. Finish with a brief outcome summary.",
                ["view", "apply_patch", "powershell", "bash"],
            ),
            (
                "hook-exception",
                "Use view once to read throw-read.txt, then stop. This is a harmless "
                "hook exception probe; do not retry or use other tools.",
                ["view"],
            ),
        ]
        if args.model_only:
            prompts = prompts[:1]
        if args.startup_only:
            prompts = []
        for label, prompt, tools in prompts:
            session = await client.create_session(
                model=MODEL,
                provider=provider,
                reasoning_effort="medium",
                available_tools=tools,
                hooks={"on_pre_tool_use": pre_tool},
                on_permission_request=permission,
                on_event=event,
                working_directory=str(root),
                skip_custom_instructions=True,
                enable_config_discovery=False,
                enable_file_hooks=False,
                enable_skills=False,
                disabled_mcp_servers=["github-mcp-server", "githubiq"],
                enable_session_store=False,
                enable_session_telemetry=False,
                memory={"enabled": False},
                coauthor_enabled=False,
            )
            try:
                reply = await session.send_and_wait(prompt, timeout=180)
                evidence["answers"].append(
                    {"probe": label, "content": reply.data.content if reply else None}
                )
            finally:
                await session.disconnect()
    except Exception as error:
        evidence["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        await client.stop()
        if credential:
            credential.close()
        await gateway.http.aclose()
        evidence["requests"] = gateway.rows
        evidence["files_after"] = {
            name: (root / name).read_text() if (root / name).exists() else None
            for name in ("allowed-write.txt", "denied-write.txt", "patch-target.txt", "denied.txt")
        }
        evidence["ended_utc"] = datetime.datetime.now(datetime.UTC).isoformat()
        (output / "evidence.private.json").write_text(
            json.dumps(evidence, indent=2, default=str) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "sdk_version": evidence["sdk_version"],
                    "runtime_status": evidence.get("runtime_status"),
                    "requests": gateway.rows,
                    "network_resolution": evidence["network_resolution"],
                    "hooks": [
                        {key: row.get(key) for key in ("tool", "decision", "injected_exception")}
                        for row in evidence["hooks"]
                    ],
                    "permission_callbacks": len(evidence["permissions"]),
                    "answers": evidence["answers"],
                    "files_after": evidence["files_after"],
                    "error": evidence.get("error"),
                },
                indent=2,
                default=str,
            )
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli-path", required=True)
    parser.add_argument(
        "--gateway-base-url", default=os.environ.get("AB_SPIKE_GATEWAY_BASE_URL"), required=False
    )
    parser.add_argument("--output", required=True)
    parser.add_argument("--model-only", action="store_true")
    parser.add_argument("--startup-only", action="store_true")
    parser.add_argument("--azure-cli-auth", action="store_true")
    parser.add_argument("--token-scope", default="https://ai.gateway.azure.com/.default")
    arguments = parser.parse_args()
    if not arguments.gateway_base_url:
        parser.error("--gateway-base-url or AB_SPIKE_GATEWAY_BASE_URL is required")
    asyncio.run(probe(arguments))
