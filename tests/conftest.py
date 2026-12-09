"""Fixtures: the scripted server, a client pointed at it, and sample records shaped like the API's."""

from __future__ import annotations

import threading
from collections.abc import Iterator

import pytest

from cytronic import Client
from tests.scripted_server import TEST_TOKEN, ScriptedServer


@pytest.fixture
def api_server() -> Iterator[ScriptedServer]:
    server = ScriptedServer()
    # A short poll interval lets shutdown() return quickly at teardown.
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()
    thread.join()


@pytest.fixture
def client(api_server: ScriptedServer) -> Client:
    return Client(TEST_TOKEN, base_url=api_server.base_url)


@pytest.fixture
def order_record() -> dict[str, object]:
    return {
        "id": 48213,
        "public_id": "1001",
        "status": "open",
        "state": "complete",
        "email": "jane@example.com",
        "phone": "+1 925 555 0100",
        "first_name": "Jane",
        "last_name": "Doe",
        "company": "",
        "address1": "1915 Mark Pl",
        "address2": "",
        "city": "Concord",
        "province_code": "CA",
        "postal_code": "94520",
        "country_code": "US",
        "shipping_method": "Standard",
        "warehouse": 7,
        "created_at": "2026-12-08T10:22:42.123456-08:00",
        "updated_at": "2026-12-08T10:22:42.123456-08:00",
        "lines": [
            {
                "id": 90311,
                "public_id": "1001-1",
                "variant": "tee-red-m",
                "sku": "TEE-RED-M",
                "quantity": 2,
                "price": "19.99",
                "currency": "USD",
            }
        ],
        "fulfillments": [],
        "attachments": [],
    }


@pytest.fixture
def product_record() -> dict[str, object]:
    return {
        "id": 311,
        "public_id": "tee",
        "name": "Logo Tee",
        "variants": [{"id": 812, "public_id": "tee-red-m", "name": "Red / M", "sku": "TEE-RED-M", "barcode": ""}],
    }


@pytest.fixture
def inventory_record() -> dict[str, object]:
    return {
        "id": 3120,
        "sku": "TEE-RED-M",
        "barcode": "012345678905",
        "image_url": "",
        "length": "10.00",
        "width": "8.00",
        "height": "1.00",
        "dimensional_units": "in",
        "weight": "6.000",
        "weight_units": "oz",
        "hs_tariff_number": "610910",
        "origin_country": "US",
        "product_name": "Logo Tee",
        "variant_name": "Red / M",
        "on_hand": 140,
        "allocated": 12,
        "reserved": 0,
        "available": 128,
        "presale": 0,
        "pending_inbound_qty": 200,
    }
