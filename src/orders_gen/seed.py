"""Load a generated catalog into Postgres."""

from __future__ import annotations

import logging

import psycopg

from orders_gen.build import build_catalog
from orders_gen.db import insert_catalog

logger = logging.getLogger(__name__)


def seed(
    conn: psycopg.Connection,
    *,
    customers: int,
    stores: int,
    products_per_store: int,
    drivers: int,
    seed: int,
) -> None:
    catalog = build_catalog(
        customers=customers,
        stores=stores,
        products_per_store=products_per_store,
        drivers=drivers,
        seed=seed,
    )
    insert_catalog(conn, catalog)
    logger.info(
        "seeded %s customers, %s stores, %s products, %s drivers",
        len(catalog.customers),
        len(catalog.stores),
        len(catalog.products),
        len(catalog.drivers),
    )
