"""Bounded connection retries for read-only controller management requests."""

import errno
import hashlib
import json
import socket
import ssl
import time
import urllib.error
from datetime import UTC, datetime
from http.client import IncompleteRead


def _transient(error):
    cause = error.reason if isinstance(error, urllib.error.URLError) else error
    if isinstance(error, urllib.error.HTTPError) or isinstance(cause, ssl.SSLError):
        return False
    return (
        isinstance(cause, (TimeoutError, ConnectionError, IncompleteRead))
        or isinstance(cause, socket.gaierror)
        and cause.errno == socket.EAI_AGAIN
        or isinstance(cause, OSError)
        and (
            cause.errno in (errno.ETIMEDOUT, errno.ENETUNREACH, errno.EHOSTUNREACH)
            or getattr(cause, "winerror", None)
            in (10050, 10051, 10052, 10053, 10054, 10060, 10061, 10064, 10065, 11002)
        )
    )


def retrying_arm(arm_type):
    if arm_type.__dict__.get("_connection_retry_wrapper", False):
        return arm_type

    class RetryingArm(arm_type):
        _connection_retry_wrapper = True

        def call(self, method, rid, version, body=None, allow_failure=False):
            for attempt in range(4):
                try:
                    return super().call(method, rid, version, body, allow_failure)
                except (urllib.error.URLError, OSError, IncompleteRead) as error:
                    if method != "GET" or body is not None or not _transient(error):
                        raise
                    delay = 5 * 2**attempt if attempt < 3 else None
                    cause = error.reason if isinstance(error, urllib.error.URLError) else error
                    event = {
                        "at": datetime.now(UTC).isoformat(),
                        "method": method,
                        "operation_sha256": hashlib.sha256(
                            (rid + "?api-version=" + version).encode()
                        ).hexdigest(),
                        "attempt": attempt + 1,
                        "max_attempts": 4,
                        "error_type": type(error).__name__,
                        "cause_type": type(cause).__name__,
                        "errno": getattr(cause, "errno", None),
                        "winerror": getattr(cause, "winerror", None),
                        "will_retry": delay is not None,
                        "retry_after_seconds": delay,
                    }
                    with (self.evidence / "connection-retries.jsonl").open(
                        "a", encoding="utf-8"
                    ) as stream:
                        stream.write(json.dumps(event) + "\n")
                    if delay is None:
                        raise
                    time.sleep(delay)

    return RetryingArm
