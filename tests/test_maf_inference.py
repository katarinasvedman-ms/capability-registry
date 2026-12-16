import json

import httpx
import pytest

pytest.importorskip("agent_framework")
from agent_framework import Agent, FunctionTool

from adapters.maf.inference import gateway_responses_client

BASE = "https://synthetic.swedencentral-01.ai.gateway.azure.com/default/models/openai/v1"


async def test_native_maf_responses_tool_continuation_uses_only_proxy_placeholder(monkeypatch):
    requests, executions = [], []
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-unused-environment-value")

    def readiness_echo(value: str) -> str:
        executions.append(value)
        return "observed:" + value

    async def transport(request):
        assert request.method == "POST"
        assert str(request.url) == BASE + "/responses"
        assert request.headers["authorization"] == "Bearer proxy-injected"
        message = json.loads(request.content)
        requests.append(message)
        if len(requests) == 1:
            output = [
                {
                    "type": "function_call",
                    "name": "readiness_echo",
                    "call_id": "call_readiness",
                    "arguments": '{"value":"synthetic"}',
                    "id": "fc_readiness",
                    "status": "completed",
                }
            ]
        else:
            assert any(
                item.get("type") == "function_call_output"
                and item["call_id"] == "call_readiness"
                and "observed:synthetic" in item["output"]
                for item in message["input"]
            )
            output = [
                {
                    "type": "message",
                    "id": "msg_ready",
                    "role": "assistant",
                    "status": "completed",
                    "content": [{"type": "output_text", "text": "READY", "annotations": []}],
                }
            ]
        return httpx.Response(
            200,
            json={
                "id": "resp_readiness_" + str(len(requests)),
                "object": "response",
                "created_at": 0,
                "model": "synthetic-frontier",
                "status": "completed",
                "output": output,
                "usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as http:
        client = gateway_responses_client(BASE, "synthetic-frontier", http_client=http)
        agent = Agent(
            client=client,
            tools=[FunctionTool(name="readiness_echo", func=readiness_echo, description="Echo")],
        )
        result = await agent.run("Readiness echo synthetic")
    assert executions == ["synthetic"]
    assert len(requests) == 2 and result.text == "READY"


@pytest.mark.parametrize(
    "base",
    [
        "https://direct-model.example/openai/v1",
        BASE.replace("https:", "http:"),
        BASE + "/chat/completions",
        BASE + "?alternate=route",
    ],
)
def test_maf_model_client_rejects_non_gateway_or_noncanonical_base(base):
    with pytest.raises(ValueError, match="exact approved"):
        gateway_responses_client(base, "synthetic-frontier")
