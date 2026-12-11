"""Trusted, external lease handoff; never run with caller credentials inside the sandbox."""

import re
import threading


class LeaseController:
    def __init__(self, registry, issuer, approval, task_id):
        self.registry, self.issuer, self.approval = registry, issuer, approval
        self.task_id = task_id
        self.handled = set()
        self.lock = threading.Lock()

    def handle(self, request):
        fields = {"request_id", "capability_id", "scope", "version", "arguments"}
        if (
            not isinstance(request, dict)
            or set(request) != fields
            or not isinstance(request.get("request_id"), str)
            or not re.fullmatch(r"[a-f0-9]{32}", request.get("request_id", ""))
            or not all(
                isinstance(request[field], str) and request[field]
                for field in ("capability_id", "scope", "version")
            )
            or not isinstance(request["arguments"], dict)
        ):
            raise ValueError("Invalid bounded lease handoff")
        entry = self.registry.lookup(
            request["capability_id"], scope=request["scope"], version=request["version"]
        )
        with self.lock:
            if request["request_id"] in self.handled:
                return {"error": "Duplicate lease request"}
            self.handled.add(request["request_id"])
        # Approval comes from the trusted integration, never the guest's request.
        response = self.issuer(
            {
                "capability_id": entry["id"],
                "arguments": request["arguments"],
                "task_id": self.task_id,
                "approved": bool(self.approval(entry, request["arguments"])),
            }
        )
        token = response.get("lease") if isinstance(response, dict) else None
        if not isinstance(token, str) or not token or len(token) > 16000:
            return {"error": "Lease not granted"}
        return {"lease": token}
