# cytronic-python

Python client for the Cytronic API v1. It creates products and orders, sends orders to a Cytronic warehouse, reads inventory and tracking, and verifies webhooks.

- API reference: https://docs.cytronic.ai
- JavaScript client with the same surface: https://github.com/cytronic-ai/cytronic-node

Python 3.9 or later. One dependency: `requests`.

## Install

```bash
pip install git+https://github.com/cytronic-ai/cytronic-python@v0.1.0
```

Every version is on the [releases page](https://github.com/cytronic-ai/cytronic-python/releases). Leave off `@v0.1.0` for the newest code.

## Quickstart

Start in the development environment. Orders there run through a test warehouse and nothing ships.

```bash
export CYTRONIC_TOKEN='<your-api-token>'
```

```python
import cytronic

# Reads the token from CYTRONIC_TOKEN.
client = cytronic.Client(environment="development")

# 1. Create a product. Order lines point at variants, so products come first.
client.products.create(
    {
        "public_id": "tee",
        "name": "Logo Tee",
        "variants": [{"public_id": "tee-red-m", "name": "Red / M", "sku": "TEE-RED-M"}],
    }
)

# 2. Create an order. Replace 7 with your test warehouse id. Keep the returned id.
order = client.orders.create(
    {
        "public_id": "1001",
        "warehouse": 7,
        "first_name": "Jane",
        "last_name": "Doe",
        "address1": "1915 Mark Pl",
        "city": "Concord",
        "province_code": "CA",
        "postal_code": "94520",
        "country_code": "US",
        "lines": [{"public_id": "1001-1", "variant": "tee-red-m", "quantity": 2, "price": "19.99", "currency": "USD"}],
    }
)
print(order["id"], order["state"])

# 3. Check on it. state "complete" means accepted, not shipped.
# The order has shipped once one of its fulfillments has completed_at set.
order = client.orders.retrieve(order["id"])
shipped = [f for f in order["fulfillments"] if f["completed_at"]]
print(order["state"], [s["tracking_number"] for f in shipped for s in f["shipments"]])
```

More in [examples/](examples).

## Client

```python
cytronic.Client(token=None, *, environment="production", base_url=None, timeout=30.0, max_retries=2)
```

| Argument | Default | Notes |
| --- | --- | --- |
| `token` | `CYTRONIC_TOKEN` env var | Your store's API token. Production and development each have their own. Raises `CytronicError` if neither is set. |
| `environment` | `"production"` | `"production"` is `https://api.cytronic.ai/v1/`, `"development"` is `https://api.cytronic.dev/v1/`. |
| `base_url` | None | Overrides `environment`. |
| `timeout` | `30.0` | Seconds for the connection and for each read. |
| `max_retries` | `2` | Retries for a GET. See Errors. |

Keep the token server-side. It can create and cancel orders. `repr(client)` leaves it out.

Records come back as plain dicts. `cytronic.types` has a TypedDict for each one (`Order`, `OrderLine`, `Fulfillment`, `Shipment`, `Product`, `Variant`, `InventoryItem`, `Attachment`, and the page types) for editors and type checkers. The API adds fields within v1, so ignore keys you do not use.

## Calls

| Call | Request |
| --- | --- |
| `client.products.list(**filters)` | `GET /v1/products/`, every page |
| `client.products.list_page(limit=None, offset=None, **filters)` | `GET /v1/products/`, one page |
| `client.products.create(data)` | `POST /v1/products/` |
| `client.products.retrieve(product_id)` | `GET /v1/products/{id}/` |
| `client.products.update(product_id, data)` | `PATCH /v1/products/{id}/` |
| `client.products.replace(product_id, data)` | `PUT /v1/products/{id}/` |
| `client.products.delete(product_id)` | `DELETE /v1/products/{id}/` |
| `client.variants.list(product_id, **filters)`, `list_page(product_id, ...)` | `GET /v1/products/{product_id}/variants/` |
| `client.variants.create(product_id, data)` | `POST /v1/products/{product_id}/variants/` |
| `client.variants.retrieve(product_id, variant_id)`, `update`, `replace`, `delete` | `/v1/products/{product_id}/variants/{id}/` |
| `client.orders.list(**filters)`, `list_page(...)` | `GET /v1/orders/` |
| `client.orders.find(public_id)` | `GET /v1/orders/?public_id=...`, the order or None |
| `client.orders.create(data)` | `POST /v1/orders/` |
| `client.orders.retrieve(order_id)`, `update`, `replace`, `delete` | `/v1/orders/{id}/` |
| `client.orders.cancel(order_id)` | `POST /v1/orders/{id}/cancel/` |
| `client.orders.upload_attachment(order_id, file, filename=None)` | `POST /v1/orders/{id}/attachments/` |
| `client.orders.test_fulfillment(order_id)` | `POST /v1/orders/{id}/test-fulfillment/`, development only |
| `client.inventory.list(**filters)`, `list_page(...)` | `GET /v1/inventory/` |
| `client.inventory.find(sku)` | `GET /v1/inventory/?sku=...`, the row or None |

`update` is a PATCH: it changes only the fields it names, and updates or adds the lines or variants it names by `public_id`. `replace` is a PUT: fields it leaves out go blank, and lines or variants it leaves out are removed. `delete` returns None.

Ids: methods take Cytronic's integer `id`. Your own `public_id` is for `find` and the `public_id` filter. Passing a string as an id raises `TypeError`, so a `public_id` is never sent as an `id` by mistake.

## Pagination

`list()` returns an iterator over every record. It fetches pages of 100 as you go, following each page's `next` URL.

```python
for order in client.orders.list():
    print(order["id"], order["status"])
```

`list_page()` returns one page as `{count, next, previous, results}`.

```python
page = client.orders.list_page(limit=50, offset=100)
print(page["count"], len(page["results"]))
```

| List | Filters |
| --- | --- |
| products | `public_id` |
| orders | `public_id` |
| inventory | `sku` |

The client sends the token only to the base URL's scheme, host and port. A `next` URL anywhere else raises `CytronicError`. Redirects are not followed.

## Errors

Every exception derives from `cytronic.CytronicError`.

| Exception | When |
| --- | --- |
| `BadRequestError` | 400. A field is invalid, or the action is refused in the record's current state. |
| `AuthenticationError` | 401. Token missing, unknown or rotated, or sent to the other environment. |
| `PermissionDeniedError` | 403. The token does not belong to an API store. |
| `NotFoundError` | 404. Not found, or not in your store or environment. |
| `UnsupportedMediaTypeError` | 415. Wrong `Content-Type`. |
| `ServerError` | 5xx. |
| `APIError` | Base of the above, and raised as-is for any other status. |
| `APIConnectionError` | No response: connection refused or dropped, DNS failure, timeout. |
| `WebhookSignatureError` | A webhook signature is missing or wrong. |

`APIError` has `status`, `body` (the parsed JSON) and `message`. The message is the API's `detail`, or its first field error as `field: message`. `BadRequestError.errors` is the 400 body as a dict.

```python
try:
    client.orders.cancel(order_id)
except cytronic.BadRequestError as error:
    # Picking has started on this order, so it can't be cancelled.
    print(error.message)
```

```python
try:
    client.orders.create(data)
except cytronic.BadRequestError as error:
    # {"lines": ["Line public_ids must be unique."]}
    print(error.errors)
```

Retries: a GET is retried up to `max_retries` times, 0.5s then 1s apart, when it fails to connect, times out, or gets a 429, 502, 503 or 504. POST, PUT, PATCH and DELETE are never retried: a write that timed out may have gone through. If an order create fails without a response, look it up with `client.orders.find(public_id)` before sending it again.

## Attachments

Upload the order's packing slip. PDF is expected; the limit is 40 MB. The file goes in a multipart `file` field.

```python
attachment = client.orders.upload_attachment(order["id"], "note-1001.pdf")
print(attachment["id"], attachment["filename"], attachment["size"])
```

`file` is a path, bytes, or a file opened in binary mode. Bytes need a `filename`:

```python
client.orders.upload_attachment(order["id"], pdf_bytes, filename="note-1001.pdf")
```

Cytronic renames the file and keeps its extension.

## Webhooks

Cytronic POSTs a `fulfillment.completed` event to your HTTPS endpoint when a fulfillment is packed and labelled. The body carries the whole order, tracking included.cytronic.ai for its status.

Verify the signature on the raw request bytes, before parsing. Re-encoded JSON does not match.

```python
import os

from flask import Flask, request

import cytronic

app = Flask(__name__)
SIGNING_SECRET = os.environ["CYTRONIC_WEBHOOK_SECRET"]


@app.post("/cytronic/webhooks")
def cytronic_webhook():
    try:
        event = cytronic.webhooks.construct_event(
            request.get_data(),
            request.headers.get(cytronic.webhooks.SIGNATURE_HEADER),
            SIGNING_SECRET,
        )
    except cytronic.WebhookSignatureError:
        return "", 401

    # Delivery is at least once: skip a delivery id you already processed.
    delivery_id = request.headers.get(cytronic.webhooks.DELIVERY_ID_HEADER)
    order = event["order"]
    ...
    return "", 204
```

`cytronic.webhooks.verify_signature(raw_body, signature, secret)` returns a bool instead of raising. It returns False when the signature is missing.

- Answer with a 2xx within 30 seconds. Do slow work after responding.
- A redirect counts as a failure. Register the final URL.
- Failed deliveries are retried 3 times, 1, 2 and 4 seconds apart, then held until Cytronic resends them.
- Development and production have separate endpoints and secrets.

## Testing in development

Build against the development environment with your development token. Orders there run the real pipeline into a test warehouse, and nothing ships.

1. Create your products.
2. Create an order that names the test warehouse. Read it back until `state` is `"complete"`.
3. Edit it, upload an attachment, and cancel a second order.
4. Fire the webhook: `client.orders.test_fulfillment(order_id)` completes the order with fake tracking, sends the real `fulfillment.completed` event to your development endpoint, and returns the order.
5. Go live after one real order ships from the production warehouse.

`test_fulfillment` raises `NotFoundError` in production.

## Development

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
```

The tests run against a local HTTP server and never call the Cytronic API.

## Security

Report security issues privately through the repository's Security tab, not in a public issue. See [SECURITY.md](SECURITY.md).

## License

MIT. See [LICENSE](LICENSE).
