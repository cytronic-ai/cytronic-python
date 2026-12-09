"""Receive fulfillment.completed webhooks with the standard library's WSGI server.

For local testing only: production needs an HTTPS endpoint behind a real web server.

Run:
    export CYTRONIC_WEBHOOK_SECRET='<your-webhook-signing-secret>'
    python examples/webhook_receiver.py

Listens on 127.0.0.1:8000, or the port in PORT.
"""

from __future__ import annotations

import os
from typing import BinaryIO, Callable, cast
from wsgiref.simple_server import make_server

import cytronic

SIGNING_SECRET = os.environ["CYTRONIC_WEBHOOK_SECRET"]
# Delivery is at least once. Keep processed ids in your database; a set lasts only as long as the process.
processed_delivery_ids: set[str] = set()

StartResponse = Callable[[str, list[tuple[str, str]]], object]


def header(environ: dict[str, object], name: str) -> str | None:
    """A request header from the WSGI environ, which names it HTTP_<NAME> with dashes as underscores."""
    value = environ.get("HTTP_" + name.upper().replace("-", "_"))
    return value if isinstance(value, str) else None


def app(environ: dict[str, object], start_response: StartResponse) -> list[bytes]:
    if environ["REQUEST_METHOD"] != "POST":
        start_response("405 Method Not Allowed", [])
        return [b""]
    length = int(str(environ.get("CONTENT_LENGTH") or 0))
    raw_body = cast(BinaryIO, environ["wsgi.input"]).read(length)

    try:
        event = cytronic.webhooks.construct_event(
            raw_body, header(environ, cytronic.webhooks.SIGNATURE_HEADER), SIGNING_SECRET
        )
    except cytronic.WebhookSignatureError:
        start_response("401 Unauthorized", [])
        return [b""]

    delivery_id = header(environ, cytronic.webhooks.DELIVERY_ID_HEADER) or ""
    if delivery_id not in processed_delivery_ids:
        processed_delivery_ids.add(delivery_id)
        order = event["order"]
        for fulfillment in order["fulfillments"]:
            for shipment in fulfillment["shipments"]:
                print(event["event"], order["id"], order["public_id"], shipment["tracking_number"])

    # Answer with a 2xx within 30 seconds. Do slow work after responding.
    start_response("204 No Content", [])
    return [b""]


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    with make_server("127.0.0.1", port, app) as server:
        print(f"Listening on http://127.0.0.1:{port}/")
        server.serve_forever()
