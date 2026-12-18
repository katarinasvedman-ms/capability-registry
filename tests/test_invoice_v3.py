import copy
import json
import shutil

import pytest

from evals.invoice_reconciliation_v3 import evaluate as acceptance
from evals.invoice_reconciliation_v3 import public_spec
from evals.invoice_reconciliation_v3.freeze import ROOT


def grade(tmp_path, mutate=None):
    payload = copy.deepcopy(acceptance.gold_audit(ROOT))
    if mutate:
        mutate(payload)
    target = tmp_path / "outputs"
    target.mkdir()
    for name, value in payload.items():
        (target / name).write_text(json.dumps(value), encoding="utf-8")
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
    return acceptance.evaluate(ROOT, target, receipt)


def test_required_only_output_still_passes(tmp_path):
    assert grade(tmp_path)["verified_success"]


def test_valid_source_provenance_fields_pass(tmp_path):
    def mutate(payload):
        payload["ledger.json"]["credits"][0].update(supplier_id="SUP-C", invoice_record_id="INV-08")
        payload["ledger.json"]["payments"][0].update(
            supplier_id="SUP-A", invoice_record_id="INV-01", bank_reference="SYNTH-TXN-01"
        )
        payload["ledger.json"]["invoices"][6]["provenance"] = {
            "PO-L06": {"quantity": 3, "unit_price": "40.00"}
        }

    assert grade(tmp_path, mutate)["verified_success"]


@pytest.mark.parametrize(
    "changes",
    [
        {"supplier_id": "SUP-C"},
        {"invoice_record_id": "INV-07"},
        {"bank_reference": "FORGED"},
    ],
)
def test_forged_payment_provenance_fails(tmp_path, changes):
    result = grade(tmp_path, lambda p: p["ledger.json"]["payments"][0].update(changes))
    assert not result["verified_success"]
    assert result["groups"]["audit_decisions"]["status"] == "FAIL"


def test_valid_provenance_cannot_override_wrong_financial_amount(tmp_path):
    def mutate(payload):
        payload["ledger.json"]["invoices"][6].update(
            invoice_record_id="INV-07", review_minor=11999, outstanding_minor=1
        )

    result = grade(tmp_path, mutate)
    assert result["groups"]["financial_arithmetic"]["status"] == "FAIL"


def test_forged_relationship_in_projection_fails(tmp_path):
    result = grade(
        tmp_path,
        lambda p: p["ledger.json"]["invoices"][6].update(
            provenance={"PO-L01": {"record_id": "PO-L01"}}
        ),
    )
    assert result["groups"]["audit_decisions"]["status"] == "FAIL"


def test_boolean_is_not_authoritative_integer(tmp_path):
    result = grade(
        tmp_path,
        lambda p: p["ledger.json"]["invoices"][6].update(provenance={"PO-L06": {"quantity": True}}),
    )
    assert result["groups"]["packaging"]["status"] == "FAIL"


def test_provenance_does_not_replace_mandatory_fields(tmp_path):
    result = grade(tmp_path, lambda p: p["ledger.json"]["invoices"][6].pop("review_minor"))
    assert result["groups"]["packaging"]["status"] == "FAIL"


def test_public_specification_interpreter_reads_published_extension_rule(tmp_path):
    shutil.copytree(ROOT / "inputs", tmp_path / "inputs")
    payload = acceptance.gold_audit(ROOT)
    payload["ledger.json"]["payments"][0]["bank_reference"] = "SYNTH-TXN-01"
    assert public_spec.accepts(tmp_path, payload, {})
    contract_path = tmp_path / "inputs" / "output_contract.json"
    contract = json.loads(contract_path.read_text())
    contract["provenance_policy"]["ledger_rows"] = "required_fields_only"
    contract_path.write_text(json.dumps(contract))
    assert not public_spec.accepts(tmp_path, payload, {})
