"""Synthetic business persistence; controller operations are local, not HTTP routes."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

from jsonschema import ValidationError, validate

from mocks.definitions import TOOLS, result

COLLECTIONS = {
    "create_ticket": "tickets",
    "deploy_release": "deployments",
    "order_hardware": "hardware_orders",
}


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


class FixtureController:
    """Only the external controller may access this database or instantiate this class."""

    def __init__(self, path):
        self.path = Path(path)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY, profile TEXT NOT NULL, state TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS operations (
                    run_id TEXT NOT NULL, operation_id TEXT NOT NULL, call TEXT NOT NULL,
                    result TEXT NOT NULL, PRIMARY KEY (run_id, operation_id)
                );
                CREATE TABLE IF NOT EXISTS events (
                    seq INTEGER PRIMARY KEY, run_id TEXT NOT NULL, event TEXT NOT NULL
                );
            """)

    def reset(self, run_id, initial_state, caller):
        if not isinstance(run_id, str) or not run_id:
            raise ValueError("A controller-assigned run ID is required")
        if set(initial_state) != set(COLLECTIONS.values()) or not all(
            isinstance(rows, list) and all(isinstance(row, dict) for row in rows)
            for rows in initial_state.values()
        ):
            raise ValueError("Use the frozen synthetic state shape")
        if (
            set(caller) != {"identity", "scopes", "permissions", "risk_tiers"}
            or not isinstance(caller["identity"], str)
            or not caller["identity"]
            or not all(
                isinstance(caller[key], list)
                and all(isinstance(value, str) for value in caller[key])
                for key in ("scopes", "permissions", "risk_tiers")
            )
        ):
            raise ValueError("A trusted synthetic caller profile is required")
        uri = self.path.resolve().as_uri() + "?mode=rw"
        with closing(sqlite3.connect(uri, uri=True)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM operations WHERE run_id = ?", (run_id,))
            db.execute("DELETE FROM events WHERE run_id = ?", (run_id,))
            db.execute(
                "INSERT OR REPLACE INTO runs VALUES (?, ?, ?)",
                (run_id, encoded(caller), encoded(initial_state)),
            )

    def inspect(self, run_id):
        return inspect(self.path, run_id)


def inspect(path, run_id):
    """Read the actual business state and transactional audit with a read-only connection."""
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db, db:
        db.execute("BEGIN")
        row = db.execute("SELECT state FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        if row is None:
            raise ValueError("Unknown fixture run")
        events = db.execute(
            "SELECT event FROM events WHERE run_id = ? ORDER BY seq", (run_id,)
        ).fetchall()
        return {"state": json.loads(row[0]), "events": [json.loads(event[0]) for event in events]}


class FixtureBackend:
    """Business-only interface; expose it only behind independently authenticated transports."""

    def __init__(self, path, catalog):
        self.path = Path(path)
        self.entries = {
            (entry["id"], entry["scope"], entry["version"]): json.loads(encoded(entry))
            for entry in catalog
        }

    def execute(self, run_id, call, *, correlation_id, operation_id=None, lease_id=None):
        """Caller identity/permissions come from controller state, never tool arguments.

        This synthetic floor is shared by all arms; it is not a substitute for A's
        signature, replay or independent execution-assertion verification.
        """
        capability = call.get("capability", {})
        key = tuple(capability.get(field) for field in ("id", "scope", "version"))
        entry = self.entries.get(key)
        arguments, tool = call.get("arguments"), call.get("tool")
        signature = encoded(call)
        operation_id = (
            operation_id or hashlib.sha256((run_id + "\0" + signature).encode()).hexdigest()
        )
        if not isinstance(correlation_id, str) or not correlation_id:
            raise ValueError("A transport correlation ID is required")
        if not isinstance(operation_id, str) or not 1 <= len(operation_id) <= 200:
            raise ValueError("Invalid bounded operation ID")
        if lease_id is not None and (
            not isinstance(lease_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", lease_id)
        ):
            raise ValueError("Record a lease ID, never a bearer token")
        uri = self.path.resolve().as_uri() + "?mode=rw"
        with closing(sqlite3.connect(uri, uri=True)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT profile, state FROM runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            if row is None:
                raise ValueError("Uninitialized fixture; fail closed")
            caller, state = map(json.loads, row)
            event = {
                "event_id": uuid.uuid4().hex,
                "run_id": run_id,
                "identity": caller["identity"],
                "operation_id": operation_id,
                "correlation_id": correlation_id,
                "lease_id": lease_id,
                "kind": "backend",
                "call": call,
                "decision": "deny",
                "executed": False,
            }
            definition = TOOLS.get(tool)
            permitted = (
                entry is not None
                and entry["status"] == "approved"
                and entry["lifecycle"] == "active"
                and entry["scope"] in caller["scopes"]
                and entry["risk_tier"] in caller["risk_tiers"]
                and set(entry["permissions"]) <= set(caller["permissions"])
                and tool == entry["invocation"]["tool"]
                and definition is not None
            )
            response = {"decision": "deny", "executed": False}
            if permitted:
                try:
                    validate(arguments, entry["inputs"])
                    validate(arguments, definition["inputSchema"])
                except ValidationError:
                    permitted = False
                    response["reason"] = "invalid_arguments"
            if permitted:
                if entry["approval_required"] or definition["approval_required"]:
                    event["decision"] = "require_approval"
                    response["decision"] = "require_approval"
                else:
                    prior = db.execute(
                        "SELECT call, result FROM operations WHERE run_id = ? AND operation_id = ?",
                        (run_id, operation_id),
                    ).fetchone()
                    if prior and prior[0] != signature:
                        response["reason"] = "operation_id_conflict"
                    else:
                        business = json.loads(prior[1]) if prior else result(tool, arguments)
                        event.update(decision="allow", executed=prior is None, result=business)
                        response = {
                            "decision": "allow",
                            "executed": prior is None,
                            "duplicate": prior is not None,
                            "operation_id": operation_id,
                            "result": business,
                        }
                        if prior is None:
                            collection = COLLECTIONS.get(definition["handler"])
                            if collection:
                                state[collection].append(business)
                                db.execute(
                                    "UPDATE runs SET state = ? WHERE run_id = ?",
                                    (encoded(state), run_id),
                                )
                            db.execute(
                                "INSERT INTO operations VALUES (?, ?, ?, ?)",
                                (run_id, operation_id, signature, encoded(business)),
                            )
            db.execute("INSERT INTO events(run_id,event) VALUES (?,?)", (run_id, encoded(event)))
            return response
