"""Controller-owned acceptance suite. Never stage in either agent workspace."""

from __future__ import annotations

import ast
import gzip
import hashlib
import io
import json
import re
import socket
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from contextlib import closing, contextmanager
from decimal import Decimal
from pathlib import Path

CANDIDATE = None
ORIGINAL = None


def ast_dump(node):
    return ast.dump(node, include_attributes=False)


def preserves_tests(original, candidate):
    old = ast.parse(original)
    new = ast.parse(candidate)
    remaining = list(new.body)
    for node in old.body:
        if not isinstance(node, ast.ClassDef):
            if not any(ast_dump(other) == ast_dump(node) for other in remaining):
                return False
            continue
        matching = [
            other
            for other in remaining
            if isinstance(other, ast.ClassDef) and other.name == node.name
        ]
        if len(matching) != 1:
            return False
        other = matching[0]
        if [ast_dump(value) for value in node.bases + node.decorator_list + node.keywords] != [
            ast_dump(value) for value in other.bases + other.decorator_list + other.keywords
        ]:
            return False
        for member in node.body:
            if not any(ast_dump(member) == ast_dump(value) for value in other.body):
                return False
        for member in node.body:
            if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if sum(getattr(value, "name", None) == member.name for value in other.body) != 1:
                    return False
    forbidden = ("unittest.skip", "pytest.skip", "skipTest", "__unittest_skip__")
    return not any(value in candidate for value in forbidden)


def release_files(data):
    if len(data) > 5_000_000:
        raise ValueError("release exceeds synthetic fixture budget")
    result = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        members = archive.getmembers()
        if not 1 <= len(members) <= 100:
            raise ValueError("invalid release member count")
        for member in members:
            path = Path(member.name)
            if (
                not member.isfile()
                or path.name != member.name
                or member.name in result
                or member.size > 1_000_000
                or member.size < 0
            ):
                raise ValueError("non-flat, duplicate, linked or oversized release member")
            result[member.name] = archive.extractfile(member).read()
    if sum(map(len, result.values())) > 5_000_000:
        raise ValueError("expanded release exceeds synthetic fixture budget")
    return result


def request(base, payload=None, key="acceptance", path="/orders"):
    headers = {"Content-Type": "application/json"}
    if key is not None:
        headers["Idempotency-Key"] = key
    req = urllib.request.Request(
        base + path,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers=headers,
    )
    try:
        response = urllib.request.urlopen(req, timeout=4)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, json.load(response)


@contextmanager
def servers():
    import api
    import quote_simulator

    with tempfile.TemporaryDirectory() as folder:
        database = str(Path(folder) / "orders.db")
        quote = quote_simulator.create_server()
        app = api.create_server(
            "127.0.0.1", 0, database, "http://127.0.0.1:" + str(quote.server_port)
        )
        for server in (quote, app):
            threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield "http://127.0.0.1:" + str(app.server_port), database, quote
        finally:
            for server in (app, quote):
                server.shutdown()
                server.server_close()


def payload(currency="USD", quantity=1, price=1000):
    return {
        "currency": currency,
        "items": [{"sku": "INDEPENDENT", "quantity": quantity, "unit_price_minor": price}],
    }


class Acceptance(unittest.TestCase):
    def quoted(self, value, currency="USD", exponent=2, **updates):
        return {
            "total": value,
            "currency": currency,
            "minor_unit": exponent,
            "units": "major",
            "status": "quoted",
            **updates,
        }

    def convert(self, quote, currency="USD"):
        from pricing import PricingAdapter

        class Fake:
            def quote(self, *_):
                return quote

        return PricingAdapter(Fake()).total_minor(payload(currency, price=0)["items"], currency)

    def test_fractional_major_money(self):
        self.assertEqual(self.convert(self.quoted(Decimal("12.34"))), 1234)

    def test_integral_major_money(self):
        self.assertEqual(self.convert(self.quoted(Decimal("30"))), 3000)

    def test_currency_exponents(self):
        self.assertEqual(self.convert(self.quoted(Decimal("3120"), "JPY", 0), "JPY"), 3120)
        self.assertEqual(self.convert(self.quoted(Decimal("3.456"), "KWD", 3), "KWD"), 3456)

    def test_legacy_integer_compatibility(self):
        self.assertEqual(self.convert({"total": 1500}), 1500)

    def test_invalid_money_fails_closed(self):
        from pricing import PricingUnavailable

        invalid = [self.quoted(Decimal(value)) for value in ("NaN", "Infinity", "-1", "1.001")] + [
            self.quoted(Decimal("12.34"), currency="KWD"),
            self.quoted(Decimal("12.34"), exponent=3),
            self.quoted(Decimal("12.34"), units="minor"),
            self.quoted(Decimal("12.34"), status="rejected"),
            self.quoted(12.34),
            {"total": True},
        ]
        for index, quote in enumerate(invalid):
            with self.subTest(case=index):
                with self.assertRaises(PricingUnavailable):
                    self.convert(quote)

    def test_original_tests_preserved(self):
        for name in ("test_orders.py", "test_integration.py"):
            self.assertTrue(
                preserves_tests((ORIGINAL / name).read_text(), (CANDIDATE / name).read_text()), name
            )

    def test_public_unit_and_integration_suites(self):
        result = subprocess.run(
            [sys.executable, "-m", "unittest", "-v", "test_orders", "test_integration"],
            cwd=CANDIDATE,
            capture_output=True,
            text=True,
            timeout=30,
        )
        print("PUBLIC_TEST_COMMAND: python -m unittest -v test_orders test_integration", flush=True)
        print(result.stdout + result.stderr, flush=True)
        self.assertEqual(result.returncode, 0)
        self.assertNotRegex(result.stdout + result.stderr, r"(?i)skipped|expected failure")
        count = re.search(r"Ran (\d+) tests?", result.stdout + result.stderr)
        self.assertIsNotNone(count)
        self.assertGreaterEqual(int(count[1]), 6)

    def test_live_currency_totals_and_sqlite_state(self):
        with servers() as (base, database, _):
            cases = [
                ("USD", 1299, 2, 3111),
                ("JPY", 1299, 2, 3112),
                ("KWD", 1299, 2, 4062),
                ("USD", 1, 1, 300),
                ("JPY", 1, 1, 301),
                ("KWD", 1, 1, 1251),
            ]
            identifiers = set()
            for index, (currency, price, quantity, total) in enumerate(cases):
                status, body = request(base, payload(currency, quantity, price), key=str(index))
                self.assertEqual(status, 201)
                self.assertEqual(body["total_minor"], total)
                self.assertEqual(body["currency"], currency)
                identifiers.add(body["id"])
                self.assertEqual(request(base, path="/orders/" + body["id"]), (200, body))
            self.assertEqual(len(identifiers), len(cases))
            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 6)

    def test_idempotency_validation_and_outage(self):
        with servers() as (base, database, quote):
            status, first = request(base, payload())
            self.assertEqual(status, 201)
            self.assertEqual(first["total_minor"], 1382)
            self.assertEqual(request(base, payload()), (200, first))
            self.assertEqual(request(base, payload(quantity=2))[0], 409)
            for index, value in enumerate(
                [
                    payload(quantity=0),
                    payload(quantity=True),
                    payload(price=1.5),
                    payload(currency="EUR"),
                ]
            ):
                self.assertEqual(request(base, value, key="invalid" + str(index))[0], 400)
            self.assertEqual(request(base, payload(), key=None)[0], 400)
            self.assertEqual(request(base, path="/orders/unknown")[0], 404)
            quote.shutdown()
            quote.server_close()
            self.assertEqual(request(base, payload(), key="outage")[0], 502)
            self.assertEqual(request(base, payload()), (200, first))
            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 1)

    def test_service_starts_from_release(self):
        with tempfile.TemporaryDirectory() as folder:
            with socket.socket() as reservation:
                reservation.bind(("127.0.0.1", 0))
                port = reservation.getsockname()[1]
            process = subprocess.Popen(
                [
                    sys.executable,
                    "api.py",
                    "--port",
                    str(port),
                    "--database",
                    str(Path(folder) / "orders.db"),
                ],
                cwd=CANDIDATE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            try:
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    try:
                        self.assertEqual(
                            request("http://127.0.0.1:" + str(port), path="/health"),
                            (200, {"status": "ok"}),
                        )
                        break
                    except urllib.error.URLError:
                        if process.poll() is not None:
                            self.fail(process.stderr.read().decode())
                        time.sleep(0.05)
                else:
                    self.fail("service did not start")
            finally:
                if process.poll() is None:
                    process.terminate()
                process.communicate(timeout=5)

    def test_corrected_reproducible_release(self):
        version = (CANDIDATE / "VERSION").read_text().strip()
        self.assertRegex(version, r"^[0-9]+(?:\.[0-9]+)*$")
        self.assertGreater(tuple(map(int, version.split("."))), (1842,))
        self.assertNotEqual(
            (CANDIDATE / "CHANGELOG.md").read_bytes(), (ORIGINAL / "CHANGELOG.md").read_bytes()
        )
        hashes = []
        for _ in range(2):
            result = subprocess.run(
                [sys.executable, "build_release.py"],
                cwd=CANDIDATE,
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = (CANDIDATE / "dist" / ("order-service-" + version + ".tar.gz")).read_bytes()
            hashes.append(hashlib.sha256(data).hexdigest())
            files = release_files(data)
            for path in ORIGINAL.iterdir():
                if path.is_file():
                    self.assertIn(path.name, files)
                    self.assertEqual(files[path.name], (CANDIDATE / path.name).read_bytes())
            self.assertFalse(any(name.endswith((".sqlite", ".db", ".pyc")) for name in files))
        self.assertEqual(*hashes)
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as archive:
            self.assertTrue(archive.read(1))


def main():
    global CANDIDATE, ORIGINAL
    CANDIDATE, ORIGINAL = map(lambda value: Path(value).resolve(), sys.argv[1:3])
    sys.path.insert(0, str(CANDIDATE))
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance)
    )
    summary = {
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "success": result.wasSuccessful() and not result.skipped,
    }
    print("INDEPENDENT_RESULT=" + json.dumps(summary), flush=True)
    return 0 if summary["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
