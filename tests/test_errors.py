from __future__ import annotations

import socket

import pytest

from cytronic import (
    APIConnectionError,
    APIError,
    AuthenticationError,
    BadRequestError,
    Client,
    NotFoundError,
    PermissionDeniedError,
    ServerError,
    UnsupportedMediaTypeError,
)
from tests.scripted_server import TEST_TOKEN, ScriptedServer

ORDER_DATA = {"public_id": "1001", "warehouse": 7}


@pytest.mark.parametrize(
    ("status", "body", "error_class", "message"),
    [
        pytest.param(
            400,
            {"lines": ["Line public_ids must be unique."]},
            BadRequestError,
            "lines: Line public_ids must be unique.",
            id="400-field",
        ),
        pytest.param(
            400,
            {"non_field_errors": ["A US address needs a province_code and a postal_code."]},
            BadRequestError,
            "A US address needs a province_code and a postal_code.",
            id="400-non-field",
        ),
        pytest.param(
            400,
            {"detail": "Picking has started on this order, so it can't be cancelled."},
            BadRequestError,
            "Picking has started on this order, so it can't be cancelled.",
            id="400-detail",
        ),
        pytest.param(
            400,
            {"lines": [{}, {"quantity": ["Ensure this value is greater than or equal to 1."]}]},
            BadRequestError,
            "lines[1].quantity: Ensure this value is greater than or equal to 1.",
            id="400-nested-line",
        ),
        pytest.param(401, {"detail": "Invalid token."}, AuthenticationError, "Invalid token.", id="401"),
        pytest.param(
            403,
            {"detail": "You do not have permission to perform this action."},
            PermissionDeniedError,
            "You do not have permission to perform this action.",
            id="403",
        ),
        pytest.param(
            404,
            {"detail": "No Order matches the given query."},
            NotFoundError,
            "No Order matches the given query.",
            id="404",
        ),
        pytest.param(
            415,
            {"detail": 'Unsupported media type "text/plain" in request.'},
            UnsupportedMediaTypeError,
            'Unsupported media type "text/plain" in request.',
            id="415",
        ),
        pytest.param(500, {"detail": "Internal server error"}, ServerError, "Internal server error", id="500"),
        pytest.param(409, {"detail": "Conflict."}, APIError, "Conflict.", id="409-no-subclass"),
    ],
)
def test_status_maps_to_error_class(
    api_server: ScriptedServer, client: Client, status: int, body: object, error_class: type[APIError], message: str
) -> None:
    api_server.respond(status, body)

    with pytest.raises(APIError) as caught:
        client.orders.create(ORDER_DATA)

    error = caught.value
    assert type(error) is error_class
    assert error.status == status
    assert error.body == body
    assert error.message == message
    assert str(error) == message


def test_bad_request_exposes_field_errors(api_server: ScriptedServer, client: Client) -> None:
    body = {"public_id": ["An order with this public_id already exists."], "city": ["This field is required."]}
    api_server.respond(400, body)

    with pytest.raises(BadRequestError) as caught:
        client.orders.create(ORDER_DATA)

    assert caught.value.errors == body
    assert caught.value.message == "public_id: An order with this public_id already exists."


def test_error_without_a_json_body_uses_the_status_line(api_server: ScriptedServer, client: Client) -> None:
    api_server.respond(502, raw_body=b"<html>Bad Gateway</html>", headers={"Content-Type": "text/html"})

    with pytest.raises(ServerError) as caught:
        client.orders.create(ORDER_DATA)

    assert caught.value.message == "HTTP 502 Bad Gateway"
    assert caught.value.body == "<html>Bad Gateway</html>"


def test_success_without_json_raises(api_server: ScriptedServer, client: Client) -> None:
    api_server.respond(200, raw_body=b"<html>Sign in</html>", headers={"Content-Type": "text/html"})

    with pytest.raises(APIError, match="Expected a JSON response, got text/html"):
        client.orders.retrieve(48213)


def test_redirect_is_not_followed(api_server: ScriptedServer, client: Client) -> None:
    api_server.respond(301, headers={"Location": "https://attacker.example/v1/orders/"})

    with pytest.raises(APIError) as caught:
        client.orders.retrieve(48213)

    assert caught.value.status == 301
    assert len(api_server.requests) == 1


def test_connection_refused_raises_api_connection_error() -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        closed_port = probe.getsockname()[1]
    client = Client(TEST_TOKEN, base_url=f"http://127.0.0.1:{closed_port}/v1/", max_retries=0)

    with pytest.raises(APIConnectionError, match=f"GET http://127.0.0.1:{closed_port}/v1/orders/48213/ failed"):
        client.orders.retrieve(48213)


def test_timeout_raises_api_connection_error(api_server: ScriptedServer) -> None:
    api_server.respond(201, {"id": 1}, delay_seconds=1.0)
    client = Client(TEST_TOKEN, base_url=api_server.base_url, timeout=0.2)

    with pytest.raises(APIConnectionError, match="timed out after 0.2s"):
        client.orders.create(ORDER_DATA)

    assert len(api_server.requests) == 1
