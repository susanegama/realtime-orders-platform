import pytest

import psycopg

from orders_gen.db import connect
from orders_gen.seed import seed
from orders_gen.simulate import simulate

pytestmark = pytest.mark.integration

TRUNCATE = """
TRUNCATE TABLE
    order_items,
    deliveries,
    orders,
    products,
    customer_addresses,
    stores,
    drivers,
    customers,
    addresses,
    categories
RESTART IDENTITY CASCADE
"""

ORDERS_WITHOUT_ITEMS = """
SELECT o.order_id
FROM orders AS o
LEFT JOIN order_items AS i ON i.order_id = o.order_id
WHERE i.order_item_id IS NULL
"""

DELIVERED_INCOMPLETE = """
SELECT o.order_id
FROM orders AS o
LEFT JOIN deliveries AS d ON d.order_id = o.order_id
WHERE o.status = 'delivered'
  AND (
      d.delivery_id IS NULL
      OR d.status <> 'delivered'
      OR d.assigned_at IS NULL
      OR d.picked_up_at IS NULL
      OR d.delivered_at IS NULL
  )
"""

DRIVERS_ON_TWO_ACTIVE_DELIVERIES = """
SELECT driver_id
FROM deliveries
WHERE driver_id IS NOT NULL
  AND status IN ('assigned', 'picked_up')
GROUP BY driver_id
HAVING count(*) > 1
"""

DELIVERED_COUNT = """
SELECT count(*) AS n
FROM orders
WHERE status = 'delivered'
"""


def test_seed_and_short_simulate():
    try:
        conn = connect()
        conn.execute("SELECT 1")
    except (KeyError, psycopg.OperationalError) as exc:
        pytest.skip(f"Postgres is not reachable: {exc}")

    try:
        conn.execute(TRUNCATE)
        seed(
            conn,
            customers=12,
            stores=2,
            products_per_store=5,
            drivers=6,
            seed=42,
        )
        simulate(
            conn,
            orders_per_minute=60,
            duration_seconds=12,
            seed=42,
        )

        missing_items = conn.execute(ORDERS_WITHOUT_ITEMS).fetchall()
        incomplete = conn.execute(DELIVERED_INCOMPLETE).fetchall()
        double_booked = conn.execute(DRIVERS_ON_TWO_ACTIVE_DELIVERIES).fetchall()
        delivered = conn.execute(DELIVERED_COUNT).fetchone()["n"]

        assert missing_items == []
        assert delivered > 0
        assert incomplete == []
        assert double_booked == []
    finally:
        conn.execute(TRUNCATE)
        conn.close()
