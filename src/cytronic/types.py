"""Shapes of the records the API returns.

Records are plain dicts at runtime. These TypedDicts exist for editors and type checkers. The API adds fields in v1
without notice, so a record can carry keys not listed here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    # Only type checkers read this import, and they bundle typing_extensions. Annotations stay strings at runtime
    # (see the __future__ import), so Python 3.9 and 3.10 never evaluate NotRequired.
    from typing_extensions import NotRequired

__all__ = [
    "Attachment",
    "Fulfillment",
    "InventoryItem",
    "InventoryPage",
    "Order",
    "OrderLine",
    "OrderPage",
    "Page",
    "Product",
    "ProductPage",
    "Shipment",
    "Variant",
    "VariantPage",
    "WebhookEvent",
]


class Variant(TypedDict):
    id: int
    public_id: str
    name: str
    sku: str
    barcode: str


class Product(TypedDict):
    id: int
    public_id: str
    name: str
    variants: list[Variant]


class OrderLine(TypedDict):
    id: int
    public_id: str
    # The variant's public_id.
    variant: str
    sku: str
    quantity: int
    # Unit price as a decimal string, such as "19.99".
    price: str
    currency: str


class Shipment(TypedDict):
    tracking_number: str
    tracking_url: str
    carrier: str
    service: str
    # Blank until the label has a tracking number.
    public_tracking_url: NotRequired[str]


class Fulfillment(TypedDict):
    id: int
    # None while packing. Set once every box is labelled and packed: the order has shipped.
    completed_at: str | None
    shipments: list[Shipment]


class Attachment(TypedDict):
    id: int
    filename: str
    kind: str
    created_at: str
    # Only on the upload response, not on the order's attachments list.
    size: NotRequired[int]


class Order(TypedDict):
    id: int
    public_id: str
    # "open" or "cancelled".
    status: str
    # "complete" (accepted, not shipped), "warning", "failed" or "cancelled".
    state: str
    email: str
    phone: str
    first_name: str
    last_name: str
    company: str
    address1: str
    address2: str
    city: str
    province_code: str
    postal_code: str
    country_code: str
    shipping_method: str
    warehouse: int
    created_at: str
    updated_at: str
    lines: list[OrderLine]
    fulfillments: list[Fulfillment]
    attachments: list[Attachment]


class InventoryItem(TypedDict):
    id: int
    sku: str
    barcode: str
    image_url: str
    # Decimal strings, None until Cytronic measures the item at receiving.
    length: str | None
    width: str | None
    height: str | None
    dimensional_units: str
    weight: str | None
    weight_units: str
    hs_tariff_number: str
    origin_country: str
    product_name: str | None
    variant_name: str | None
    on_hand: int
    allocated: int
    reserved: int
    available: int
    presale: int
    pending_inbound_qty: int


class Page(TypedDict):
    """One page of a list. Each resource's page type adds `results`."""

    count: int
    next: str | None
    previous: str | None


class ProductPage(Page):
    results: list[Product]


class VariantPage(Page):
    results: list[Variant]


class OrderPage(Page):
    results: list[Order]


class InventoryPage(Page):
    results: list[InventoryItem]


class WebhookEvent(TypedDict):
    # "fulfillment.completed".
    event: str
    # The order as GET /v1/orders/{id}/ returned it when the event was sent.
    order: Order
