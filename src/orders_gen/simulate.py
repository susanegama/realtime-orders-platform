"""Advance time in ticks: new orders, then a step for each order that is due.

Each order waits a random number of ticks in every status (see
``lifecycle.DWELL_TICKS``) before it moves on. By default the loop does not
sleep, which is useful for tests and quick backfills. With ``realtime=True``
each tick lasts one wall-clock second, so ``now()`` timestamps spread out and
the database produces a steady stream of changes for CDC.
"""

from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction

import psycopg

from orders_gen.build import build_order
from orders_gen.db import (
    apply_step,
    insert_order,
    load_available_driver_ids,
    load_customers,
    load_open_orders,
    load_products_by_store,
)
from orders_gen.lifecycle import (
    DWELL_TICKS,
    DeliveryState,
    cancellation_status,
    dwell_ticks,
    next_target,
    plan_transition,
)

logger = logging.getLogger(__name__)

DWELL_STATUSES = frozenset(DWELL_TICKS)


@dataclass
class TrackedOrder:
    order_id: int
    status: str
    delivery_id: int | None
    delivery_status: str | None
    driver_id: int | None
    cancel_at: str | None
    next_tick: int = 0


def pace(
    start: float,
    tick: int,
    *,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Sleep until ``start + tick + 1`` seconds on ``clock``.

    Aiming at an absolute deadline, rather than sleeping one second after the
    work, keeps ticks from drifting when a tick's database work is slow.
    """
    remaining = start + tick + 1 - clock()
    if remaining > 0:
        sleep(remaining)


def simulate(
    conn: psycopg.Connection,
    *,
    orders_per_minute: int,
    duration_seconds: int,
    seed: int,
    realtime: bool = False,
) -> None:
    if orders_per_minute < 0 or duration_seconds < 0:
        raise ValueError("orders_per_minute and duration_seconds must be >= 0")
    rng = random.Random(seed)
    customers = load_customers(conn)
    products_by_store = load_products_by_store(conn)
    if not customers or not products_by_store:
        raise RuntimeError("seed customers, open stores, and products before simulate")

    available = load_available_driver_ids(conn)
    tracked = [
        TrackedOrder(
            order_id=row.order_id,
            status=row.status,
            delivery_id=row.delivery_id,
            delivery_status=row.delivery_status,
            driver_id=row.driver_id,
            cancel_at=cancellation_status(rng, earliest=row.status),
        )
        for row in load_open_orders(conn)
    ]
    store_ids = tuple(sorted(products_by_store))
    rate = Fraction(orders_per_minute, 60)
    bucket = Fraction(0)
    created = 0

    start = time.monotonic()
    ticks_run = 0
    try:
        for tick in range(duration_seconds):
            _advance_all(conn, rng, tracked, available, tick)
            bucket += rate
            while bucket >= 1:
                bucket -= 1
                if _create_order(
                    conn, rng, customers, products_by_store, store_ids, tracked, tick
                ):
                    created += 1
            ticks_run = tick + 1
            if realtime:
                pace(start, tick)
    except KeyboardInterrupt:
        logger.info("interrupted by user")

    logger.info(
        "ran %s ticks (%s), created %s orders, %s drivers still available",
        ticks_run,
        "realtime" if realtime else "fast",
        created,
        len(available),
    )


def _create_order(
    conn: psycopg.Connection,
    rng: random.Random,
    customers,
    products_by_store,
    store_ids: tuple[int, ...],
    tracked: list[TrackedOrder],
    tick: int,
) -> bool:
    customer = rng.choice(customers)
    store_id = rng.choice(store_ids)
    draft = build_order(
        customer_id=customer.customer_id,
        address_id=customer.address_id,
        store_id=store_id,
        products=products_by_store[store_id],
        rng=rng,
    )
    order_id = insert_order(conn, draft)
    if order_id is None:
        return False
    tracked.append(
        TrackedOrder(
            order_id=order_id,
            status=draft.status,
            delivery_id=None,
            delivery_status=None,
            driver_id=None,
            cancel_at=draft.cancel_at,
            next_tick=tick + dwell_ticks(rng, draft.status),
        )
    )
    return True


def _advance_all(
    conn: psycopg.Connection,
    rng: random.Random,
    tracked: list[TrackedOrder],
    available: list[int],
    tick: int,
) -> None:
    for order in list(tracked):
        if tick < order.next_tick:
            continue
        target = next_target(order.status, order.cancel_at)
        if target is None:
            continue
        if target == "ready" and not available:
            continue
        assign_driver_id = None
        try:
            if target == "ready":
                available.sort()
                assign_driver_id = available.pop(rng.randrange(len(available)))
            plan = plan_transition(
                order.status,
                target,
                DeliveryState(
                    delivery_id=order.delivery_id,
                    status=order.delivery_status,
                    driver_id=order.driver_id,
                ),
            )
        except Exception:
            logger.exception("could not plan a step for order %s", order.order_id)
            if assign_driver_id is not None:
                available.append(assign_driver_id)
            continue
        applied = apply_step(
            conn,
            order_id=order.order_id,
            delivery_id=order.delivery_id,
            plan=plan,
            assign_driver_id=assign_driver_id,
            release_driver_id=order.driver_id,
        )
        if applied is None:
            if assign_driver_id is not None:
                available.append(assign_driver_id)
            continue
        order.status = plan.order_status
        if plan.create_delivery:
            order.delivery_id = applied.delivery_id
            order.delivery_status = "pending"
            order.driver_id = None
        elif plan.delivery_status is not None:
            order.delivery_status = plan.delivery_status
        if assign_driver_id is not None:
            order.driver_id = assign_driver_id
        if plan.release_driver and order.driver_id is not None:
            available.append(order.driver_id)
            order.driver_id = None
        if order.status in DWELL_STATUSES:
            order.next_tick = tick + dwell_ticks(rng, order.status)
