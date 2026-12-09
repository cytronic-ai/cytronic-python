"""The client: one token, one base URL, and the resources under it."""

from __future__ import annotations

import os
from typing import Literal
from urllib.parse import urlsplit

from cytronic.errors import CytronicError
from cytronic.resources import Inventory, Orders, Products, Variants
from cytronic.transport import Transport

__all__ = ["BASE_URLS", "TOKEN_ENV_VAR", "Client"]

TOKEN_ENV_VAR = "CYTRONIC_TOKEN"
BASE_URLS = {
    "production": "https://api.cytronic.ai/v1/",
    "development": "https://api.cytronic.dev/v1/",
}


def normalize_base_url(base_url: str) -> str:
    parts = urlsplit(base_url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError(f"base_url must be an http or https URL such as {BASE_URLS['development']}, got {base_url!r}")
    return base_url if base_url.endswith("/") else f"{base_url}/"


class Client:
    """A client for the Cytronic API v1.

    token: your store's API token. Defaults to the CYTRONIC_TOKEN environment variable.
    environment: "production" (https://api.cytronic.ai/v1/) or "development" (https://api.cytronic.dev/v1/).
        Each has its own token.
    base_url: overrides environment.
    timeout: seconds to wait for the connection and for each read.
    max_retries: retries for a GET that failed to connect, timed out, or got 429, 502, 503 or 504. Writes are never
        retried.
    """

    def __init__(
        self,
        token: str | None = None,
        *,
        environment: Literal["production", "development"] = "production",
        base_url: str | None = None,
        timeout: float = 30.0,
        max_retries: int = 2,
    ) -> None:
        resolved_token = (token or os.environ.get(TOKEN_ENV_VAR) or "").strip()
        if not resolved_token:
            raise CytronicError(f"No API token. Pass token= or set the {TOKEN_ENV_VAR} environment variable.")
        if environment not in BASE_URLS:
            raise ValueError(f"environment must be 'production' or 'development', got {environment!r}")
        if timeout <= 0:
            raise ValueError(f"timeout must be more than 0 seconds, got {timeout!r}")
        if max_retries < 0:
            raise ValueError(f"max_retries must be 0 or more, got {max_retries!r}")
        self.base_url = normalize_base_url(base_url) if base_url is not None else BASE_URLS[environment]
        self.transport = Transport(resolved_token, self.base_url, timeout, max_retries)
        self.products = Products(self.transport)
        self.variants = Variants(self.transport)
        self.orders = Orders(self.transport)
        self.inventory = Inventory(self.transport)

    def __repr__(self) -> str:
        return f"Client(base_url={self.base_url!r})"
