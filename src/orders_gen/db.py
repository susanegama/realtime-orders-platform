"""Postgres I/O for the orders database.

SQL text is constant. Values go in as parameters. Addresses are inserted
and never updated. Each order and its items commit or roll back together.
"""

from __future__ import annotations

import logging
import os
from collections import defaultdict
from dataclasses import dataclass

import psycopg
from dotenv import find_dotenv, load_dotenv
from psycopg.rows import dict_row

from orders_gen.build import (
    Catalog,
    CustomerRef,
    OrderDraft,
    ProductChoice,
)
from orders_gen.lifecycle import StepPlan

logger = logging.getLogger(__name__)

INSERT_CUSTOMER = """
INSERT INTO customers (name, email, phone)
VALUES (%s, %s, %s)
RETURNING customer_id
"""

INSERT_ADDRESS = """
INSERT INTO addresses (street, number, neighbourhood, city, state, zip_code)
VALUES (%s, %s, %s, %s, %s, %s)
RETURNING address_id
"""

INSERT_CUSTOMER_ADDRESS = """
INSERT INTO customer_addresses (customer_id, address_id, label, is_default)
VALUES (%s, %s, %s, %s)
"""

INSERT_CATEGORY = """
INSERT INTO categories (name)
VALUES (%s)
RETURNING category_id
"""

INSERT_STORE = """
INSERT INTO stores (name, address_id, area, status)
VALUES (%s, %s, %s, %s)
RETURNING store_id
"""

INSERT_PRODUCT = """
INSERT INTO products (store_id, category_id, name, price, is_available)
VALUES (%s, %s, %s, %s, %s)
"""

INSERT_DRIVER = """
INSERT INTO drivers (name, license_status, status)
VALUES (%s, %s, %s)
"""

INSERT_ORDER = """
INSERT INTO orders (
    customer_id,
    store_id,
    delivery_address_id,
    status,
    subtotal,
    delivery_fee,
    total
)
VALUES (%s, %s, %s, %s, %s, %s, %s)
RETURNING order_id
"""

INSERT_ORDER_ITEM = """
INSERT INTO order_items (order_id, product_id, quantity, unit_price)
VALUES (%s, %s, %s, %s)
"""

INSERT_DELIVERY = """
INSERT INTO deliveries (order_id, driver_id, status)
VALUES (%s, NULL, 'pending')
RETURNING delivery_id
"""

UPDATE_ORDER_STATUS = """
UPDATE orders
SET status = %s, updated_at = now()
WHERE order_id = %s
"""

UPDATE_DELIVERY_ASSIGNED = """
UPDATE deliveries
SET status = 'assigned',
    driver_id = %s,
    assigned_at = now(),
    updated_at = now()
WHERE delivery_id = %s
"""

UPDATE_DELIVERY_PICKED_UP = """
UPDATE deliveries
SET status = 'picked_up',
    picked_up_at = now(),
    updated_at = now()
WHERE delivery_id = %s
"""

UPDATE_DELIVERY_DELIVERED = """
UPDATE deliveries
SET status = 'delivered',
    delivered_at = now(),
    updated_at = now()
WHERE delivery_id = %s
"""

UPDATE_DELIVERY_CANCELLED = """
UPDATE deliveries
SET status = 'cancelled', updated_at = now()
WHERE delivery_id = %s
"""

UPDATE_DRIVER_STATUS = """
UPDATE drivers
SET status = %s, updated_at = now()
WHERE driver_id = %s
"""

SELECT_CUSTOMERS = """
SELECT c.customer_id, ca.address_id
FROM customers AS c
JOIN customer_addresses AS ca
    ON ca.customer_id = c.customer_id
   AND ca.is_default
ORDER BY c.customer_id
"""

SELECT_OPEN_PRODUCTS = """
SELECT p.product_id, p.store_id, p.price
FROM products AS p
JOIN stores AS s ON s.store_id = p.store_id
WHERE p.is_available
  AND s.status = 'open'
ORDER BY p.product_id
"""

SELECT_AVAILABLE_DRIVERS = """
SELECT driver_id
FROM drivers
WHERE status = 'available'
  AND license_status = 'valid'
ORDER BY driver_id
"""

SELECT_OPEN_ORDERS = """
SELECT
    o.order_id,
    o.status,
    d.delivery_id,
    d.status AS delivery_status,
    d.driver_id
FROM orders AS o
LEFT JOIN deliveries AS d ON d.order_id = o.order_id
WHERE o.status NOT IN ('delivered', 'cancelled')
ORDER BY o.order_id
"""


def connect() -> psycopg.Connection:
    """Connect using POSTGRES_USER and POSTGRES_PASSWORD from the environment.

    The database name comes from POSTGRES_DB and defaults to ``orders``.
    """
    load_dotenv(find_dotenv(usecwd=True))
    return psycopg.connect(
        host="localhost",
        port=5432,
        dbname=os.environ.get("POSTGRES_DB", "orders"),
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        autocommit=True,
        row_factory=dict_row,
    )


def insert_catalog(conn: psycopg.Connection, catalog: Catalog) -> None:
    """Insert a whole catalog in one transaction."""
    with conn.transaction():
        category_ids: list[int] = []
        for name in catalog.categories:
            row = conn.execute(INSERT_CATEGORY, (name,)).fetchone()
            category_ids.append(row["category_id"])

        for customer in catalog.customers:
            row = conn.execute(
                INSERT_CUSTOMER,
                (customer.name, customer.email, customer.phone),
            ).fetchone()
            customer_id = row["customer_id"]
            for address, label, is_default in customer.addresses:
                address_id = _insert_address(conn, address)
                conn.execute(
                    INSERT_CUSTOMER_ADDRESS,
                    (customer_id, address_id, label, is_default),
                )

        store_ids: list[int] = []
        for store in catalog.stores:
            address_id = _insert_address(conn, store.address)
            row = conn.execute(
                INSERT_STORE,
                (store.name, address_id, store.area, store.status),
            ).fetchone()
            store_ids.append(row["store_id"])

        for product in catalog.products:
            conn.execute(
                INSERT_PRODUCT,
                (
                    store_ids[product.store_index],
                    category_ids[product.category_index],
                    product.name,
                    product.price,
                    product.is_available,
                ),
            )

        for driver in catalog.drivers:
            conn.execute(
                INSERT_DRIVER,
                (driver.name, driver.license_status, driver.status),
            )


def _insert_address(conn: psycopg.Connection, address) -> int:
    row = conn.execute(
        INSERT_ADDRESS,
        (
            address.street,
            address.number,
            address.neighbourhood,
            address.city,
            address.state,
            address.zip_code,
        ),
    ).fetchone()
    return row["address_id"]


def insert_order(conn: psycopg.Connection, draft: OrderDraft) -> int | None:
    """Insert an order and its items together. On failure, roll back and log."""
    try:
        with conn.transaction():
            row = conn.execute(
                INSERT_ORDER,
                (
                    draft.customer_id,
                    draft.store_id,
                    draft.delivery_address_id,
                    draft.status,
                    draft.subtotal,
                    draft.delivery_fee,
                    draft.total,
                ),
            ).fetchone()
            order_id = row["order_id"]
            for item in draft.items:
                conn.execute(
                    INSERT_ORDER_ITEM,
                    (order_id, item.product_id, item.quantity, item.unit_price),
                )
            return order_id
    except Exception:
        logger.exception(
            "rolled back order for customer %s at store %s",
            draft.customer_id,
            draft.store_id,
        )
        return None


@dataclass(frozen=True)
class OpenOrder:
    order_id: int
    status: str
    delivery_id: int | None
    delivery_status: str | None
    driver_id: int | None


@dataclass(frozen=True)
class AppliedStep:
    delivery_id: int | None


def load_customers(conn: psycopg.Connection) -> tuple[CustomerRef, ...]:
    rows = conn.execute(SELECT_CUSTOMERS).fetchall()
    return tuple(
        CustomerRef(customer_id=row["customer_id"], address_id=row["address_id"])
        for row in rows
    )


def load_products_by_store(
    conn: psycopg.Connection,
) -> dict[int, tuple[ProductChoice, ...]]:
    grouped: dict[int, list[ProductChoice]] = defaultdict(list)
    for row in conn.execute(SELECT_OPEN_PRODUCTS).fetchall():
        grouped[row["store_id"]].append(
            ProductChoice(product_id=row["product_id"], price=row["price"])
        )
    return {store_id: tuple(choices) for store_id, choices in grouped.items()}


def load_available_driver_ids(conn: psycopg.Connection) -> list[int]:
    rows = conn.execute(SELECT_AVAILABLE_DRIVERS).fetchall()
    return [row["driver_id"] for row in rows]


def load_open_orders(conn: psycopg.Connection) -> tuple[OpenOrder, ...]:
    rows = conn.execute(SELECT_OPEN_ORDERS).fetchall()
    return tuple(
        OpenOrder(
            order_id=row["order_id"],
            status=row["status"],
            delivery_id=row["delivery_id"],
            delivery_status=row["delivery_status"],
            driver_id=row["driver_id"],
        )
        for row in rows
    )


def apply_step(
    conn: psycopg.Connection,
    *,
    order_id: int,
    delivery_id: int | None,
    plan: StepPlan,
    assign_driver_id: int | None,
    release_driver_id: int | None,
) -> AppliedStep | None:
    """Apply one planned step. On failure, roll back and log."""
    try:
        with conn.transaction():
            conn.execute(UPDATE_ORDER_STATUS, (plan.order_status, order_id))
            current_delivery_id = delivery_id
            if plan.create_delivery:
                row = conn.execute(INSERT_DELIVERY, (order_id,)).fetchone()
                current_delivery_id = row["delivery_id"]
            if plan.delivery_status == "assigned":
                conn.execute(
                    UPDATE_DELIVERY_ASSIGNED,
                    (assign_driver_id, current_delivery_id),
                )
                conn.execute(UPDATE_DRIVER_STATUS, ("on_delivery", assign_driver_id))
            elif plan.delivery_status == "picked_up":
                conn.execute(UPDATE_DELIVERY_PICKED_UP, (current_delivery_id,))
            elif plan.delivery_status == "delivered":
                conn.execute(UPDATE_DELIVERY_DELIVERED, (current_delivery_id,))
                conn.execute(UPDATE_DRIVER_STATUS, ("available", release_driver_id))
            elif plan.delivery_status == "cancelled":
                conn.execute(UPDATE_DELIVERY_CANCELLED, (current_delivery_id,))
                if plan.release_driver:
                    conn.execute(
                        UPDATE_DRIVER_STATUS,
                        ("available", release_driver_id),
                    )
            return AppliedStep(delivery_id=current_delivery_id)
    except Exception:
        logger.exception("rolled back step for order %s", order_id)
        return None
