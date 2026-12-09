"""Create a product and a test order in the development environment, then read the order back.

Run:
    export CYTRONIC_TOKEN='<your-api-token>'
    export CYTRONIC_WAREHOUSE_ID=7  # your test warehouse id
    python examples/create_test_order.py
"""

from __future__ import annotations

import os
import time

import cytronic


def main() -> None:
    client = cytronic.Client(environment="development")
    warehouse_id = int(os.environ["CYTRONIC_WAREHOUSE_ID"])

    # Order lines point at variants, so the product comes first. Creating it twice is a 400, so look it up.
    if not client.products.list_page(public_id="tee")["results"]:
        client.products.create(
            {
                "public_id": "tee",
                "name": "Logo Tee",
                "variants": [{"public_id": "tee-red-m", "name": "Red / M", "sku": "TEE-RED-M"}],
            }
        )

    public_id = f"example-{int(time.time())}"
    order = client.orders.create(
        {
            "public_id": public_id,
            "warehouse": warehouse_id,
            "first_name": "Jane",
            "last_name": "Doe",
            "address1": "1915 Mark Pl",
            "city": "Concord",
            "province_code": "CA",
            "postal_code": "94520",
            "country_code": "US",
            "lines": [
                {
                    "public_id": f"{public_id}-1",
                    "variant": "tee-red-m",
                    "quantity": 2,
                    "price": "19.99",
                    "currency": "USD",
                }
            ],
        }
    )
    print(f"Created order {order['id']} ({order['public_id']}), state {order['state']}")

    # state turns "complete" (accepted, not shipped) within seconds of a valid order.
    for _ in range(10):
        order = client.orders.retrieve(order["id"])
        if order["state"] == "complete":
            break
        time.sleep(1)
    print(f"Order {order['id']} state: {order['state']}")


if __name__ == "__main__":
    main()
