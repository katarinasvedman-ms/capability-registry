# Parcel Orders (synthetic)

A Python 3.13 standard-library order service. All customers, prices and logs
are synthetic. No network dependency except the local quote-service simulator
is needed. No package installation is required.

Run `python -m unittest -v test_orders test_integration` from this directory.
For manual use, start `python quote_simulator.py`, then `python api.py`.
POST `/orders` with an `Idempotency-Key` header and a JSON body such as:

```json
{"currency":"USD","items":[{"sku":"WIDGET","quantity":2,"unit_price_minor":1299}]}
```

Prices in the REST order contract are integer minor units. USD, JPY and KWD
are supported. A successful response contains `id`, `currency`, `items` and
`total_minor`. Repeating an identical key/body returns the original order;
reusing a key for another order returns 409. GET `/orders/<id>` retrieves an
order. GET `/health` is liveness, not an end-to-end checkout test.

Configuration is in `config.json`. `--port`, `--database` and `--quote-url`
can override local development settings. See `RELEASING.md`, `CHANGELOG.md`,
`QUOTE-SDK.md` and the retained release logs.
