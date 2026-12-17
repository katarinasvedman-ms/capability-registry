"""Fixed-order Task 2 controller; never executes candidate code on this host."""

import argparse
import base64
import collections
import datetime
import hashlib
import importlib
import json
import subprocess
import sys
import tarfile
import time
from pathlib import Path

from evals.complex_repair.freeze import verify as release_v1
from evals.complex_repair.v2.freeze import verify as release_v2
from evals.complex_repair_runner.sdk_comparison import fh_metrics, reference_cost, sdk_metrics
from evals.invoice_reconciliation.evaluate import FILES, verify_bundle
from evals.invoice_reconciliation.freeze import ROOT as KIT

ROOT = "/opt/agent-boundary"
CONTROL = "/opt/invoice-controller"
OBSERVER = r"""
import json,pathlib,runpy,sys,time,urllib.request,urllib.parse,os
root=pathlib.Path('/opt/agent-boundary')
session=pathlib.Path(os.environ['FREEHAND_SESSION'])
job=json.loads((root/'invoice-job.json').read_text())
original=urllib.request.OpenerDirector.open
counter=0
def append(row):
 with (session/'wire.jsonl').open('a') as out:out.write(json.dumps(row)+'\n')
def observed(self,req,*args,**kwargs):
 global counter
 url=urllib.parse.urlsplit(req.full_url if hasattr(req,'full_url') else req)
 payload=json.loads(req.data) if getattr(req,'data',None) else {}
 model_request='model' in payload or url.path.startswith('/default/models/')
 if not model_request:return original(self,req,*args,**kwargs)
 if (getattr(req,'method','GET')!='POST' or
     url.scheme!='https' or url.hostname!=urllib.parse.urlsplit(job['model_base']).hostname or
     url.path!='/default/models/openai/v1/responses' or
     payload.get('model')!='gpt-6.1-sol-phase3'):
  raise RuntimeError('Model request escaped pinned Responses route')
 counter+=1
 row={'at':time.time(),'kind':'request','request_index':counter,'method':'POST','path':url.path,
      'inference_settings':{k:payload[k] for k in
      ('model','reasoning','temperature','max_output_tokens','stream','parallel_tool_calls')
      if k in payload},
      'tool_set':[{'type':t.get('type'),'name':t.get('name',t.get('function',{}).get('name'))}
                  for t in payload.get('tools',[])],
      'guest_authorization_header':any(k.lower()=='authorization' for k in req.headers)}
 append(row)
 start=time.perf_counter()
 try:result=original(self,req,*args,**kwargs)
 except Exception as error:
  append({'at':time.time(),'kind':'http','request_index':counter,
          'error':type(error).__name__,'status':getattr(error,'code',None),
          'retry_after':(getattr(error,'headers',None) or {}).get('retry-after')})
  raise
 append({'at':time.time(),'kind':'http','request_index':counter,'status':result.status,
         'headers_ms':(time.perf_counter()-start)*1000,
         'retry_after':result.headers.get('retry-after')})
 return result
urllib.request.OpenerDirector.open=observed
sys.path.insert(0,str(root/'freehand/runtime'))
runpy.run_path(str(root/'freehand/runtime/agent.py'),run_name='__main__')
"""

SDK_READINESS = r"""
import asyncio,json,os
from copilot import CopilotClient,RuntimeConnection
from copilot.copilot_request_handler import CopilotRequestHandler
class NeverModel(CopilotRequestHandler):
 async def send_request(self,*args,**kwargs):
  raise RuntimeError('Readiness must not call a model')
def deny(request):
 raise RuntimeError('Readiness must not request external networking')
async def main():
 c=CopilotClient(connection=RuntimeConnection.for_stdio(
 path='/opt/agent-boundary/sdk-runtime/copilot-runtime'),
 working_directory=os.getcwd(),base_directory=os.environ['HOME'],env=dict(os.environ),
 use_logged_in_user=False,request_handler=NeverModel(),
 network={'scope':'runtime','resolve_proxy':deny})
 try:
  await c.start()
  print(json.dumps(await c.get_status(),default=str))
 finally:await c.stop()
asyncio.run(main())
"""


class HardRequirementError(RuntimeError):
    pass


def utc():
    return datetime.datetime.now(datetime.UTC).isoformat()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, default=str) + "\n")
    temporary.replace(path)


def encoded(value):
    return base64.b64encode(value).decode()


def guest_call(execute, function):
    return execute(
        "import runpy,json,pathlib\n"
        f"api=runpy.run_path({ROOT + '/invoice-control.py'!r})\n"
        f"job=json.loads(pathlib.Path({ROOT + '/invoice-job.json'!r}).read_text())\n"
        f"result=api[{function!r}](job)\n"
        "print(json.dumps(result))"
    )


def sdk_stage(runtime, execute, package):
    manifest = json.loads((package / "sdk-package-manifest.json").read_text())
    bundle = package / "sdk-bundle.tar.gz"
    if digest(bundle.read_bytes()) != manifest["bundle_sha256"]:
        raise HardRequirementError("SDK package changed")
    for name, expected in manifest["harness_files"].items():
        if digest(Path(name).read_bytes()) != expected:
            raise HardRequirementError("SDK source differs from verified package")
    runtime.upload(execute, bundle, "sdk")
    expected = {
        **{"sdk-runtime/" + k: v for k, v in manifest["runtime_files"].items()},
        **{"app/" + k: v for k, v in manifest["harness_files"].items()},
    }
    execute(
        "import pathlib,hashlib,json\n"
        f"root=pathlib.Path({ROOT!r})\n"
        f"actual={{k:hashlib.sha256((root/k).read_bytes()).hexdigest() for k in {expected!r}}}\n"
        f"assert actual=={expected!r},'SDK native/harness hash mismatch'\nprint('{{}}')"
    )
    return manifest


def make_job(runtime, configuration, label, timeout):
    workspace = ROOT + "/runs/" + label + "/workspace"
    session = ROOT + "/runs/" + label + "/session"
    prompt = (KIT / "task_prompt.txt").read_bytes()
    boundary = {**runtime.ADAPTER, "lease_mailbox": ROOT + "/mailbox"}
    command = [ROOT + "/python/bin/python3.13"]
    if configuration == "SDK":
        command += [
            ROOT + "/app/harnesses/copilot_sdk_agent/guest.py",
            "--runtime",
            ROOT + "/sdk-runtime/copilot-runtime",
            "--workspace",
            workspace,
            "--session",
            session,
            "--boundary",
            CONTROL + "/boundary.json",
            "--prompt",
            CONTROL + "/task.txt",
        ]
    else:
        command += [ROOT + "/invoice-observer.py"]
    return {
        "configuration": configuration,
        "workspace": workspace,
        "session": session,
        "inputs": {p.name: encoded(p.read_bytes()) for p in (KIT / "inputs").iterdir()},
        "expected_inputs": {p.name: digest(p.read_bytes()) for p in (KIT / "inputs").iterdir()},
        "prompt": encoded(prompt),
        "boundary": boundary,
        "command": command,
        "model_base": runtime.CONFIG["api_base"],
        "timeout_seconds": timeout,
        "fh_session": {
            "task.md": encoded(prompt),
            "prompt.md": encoded(
                (runtime.OLD / "freehand-source" / runtime.PIN["prompt"]).read_bytes()
            ),
            "config.json": encoded(json.dumps({**runtime.CONFIG, "workdir": workspace}).encode()),
        },
    }


def prepare(runtime, execute, job):
    runtime.write(
        execute,
        ROOT + "/invoice-control.py",
        Path(__file__).with_name("guest_control.py").read_bytes(),
    )
    runtime.write(execute, ROOT + "/invoice-observer.py", OBSERVER.encode())
    runtime.write(execute, ROOT + "/invoice-job.json", json.dumps(job).encode())
    return guest_call(execute, "prepare")


def parse_lines(value):
    return [json.loads(line) for line in value.splitlines() if line.strip()]


def measured(export, configuration):
    session = export["session"]
    if configuration == "SDK":
        outcome = json.loads(session.get("outcome.json", "{}"))
        rows = parse_lines(session.get("telemetry.jsonl", ""))
        metrics = sdk_metrics(rows, outcome)
        metrics["network_blocks"] = [r for r in rows if r["kind"] == "network_blocked"]
        metrics["active_time_source"] = "SDK outcome active_ms includes native startup and teardown"
        explanation = outcome.get("explanation")
        http = metrics["http_receipts"]
    else:
        metadata = json.loads(session.get(".state/meta.json", "{}"))
        rows = parse_lines(session.get("wire.jsonl", ""))
        requests = [r for r in rows if r["kind"] == "request"]
        http = [r for r in rows if r["kind"] == "http"]
        metrics = fh_metrics(
            {
                "meta": metadata,
                "wire": requests,
                "governed_mailbox_requests": export["governed_mailbox_requests"],
            }
        )
        metrics["http_receipts"] = http
        metrics["guest_authorization_header_observed"] = any(
            r["guest_authorization_header"] for r in requests
        )
        explanation = metadata.get("finish_summary")
    metrics["supervised_process_seconds"] = export["receipt"]["process_seconds"]
    metrics["governed_calls"] = export["governed_mailbox_requests"]
    metrics["throttles"] = [r for r in http if r.get("status") == 429]
    metrics["confounded_by_429"] = bool(metrics["throttles"])
    metrics["http_receipt_gap"] = metrics["model_requests"] - len(http)
    metrics["usage_complete"] = metrics["http_receipt_gap"] == 0
    metrics["reference_cost_complete"] = metrics["usage_complete"]
    metrics["retry_observations"] = [r for r in http if r.get("error") or r.get("status") != 200]
    return metrics, explanation


def attempt(runtime, args, configuration, label, timeout):
    started = time.perf_counter()
    with runtime.guest(label, native=True) as (execute, timing, _):
        if configuration == "SDK":
            stage = time.perf_counter()
            sdk_stage(runtime, execute, args.package)
            timing["sdk_staging_ms"] = (time.perf_counter() - stage) * 1000
        stage = time.perf_counter()
        job = make_job(runtime, configuration, label, timeout)
        guard = prepare(runtime, execute, job)
        timing["task_staging_ms"] = (time.perf_counter() - stage) * 1000
        save(args.output / (label + "-guard.json"), guard)
        execute(
            "import subprocess,json\n"
            f"p=subprocess.Popen([{ROOT + '/python/bin/python3.13'!r},'-I','-S',"
            f"{ROOT + '/invoice-control.py'!r},'supervise',{ROOT + '/invoice-job.json'!r}],"
            f"cwd={ROOT!r},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,"
            "start_new_session=True)\nprint(json.dumps({'supervisor_pid':p.pid}))"
        )
        deadline = time.perf_counter() + timeout + 90
        while time.perf_counter() < deadline:
            state = execute(
                "import pathlib,json\n"
                f"p=pathlib.Path({CONTROL + '/process.json'!r})\n"
                "print(json.dumps({'done':p.is_file()}))"
            )
            if state["done"]:
                break
            time.sleep(2)
        else:
            raise RuntimeError("Root supervisor did not publish completion; guest will be deleted")
        exporting = time.perf_counter()
        export = guest_call(execute, "collect")
        save(args.output / (label + "-private.json"), export)
        archive = base64.b64decode(export["workspace_archive"])
        if digest(archive) != export["workspace_archive_sha256"]:
            raise HardRequirementError("Direct export SHA-256 mismatch")
        (args.output / (label + "-workspace.tar.gz")).write_bytes(archive)
        save(
            args.output / (label + "-outputs.json"),
            {
                "outputs": export["outputs"],
                "receipt": export["receipt"],
            },
        )
        timing["export_ms"] = (time.perf_counter() - exporting) * 1000
        metrics, explanation = measured(export, configuration)
        result = {
            "timings": timing,
            "metrics": metrics,
            "agent_explanation": explanation,
            "receipt": export["receipt"],
            "artifact_sha256": digest(archive),
            "output_sha256": {
                name: digest(base64.b64decode(value)) for name, value in export["outputs"].items()
            },
            "agent_guest_wall_seconds": time.perf_counter() - started,
        }
        save(args.output / (label + "-agent.json"), result)
        return result, export


def evaluate(runtime, args, label, export, bundle, manifest_sha):
    with runtime.guest("evaluator-" + label) as (execute, timing, _):
        staged = time.perf_counter()
        runtime.upload(execute, bundle, "invoice-evaluator")
        for name in FILES:
            if name in export["outputs"]:
                runtime.write(
                    execute,
                    ROOT + "/candidate/" + name,
                    base64.b64decode(export["outputs"][name]),
                )
        execute(
            "import pathlib\n"
            "pathlib.Path('/opt/agent-boundary/candidate').mkdir(exist_ok=True);print('{}')"
        )
        runtime.write(
            execute, ROOT + "/trusted-receipt.json", json.dumps(export["receipt"]).encode()
        )
        timing["evaluator_staging_ms"] = (time.perf_counter() - staged) * 1000
        evaluated = time.perf_counter()
        result = execute(
            "import subprocess,json\n"
            f"p=subprocess.run([{ROOT + '/python/bin/python3.13'!r},'-I','-S',"
            f"{ROOT + '/invoice-evaluator/evaluate.py'!r},{ROOT + '/candidate'!r},"
            f"'--receipt',{ROOT + '/trusted-receipt.json'!r},'--manifest-sha256',{manifest_sha!r}],"
            f"cwd={ROOT + '/invoice-evaluator'!r},"
            "env={'PATH':'/opt/agent-boundary/python/bin:/usr/bin:/bin','HOME':'/tmp'},"
            "capture_output=True,text=True,timeout=120)\n"
            "print(json.dumps({'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr}))"
        )
        timing["verification_ms"] = (time.perf_counter() - evaluated) * 1000
        save(args.output / (label + "-evaluator-command.json"), result)
        if result["exit_code"] != 0:
            raise RuntimeError("Isolated evaluator failed: " + result["stderr"][-2000:])
        acceptance = json.loads(result["stdout"])
        save(args.output / (label + "-acceptance.json"), acceptance)
        return acceptance, timing


def preserved(manifest_sha, main_head):
    verify_bundle(KIT, manifest_sha)
    release_v1()
    release_v2()
    if git("branch", "--show-current") != "agent-boundary" or git("rev-parse", "main") != main_head:
        raise HardRequirementError("Branch/main invariant changed")


def routing(runtime, output):
    arm = runtime.c.r.net.Arm(evidence=output)
    alias = arm.call("GET", runtime.c.ALIAS, runtime.c.API)["response"]
    model = arm.call("GET", alias["properties"]["backendModels"][0]["resourceId"], runtime.c.API)[
        "response"
    ]
    deployment = arm.call("GET", model["properties"]["deployment"]["resourceId"], "2025-06-01")[
        "response"
    ]
    if (
        alias["properties"]["supportedEndpoints"] != ["/openai/v1/responses"]
        or model["properties"]["supportedEndpoints"] != ["/openai/v1/responses"]
        or deployment["name"] != "ab-phase3-frontier"
        or deployment["properties"]["model"]
        != {"format": "OpenAI", "name": "gpt-6.1-sol", "version": "2026-09-29"}
    ):
        raise HardRequirementError("Pinned Responses-only model route changed")
    return {
        "model": deployment["properties"]["model"],
        "sku": deployment["sku"],
        "rate_limits": {
            row["key"]: row["count"] * 60 / row["renewalPeriod"]
            for row in deployment["properties"]["rateLimits"]
        },
    }


def readiness(runtime, args):
    with runtime.guest("sdk-unprivileged-readiness", native=True) as (execute, timing, _):
        manifest = sdk_stage(runtime, execute, args.package)
        job = make_job(runtime, "SDK", "readiness", 60)
        prepare(runtime, execute, job)
        runtime.write(execute, ROOT + "/sdk-readiness.py", SDK_READINESS.encode())
        job["command"] = [ROOT + "/python/bin/python3.13", ROOT + "/sdk-readiness.py"]
        runtime.write(execute, ROOT + "/invoice-job.json", json.dumps(job).encode())
        guest_call(execute, "supervise")
        result = guest_call(execute, "collect")
        save(args.output / "sdk-readiness-private.json", result)
        if result["receipt"]["exit_code"] != 0 or result["receipt"]["timed_out"]:
            raise HardRequirementError(
                "SDK cannot start unprivileged under existing egress: " + result["launch_log"]
            )
        if result["governed_mailbox_requests"]:
            raise HardRequirementError("Readiness unexpectedly invoked a business capability")
        save(
            args.output / "readiness.json",
            {
                "sdk_status": result["launch_log"],
                "guard": result["receipt"],
                "timing": timing,
                "package": manifest,
                "model_prompts_sent": 0,
            },
        )
        print("READINESS PASS: unprivileged SDK startup/status/stop; no model prompt", flush=True)


def main(args):
    if git("branch", "--show-current") != "agent-boundary":
        raise HardRequirementError("agent-boundary development branch required")
    if not args.readiness_only:
        if args.readiness_evidence is None:
            raise HardRequirementError(
                "A successful no-model unprivileged readiness check is required"
            )
        proof = json.loads(args.readiness_evidence.read_text())
        package = json.loads((args.package / "sdk-package-manifest.json").read_text())
        guard = proof["guard"]
        if (
            proof["package"] != package
            or proof["model_prompts_sent"] != 0
            or guard["agent_uid"] != 65534
            or not guard["no_new_privs"]
            or guard["exit_code"] != 0
            or guard["timed_out"]
            or guard["before"] != guard["after"]
            or not guard["processes_sealed"]
        ):
            raise HardRequirementError("Unprivileged SDK readiness evidence does not match")
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    main_head = git("rev-parse", "main")
    manifest_sha = digest((KIT / "manifest.json").read_bytes())
    anchor = git(
        "log",
        "--diff-filter=A",
        "-1",
        "--format=%H",
        "--",
        "evals/invoice_reconciliation/manifest.json",
    )
    original = subprocess.check_output(
        ["git", "show", anchor + ":evals/invoice_reconciliation/manifest.json"]
    )
    if digest(original) != manifest_sha:
        raise HardRequirementError("Frozen manifest differs from its first committed version")
    preserved(manifest_sha, main_head)
    sys.path.insert(0, str(args.helpers.resolve()))
    runtime = importlib.import_module("run_experiment")
    foundry = importlib.import_module("foundry")
    runtime.ROOT = foundry.ROOT = args.output
    runtime.c.OUT = args.output
    model = routing(runtime, args.output / "routing-before")
    runtime.c.verify_network("invoice-preflight")
    rubric = json.loads((KIT / "rubric.json").read_text())
    pricing = json.loads(args.pricing.read_text())
    save(
        args.output / "preflight.json",
        {
            "recorded_at": utc(),
            "head": git("rev-parse", "HEAD"),
            "main": main_head,
            "frozen_commit": anchor,
            "manifest_sha256": manifest_sha,
            "model": model,
            "order": rubric["order"],
            "timeout_seconds": rubric["timeout_seconds"],
            "prompt_sha256": digest((KIT / "task_prompt.txt").read_bytes()),
            "fh_config": runtime.CONFIG,
            "freehand": runtime.PIN,
            "initial_status": git("status", "--short"),
        },
    )
    save(args.output / "pricing.json", pricing)
    if args.readiness_only:
        readiness(runtime, args)
        preserved(manifest_sha, main_head)
        return
    bundle = args.output / "frozen-evaluator.tar.gz"
    with tarfile.open(bundle, "w:gz") as archive:
        manifest = json.loads((KIT / "manifest.json").read_text())
        for name in ["manifest.json", *manifest["files"]]:
            archive.add(KIT / name, arcname="invoice-evaluator/" + name, recursive=False)
    rows = []
    counts = collections.Counter()
    consecutive_infra = 0
    try:
        for position, configuration in enumerate(rubric["order"], 1):
            preserved(manifest_sha, main_head)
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
            save(args.output / "attempts.json", rows)
            print("START", position, label, row["start_utc"], flush=True)
            started = time.perf_counter()
            try:
                agent, export = attempt(
                    runtime, args, configuration, label, rubric["timeout_seconds"]
                )
                row.update(agent)
                row["metrics"]["reference_cost_usd"] = reference_cost(row["metrics"], pricing)
                acceptance, timing = evaluate(runtime, args, label, export, bundle, manifest_sha)
                row["acceptance"] = acceptance
                row["evaluator_timings"] = timing
                row["status"] = acceptance["outcome"]
                receipt = agent["receipt"]
                http = agent["metrics"]["http_receipts"]
                if (
                    not acceptance["verified_success"]
                    and receipt["exit_code"] != 0
                    and not receipt["timed_out"]
                    and http
                    and http[-1].get("status") in (429, 500, 502, 503, 504)
                ):
                    row["status"] = "INFRA"
                    row["infra_reason"] = (
                        "Observed model service error and unsuccessful harness exit"
                    )
                if acceptance["groups"]["source_integrity"]["status"] != "PASS":
                    raise HardRequirementError(
                        "Source protection invariant failed; stop before another attempt"
                    )
                consecutive_infra = consecutive_infra + 1 if row["status"] == "INFRA" else 0
            except HardRequirementError:
                raise
            except Exception as error:
                row["status"] = "INFRA"
                row["error_type"] = type(error).__name__
                row["infra_reason"] = str(error)
                partial = args.output / (label + "-agent.json")
                if partial.exists():
                    row.update(json.loads(partial.read_text()))
                consecutive_infra += 1
            finally:
                row["end_utc"] = utc()
                row["total_wall_seconds"] = time.perf_counter() - started
                save(args.output / "attempts.json", rows)
                preserved(manifest_sha, main_head)
            print("END", label, row["status"], row["end_utc"], flush=True)
            if consecutive_infra >= 3:
                raise RuntimeError("Three consecutive INFRA attempts; no replacements permitted")
        save(args.output / "completed.json", {"attempts": len(rows), "completed_at": utc()})
    except Exception as error:
        save(
            args.output / "stop.json",
            {"at": utc(), "type": type(error).__name__, "error": str(error)},
        )
        raise
    finally:
        runtime.c.OUT = args.output
        runtime.c.verify_network("invoice-after")
        after = routing(runtime, args.output / "routing-after")
        save(
            args.output / "routing-comparison.json",
            {"before": model, "after": after, "unchanged": model == after},
        )
        preserved(manifest_sha, main_head)
        if model != after:
            raise HardRequirementError("Deployment/model limits changed externally during run")
        print("FINAL", [(r["label"], r["status"]) for r in rows], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("helpers", "output", "package", "pricing"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--readiness-only", action="store_true")
    parser.add_argument("--readiness-evidence", type=Path)
    main(parser.parse_args())
