"""Months and years, without Home Assistant."""

from datetime import UTC, date, datetime, timedelta

import pytest

from custom_components.resa_fotovoltaico.calc import Flow
from custom_components.resa_fotovoltaico.report import (
    Contract,
    Market,
    build_months,
    build_years,
)

NEAR = pytest.approx
TARIFFS = {date(2024, 1, 1): (0.30, 0.20, 0.10)}
SSP = Contract("net_metering", {2024: 0.06})


def hours(first, count, flow):
    """Repeat the same energy. UTC stands for the local time here."""
    moment = first.replace(tzinfo=UTC)
    return [
        ((moment + timedelta(hours=n)).timestamp(), moment + timedelta(hours=n), flow)
        for n in range(count)
    ]


def test_bands_and_prices_change_during_the_month():
    tariffs = {**TARIFFS, date(2024, 1, 3): (1.0, 1.0, 1.0)}
    day = hours(datetime(2024, 1, 2), 48, Flow(2, 1, 0))
    (month,) = build_months(day, tariffs, Market()).values()
    assert month.savings == NEAR(11 * 0.30 + 5 * 0.20 + 8 * 0.10 + 24)
    assert not month.tariff_estimated
    assert month.gse is None


def test_market_sources():
    """The hour first, then the month, then the closest month as an estimate."""
    day = hours(datetime(2024, 1, 31, 22), 4, Flow(1, 1, 1))
    first = day[0][0]
    market = Market({first: 0.05}, {first: 0.07}, {(2024, 1): 0.10})
    january, february = build_months(day, TARIFFS, market).values()
    assert january.sold == NEAR(0.05 + 0.10)
    assert january.bought == NEAR(0.07 + 0.10)
    assert not january.market_estimated
    assert february.sold == NEAR(0.20)
    assert february.market_estimated


def test_missing_hours_use_the_average_of_the_month():
    day = hours(datetime(2024, 1, 1), 3, Flow(1, 1, 1))
    market = Market({day[0][0]: 0.04, day[1][0]: 0.06})
    (month,) = build_months(day, TARIFFS, market).values()
    assert month.sold == NEAR(0.15)
    assert month.market_estimated


def year_of(contract, payments, market=True, **kwargs):
    """Return the months and years of two invented months."""
    data = [
        *hours(datetime(2024, 1, 1), 100, Flow(1, 0.5, 3)),
        *hours(datetime(2024, 6, 1), 100, Flow(3, 2, 1)),
    ]
    prices = Market(months={(2024, 1): 0.10, (2024, 6): 0.08} if market else {})
    months = build_months(data, TARIFFS, prices)
    years = build_years(months, contract, payments, market, **kwargs)
    return list(months.values()), years[2024]


def test_estimated_year():
    months, year = year_of(SSP, {})
    assert year.estimate == NEAR(0.10 * 50 + 0.08 * 200 + 0.06 * 250)
    assert year.gse == year.estimate
    assert not year.settled
    assert [month.gse for month in months] == NEAR([5 + 3, 16 + 12])


def test_paid_year():
    months, year = year_of(SSP, {2024: (10, 40)})
    assert year.gse == 50
    assert year.settled
    assert year.estimate == NEAR(36)
    assert sum(month.gse for month in months) == NEAR(50)


def test_payments_without_market_prices():
    months, year = year_of(SSP, {2024: (10, 40)}, market=False)
    assert year.estimate is None
    assert [month.gse for month in months] == NEAR([10, 40])
    assert year_of(SSP, {2024: (10, None)}, market=False)[1].gse is None


def test_incomplete_year_ignores_payments():
    _, year = year_of(SSP, {2024: (10, 40)}, incomplete=frozenset({2024}))
    assert year.gse == NEAR(36)


def test_other_contracts():
    assert year_of(Contract("dedicated_withdrawal"), {})[1].gse == NEAR(21)
    with_minimum = Contract("dedicated_withdrawal", minimum_price=0.1)
    assert year_of(with_minimum, {})[1].gse == NEAR(25)
    assert year_of(Contract("none"), {})[1].gse is None


@pytest.mark.parametrize(("credit", "second"), [(False, 20 + 6), (True, 20 + 10 + 6)])
def test_surplus(credit, second):
    """The first year has a surplus of 10, the second one lacks 20."""
    data = [
        *hours(datetime(2024, 1, 1), 100, Flow(3, 2, 1)),
        *hours(datetime(2025, 1, 1), 100, Flow(3, 1, 2)),
    ]
    prices = Market(months={(2024, 1): 0.10, (2025, 1): 0.20})
    months = build_months(data, TARIFFS, prices)
    contract = Contract("net_metering", {2024: 0.06, 2025: 0.06}, keep_credit=credit)
    years = build_years(months, contract, {}, True)
    assert years[2024].gse == NEAR(10 + 6 + (0 if credit else 10))
    assert years[2025].gse == NEAR(second)


def test_unknown_flat_rate_uses_the_closest():
    contract = Contract("net_metering", {2024: 0.06, 2025: 0.07})
    assert contract.flat_rate(2026) == (0.07, True)
    assert contract.flat_rate(2020) == (0.06, True)
    assert contract.flat_rate(2025) == (0.07, False)
