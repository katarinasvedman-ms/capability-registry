# Synthetic Quote SDK 2.0.0

`QuoteClient.quote(items, currency)` calls POST `/v2/quote`. The SDK returns:

- `total`: `decimal.Decimal` in **major** currency units, losslessly parsed.
- `currency`: the requested ISO currency.
- `minor_unit`: currency exponent, 2 for USD, 0 for JPY, 3 for KWD.
- `units`: `"major"`.
- `status`: `"quoted"` on success.

SDK 1.8 returned `{"total": <integer minor units>}`. Legacy integer replies
remain in offline integrator doubles; they do not have `units` metadata.
The order REST contract has not changed. The integration owns conversion and
must reject inconsistent currency/exponent, nonfinite or negative totals,
and fractions smaller than one minor unit. Do not silently round such data.
Transport failures surface as `QuoteError`.

The simulator charges tax at 825 basis points, rounded half up once on the
merchandise subtotal. Shipping is 299 USD minor units, 300 JPY minor units,
or 1250 KWD minor units. There are no real payment or enterprise integrations.
