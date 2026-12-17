"""Publish synthetic outputs and reduced evidence, never operational transcripts."""

import argparse
import base64
import collections
import datetime
import hashlib
import json
import statistics
from pathlib import Path

from evals.invoice_reconciliation.evaluate import FILES

METRICS = (
    "model_requests",
    "native_model_calls",
    "input_tokens",
    "output_tokens",
    "cached_input_tokens",
    "cache_write_tokens",
    "reasoning_tokens",
    "tool_calls",
    "shell_calls",
    "file_calls",
    "apply_patch_calls",
    "governed_calls",
    "tools_by_name",
    "active_seconds",
    "active_time_source",
    "supervised_process_seconds",
    "usage_source",
    "usage_events",
    "usage_complete",
    "reference_cost_complete",
    "reference_cost_usd",
    "http_receipt_gap",
    "confounded_by_429",
    "pre_hook_coverage_verified",
    "file_call_note",
    "guest_authorization_header_observed",
)
AGGREGATES = (
    "input_tokens",
    "output_tokens",
    "cached_input_tokens",
    "reasoning_tokens",
    "model_requests",
    "tool_calls",
    "shell_calls",
    "file_calls",
    "apply_patch_calls",
    "governed_calls",
    "reference_cost_usd",
    "active_seconds",
    "supervised_process_seconds",
)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", newline="\n")


def distribution(values):
    observed = [value for value in values if value is not None]
    return {
        "n_observed": len(observed),
        "median": statistics.median(observed) if observed else None,
        "min": min(observed) if observed else None,
        "max": max(observed) if observed else None,
    }


def summarize(rows):
    result = {}
    for configuration in ("FH", "SDK"):
        attempts = [row for row in rows if row["configuration"] == configuration]
        scorable = [
            row
            for row in attempts
            if row["status"] in ("PASS", "FUNCTIONAL", "PACKAGING", "INTEGRITY", "NO_DELIVERABLE")
        ]
        success = sum(row["status"] == "PASS" for row in scorable)
        known_costs = [row.get("metrics", {}).get("reference_cost_usd") for row in attempts]
        complete_cost = bool(attempts) and all(
            value is not None and row.get("metrics", {}).get("reference_cost_complete")
            for value, row in zip(known_costs, attempts, strict=True)
        )
        subtotal = sum(value for value in known_costs if value is not None)
        result[configuration] = {
            "scheduled": 5,
            "attempted": len(attempts),
            "infra": sum(row["status"] == "INFRA" for row in attempts),
            "interrupted": sum(row["status"] == "RUNNING" for row in attempts),
            "scorable": len(scorable),
            "verified_successes": success,
            "success_fraction": f"{success}/{len(scorable)}",
            "outcomes": dict(collections.Counter(row["status"] for row in attempts)),
            "all_attempt_reference_cost_complete": complete_cost,
            "reference_cost_observations": sum(value is not None for value in known_costs),
            "known_receipt_reference_cost_subtotal_usd": subtotal,
            "cost_per_verified_success_usd": subtotal / success
            if success and complete_cost
            else None,
            "known_receipt_cost_per_success_usd": subtotal / success if success else None,
            "cost_denominator": (
                "All original attempts including INFRA spend / verified successes; "
                "never replace attempts."
            ),
            "metrics_all_original_attempts": {
                name: distribution([row.get("metrics", {}).get(name) for row in attempts])
                for name in AGGREGATES
            },
            "complete_usage_attempts": sum(
                row.get("metrics", {}).get("usage_complete", False) for row in attempts
            ),
        }
    return result


def transport_receipts(source, output):
    results = {}
    attempts = json.loads((source / "attempts.json").read_text())
    for row in attempts:
        path = source / (row["label"] + "-private.json")
        if not path.exists():
            continue
        retained = json.loads(path.read_text())
        name = "telemetry.jsonl" if row["configuration"] == "SDK" else "wire.jsonl"
        transcript = retained["session"].get(name, "")
        correlation = {}
        events = []
        for line in transcript.splitlines():
            event = json.loads(line)
            if event["kind"] not in ("request", "http", "response"):
                continue
            raw_id = event.get("request_id", event.get("request_index"))
            if raw_id not in correlation:
                correlation[raw_id] = "R" + str(len(correlation) + 1)
            clean = {
                key: event[key]
                for key in (
                    "kind",
                    "at",
                    "method",
                    "path",
                    "status",
                    "retry_after",
                    "error",
                    "usage",
                )
                if key in event
            }
            if "at" in event:
                clean["utc"] = datetime.datetime.fromtimestamp(
                    event["at"], datetime.UTC
                ).isoformat()
            clean["correlation"] = correlation[raw_id]
            events.append(clean)
        results[row["label"]] = {
            "private_export_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "raw_transport_journal_sha256": hashlib.sha256(transcript.encode()).hexdigest(),
            "observed_request_starts": sum(r["kind"] == "request" for r in events),
            "observed_http_receipts": sum(r["kind"] == "http" for r in events),
            "events": events,
            "missing_receipt_policy": (
                "No error code, usage or retry cause is reconstructed for unreceipted requests. "
                "Correlation IDs are pseudonyms; gateway request identifiers are omitted."
            ),
        }
    save(output / "transport-receipts.json", results)


def publish(source, output):
    if not ((source / "completed.json").exists() or (source / "stop.json").exists()):
        raise RuntimeError("Do not publish while attempts are running")
    output.mkdir(parents=True, exist_ok=False)
    private = json.loads((source / "attempts.json").read_text())
    public = []
    artifacts = {}
    for row in private:
        clean = {
            name: row[name]
            for name in (
                "configuration",
                "position",
                "label",
                "status",
                "start_utc",
                "end_utc",
                "total_wall_seconds",
                "timings",
                "evaluator_timings",
                "artifact_sha256",
                "output_sha256",
                "agent_explanation",
                "acceptance",
                "agent_guest_wall_seconds",
            )
            if name in row
        }
        if "infra_reason" in row:
            clean["infra"] = {
                "error_type": row.get("error_type"),
                "retained_private_error_sha256": hashlib.sha256(
                    row["infra_reason"].encode()
                ).hexdigest(),
                "detail": (
                    "See retained private controller evidence; "
                    "operational response is not published."
                ),
            }
        metrics = row.get("metrics", {})
        clean["metrics"] = {name: metrics[name] for name in METRICS if name in metrics}
        clean["metrics"]["http_receipts"] = [
            {
                name: receipt[name]
                for name in ("at", "status", "retry_after", "error", "request_index")
                if name in receipt
            }
            for receipt in metrics.get("http_receipts", [])
        ]
        clean["metrics"]["inference_settings_observed"] = [
            json.loads(value)
            for value in sorted(
                {
                    json.dumps(settings, sort_keys=True)
                    for settings in metrics.get("inference_settings", [])
                }
            )
        ]
        clean["metrics"]["advertised_tools_observed"] = [
            json.loads(value)
            for value in sorted(
                {json.dumps(tools, sort_keys=True) for tools in metrics.get("advertised_tools", [])}
            )
        ]
        clean["source_protection"] = {
            name: row["receipt"][name]
            for name in (
                "agent_uid",
                "no_new_privs",
                "zero_capabilities",
                "read_only_proved",
                "ownership_verified",
                "processes_sealed",
                "before",
                "after",
                "agent_start_utc",
                "agent_end_utc",
                "process_seconds",
                "exit_code",
                "timed_out",
            )
            if name in row.get("receipt", {})
        }
        captured = source / (row["label"] + "-outputs.json")
        if captured.exists():
            contents = json.loads(captured.read_text())["outputs"]
            for name in FILES:
                if name in contents:
                    target = output / "candidates" / row["label"] / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    data = base64.b64decode(contents[name])
                    target.write_bytes(data)
                    expected = row.get("output_sha256", {}).get(name)
                    if expected and hashlib.sha256(data).hexdigest() != expected:
                        raise RuntimeError("Published output differs from evaluated bytes")
        artifacts[row["label"]] = {
            "workspace_archive_sha256": row.get("artifact_sha256"),
            "output_sha256": row.get("output_sha256"),
            "retained_private_archive": row["label"] + "-workspace.tar.gz",
            "retained_private_evidence": row["label"] + "-private.json",
        }
        public.append(clean)
    preflight = json.loads((source / "preflight.json").read_text())
    safe_preflight = {
        name: preflight[name]
        for name in (
            "recorded_at",
            "head",
            "main",
            "frozen_commit",
            "manifest_sha256",
            "model",
            "order",
            "timeout_seconds",
            "prompt_sha256",
        )
    }
    pricing = json.loads((source / "pricing.json").read_text())
    pricing.pop("all_observed_requests_at_most_272000_input_tokens", None)
    pricing["basis"] = (
        "Common fixed Standard short-context reference rates from the retained public snapshot; "
        "30-minute cache-write rate assumed where writes are observed. Not an Azure tariff or bill."
    )
    save(output / "attempts.json", public)
    save(output / "summary.json", summarize(public))
    save(output / "artifacts.json", artifacts)
    save(output / "preflight.json", safe_preflight)
    save(output / "pricing.json", pricing)
    route = source / "routing-comparison.json"
    if route.exists():
        save(output / "routing-comparison.json", json.loads(route.read_text()))
    transport_receipts(source, output)
    print(json.dumps(summarize(public), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--receipts-only", action="store_true")
    args = parser.parse_args()
    if args.receipts_only:
        transport_receipts(args.source, args.output)
    else:
        publish(args.source, args.output)
