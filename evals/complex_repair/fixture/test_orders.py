import tempfile
import unittest
from pathlib import Path

from orders import IdempotencyConflict, InvalidOrder, OrderService
from pricing import PricingAdapter


class LegacyQuote:
    def quote(self, items, currency):
        return {"total": 1500}


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.service = OrderService(
            str(Path(self.folder.name) / "orders.db"), PricingAdapter(LegacyQuote())
        )
        self.payload = {
            "currency": "USD",
            "items": [{"sku": "A", "quantity": 1, "unit_price_minor": 1000}],
        }

    def test_create_and_read(self):
        order, created = self.service.create(self.payload, "one")
        self.assertTrue(created)
        self.assertEqual(order["total_minor"], 1500)
        self.assertEqual(self.service.get(order["id"]), order)

    def test_idempotent_retry(self):
        first, _ = self.service.create(self.payload, "one")
        second, created = self.service.create(self.payload, "one")
        self.assertFalse(created)
        self.assertEqual(first, second)

    def test_conflicting_retry(self):
        self.service.create(self.payload, "one")
        with self.assertRaises(IdempotencyConflict):
            self.service.create({**self.payload, "currency": "JPY"}, "one")

    def test_invalid_quantity(self):
        self.payload["items"][0]["quantity"] = 0
        with self.assertRaises(InvalidOrder):
            self.service.create(self.payload, "one")
