"""Build a credential-free, pinned Freehand bundle; does not provision or contact Azure."""

from __future__ import annotations

import argparse
import io
import json
import subprocess
import tarfile
from pathlib import Path

from adapters.freehand.client import GatewayClient

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "adapters" / "freehand" / "reference.json"


def build_bundle(source, config, adapter, task, output, *, chat_completions_exception=None):
    source = Path(source)
    pin = json.loads(PIN.read_text())

    def git(*args):
        return subprocess.check_output(["git", "-C", str(source), *args], text=True).strip()

    if git("rev-parse", "HEAD") != pin["commit"] or git(
        "status", "--porcelain", "--untracked-files=no"
    ):
        raise ValueError("An unchanged checkout of the exact official Freehand commit is required")
    client = GatewayClient(adapter)
    config = {"provider": "openai-responses", **config}
    if (
        config.get("auth") != "none"
        or config.get("api_key_env")
        or config.get("provider") not in {"openai-responses", "openai-chat"}
        or config.get("api_base")
        != "https://" + client.config["gateway_url"].split("/")[2] + "/default/models/openai/v1"
    ):
        raise ValueError("Freehand must use the credential-free, separately allowed model route")
    if config["provider"] == "openai-chat":
        if (
            not isinstance(chat_completions_exception, str)
            or not chat_completions_exception.strip()
            or len(chat_completions_exception) > 1000
        ):
            raise ValueError("Chat Completions requires a documented compatibility exception")
    elif chat_completions_exception is not None:
        raise ValueError("A Chat Completions exception cannot describe a Responses configuration")
    if config["provider"] == "openai-responses" and config.get("request_extra"):
        raise ValueError("request_extra is Chat-only; use documented native Responses settings")
    interface = "responses" if config["provider"] == "openai-responses" else "chat/completions"
    files = git("ls-tree", "-r", "--name-only", pin["commit"], "src/freehand/runtime").splitlines()
    files = [name for name in files if name.endswith(".py")]
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(output, "w:gz") as archive:
        for name in [*files, pin["prompt"], "LICENSE", "THIRD_PARTY_NOTICES.md"]:
            destination = (
                "freehand/runtime/" + Path(name).name
                if name in files
                else "freehand/" + Path(name).name
            )
            archive.add(source / name, arcname=destination, recursive=False)
        paths = [
            "adapters/__init__.py",
            "adapters/core/__init__.py",
            "adapters/core/registry.py",
            "capability_registry/__init__.py",
            "tools/__init__.py",
            "tools/sandbox_isolation.py",
        ]
        paths += [
            str(path.relative_to(ROOT)).replace("\\", "/")
            for path in (ROOT / "adapters" / "freehand").glob("*.py")
        ]
        for name in paths:
            archive.add(ROOT / Path(name), arcname="app/" + name, recursive=False)
        generated = {
            "session/config.json": json.dumps(config).encode(),
            "model-provider.json": json.dumps(
                {
                    "provider": config["provider"],
                    "configured_runtime_request_path": "/default/models/openai/v1/" + interface,
                    "chat_completions_exception": chat_completions_exception,
                    "live_transport_verified": False,
                }
            ).encode(),
            "session/task.md": task.encode(),
            "session/prompt.md": (source / pin["prompt"]).read_bytes(),
            "workspace/boundary.json": json.dumps(adapter).encode(),
            "reference.json": PIN.read_bytes(),
            "bin/agent-boundary": (
                b"#!/opt/agent-boundary/python/bin/python3.13\n"
                b"import os, sys\n"
                b"sys.path.insert(0, '/opt/agent-boundary/app')\n"
                b"from adapters.freehand.__main__ import main\n"
                b"os.environ.setdefault('AGENT_BOUNDARY_CONFIG', "
                b"'/opt/agent-boundary/workspace/boundary.json')\n"
                b"raise SystemExit(main())\n"
            ),
        }
        for name, data in generated.items():
            member = tarfile.TarInfo(name)
            member.size = len(data)
            member.mode = 0o700 if name.startswith("bin/") else 0o600
            archive.addfile(member, io.BytesIO(data))
    return pin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--runtime-config", type=Path, required=True)
    parser.add_argument("--adapter-config", type=Path, required=True)
    parser.add_argument("--task", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--chat-completions-exception")
    args = parser.parse_args()
    pin = build_bundle(
        args.source,
        json.loads(args.runtime_config.read_text()),
        json.loads(args.adapter_config.read_text()),
        args.task.read_text(),
        args.output,
        chat_completions_exception=args.chat_completions_exception,
    )
    print(json.dumps({"commit": pin["commit"], "output": str(args.output)}))


if __name__ == "__main__":
    main()
