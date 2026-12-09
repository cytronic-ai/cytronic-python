"""Verify webhook requests from Cytronic.

Cytronic signs each webhook with the base64 HMAC-SHA256 of the raw request body, keyed with the endpoint's signing
secret, in the X-Cytronic-Hmac-Sha256 header. Verify the raw bytes before parsing them: re-encoded JSON does not match.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from typing import cast

from cytronic.errors import CytronicError, WebhookSignatureError
from cytronic.types import WebhookEvent

__all__ = ["DELIVERY_ID_HEADER", "SIGNATURE_HEADER", "construct_event", "verify_signature"]

SIGNATURE_HEADER = "X-Cytronic-Hmac-Sha256"
# The same on every retry and resend of a delivery. Store it and skip an id already processed.
DELIVERY_ID_HEADER = "X-Cytronic-Delivery-Id"


def verify_signature(raw_body: bytes | str, signature: str | None, secret: str) -> bool:
    """True when signature matches raw_body under secret. False when signature is missing or empty.

    raw_body: the request body exactly as received. A str is encoded as UTF-8.
    signature: the X-Cytronic-Hmac-Sha256 header value.
    secret: the endpoint's signing secret. An empty secret raises ValueError.
    """
    if not secret:
        raise ValueError("secret is empty. Pass the endpoint's webhook signing secret.")
    if not signature:
        return False
    body = raw_body.encode("utf-8") if isinstance(raw_body, str) else raw_body
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).digest()
    return hmac.compare_digest(base64.b64encode(digest), signature.encode("utf-8"))


def construct_event(raw_body: bytes | str, signature: str | None, secret: str) -> WebhookEvent:
    """The parsed event, after checking its signature. Raises WebhookSignatureError when the signature is invalid.

    Answer a WebhookSignatureError with 401.
    """
    if not verify_signature(raw_body, signature, secret):
        if not signature:
            raise WebhookSignatureError(f"The {SIGNATURE_HEADER} header is missing.")
        raise WebhookSignatureError(
            f"The {SIGNATURE_HEADER} header does not match the body. Hash the raw request body with this "
            "endpoint's secret."
        )
    try:
        event = json.loads(raw_body)
    except ValueError as error:
        raise CytronicError("The webhook body is not valid JSON.") from error
    if not isinstance(event, dict):
        raise CytronicError("The webhook body is not a JSON object.")
    return cast(WebhookEvent, event)
