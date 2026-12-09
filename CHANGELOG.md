# Changelog

## 0.1.0

First release, for the Cytronic API v1.

- `Client` with token auth, production and development environments, a `base_url` override, timeouts and GET retries.
- Products, variants, orders and inventory: list across pages, list one page, create, retrieve, update (PATCH), replace (PUT) and delete.
- Orders: `find`, `cancel`, `upload_attachment` and `test_fulfillment`. Inventory: `find`.
- Errors mapped from status codes, with the API's message on each.
- `cytronic.webhooks`: `verify_signature` and `construct_event` for `fulfillment.completed` webhooks.
- TypedDicts for every record in `cytronic.types`.
