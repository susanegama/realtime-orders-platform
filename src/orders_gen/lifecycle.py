"""Order and delivery transitions.

The forward path lives in one dictionary. ``transition`` is the only way to
move: any skip, step backward, or move out of a terminal status raises
ValueError. Nothing in this module talks to the database.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

# The only legal forward step from each non-terminal, non-cancelled status.
TRANSITIONS: dict[str, str] = {
    "placed": "confirmed",
    "confirmed": "preparing",
    "preparing": "ready",
    "ready": "out_for_delivery",
    "out_for_delivery": "delivered",
}

CANCEL_RATE_PERCENT = 5
_CANCEL_BEFORE = "out_for_delivery"

# How many ticks an order stays in each status before its next step,
# as an inclusive (min, max) range. One tick is one second in --realtime
# mode, so a full order takes roughly 15 to 45 seconds.
DWELL_TICKS: dict[str, tuple[int, int]] = {
    "placed": (2, 5),
    "confirmed": (1, 3),
    "preparing": (5, 15),
    "ready": (2, 6),
    "out_for_delivery": (5, 15),
}


def status_chain() -> tuple[str, ...]:
    """Return the forward path, including the final status."""
    incoming = set(TRANSITIONS.values())
    starts = [status for status in TRANSITIONS if status not in incoming]
    if len(starts) != 1:
        raise RuntimeError("order lifecycle must be a single chain")
    chain = [starts[0]]
    while chain[-1] in TRANSITIONS:
        chain.append(TRANSITIONS[chain[-1]])
    return tuple(chain)


def cancellable_statuses() -> tuple[str, ...]:
    """Statuses from which an order may still be cancelled."""
    chain = status_chain()
    return chain[: chain.index(_CANCEL_BEFORE)]


def transition(current: str, target: str) -> str:
    """Return ``target`` when the step is legal. Otherwise raise ValueError."""
    if current not in TRANSITIONS:
        raise ValueError(f"illegal transition {current!r} -> {target!r}")
    if target == "cancelled":
        if current not in cancellable_statuses():
            raise ValueError(f"illegal transition {current!r} -> {target!r}")
        return target
    if TRANSITIONS[current] != target:
        raise ValueError(f"illegal transition {current!r} -> {target!r}")
    return target


def next_target(current: str, cancel_at: str | None) -> str | None:
    """Next status for one step, or None when the order is already finished."""
    if current not in TRANSITIONS:
        return None
    if cancel_at is not None and current == cancel_at:
        return "cancelled"
    return TRANSITIONS[current]


def dwell_ticks(rng: random.Random, status: str) -> int:
    """Ticks to wait in ``status`` before the next step.

    Terminal statuses have no next step, so asking for them raises ValueError.
    """
    if status not in DWELL_TICKS:
        raise ValueError(f"no dwell time for status {status!r}")
    low, high = DWELL_TICKS[status]
    return rng.randint(low, high)


def cancellation_status(
    rng: random.Random,
    *,
    earliest: str = "placed",
) -> str | None:
    """Status at which an order cancels, or None.

    About 5% of orders cancel, and only before ``out_for_delivery``.
    ``earliest`` drops cancel points the order has already passed.
    """
    if rng.randrange(100) >= CANCEL_RATE_PERCENT:
        return None
    chain = status_chain()
    start = chain.index(earliest)
    options = [
        status
        for status in cancellable_statuses()
        if chain.index(status) >= start
    ]
    if not options:
        return None
    return rng.choice(options)


@dataclass(frozen=True)
class DeliveryState:
    delivery_id: int | None = None
    status: str | None = None
    driver_id: int | None = None


@dataclass(frozen=True)
class StepPlan:
    """Side effects of one legal order transition. Still no I/O."""

    order_status: str
    create_delivery: bool = False
    delivery_status: str | None = None
    assign_driver: bool = False
    release_driver: bool = False
    stamp: str | None = None


def plan_transition(
    current: str,
    target: str,
    delivery: DeliveryState,
) -> StepPlan:
    """Describe the delivery and driver changes that go with ``target``."""
    transition(current, target)
    if target == "confirmed":
        if delivery.delivery_id is not None:
            raise ValueError("confirmed order already has a delivery")
        return StepPlan(
            order_status=target,
            create_delivery=True,
            delivery_status="pending",
        )
    if target == "preparing":
        return StepPlan(order_status=target)
    if target == "ready":
        return StepPlan(
            order_status=target,
            delivery_status="assigned",
            assign_driver=True,
            stamp="assigned_at",
        )
    if target == "out_for_delivery":
        return StepPlan(
            order_status=target,
            delivery_status="picked_up",
            stamp="picked_up_at",
        )
    if target == "delivered":
        if delivery.driver_id is None:
            raise ValueError("delivered order has no driver")
        return StepPlan(
            order_status=target,
            delivery_status="delivered",
            release_driver=True,
            stamp="delivered_at",
        )
    if target == "cancelled":
        has_delivery = delivery.delivery_id is not None
        return StepPlan(
            order_status=target,
            delivery_status="cancelled" if has_delivery else None,
            release_driver=delivery.driver_id is not None,
        )
    raise ValueError(f"unhandled transition target {target!r}")
