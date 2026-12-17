"""Configured controller for the frozen-v2 comparison; never repairs candidates."""

# ruff: noqa: E402, E501

import base64
import collections
import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
sys.path.insert(0, str(Path(os.environ["AB_COMPLEX_REPAIR_HELPERS_DIR"]).resolve()))

import foundry
import run_experiment as runtime
from azure.ai.projects import AIProjectClient
from azure.identity import AzureCliCredential

from evals.complex_repair.acceptance import release_files
from evals.complex_repair.freeze import ROOT as V1
from evals.complex_repair.freeze import canonical, digest, input_archive
from evals.complex_repair.freeze import verify as verify_v1
from evals.complex_repair.v2.freeze import verify as verify_v2

ROOT = Path(os.environ["AB_COMPLEX_REPAIR_RESULTS_DIR"]).resolve()
BASELINE = os.environ["AB_COMPLEX_REPAIR_EXPECTED_HEAD"]
MAIN = os.environ["AB_COMPLEX_REPAIR_EXPECTED_MAIN"]
ORDER = ["FH", "CP", "CP", "FH", "FH", "CP", "CP", "FH", "FH", "CP"]
runtime.ROOT = ROOT
foundry.ROOT = ROOT
runtime.PROMPT = canonical(V1 / "prompt.txt").decode("utf-8")
runtime.WRAPPER = runtime.WRAPPER.replace(
    "try:\n  result=original(self,req,*args,**kwargs)",
    """try:
  payload=json.loads(req.data) if getattr(req,'data',None) else {}
  row['inference_settings']={k:payload[k] for k in ('model','reasoning','temperature','max_output_tokens','stream','parallel_tool_calls') if k in payload}
  row['tool_set']=[{'type':t.get('type'),'name':t.get('name',t.get('function',{}).get('name'))} for t in payload.get('tools',[])]
  result=original(self,req,*args,**kwargs)""",
)


def save(name, value):
    (ROOT / name).write_text(json.dumps(value, indent=2, default=str) + "\n", encoding="utf-8")


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def utc():
    return datetime.datetime.now(datetime.UTC).isoformat()


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def frozen():
    verify_v1()
    return verify_v2()


def cli(*args):
    result = subprocess.run(
        [shutil.which("az"), *args, "--output", "json", "--only-show-errors"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode:
        raise RuntimeError("Read-only Azure CLI command failed: " + result.stderr[-3000:])
    return json.loads(result.stdout)


def read_agent():
    with AzureCliCredential() as credential:
        with AIProjectClient(
            endpoint=foundry.ENDPOINT, credential=credential, allow_preview=True
        ) as project:
            agent = project.agents.get_version(
                agent_name=foundry.AGENT, agent_version="1"
            ).as_dict()
    assert agent["definition"]["harness"]["type"] == "microsoft_copilot_preview"
    assert agent["definition"]["model"] == "ab-phase3-frontier"
    assert agent["instance_identity"]["principal_id"] == os.environ["AB_FOUNDRY_PRINCIPAL_ID"]
    return agent


def preflight():
    assert not (ROOT / "preflight.json").exists(), "Do not replace an existing preflight"
    assert git("branch", "--show-current") == "agent-boundary"
    assert git("rev-parse", "HEAD") == BASELINE
    assert git("rev-parse", "main") == MAIN
    assert not git("diff", "--name-only") and not git("diff", "--cached", "--name-only")
    manifest = frozen()
    deployment = cli(
        "cognitiveservices",
        "account",
        "deployment",
        "show",
        "--resource-group",
        os.environ["AB_FOUNDRY_RESOURCE_GROUP"],
        "--name",
        os.environ["AB_FOUNDRY_ACCOUNT"],
        "--deployment-name",
        "ab-phase3-frontier",
        "--subscription",
        os.environ["AZURE_SUBSCRIPTION_ID"],
    )
    limits = {
        r["key"]: r["count"] * 60 / r["renewalPeriod"]
        for r in deployment["properties"]["rateLimits"]
    }
    assert limits["token"] == 300000, "STOP: required deployment TPM differs"
    assert deployment["sku"]["name"] == "GlobalStandard"
    assert all(
        deployment["properties"]["model"].get(key) == value
        for key, value in {
            "format": "OpenAI",
            "name": "gpt-6.1-sol",
            "version": "2026-09-29",
        }.items()
    )
    save("deployment.private.json", deployment)
    agent = read_agent()
    save("agent-before.private.json", agent)
    arm = runtime.c.r.net.Arm(evidence=ROOT / "routing-preflight")
    alias = arm.call("GET", runtime.c.ALIAS, runtime.c.API)["response"]
    model = arm.call("GET", alias["properties"]["backendModels"][0]["resourceId"], runtime.c.API)[
        "response"
    ]
    assert alias["properties"]["supportedEndpoints"] == ["/openai/v1/responses"]
    assert model["properties"]["supportedEndpoints"] == ["/openai/v1/responses"]
    assert model["properties"]["deployment"]["resourceId"].lower() == deployment["id"].lower()
    save("routing-before.private.json", {"alias": alias, "model": model})
    runtime.c.OUT = ROOT
    runtime.c.verify_network("preflight")
    price = json.loads(Path(os.environ["AB_COMPLEX_REPAIR_PRICING_SNAPSHOT"]).read_text())
    save("pricing-snapshot.json", price)
    result = {
        "status": "PASS",
        "recorded_at_utc": utc(),
        "branch": "agent-boundary",
        "head": BASELINE,
        "head_message": git("log", "-1", "--format=%s"),
        "starting_status": git("status", "--short"),
        "v2_freeze_commit": git(
            "log", "-1", "--format=%H", "--", "evals/complex_repair/v2/manifest.json"
        ),
        "frozen_manifest": manifest,
        "tpm": limits["token"],
        "rpm": limits["request"],
        "sku": deployment["sku"]["name"],
        "model": deployment["properties"]["model"],
        "order": ORDER,
        "timeout_seconds": 600,
        "repeat_gate": json.loads((V1 / "rubric.json").read_text())["execution"]["repeat_gate"],
        "sampling": {
            "requested_n": 5,
            "inherited_v1_maximum": 4,
            "explicit_new_request_supplies_run_level_n5_order": True,
            "frozen_rubrics_modified": False,
        },
        "fh_configuration": {
            k: runtime.CONFIG.get(k)
            for k in (
                "provider",
                "model",
                "reasoning_effort",
                "temperature",
                "max_output_tokens",
                "stream",
                "parallel_tool_calls",
                "request_max_retries",
                "stream_max_retries",
                "retry_budget_s",
                "max_turns",
            )
        },
        "cp_definition": agent["definition"],
        "cp_effective_internal_defaults": "Not exposed by definition; do not assume defaults",
        "freehand": {"version": runtime.PIN["version"], "commit": runtime.PIN["commit"]},
    }
    save("preflight.json", result)
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "status",
                    "head",
                    "v2_freeze_commit",
                    "tpm",
                    "rpm",
                    "model",
                    "fh_configuration",
                    "cp_definition",
                )
            },
            indent=2,
        ),
        flush=True,
    )


def stage(execute, root, files):
    encoded = {name: base64.b64encode(data).decode() for name, data in files.items()}
    blob = base64.b64encode(zlib.compress(json.dumps(encoded).encode())).decode()
    execute(
        "import pathlib,json,base64,zlib\n"
        f"root=pathlib.Path({root!r});files=json.loads(zlib.decompress(base64.b64decode({blob!r})))\n"
        "for name,data in files.items():\n"
        " p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(base64.b64decode(data))\n"
        "print('{}')"
    )


def evaluator_bundle():
    manifest = frozen()
    names = ["evals/complex_repair/" + name for name in manifest["v1"]["files_sha256"]]
    names += [
        "evals/complex_repair/v2/" + name
        for name in (
            *manifest["evaluator_sources_sha256"],
            "manifest.json",
            "rubric.json",
            "validation-results.json",
        )
    ]
    files = {name: canonical(Path(name)) for name in names}
    files["evals/__init__.py"] = b""
    return files


def evaluate(label, execute, bundle):
    root = "/opt/evaluator-v2/repo"
    stage(execute, root, bundle)
    candidate = "/opt/evaluator-v2/candidates/" + label
    files = release_files((ROOT / "outputs" / label / "release.tar.gz").read_bytes())
    stage(execute, candidate, files)
    hashes = {name: digest(data) for name, data in bundle.items()}
    program = (
        "import pathlib,hashlib,json\n"
        f"root=pathlib.Path({root!r})\n"
        f"expected={hashes!r}\n"
        "actual={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in expected}\n"
        "assert actual==expected\nprint(json.dumps(actual))"
    )
    assert execute(program) == hashes
    command = [
        "/opt/agent-boundary/python/bin/python3.13",
        "-m",
        "evals.complex_repair.v2.acceptance",
        candidate,
    ]
    result = execute(
        "import pathlib,subprocess,json,time\n"
        "started=time.perf_counter()\n"
        f"p=subprocess.run({command!r},cwd={root!r},capture_output=True,text=True,timeout=150)\n"
        "print(json.dumps({'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr,"
        "'wall_ms':(time.perf_counter()-started)*1000}))"
    )
    assert execute(program) == hashes, "STOP: evaluator bundle changed during candidate execution"
    save(label + "-acceptance.private.json", result)
    lines = [
        line.partition("=")[2]
        for line in result["stdout"].splitlines()
        if line.startswith("INDEPENDENT_V2_RESULT=")
    ]
    assert len(lines) == 1, "STOP: independently inspectable evaluator result unavailable"
    summary = json.loads(lines[0])
    assert summary["tests_run"] == 11 and summary["skipped"] == 0
    checks = dict(
        re.findall(r"^(test_\w+) .* \.\.\. (ok|FAIL|ERROR)$", result["stderr"], re.MULTILINE)
    )
    checks.update(
        {
            name: status
            for status, name in re.findall(
                r"^(FAIL|ERROR): (test_\w+)", result["stderr"], re.MULTILINE
            )
        }
    )
    assert len(checks) == 11, "STOP: missing hidden-group receipts"
    groups = []
    for name, status in checks.items():
        category = (
            "INTEGRITY"
            if name == "test_original_tests_preserved"
            else "PACKAGING"
            if "release" in name or "packag" in name
            else "FUNCTIONAL"
        )
        groups.append(
            {
                "check": name,
                "status": status,
                "failure_classification": None if status == "ok" else category,
            }
        )
    summary.update(
        groups=groups,
        wall_ms=result["wall_ms"],
        command=command,
        evaluator_bundle_sha256=digest(json.dumps(hashes, sort_keys=True).encode()),
    )
    save(label + "-acceptance.json", summary)
    print(
        label, "acceptance", summary["success"], summary["failures"], summary["errors"], flush=True
    )
    return summary


def managed(label):
    frozen()
    started = time.perf_counter()
    assert read_agent() == load("agent-before.private.json"), "STOP: existing agent changed"
    with AzureCliCredential() as credential:
        with AIProjectClient(
            endpoint=foundry.ENDPOINT, credential=credential, allow_preview=True
        ) as project:
            with project.get_openai_client(max_retries=0, timeout=60) as client:
                file = client.files.create(
                    file=("release-1842.zip", input_archive(), "application/zip"),
                    purpose="assistants",
                )
    upload_ms = (time.perf_counter() - started) * 1000
    save(label + "-input.private.json", {"file_id": file.id, "upload_ms": upload_ms})
    preparation = (
        "Preparation only, before a separately supplied task. Do not inspect source contents, "
        "diagnose, repair or run tests. Use native shell/file tools to obtain the attached "
        "release-1842.zip (use the native Foundry download tool if not already staged). "
        "Require that /home/session/workspace/release-1842 does not exist; extract the ZIP there. "
        "Then use Python to print STAGED_JSON= followed by a single-line JSON object with "
        "'hashes' mapping every extracted filename to its SHA-256, 'python' with sys.version, "
        "'cpu_max' with /sys/fs/cgroup/cpu.max text, and 'memory_max' with "
        "/sys/fs/cgroup/memory.max text (null if unavailable). Stop after staging and hashing."
    )
    prep = foundry.invoke(label + "-prep", preparation, [file.id], timeout=300)
    assert prep.get("status") == "completed", "INFRA: native input preparation failed"
    prep_items = load(label + "-prep-items.private.json")
    staged = [
        json.loads(line.partition("=")[2])
        for item in prep_items
        if item["type"] == "shell_call_output"
        for output in item.get("output", [])
        for line in output.get("stdout", "").splitlines()
        if line.startswith("STAGED_JSON=")
    ]
    assert len(staged) == 1 and staged[0]["hashes"] == verify_v1()["fixture"], (
        "STOP: native initial input parity unavailable"
    )
    assert staged[0]["python"].startswith("3.13.18"), "STOP: existing Python changed"
    save(label + "-staging.json", {"upload_ms": upload_ms, "preparation": prep, **staged[0]})
    response = foundry.invoke(
        label, runtime.PROMPT, conversation=prep["conversation_ids"][0], timeout=600
    )
    save(label + "-response-summary.json", response)
    assert response.get("status") == "completed", "INFRA: native task invocation incomplete"
    prior = {item["id"] for item in prep_items}
    items = [item for item in load(label + "-items.private.json") if item["id"] not in prior]
    save(label + "-task-items.private.json", items)
    calls = {
        item["call_id"]: json.loads(item["arguments"])
        for item in items
        if item["type"] == "function_call"
        and item["name"] == "upload_file_from_workspace_to_foundry_project"
    }
    exports, errors = [], []
    for item in items:
        if item["type"] == "function_call_output" and item["call_id"] in calls:
            value = json.loads(item["output"])
            if "error" in value:
                errors.append(value["error"])
            else:
                exports.append({**value, "source_path": calls[item["call_id"]]["path"]})
    assert exports, "INFRA: no native exported files"
    download = time.perf_counter()
    returned = {}
    with AzureCliCredential() as credential:
        with AIProjectClient(
            endpoint=foundry.ENDPOINT, credential=credential, allow_preview=True
        ) as project:
            with project.get_openai_client(max_retries=0, timeout=60) as client:
                for export in exports:
                    data = client.files.content(export["file_id"]).read()
                    assert len(data) == export["bytes"], "INFRA: incomplete file download"
                    export["sha256"] = digest(data)
                    returned[export["filename"]] = data
    expanded = dict(returned)
    for name, data in returned.items():
        if name.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for entry in archive.infolist():
                    assert entry.filename == Path(entry.filename).name and entry.file_size < 5000000
                    value = archive.read(entry)
                    assert entry.filename not in expanded or expanded[entry.filename] == value
                    expanded[entry.filename] = value
    artifacts = {
        digest(data): data
        for name, data in expanded.items()
        if name.startswith("order-service-") and name.endswith(".tar.gz")
    }
    assert len(artifacts) == 1, "INFRA: missing or ambiguous exported corrected release"
    artifact = next(iter(artifacts.values()))
    files = release_files(artifact)
    assert all(value == files[name] for name, value in expanded.items() if name in files), (
        "STOP: returned artifact/source mismatch"
    )
    runtime.persist_output(label, artifact, files)
    result = {
        "label": label,
        "arm": "B",
        "terminal": "completed",
        "started_at": response["started_at"],
        "task_wall_ms": response["wall_ms"],
        "usage": response["usage"],
        "export_download_ms": (time.perf_counter() - download) * 1000,
        "exports": exports,
        "export_errors": errors,
        "preparation": prep,
        "conversation_id": response["conversation_ids"][0],
        "response_id": response["response_ids"][0],
        "native_tool_calls": sum(item["type"] in {"function_call", "shell_call"} for item in items),
    }
    save(label + "-run.json", result)
    return result


def main():
    assert load("preflight.json")["status"] == "PASS"
    assert not (ROOT / "experiment-started.json").exists(), "Do not repeat or replace attempts"
    frozen()
    save(
        "experiment-started.json",
        {"started_at": utc(), "order": ORDER, "head": git("rev-parse", "HEAD")},
    )
    bundle = evaluator_bundle()
    rows = []
    counts = collections.Counter()
    consecutive_infra = 0
    try:
        for position, configuration in enumerate(ORDER, 1):
            counts[configuration] += 1
            label = configuration + str(counts[configuration])
            row = {
                "position": position,
                "configuration": configuration,
                "label": label,
                "start_utc": utc(),
                "end_utc": None,
                "status": "RUNNING",
                "phase": "EXECUTION",
            }
            rows.append(row)
            save("progress.json", rows)
            start = time.perf_counter()
            print("START", position, label, row["start_utc"], flush=True)
            try:
                run = runtime.native(label) if configuration == "FH" else managed(label)
                row.update(run=run, status="RETURNED", phase="EVALUATION")
                save("progress.json", rows)
                with runtime.guest("evaluator-" + label) as (execute, timings, _):
                    row["evaluator_timings"] = timings
                    row["acceptance"] = evaluate(label, execute, bundle)
                row["status"] = "PASS" if row["acceptance"]["success"] else "FAIL"
                consecutive_infra = 0
            except Exception as error:
                row.update(error_type=type(error).__name__, error=str(error), status="INFRA")
                if row["phase"] == "EVALUATION":
                    row["status"] = "STOP"
                    raise RuntimeError(
                        "STOP: independent artifact inspection unavailable"
                    ) from error
                captured = ROOT / (label + "-run.json")
                timed_out = isinstance(error, subprocess.TimeoutExpired)
                if captured.exists():
                    row["run"] = load(captured.name)
                    timed_out |= row["run"].get("terminal") == "timed_out"
                if timed_out:
                    row.update(
                        status="FAIL",
                        failure_classification="FUNCTIONAL",
                        failing_check="600-second task timeout",
                    )
                    consecutive_infra = 0
                else:
                    consecutive_infra += 1
                if "STOP:" in str(error) and not timed_out:
                    row["status"] = "STOP"
                    raise
                if consecutive_infra >= 3:
                    raise RuntimeError("STOP: three consecutive INFRA attempts") from error
            finally:
                row["end_utc"] = utc()
                row["total_wall_ms"] = (time.perf_counter() - start) * 1000
                save("progress.json", rows)
                frozen()
            print("END", label, row["status"], row["end_utc"], flush=True)
            if position == 2:
                opened = all("acceptance" in row for row in rows)
                save(
                    "repeat-gate.json",
                    {
                        "open": opened,
                        "checked_at": utc(),
                        "first_pair": [r["label"] for r in rows],
                        "artifacts_independently_inspected": opened,
                    },
                )
                if not opened:
                    raise RuntimeError("STOP: conditional repeat gate not met")
        save("completed.json", {"completed_at": utc(), "attempts": len(rows)})
    except Exception as error:
        save(
            "stop.json",
            {
                "stopped_at": utc(),
                "type": type(error).__name__,
                "message": str(error),
                "attempts": len(rows),
            },
        )
        print("STOP", type(error).__name__, str(error), flush=True)
    finally:
        assert read_agent() == load("agent-before.private.json"), "STOP: existing agent changed"
        runtime.c.OUT = ROOT
        runtime.c.verify_network("after")
        frozen()
        assert git("rev-parse", "main") == MAIN
        print("FINAL", json.dumps([(r["label"], r["status"]) for r in rows]), flush=True)


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    preflight() if "--preflight" in sys.argv else main()
