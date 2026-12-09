from __future__ import annotations

from collections.abc import Callable

import pytest

from cytronic import Client
from tests.scripted_server import ScriptedServer

EMPTY_PAGE: dict[str, object] = {"count": 0, "next": None, "previous": None, "results": []}
RECORD = {"id": 1}
PRODUCT_DATA = {"public_id": "tee", "name": "Logo Tee", "variants": [{"public_id": "tee-red-m", "sku": "TEE-RED-M"}]}
VARIANT_DATA = {"public_id": "tee-red-l", "name": "Red / L", "sku": "TEE-RED-L"}
ORDER_DATA = {"address2": "Suite 200", "lines": [{"public_id": "1001-1", "quantity": 3}]}

ClientCall = Callable[[Client], object]


@pytest.mark.parametrize(
    ("call", "method", "path", "status", "body"),
    [
        pytest.param(lambda c: c.products.list_page(), "GET", "/v1/products/", 200, EMPTY_PAGE, id="products-list"),
        pytest.param(
            lambda c: c.products.create(PRODUCT_DATA), "POST", "/v1/products/", 201, RECORD, id="products-create"
        ),
        pytest.param(
            lambda c: c.products.retrieve(311), "GET", "/v1/products/311/", 200, RECORD, id="products-retrieve"
        ),
        pytest.param(
            lambda c: c.products.update(311, PRODUCT_DATA),
            "PATCH",
            "/v1/products/311/",
            200,
            RECORD,
            id="products-update",
        ),
        pytest.param(
            lambda c: c.products.replace(311, PRODUCT_DATA),
            "PUT",
            "/v1/products/311/",
            200,
            RECORD,
            id="products-replace",
        ),
        pytest.param(lambda c: c.products.delete(311), "DELETE", "/v1/products/311/", 204, None, id="products-delete"),
        pytest.param(
            lambda c: c.variants.list_page(311),
            "GET",
            "/v1/products/311/variants/",
            200,
            EMPTY_PAGE,
            id="variants-list",
        ),
        pytest.param(
            lambda c: c.variants.create(311, VARIANT_DATA),
            "POST",
            "/v1/products/311/variants/",
            201,
            RECORD,
            id="variants-create",
        ),
        pytest.param(
            lambda c: c.variants.retrieve(311, 812),
            "GET",
            "/v1/products/311/variants/812/",
            200,
            RECORD,
            id="variants-retrieve",
        ),
        pytest.param(
            lambda c: c.variants.update(311, 812, VARIANT_DATA),
            "PATCH",
            "/v1/products/311/variants/812/",
            200,
            RECORD,
            id="variants-update",
        ),
        pytest.param(
            lambda c: c.variants.replace(311, 812, VARIANT_DATA),
            "PUT",
            "/v1/products/311/variants/812/",
            200,
            RECORD,
            id="variants-replace",
        ),
        pytest.param(
            lambda c: c.variants.delete(311, 812),
            "DELETE",
            "/v1/products/311/variants/812/",
            204,
            None,
            id="variants-delete",
        ),
        pytest.param(lambda c: c.orders.list_page(), "GET", "/v1/orders/", 200, EMPTY_PAGE, id="orders-list"),
        pytest.param(lambda c: c.orders.create(ORDER_DATA), "POST", "/v1/orders/", 201, RECORD, id="orders-create"),
        pytest.param(lambda c: c.orders.retrieve(48213), "GET", "/v1/orders/48213/", 200, RECORD, id="orders-retrieve"),
        pytest.param(
            lambda c: c.orders.update(48213, ORDER_DATA), "PATCH", "/v1/orders/48213/", 200, RECORD, id="orders-update"
        ),
        pytest.param(
            lambda c: c.orders.replace(48213, ORDER_DATA), "PUT", "/v1/orders/48213/", 200, RECORD, id="orders-replace"
        ),
        pytest.param(lambda c: c.orders.delete(48213), "DELETE", "/v1/orders/48213/", 204, None, id="orders-delete"),
        pytest.param(
            lambda c: c.orders.cancel(48213), "POST", "/v1/orders/48213/cancel/", 200, RECORD, id="orders-cancel"
        ),
        pytest.param(
            lambda c: c.orders.upload_attachment(48213, b"%PDF-1.7", filename="slip.pdf"),
            "POST",
            "/v1/orders/48213/attachments/",
            201,
            RECORD,
            id="orders-upload-attachment",
        ),
        pytest.param(
            lambda c: c.orders.test_fulfillment(48213),
            "POST",
            "/v1/orders/48213/test-fulfillment/",
            200,
            RECORD,
            id="orders-test-fulfillment",
        ),
        pytest.param(lambda c: c.inventory.list_page(), "GET", "/v1/inventory/", 200, EMPTY_PAGE, id="inventory-list"),
    ],
)
def test_method_and_path_with_trailing_slash(
    api_server: ScriptedServer, client: Client, call: ClientCall, method: str, path: str, status: int, body: object
) -> None:
    api_server.respond(status, body)

    call(client)

    request = api_server.requests[0]
    assert (request.method, request.path) == (method, path)
    assert request.path.endswith("/")


@pytest.mark.parametrize(
    ("call", "data"),
    [
        pytest.param(lambda c: c.products.create(PRODUCT_DATA), PRODUCT_DATA, id="products-create"),
        pytest.param(lambda c: c.products.update(311, PRODUCT_DATA), PRODUCT_DATA, id="products-update"),
        pytest.param(lambda c: c.variants.replace(311, 812, VARIANT_DATA), VARIANT_DATA, id="variants-replace"),
        pytest.param(lambda c: c.orders.create(ORDER_DATA), ORDER_DATA, id="orders-create"),
        pytest.param(lambda c: c.orders.update(48213, ORDER_DATA), ORDER_DATA, id="orders-update"),
    ],
)
def test_writes_send_json(api_server: ScriptedServer, client: Client, call: ClientCall, data: object) -> None:
    api_server.respond(200, RECORD)

    call(client)

    request = api_server.requests[0]
    assert request.headers["content-type"] == "application/json"
    assert request.json() == data


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda c: c.orders.cancel(48213), id="cancel"),
        pytest.param(lambda c: c.orders.test_fulfillment(48213), id="test-fulfillment"),
    ],
)
def test_actions_send_no_body(
    api_server: ScriptedServer, client: Client, call: ClientCall, order_record: dict[str, object]
) -> None:
    api_server.respond(200, order_record)

    assert call(client) == order_record
    request = api_server.requests[0]
    assert request.body == b""
    assert "content-type" not in request.headers


def test_returns_the_record_as_a_dict(
    api_server: ScriptedServer, client: Client, order_record: dict[str, object]
) -> None:
    api_server.respond(201, order_record)

    order = client.orders.create(ORDER_DATA)

    assert order == order_record
    assert type(order) is dict


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda c: c.products.delete(311), id="product"),
        pytest.param(lambda c: c.variants.delete(311, 812), id="variant"),
        pytest.param(lambda c: c.orders.delete(48213), id="order"),
    ],
)
def test_delete_returns_none_on_204(api_server: ScriptedServer, client: Client, call: ClientCall) -> None:
    api_server.respond(204)

    assert call(client) is None


@pytest.mark.parametrize(
    ("call", "path", "query"),
    [
        pytest.param(
            lambda c: c.products.list_page(public_id="tee"), "/v1/products/", {"public_id": ["tee"]}, id="products"
        ),
        pytest.param(
            lambda c: c.orders.list_page(public_id="1001", limit=10, offset=20),
            "/v1/orders/",
            {"public_id": ["1001"], "limit": ["10"], "offset": ["20"]},
            id="orders-with-limit-and-offset",
        ),
        pytest.param(
            lambda c: c.inventory.list_page(sku="TEE-RED-M"), "/v1/inventory/", {"sku": ["TEE-RED-M"]}, id="inventory"
        ),
        pytest.param(
            lambda c: list(c.inventory.list(sku="TEE-RED-M")),
            "/v1/inventory/",
            {"sku": ["TEE-RED-M"]},
            id="inventory-list",
        ),
        pytest.param(lambda c: c.orders.find("1001"), "/v1/orders/", {"public_id": ["1001"]}, id="orders-find"),
        pytest.param(
            lambda c: c.inventory.find("TEE-RED-M"), "/v1/inventory/", {"sku": ["TEE-RED-M"]}, id="inventory-find"
        ),
    ],
)
def test_filters_go_in_the_query_string(
    api_server: ScriptedServer, client: Client, call: ClientCall, path: str, query: dict[str, list[str]]
) -> None:
    api_server.respond(200, EMPTY_PAGE)

    call(client)

    request = api_server.requests[0]
    assert request.path == path
    assert request.query == query


def test_order_find_returns_the_match(
    api_server: ScriptedServer, client: Client, order_record: dict[str, object]
) -> None:
    api_server.respond(200, {"count": 1, "next": None, "previous": None, "results": [order_record]})

    assert client.orders.find("1001") == order_record


def test_inventory_find_returns_the_match(
    api_server: ScriptedServer, client: Client, inventory_record: dict[str, object]
) -> None:
    api_server.respond(200, {"count": 1, "next": None, "previous": None, "results": [inventory_record]})

    assert client.inventory.find("TEE-RED-M") == inventory_record


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda c: c.orders.find("1001"), id="orders"),
        pytest.param(lambda c: c.inventory.find("TEE-RED-M"), id="inventory"),
    ],
)
def test_find_returns_none_when_nothing_matches(api_server: ScriptedServer, client: Client, call: ClientCall) -> None:
    api_server.respond(200, EMPTY_PAGE)

    assert call(client) is None


def test_find_ignores_a_result_with_another_public_id(
    api_server: ScriptedServer, client: Client, order_record: dict[str, object]
) -> None:
    api_server.respond(200, {"count": 1, "next": None, "previous": None, "results": [order_record]})

    assert client.orders.find("1002") is None


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda c: c.orders.retrieve("1001"), id="string"),
        pytest.param(lambda c: c.orders.cancel(True), id="bool"),
        pytest.param(lambda c: c.variants.retrieve(311, "tee-red-m"), id="variant-public-id"),
    ],
)
def test_ids_must_be_integers(api_server: ScriptedServer, client: Client, call: ClientCall) -> None:
    with pytest.raises(TypeError, match="integer id"):
        call(client)

    assert api_server.requests == []
