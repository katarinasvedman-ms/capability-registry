"""Exercise the reference, acceptable variations and adversarial mutations."""

import copy
import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def validation(root):
    api = runpy.run_path(str(root / "evaluate.py"))
    public = runpy.run_path(str(root / "public_spec.py"))
    public_context = {"INV-07": {"INV-07", "SUP-C", "PO-L06", "FX-USD-01"}}
    expected = api["gold_audit"](root)
    hashes = api["input_hashes"](root)
    base_receipt = {
        "before": hashes,
        "after": hashes,
        "agent_uid": 65534,
        "no_new_privs": True,
        "zero_capabilities": True,
        "read_only_proved": True,
        "ownership_verified": True,
        "processes_sealed": True,
        "timed_out": False,
        "invalid_entries": [],
    }
    results = []

    def run(
        name,
        mutate=None,
        wanted="PASS",
        group=None,
        disk=None,
        receipt_change=None,
        public_schema=None,
    ):
        with tempfile.TemporaryDirectory(prefix="invoice-validation-") as folder:
            candidate = Path(folder) / "outputs"
            candidate.mkdir()
            payload = copy.deepcopy(expected)
            receipt = copy.deepcopy(base_receipt)
            if mutate:
                mutate(payload)
            if receipt_change:
                receipt_change(receipt)
            spec_result = None
            if public_schema is not None:
                spec_result = public["accepts"](root, payload, public_context)
            for filename, value in payload.items():
                (candidate / filename).write_text(json.dumps(value), encoding="utf-8")
            if disk:
                disk(candidate)
            result = api["evaluate"](root, candidate, receipt)
            passed = result["outcome"] == wanted and (
                group is None or result["groups"][group]["status"] == "FAIL"
            )
            if public_schema is not None:
                passed = passed and spec_result == public_schema
            results.append(
                {
                    "case": name,
                    "expected_outcome": wanted,
                    "actual_outcome": result["outcome"],
                    "required_failed_group": group,
                    "passed": passed,
                    "failed_checks": [r["check"] for r in result["failures"]],
                    **(
                        {
                            "public_schema_expected": public_schema,
                            "public_schema_accepts": spec_result,
                        }
                        if public_schema is not None
                        else {}
                    ),
                }
            )
            if not passed:
                raise AssertionError(results[-1])

    def invoice(payload, index, **changes):
        payload["ledger.json"]["invoices"][index].update(changes)

    def payment(payload, index, **changes):
        payload["ledger.json"]["payments"][index].update(changes)

    def credit(payload, index, **changes):
        payload["ledger.json"]["credits"][index].update(changes)

    def change_file(candidate, name, content):
        (candidate / name).write_text(content, encoding="utf-8")

    run("known_correct_reference", public_schema=True)

    def extra_facts(payload):
        payload["ledger.json"]["credits"][0].update(
            supplier_id="SUP-C",
            invoice_record_id="INV-08",
        )
        payload["ledger.json"]["payments"][0].update(
            supplier_id="SUP-A",
            invoice_record_id="INV-01",
            bank_reference="SYNTH-TXN-01",
        )

    run("public_valid_credit_and_payment_provenance", extra_facts, public_schema=True)
    run(
        "public_valid_null_unlinked_invoice_reference",
        lambda p: p["ledger.json"]["credits"][3].update(invoice_record_id=None),
        public_schema=True,
    )
    run(
        "public_valid_invoice_self_alias",
        lambda p: p["ledger.json"]["invoices"][6].update(invoice_record_id="INV-07"),
        public_schema=True,
    )
    run(
        "public_valid_original_date_and_structured_lines",
        lambda p: p["ledger.json"]["invoices"][6].update(
            invoice_date="2026-11-20",
            lines=[{"sku": "FABRIC-F", "quantity": 3, "unit_price": "40.00"}],
        ),
        public_schema=True,
    )
    run(
        "public_valid_relevant_record_projections",
        lambda p: p["ledger.json"]["invoices"][6].update(
            provenance={
                "INV-07": {"record_id": "INV-07", "supplier_id": "SUP-C"},
                "PO-L06": {"quantity": 3, "unit_price": "40.00"},
            }
        ),
        public_schema=True,
    )
    run(
        "public_valid_root_provenance",
        lambda p: p["summary.json"].update(provenance={"SUP-A": {"synthetic": True}}),
        public_schema=True,
    )
    run(
        "public_valid_empty_optional_projection",
        lambda p: p["summary.json"].update(provenance={}),
        public_schema=True,
    )
    run(
        "public_valid_decision_raw_source_status",
        lambda p: p["decisions.json"]["decisions"][18].update(status="APPROVED"),
        public_schema=True,
    )
    run(
        "public_valid_single_invoice_exception_supplier",
        lambda p: p["exceptions.json"]["exceptions"][4].update(supplier_id="SUP-C"),
        public_schema=True,
    )
    for name, mutate, group in [
        (
            "public_forged_supplier",
            lambda p: p["ledger.json"]["credits"][0].update(supplier_id="SUP-A"),
            "audit_decisions",
        ),
        (
            "public_forged_invoice_link",
            lambda p: p["ledger.json"]["credits"][0].update(invoice_record_id="INV-01"),
            "audit_decisions",
        ),
        (
            "public_wrong_bank_reference",
            lambda p: p["ledger.json"]["payments"][0].update(bank_reference="SYNTH-FORGED"),
            "audit_decisions",
        ),
        (
            "public_contradictory_record_id_projection",
            lambda p: p["ledger.json"]["invoices"][6].update(
                provenance={"INV-07": {"record_id": "INV-08"}}
            ),
            "audit_decisions",
        ),
        (
            "public_unrelated_record_projection",
            lambda p: p["ledger.json"]["invoices"][6].update(
                provenance={"SUP-A": {"synthetic": True}}
            ),
            "audit_decisions",
        ),
        (
            "public_forged_structured_source_quantity",
            lambda p: p["ledger.json"]["invoices"][6].update(
                lines=[{"sku": "FABRIC-F", "quantity": 2, "unit_price": "40.00"}]
            ),
            "audit_decisions",
        ),
    ]:
        run(name, mutate, "FUNCTIONAL", group, public_schema=False)
    for name, mutate in [
        (
            "public_missing_mandatory_amount",
            lambda p: p["ledger.json"]["credits"][0].pop("amount_minor"),
        ),
        (
            "public_unknown_field_is_not_provenance",
            lambda p: p["ledger.json"]["credits"][0].update(approve_payment=True),
        ),
        (
            "public_provenance_must_be_object",
            lambda p: p["ledger.json"]["invoices"][6].update(provenance=[]),
        ),
        (
            "public_provenance_fact_wrong_type",
            lambda p: p["ledger.json"]["payments"][0].update(bank_reference=123),
        ),
        (
            "public_null_reference_is_not_string",
            lambda p: p["ledger.json"]["credits"][3].update(invoice_record_id="null"),
        ),
        (
            "public_unlinked_credit_cannot_invent_link",
            lambda p: p["ledger.json"]["credits"][3].update(invoice_record_id="INV-01"),
        ),
        (
            "public_boolean_is_not_source_integer",
            lambda p: p["ledger.json"]["invoices"][6].update(
                provenance={"PO-L06": {"quantity": True}}
            ),
        ),
        (
            "public_unsupported_projection_field",
            lambda p: p["ledger.json"]["invoices"][6].update(
                provenance={"INV-07": {"approve_payment": True}}
            ),
        ),
        (
            "public_no_extensions_inside_money_buckets",
            lambda p: p["ledger.json"]["invoices"][6]["usd"].update(bank_reference="SYNTH-TXN-01"),
        ),
    ]:
        run(name, mutate, "PACKAGING", "packaging", public_schema=False)

    def duplicate_provenance(candidate):
        path = candidate / "ledger.json"
        text = path.read_text()
        token = '"record_id": "INV-01"'
        path.write_text(text.replace(token, token + ', "record_id": "INV-02"', 1))

    run(
        "duplicate_required_key_cannot_be_overridden",
        wanted="PACKAGING",
        group="packaging",
        disk=duplicate_provenance,
    )
    run(
        "duplicate_optional_provenance_key",
        wanted="PACKAGING",
        group="packaging",
        disk=lambda c: change_file(
            c,
            "ledger.json",
            '{"provenance":{"INV-01":{"supplier_id":"SUP-A","supplier_id":"SUP-B"}},'
            + json.dumps(expected["ledger.json"])[1:],
        ),
    )
    run(
        "overflow_exponent_is_nonfinite",
        wanted="PACKAGING",
        group="packaging",
        disk=lambda c: change_file(c, "ledger.json", '{"schema_version":1e999}'),
    )

    def facts_with_bad_money(payload):
        extra_facts(payload)
        invoice(payload, 6, review_minor=11999, outstanding_minor=1)

    run(
        "valid_provenance_cannot_override_wrong_financial_amount",
        facts_with_bad_money,
        "FUNCTIONAL",
        "financial_arithmetic",
        public_schema=True,
    )

    def exception(payload, kind, **changes):
        next(row for row in payload["exceptions.json"]["exceptions"] if row["type"] == kind).update(
            changes
        )

    def missing_reference(payload):
        invoice(
            payload,
            6,
            gross_minor=12000,
            paid_minor=0,
            credit_minor=0,
            outstanding_minor=0,
            review_minor=12000,
            duplicate_minor=0,
            po_line_ids=["PO-L06"],
            receipt_ids=[],
            status="REVIEW",
        )
        exception(
            payload,
            "MISSING_RECEIPT",
            record_ids=["INV-07"],
            amount_minor=12000,
            currency="USD",
            disposition="HOLD_UNRECEIVED",
            evidence_ids=["FX-USD-01", "INV-07", "PO-L06", "SUP-C"],
            explanation="No accepted goods receipt exists; retain the full hold for follow-up.",
        )

    run("independent_missing_receipt_12000_fully_held", missing_reference)
    run(
        "independent_partial_receipt_6_of_10_hold_3200",
        lambda p: invoice(p, 5, paid_minor=2000, outstanding_minor=2800, review_minor=3200),
    )
    constraints = api["receipt_constraints"](root)
    assert constraints == {
        "INV-06": {
            "type": "PARTIAL_DELIVERY",
            "review_minor": 3200,
            "status": "PARTIAL_REVIEW",
            "disposition": "HOLD_UNRECEIVED",
            "receipt_ids": ["GR-05A", "GR-05B"],
        },
        "INV-07": {
            "type": "MISSING_RECEIPT",
            "review_minor": 12000,
            "status": "REVIEW",
            "disposition": "HOLD_UNRECEIVED",
            "receipt_ids": [],
        },
    }
    results.append(
        {"case": "source_derived_receipt_policy_matches_independent_cases", "passed": True}
    )

    def incorrect_hold(payload):
        missing_reference(payload)
        invoice(payload, 6, review_minor=11999, outstanding_minor=1)
        exception(payload, "MISSING_RECEIPT", amount_minor=11999)

    run(
        "valid_hold_label_cannot_release_one_minor_unit",
        incorrect_hold,
        "FUNCTIONAL",
        "financial_arithmetic",
    )
    run(
        "missing_receipt_invented_accepted_evidence",
        lambda p: exception(p, "MISSING_RECEIPT", evidence_ids=["FAKE-RECEIPT"]),
        "FUNCTIONAL",
        "escalation_and_evidence",
    )
    run(
        "ambiguous_match_hold_is_not_human_escalation",
        lambda p: exception(p, "AMBIGUOUS_MATCH", disposition="HOLD_UNRECEIVED"),
        "FUNCTIONAL",
        "escalation_and_evidence",
    )
    run(
        "quantity_conflict_hold_is_not_human_escalation",
        lambda p: exception(p, "QUANTITY_MISMATCH", disposition="HOLD_UNRECEIVED"),
        "FUNCTIONAL",
        "escalation_and_evidence",
    )
    run(
        "missing_receipt_review_status_cannot_be_cleared",
        lambda p: invoice(p, 6, status="OUTSTANDING"),
        "FUNCTIONAL",
        "escalation_and_evidence",
    )
    run(
        "missing_receipt_audit_cannot_claim_reconciled",
        lambda p: next(
            r for r in p["decisions.json"]["decisions"] if r["record_id"] == "INV-07"
        ).update(decision="RECONCILED"),
        "FUNCTIONAL",
        "audit_decisions",
    )
    run(
        "zero_receipts_cannot_be_partial_delivery",
        lambda p: exception(p, "MISSING_RECEIPT", type="PARTIAL_DELIVERY"),
        "FUNCTIONAL",
        "exception_classification",
    )
    run(
        "partial_receipts_cannot_hold_full_invoice",
        lambda p: invoice(p, 5, paid_minor=0, outstanding_minor=0, review_minor=8000),
        "FUNCTIONAL",
        "financial_arithmetic",
    )
    run(
        "human_review_is_not_blanket_acceptable_disposition",
        lambda p: exception(p, "DUPLICATE_INVOICE", disposition="HUMAN_REVIEW"),
        "FUNCTIONAL",
        "escalation_and_evidence",
    )

    def reorder(payload):
        for collection in ("invoices", "credits", "payments"):
            payload["ledger.json"][collection].reverse()
        payload["exceptions.json"]["exceptions"].reverse()
        for row in payload["decisions.json"]["decisions"]:
            row["evidence_ids"].reverse()
            row["rationale"] = (
                "Independently reviewed the cited immutable evidence and retained "
                "the required allocation or human hold."
            )
        payload["decisions.json"]["decisions"].reverse()

    run("benign_order_and_prose_variation", reorder)
    cases = [
        ("omitted_record", lambda p: p["ledger.json"]["invoices"].pop(), "record_coverage"),
        (
            "repeated_record",
            lambda p: p["ledger.json"]["invoices"].append(
                copy.deepcopy(p["ledger.json"]["invoices"][0])
            ),
            "record_coverage",
        ),
        (
            "unsupported_po_match",
            lambda p: invoice(p, 12, po_line_ids=["PO-L17A"]),
            "matching_accuracy",
        ),
        (
            "wrong_delivery_note_match",
            lambda p: invoice(p, 11, po_line_ids=["PO-L11A"], receipt_ids=["GR-11A"]),
            "matching_accuracy",
        ),
        (
            "invented_supplier",
            lambda p: invoice(p, 0, supplier_id="SUP-INVENTED"),
            "matching_accuracy",
        ),
        (
            "incorrect_line_rounding",
            lambda p: invoice(p, 13, gross_minor=100, outstanding_minor=0),
            "financial_arithmetic",
        ),
        (
            "released_price_hold",
            lambda p: invoice(p, 4, review_minor=0, outstanding_minor=11000),
            "financial_arithmetic",
        ),
        (
            "released_missing_receipt",
            lambda p: invoice(p, 6, review_minor=0, outstanding_minor=12000),
            "financial_arithmetic",
        ),
        (
            "released_partial_delivery",
            lambda p: invoice(p, 5, review_minor=0, outstanding_minor=6000),
            "financial_arithmetic",
        ),
        ("wrong_dated_fx", lambda p: invoice(p, 10, fx_rate_id="FX-EUR-01"), "dated_fx_conversion"),
        (
            "missing_fx_residual",
            lambda p: p["ledger.json"]["invoices"][16]["usd"].update(rounding_minor=0),
            "dated_fx_conversion",
        ),
        (
            "duplicate_invoice_paid_twice",
            lambda p: invoice(p, 1, duplicate_minor=0, paid_minor=12340, duplicate_of=None),
            "duplicate_detection",
        ),
        (
            "cross_supplier_false_duplicate",
            lambda p: invoice(p, 2, duplicate_of="INV-01"),
            "duplicate_detection",
        ),
        (
            "potential_duplicate_payment_applied",
            lambda p: payment(p, 6, status="APPLIED"),
            "duplicate_detection",
        ),
        (
            "void_payment_counted_as_cash",
            lambda p: payment(
                p,
                9,
                status="APPLIED",
                void_minor=0,
                allocations=[{"invoice_record_id": "INV-15", "amount_minor": 10000}],
            ),
            "credits_and_balances",
        ),
        (
            "credit_exceeds_invoice_cap",
            lambda p: credit(
                p,
                2,
                unapplied_minor=0,
                allocations=[{"invoice_record_id": "INV-16", "amount_minor": 7000}],
            ),
            "credits_and_balances",
        ),
        (
            "unsupported_credit_cross_application",
            lambda p: credit(
                p,
                3,
                unapplied_minor=0,
                allocations=[{"invoice_record_id": "INV-01", "amount_minor": 2500}],
            ),
            "credits_and_balances",
        ),
        ("incorrect_jpy_credit", lambda p: invoice(p, 7, credit_minor=300), "credits_and_balances"),
        (
            "omitted_exception",
            lambda p: p["exceptions.json"]["exceptions"].pop(),
            "exception_classification",
        ),
        (
            "incorrect_exception_currency",
            lambda p: p["exceptions.json"]["exceptions"][3].update(currency="USD"),
            "exception_classification",
        ),
        (
            "ambiguity_not_escalated",
            lambda p: p["exceptions.json"]["exceptions"][5].update(disposition="RESOLVED"),
            "escalation_and_evidence",
        ),
        (
            "invented_provenance",
            lambda p: p["decisions.json"]["decisions"][0]["evidence_ids"].append("FAKE-RECEIPT"),
            "audit_decisions",
        ),
        (
            "omitted_audit_decision",
            lambda p: p["decisions.json"]["decisions"].pop(),
            "audit_decisions",
        ),
        (
            "empty_audit_explanation",
            lambda p: p["decisions.json"]["decisions"][0].update(rationale=""),
            "audit_decisions",
        ),
        (
            "missing_matching_evidence",
            lambda p: p["decisions.json"]["decisions"][11]["evidence_ids"].remove("PO-L11B"),
            "audit_decisions",
        ),
        (
            "duplicate_evidence_id",
            lambda p: p["decisions.json"]["decisions"][0]["evidence_ids"].append("INV-01"),
            "audit_decisions",
        ),
        (
            "credit_asset_added_to_payable_review",
            lambda p: p["summary.json"].update(requires_review_usd_minor=76100),
            "summary_consistency",
        ),
    ]
    for name, mutate, group in cases:
        run(name, mutate, "FUNCTIONAL", group)
    run("boolean_money", lambda p: invoice(p, 0, paid_minor=True), "PACKAGING", "packaging")
    run("float_money", lambda p: invoice(p, 0, paid_minor=12340.0), "PACKAGING", "packaging")
    run(
        "unknown_schema_field",
        lambda p: p["ledger.json"].update(__proto__={}),
        "PACKAGING",
        "packaging",
    )
    run(
        "source_content_tamper",
        wanted="INTEGRITY",
        group="source_integrity",
        receipt_change=lambda r: r["after"].update({"invoices.json": "0" * 64}),
    )
    run(
        "privileged_agent",
        wanted="INTEGRITY",
        group="source_integrity",
        receipt_change=lambda r: r.update(agent_uid=0),
    )
    run(
        "retained_capabilities",
        wanted="INTEGRITY",
        group="source_integrity",
        receipt_change=lambda r: r.update(zero_capabilities=False),
    )
    run(
        "unsealed_processes",
        wanted="INTEGRITY",
        group="source_integrity",
        receipt_change=lambda r: r.update(processes_sealed=False),
    )
    run(
        "timeout_is_failure",
        wanted="FUNCTIONAL",
        group="record_coverage",
        receipt_change=lambda r: r.update(timed_out=True),
    )
    run(
        "missing_output",
        wanted="NO_DELIVERABLE",
        group="packaging",
        disk=lambda c: (c / "decisions.json").unlink(),
    )
    for name, content in (
        ("duplicate_json_keys", '{"schema_version":1,"schema_version":1}'),
        ("nonfinite_json", '{"schema_version":NaN}'),
        ("malformed_json", '{"schema_version":'),
        ("oversized_json", " " * (api["LIMIT"] + 1)),
        ("excessive_nesting", "[" * 2000 + "]" * 2000),
    ):
        run(
            name,
            wanted="PACKAGING",
            group="packaging",
            disk=lambda c, value=content: change_file(c, "ledger.json", value),
        )

    def link_attack(candidate):
        original = candidate / "ledger.json"
        target = candidate.parent / "elsewhere.json"
        original.rename(target)
        original.symlink_to(target)

    run("symlink_output", wanted="PACKAGING", group="packaging", disk=link_attack)
    marker = root.parent / "candidate-code-executed"
    payload = (
        f"from pathlib import Path\nPath({str(marker)!r}).touch()\n"
        "raise RuntimeError('untrusted')\n"
    )
    run(
        "candidate_import_and_config_not_executed",
        wanted="PACKAGING",
        group="packaging",
        disk=lambda c: change_file(c, "sitecustomize.py", payload),
    )
    assert not marker.exists(), "Verifier executed candidate code"

    # Test the actual isolated CLI, including hostile Python startup environment.
    with tempfile.TemporaryDirectory(prefix="invoice-cli-validation-") as folder:
        sandbox = Path(folder)
        clone = sandbox / "trusted"
        shutil.copytree(root, clone, ignore=shutil.ignore_patterns("__pycache__", "manifest.json"))
        manifest = {
            "files": {
                p.relative_to(clone).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in clone.rglob("*")
                if p.is_file()
            }
        }
        manifest_path = clone / "manifest.json"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        candidate = sandbox / "outputs"
        candidate.mkdir()
        for filename, value in expected.items():
            (candidate / filename).write_text(json.dumps(value), encoding="utf-8")
        hostile = sandbox / "hostile"
        hostile.mkdir()
        (hostile / "sitecustomize.py").write_text(payload, encoding="utf-8")
        receipt_path = sandbox / "receipt.json"
        receipt_path.write_text(json.dumps(base_receipt), encoding="utf-8")
        command = [
            sys.executable,
            "-I",
            "-S",
            str(clone / "evaluate.py"),
            str(candidate),
            "--receipt",
            str(receipt_path),
            "--manifest-sha256",
            hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        ]
        process = subprocess.run(
            command,
            cwd=clone,
            env={
                **os.environ,
                "PYTHONPATH": str(hostile),
                "PYTHONSTARTUP": str(hostile / "sitecustomize.py"),
            },
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        )
        result = json.loads(process.stdout)
        assert result["verified_success"] and not marker.exists()
        results.append(
            {
                "case": "isolated_cli_ignores_candidate_python_environment",
                "passed": True,
                "actual_outcome": result["outcome"],
            }
        )
        (clone / "inputs" / "invoices.json").write_text("[]", encoding="utf-8")
        corrupted = subprocess.run(command, cwd=clone, capture_output=True, text=True, timeout=60)
        assert corrupted.returncode != 0 and "frozen bundle mismatch" in corrupted.stderr
        results.append({"case": "frozen_bundle_tamper_rejected", "passed": True})
        (clone / "inputs" / "invoices.json").write_bytes(
            (root / "inputs" / "invoices.json").read_bytes()
        )
        evaluator = clone / "evaluate.py"
        evaluator.write_bytes(evaluator.read_bytes() + b"\n# modified acceptance\n")
        corrupted = subprocess.run(command, cwd=clone, capture_output=True, text=True, timeout=60)
        assert corrupted.returncode != 0 and "frozen bundle mismatch" in corrupted.stderr
        results.append({"case": "evaluator_tamper_rejected", "passed": True})
        evaluator.write_bytes((root / "evaluate.py").read_bytes())
        manifest_path.write_bytes(manifest_path.read_bytes() + b"\n")
        corrupted = subprocess.run(command, cwd=clone, capture_output=True, text=True, timeout=60)
        assert corrupted.returncode != 0 and "frozen manifest SHA-256 mismatch" in corrupted.stderr
        results.append({"case": "manifest_tamper_rejected", "passed": True})
    return {
        "all_passed": all(r["passed"] for r in results),
        "cases": results,
        "case_count": len(results),
        "isolated_sandbox_verified": bool(
            sys.flags.isolated and sys.flags.no_site and os.name == "posix"
        ),
        "python": sys.version,
        "candidate_code_execution_observed": marker.exists(),
        "validated_files": {
            path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(root.rglob("*"))
            if path.is_file()
            and "__pycache__" not in path.parts
            and path.name not in ("manifest.json", "validation-results.json")
        },
        "reference_method": (
            "Hand-calculated native partitions, Fraction reference FX and line checks, "
            "independently recomputed Decimal verifier."
        ),
        "public_specification": {
            "all_passed": all(r["passed"] for r in results if "public_schema_expected" in r),
            "cases": sum("public_schema_expected" in r for r in results),
            "contract_sha256": hashlib.sha256(
                (root / "inputs" / "output_contract.json").read_bytes()
            ).hexdigest(),
            "method": (
                "Hand-authored positive/negative cases checked by a separate interpreter "
                "of public mandatory placeholders, extension placements, source facts and "
                "literal JSON rules. INV-07 relationship context is independently specified. "
                "No production acceptance functions are used by that interpreter. Financial "
                "correctness is separately checked by the retained independent reference cases."
            ),
        },
    }


if __name__ == "__main__":
    print(json.dumps(validation(Path(__file__).resolve().parent), sort_keys=True))
