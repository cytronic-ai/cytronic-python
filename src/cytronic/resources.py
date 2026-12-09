"""The API's resources: products, variants, orders and inventory."""

from __future__ import annotations

import mimetypes
import os
from collections.abc import Iterator, Mapping
from typing import IO, Union, cast

from cytronic.errors import CytronicError
from cytronic.transport import QueryParams, Transport, UploadFiles
from cytronic.types import (
    Attachment,
    InventoryItem,
    InventoryPage,
    Order,
    OrderPage,
    Product,
    ProductPage,
    Variant,
    VariantPage,
)

__all__ = ["Inventory", "Orders", "Products", "Variants"]

# A path, the file's bytes, or a file opened in binary mode.
FileInput = Union[str, os.PathLike[str], bytes, IO[bytes]]


def id_segment(value: int, name: str) -> str:
    """A URL segment for Cytronic's integer id. Strings are refused so a public_id is never sent as an id."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(
            f"{name} must be Cytronic's integer id, got {value!r}. To look a record up by your public_id, "
            "filter the list by public_id."
        )
    return str(value)


def page_params(limit: int | None, offset: int | None, filters: QueryParams) -> dict[str, str | int]:
    params: dict[str, str | int] = dict(filters)
    if limit is not None:
        params["limit"] = limit
    if offset is not None:
        params["offset"] = offset
    return params


def expect_record(body: object) -> dict[str, object]:
    if not isinstance(body, dict):
        raise CytronicError(f"Expected a JSON object from the API, got {type(body).__name__}")
    return body


def expect_page(body: object) -> dict[str, object]:
    page = expect_record(body)
    if not isinstance(page.get("results"), list):
        raise CytronicError("Expected a page with a results list from the API")
    return page


def iterate_records(transport: Transport, path: str, filters: QueryParams) -> Iterator[object]:
    """Every record of a list, following each page's `next` until it is null."""
    page = expect_page(transport.request("GET", path, params=filters))
    while True:
        results = page["results"]
        if isinstance(results, list):
            yield from results
        next_url = page.get("next")
        if not isinstance(next_url, str) or not next_url:
            return
        page = expect_page(transport.get_url(next_url))


def upload_files(filename: str, content: bytes | IO[bytes]) -> UploadFiles:
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    return {"file": (filename, content, content_type)}


class Products:
    """/v1/products/. A product groups the variants that order lines point at."""

    def __init__(self, transport: Transport) -> None:
        self.transport = transport

    def list(self, **filters: str | int) -> Iterator[Product]:
        """Every product, in id order, across all pages. Filter: public_id."""
        return cast("Iterator[Product]", iterate_records(self.transport, "products/", filters))

    def list_page(self, *, limit: int | None = None, offset: int | None = None, **filters: str | int) -> ProductPage:
        """One page of products: {count, next, previous, results}."""
        body = self.transport.request("GET", "products/", params=page_params(limit, offset, filters))
        return cast(ProductPage, expect_page(body))

    def create(self, data: Mapping[str, object]) -> Product:
        """Create a product with its variants."""
        return cast(Product, expect_record(self.transport.request("POST", "products/", json_body=data)))

    def retrieve(self, product_id: int) -> Product:
        path = f"products/{id_segment(product_id, 'product_id')}/"
        return cast(Product, expect_record(self.transport.request("GET", path)))

    def update(self, product_id: int, data: Mapping[str, object]) -> Product:
        """PATCH: change the fields named. Variants named by public_id are updated, new ones added, none removed."""
        path = f"products/{id_segment(product_id, 'product_id')}/"
        return cast(Product, expect_record(self.transport.request("PATCH", path, json_body=data)))

    def replace(self, product_id: int, data: Mapping[str, object]) -> Product:
        """PUT: replace the product. Fields left out go blank and variants left out are deleted."""
        path = f"products/{id_segment(product_id, 'product_id')}/"
        return cast(Product, expect_record(self.transport.request("PUT", path, json_body=data)))

    def delete(self, product_id: int) -> None:
        """Delete. Refused with a BadRequestError if any of its variants is on an order."""
        self.transport.request("DELETE", f"products/{id_segment(product_id, 'product_id')}/")


class Variants:
    """/v1/products/{product_id}/variants/."""

    def __init__(self, transport: Transport) -> None:
        self.transport = transport

    def list(self, product_id: int, **filters: str | int) -> Iterator[Variant]:
        """Every variant of a product, across all pages."""
        path = f"products/{id_segment(product_id, 'product_id')}/variants/"
        return cast("Iterator[Variant]", iterate_records(self.transport, path, filters))

    def list_page(
        self, product_id: int, *, limit: int | None = None, offset: int | None = None, **filters: str | int
    ) -> VariantPage:
        path = f"products/{id_segment(product_id, 'product_id')}/variants/"
        body = self.transport.request("GET", path, params=page_params(limit, offset, filters))
        return cast(VariantPage, expect_page(body))

    def create(self, product_id: int, data: Mapping[str, object]) -> Variant:
        path = f"products/{id_segment(product_id, 'product_id')}/variants/"
        return cast(Variant, expect_record(self.transport.request("POST", path, json_body=data)))

    def retrieve(self, product_id: int, variant_id: int) -> Variant:
        path = f"products/{id_segment(product_id, 'product_id')}/variants/{id_segment(variant_id, 'variant_id')}/"
        return cast(Variant, expect_record(self.transport.request("GET", path)))

    def update(self, product_id: int, variant_id: int, data: Mapping[str, object]) -> Variant:
        """PATCH: change the fields named."""
        path = f"products/{id_segment(product_id, 'product_id')}/variants/{id_segment(variant_id, 'variant_id')}/"
        return cast(Variant, expect_record(self.transport.request("PATCH", path, json_body=data)))

    def replace(self, product_id: int, variant_id: int, data: Mapping[str, object]) -> Variant:
        """PUT: replace the variant. Fields left out go blank."""
        path = f"products/{id_segment(product_id, 'product_id')}/variants/{id_segment(variant_id, 'variant_id')}/"
        return cast(Variant, expect_record(self.transport.request("PUT", path, json_body=data)))

    def delete(self, product_id: int, variant_id: int) -> None:
        """Delete. Refused with a BadRequestError if the variant is on an order."""
        path = f"products/{id_segment(product_id, 'product_id')}/variants/{id_segment(variant_id, 'variant_id')}/"
        self.transport.request("DELETE", path)


class Orders:
    """/v1/orders/."""

    def __init__(self, transport: Transport) -> None:
        self.transport = transport

    def list(self, **filters: str | int) -> Iterator[Order]:
        """Every order, oldest first, across all pages. Filter: public_id."""
        return cast("Iterator[Order]", iterate_records(self.transport, "orders/", filters))

    def list_page(self, *, limit: int | None = None, offset: int | None = None, **filters: str | int) -> OrderPage:
        """One page of orders: {count, next, previous, results}."""
        body = self.transport.request("GET", "orders/", params=page_params(limit, offset, filters))
        return cast(OrderPage, expect_page(body))

    def find(self, public_id: str) -> Order | None:
        """The order with your public_id, or None."""
        page = self.list_page(public_id=public_id)
        return next((order for order in page["results"] if order.get("public_id") == public_id), None)

    def create(self, data: Mapping[str, object]) -> Order:
        """Create an order. Returns it as a read returns it, with Cytronic's `id`."""
        return cast(Order, expect_record(self.transport.request("POST", "orders/", json_body=data)))

    def retrieve(self, order_id: int) -> Order:
        path = f"orders/{id_segment(order_id, 'order_id')}/"
        return cast(Order, expect_record(self.transport.request("GET", path)))

    def update(self, order_id: int, data: Mapping[str, object]) -> Order:
        """PATCH: change the fields named. Lines named by public_id are updated, new ones added, none removed."""
        path = f"orders/{id_segment(order_id, 'order_id')}/"
        return cast(Order, expect_record(self.transport.request("PATCH", path, json_body=data)))

    def replace(self, order_id: int, data: Mapping[str, object]) -> Order:
        """PUT: replace the order. Fields left out go blank and lines left out are removed."""
        path = f"orders/{id_segment(order_id, 'order_id')}/"
        return cast(Order, expect_record(self.transport.request("PUT", path, json_body=data)))

    def delete(self, order_id: int) -> None:
        """Delete an order created by mistake. Refused with a BadRequestError once it reached the warehouse."""
        self.transport.request("DELETE", f"orders/{id_segment(order_id, 'order_id')}/")

    def cancel(self, order_id: int) -> Order:
        """Cancel until picking starts. Cancelling twice is safe. Returns the order with status "cancelled"."""
        path = f"orders/{id_segment(order_id, 'order_id')}/cancel/"
        return cast(Order, expect_record(self.transport.request("POST", path)))

    def upload_attachment(self, order_id: int, file: FileInput, filename: str | None = None) -> Attachment:
        """Upload the order's packing slip (PDF expected, 40 MB limit) as multipart/form-data in a `file` field.

        file: a path, the file's bytes, or a file opened in binary mode. filename defaults to the path's or the file
        object's name, and is required for bytes. Cytronic renames the file but keeps its extension.
        """
        path = f"orders/{id_segment(order_id, 'order_id')}/attachments/"
        if isinstance(file, (str, os.PathLike)):
            file_path = os.fspath(file)
            with open(file_path, "rb") as handle:
                files = upload_files(filename or os.path.basename(file_path), handle)
                return cast(Attachment, expect_record(self.transport.request("POST", path, files=files)))
        if isinstance(file, bytes):
            if not filename:
                raise ValueError("filename is required when file is bytes, such as filename='packing-slip.pdf'")
            files = upload_files(filename, file)
            return cast(Attachment, expect_record(self.transport.request("POST", path, files=files)))
        file_name = getattr(file, "name", None)
        upload_name = filename or (os.path.basename(file_name) if isinstance(file_name, str) else "")
        if not upload_name:
            raise ValueError("filename is required when the file object has no name, such as filename='slip.pdf'")
        files = upload_files(upload_name, file)
        return cast(Attachment, expect_record(self.transport.request("POST", path, files=files)))

    def test_fulfillment(self, order_id: int) -> Order:
        """Development only: complete the order with fake tracking and send the fulfillment.completed webhook.

        Production answers 404.
        """
        path = f"orders/{id_segment(order_id, 'order_id')}/test-fulfillment/"
        return cast(Order, expect_record(self.transport.request("POST", path)))


class Inventory:
    """/v1/inventory/. Read-only stock by SKU for every store in your company."""

    def __init__(self, transport: Transport) -> None:
        self.transport = transport

    def list(self, **filters: str | int) -> Iterator[InventoryItem]:
        """Every inventory row, in SKU order, across all pages. Filter: sku."""
        return cast("Iterator[InventoryItem]", iterate_records(self.transport, "inventory/", filters))

    def list_page(self, *, limit: int | None = None, offset: int | None = None, **filters: str | int) -> InventoryPage:
        """One page of inventory rows: {count, next, previous, results}."""
        body = self.transport.request("GET", "inventory/", params=page_params(limit, offset, filters))
        return cast(InventoryPage, expect_page(body))

    def find(self, sku: str) -> InventoryItem | None:
        """The inventory row for a SKU, or None."""
        page = self.list_page(sku=sku)
        return next((item for item in page["results"] if item.get("sku") == sku), None)
