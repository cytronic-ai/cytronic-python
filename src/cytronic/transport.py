"""HTTP for the resources: the token, retries, error mapping and the same-host guard."""

from __future__ import annotations

import time
from collections.abc import Mapping
from typing import IO, Union
from urllib.parse import urljoin, urlsplit

import requests
from requests.auth import AuthBase
from requests.exceptions import ChunkedEncodingError

from cytronic.errors import APIConnectionError, APIError, CytronicError, error_for_status, error_message
from cytronic.version import __version__

__all__ = ["Transport"]

USER_AGENT = f"cytronic-python/{__version__}"
# Retried on GET only. A write that timed out may have gone through, so it is never sent twice.
RETRY_STATUSES = frozenset({429, 502, 503, 504})
# Doubles per retry: 0.5s, then 1s.
RETRY_BACKOFF_SECONDS = 0.5
DEFAULT_PORTS = {"http": 80, "https": 443}
NETWORK_ERRORS = (requests.ConnectionError, requests.Timeout, ChunkedEncodingError)

QueryParams = Mapping[str, Union[str, int]]
# A multipart upload: form field name to (filename, content, content type).
UploadFiles = Mapping[str, tuple[str, Union[bytes, IO[bytes]], str]]


class TokenAuth(AuthBase):
    """Adds `Authorization: Token <token>` to each request. Its repr leaves the token out."""

    def __init__(self, token: str) -> None:
        self.token = token

    def __call__(self, request: requests.PreparedRequest) -> requests.PreparedRequest:
        request.headers["Authorization"] = f"Token {self.token}"
        return request

    def __repr__(self) -> str:
        return "TokenAuth(token='<hidden>')"


def url_origin(url: str) -> tuple[str, str, int | None]:
    """(scheme, host, port) of a URL, with the scheme's default port filled in."""
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    return scheme, (parts.hostname or "").lower(), parts.port or DEFAULT_PORTS.get(scheme)


def parse_response(response: requests.Response) -> object:
    """The JSON body of a 2xx response (None when empty), or the APIError for any other status."""
    status = response.status_code
    body: object = None
    is_json = False
    if response.content:
        try:
            body = response.json()
            is_json = True
        except ValueError:
            body = response.text
    if 200 <= status < 300:
        if response.content and not is_json:
            content_type = response.headers.get("Content-Type", "no Content-Type")
            raise APIError(status, body, f"Expected a JSON response, got {content_type}")
        return body
    raise error_for_status(status, body, error_message(body, status, response.reason or ""))


class Transport:
    """Sends requests to one base URL with one token. Never sends the token to any other host."""

    def __init__(self, token: str, base_url: str, timeout: float, max_retries: int) -> None:
        self.base_url = base_url
        self.origin = url_origin(base_url)
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.auth = TokenAuth(token)
        self.session.headers["User-Agent"] = USER_AGENT
        self.session.headers["Accept"] = "application/json"

    def __repr__(self) -> str:
        return f"Transport(base_url={self.base_url!r})"

    def request(
        self,
        method: str,
        path: str,
        *,
        params: QueryParams | None = None,
        json_body: Mapping[str, object] | None = None,
        files: UploadFiles | None = None,
    ) -> object:
        """Send to a path under the base URL, such as "orders/48213/". Returns the parsed JSON body."""
        return self.send(method, urljoin(self.base_url, path), params=params, json_body=json_body, files=files)

    def get_url(self, url: str) -> object:
        """GET an absolute URL the API returned, such as a page's `next`."""
        return self.send("GET", url)

    def send(
        self,
        method: str,
        url: str,
        *,
        params: QueryParams | None = None,
        json_body: Mapping[str, object] | None = None,
        files: UploadFiles | None = None,
    ) -> object:
        request = requests.Request(
            method,
            url,
            params=dict(params) if params else None,
            json=dict(json_body) if json_body is not None else None,
            files=dict(files) if files else None,
        )
        prepared = self.session.prepare_request(request)
        prepared_url = prepared.url or ""
        # Checked on the URL as requests will send it, after its own parsing, so a URL that two parsers read
        # differently cannot slip the token past this check.
        target = url_origin(prepared_url)
        if target != self.origin:
            scheme, host, port = target
            raise CytronicError(
                f"Refusing to send the API token to {scheme}://{host}:{port}: "
                f"it is not the base URL's host, {self.base_url}"
            )
        settings = self.session.merge_environment_settings(prepared_url, {}, None, None, None)
        attempt = 0
        while True:
            try:
                response = self.session.send(prepared, timeout=self.timeout, allow_redirects=False, **settings)
            except NETWORK_ERRORS as error:
                if method == "GET" and attempt < self.max_retries:
                    time.sleep(RETRY_BACKOFF_SECONDS * 2**attempt)
                    attempt += 1
                    continue
                if isinstance(error, requests.Timeout):
                    raise APIConnectionError(f"{method} {prepared_url} timed out after {self.timeout}s") from error
                raise APIConnectionError(f"{method} {prepared_url} failed: {error}") from error
            if method == "GET" and response.status_code in RETRY_STATUSES and attempt < self.max_retries:
                response.close()
                time.sleep(RETRY_BACKOFF_SECONDS * 2**attempt)
                attempt += 1
                continue
            return parse_response(response)
