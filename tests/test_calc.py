"""Calculations, on invented systems."""

from datetime import date, datetime, timedelta
import random

import pytest

from custom_components.resa_fotovoltaico.calc import (
    Flow,
    Trade,
    dedicated_withdrawal,
    easter,
    net_metering,
    price_on,
    savings,
    self_consumption,
    self_sufficiency,
    share_out,
    time_band,
    total,
)

NEAR = pytest.approx


def simulate(hours, capacity=0.0, night_charge=False, efficiency=0.9, seed=1):
    """Follow the energy hour by hour. Return the meters, the consumption and what is left."""
    rng, stored, flows, loads = random.Random(seed), 0.0, [], []
    for hour in range(hours):
        clock = hour % 24
        sun = max(0.0, 3 - abs(clock - 12) * 0.5) * rng.random()
        load = 0.2 + rng.random() * (1.5 if clock > 17 else 0.4)
        charge = min(max(0.0, sun - load), (capacity - stored) / efficiency)
        if night_charge and clock < 5:
            charge = min(1.0, (capacity - stored) / efficiency)
        discharge = 0.0 if charge else min(stored, max(0.0, load - sun))
        stored += charge * efficiency - discharge
        grid = load + charge - sun - discharge
        flows.append(Flow(sun, max(0.0, -grid), max(0.0, grid), charge, discharge))
        loads.append(load)
    return flows, loads, stored


@pytest.mark.parametrize(("capacity", "night"), [(0, False), (5, False), (5, True)])
def test_simulated_house(capacity, night):
    """The meters give back the real consumption, and the savings match the two bills."""
    flows, loads, _ = simulate(24 * 60, capacity, night)
    prices = [0.12 if hour % 24 < 7 else 0.30 for hour in range(len(flows))]
    assert [flow.consumed for flow in flows] == NEAR(loads)
    assert all(flow.is_plausible for flow in flows)
    without = sum(load * price for load, price in zip(loads, prices, strict=True))
    actual = sum(
        flow.imported * price for flow, price in zip(flows, prices, strict=True)
    )
    assert savings(zip(flows, prices, strict=True)) == NEAR(without - actual)
    if night:
        assert min(flow.not_bought for flow in flows) < 0


def test_battery_losses_do_not_save():
    day = Flow(produced=10, exported=3, imported=2, charged=4, discharged=3.6)
    assert day.not_bought == NEAR(6.6)
    assert day.consumed == NEAR(8.6)


def test_production_after_battery():
    """The two ways of measuring the production give the same result."""
    flows, _, _ = simulate(24 * 30, 5)
    for flow in flows:
        after = flow.produced - flow.charged + flow.discharged
        same = Flow(
            after, flow.exported, flow.imported, flow.charged, flow.discharged, True
        )
        assert same.not_bought == NEAR(flow.not_bought)


def test_wrong_setup_is_noticed():
    assert not Flow(produced=1, exported=3, imported=0).is_plausible
    assert Flow(produced=1, exported=1.02, imported=0).is_plausible


def test_total():
    flows, _, _ = simulate(48, 5)
    assert total(flows).not_bought == NEAR(sum(flow.not_bought for flow in flows))
    assert total([]) == Flow(0, 0, 0)
    with pytest.raises(ValueError):
        total([Flow(1, 0, 0), Flow(1, 0, 0, after_battery=True)])


def test_percentages():
    flow = Flow(produced=10, exported=4, imported=6)
    assert self_consumption(flow) == NEAR(0.6)
    assert self_sufficiency(flow) == NEAR(0.5)
    assert self_consumption(Flow(0, 0, 5)) is None
    assert self_sufficiency(Flow(0, 0, 5)) == 0
    assert self_sufficiency(Flow(0, 0, 0)) is None


def test_price_keeps_its_history():
    history = {date(2024, 1, 1): 0.30, date(2025, 7, 1): 0.20}
    assert price_on(date(2025, 6, 30), history) == (0.30, False)
    assert price_on(date(2025, 7, 1), history) == (0.20, False)
    assert price_on(date(2023, 5, 1), history) == (0.30, True)
    with pytest.raises(ValueError):
        price_on(date(2025, 1, 1), {})


def test_easter():
    for day in (
        date(2000, 4, 23),
        date(2024, 3, 31),
        date(2025, 4, 20),
        date(2026, 4, 5),
    ):
        assert easter(day.year) == day


@pytest.mark.parametrize(
    ("when", "band"),
    [
        ("2026-03-04 07:59", 2),
        ("2026-03-04 08:00", 1),
        ("2026-03-04 18:59", 1),
        ("2026-03-04 19:00", 2),
        ("2026-03-04 22:59", 2),
        ("2026-03-04 23:00", 3),
        ("2026-03-04 06:59", 3),
        ("2026-03-07 12:00", 2),  # Saturday
        ("2026-03-08 12:00", 3),  # Sunday
        ("2026-04-06 12:00", 3),  # Easter Monday
        ("2026-12-25 12:00", 3),
    ],
)
def test_time_band(when, band):
    assert time_band(datetime.fromisoformat(when)) == band


def test_time_bands_of_a_plain_week():
    """55 hours of F1 and 41 of F2, as published by ARERA."""
    start = datetime(2026, 3, 2)
    bands = [time_band(start + timedelta(hours=hour)) for hour in range(168)]
    assert [bands.count(band) for band in (1, 2, 3)] == [55, 41, 72]


def test_net_metering():
    """Imported 3000 kWh and exported 2000, at different prices."""
    year = net_metering(
        [Trade(2000, 500, 0.12, 0.11), Trade(1000, 1500, 0.10, 0.08)], 0.06
    )
    assert year.contribution == NEAR(0.11 * 500 + 0.08 * 1500 + 0.06 * 2000)
    assert year.surplus == 0


def test_net_metering_surplus_and_credit():
    rich = net_metering([Trade(1000, 3000, 0.10, 0.10)], 0.06)
    assert rich.contribution == NEAR(100 + 60)
    assert rich.surplus == NEAR(200)
    poor = net_metering([Trade(3000, 2000, 0.10, 0.10)], 0.06, credit=rich.surplus)
    assert poor.credit_used == NEAR(100)
    assert poor.contribution == NEAR(300 + 120)
    assert (
        net_metering([Trade(1000, 3000, 0.10, 0.10)], 0.06, credit=50).credit_used == 0
    )


def test_dedicated_withdrawal():
    sales = [(1000, 0.10), (1000, 0.02)]
    assert dedicated_withdrawal(sales) == NEAR(120)
    assert dedicated_withdrawal(sales, 0.05) == NEAR(120)
    assert dedicated_withdrawal(sales, 0.07) == NEAR(140)


def test_share_out():
    assert share_out(100, [1, 3]) == NEAR([25, 75])
    assert share_out(100, [0, 0]) == NEAR([50, 50])
    assert share_out(100, []) == []
