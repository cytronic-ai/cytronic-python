"""Exceptions raised by the client and the webhook helpers."""

from __future__ import annotations

__all__ = [
    "APIConnectionError",
    "APIError",
    "AuthenticationError",
    "BadRequestError",
    "CytronicError",
    "NotFoundError",
    "PermissionDeniedError",
    "ServerError",
    "UnsupportedMediaTypeError",
    "WebhookSignatureError",
]

# Keys whose messages apply to the record or request as a whole, so the message carries no field name.
NON_FIELD_KEYS = ("detail", "non_field_errors")


class CytronicError(Exception):
    """Base class for every error this package raises."""


class APIError(CytronicError):
    """The API answered with a status that is not 2xx.

    status: the HTTP status code.
    body: the parsed JSON body, the raw text when it is not JSON, or None when it is empty.
    message: the body's `detail`, or its first field error as "field: message".
    """

    def __init__(self, status: int, body: object, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.body = body
        self.message = message

    def __repr__(self) -> str:
        return f"{type(self).__name__}(status={self.status}, message={self.message!r})"


class BadRequestError(APIError):
    """400. `errors` is the body as a dict: {"field": ["message"]}, {"non_field_errors": [...]} or {"detail": "..."}."""

    def __init__(self, status: int, body: object, message: str) -> None:
        super().__init__(status, body, message)
        self.errors: dict[str, object] = (
            {str(key): value for key, value in body.items()} if isinstance(body, dict) else {}
        )


class AuthenticationError(APIError):
    """401. The token is missing, unknown or rotated."""


class PermissionDeniedError(APIError):
    """403. The token does not belong to an API store."""


class NotFoundError(APIError):
    """404. The record does not exist, or belongs to another store or environment."""


class UnsupportedMediaTypeError(APIError):
    """415. The request body had the wrong Content-Type."""


class ServerError(APIError):
    """5xx."""


class APIConnectionError(CytronicError):
    """The request did not get a response: connection refused or dropped, DNS failure, or timeout."""


class WebhookSignatureError(CytronicError):
    """A webhook's X-Cytronic-Hmac-Sha256 header is missing or does not match its body."""


ERROR_CLASSES_BY_STATUS: dict[int, type[APIError]] = {
    400: BadRequestError,
    401: AuthenticationError,
    403: PermissionDeniedError,
    404: NotFoundError,
    415: UnsupportedMediaTypeError,
}


def error_for_status(status: int, body: object, message: str) -> APIError:
    """The APIError subclass for a status, or APIError itself for one without a subclass (such as 409 or 429)."""
    if status >= 500:
        return ServerError(status, body, message)
    error_class = ERROR_CLASSES_BY_STATUS.get(status, APIError)
    return error_class(status, body, message)


def first_error_message(value: object, path: str) -> str | None:
    """The first message in a DRF error body, prefixed with the field path that holds it.

    {"lines": ["Must be unique."]} gives "lines: Must be unique.", and a nested line error such as
    {"lines": [{}, {"quantity": ["..."]}]} gives "lines[1].quantity: ...".
    """
    if isinstance(value, str):
        return f"{path}: {value}" if path else value
    if isinstance(value, list):
        for index, item in enumerate(value):
            item_path = path if isinstance(item, str) else f"{path}[{index}]"
            message = first_error_message(item, item_path)
            if message:
                return message
        return None
    if isinstance(value, dict):
        for key, item in value.items():
            if key in NON_FIELD_KEYS:
                item_path = path
            else:
                item_path = f"{path}.{key}" if path else str(key)
            message = first_error_message(item, item_path)
            if message:
                return message
    return None


def error_message(body: object, status: int, reason: str) -> str:
    """The message for an error response: `detail`, else the first field error, else the status line."""
    if isinstance(body, dict):
        detail = body.get("detail")
        if isinstance(detail, str) and detail:
            return detail
        message = first_error_message(body, "")
        if message:
            return message
    if isinstance(body, list):
        message = first_error_message(body, "")
        if message:
            return message
    return f"HTTP {status} {reason}".strip()
