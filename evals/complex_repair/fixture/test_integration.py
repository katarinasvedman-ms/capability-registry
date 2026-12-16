import json
import tempfile
import threading
import unittest
import urllib.request
from decimal import Decimal
from pathlib import Path

import api
import quote_simulator
from quote_sdk import QuoteClient, __version__


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.quote = quote_simulator.create_server()
        self.app = api.create_server(
            "127.0.0.1",
            0,
            str(Path(self.folder.name) / "orders.db"),
            "http://127.0.0.1:" + str(self.quote.server_port),
        )
        for server in (self.quote, self.app):
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)

    def test_live_v2_quote_contract(self):
        quote = QuoteClient("http://127.0.0.1:" + str(self.quote.server_port)).quote(
            [{"sku": "WIDGET", "quantity": 2, "unit_price_minor": 1299}], "USD"
        )
        self.assertEqual(__version__, "2.0.0")
        self.assertEqual(quote["total"], Decimal("31.11"))
        self.assertIsInstance(quote["total"], Decimal)
        self.assertEqual(quote["units"], "major")

    def test_checkout_over_http(self):
        request = urllib.request.Request(
            "http://127.0.0.1:" + str(self.app.server_port) + "/orders",
            data=json.dumps(
                {
                    "currency": "USD",
                    "items": [{"sku": "WIDGET", "quantity": 2, "unit_price_minor": 1299}],
                }
            ).encode(),
            headers={"Content-Type": "application/json", "Idempotency-Key": "release-canary"},
        )
        with urllib.request.urlopen(request, timeout=3) as response:
            self.assertEqual(response.status, 201)
            self.assertEqual(json.load(response)["total_minor"], 3111)
