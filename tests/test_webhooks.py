from __future__ import annotations

import base64
import hashlib
import hmac
import json

import pytest

from cytronic import CytronicError, WebhookSignatureError, webhooks

SIGNING_SECRET = "test-signing-secret"
EVENT = {
    "event": "fulfillment.completed",
    "order": {
        "id": 48213,
        "public_id": "1001",
        "fulfillments": [
            {
                "id": 5512,
                "completed_at": "2026-12-09T14:03:11.402000-08:00",
                "shipments": [
                    {
                        "tracking_number": "9400111899223344556677",
                        "tracking_url": "https://track.easypost.com/djE6dHJrXzEyMzQ1",
                        "carrier": "USPS",
                        "service": "GroundAdvantage",
                        "public_tracking_url": "https://app.cytronic.ai/track/example",
                    }
                ],
            }
        ],
        "attachments": [],
    },
}
# Compact with sorted keys, as Cytronic sends it.
RAW_BODY = json.dumps(EVENT, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign(raw_body: bytes, secret: str) -> str:
    return base64.b64encode(hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).digest()).decode("ascii")


SIGNATURE = sign(RAW_BODY, SIGNING_SECRET)


def test_header_names() -> None:
    assert webhooks.SIGNATURE_HEADER == "X-Cytronic-Hmac-Sha256"
    assert webhooks.DELIVERY_ID_HEADER == "X-Cytronic-Delivery-Id"


@pytest.mark.parametrize(
    ("raw_body", "signature", "secret", "valid"),
    [
        pytest.param(RAW_BODY, SIGNATURE, SIGNING_SECRET, True, id="valid-bytes"),
        pytest.param(RAW_BODY.decode("utf-8"), SIGNATURE, SIGNING_SECRET, True, id="valid-str"),
        pytest.param(RAW_BODY.replace(b"1001", b"1002"), SIGNATURE, SIGNING_SECRET, False, id="tampered-body"),
        pytest.param(json.dumps(EVENT).encode("utf-8"), SIGNATURE, SIGNING_SECRET, False, id="re-encoded-body"),
        pytest.param(RAW_BODY, SIGNATURE, "other-environment-secret", False, id="wrong-secret"),
        pytest.param(RAW_BODY, None, SIGNING_SECRET, False, id="missing-header"),
        pytest.param(RAW_BODY, "", SIGNING_SECRET, False, id="empty-header"),
        pytest.param(RAW_BODY, SIGNATURE[:-4], SIGNING_SECRET, False, id="truncated-signature"),
        pytest.param(RAW_BODY, "sïgnature", SIGNING_SECRET, False, id="non-ascii-signature"),
    ],
)
def test_verify_signature(raw_body: bytes | str, signature: str | None, secret: str, valid: bool) -> None:
    assert webhooks.verify_signature(raw_body, signature, secret) is valid


def test_verify_signature_refuses_an_empty_secret() -> None:
    with pytest.raises(ValueError, match="secret is empty"):
        webhooks.verify_signature(RAW_BODY, SIGNATURE, "")


@pytest.mark.parametrize(
    "raw_body",
    [pytest.param(RAW_BODY, id="bytes"), pytest.param(RAW_BODY.decode("utf-8"), id="str")],
)
def test_construct_event_returns_the_parsed_event(raw_body: bytes | str) -> None:
    event = webhooks.construct_event(raw_body, SIGNATURE, SIGNING_SECRET)

    assert event == EVENT
    assert event["order"]["fulfillments"][0]["shipments"][0]["tracking_number"] == "9400111899223344556677"


@pytest.mark.parametrize(
    ("raw_body", "signature", "message"),
    [
        pytest.param(RAW_BODY.replace(b"1001", b"1002"), SIGNATURE, "does not match", id="tampered-body"),
        pytest.param(RAW_BODY, None, "missing", id="missing-header"),
    ],
)
def test_construct_event_raises_on_a_bad_signature(raw_body: bytes, signature: str | None, message: str) -> None:
    with pytest.raises(WebhookSignatureError, match=message):
        webhooks.construct_event(raw_body, signature, SIGNING_SECRET)


def test_construct_event_raises_on_a_signed_body_that_is_not_an_object() -> None:
    raw_body = b'["fulfillment.completed"]'

    with pytest.raises(CytronicError, match="not a JSON object"):
        webhooks.construct_event(raw_body, sign(raw_body, SIGNING_SECRET), SIGNING_SECRET)
