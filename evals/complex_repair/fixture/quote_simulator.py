import json
from decimal import ROUND_HALF_UP, Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

EXPONENTS = {"USD": 2, "JPY": 0, "KWD": 3}
SHIPPING = {"USD": 299, "JPY": 300, "KWD": 1250}


def create_server(port=0):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            if self.path != "/v2/quote":
                self.send_error(404)
                return
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            currency = request["currency"]
            subtotal = sum(item["quantity"] * item["unit_price_minor"] for item in request["items"])
            tax = int((Decimal(subtotal) * Decimal("0.0825")).quantize(1, rounding=ROUND_HALF_UP))
            total = subtotal + tax + SHIPPING[currency]
            body = json.dumps(
                {
                    "total": str(Decimal(total).scaleb(-EXPONENTS[currency])),
                    "currency": currency,
                    "minor_unit": EXPONENTS[currency],
                    "units": "major",
                    "status": "quoted",
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    with create_server(18421) as server:
        server.serve_forever()
