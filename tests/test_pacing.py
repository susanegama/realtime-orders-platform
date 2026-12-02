import random

import pytest

from orders_gen.lifecycle import DWELL_TICKS, dwell_ticks
from orders_gen.simulate import pace


@pytest.mark.parametrize("status", sorted(DWELL_TICKS))
def test_dwell_stays_inside_its_range(status):
    low, high = DWELL_TICKS[status]
    rng = random.Random(42)
    values = {dwell_ticks(rng, status) for _ in range(500)}
    assert min(values) >= low
    assert max(values) <= high
    assert len(values) > 1


@pytest.mark.parametrize("status", ["delivered", "cancelled"])
def test_terminal_status_has_no_dwell(status):
    with pytest.raises(ValueError):
        dwell_ticks(random.Random(42), status)


def test_full_order_takes_at_least_the_sum_of_minimum_dwells():
    assert sum(low for low, _ in DWELL_TICKS.values()) >= 10


def test_pace_sleeps_until_the_next_tick_deadline():
    slept = []
    pace(start=100.0, tick=0, clock=lambda: 100.3, sleep=slept.append)
    assert slept == [pytest.approx(0.7)]


def test_pace_does_not_drift_after_a_slow_tick():
    slept = []
    # Tick 4 should end at 105.0. Work ran late, so there is no sleep at all.
    pace(start=100.0, tick=4, clock=lambda: 105.2, sleep=slept.append)
    assert slept == []
