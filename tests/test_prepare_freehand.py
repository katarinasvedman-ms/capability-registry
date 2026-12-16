import json
import subprocess
import tarfile
from pathlib import Path

import pytest

from tools import prepare_freehand


def source_fixture(tmp_path, monkeypatch, *, dirty=False, revision=None):
    pin = json.loads(prepare_freehand.PIN.read_text())
    paths = ["src/freehand/runtime/agent.py", pin["prompt"], "LICENSE", "THIRD_PARTY_NOTICES.md"]
    for name in paths:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("unchanged synthetic " + name)

    def git(args, **kwargs):
        command = args[3]
        if command == "rev-parse":
            return revision or pin["commit"]
        if command == "status":
            return " M src/freehand/runtime/agent.py" if dirty else ""
        if command == "ls-tree":
            return "src/freehand/runtime/agent.py\n"
        raise AssertionError(args)

    monkeypatch.setattr(subprocess, "check_output", git)
    return pin


def configs():
    host = "synthetic.swedencentral-01.ai.gateway.azure.com"
    return (
        {
            "auth": "none",
            "provider": "openai-responses",
            "api_key_env": None,
            "api_base": "https://" + host + "/default/models/openai/v1",
        },
        {
            "gateway_url": "https://" + host + "/default/toolservers/general/mcp",
            "catalog": [],
            "bindings": {},
            "wire_names": {},
        },
    )


def test_pinned_bundle_keeps_native_prompt_and_runtime_unchanged(tmp_path, monkeypatch):
    pin = source_fixture(tmp_path, monkeypatch)
    runtime, adapter = configs()
    output = tmp_path / "bundle.tar.gz"
    prepare_freehand.build_bundle(tmp_path, runtime, adapter, "Synthetic goal", output)
    with tarfile.open(output) as archive:
        assert (
            archive.extractfile("session/prompt.md").read()
            == (tmp_path / pin["prompt"]).read_bytes()
        )
        assert (
            archive.extractfile("freehand/runtime/agent.py").read()
            == (tmp_path / "src/freehand/runtime/agent.py").read_bytes()
        )
        assert "freehand/LICENSE" in archive.getnames()
        assert not any(Path(name).name == "auth.json" for name in archive.getnames())


def test_default_is_native_responses_without_mutating_input(tmp_path, monkeypatch):
    source_fixture(tmp_path, monkeypatch)
    runtime, adapter = configs()
    runtime.pop("provider")
    output = tmp_path / "bundle.tar.gz"
    prepare_freehand.build_bundle(tmp_path, runtime, adapter, "Synthetic goal", output)
    assert "provider" not in runtime
    with tarfile.open(output) as archive:
        assert json.load(archive.extractfile("session/config.json"))["provider"] == (
            "openai-responses"
        )
        provenance = json.load(archive.extractfile("model-provider.json"))
        assert provenance["configured_runtime_request_path"].endswith("/v1/responses")
        assert provenance["live_transport_verified"] is False


@pytest.mark.parametrize("reason", [None, "", " ", "x" * 1001])
def test_chat_requires_explicit_bounded_exception(tmp_path, monkeypatch, reason):
    source_fixture(tmp_path, monkeypatch)
    runtime, adapter = configs()
    runtime["provider"] = "openai-chat"
    with pytest.raises(ValueError, match="documented compatibility exception"):
        prepare_freehand.build_bundle(
            tmp_path,
            runtime,
            adapter,
            "",
            tmp_path / "bundle.tar.gz",
            chat_completions_exception=reason,
        )


def test_chat_exception_is_recorded_without_rewriting_native_config(tmp_path, monkeypatch):
    source_fixture(tmp_path, monkeypatch)
    runtime, adapter = configs()
    runtime["provider"] = "openai-chat"
    output = tmp_path / "bundle.tar.gz"
    reason = "Synthetic legacy transport compatibility; not frontier evaluation."
    prepare_freehand.build_bundle(
        tmp_path, runtime, adapter, "", output, chat_completions_exception=reason
    )
    with tarfile.open(output) as archive:
        assert json.load(archive.extractfile("session/config.json")) == runtime
        provenance = json.load(archive.extractfile("model-provider.json"))
        assert provenance["chat_completions_exception"] == reason
        assert provenance["configured_runtime_request_path"].endswith("/v1/chat/completions")


def test_responses_does_not_accept_a_mislabeled_chat_exception(tmp_path, monkeypatch):
    source_fixture(tmp_path, monkeypatch)
    runtime, adapter = configs()
    with pytest.raises(ValueError, match="cannot describe a Responses"):
        prepare_freehand.build_bundle(
            tmp_path,
            runtime,
            adapter,
            "",
            tmp_path / "bundle.tar.gz",
            chat_completions_exception="Synthetic obsolete exception",
        )


def test_responses_rejects_chat_only_settings_instead_of_silently_ignoring_them(
    tmp_path, monkeypatch
):
    source_fixture(tmp_path, monkeypatch)
    runtime, adapter = configs()
    runtime["request_extra"] = {"temperature": 0}
    with pytest.raises(ValueError, match="Chat-only"):
        prepare_freehand.build_bundle(tmp_path, runtime, adapter, "", tmp_path / "bundle.tar.gz")


@pytest.mark.parametrize("dirty,revision", [(True, None), (False, "different-revision")])
def test_unpinned_or_modified_upstream_is_not_adopted(tmp_path, monkeypatch, dirty, revision):
    source_fixture(tmp_path, monkeypatch, dirty=dirty, revision=revision)
    runtime, adapter = configs()
    with pytest.raises(ValueError, match="unchanged checkout"):
        prepare_freehand.build_bundle(tmp_path, runtime, adapter, "", tmp_path / "bundle.tar.gz")


@pytest.mark.parametrize(
    "change",
    [
        {"auth": "api_key"},
        {"api_key_env": "MODEL_KEY"},
        {"api_base": "https://untrusted.example/v1"},
    ],
)
def test_bundle_cannot_install_reusable_model_auth_or_alternate_model_route(
    tmp_path, monkeypatch, change
):
    source_fixture(tmp_path, monkeypatch)
    runtime, adapter = configs()
    with pytest.raises(ValueError, match="credential-free"):
        prepare_freehand.build_bundle(
            tmp_path, {**runtime, **change}, adapter, "", tmp_path / "bundle.tar.gz"
        )
