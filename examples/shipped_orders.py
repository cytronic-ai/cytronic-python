"""Print tracking for every shipped order, across all pages.

Uses the development environment unless CYTRONIC_ENVIRONMENT is production.

Run:
    export CYTRONIC_TOKEN='<your-api-token>'
    python examples/shipped_orders.py
"""

from __future__ import annotations

import os

import cytronic


def main() -> None:
    production = os.environ.get("CYTRONIC_ENVIRONMENT") == "production"
    client = cytronic.Client(environment="production" if production else "development")

    for order in client.orders.list():
        # An order has shipped once one of its fulfillments has completed_at set.
        for fulfillment in order["fulfillments"]:
            if not fulfillment["completed_at"]:
                continue
            for shipment in fulfillment["shipments"]:
                print(
                    order["id"],
                    order["public_id"],
                    fulfillment["completed_at"],
                    shipment["carrier"],
                    shipment["service"],
                    shipment["tracking_number"],
                )


if __name__ == "__main__":
    main()
