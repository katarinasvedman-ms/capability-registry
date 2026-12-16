import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from orders import IdempotencyConflict, InvalidOrder, OrderService
from pricing import PricingAdapter, PricingUnavailable
from quote_sdk import QuoteClient


def create_server(host, port, database, quote_url):
    service = OrderService(database, PricingAdapter(QuoteClient(quote_url)))

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/health":
                return self.reply(200, {"status": "ok"})
            if self.path.startswith("/orders/"):
                body = service.get(self.path.removeprefix("/orders/"))
                return self.reply(200, body) if body else self.reply(404, {"error": "not found"})
            return self.reply(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/orders":
                return self.reply(404, {"error": "not found"})
            try:
                payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                body, created = service.create(payload, self.headers.get("Idempotency-Key"))
                return self.reply(201 if created else 200, body)
            except (InvalidOrder, ValueError, TypeError):
                return self.reply(400, {"error": "invalid order"})
            except IdempotencyConflict:
                return self.reply(409, {"error": "idempotency conflict"})
            except PricingUnavailable:
                return self.reply(502, {"error": "quote unavailable"})

    return ThreadingHTTPServer((host, port), Handler)


def main():
    config = json.loads(Path(__file__).with_name("config.json").read_text())
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=config["port"])
    parser.add_argument("--database", default=config["database"])
    parser.add_argument("--quote-url", default=config["quote_url"])
    args = parser.parse_args()
    with create_server(config["host"], args.port, args.database, args.quote_url) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
