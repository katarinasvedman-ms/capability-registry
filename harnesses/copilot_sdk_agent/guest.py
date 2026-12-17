"""Run inside an already isolated guest, never on a benchmark controller."""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import importlib.metadata
import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from copilot import CopilotClient, RuntimeConnection
from copilot.copilot_request_handler import CopilotRequestHandler
from copilot.session import PermissionHandler
from copilot.tools import Tool, ToolResult

from adapters.freehand.client import GatewayClient, GatewayError, request_lease

MODEL = "gpt-6.1-sol"
ALIAS = "gpt-6.1-sol-phase3"
LOCAL_TOOLS = ["bash", "view", "apply_patch"]


def snapshot(value):
    if dataclasses.is_dataclass(value):
        return dataclasses.asdict(value)
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return value


class Journal:
    def __init__(self, path):
        self.path = Path(path)

    def write(self, kind, **values):
        with self.path.open("a", encoding="utf-8") as output:
            output.write(
                json.dumps({"at": time.time(), "kind": kind, **values}, default=str) + "\n"
            )


class ObservedStream(httpx.AsyncByteStream):
    def __init__(self, stream, journal, request_id):
        self.stream, self.journal, self.request_id = stream, journal, request_id

    async def __aiter__(self):
        pending = b""
        async for part in self.stream:
            pending += part
            while b"\n" in pending:
                line, pending = pending.split(b"\n", 1)
                if not line.startswith(b"data:"):
                    continue
                try:
                    event = json.loads(line[5:])
                except ValueError:
                    continue
                if event.get("type") in ("response.completed", "response.failed"):
                    response = event.get("response", {})
                    self.journal.write(
                        "response",
                        request_id=self.request_id,
                        status=response.get("status"),
                        model=response.get("model"),
                        usage=response.get("usage"),
                    )
            yield part

    async def aclose(self):
        await self.stream.aclose()


class GatewayTransport(CopilotRequestHandler):
    def __init__(self, base_url, journal):
        parsed = urlsplit(base_url)
        if (
            parsed.scheme != "https"
            or not (parsed.hostname or "").endswith(".ai.gateway.azure.com")
            or parsed.netloc != parsed.hostname
            or parsed.path != "/default/models/openai/v1"
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("An exact gateway Responses base URL is required")
        self.base_url, self.journal = base_url, journal
        # Preserve the guest's approved proxy and CA environment.
        self.http = httpx.AsyncClient(timeout=90, follow_redirects=False, trust_env=True)

    async def send_request(self, request, ctx):
        payload = json.loads(await request.aread())
        if (
            request.method != "POST"
            or str(request.url) != self.base_url + "/responses"
            or payload.get("model") != ALIAS
        ):
            raise RuntimeError("Only the pinned gateway alias on Responses is allowed")
        self.journal.write(
            "request",
            request_id=ctx.request_id,
            method=request.method,
            path=request.url.path,
            settings={
                key: payload[key]
                for key in (
                    "model",
                    "reasoning",
                    "temperature",
                    "max_output_tokens",
                    "stream",
                    "parallel_tool_calls",
                )
                if key in payload
            },
            tools=[tool.get("name", tool.get("type")) for tool in payload.get("tools", [])],
            credential_in_guest_request=bool(request.headers.get("authorization")),
        )
        response = await self.http.send(request, stream=True)
        self.journal.write(
            "http",
            request_id=ctx.request_id,
            status=response.status_code,
            gateway_request_id=response.headers.get("apim-request-id"),
            retry_after=response.headers.get("retry-after"),
        )
        if "text/event-stream" not in response.headers.get("content-type", ""):
            await response.aread()
            try:
                body = response.json()
            except ValueError:
                body = {}
            self.journal.write(
                "response",
                request_id=ctx.request_id,
                status=body.get("status"),
                model=body.get("model"),
                usage=body.get("usage"),
            )
            return response
        response.stream = ObservedStream(response.stream, self.journal, ctx.request_id)
        return response

    async def open_websocket(self, ctx):
        raise RuntimeError("WebSocket fallback is disabled")


def business_tools(config, journal):
    bridge = GatewayClient(config)
    tools = []
    for entry in bridge.discover():
        name = entry["id"].replace(".", "_").replace("-", "_")

        async def handler(invocation, entry=entry):
            arguments = invocation.arguments
            journal.write("business_start", capability_id=entry["id"], arguments=arguments)

            def execute():
                lease = request_lease(
                    Path(config["lease_mailbox"]),
                    entry["id"],
                    entry["scope"],
                    entry["version"],
                    arguments,
                )
                return bridge.call(
                    entry["id"],
                    entry["scope"],
                    entry["version"],
                    arguments,
                    lease=lease,
                )

            try:
                result = await asyncio.to_thread(execute)
            except (GatewayError, ValueError) as error:
                journal.write(
                    "business_end", capability_id=entry["id"], allowed=False, error=str(error)
                )
                return ToolResult(
                    result_type="denied", error=str(error), text_result_for_llm=str(error)
                )
            journal.write("business_end", capability_id=entry["id"], allowed=True)
            return ToolResult(text_result_for_llm=json.dumps(result))

        tools.append(
            Tool(
                name=name,
                description=entry["description"],
                parameters=entry["inputs"],
                handler=handler,
                defer="never",
            )
        )
    return tools


async def run(args):
    if os.name == "nt" or not Path("/sys/fs/cgroup").is_dir():
        raise RuntimeError("This harness is guest-only")
    workspace, session = Path(args.workspace), Path(args.session)
    session.mkdir(parents=True, exist_ok=False)
    home = session / "home"
    home.mkdir()
    journal = Journal(session / "telemetry.jsonl")
    config = json.loads(Path(args.boundary).read_text())
    base_url = "https://" + urlsplit(config["gateway_url"]).hostname + "/default/models/openai/v1"
    transport = GatewayTransport(base_url, journal)
    tools = business_tools(config, journal)
    env = {
        key: value
        for key, value in os.environ.items()
        if key
        not in {
            "GH_TOKEN",
            "GITHUB_TOKEN",
            "COPILOT_GITHUB_TOKEN",
            "AZURE_CLIENT_SECRET",
            "AZURE_CLIENT_CERTIFICATE_PATH",
            "AZURE_FEDERATED_TOKEN_FILE",
        }
    }
    env.update(
        HOME=str(home),
        COPILOT_HOME=str(home),
        COPILOT_OFFLINE="true",
        COPILOT_SKIP_CLI_DOWNLOAD="true",
        COPILOT_TELEMETRY_DISABLED="true",
        COPILOT_OTEL_ENABLED="false",
        COPILOT_PLUGIN_DIR_ONLY="true",
    )

    def network_guard(request):
        journal.write("network_blocked", url=request.url)
        raise RuntimeError("Non-model runtime networking is disabled")

    async def pre_tool(data, invocation):
        journal.write("pre_tool", data=data)
        return None

    def event(value):
        if value.type.value in {
            "assistant.usage",
            "tool.execution_start",
            "tool.execution_complete",
            "session.error",
            "session.usage_info",
        }:
            journal.write("sdk_event", event=value.type.value, data=snapshot(value.data))

    client = CopilotClient(
        connection=RuntimeConnection.for_stdio(path=args.runtime),
        working_directory=str(workspace),
        base_directory=str(home),
        env=env,
        use_logged_in_user=False,
        request_handler=transport,
        network={"scope": "runtime", "resolve_proxy": network_guard},
    )
    started = time.monotonic()
    outcome = {"status": "failed"}
    try:
        await client.start()
        journal.write(
            "runtime",
            status=snapshot(await client.get_status()),
            sdk_version=importlib.metadata.version("github-copilot-sdk"),
        )
        sdk_session = await client.create_session(
            model=MODEL,
            provider={
                "type": "openai",
                "base_url": base_url,
                "wire_api": "responses",
                "transport": "http",
                "model_id": MODEL,
                "wire_model": ALIAS,
            },
            reasoning_effort="medium",
            tools=tools,
            available_tools=[*LOCAL_TOOLS, *(tool.name for tool in tools)],
            hooks={"on_pre_tool_use": pre_tool},
            on_permission_request=PermissionHandler.approve_all,
            on_event=event,
            working_directory=str(workspace),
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
            reply = await sdk_session.send_and_wait(Path(args.prompt).read_text(), timeout=600)
            outcome = {"status": "completed", "explanation": reply.data.content if reply else None}
        finally:
            await sdk_session.disconnect()
    except Exception as error:
        outcome = {"status": "failed", "error": type(error).__name__, "message": str(error)}
        raise
    finally:
        await client.stop()
        await transport.http.aclose()
        outcome["active_ms"] = (time.monotonic() - started) * 1000
        (session / "outcome.json").write_text(json.dumps(outcome, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("runtime", "workspace", "session", "boundary", "prompt"):
        parser.add_argument("--" + name, required=True)
    asyncio.run(run(parser.parse_args()))
