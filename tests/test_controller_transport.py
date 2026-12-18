import errno
import json
import socket
import ssl
import sys
import urllib.error
from http.client import IncompleteRead
from types import SimpleNamespace

import pytest

from evals import controller_transport
from evals.invoice_v3_runner import controller

RESOURCE = "/fictional/management/resource?DO_NOT_LOG"
VERSION = "synthetic-version"


@pytest.fixture
def arm(tmp_path, monkeypatch):
    sleeps = []
    monkeypatch.setattr(controller_transport.time, "sleep", sleeps.append)

    class Arm:
        def __init__(self):
            self.evidence = tmp_path
            self.calls = []
            self.results = []

        def call(self, method, rid, version, body=None, allow_failure=False):
            self.calls.append((method, rid, version, body, allow_failure))
            result = self.results.pop(0)
            if isinstance(result, Exception):
                raise result
            return result

    client = controller_transport.retrying_arm(Arm)()
    return client, sleeps


def windows_timeout():
    error = OSError("DO_NOT_LOG")
    error.winerror = 10060
    return urllib.error.URLError(error)


@pytest.mark.parametrize(
    "error",
    [
        windows_timeout(),
        TimeoutError("DO_NOT_LOG"),
        urllib.error.URLError(ConnectionResetError("DO_NOT_LOG")),
        OSError(errno.ENETUNREACH, "DO_NOT_LOG"),
        urllib.error.URLError(socket.gaierror(socket.EAI_AGAIN, "DO_NOT_LOG")),
        IncompleteRead(b"DO_NOT_LOG"),
    ],
)
def test_transient_management_get_recovers_without_changing_request(arm, error):
    client, sleeps = arm
    result = {"status": 200}
    client.results = [error, result]
    assert client.call("GET", RESOURCE, VERSION, allow_failure=True) is result
    assert client.calls == [("GET", RESOURCE, VERSION, None, True)] * 2
    assert sleeps == [5]
    text = (client.evidence / "connection-retries.jsonl").read_text()
    assert "DO_NOT_LOG" not in text
    event = json.loads(text)
    assert event["attempt"] == 1 and event["will_retry"]


def test_connection_retries_are_bounded_and_keep_final_failure(arm):
    client, sleeps = arm
    error = windows_timeout()
    client.results = [error] * 4
    with pytest.raises(urllib.error.URLError) as raised:
        client.call("GET", RESOURCE, VERSION)
    assert raised.value is error
    assert len(client.calls) == 4
    assert sleeps == [5, 10, 20]
    events = [
        json.loads(line)
        for line in (client.evidence / "connection-retries.jsonl").read_text().splitlines()
    ]
    assert [event["attempt"] for event in events] == [1, 2, 3, 4]
    assert events[-1]["will_retry"] is False
    assert events[-1]["retry_after_seconds"] is None


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_model_calls_and_mutations_are_never_retried(arm, method):
    client, sleeps = arm
    error = windows_timeout()
    client.results = [error]
    with pytest.raises(urllib.error.URLError) as raised:
        client.call(method, RESOURCE, VERSION)
    assert raised.value is error
    assert len(client.calls) == 1 and not sleeps


@pytest.mark.parametrize(
    "error",
    [
        urllib.error.HTTPError("https://example.invalid", 403, "denied", {}, None),
        urllib.error.HTTPError("https://example.invalid", 429, "throttled", {}, None),
        urllib.error.URLError(ssl.SSLCertVerificationError("untrusted")),
        urllib.error.URLError(socket.gaierror(socket.EAI_NONAME, "unknown host")),
        PermissionError("denied"),
        AssertionError("Protected network configuration drift"),
    ],
)
def test_permanent_errors_and_policy_failures_are_not_retried(arm, error):
    client, sleeps = arm
    client.results = [error]
    with pytest.raises(type(error)) as raised:
        client.call("GET", RESOURCE, VERSION)
    assert raised.value is error
    assert len(client.calls) == 1 and not sleeps


def test_get_with_body_is_not_replayed(arm):
    client, sleeps = arm
    client.results = [TimeoutError("timeout")]
    with pytest.raises(TimeoutError):
        client.call("GET", RESOURCE, VERSION, body={"action": "not-a-simple-read"})
    assert len(client.calls) == 1 and not sleeps


def test_runtime_installs_retry_policy_once(arm, tmp_path, monkeypatch):
    client, sleeps = arm
    original_type = type(client).__bases__[0]
    runtime = SimpleNamespace(
        c=SimpleNamespace(
            r=SimpleNamespace(
                net=SimpleNamespace(
                    Arm=original_type,
                )
            )
        )
    )
    foundry = SimpleNamespace()
    original_import = controller.importlib.import_module

    def imported(name, *args, **kwargs):
        if name == "run_experiment":
            return runtime
        if name == "foundry":
            return foundry
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(controller.importlib, "import_module", imported)
    controller.runtime_at(tmp_path, tmp_path / "first")
    wrapped = runtime.c.r.net.Arm
    controller.runtime_at(tmp_path, tmp_path / "second")
    assert runtime.c.r.net.Arm is wrapped
    instance = wrapped()
    instance.results = [TimeoutError("timeout")] * 4
    with pytest.raises(TimeoutError):
        instance.call("GET", RESOURCE, VERSION)
    assert len(instance.calls) == 4
    assert sleeps == [5, 10, 20]
