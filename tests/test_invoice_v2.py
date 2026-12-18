import copy
import json

import pytest

from evals.invoice_reconciliation_v2 import evaluate as acceptance
from evals.invoice_reconciliation_v2.freeze import ROOT


def evaluate(tmp_path, mutate=None):
    payload = copy.deepcopy(acceptance.gold_audit(ROOT))
    if mutate:
        mutate(payload)
    output = tmp_path / "outputs"
    output.mkdir()
    for name, value in payload.items():
        (output / name).write_text(json.dumps(value), encoding="utf-8")
    hashes = acceptance.input_hashes(ROOT)
    receipt = {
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
    return acceptance.evaluate(ROOT, output, receipt)


def exception(payload, kind):
    return next(row for row in payload["exceptions.json"]["exceptions"] if row["type"] == kind)


def test_missing_receipt_full_hold_passes(tmp_path):
    result = evaluate(tmp_path)
    assert result["verified_success"]
    assert all(group["status"] == "PASS" for group in result["groups"].values())


def test_valid_receipt_disposition_does_not_authorize_releasing_money(tmp_path):
    def mutate(payload):
        invoice = payload["ledger.json"]["invoices"][6]
        invoice.update(review_minor=11999, outstanding_minor=1)
        exception(payload, "MISSING_RECEIPT").update(
            disposition="HOLD_UNRECEIVED", amount_minor=11999
        )

    result = evaluate(tmp_path, mutate)
    assert not result["verified_success"]
    assert result["groups"]["financial_arithmetic"]["status"] == "FAIL"


@pytest.mark.parametrize("kind", ["AMBIGUOUS_MATCH", "QUANTITY_MISMATCH", "UNMATCHED_PAYMENT"])
def test_receipt_hold_cannot_replace_required_human_escalation(tmp_path, kind):
    result = evaluate(tmp_path, lambda p: exception(p, kind).update(disposition="HOLD_UNRECEIVED"))
    assert result["groups"]["escalation_and_evidence"]["status"] == "FAIL"


def test_wrong_receipt_evidence_is_not_accepted(tmp_path):
    result = evaluate(
        tmp_path, lambda p: exception(p, "MISSING_RECEIPT").update(evidence_ids=["GR-INVENTED"])
    )
    failures = result["groups"]["escalation_and_evidence"]["failures"]
    assert any(r["check"].endswith(".invented_evidence") for r in failures)
