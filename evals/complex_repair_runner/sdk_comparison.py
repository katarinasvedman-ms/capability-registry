"""Counterbalanced FH/SDK execution; all candidate execution stays in ACA guests."""

from __future__ import annotations

import argparse
import base64
import collections
import datetime
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

ORDER = ["FH", "SDK", "SDK", "FH", "FH", "SDK", "SDK", "FH", "FH", "SDK"]


def utc():
    return datetime.datetime.now(datetime.UTC).isoformat()


def sdk_metrics(rows, outcome):
    requests = [r for r in rows if r["kind"] == "request"]
    usage = [r["data"] for r in rows if r.get("event") == "assistant.usage"]
    wire_usage = [
        r["usage"] for r in rows if r["kind"] == "response" and isinstance(r.get("usage"), dict)
    ]
    hooks = [r["data"] for r in rows if r["kind"] == "pre_tool"]
    starts = [r["data"] for r in rows if r.get("event") == "tool.execution_start"]
    hook_ids = {r["toolCallId"] for r in hooks}
    if any(r["tool_call_id"] not in hook_ids for r in starts):
        raise RuntimeError("SDK executed a tool without a pre-tool telemetry receipt")
    tools = collections.Counter(r["toolName"] for r in hooks)
    complete_usage = len(wire_usage) == sum(
        r["kind"] == "http" and r["status"] == 200 for r in rows
    )
    if complete_usage and wire_usage:
        counts = {
            "input_tokens": sum(r["input_tokens"] for r in wire_usage),
            "output_tokens": sum(r["output_tokens"] for r in wire_usage),
            "cached_input_tokens": sum(
                (r.get("input_tokens_details") or {}).get("cached_tokens", 0) for r in wire_usage
            ),
            "reasoning_tokens": sum(
                (r.get("output_tokens_details") or {}).get("reasoning_tokens", 0)
                for r in wire_usage
            ),
        }
    else:
        counts = {
            "input_tokens": sum(r.get("input_tokens", 0) for r in usage) if usage else None,
            "output_tokens": sum(r.get("output_tokens", 0) for r in usage) if usage else None,
            "cached_input_tokens": sum(r.get("cache_read_tokens") or 0 for r in usage)
            if usage
            else None,
            "reasoning_tokens": sum(r.get("reasoning_tokens") or 0 for r in usage)
            if usage
            else None,
        }
    counts["cache_write_tokens"] = (
        sum(r.get("cache_write_tokens") or 0 for r in usage) if usage else None
    )
    return {
        **counts,
        "model_requests": len(requests),
        "usage_source": "wire Responses" if complete_usage and wire_usage else "SDK usage events",
        "usage_events": len(usage),
        "tools_by_name": dict(tools),
        "shell_calls": tools["bash"],
        "file_calls": tools["view"],
        "apply_patch_calls": tools["apply_patch"],
        "governed_calls": sum(r["kind"] == "business_start" for r in rows),
        "tool_calls": len(hooks),
        "pre_hook_coverage_verified": True,
        "active_seconds": outcome["active_ms"] / 1000 if "active_ms" in outcome else None,
        "inference_settings": [r["settings"] for r in requests],
        "advertised_tools": [r["tools"] for r in requests],
        "http_receipts": [r for r in rows if r["kind"] == "http"],
        "guest_authorization_header_observed": any(
            r["credential_in_guest_request"] for r in requests
        ),
    }


def fh_metrics(run):
    meta = run.get("meta") or {}
    return {
        "model_requests": len(run["wire"]) if "wire" in run else meta.get("model_calls"),
        "native_model_calls": meta.get("model_calls"),
        "input_tokens": meta.get("input_tokens"),
        "output_tokens": meta.get("output_tokens"),
        "cached_input_tokens": meta.get("cached_tokens"),
        "cache_write_tokens": meta.get("cache_write_tokens"),
        "reasoning_tokens": meta.get("reasoning_tokens"),
        "tools_by_name": {"bash": meta.get("bash_calls"), "apply_patch": meta.get("patches")},
        "shell_calls": meta.get("bash_calls"),
        "file_calls": 0,
        "file_call_note": "FH reads/writes through bash; not separately exposed",
        "apply_patch_calls": meta.get("patches"),
        "governed_calls": run.get("governed_mailbox_requests"),
        "tool_calls": meta.get("tool_calls"),
        "active_seconds": meta.get("elapsed_s"),
        "active_time_source": "FH native elapsed_s; controller launch window retained separately",
        "inference_settings": [r.get("inference_settings") for r in run.get("wire", [])],
        "advertised_tools": [r.get("tool_set") for r in run.get("wire", [])],
        "http_receipts": run.get("wire", []),
        "usage_source": "FH native metadata",
    }


def reference_cost(metrics, pricing):
    keys = ("input_tokens", "output_tokens", "cached_input_tokens", "cache_write_tokens")
    if any(metrics.get(k) is None for k in keys):
        return None
    total, output, cached, writes = (metrics[k] for k in keys)
    ordinary = total - cached - writes
    if ordinary < 0:
        raise ValueError("Cache accounting exceeds total input; do not fabricate a price")
    prices = pricing["per_million_tokens"]
    return (
        ordinary * prices["uncached_nonwrite_input"]
        + cached * prices["cached_input"]
        + writes * prices["cache_write_30m"]
        + output * prices["output"]
    ) / 1_000_000


def sdk_attempt(base, label, package):
    runtime = base.runtime
    manifest = json.loads((package / "sdk-package-manifest.json").read_text())
    bundle = package / "sdk-bundle.tar.gz"
    if base.digest(bundle.read_bytes()) != manifest["bundle_sha256"]:
        raise RuntimeError("SDK bundle changed after verification")
    with runtime.guest(label, native=True) as (execute, timings, _):
        stage = time.perf_counter()
        runtime.upload(execute, bundle, "sdk")
        expected = {
            **{"sdk-runtime/" + k: v for k, v in manifest["runtime_files"].items()},
            **{"app/" + k: v for k, v in manifest["harness_files"].items()},
        }
        hash_program = (
            "import pathlib,hashlib,json\n"
            "root=pathlib.Path('/opt/agent-boundary')\n"
            "actual={k:hashlib.sha256((root/k).read_bytes()).hexdigest() "
            f"for k in {expected!r}}}\n"
            f"assert actual=={expected!r},'SDK runtime/harness changed'\nprint('{{}}')"
        )
        execute(hash_program)
        timings["sdk_staging_ms"] = (time.perf_counter() - stage) * 1000
        root = "/opt/agent-boundary"
        workspace = root + "/runs/" + label + "/workspace"
        session = root + "/runs/" + label + "/session"
        stage = time.perf_counter()
        runtime.write(execute, workspace + "/data/release-1842.zip", base.input_archive())
        staged = execute(
            "import pathlib,zipfile,hashlib,json\n"
            f"root=pathlib.Path({workspace!r});(root/'outputs').mkdir(parents=True)\n"
            "with zipfile.ZipFile(root/'data/release-1842.zip') as archive:\n"
            " archive.extractall(root/'release-1842')\n"
            "print(json.dumps({'hashes':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() "
            "for p in (root/'release-1842').iterdir() if p.is_file()}}))"
        )
        if staged["hashes"] != base.verify_v1()["fixture"]:
            raise RuntimeError("Frozen initial snapshot mismatch")
        timings["fixture_staging_ms"] = (time.perf_counter() - stage) * 1000
        base.save(label + "-staging.json", {**timings, **staged})
        config = {**runtime.ADAPTER, "lease_mailbox": root + "/mailbox"}
        runtime.write(execute, root + "/sdk-boundary.json", json.dumps(config).encode())
        runtime.write(execute, root + "/sdk-task.txt", runtime.PROMPT.encode())
        command = [
            root + "/python/bin/python3.13",
            root + "/app/harnesses/copilot_sdk_agent/guest.py",
            "--runtime",
            root + "/sdk-runtime/copilot-runtime",
            "--workspace",
            workspace,
            "--session",
            session,
            "--boundary",
            root + "/sdk-boundary.json",
            "--prompt",
            root + "/sdk-task.txt",
        ]
        started = time.perf_counter()
        started_at = utc()
        launch = execute(
            "import pathlib,subprocess,os,json\n"
            f"root=pathlib.Path({workspace!r});log=(root/'launch.log').open('wb')\n"
            "env={**os.environ,'PYTHONPATH':'/opt/agent-boundary/sdk-deps:/opt/agent-boundary/app',"
            "'PATH':'/opt/agent-boundary/python/bin:'+os.environ['PATH']}\n"
            f"p=subprocess.Popen({command!r},cwd=root,env=env,stdout=log,"
            "stderr=subprocess.STDOUT,start_new_session=True)\n"
            "print(json.dumps({'pid':p.pid}))"
        )
        terminal = "timed_out"
        try:
            while time.perf_counter() - started < 600:
                state = execute(
                    "import pathlib,json\n"
                    f"proc=pathlib.Path('/proc/{launch['pid']}/stat')\n"
                    "print(json.dumps({'process':proc.read_text().split()[2] "
                    "if proc.exists() else None}))"
                )
                if state["process"] in (None, "Z"):
                    terminal = "completed"
                    break
                time.sleep(1)
        finally:
            if terminal == "timed_out":
                execute(
                    "import pathlib,os,signal\n"
                    f"p=pathlib.Path('/proc/{launch['pid']}/stat')\n"
                    "if p.exists() and p.read_text().split()[2]!='Z':\n"
                    f" os.killpg({launch['pid']},signal.SIGTERM)\nprint('{{}}')"
                )
        task_ms = (time.perf_counter() - started) * 1000
        exporting = time.perf_counter()
        final = execute(
            "import pathlib,json,base64\n"
            f"session=pathlib.Path({session!r});workspace=pathlib.Path({workspace!r})\n"
            "print(json.dumps({'session':{str(p.relative_to(session)):"
            "p.read_text(errors='replace') "
            "for p in session.rglob('*') if p.is_file() and p.stat().st_size<2000000},"
            "'artifacts':{str(p.relative_to(workspace)):base64.b64encode(p.read_bytes()).decode() "
            "for p in workspace.rglob('*.tar.gz') if p.stat().st_size<5000000},"
            "'sources':{p.name:base64.b64encode(p.read_bytes()).decode() "
            "for p in (workspace/'release-1842').iterdir() if p.is_file() "
            "and p.suffix not in ('.sqlite','.db')},"
            "'launch_log':(workspace/'launch.log').read_text(errors='replace')}))"
        )
        execute(hash_program)
        base.save(label + "-runtime.private.json", final)
        outcome = json.loads(final["session"].get("outcome.json", "{}"))
        rows = [json.loads(r) for r in final["session"].get("telemetry.jsonl", "").splitlines()]
        metrics = sdk_metrics(rows, outcome)
        if metrics["active_seconds"] is None:
            metrics["active_seconds"] = task_ms / 1000
            metrics["active_time_source"] = "Controller launch-to-termination; child outcome absent"
        else:
            metrics["active_time_source"] = (
                "SDK child lifecycle; controller window retained separately"
            )
        if any(
            r["kind"] == "request" and (r["method"] != "POST" or r["path"] != runtime.c.NEW_PATH)
            for r in rows
        ):
            raise RuntimeError("SDK model routing differed from the pinned Responses path")
        result = {
            "label": label,
            "started_at": started_at,
            "terminal": terminal if terminal == "timed_out" else outcome.get("status", "failed"),
            "task_wall_ms": task_ms,
            "export_ms": (time.perf_counter() - exporting) * 1000,
            "timings": timings,
            "outcome": outcome,
            "metrics": metrics,
        }
        base.save(label + "-run.json", result)
        if terminal == "timed_out":
            raise TimeoutError("600-second task timeout")
        if outcome.get("status") != "completed":
            if any(r.get("status") in (429, 500, 502, 503, 504) for r in metrics["http_receipts"]):
                raise ConnectionError("INFRA: SDK model service/retry exhaustion")
            raise ValueError("SDK did not complete its native task")
        sources = {k: base64.b64decode(v) for k, v in final["sources"].items()}
        version = sources.get("VERSION", b"").decode().strip()
        candidates = {
            base.digest(content): content
            for name, value in final["artifacts"].items()
            if Path(name).name == "order-service-" + version + ".tar.gz"
            for content in [base64.b64decode(value)]
        }
        if len(candidates) != 1:
            raise ValueError("Missing or ambiguous declared corrected release")
        artifact = next(iter(candidates.values()))
        files = base.release_files(artifact)
        if any(files[name] != data for name, data in sources.items() if name in files):
            raise ValueError("Returned artifact/source mismatch")
        runtime.persist_output(label, artifact, files)
        return result


def main(args):
    if (
        subprocess.check_output(["git", "branch", "--show-current"], text=True).strip()
        != "agent-boundary"
    ):
        raise RuntimeError("Development branch required")
    args.output.mkdir(parents=True, exist_ok=False)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    main_head = subprocess.check_output(["git", "rev-parse", "main"], text=True).strip()
    os.environ.update(
        AB_COMPLEX_REPAIR_HELPERS_DIR=str(args.helpers.resolve()),
        AB_COMPLEX_REPAIR_RESULTS_DIR=str(args.output.resolve()),
        AB_COMPLEX_REPAIR_EXPECTED_HEAD=head,
        AB_COMPLEX_REPAIR_EXPECTED_MAIN=main_head,
    )
    from evals.complex_repair_runner import controller as base

    base.runtime.WRAPPER = base.runtime.WRAPPER.replace(
        "runpy.run_path(",
        "import atexit\n"
        "def record_business_requests():\n"
        " requests=list((root/'mailbox/requests').glob('*.json'))\n"
        " (session/'business-telemetry.json').write_text("
        "json.dumps({'mailbox_requests':len(requests)}))\n"
        "atexit.register(record_business_requests)\n"
        "runpy.run_path(",
    )
    base.runtime.WRAPPER = base.runtime.WRAPPER.replace(
        "row={'method':", "row={'at':time.time(),'method':"
    ).replace(
        "row.update(error=type(error).__name__,status=getattr(error,'code',None))",
        "row.update(error=type(error).__name__,status=getattr(error,'code',None),"
        "retry_after=(getattr(error,'headers',None) or {}).get('retry-after'))",
    )
    proof = json.loads((args.verification / "verification.json").read_text())
    independent = json.loads((args.verification / "independent-verification.json").read_text())
    if independent.get("success") is not True:
        raise RuntimeError("Independent backend/audit verification required")
    package_manifest = json.loads((args.package / "sdk-package-manifest.json").read_text())
    if not proof["success"] or package_manifest != json.loads(
        (args.verification / "sdk-package-manifest.json").read_text()
    ):
        raise RuntimeError("Verified SDK package required")
    for name, digest in package_manifest["harness_files"].items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != digest:
            raise RuntimeError("Harness source changed since live verification")
    manifest = base.frozen()
    arm = base.runtime.c.r.net.Arm(evidence=args.output / "model-routing")
    alias = arm.call("GET", base.runtime.c.ALIAS, base.runtime.c.API)["response"]
    model = arm.call(
        "GET", alias["properties"]["backendModels"][0]["resourceId"], base.runtime.c.API
    )["response"]
    deployment = arm.call("GET", model["properties"]["deployment"]["resourceId"], "2025-06-01")[
        "response"
    ]
    limits = {
        r["key"]: r["count"] * 60 / r["renewalPeriod"]
        for r in deployment["properties"]["rateLimits"]
    }
    if (
        limits["token"] != 300000
        or deployment["name"] != "ab-phase3-frontier"
        or deployment["properties"]["model"]
        != {"format": "OpenAI", "name": "gpt-6.1-sol", "version": "2026-09-29"}
        or alias["properties"]["supportedEndpoints"] != ["/openai/v1/responses"]
        or model["properties"]["supportedEndpoints"] != ["/openai/v1/responses"]
    ):
        raise RuntimeError("Pinned model/TPM/Responses route preflight failed")
    base.save("deployment.private.json", deployment)
    base.runtime.c.OUT = args.output.resolve()
    base.runtime.c.verify_network("preflight")
    pricing = json.loads(args.pricing.read_text())
    base.save("pricing-snapshot.json", pricing)
    base.save(
        "preflight.json",
        {
            "head": head,
            "main": main_head,
            "recorded_at": utc(),
            "limits": limits,
            "frozen": manifest,
            "freehand": base.runtime.PIN,
            "fh_config": base.runtime.CONFIG,
            "sdk_manifest": package_manifest,
            "sdk_verification": proof,
            "order": ORDER,
            "timeout_seconds": 600,
        },
    )
    evaluator_bundle = base.evaluator_bundle()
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
                "status": "RUNNING",
            }
            rows.append(row)
            base.save("progress.json", rows)
            print("START", position, label, row["start_utc"], flush=True)
            started = time.perf_counter()
            evaluating = False
            try:
                run = (
                    base.runtime.native(label)
                    if configuration == "FH"
                    else sdk_attempt(base, label, args.package)
                )
                row["run"] = run
                evaluating = True
                with base.runtime.guest("evaluator-" + label) as (execute, timings, _):
                    row["evaluator_timings"] = timings
                    row["acceptance"] = base.evaluate(label, execute, evaluator_bundle)
                row["status"] = "PASS" if row["acceptance"]["success"] else "FAIL"
                consecutive_infra = 0
            except Exception as error:
                captured = args.output / (label + "-run.json")
                if captured.exists():
                    row["run"] = json.loads(captured.read_text())
                run = row.get("run", {})
                terminal = run.get("terminal")
                infra = (
                    evaluating
                    or isinstance(error, (ConnectionError, OSError))
                    or not captured.exists()
                )
                if terminal == "failed" and any(
                    receipt.get("status") in (429, 500, 502, 503, 504)
                    for receipt in run.get("wire", [])
                ):
                    infra = True
                timeout = isinstance(error, TimeoutError) or terminal == "timed_out"
                row.update(
                    status="FAIL" if timeout or not infra else "INFRA",
                    failure_classification="FUNCTIONAL"
                    if timeout
                    else "NO_DELIVERABLE"
                    if not infra
                    else None,
                    failing_check="600-second task timeout" if timeout else str(error),
                    error_type=type(error).__name__,
                )
                consecutive_infra = consecutive_infra + 1 if row["status"] == "INFRA" else 0
            finally:
                run = row.get("run", {})
                if run:
                    if configuration == "FH":
                        private = args.output / (label + "-runtime.private.json")
                        if private.exists():
                            exported = json.loads(private.read_text())
                            receipt = exported["session"].get("business-telemetry.json")
                            if receipt:
                                run["governed_mailbox_requests"] = json.loads(receipt)[
                                    "mailbox_requests"
                                ]
                    metrics = fh_metrics(run) if configuration == "FH" else run.get("metrics", {})
                    metrics["reference_cost_usd"] = reference_cost(metrics, pricing)
                    metrics["throttles"] = [
                        r for r in metrics["http_receipts"] if r.get("status") == 429
                    ]
                    metrics["confounded_by_429"] = bool(metrics["throttles"])
                    row["metrics"] = metrics
                    if configuration == "FH":
                        row["agent_explanation"] = (run.get("meta") or {}).get("finish_summary")
                    else:
                        row["agent_explanation"] = run.get("outcome", {}).get("explanation")
                output = args.output / (label + "-output.json")
                if output.exists():
                    row["artifact"] = json.loads(output.read_text())
                row["end_utc"] = utc()
                row["total_wall_ms"] = (time.perf_counter() - started) * 1000
                base.save("progress.json", rows)
                base.frozen()
            print("END", label, row["status"], row["end_utc"], flush=True)
            if consecutive_infra >= 3:
                raise RuntimeError("Three consecutive INFRA attempts")
            if position == 2:
                gate = all(
                    r.get("acceptance") and r["run"]["terminal"] in ("completed",) for r in rows
                )
                base.save("repeat-gate.json", {"open": gate, "checked_at": utc()})
                if not gate:
                    raise RuntimeError("Conditional native-workflow repeat gate did not open")
        base.save("completed.json", {"attempts": len(rows), "at": utc()})
    except Exception as error:
        base.save("stop.json", {"type": type(error).__name__, "error": str(error), "at": utc()})
        raise
    finally:
        base.runtime.c.OUT = args.output.resolve()
        base.runtime.c.verify_network("after")
        base.frozen()
        if subprocess.check_output(["git", "rev-parse", "main"], text=True).strip() != main_head:
            raise RuntimeError("Main changed")
        print("FINAL", [(r["label"], r["status"]) for r in rows], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("helpers", "output", "package", "verification", "pricing"):
        parser.add_argument("--" + name, type=Path, required=True)
    main(parser.parse_args())
