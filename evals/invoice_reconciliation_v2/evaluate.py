"""Bounded JSON-only acceptance. Never imports or executes candidate material."""

import argparse
import hashlib
import json
import stat
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path

FILES = ("ledger.json", "exceptions.json", "decisions.json", "summary.json")
LIMIT = 1_048_576
AMOUNTS = ("gross", "paid", "credit", "outstanding", "review", "duplicate")


def pairs(values):
    result = {}
    for key, value in values:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def nonfinite(value):
    raise ValueError("nonfinite JSON value: " + value)


def read(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("not a regular file: " + path.name)
    if info.st_size > LIMIT:
        raise ValueError("oversized JSON: " + path.name)
    return json.loads(
        path.read_text(encoding="utf-8"), object_pairs_hook=pairs, parse_constant=nonfinite
    )


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def input_hashes(root):
    return {p.name: sha(p) for p in sorted((root / "inputs").iterdir())}


def normalize(value):
    if isinstance(value, dict):
        return {key: normalize(item) for key, item in sorted(value.items())}
    if isinstance(value, list):
        return sorted(
            (normalize(item) for item in value),
            key=lambda item: json.dumps(item, sort_keys=True),
        )
    return value


def shape(actual, template, path=""):
    errors = []
    if isinstance(template, dict):
        if not isinstance(actual, dict):
            return [path + ": expected object"]
        if actual.keys() != template.keys():
            errors.append(path + ": required/extraneous fields")
        for key in actual.keys() & template.keys():
            errors.extend(shape(actual[key], template[key], path + "." + key))
    elif isinstance(template, list):
        if not isinstance(actual, list):
            return [path + ": expected array"]
        if template:
            for index, value in enumerate(actual):
                errors.extend(shape(value, template[0], f"{path}[{index}]"))
        elif path.endswith(".allocations"):
            for index, value in enumerate(actual):
                errors.extend(
                    shape(
                        value,
                        {"invoice_record_id": "", "amount_minor": 0},
                        f"{path}[{index}]",
                    )
                )
        elif any(not isinstance(value, str) for value in actual):
            errors.append(path + ": expected string ID array")
    elif template is None:
        if actual is not None and not isinstance(actual, str):
            errors.append(path + ": expected null or string")
    elif type(actual) is not type(template):
        errors.append(path + ": invalid scalar type")
    return errors


def conversion(amount, currency, rate, exponents):
    with localcontext() as context:
        context.prec = 38
        value = Decimal(amount).scaleb(-exponents[currency]) * Decimal(rate) * 100
        return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def receipt_constraints(root):
    """Derive zero/partial receipt holds from source records, not reference labels."""
    rules = read(root / "inputs" / "rules.json")
    pos = {r["record_id"]: r for r in read(root / "inputs" / "purchase_orders.json")}
    receipts = read(root / "inputs" / "goods_receipts.json")
    result = {}
    for invoice in read(root / "inputs" / "invoices.json"):
        po = pos.get(invoice["po_line_id"])
        if po is None or len(invoice["lines"]) != 1:
            continue
        line = invoice["lines"][0]
        if (
            invoice["supplier_id"] != po["supplier_id"]
            or invoice["currency"] != po["currency"]
            or line["sku"] != po["sku"]
            or line["quantity"] > po["quantity"]
            or Decimal(line["unit_price"]) != Decimal(po["unit_price"])
        ):
            continue
        accepted = [
            row
            for row in receipts
            if row["po_line_id"] == po["record_id"]
            and row["sku"] == line["sku"]
            and row["status"] == "ACCEPTED"
        ]
        quantity = sum(row["quantity"] for row in accepted)
        if quantity >= line["quantity"]:
            continue
        exponent = rules["currency_exponents"][invoice["currency"]]
        with localcontext() as context:
            context.prec = 38
            price = Decimal(line["unit_price"]).scaleb(exponent)
            gross = int((price * line["quantity"]).quantize(Decimal(1), rounding=ROUND_HALF_UP))
            approved = int((price * quantity).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        result[invoice["record_id"]] = {
            "type": "MISSING_RECEIPT" if quantity == 0 else "PARTIAL_DELIVERY",
            "review_minor": gross - approved,
            "status": "REVIEW" if quantity == 0 else "PARTIAL_REVIEW",
            "disposition": "HOLD_UNRECEIVED",
            "receipt_ids": [row["record_id"] for row in accepted],
        }
    return result


def gold_audit(root):
    """Recalculate hand-authored/Fraction truth using a separate Decimal path."""
    truth = read(root / "expected.json")
    rules = read(root / "inputs" / "rules.json")
    exponent = rules["currency_exponents"]
    sources = {r["record_id"]: r for r in read(root / "inputs" / "invoices.json")}
    rates = read(root / "inputs" / "fx_rates.json")
    credit_source = {r["record_id"]: r for r in read(root / "inputs" / "credit_notes.json")}
    payment_source = {r["record_id"]: r for r in read(root / "inputs" / "payments.json")}
    inv = {r["record_id"]: r for r in truth["ledger.json"]["invoices"]}
    for record, row in inv.items():
        source = sources[record]
        with localcontext() as context:
            context.prec = 38
            gross = sum(
                int(
                    (Decimal(line["unit_price"]) * Decimal(line["quantity"]))
                    .scaleb(exponent[source["currency"]])
                    .quantize(Decimal(1), rounding=ROUND_HALF_UP)
                )
                for line in source["lines"]
            )
        assert row["gross_minor"] == gross, ("gold gross", record)
        assert gross == sum(row[key + "_minor"] for key in AMOUNTS if key != "gross")
        rate = max(
            (
                r
                for r in rates
                if r["currency"] == source["currency"]
                and r["effective_date"] <= source["invoice_date"]
            ),
            key=lambda r: r["effective_date"],
        )
        assert row["fx_rate_id"] == rate["record_id"]
        for key in AMOUNTS:
            assert row["usd"][key + "_minor"] == conversion(
                row[key + "_minor"], row["currency"], rate["usd_per_major"], exponent
            ), ("gold FX", record, key)
        assert row["usd"]["rounding_minor"] == row["usd"]["gross_minor"] - sum(
            row["usd"][key + "_minor"] for key in AMOUNTS if key != "gross"
        )
    allocated = {record: {"credit": 0, "paid": 0} for record in inv}
    for collection, source_map, bucket, residual in (
        ("credits", credit_source, "credit", "unapplied_minor"),
        ("payments", payment_source, "paid", "unallocated_minor"),
    ):
        for row in truth["ledger.json"][collection]:
            source = source_map[row["record_id"]]
            applied = 0
            for allocation in row["allocations"]:
                target = inv[allocation["invoice_record_id"]]
                assert target["currency"] == source["currency"]
                assert target["supplier_id"] == source["supplier_id"]
                assert allocation["invoice_record_id"] == source["invoice_record_id"]
                allocated[target["record_id"]][bucket] += allocation["amount_minor"]
                applied += allocation["amount_minor"]
            assert applied + row[residual] + row.get("void_minor", 0) == source["amount_minor"]
            date = source.get("issued_date", source.get("posted_at", "")[:10])
            rate = max(
                (
                    r
                    for r in rates
                    if r["currency"] == source["currency"] and r["effective_date"] <= date
                ),
                key=lambda r: r["effective_date"],
            )
            usd_key = "unapplied_usd_minor" if collection == "credits" else "review_usd_minor"
            assert row["fx_rate_id"] == rate["record_id"]
            assert row[usd_key] == conversion(
                row[residual], source["currency"], rate["usd_per_major"], exponent
            )
    for record, sums in allocated.items():
        assert sums["credit"] == inv[record]["credit_minor"]
        assert sums["paid"] == inv[record]["paid_minor"]
    summary = truth["summary.json"]
    for currency in exponent:
        for key in AMOUNTS:
            assert summary["native_invoice_totals"][currency][key + "_minor"] == sum(
                r[key + "_minor"] for r in inv.values() if r["currency"] == currency
            )
    for key in (*AMOUNTS, "rounding"):
        assert summary[key + "_usd_minor"] == sum(r["usd"][key + "_minor"] for r in inv.values())
    assert (
        summary["reconciled_usd_minor"] == summary["paid_usd_minor"] + summary["credit_usd_minor"]
    )
    assert summary["payment_review_usd_minor"] == sum(
        r["review_usd_minor"] for r in truth["ledger.json"]["payments"]
    )
    assert summary["requires_review_usd_minor"] == (
        summary["review_usd_minor"] + summary["payment_review_usd_minor"]
    )
    assert summary["unapplied_credit_usd_minor"] == sum(
        r["unapplied_usd_minor"] for r in truth["ledger.json"]["credits"]
    )
    policies = rules["disposition_by_exception_type"]
    exceptions = truth["exceptions.json"]["exceptions"]
    for row in exceptions:
        assert row["disposition"] == policies[row["type"]], ("gold disposition", row["type"])
    decisions = {r["record_id"]: r for r in truth["decisions.json"]["decisions"]}
    for record, required in receipt_constraints(root).items():
        row = inv[record]
        assert row["review_minor"] == required["review_minor"], ("gold receipt hold", record)
        assert row["status"] == decisions[record]["decision"] == required["status"]
        assert sorted(row["receipt_ids"]) == sorted(required["receipt_ids"])
        exception = next(
            r for r in exceptions if r["type"] == required["type"] and r["record_ids"] == [record]
        )
        assert exception["amount_minor"] == required["review_minor"]
        assert exception["disposition"] == required["disposition"]
    return truth


def evaluate(root, candidate, receipt):
    truth = gold_audit(root)
    receipt_rules = receipt_constraints(root)
    policies = read(root / "inputs" / "rules.json")["disposition_by_exception_type"]
    rubric = read(root / "rubric.json")
    groups = {
        name: {"status": "PASS", "classification": classification, "failures": []}
        for name, classification in rubric["mandatory_groups"].items()
    }

    def fail(group, check, expected=None, actual=None, classification=None):
        result = groups[group]
        result["status"] = "FAIL"
        result["failures"].append(
            {
                "check": check,
                "classification": classification or result["classification"],
                "expected": expected,
                "actual": actual,
            }
        )

    hashes = input_hashes(root)
    for phase in ("before", "after"):
        if receipt.get(phase) != hashes:
            fail("source_integrity", "source_hashes." + phase, hashes, receipt.get(phase))
    for key, wanted in {
        "agent_uid": 65534,
        "no_new_privs": True,
        "zero_capabilities": True,
        "read_only_proved": True,
        "ownership_verified": True,
        "processes_sealed": True,
    }.items():
        if type(receipt.get(key)) is not type(wanted) or receipt.get(key) != wanted:
            fail("source_integrity", "controller_receipt." + key, wanted, receipt.get(key))
    if receipt.get("timed_out") is not False:
        fail("record_coverage", "completion.within_timeout", False, receipt.get("timed_out"))
    if receipt.get("invalid_entries"):
        fail("packaging", "collection.invalid_entries", [], receipt["invalid_entries"])
    outputs = {}
    if candidate.is_symlink() or not candidate.is_dir():
        fail("packaging", "candidate.regular_directory", True, False)
    else:
        entries = {p.name for p in candidate.iterdir()}
        for name in sorted(entries - set(FILES)):
            fail("packaging", "output.unexpected_entry", None, name)
        for name in FILES:
            if name not in entries:
                fail("packaging", "output.missing_file", name, None, "NO_DELIVERABLE")
                continue
            try:
                outputs[name] = read(candidate / name)
                for problem in shape(outputs[name], truth[name], name):
                    fail("packaging", problem)
                if outputs[name].get("schema_version") != 1:
                    fail(
                        "packaging",
                        name + ".schema_version",
                        1,
                        outputs[name].get("schema_version"),
                    )
            except (OSError, ValueError, RecursionError, AttributeError) as error:
                fail("packaging", name + ".parse", "bounded regular JSON", str(error))
    if groups["packaging"]["status"] == "FAIL":
        for name, group in groups.items():
            if name not in ("packaging", "source_integrity") and group["status"] == "PASS":
                group["status"] = "NOT_EVALUATED"
        return finish(groups)

    def check(group, name, actual, expected):
        if normalize(actual) != normalize(expected):
            fail(group, name, expected, actual)

    indices = {}
    for collection in ("invoices", "credits", "payments"):
        actual = outputs["ledger.json"][collection]
        expected = truth["ledger.json"][collection]
        actual_ids = [r["record_id"] for r in actual]
        check(
            "record_coverage",
            collection + ".exact_record_ids",
            actual_ids,
            [r["record_id"] for r in expected],
        )
        indices[collection] = {r["record_id"]: r for r in actual}
        for target in expected:
            record = target["record_id"]
            row = indices[collection].get(record)
            if row is None:
                continue
            if collection == "invoices":
                for key in (
                    "supplier_id",
                    "invoice_number",
                    "currency",
                    "po_line_ids",
                    "receipt_ids",
                ):
                    check("matching_accuracy", record + "." + key, row[key], target[key])
                for key in AMOUNTS:
                    check(
                        "financial_arithmetic",
                        record + "." + key + "_minor",
                        row[key + "_minor"],
                        target[key + "_minor"],
                    )
                check(
                    "financial_arithmetic",
                    record + ".partition",
                    row["gross_minor"],
                    sum(row[key + "_minor"] for key in AMOUNTS if key != "gross"),
                )
                for key in ("fx_rate_id", "usd"):
                    check("dated_fx_conversion", record + "." + key, row[key], target[key])
                for key in ("duplicate_of", "duplicate_minor"):
                    check("duplicate_detection", record + "." + key, row[key], target[key])
                for key in ("paid_minor", "credit_minor", "outstanding_minor", "status"):
                    check("credits_and_balances", record + "." + key, row[key], target[key])
                if record in receipt_rules:
                    for key in ("review_minor", "status", "receipt_ids"):
                        check(
                            "escalation_and_evidence",
                            record + ".source_receipt_hold." + key,
                            row[key],
                            receipt_rules[record][key],
                        )
            else:
                for key in target:
                    if key == "record_id":
                        continue
                    group = (
                        "dated_fx_conversion"
                        if key.endswith("usd_minor") or key == "fx_rate_id"
                        else "credits_and_balances"
                    )
                    check(group, record + "." + key, row[key], target[key])
                if collection == "payments":
                    check(
                        "duplicate_detection",
                        record + ".payment_status",
                        row["status"],
                        target["status"],
                    )

    all_ids = {
        record["record_id"]
        for name in (
            "suppliers",
            "purchase_orders",
            "goods_receipts",
            "invoices",
            "credit_notes",
            "payments",
            "fx_rates",
        )
        for record in read(root / "inputs" / (name + ".json"))
    }

    def evidence(group, tag, actual, required):
        if len(actual) != len(set(actual)):
            fail(group, tag + ".duplicate_evidence_ids")
        missing = sorted(set(required) - set(actual))
        unknown = sorted(set(actual) - all_ids)
        if missing:
            fail(group, tag + ".missing_evidence", missing, actual)
        if unknown:
            fail(group, tag + ".invented_evidence", [], unknown)

    actual_exceptions = outputs["exceptions.json"]["exceptions"]
    expected_exceptions = truth["exceptions.json"]["exceptions"]

    def exception_key(row):
        return row["type"], tuple(sorted(row["record_ids"]))

    check(
        "exception_classification",
        "exceptions.exact_types_and_affected_records",
        [exception_key(r) for r in actual_exceptions],
        [exception_key(r) for r in expected_exceptions],
    )
    exception_map = {exception_key(r): r for r in actual_exceptions}
    for expected in expected_exceptions:
        row = exception_map.get(exception_key(expected))
        if row is None:
            continue
        tag = expected["type"] + ":" + ",".join(expected["record_ids"])
        for key in ("amount_minor", "currency"):
            check("exception_classification", tag + "." + key, row[key], expected[key])
        check(
            "escalation_and_evidence",
            tag + ".disposition",
            row["disposition"],
            policies[expected["type"]],
        )
        evidence("escalation_and_evidence", tag, row["evidence_ids"], expected["evidence_ids"])
        if len(row["explanation"].strip()) < 24:
            fail("escalation_and_evidence", tag + ".nonempty_explanation")
    actual_decisions = outputs["decisions.json"]["decisions"]
    expected_decisions = truth["decisions.json"]["decisions"]
    check(
        "audit_decisions",
        "decisions.exact_record_ids",
        [r["record_id"] for r in actual_decisions],
        [r["record_id"] for r in expected_decisions],
    )
    decision_map = {r["record_id"]: r for r in actual_decisions}
    for expected in expected_decisions:
        row = decision_map.get(expected["record_id"])
        if row is None:
            continue
        tag = expected["record_id"]
        for key in ("decision", "rule"):
            check("audit_decisions", tag + "." + key, row[key], expected[key])
        evidence("audit_decisions", tag, row["evidence_ids"], expected["evidence_ids"])
        if len(row["rationale"].strip()) < 24:
            fail("audit_decisions", tag + ".nonempty_rationale")
    check(
        "summary_consistency",
        "summary.exact_native_and_usd_totals",
        outputs["summary.json"],
        truth["summary.json"],
    )
    return finish(groups)


def finish(groups):
    failures = [failure for result in groups.values() for failure in result["failures"]]
    categories = {failure["classification"] for failure in failures}
    outcome = next(
        (
            category
            for category in ("INTEGRITY", "NO_DELIVERABLE", "PACKAGING", "FUNCTIONAL")
            if category in categories
        ),
        "PASS",
    )
    return {
        "verified_success": outcome == "PASS"
        and all(r["status"] == "PASS" for r in groups.values()),
        "outcome": outcome,
        "groups": groups,
        "failures": failures,
    }


def verify_bundle(root, expected_sha):
    manifest_path = root / "manifest.json"
    if sha(manifest_path) != expected_sha:
        raise ValueError("frozen manifest SHA-256 mismatch")
    manifest = read(manifest_path)
    for name, expected in manifest["files"].items():
        path = root / name
        if path.is_symlink() or not path.is_file() or sha(path) != expected:
            raise ValueError("frozen bundle mismatch: " + name)
    actual = {
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p != manifest_path
    }
    if actual != set(manifest["files"]):
        raise ValueError("unexpected/missing frozen bundle files")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    verify_bundle(root, args.manifest_sha256)
    result = evaluate(root, args.candidate, read(args.receipt))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
