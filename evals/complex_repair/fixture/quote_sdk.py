import json
import urllib.error
import urllib.request
from decimal import Decimal

__version__ = "2.0.0"


class QuoteError(Exception):
    pass


class QuoteClient:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")

    def quote(self, items, currency):
        request = urllib.request.Request(
            self.base_url + "/v2/quote",
            data=json.dumps({"items": items, "currency": currency}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=2) as response:
                body = json.load(response)
            return {**body, "total": Decimal(body["total"])}
        except (urllib.error.URLError, ValueError, KeyError) as error:
            raise QuoteError("quote transport or payload failed") from error
