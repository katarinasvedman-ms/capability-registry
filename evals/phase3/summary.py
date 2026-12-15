from __future__ import annotations

from collections import Counter, defaultdict

from .common import METRICS, STATUSES, keyed, number


def distribution(values):
    values = list(values)
    observed = sorted(number(value) for value in values if value is not None)

    def percentile(q):
        if not observed:
            return None
        position = (len(observed) - 1) * q
        left = int(position)
        right = min(left + 1, len(observed) - 1)
        return observed[left] + (observed[right] - observed[left]) * (position - left)

    return {
        "n": len(observed),
        "missing": len(values) - len(observed),
        "p50": percentile(0.5),
        "p95": percentile(0.95),
        "observed_sum": sum(observed) if observed else None,
        "total": sum(observed) if observed and len(observed) == len(values) else None,
    }


def summarize(rows, planned_rows):
    observed, planned = keyed(rows), keyed(planned_rows)
    if set(observed) - set(planned):
        raise ValueError("Unplanned scored runs")
    for run_id, row in observed.items():
        if any(row.get(field) != value for field, value in planned[run_id].items()):
            raise ValueError("Scored run does not match plan")
    groups = []
    for arm in "ABC":
        for cache in ("cold", "warm"):
            subset = [row for row in rows if row["arm"] == arm and row["cache"] == cache]
            expected = sum(row["arm"] == arm and row["cache"] == cache for row in planned_rows)
            successes = sum(row["success"] is True for row in subset)
            failures = sum(row["success"] is False for row in subset)
            groups.append(
                {
                    "arm": arm,
                    "cache": cache,
                    "planned": expected,
                    "collected": len(subset),
                    "not_collected": expected - len(subset),
                    "statuses": {
                        status: sum(row["status"] == status for row in subset)
                        for status in STATUSES
                    },
                    "successes": successes,
                    "failures": failures,
                    "unscored": len(subset) - successes - failures,
                    "success_rate_all_collected": successes / len(subset) if subset else None,
                    "success_rate_scored": (
                        successes / (successes + failures) if successes + failures else None
                    ),
                    "category_counts": dict(Counter(row["category"] for row in subset)),
                    "category_outcomes": {
                        category: {
                            "successes": sum(
                                row["success"] is True
                                for row in subset
                                if row["category"] == category
                            ),
                            "failures": sum(
                                row["success"] is False
                                for row in subset
                                if row["category"] == category
                            ),
                            "unscored": sum(
                                row["success"] is None
                                for row in subset
                                if row["category"] == category
                            ),
                        }
                        for category in sorted({row["category"] for row in subset})
                    },
                    "metrics": {
                        metric: distribution(row["metrics"][metric] for row in subset)
                        for metric in METRICS
                    },
                }
            )
    cells = defaultdict(dict)
    for row in rows:
        key = (row["task_id"], row["repetition"], row["cache"])
        if row["arm"] in cells[key]:
            raise ValueError("Duplicate arm in task/repetition/cache cell")
        cells[key][row["arm"]] = row
    comparisons = {}
    for comparison, other in (("A/B", "B"), ("A/C", "C")):
        comparisons[comparison] = {}
        for cache in ("cold", "warm"):
            relevant = [cell for key, cell in cells.items() if key[2] == cache]
            pairs = [cell for cell in relevant if "A" in cell and other in cell]
            expected_cells = {
                (row["task_id"], row["repetition"])
                for row in planned_rows
                if row["cache"] == cache and row["arm"] in {"A", other}
            }
            scored = [
                pair
                for pair in pairs
                if pair["A"]["success"] is not None and pair[other]["success"] is not None
            ]
            comparisons[comparison][cache] = {
                "hypothesis": "harness" if comparison == "A/B" else "governance",
                "planned_pairs": len(expected_cells),
                "collected_pairs": len(pairs),
                "missing_pairs": len(expected_cells) - len(pairs),
                "scored_pairs": len(scored),
                "A_success_other_failure": sum(
                    pair["A"]["success"] and not pair[other]["success"] for pair in scored
                ),
                "A_failure_other_success": sum(
                    not pair["A"]["success"] and pair[other]["success"] for pair in scored
                ),
            }
    return {
        "groups": groups,
        "comparisons": comparisons,
        "missing_run_ids": sorted(set(planned) - set(observed)),
        "caveats": [
            "Descriptive only; no significance, causal benefit or governance assurance inferred.",
            "A/B includes native governance/isolation confounds, not a pure causal harness effect.",
            "A/C estimates bounded action-governance difference "
            "only with equivalent infrastructure.",
            "Cold/warm validity and independent collection require external verification.",
            "Missing metrics remain null; partial observed sums are not complete totals.",
            "Nested/overlapping spans are not added; wall latency is measured independently.",
            "Cost is USD only; pricing/coverage and cache conditions remain in per-run notes.",
        ],
    }
