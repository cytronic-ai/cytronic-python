from __future__ import annotations

import pytest

from cytronic import Client, CytronicError
from tests.scripted_server import ScriptedServer


def test_list_follows_next_across_pages(api_server: ScriptedServer, client: Client) -> None:
    api_server.respond(
        200,
        {
            "count": 3,
            "next": f"{api_server.base_url}orders/?limit=2&offset=2",
            "previous": None,
            "results": [{"id": 1}, {"id": 2}],
        },
    )
    api_server.respond(
        200,
        {
            "count": 3,
            "next": None,
            "previous": f"{api_server.base_url}orders/?limit=2",
            "results": [{"id": 3}],
        },
    )

    ids = [order["id"] for order in client.orders.list()]

    assert ids == [1, 2, 3]
    assert [(request.path, request.query) for request in api_server.requests] == [
        ("/v1/orders/", {}),
        ("/v1/orders/", {"limit": ["2"], "offset": ["2"]}),
    ]


def test_list_sends_filters_on_the_first_page(api_server: ScriptedServer, client: Client) -> None:
    api_server.respond(
        200,
        {
            "count": 2,
            "next": f"{api_server.base_url}products/?limit=1&offset=1&public_id=tee",
            "previous": None,
            "results": [{"id": 1}],
        },
    )
    api_server.respond(200, {"count": 2, "next": None, "previous": None, "results": [{"id": 2}]})

    products = list(client.products.list(public_id="tee"))

    assert len(products) == 2
    assert api_server.requests[0].query == {"public_id": ["tee"]}
    assert api_server.requests[1].query == {"limit": ["1"], "offset": ["1"], "public_id": ["tee"]}


def test_list_requests_nothing_until_iterated(api_server: ScriptedServer, client: Client) -> None:
    orders = client.orders.list()

    assert api_server.requests == []
    api_server.respond(200, {"count": 0, "next": None, "previous": None, "results": []})
    assert list(orders) == []


def test_list_page_returns_the_page(api_server: ScriptedServer, client: Client) -> None:
    page_body = {
        "count": 312,
        "next": f"{api_server.base_url}orders/?limit=100&offset=100",
        "previous": None,
        "results": [{"id": 1}],
    }
    api_server.respond(200, page_body)

    assert client.orders.list_page() == page_body


@pytest.mark.parametrize(
    "next_url",
    [
        pytest.param("https://attacker.example/v1/orders/?offset=100", id="other-host"),
        pytest.param("https://127.0.0.1:{port}/v1/orders/?offset=100", id="other-scheme"),
        pytest.param("http://127.0.0.1:{other_port}/v1/orders/?offset=100", id="other-port"),
        pytest.param("http://127.0.0.1:{port}@attacker.example/v1/orders/?offset=100", id="userinfo"),
        pytest.param("http://attacker.example\\@127.0.0.1:{port}/v1/orders/?offset=100", id="backslash"),
    ],
)
def test_refuses_a_next_url_on_another_origin(api_server: ScriptedServer, client: Client, next_url: str) -> None:
    port = api_server.server_port
    foreign_next = next_url.format(port=port, other_port=port + 1)
    api_server.respond(200, {"count": 2, "next": foreign_next, "previous": None, "results": [{"id": 1}]})

    orders = client.orders.list()

    assert next(orders)["id"] == 1
    with pytest.raises(CytronicError, match="Refusing to send the API token"):
        next(orders)
    assert len(api_server.requests) == 1
