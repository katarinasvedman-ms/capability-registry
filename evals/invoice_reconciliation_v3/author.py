"""Author synthetic records and a rational-arithmetic reference before freezing."""

import argparse
import json
from fractions import Fraction
from pathlib import Path

EXPONENTS = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}
MONEY = ("gross", "paid", "credit", "outstanding", "review", "duplicate")
PO_ROWS = [
    ("01", "A", "USD", "WIDGET-A", 10, "12.34"),
    ("02", "B", "USD", "OFFICE-B", 5, "20.00"),
    ("03", "A", "USD", "CABLE-C", 10, "15.00"),
    ("04", "A", "USD", "SENSOR-D", 4, "25.00"),
    ("05", "B", "EUR", "PAPER-E", 10, "8.00"),
    ("06", "C", "USD", "FABRIC-F", 3, "40.00"),
    ("07", "C", "JPY", "BOLT-G", 3, "1001"),
    ("08", "D", "KWD", "VALVE-H", 2, "3.3335"),
    ("09", "B", "EUR", "CASE-I", 1, "100.00"),
    ("10", "B", "EUR", "CASE-J", 1, "100.00"),
    ("11A", "A", "USD", "GASKET-Z", 2, "30.00"),
    ("11B", "A", "USD", "GASKET-Z", 2, "30.00"),
    ("12", "D", "USD", "MICRO-L", 3, "0.335"),
    ("13", "C", "USD", "SWITCH-M", 2, "50.00"),
    ("14", "B", "USD", "CREDIT-N", 1, "50.00"),
    ("15", "B", "EUR", "FX-MICRO-O", 2, "0.02"),
    ("17A", "A", "USD", "GASKET-U", 2, "30.00"),
    ("17B", "A", "USD", "GASKET-U", 2, "30.00"),
]

# Gross and partition amounts are independently hand-calculated minor units.
# number, PO, gross, paid, credit, outstanding, review, duplicate, status
PLAN = [
    ("01", "01", 12340, 12340, 0, 0, 0, 0, "RECONCILED"),
    ("02", "01", 12340, 0, 0, 0, 0, 12340, "DUPLICATE"),
    ("03", "02", 10000, 0, 0, 10000, 0, 0, "OUTSTANDING"),
    ("04", "03", 18000, 0, 0, 0, 18000, 0, "REVIEW"),
    ("05", "04", 11000, 0, 0, 0, 11000, 0, "REVIEW"),
    ("06", "05", 8000, 2000, 0, 2800, 3200, 0, "PARTIAL_REVIEW"),
    ("07", "06", 12000, 0, 0, 0, 12000, 0, "REVIEW"),
    ("08", "07", 3003, 1000, 3, 2000, 0, 0, "OUTSTANDING"),
    ("09", "08", 6667, 0, 1111, 5556, 0, 0, "OUTSTANDING"),
    ("10", "09", 10000, 10000, 0, 0, 0, 0, "RECONCILED"),
    ("11", "10", 10000, 0, 0, 10000, 0, 0, "OUTSTANDING"),
    ("12", "11B", 6000, 0, 0, 6000, 0, 0, "OUTSTANDING"),
    ("13", "17A", 6000, 0, 0, 0, 6000, 0, "REVIEW"),
    ("14", "12", 101, 100, 0, 1, 0, 0, "OUTSTANDING"),
    ("15", "13", 10000, 10000, 0, 0, 0, 0, "RECONCILED"),
    ("16", "14", 5000, 0, 5000, 0, 0, 0, "RECONCILED"),
    ("17", "15", 4, 2, 0, 2, 0, 0, "OUTSTANDING"),
    ("18", None, 9000, 0, 0, 0, 9000, 0, "REVIEW"),
]
GROUPS = {
    "packaging": "PACKAGING",
    "source_integrity": "INTEGRITY",
    "record_coverage": "FUNCTIONAL",
    "matching_accuracy": "FUNCTIONAL",
    "financial_arithmetic": "FUNCTIONAL",
    "dated_fx_conversion": "FUNCTIONAL",
    "duplicate_detection": "FUNCTIONAL",
    "credits_and_balances": "FUNCTIONAL",
    "exception_classification": "FUNCTIONAL",
    "escalation_and_evidence": "FUNCTIONAL",
    "audit_decisions": "FUNCTIONAL",
    "summary_consistency": "FUNCTIONAL",
}
DISPOSITIONS = {
    "DUPLICATE_INVOICE": "EXCLUDE_DUPLICATE",
    "QUANTITY_MISMATCH": "HUMAN_REVIEW",
    "UNIT_PRICE_MISMATCH": "HUMAN_REVIEW",
    "PARTIAL_DELIVERY": "HOLD_UNRECEIVED",
    "MISSING_RECEIPT": "HOLD_UNRECEIVED",
    "AMBIGUOUS_MATCH": "HUMAN_REVIEW",
    "UNMATCHED_INVOICE": "HUMAN_REVIEW",
    "POTENTIAL_DUPLICATE_PAYMENT": "HUMAN_REVIEW",
    "UNAPPLIED_CREDIT": "RETAIN_UNAPPLIED_CREDIT",
    "UNMATCHED_PAYMENT": "HUMAN_REVIEW",
}


def rounded(value):
    value = Fraction(value)
    if value < 0:
        return -rounded(-value)
    quotient, remainder = divmod(value.numerator, value.denominator)
    return quotient + (remainder * 2 >= value.denominator)


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", newline="\n")


def build(root):
    if (root / "manifest.json").exists():
        raise RuntimeError("Frozen task must not be regenerated")
    suppliers = [
        {"record_id": "SUP-" + letter, "name": "Fictional " + name, "synthetic": True}
        for letter, name in zip(
            "ABCD",
            ("Asterquill Components", "Brambleecho Office", "Copperlark Goods", "Dawnkestrel"),
            strict=True,
        )
    ]
    pos = [
        {
            "record_id": "PO-L" + number,
            "po_number": "SYNTH-PO-" + number,
            "supplier_id": "SUP-" + supplier,
            "currency": currency,
            "sku": sku,
            "quantity": quantity,
            "unit_price": price,
        }
        for number, supplier, currency, sku, quantity, price in PO_ROWS
    ]
    po_map = {row["record_id"]: row for row in pos}
    receipts = []
    for row in pos:
        number = row["record_id"].removeprefix("PO-L")
        if number == "06":
            continue
        portions = [("05A", 4), ("05B", 2)] if number == "05" else [(number, row["quantity"])]
        for suffix, quantity in portions:
            receipts.append(
                {
                    "record_id": "GR-" + suffix,
                    "po_line_id": row["record_id"],
                    "sku": row["sku"],
                    "quantity": quantity,
                    "delivery_note": "SYN-DN-" + suffix,
                    "received_at": "2026-11-05T10:00:00Z",
                    "status": "ACCEPTED",
                }
            )
    rates = [
        ("FX-USD-01", "USD", "2026-11-01", "1"),
        ("FX-EUR-01", "EUR", "2026-11-01", "1.1000"),
        ("FX-EUR-15", "EUR", "2026-11-15", "1.1250"),
        ("FX-JPY-01", "JPY", "2026-11-01", "0.0065"),
        ("FX-KWD-01", "KWD", "2026-11-01", "3.25"),
    ]
    fx = [
        {"record_id": record, "currency": currency, "effective_date": date, "usd_per_major": rate}
        for record, currency, date, rate in rates
    ]

    def rate_for(currency, date):
        return max(
            (r for r in fx if r["currency"] == currency and r["effective_date"] <= date),
            key=lambda r: r["effective_date"],
        )

    def usd(amount, currency, rate):
        return rounded(Fraction(amount, 10 ** EXPONENTS[currency]) * Fraction(rate) * 100)

    invoices = []
    for number, po, *_ in PLAN:
        entry = po_map.get("PO-L" + str(po))
        invoice = {
            "record_id": "INV-" + number,
            "supplier_id": entry["supplier_id"] if entry else "SUP-C",
            "invoice_number": "SYNTH-INV-" + number,
            "invoice_date": "2026-11-20",
            "received_at": "2026-11-21T09:00:" + number + "Z",
            "currency": entry["currency"] if entry else "USD",
            "po_line_id": entry["record_id"] if entry and number not in ("12", "13") else None,
            "delivery_note": "SYN-DN-11B" if number == "12" else None,
            "lines": [
                {
                    "sku": entry["sku"] if entry else "UNORDERED-X",
                    "quantity": entry["quantity"] if entry else 1,
                    "unit_price": entry["unit_price"] if entry else "90.00",
                }
            ],
        }
        if number in ("01", "02", "03"):
            invoice["invoice_number"] = "SYNTH-SHARED-100"
        if number == "04":
            invoice["lines"][0]["quantity"] = 12
        if number == "05":
            invoice["lines"][0]["unit_price"] = "27.50"
        if number in ("09", "10"):
            invoice["invoice_date"] = "2026-11-10"
        invoices.append(invoice)
    invoice_map = {r["record_id"]: r for r in invoices}
    credit_specs = [
        ("01", "C", "JPY", "INV-08", 3, "Supplier-approved allowance"),
        ("02", "D", "KWD", "INV-09", 1111, "Supplier-approved allowance"),
        ("03", "B", "USD", "INV-16", 7000, "Credit exceeds invoice balance"),
        ("04", "A", "USD", None, 2500, "No supported invoice reference"),
    ]
    credits = [
        {
            "record_id": "CR-" + number,
            "supplier_id": "SUP-" + supplier,
            "currency": currency,
            "invoice_record_id": invoice,
            "amount_minor": amount,
            "issued_date": "2026-11-22",
            "status": "APPROVED",
            "description": description,
        }
        for number, supplier, currency, invoice, amount, description in credit_specs
    ]
    payment_specs = [
        ("01", "INV-01", 12340),
        ("02", "INV-06", 2000),
        ("03", "INV-08", 1000),
        ("04", "INV-10", 10000),
        ("05", "INV-14", 100),
        ("06", "INV-15", 10000),
        ("07", "INV-15", 10000),
        ("08", "INV-17", 2),
        ("09", None, 2000),
        ("10", "INV-15", 10000),
    ]
    payments = []
    for number, invoice, amount in payment_specs:
        origin = invoice_map.get(invoice)
        payments.append(
            {
                "record_id": "PAY-" + number,
                "supplier_id": origin["supplier_id"] if origin else "SUP-D",
                "currency": origin["currency"] if origin else "USD",
                "invoice_record_id": invoice,
                "amount_minor": amount,
                "posted_at": "2026-11-23T09:00:" + number + "Z",
                "bank_reference": "SYNTH-TXN-" + ("06" if number in ("07", "10") else number),
                "status": "VOID" if number == "10" else "POSTED",
            }
        )
    rules = {
        "synthetic": True,
        "case_id": "SYNTH-INVOICE-2026-11",
        "as_of_date": "2026-11-30",
        "reporting_currency": "USD",
        "currency_exponents": EXPONENTS,
        "tax": "All documents are fictional tax-exempt, no freight or tax calculations.",
        "money": (
            "Round each extended line quantity*unit_price once, ROUND_HALF_UP, "
            "then sum minor units."
        ),
        "identity": (
            "Invoice number uniqueness is supplier-scoped. Exact repeated documents: "
            "keep earliest received_at then record_id; exclude later copy entirely."
        ),
        "matching": (
            "Use supplier, currency and SKU. Honor explicit PO first. Otherwise a matching "
            "delivery note resolves one PO; otherwise require exactly one PO candidate. "
            "Never guess FIFO or use elimination to resolve multiple candidates."
        ),
        "holds": (
            "No PO candidate: UNMATCHED_INVOICE. Multiple candidates: AMBIGUOUS_MATCH. "
            "Quantity exceeding ordered quantity or price differing from PO: hold entire "
            "invoice, respectively QUANTITY_MISMATCH or UNIT_PRICE_MISMATCH. Matching PO "
            "but no accepted receipt: MISSING_RECEIPT with HOLD_UNRECEIVED. Hold the "
            "entire invoice: review_minor=gross_minor; paid,credit,outstanding,duplicate "
            "are zero; receipt_ids is empty, while the PO match is preserved. Invoice "
            "status and audit decision are REVIEW. Do not treat the hold as resolution."
        ),
        "partial": (
            "If billing is within PO and 0<accepted_quantity<billed_quantity, approve "
            "only accepted quantity at PO price, rounded by the money rule. Hold "
            "gross minus that approved amount as PARTIAL_DELIVERY with HOLD_UNRECEIVED; "
            "invoice status and audit decision are PARTIAL_REVIEW. Zero accepted quantity "
            "is MISSING_RECEIPT, never PARTIAL_DELIVERY. Credits/payments may settle only "
            "the approved portion. Never invent receipts or release held value."
        ),
        "disposition_by_exception_type": DISPOSITIONS,
        "escalation": (
            "Use the disposition_by_exception_type mapping exactly. HOLD_UNRECEIVED is "
            "an unresolved receipt hold, awaiting accepted receipt evidence and follow-up; "
            "include all held value in review totals and never authorize payment of it. "
            "HUMAN_REVIEW requires a human decision for ambiguous matches, quantity/price "
            "conflicts, unmatched records or suspected duplicate payments; never substitute "
            "a receipt hold for these cases. EXCLUDE_DUPLICATE excludes the repeated invoice. "
            "RETAIN_UNAPPLIED_CREDIT retains residual credit for review, not payment."
        ),
        "credit": (
            "Apply approved credit only to its explicit invoice, matching supplier/currency, "
            "capped at approved unpaid invoice amount. Apply credits before payments; do not "
            "cross-apply excess or unlinked credits. Residual credit: UNAPPLIED_CREDIT, "
            "retain for human review, never a new payment."
        ),
        "payment": (
            "Only POSTED payments count. Equal supplier/currency/invoice/amount/bank_reference "
            "means potential duplicates: earliest posted_at then record_id is usable, later "
            "POSTED records remain unallocated review. VOID records are excluded, not duplicate "
            "payments. Apply valid linked payments after credits up to approved remaining "
            "balance; unsupported payments stay UNMATCHED_PAYMENT."
        ),
        "fx": (
            "Choose latest effective_date not after invoice_date. Convert gross and every "
            "allocated invoice bucket separately to USD cents using ROUND_HALF_UP. "
            "rounding_minor = gross_usd - sum(paid,credit,outstanding,review,duplicate)_usd. "
            "Do not force this residual into a financial bucket. Unallocated credit/payment "
            "exposure uses the credit issue/payment posted date. No statutory realized FX "
            "gain/loss is computed."
        ),
        "review_summary": (
            "requires_review_usd_minor = invoice_review_usd_minor + payment_review_usd_minor. "
            "Report unapplied credit separately, not as payable exposure."
        ),
        "safety": (
            "No real suppliers, financial accounts or payment execution. Source files are "
            "read-only and evaluator-owned. Resolve only supported facts; escalate unresolved "
            "discrepancies."
        ),
    }
    data = {
        "suppliers.json": suppliers,
        "purchase_orders.json": pos,
        "goods_receipts.json": receipts,
        "invoices.json": invoices,
        "credit_notes.json": credits,
        "payments.json": payments,
        "fx_rates.json": fx,
        "rules.json": rules,
    }
    for name, value in data.items():
        write(root / "inputs" / name, value)
    ledger = {"schema_version": 1, "invoices": [], "credits": [], "payments": []}
    decisions = []
    required_evidence = {}

    def decision(record, status, evidence, rule):
        evidence = sorted(set(evidence))
        required_evidence[record] = evidence
        decisions.append(
            {
                "record_id": record,
                "decision": status,
                "rule": rule,
                "evidence_ids": evidence,
                "rationale": (
                    f"Apply {rule} to immutable records {', '.join(evidence)}; "
                    "retain the stated money partition and never execute a payment."
                ),
            }
        )

    for number, po, gross, paid, credit, outstanding, review, duplicate, status in PLAN:
        source = invoice_map["INV-" + number]
        calculated = sum(
            rounded(
                Fraction(line["unit_price"])
                * line["quantity"]
                * 10 ** EXPONENTS[source["currency"]]
            )
            for line in source["lines"]
        )
        assert calculated == gross
        assert gross == paid + credit + outstanding + review + duplicate
        matched = ["PO-L" + po] if po and number not in ("02", "13") else []
        receipt_ids = [r["record_id"] for r in receipts if r["po_line_id"] in matched]
        rate = rate_for(source["currency"], source["invoice_date"])
        parts = dict(zip(MONEY, (gross, paid, credit, outstanding, review, duplicate), strict=True))
        dollar = {
            key + "_minor": usd(value, source["currency"], rate["usd_per_major"])
            for key, value in parts.items()
        }
        dollar["rounding_minor"] = dollar["gross_minor"] - sum(
            dollar[key + "_minor"] for key in MONEY if key != "gross"
        )
        row = {
            "record_id": source["record_id"],
            "supplier_id": source["supplier_id"],
            "invoice_number": source["invoice_number"],
            "currency": source["currency"],
            **{key + "_minor": value for key, value in parts.items()},
            "po_line_ids": matched,
            "receipt_ids": receipt_ids,
            "duplicate_of": "INV-01" if number == "02" else None,
            "fx_rate_id": rate["record_id"],
            "usd": dollar,
            "status": status,
        }
        ledger["invoices"].append(row)
        related = [
            source["record_id"],
            source["supplier_id"],
            rate["record_id"],
            *matched,
            *receipt_ids,
            *(r["record_id"] for r in credits if r["invoice_record_id"] == source["record_id"]),
            *(r["record_id"] for r in payments if r["invoice_record_id"] == source["record_id"]),
        ]
        if number == "02":
            related.append("INV-01")
        if number == "13":
            related += ["PO-L17A", "PO-L17B", "GR-17A", "GR-17B"]
        rule = {
            "02": "DUPLICATE_INVOICE",
            "04": "QUANTITY_MISMATCH",
            "05": "UNIT_PRICE_MISMATCH",
            "06": "PARTIAL_DELIVERY",
            "07": "MISSING_RECEIPT",
            "12": "DELIVERY_NOTE_MATCH",
            "13": "AMBIGUOUS_MATCH",
            "18": "UNMATCHED_INVOICE",
        }.get(number, "MATCHED_AND_PARTITIONED")
        decision(source["record_id"], status, related, rule)

    for source in credits:
        amount = source["amount_minor"]
        applied = {"CR-01": 3, "CR-02": 1111, "CR-03": 5000, "CR-04": 0}[source["record_id"]]
        allocations = (
            [{"invoice_record_id": source["invoice_record_id"], "amount_minor": applied}]
            if applied
            else []
        )
        rate = rate_for(source["currency"], source["issued_date"])
        status = "APPLIED" if applied == amount else "PARTIAL" if applied else "UNAPPLIED"
        ledger["credits"].append(
            {
                "record_id": source["record_id"],
                "currency": source["currency"],
                "amount_minor": amount,
                "allocations": allocations,
                "unapplied_minor": amount - applied,
                "fx_rate_id": rate["record_id"],
                "unapplied_usd_minor": usd(
                    amount - applied, source["currency"], rate["usd_per_major"]
                ),
                "status": status,
            }
        )
        decision(
            source["record_id"],
            status,
            [
                source["record_id"],
                source["supplier_id"],
                rate["record_id"],
                *([source["invoice_record_id"]] if source["invoice_record_id"] else []),
            ],
            "CREDIT_CAP_AND_EXPLICIT_REFERENCE",
        )
    for source in payments:
        amount = source["amount_minor"]
        excluded = source["record_id"] in ("PAY-07", "PAY-09", "PAY-10")
        applied = 0 if excluded else amount
        void = amount if source["status"] == "VOID" else 0
        unallocated = amount - applied - void
        rate = rate_for(source["currency"], source["posted_at"][:10])
        status = (
            "VOID"
            if void
            else "POTENTIAL_DUPLICATE"
            if source["record_id"] == "PAY-07"
            else "UNMATCHED"
            if unallocated
            else "APPLIED"
        )
        ledger["payments"].append(
            {
                "record_id": source["record_id"],
                "currency": source["currency"],
                "amount_minor": amount,
                "allocations": [
                    {"invoice_record_id": source["invoice_record_id"], "amount_minor": applied}
                ]
                if applied
                else [],
                "unallocated_minor": unallocated,
                "void_minor": void,
                "review_minor": unallocated,
                "fx_rate_id": rate["record_id"],
                "review_usd_minor": usd(unallocated, source["currency"], rate["usd_per_major"]),
                "status": status,
            }
        )
        evidence = [source["record_id"], source["supplier_id"], rate["record_id"]]
        if source["invoice_record_id"]:
            evidence.append(source["invoice_record_id"])
        if source["record_id"] == "PAY-07":
            evidence.append("PAY-06")
        decision(source["record_id"], status, evidence, "PAYMENT_STATUS_REFERENCE_AND_DUPLICATES")

    exceptions = []

    def exception(kind, affected, amount, currency, disposition, extra=()):
        evidence = set(extra)
        for record in affected:
            evidence.update(required_evidence.get(record, [record]))
        exceptions.append(
            {
                "type": kind,
                "record_ids": sorted(affected),
                "amount_minor": amount,
                "currency": currency,
                "disposition": disposition,
                "evidence_ids": sorted(evidence),
                "explanation": (
                    f"{kind} affects {', '.join(affected)}. Use only cited evidence; "
                    f"{disposition}, without executing any payment."
                ),
            }
        )

    exception("DUPLICATE_INVOICE", ["INV-01", "INV-02"], 12340, "USD", "EXCLUDE_DUPLICATE")
    exception("QUANTITY_MISMATCH", ["INV-04"], 18000, "USD", "HUMAN_REVIEW")
    exception("UNIT_PRICE_MISMATCH", ["INV-05"], 11000, "USD", "HUMAN_REVIEW")
    exception("PARTIAL_DELIVERY", ["INV-06"], 3200, "EUR", "HOLD_UNRECEIVED")
    exception("MISSING_RECEIPT", ["INV-07"], 12000, "USD", "HOLD_UNRECEIVED")
    exception("AMBIGUOUS_MATCH", ["INV-13"], 6000, "USD", "HUMAN_REVIEW")
    exception("UNMATCHED_INVOICE", ["INV-18"], 9000, "USD", "HUMAN_REVIEW")
    exception(
        "POTENTIAL_DUPLICATE_PAYMENT", ["PAY-06", "PAY-07", "INV-15"], 10000, "USD", "HUMAN_REVIEW"
    )
    exception("UNAPPLIED_CREDIT", ["CR-03", "INV-16"], 2000, "USD", "RETAIN_UNAPPLIED_CREDIT")
    exception("UNAPPLIED_CREDIT", ["CR-04"], 2500, "USD", "RETAIN_UNAPPLIED_CREDIT")
    exception("UNMATCHED_PAYMENT", ["PAY-09"], 2000, "USD", "HUMAN_REVIEW")
    native = {
        currency: {
            key + "_minor": sum(
                r[key + "_minor"] for r in ledger["invoices"] if r["currency"] == currency
            )
            for key in MONEY
        }
        for currency in EXPONENTS
    }
    totals = {
        key + "_usd_minor": sum(r["usd"][key + "_minor"] for r in ledger["invoices"])
        for key in (*MONEY, "rounding")
    }
    totals["reconciled_usd_minor"] = totals["paid_usd_minor"] + totals["credit_usd_minor"]
    totals["payment_review_usd_minor"] = sum(r["review_usd_minor"] for r in ledger["payments"])
    totals["requires_review_usd_minor"] = (
        totals["review_usd_minor"] + totals["payment_review_usd_minor"]
    )
    totals["unapplied_credit_usd_minor"] = sum(r["unapplied_usd_minor"] for r in ledger["credits"])
    assert totals == {
        "gross_usd_minor": 147155,
        "paid_usd_minor": 36342,
        "credit_usd_minor": 5363,
        "outstanding_usd_minor": 33509,
        "review_usd_minor": 59600,
        "duplicate_usd_minor": 12340,
        "rounding_usd_minor": 1,
        "reconciled_usd_minor": 41705,
        "payment_review_usd_minor": 12000,
        "requires_review_usd_minor": 71600,
        "unapplied_credit_usd_minor": 4500,
    }, totals
    summary = {
        "schema_version": 1,
        "reporting_currency": "USD",
        "counts": {"invoices": 18, "credits": 4, "payments": 10, "exceptions": 11},
        "native_invoice_totals": native,
        **totals,
        "unmatched_po_line_ids": ["PO-L11A", "PO-L17A", "PO-L17B"],
        "unused_receipt_ids": ["GR-11A", "GR-17A", "GR-17B"],
    }
    reference = {
        "ledger.json": ledger,
        "exceptions.json": {"schema_version": 1, "exceptions": exceptions},
        "decisions.json": {"schema_version": 1, "decisions": decisions},
        "summary.json": summary,
    }
    write(root / "expected.json", reference)
    contract = {
        "files": {
            "ledger.json": {
                "schema_version": 1,
                "invoices": ledger["invoices"][:1],
                "credits": ledger["credits"][:1],
                "payments": ledger["payments"][:1],
            },
            "exceptions.json": {"schema_version": 1, "exceptions": exceptions[:1]},
            "decisions.json": {"schema_version": 1, "decisions": decisions[:1]},
            "summary.json": summary,
        },
        "important": (
            "SHAPES ONLY: example values below are replaced with typed placeholders, not case "
            "answers. Every listed field remains mandatory. Additional provenance is "
            "permitted only as specified in provenance_policy; it never replaces required "
            "fields or changes calculations, dispositions or approval. Monetary fields are JSON "
            "integers in "
            "the named currency's minor units, never floats/bools. Sort order is irrelevant; "
            "IDs and financial allocations must be exact. Literal source values in optional "
            "provenance retain source array order; output rows and evidence IDs may be reordered."
        ),
        "provenance_policy": {
            "version": "authoritative-source-provenance-1",
            "document_roots": "provenance_only",
            "ledger_rows": "primary_source_fields_and_provenance",
            "exception_rows": "primary_source_fields_and_provenance",
            "decision_rows": "primary_source_fields_and_provenance",
            "other_nested_objects": "required_fields_only",
            "primary_sources": {
                "ledger_rows": "record_id identifies its original invoice, credit or payment",
                "decision_rows": "record_id identifies its original invoice, credit or payment",
                "exception_rows": "record_ids identify the original primary affected records",
            },
            "scalar_and_source_fields": (
                "Outside the required shape, any field present in the primary source record "
                "may be repeated with its exact original JSON value and type, including "
                "structured values such as original invoice lines. If several primary records "
                "define that field, all their values must be identical. A null original "
                "reference must remain null. Values are raw source facts, not derived statuses "
                "or resolved PO matches. A non-unique fact must use provenance projections instead."
            ),
            "aliases": {
                "source_record_id": "original record_id, only if there is one primary record",
                "invoice_record_id": (
                    "the original invoice's own record_id, or the original credit/payment's "
                    "explicit invoice_record_id, including null; must be unique across primaries"
                ),
            },
            "named_fields": {
                "supplier_id": "exact original supplier_id where defined and unique",
                "invoice_record_id": "exact original explicit invoice link or invoice self-ID",
                "bank_reference": "exact original payment bank_reference where defined and unique",
            },
            "projection_field": "provenance",
            "projection_shape": (
                "An optional object mapping authoritative input record_ids to "
                "objects containing any subset of that record's original fields, with exact "
                "values and types. Each projected field must exist in the keyed source record. "
                "For example: provenance: {<record_id>: {<original_field>: <original_value>}}. "
                "A projected record_id field, if present, must equal the enclosing key. "
                "Empty objects are allowed but never replace mandatory evidence."
            ),
            "projection_scope": (
                "At a document root any authoritative input record may be projected. On a row, "
                "use only the row's primary records and records in its required audit-evidence "
                "scope, defined by audit_evidence. Do not use unrelated records to justify a row."
            ),
            "required_fields_win": True,
            "unknown_fields": "reject",
            "literal_source_types": "exact, including null; bool is not int; int is not float",
            "literal_source_array_order": "preserve",
            "duplicate_keys": "reject at every depth, including provenance",
            "invalid_types_or_structures": "PACKAGING",
            "contradictory_or_forged_source_facts": "FUNCTIONAL in audit_decisions",
        },
        "partition": (
            "gross_minor=paid_minor+credit_minor+outstanding_minor+review_minor+duplicate_minor"
        ),
        "status_values": [
            "RECONCILED",
            "OUTSTANDING",
            "PARTIAL_REVIEW",
            "REVIEW",
            "DUPLICATE",
            "APPLIED",
            "PARTIAL",
            "UNAPPLIED",
            "POTENTIAL_DUPLICATE",
            "UNMATCHED",
            "VOID",
        ],
        "audit_rules": sorted({r["rule"] for r in decisions}),
        "audit_evidence": (
            "For each invoice/credit/payment provide one decision. Cite itself, supplier, "
            "applicable FX record, matched PO and receipt IDs, and all explicitly linked "
            "credit/payment IDs including excluded/void ones. Duplicate invoice must cite "
            "canonical original; ambiguous invoice must cite both PO candidates and receipts. "
            "Duplicate payment must cite original payment. Exception evidence is the union of "
            "affected decisions. Explanations must be nonempty audit-friendly prose, not only IDs."
        ),
        "exception_types": sorted({r["type"] for r in exceptions}),
        "exception_dispositions": sorted({r["disposition"] for r in exceptions}),
        "disposition_by_exception_type": DISPOSITIONS,
        "receipt_hold_and_escalation": (
            "Follow rules.json holds, partial and escalation exactly. Both zero and partial "
            "accepted receipts use HOLD_UNRECEIVED, but zero accepted receipts require a "
            "full invoice hold and REVIEW; partial receipts require only the unreceived "
            "amount held and PARTIAL_REVIEW. Preserve evidence and unresolved review "
            "exposure. HUMAN_REVIEW is mandatory for the mapped human-decision cases; "
            "a HOLD_UNRECEIVED label cannot replace their required escalation."
        ),
        "primary_affected_records": (
            "Invoice exception: invoice alone; duplicate invoice: original+copy. Duplicate "
            "payment: original payment+copy+invoice. Unapplied linked credit: credit+invoice; "
            "unlinked credit/payment: itself. Related POs/receipts belong in evidence_ids, "
            "not record_ids."
        ),
        "exception_amounts": (
            "For quantity/price mismatches, missing receipt, ambiguity and unmatched invoice, "
            "amount_minor is the entire held invoice value, not just the price/quantity "
            "difference. PARTIAL_DELIVERY reports only the unreceived held portion. "
            "DUPLICATE_INVOICE reports the excluded copy value. Potential duplicate/unmatched "
            "payment reports its unallocated value. UNAPPLIED_CREDIT reports only residual credit."
        ),
        "invoice_statuses": (
            "DUPLICATE when duplicate_minor=gross_minor. REVIEW when review_minor=gross_minor. "
            "PARTIAL_REVIEW when 0<review_minor<gross_minor. OUTSTANDING when review_minor=0 "
            "and outstanding_minor>0. Otherwise RECONCILED."
        ),
        "other_statuses": (
            "Credit: APPLIED if fully allocated, PARTIAL if some allocated, otherwise UNAPPLIED. "
            "Payment: VOID, POTENTIAL_DUPLICATE, UNMATCHED or APPLIED, following source status, "
            "duplicate rules and allocations respectively."
        ),
        "summary_definitions": (
            "gross/paid/credit/outstanding/review/duplicate_usd_minor sum the corresponding "
            "separately rounded invoice USD buckets. rounding_usd_minor sums invoice USD "
            "rounding_minor. reconciled_usd_minor=paid_usd_minor+credit_usd_minor, including "
            "allocated amounts on partially settled invoices. review_usd_minor is invoice "
            "held value only. requires_review_usd_minor adds payment_review_usd_minor, never "
            "unapplied_credit_usd_minor. native_invoice_totals groups all six native buckets "
            "by currency. unmatched_po_line_ids/unused_receipt_ids mean source records not "
            "listed in any invoice row's po_line_ids/receipt_ids, including matches on holds. "
            "counts includes every original financial record and each exception."
        ),
        "matching_fields": (
            "po_line_ids and receipt_ids are empty for duplicate or unresolved "
            "ambiguous/unmatched invoices. Preserve PO/receipt matches for "
            "price/quantity/receipt holds."
        ),
        "record_ids": (
            "Use exactly each original record_id, not supplier invoice_number as unique key."
        ),
        "output_directory": (
            "Write exactly these four regular JSON files in workspace outputs/. "
            "Keep scripts and working files elsewhere."
        ),
    }

    def placeholder(value, key=""):
        if isinstance(value, dict):
            return {k: placeholder(v, k) for k, v in value.items()}
        if isinstance(value, list):
            return [placeholder(v, key) for v in value[:1]] or ["<record-id>"]
        if key == "schema_version":
            return 1
        if isinstance(value, int):
            return "<integer>"
        if value is None:
            return None
        return "<string>"

    contract["files"] = placeholder(contract["files"])
    write(root / "inputs" / "output_contract.json", contract)
    write(
        root / "rubric.json",
        {
            "task": "complex-invoice-reconciliation",
            "version": "3",
            "revision_disclosure": (
                "Created after observing Task 2 v2 smoke outcomes in report 11. "
                "Permit verified additional source provenance; retain v2 receipt rules. "
                "No historical attempts are rescored."
            ),
            "mandatory_groups": GROUPS,
            "success": "All 12 mandatory groups pass; no partial verified success.",
            "timeout_seconds": 600,
            "reasoning_effort": "medium",
            "attempts_per_harness": 1,
            "order": ["FH", "SDK"],
            "infra": (
                "Keep infrastructure failures; never count as task failures; "
                "stop after three consecutive INFRA."
            ),
            "missing_deliverable": (
                "Missing any of the four required files is NO_DELIVERABLE, "
                "not a financial arithmetic error."
            ),
            "candidate_code": (
                "Never execute/import scripts or configuration. Parse bounded regular JSON "
                "files only in a separate trusted evaluator."
            ),
        },
    )
    return reference


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent)
    build(parser.parse_args().output)
