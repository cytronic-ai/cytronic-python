from __future__ import annotations

from collections.abc import Callable

import pytest

from cytronic import APIConnectionError, Client, ServerError
from tests.scripted_server import TEST_TOKEN, ScriptedServer

ClientCall = Callable[[Client], object]


@pytest.mark.parametrize("status", [429, 502, 503, 504], ids=lambda status: str(status))
def test_get_is_retried_on_retryable_status(
    api_server: ScriptedServer, order_record: dict[str, object], status: int
) -> None:
    client = Client(TEST_TOKEN, base_url=api_server.base_url, max_retries=1)
    api_server.respond(status, {"detail": "Try again."})
    api_server.respond(200, order_record)

    assert client.orders.retrieve(48213) == order_record
    assert [request.method for request in api_server.requests] == ["GET", "GET"]


def test_get_is_retried_on_a_dropped_connection(
    api_server: ScriptedServer, client: Client, order_record: dict[str, object]
) -> None:
    api_server.respond(drop_connection=True)
    api_server.respond(200, order_record)

    assert client.orders.retrieve(48213) == order_record
    assert len(api_server.requests) == 2


def test_get_gives_up_after_max_retries(api_server: ScriptedServer, client: Client) -> None:
    for _ in range(3):
        api_server.respond(503, {"detail": "Service unavailable."})

    with pytest.raises(ServerError, match="Service unavailable."):
        client.orders.retrieve(48213)

    assert len(api_server.requests) == 3


def test_get_is_not_retried_on_500(api_server: ScriptedServer, client: Client) -> None:
    api_server.respond(500, {"detail": "Internal server error"})

    with pytest.raises(ServerError):
        client.orders.retrieve(48213)

    assert len(api_server.requests) == 1


def test_max_retries_zero_sends_once(api_server: ScriptedServer) -> None:
    client = Client(TEST_TOKEN, base_url=api_server.base_url, max_retries=0)
    api_server.respond(503, {"detail": "Service unavailable."})

    with pytest.raises(ServerError):
        client.orders.retrieve(48213)

    assert len(api_server.requests) == 1


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda c: c.orders.create({"public_id": "1001"}), id="POST-create"),
        pytest.param(lambda c: c.orders.cancel(48213), id="POST-cancel"),
        pytest.param(lambda c: c.orders.update(48213, {"address2": "Suite 200"}), id="PATCH"),
        pytest.param(lambda c: c.orders.replace(48213, {"public_id": "1001"}), id="PUT"),
        pytest.param(lambda c: c.orders.delete(48213), id="DELETE"),
    ],
)
def test_writes_are_never_retried(api_server: ScriptedServer, client: Client, call: ClientCall) -> None:
    api_server.respond(503, {"detail": "Service unavailable."})
    api_server.respond(200, {"id": 48213})

    with pytest.raises(ServerError):
        call(client)

    assert len(api_server.requests) == 1


def test_post_is_not_retried_on_a_dropped_connection(api_server: ScriptedServer, client: Client) -> None:
    api_server.respond(drop_connection=True)
    api_server.respond(201, {"id": 48213})

    with pytest.raises(APIConnectionError):
        client.orders.create({"public_id": "1001"})

    assert len(api_server.requests) == 1
