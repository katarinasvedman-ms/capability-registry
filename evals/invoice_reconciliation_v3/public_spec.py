"""Independent interpreter of public output shapes and provenance rules for validation only."""

import json


def accepts(root, payload, evidence_context):
    contract = json.loads((root / "inputs" / "output_contract.json").read_text())
    policy = contract["provenance_policy"]
    documents = {}
    invoice_ids = set()
    for collection in (
        "suppliers",
        "purchase_orders",
        "goods_receipts",
        "invoices",
        "credit_notes",
        "payments",
        "fx_rates",
    ):
        records = json.loads((root / "inputs" / (collection + ".json")).read_text())
        documents.update({record["record_id"]: record for record in records})
        if collection == "invoices":
            invoice_ids = {record["record_id"] for record in records}

    def serialized(value):
        return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))

    def check_projection(value, scope):
        return isinstance(value, dict) and all(
            record in scope
            and record in documents
            and isinstance(fields, dict)
            and all(
                key in documents[record]
                and serialized(actual) == serialized(documents[record][key])
                for key, actual in fields.items()
            )
            for record, fields in value.items()
        )

    def check_shape(value, example):
        if isinstance(example, dict):
            return (
                isinstance(value, dict)
                and value.keys() == example.keys()
                and all(check_shape(value[key], template) for key, template in example.items())
            )
        if isinstance(example, list):
            return isinstance(value, list) and all(check_shape(item, example[0]) for item in value)
        if example is None:
            return value is None or isinstance(value, str)
        if example == "<integer>":
            return type(value) is int
        if example in ("<string>", "<record-id>"):
            return isinstance(value, str)
        return type(value) is type(example) and value == example

    def strip_row(record, example, primary, mode):
        if not isinstance(record, dict):
            raise ValueError("object required")
        mandatory = {key: value for key, value in record.items() if key in example}
        candidates = {}
        for key in primary:
            if key not in documents:
                raise ValueError("unknown primary")
            source = dict(documents[key])
            if "source_record_id" in policy["aliases"]:
                source["source_record_id"] = key
            if key in invoice_ids and "invoice_record_id" in policy["aliases"]:
                source["invoice_record_id"] = key
            for name, value in source.items():
                candidates.setdefault(name, set()).add(serialized(value))
        scope = set(primary)
        for key in primary:
            scope.update(evidence_context.get(key, ()))
        for name, value in record.items():
            if name in example:
                continue
            if name == policy["projection_field"]:
                if not check_projection(value, scope):
                    raise ValueError("invalid projection")
            elif mode != "primary_source_fields_and_provenance" or (
                candidates.get(name) != {serialized(value)}
            ):
                raise ValueError("invalid original fact")
        if not check_shape(mandatory, example):
            raise ValueError("mandatory shape")

    try:
        if payload.keys() != contract["files"].keys() or not policy["required_fields_win"]:
            return False
        for filename, value in payload.items():
            example = contract["files"][filename]
            if not isinstance(value, dict):
                return False
            core = {key: item for key, item in value.items() if key in example}
            for name in value.keys() - example.keys():
                if name != policy["projection_field"] or not check_projection(
                    value[name], set(documents) - set(contract["files"])
                ):
                    return False
            if filename == "ledger.json":
                for collection in ("invoices", "credits", "payments"):
                    for record in core[collection]:
                        strip_row(
                            record,
                            example[collection][0],
                            [record["record_id"]],
                            policy["ledger_rows"],
                        )
                    core[collection] = [
                        {key: item for key, item in record.items() if key in example[collection][0]}
                        for record in core[collection]
                    ]
            elif filename in ("exceptions.json", "decisions.json"):
                collection = "exceptions" if filename == "exceptions.json" else "decisions"
                for record in core[collection]:
                    primary = (
                        record["record_ids"]
                        if collection == "exceptions"
                        else [record["record_id"]]
                    )
                    strip_row(
                        record, example[collection][0], primary, policy[collection[:-1] + "_rows"]
                    )
                core[collection] = [
                    {key: item for key, item in record.items() if key in example[collection][0]}
                    for record in core[collection]
                ]
            if not check_shape(core, example):
                return False
        return True
    except (KeyError, TypeError, ValueError, RecursionError):
        return False
