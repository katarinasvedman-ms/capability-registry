import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager

CURRENCIES = {"USD", "JPY", "KWD"}


class InvalidOrder(Exception):
    pass


class IdempotencyConflict(Exception):
    pass


def validate(payload):
    if not isinstance(payload, dict) or set(payload) != {"currency", "items"}:
        raise InvalidOrder("currency and items are required")
    if payload["currency"] not in CURRENCIES:
        raise InvalidOrder("unsupported currency")
    items = payload["items"]
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        raise InvalidOrder("one to one hundred items are required")
    for item in items:
        if not isinstance(item, dict) or set(item) != {"sku", "quantity", "unit_price_minor"}:
            raise InvalidOrder("invalid item")
        if not isinstance(item["sku"], str) or not 1 <= len(item["sku"]) <= 64:
            raise InvalidOrder("invalid sku")
        for field, minimum in (("quantity", 1), ("unit_price_minor", 0)):
            if type(item[field]) is not int or not minimum <= item[field] <= 1_000_000:
                raise InvalidOrder("invalid " + field)
    return payload


class OrderService:
    def __init__(self, database, pricing):
        self.database = database
        self.pricing = pricing
        with self.connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS orders "
                "(id TEXT PRIMARY KEY, idem TEXT UNIQUE, fingerprint TEXT, body TEXT)"
            )

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.database, timeout=5)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def create(self, payload, key):
        validate(payload)
        if not isinstance(key, str) or not 1 <= len(key) <= 128:
            raise InvalidOrder("Idempotency-Key is required")
        fingerprint = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT fingerprint, body FROM orders WHERE idem=?", (key,)
            ).fetchone()
            if existing:
                if existing[0] != fingerprint:
                    raise IdempotencyConflict("key already used for a different order")
                return json.loads(existing[1]), False
            body = {
                **payload,
                "id": uuid.uuid4().hex,
                "total_minor": self.pricing.total_minor(payload["items"], payload["currency"]),
            }
            connection.execute(
                "INSERT INTO orders VALUES (?,?,?,?)",
                (body["id"], key, fingerprint, json.dumps(body)),
            )
            return body, True

    def get(self, identifier):
        with self.connect() as connection:
            row = connection.execute("SELECT body FROM orders WHERE id=?", (identifier,)).fetchone()
        return json.loads(row[0]) if row else None
