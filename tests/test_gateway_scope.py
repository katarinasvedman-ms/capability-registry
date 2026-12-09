import httpx
import pytest

pytest.importorskip("agent_framework")
pytest.importorskip("rfc8785")

from consumer import app as consumer  # noqa: E402
from gateway import app as gateway  # noqa: E402
from governance.lease import issue  # noqa: E402
from tests.test_governance_gateway import boundary as boundary  # noqa: E402, F401


async def test_provider_view_preserves_exact_call_replay_and_scope_checks(boundary, monkeypatch):
    runtime = boundary.runtime
    runtime.config.update(trusted_upstreams=["ai-gateway"], consumer_url="http://consumer")
    capability = "operations.create-ticket.write"
    for service in (runtime, boundary.mock):
        service.entries[capability]["scope"] = "se"
    inputs = {"title": "Scoped example ticket"}
    with pytest.raises(Exception, match="scope"):
        runtime.call(capability, inputs, "release", "task", "example")
    runtime.config["callers"]["release"]["scopes"] = ["global", "se"]
    call = runtime.call(capability, inputs, "release", "task", "example")
    binding = runtime.bindings[capability]
    lease, _ = await issue(call, binding, boundary.signer)
    consumer.app.state.runtime = runtime
    monkeypatch.setattr(consumer, "KeyVaultSigner", lambda *_: boundary.signer)
    original = runtime.client
    runtime.client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=consumer.app), base_url="http://consumer"
    )
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=gateway.app), base_url="http://gateway"
        ) as client:

            async def invoke(arguments):
                return await client.post(
                    "/provider/mcp/general",
                    headers={"Authorization": "Bearer " + boundary.access("ai-gateway")},
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/call",
                        "params": {
                            "name": binding["tool_name"],
                            "arguments": {**arguments, "_capability_lease": lease},
                        },
                    },
                )

            assert (await invoke({"title": "Changed ticket"})).status_code == 403
            assert not boundary.calls
            assert (await invoke(inputs)).status_code == 200
            assert (await invoke(inputs)).status_code == 403
            assert boundary.calls == [inputs]
            runtime.config["callers"]["release"]["scopes"] = ["global"]
            with pytest.raises(Exception, match="scope"):
                runtime.call(capability, inputs, "release", "task", "example")
    finally:
        await runtime.client.aclose()
        await original.aclose()
