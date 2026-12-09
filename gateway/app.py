from __future__ import annotations

import copy
import time
from types import SimpleNamespace

import jwt
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response

from adapters.core import Registry
from adapters.core.foundry import FoundryTransport
from governance.execution import profile_binding
from governance.lease import LeaseError
from governance.runtime import application, body, handshake

app = application()


@app.post("/a2a")
async def a2a(request: Request):
    runtime = request.app.state.runtime
    caller = await runtime.authenticate(request.headers.get("authorization"))
    message = await body(request)
    params = message["params"]
    inputs = params["message"]["parts"][0]["data"]
    call = runtime.call(
        "operations.action-assistant.handoff",
        inputs,
        caller["oid"],
        request.headers.get("x-task-id"),
        request.headers.get("x-approver") or None,
    )
    if runtime.policy.evaluate(call).action != "allow":
        raise HTTPException(403, "Handoff policy denied")
    lease = request.headers.get("x-capability-lease")
    try:
        claims = await runtime.verify_lease(lease, call, runtime.bindings[call.entry["id"]])
        await runtime.consume(claims["jti"], "handoff-gateway", claims["exp"])
    except LeaseError as error:
        raise HTTPException(403, "Invalid handoff lease") from error
    proof = await runtime.credential.get_token("https://management.azure.com/.default")
    params["metadata"] = {
        "capability-registry/context": {
            "lease": lease,
            "identity": caller["oid"],
            "task_id": call.task_id,
            "approver": call.approver,
        }
    }
    response = await runtime.client.post(
        runtime.bindings[call.entry["id"]]["endpoint"],
        json=message,
        headers={"Authorization": f"Bearer {proof.token}"},
    )
    runtime.audit(
        {
            "service": "gateway",
            "protocol": "a2a",
            "lease_id": claims["jti"],
            "request": message,
            "status": response.status_code,
            "response": response.json(),
        }
    )
    return JSONResponse(response.json(), status_code=response.status_code)


class ForwardCredential:
    def __init__(self, token):
        self.token = token

    async def get_token(self, *_):
        return SimpleNamespace(token=self.token, expires_on=time.time() + 3600)

    async def close(self):
        pass


@app.post("/mcp")
async def mcp(request: Request):
    gateway_started = time.perf_counter()
    runtime = request.app.state.runtime
    caller = await runtime.authenticate(request.headers.get("authorization"))
    message = await body(request)
    if message.get("method") != "tools/call":
        tools = [
            {
                "name": row["invocation"]["tool"],
                "description": row["description"],
                "inputSchema": row["inputs"],
            }
            for name, row in runtime.entries.items()
            if name
            in {
                "operations.create-ticket.write",
                "operations.deploy-release.write",
                "operations.build-status.read",
            }
        ]
        result = handshake(message, tools)
        if "id" not in message:
            return Response(status_code=202)
        return {"jsonrpc": "2.0", "id": message["id"], "result": result}
    params = message.get("params", {})
    name = params.get("name", "")
    capability = next(
        (
            entry["id"]
            for entry in runtime.entries.values()
            if entry["protocol"] == "mcp" and entry["invocation"]["tool"] == name
        ),
        None,
    )
    inputs = copy.deepcopy(params.get("arguments", {}))
    reserved = inputs.pop("_capability_lease", None)
    lease = request.headers.get("x-capability-lease") or reserved
    task = request.headers.get("x-task-id")
    approver = request.headers.get("x-approver") or None
    call = runtime.call(capability, inputs, caller["oid"], task, approver)
    binding = runtime.bindings[capability]
    record = {
        "service": "gateway",
        "request": message,
        "identity": caller["oid"],
        "capability_id": capability,
        "task_id": task,
        "request_headers": dict(request.headers),
        "carriage": "header" if request.headers.get("x-capability-lease") else "reserved",
    }
    try:
        decision = runtime.policy.evaluate(call)
        if decision.action != "allow":
            raise LeaseError("Policy denied runtime call")
        started = time.perf_counter()
        claims = None
        if decision.lease_required:
            claims = await runtime.verify_lease(lease, call, binding)
            await runtime.consume(claims["jti"], "gateway", claims["exp"])
        verification = (time.perf_counter() - started) * 1000
        proof = await runtime.credential.get_token("https://management.azure.com/.default")
        context = {
            "gateway_assertion": proof.token,
            "lease": lease,
            "task_id": task,
            "identity": caller["oid"],
            "approver": approver,
            "approval_id": claims["jti"] if claims and approver else None,
        }
        transport = FoundryTransport(ForwardCredential(request.headers["authorization"][7:]))
        try:
            registry = Registry(
                list(runtime.entries.values()),
                {
                    key: value
                    for key, value in runtime.bindings.items()
                    if "project_endpoint" in value
                },
                transport,
                lambda event: runtime.audit({"service": "core", **event}),
            )
            result = await registry.execute(
                [capability],
                capability,
                caller["oid"],
                "Active approved contract; exact signed lease and trusted caller policy",
                lambda entry, pin: transport.call_tool(
                    pin, pin["tool_name"], inputs, context=context
                ),
            )
            record.update(http=transport.evidence)
        finally:
            await transport.aclose()
        record.update(
            lease_id=claims["jti"] if claims else None,
            outcome="completed",
            verification_ms=verification,
            response=result,
            gateway_total_ms=(time.perf_counter() - gateway_started) * 1000,
        )
        runtime.audit(record)
        result.setdefault("_meta", {})["governance"] = {
            "verification_ms": verification,
            "gateway_total_ms": record["gateway_total_ms"],
        }
        return JSONResponse(
            {"jsonrpc": "2.0", "id": message.get("id"), "result": result},
            headers={"X-Verification-Ms": str(verification)},
        )
    except LeaseError as error:
        record.update(outcome="denied", reason=str(error), status=403)
        runtime.audit(record)
        raise HTTPException(403, "Lease rejected") from error
    except Exception as error:
        runtime.audit({**record, "outcome": "upstream_failed", "reason": type(error).__name__})
        raise HTTPException(502, "Upstream failed closed") from error


@app.post("/provider/mcp/{view}")
async def verifier_profile(view: str, request: Request):
    started = time.perf_counter()
    runtime = request.app.state.runtime
    upstream = await runtime.authenticate(request.headers.get("authorization"), upstream_only=True)
    views = {
        tier: [
            name
            for name, entry in runtime.entries.items()
            if entry["type"] == "tool"
            and entry["protocol"] == "mcp"
            and entry["risk_tier"] == tier
            and entry["status"] == "approved"
            and entry["lifecycle"] == "active"
            and name in runtime.bindings
        ]
        for tier in ("general", "privileged")
    }
    if view not in views:
        raise HTTPException(404, "Unknown provider view")
    message = await body(request)
    if message.get("method") != "tools/call":
        tools = []
        for capability in views[view]:
            entry = runtime.entries[capability]
            schema = copy.deepcopy(entry["inputs"])
            schema["properties"]["_capability_lease"] = {"type": "string"}
            tools.append(
                {
                    "name": runtime.bindings[capability]["tool_name"],
                    "description": entry["description"],
                    "inputSchema": schema,
                }
            )
        result = handshake(message, tools)
        return (
            Response(status_code=202)
            if "id" not in message
            else {"jsonrpc": "2.0", "id": message["id"], "result": result}
        )
    params = message.get("params", {})
    capability = next(
        (name for name in views[view] if runtime.bindings[name]["tool_name"] == params.get("name")),
        None,
    )
    if capability is None:
        raise HTTPException(403, "Tool outside provider view")
    inputs = copy.deepcopy(params.get("arguments", {}))
    reserved = inputs.pop("_capability_lease", None)
    lease = request.headers.get("x-capability-lease") or reserved
    record = {
        "service": "provider-verifier",
        "view": view,
        "transport_identity": upstream["oid"],
        "capability_id": capability,
        "request": message,
        "request_headers": dict(request.headers),
        "accepted": False,
    }
    try:
        if not isinstance(lease, str) or len(lease) > 16000:
            raise LeaseError("Missing or oversized lease")
        # Claims select a verification context; none is trusted until verify_lease succeeds.
        untrusted = jwt.decode(lease, options={"verify_signature": False})
        call = runtime.call(
            capability,
            inputs,
            untrusted.get("agent_identity"),
            untrusted.get("task_id"),
            untrusted.get("approver"),
        )
        binding = profile_binding(runtime.bindings, capability)
        verify_started = time.perf_counter()
        if runtime.policy.evaluate(call).action != "allow":
            raise LeaseError("Policy denied lease subject")
        claims = await runtime.verify_lease(lease, call, binding)
        await runtime.consume(claims["jti"], "gateway", claims["exp"])
        verification_ms = (time.perf_counter() - verify_started) * 1000
        proof = await runtime.credential.get_token("https://management.azure.com/.default")
        assertion_started = time.perf_counter()
        assertion_response = await runtime.client.post(
            runtime.config["consumer_url"] + "/execution-assertions",
            headers={"Authorization": "Bearer " + proof.token},
            json={"capability_id": capability, "arguments": inputs, "lease": lease},
        )
        assertion_response.raise_for_status()
        assertion = assertion_response.json()
        assertion_ms = (time.perf_counter() - assertion_started) * 1000
        context = {
            "provider_profile": "gateway",
            "lease": lease,
            "identity": call.identity,
            "task_id": call.task_id,
            "approver": call.approver,
            "approval_id": claims["jti"] if call.approver else None,
            "execution_assertion": assertion["execution_assertion"],
        }
        transport = FoundryTransport(ForwardCredential(request.headers["authorization"][7:]))
        toolbox_started = time.perf_counter()
        try:
            result = await transport.call_tool(
                binding, binding["tool_name"], inputs, context=context
            )
        finally:
            await transport.aclose()
        timings = {
            "verification_ms": verification_ms,
            "assertion_hop_ms": assertion_ms,
            "assertion_signing_ms": assertion["signing_ms"],
            "toolbox_ms": (time.perf_counter() - toolbox_started) * 1000,
            "verifier_total_ms": (time.perf_counter() - started) * 1000,
        }
        record.update(
            accepted=True,
            lease_id=claims["jti"],
            identity=call.identity,
            timings=timings,
            http=transport.evidence,
        )
        runtime.audit(record)
        result.setdefault("_meta", {})["provider"] = timings
        return {"jsonrpc": "2.0", "id": message.get("id"), "result": result}
    except (LeaseError, jwt.PyJWTError, HTTPException, ValueError, TypeError, KeyError) as error:
        runtime.audit({**record, "reason": type(error).__name__, "status": 403})
        raise HTTPException(403, "Provider lease rejected") from error
    except Exception as error:
        runtime.audit({**record, "reason": type(error).__name__, "status": 502})
        raise HTTPException(502, "Provider failed closed") from error
