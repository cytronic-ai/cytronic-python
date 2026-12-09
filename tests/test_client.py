from __future__ import annotations

import pytest

from cytronic import Client, CytronicError, __version__
from tests.scripted_server import TEST_TOKEN, ScriptedServer


def test_sends_token_user_agent_and_accept_headers(
    api_server: ScriptedServer, client: Client, order_record: dict[str, object]
) -> None:
    api_server.respond(200, order_record)

    client.orders.retrieve(48213)

    headers = api_server.requests[0].headers
    assert headers["authorization"] == f"Token {TEST_TOKEN}"
    assert headers["user-agent"] == f"cytronic-python/{__version__}"
    assert headers["accept"] == "application/json"


def test_token_falls_back_to_environment(
    monkeypatch: pytest.MonkeyPatch, api_server: ScriptedServer, order_record: dict[str, object]
) -> None:
    monkeypatch.setenv("CYTRONIC_TOKEN", "token-from-environment")
    api_server.respond(200, order_record)

    Client(base_url=api_server.base_url).orders.retrieve(48213)

    assert api_server.requests[0].headers["authorization"] == "Token token-from-environment"


def test_missing_token_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CYTRONIC_TOKEN", raising=False)

    with pytest.raises(CytronicError, match="CYTRONIC_TOKEN"):
        Client()


@pytest.mark.parametrize(
    ("environment", "base_url"),
    [
        pytest.param("production", "https://api.cytronic.ai/v1/", id="production"),
        pytest.param("development", "https://api.cytronic.dev/v1/", id="development"),
    ],
)
def test_environment_picks_base_url(environment: str, base_url: str) -> None:
    client = Client(TEST_TOKEN, environment=environment)  # type: ignore[arg-type]  # str from parametrize

    assert client.base_url == base_url


def test_production_is_the_default_environment() -> None:
    assert Client(TEST_TOKEN).base_url == "https://api.cytronic.ai/v1/"


def test_base_url_overrides_environment_and_gains_trailing_slash() -> None:
    client = Client(TEST_TOKEN, environment="development", base_url="http://127.0.0.1:8000/v1")

    assert client.base_url == "http://127.0.0.1:8000/v1/"


@pytest.mark.parametrize(
    "options",
    [
        pytest.param({"environment": "staging"}, id="unknown-environment"),
        pytest.param({"base_url": "api.cytronic.dev/v1/"}, id="base-url-without-scheme"),
        pytest.param({"timeout": 0}, id="zero-timeout"),
        pytest.param({"max_retries": -1}, id="negative-retries"),
    ],
)
def test_invalid_options_raise(options: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        Client(TEST_TOKEN, **options)  # type: ignore[arg-type]  # deliberately invalid values


def test_repr_leaves_out_the_token(api_server: ScriptedServer) -> None:
    token = "token-that-must-not-print"
    client = Client(token, base_url=api_server.base_url)

    assert repr(client) == f"Client(base_url='{api_server.base_url}')"
    for text in (
        repr(client),
        str(client),
        repr(client.transport),
        repr(client.transport.session.auth),
        repr(vars(client)),
    ):
        assert token not in text
