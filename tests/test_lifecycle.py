import pytest

from orders_gen.lifecycle import (
    TRANSITIONS,
    DeliveryState,
    cancellable_statuses,
    plan_transition,
    transition,
)


@pytest.mark.parametrize("current,target", list(TRANSITIONS.items()))
def test_valid_forward_steps(current, target):
    assert transition(current, target) == target


def test_full_path_reaches_delivered():
    status = "placed"
    for target in (
        "confirmed",
        "preparing",
        "ready",
        "out_for_delivery",
        "delivered",
    ):
        status = transition(status, target)
    assert status == "delivered"


def test_skip_raises():
    with pytest.raises(ValueError, match="placed"):
        transition("placed", "preparing")


def test_backwards_raises():
    with pytest.raises(ValueError, match="preparing"):
        transition("preparing", "placed")


@pytest.mark.parametrize(
    "current,target",
    [
        ("cancelled", "placed"),
        ("cancelled", "confirmed"),
        ("cancelled", "cancelled"),
        ("delivered", "placed"),
        ("delivered", "cancelled"),
        ("delivered", "delivered"),
    ],
)
def test_terminal_status_raises(current, target):
    with pytest.raises(ValueError, match=current):
        transition(current, target)


@pytest.mark.parametrize("current", ["placed", "confirmed", "preparing", "ready"])
def test_cancel_before_out_for_delivery(current):
    assert current in cancellable_statuses()
    assert transition(current, "cancelled") == "cancelled"


def test_cancel_from_out_for_delivery_raises():
    with pytest.raises(ValueError):
        transition("out_for_delivery", "cancelled")


def test_confirmed_creates_a_pending_delivery_without_a_driver():
    plan = plan_transition("placed", "confirmed", DeliveryState())
    assert plan.create_delivery is True
    assert plan.delivery_status == "pending"
    assert plan.assign_driver is False
    assert plan.release_driver is False


def test_ready_assigns_a_driver():
    plan = plan_transition(
        "preparing",
        "ready",
        DeliveryState(delivery_id=1, status="pending"),
    )
    assert plan.assign_driver is True
    assert plan.delivery_status == "assigned"
    assert plan.stamp == "assigned_at"
    assert plan.release_driver is False


def test_out_for_delivery_picks_up():
    plan = plan_transition(
        "ready",
        "out_for_delivery",
        DeliveryState(delivery_id=1, status="assigned", driver_id=7),
    )
    assert plan.delivery_status == "picked_up"
    assert plan.stamp == "picked_up_at"
    assert plan.release_driver is False


def test_delivered_frees_the_driver():
    plan = plan_transition(
        "out_for_delivery",
        "delivered",
        DeliveryState(delivery_id=1, status="picked_up", driver_id=7),
    )
    assert plan.delivery_status == "delivered"
    assert plan.stamp == "delivered_at"
    assert plan.release_driver is True


def test_cancel_with_a_driver_frees_them_and_cancels_the_delivery():
    plan = plan_transition(
        "ready",
        "cancelled",
        DeliveryState(delivery_id=1, status="assigned", driver_id=7),
    )
    assert plan.order_status == "cancelled"
    assert plan.delivery_status == "cancelled"
    assert plan.release_driver is True


def test_cancel_before_confirm_has_no_delivery():
    plan = plan_transition("placed", "cancelled", DeliveryState())
    assert plan.delivery_status is None
    assert plan.release_driver is False
