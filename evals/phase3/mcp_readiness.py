"""Bounded MCP transport measurements, not task or authorization scores."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import UTC, datetime


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def sequence(url: str, *, cold: bool, timeout: float = 25) -> dict:
    """Run initialize, initialized and tools/list without calling business tools."""
    parsed = urllib.parse.urlsplit(url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or not parsed.path.endswith("/mcp")
    ):
        raise ValueError("An exact HTTPS MCP URL without credentials is required")
    if not 0 < timeout <= 30:
        raise ValueError("Use a bounded timeout of at most 30 seconds")
    correlation = uuid.uuid4().hex
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": "2025-03-26",
        "x-ms-client-request-id": correlation,
        "traceparent": f"00-{correlation}-{uuid.uuid4().hex[:16]}-01",
    }
    rows = []
    started = time.perf_counter()
    for method, params in (
        (
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "agent-boundary-readiness", "version": "1"},
            },
        ),
        ("notifications/initialized", {}),
        ("tools/list", {}),
    ):
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if not method.startswith("notifications/"):
            message["id"] = f"{correlation}-{method}"
        request = urllib.request.Request(
            url, data=json.dumps(message, separators=(",", ":")).encode(), headers=headers
        )
        call_started = time.perf_counter()
        try:
            with opener.open(request, timeout=timeout) as response:
                status, raw = response.status, response.read().decode()
                response_headers = response.headers
        except urllib.error.HTTPError as error:
            status, raw = error.code, error.read().decode()
            response_headers = error.headers
        except OSError as error:
            rows.append(
                {
                    "method": method,
                    "http_status": None,
                    "elapsed_ms": round((time.perf_counter() - call_started) * 1000, 3),
                    "ok": False,
                    "error_type": type(error).__name__,
                }
            )
            break
        try:
            payload = json.loads(raw) if raw else {}
        except ValueError:
            try:
                payload = next(
                    json.loads(line[5:].strip())
                    for line in raw.splitlines()
                    if line.startswith("data:")
                )
            except (ValueError, StopIteration):
                payload = {"transport_error": raw[:500]}
        valid = isinstance(payload, dict) and "error" not in payload
        result = payload.get("result") if isinstance(payload, dict) else None
        if "id" in message:
            valid = (
                valid
                and payload.get("jsonrpc") == "2.0"
                and payload.get("id") == message["id"]
                and isinstance(result, dict)
            )
        if method == "initialize":
            valid = (
                valid
                and isinstance(result.get("serverInfo"), dict)
                and result.get("protocolVersion") == "2025-03-26"
            )
        elif method == "tools/list":
            valid = valid and isinstance(result.get("tools"), list)
        row = {
            "method": method,
            "http_status": status,
            "elapsed_ms": round((time.perf_counter() - call_started) * 1000, 3),
            "ok": status in (200, 202) and valid,
            "response": payload,
            "response_correlation": {
                key: value
                for key, value in response_headers.items()
                if key.lower() in {"x-request-id", "apim-request-id", "traceparent"}
            },
        }
        rows.append(row)
        if not row["ok"]:
            break
        if session := response_headers.get("Mcp-Session-Id"):
            headers["Mcp-Session-Id"] = session
    return {
        "correlation_id": correlation,
        "completed_at": datetime.now(UTC).isoformat(),
        "cold": cold,
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 3),
        "ok": len(rows) == 3 and all(row["ok"] for row in rows),
        "calls": rows,
    }
