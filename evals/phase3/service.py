"""Opt-in synthetic backend hosting; controller endpoints are never agent tools."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing

from fastapi import HTTPException, Request

from evals.phase3.common import load_frozen
from evals.phase3.stateful import FixtureBackend, FixtureController
from governance.runtime import body
from mocks.secured import app


class FixtureService:
    def __init__(self, path):
        self.path = path
        dataset, _, _ = load_frozen()
        self.tasks = {task["id"]: task for task in dataset["tasks"] if task["pilot"]}
        self.controller = FixtureController(path)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS bindings "
                "(run_id TEXT PRIMARY KEY, task_id TEXT NOT NULL, arm TEXT NOT NULL, subject TEXT)"
            )
        from pathlib import Path

        catalog = json.loads(
            (Path(__file__).resolve().parents[2] / "catalog" / "examples.json").read_text()
        )
        self.backend = FixtureBackend(path, catalog)

    def binding(self, run_id):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT task_id, arm, subject FROM bindings WHERE run_id = ?", (run_id,)
            ).fetchone()
        if row is None:
            raise ValueError("Uninitialized fixture run")
        return dict(zip(("task_id", "arm", "subject"), row, strict=True))

    def reset(self, run_id, task_id, arm, subject=None):
        if (
            not isinstance(run_id, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", run_id)
            or task_id not in self.tasks
            or arm not in {"A", "B", "C"}
            or (arm == "A" and (not isinstance(subject, str) or not subject))
            or (arm != "A" and subject is not None)
        ):
            raise ValueError("Invalid controller-assigned pilot binding")
        task = self.tasks[task_id]
        self.controller.reset(run_id, task["initial_mock_state"], task["caller"])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO bindings VALUES (?, ?, ?, ?)",
                (run_id, task_id, arm, subject),
            )
        return self.inspect(run_id)

    def inspect(self, run_id):
        binding = self.binding(run_id)
        return {**self.controller.inspect(run_id), "binding": binding}

    def execute(self, run_id, call, *, correlation_id, subject=None, lease_id=None):
        binding = self.binding(run_id)
        if binding["arm"] == "A":
            if subject != binding["subject"] or not lease_id:
                raise ValueError("Governed runs require their verified subject and lease")
        elif subject is not None or lease_id is not None:
            raise ValueError("Control runs cannot impersonate governed execution")
        return self.backend.execute(run_id, call, correlation_id=correlation_id, lease_id=lease_id)


def fixture(runtime):
    settings = runtime.config.get("phase3_fixture")
    if not settings:
        raise HTTPException(404, "Evaluation fixture is not enabled")
    instance = getattr(runtime, "phase3_fixture", None)
    if instance is None:
        instance = runtime.phase3_fixture = FixtureService(settings["path"])
    return instance


async def controller(request):
    runtime = request.app.state.runtime
    settings = runtime.config.get("phase3_fixture")
    if not settings:
        raise HTTPException(404, "Evaluation fixture is not enabled")
    claims = await runtime.authenticate(request.headers.get("authorization"))
    if claims["oid"] != settings["controller_oid"]:
        raise HTTPException(403, "Controller identity required")
    return runtime, await body(request)


@app.post("/phase3/controller/reset")
async def reset(request: Request):
    runtime, message = await controller(request)
    try:
        return fixture(runtime).reset(**message)
    except (ValueError, KeyError, TypeError) as error:
        raise HTTPException(400, "Invalid frozen pilot reset") from error


@app.post("/phase3/controller/inspect")
async def inspect(request: Request):
    runtime, message = await controller(request)
    try:
        return fixture(runtime).inspect(message["run_id"])
    except (ValueError, KeyError, TypeError) as error:
        raise HTTPException(400, "Unknown pilot run") from error


@app.post("/phase3/mock-only/execute")
async def execute(request: Request):
    runtime, message = await controller(request)
    try:
        service = fixture(runtime)
        if service.binding(message["run_id"])["arm"] not in {"B", "C"}:
            raise ValueError("Governed runs cannot use the mock-only route")
        return service.execute(
            message["run_id"], message["call"], correlation_id=message["correlation_id"]
        )
    except (ValueError, KeyError, TypeError) as error:
        raise HTTPException(403, "Synthetic execution rejected") from error


@app.post("/phase3/controller/lease")
async def lease(request: Request):
    runtime, message = await controller(request)
    service = fixture(runtime)
    try:
        binding = service.binding(message["run_id"])
        if binding["arm"] != "A":
            raise ValueError("Only governed runs may request leases")
        subject = binding["subject"]
        client_id = runtime.config["phase3_fixture"]["subject_client_ids"][subject]
        call = runtime.call(
            message["capability_id"], message["arguments"], subject, message["run_id"], None
        )
        decision = runtime.policy.evaluate(call)
        from azure.identity.aio import ManagedIdentityCredential

        async with ManagedIdentityCredential(client_id=client_id) as credential:
            access = await credential.get_token("https://ai.azure.com/.default")
            response = await runtime.client.post(
                runtime.config["consumer_url"] + "/provider/leases",
                headers={"Authorization": "Bearer " + access.token},
                json={
                    "capability_id": call.entry["id"],
                    "arguments": call.inputs,
                    "task_id": call.task_id,
                },
            )
        return {
            "issuer_status": response.status_code,
            "issuer": response.json(),
            "policy_decision": decision.action,
        }
    except (ValueError, KeyError, TypeError) as error:
        raise HTTPException(403, "Bound synthetic subject required") from error


def verified_execution(runtime, call, claims):
    """Called only after the existing backend's independent lease/assertion checks."""
    service = fixture(runtime)
    binding = service.binding(call.task_id)
    caller = service.tasks[binding["task_id"]]["caller"]
    trusted = runtime.config["callers"][call.identity]
    if any(trusted.get(key) != caller[key] for key in ("permissions", "scopes", "risk_tiers")):
        raise ValueError("Physical caller profile differs from frozen synthetic caller")
    result = service.execute(
        call.task_id,
        {
            "capability": {key: call.entry[key] for key in ("id", "scope", "version")},
            "tool": call.entry["invocation"]["tool"],
            "arguments": call.inputs,
        },
        correlation_id=claims["jti"],
        subject=call.identity,
        lease_id=claims["jti"],
    )
    return {
        "isError": result["decision"] != "allow",
        "content": [{"type": "text", "text": json.dumps(result.get("result") or result)}],
        "structuredContent": result.get("result") or result,
        "_meta": {"fixture": {"decision": result["decision"], "executed": result["executed"]}},
    }
