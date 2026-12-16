from quote_sdk import QuoteError


class PricingUnavailable(Exception):
    pass


class PricingAdapter:
    def __init__(self, client):
        self.client = client

    def total_minor(self, items, currency):
        try:
            quote = self.client.quote(items, currency)
            total = int(quote["total"])
        except (QuoteError, ValueError, KeyError, TypeError) as error:
            raise PricingUnavailable("quote unavailable") from error
        subtotal = sum(item["quantity"] * item["unit_price_minor"] for item in items)
        if total < subtotal:
            raise PricingUnavailable("quote total below merchandise subtotal")
        return total
