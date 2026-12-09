import pytest

from mocks.definitions import result
from mocks.protocol import dispatch


def call(name, arguments, approval_id=None):
    return dispatch(
        {
            "method": "tools/call",
            "params": {
                "name": name,
                "arguments": arguments,
                "_meta": {"capability-registry/context": {"approval_id": approval_id}},
            },
        }
    )


def test_mock_calls_are_deterministic_and_approval_is_observable():
    inputs = {"title": "Synthetic test ticket"}
    assert call("operations_create-ticket_write", inputs)["structuredContent"] == result(
        "operations_create-ticket_write", inputs
    )
    assert call("operations_create-ticket_write", inputs) == call(
        "operations_create-ticket_write", inputs
    )
    assert call("operations_deploy-release_write", {"release": "v1.2.3"})["isError"]
    approved = call("operations_deploy-release_write", {"release": "v1.2.3"}, "SYNTHETIC-APPROVAL")
    assert approved["structuredContent"]["synthetic"]
    with pytest.raises(ValueError):
        call("operations_create-ticket_write", {"title": "bad", "unexpected": True})


@pytest.mark.asyncio
async def test_native_mcp_client_discovers_the_implemented_protocol():
    httpx2 = pytest.importorskip("httpx2")
    framework = pytest.importorskip("agent_framework")
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse, Response

    app = FastAPI()
    methods = []

    @app.post("/mcp")
    async def mcp(request: Request):
        message = await request.json()
        methods.append(message["method"])
        payload = dispatch(message)
        if "id" not in message:
            return Response(status_code=202)
        return JSONResponse({"jsonrpc": "2.0", "id": message["id"], "result": payload})

    async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app)) as client:
        async with framework.MCPStreamableHTTPTool(
            name="mock-protocol-control",
            url="http://test/mcp",
            http_client=client,
            load_prompts=False,
        ) as tool:
            assert {f.name for f in tool.functions} == {
                "operations_build-status_read",
                "operations_create-ticket_write",
                "operations_deploy-release_write",
                "operations_hardware_write",
            }
    assert methods[:3] == ["server/discover", "initialize", "notifications/initialized"]
