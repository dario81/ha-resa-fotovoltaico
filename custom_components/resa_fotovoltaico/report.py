"""Months and years, from the hours of the meters. This file does not use Home Assistant."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime

from .calc import (
    Flow,
    Trade,
    dedicated_withdrawal,
    net_metering,
    price_on,
    share_out,
    time_band,
    total,
)

type Prices = tuple[float, float, float]  # of F1, F2 and F3


@dataclass(slots=True)
class Month:
    """One month."""

    flow: Flow
    savings: float = 0.0
    tariff_estimated: bool = False
    bought: float = 0.0  # market value of the imported energy
    sold: float = 0.0  # market value of the exported energy
    market_estimated: bool = False
    wrong_kwh: float = 0.0  # energy of the hours in which the meters do not agree
    gse: float | None = None


@dataclass(slots=True)
class Year:
    """One calendar year."""

    flow: Flow
    savings: float
    gse: float | None  # what counts: paid if known, otherwise estimated
    estimate: float | None
    advances: float | None = None
    balance: float | None = None
    settled: bool = False
    estimated: bool = False  # some price or rate is not the final one


@dataclass(slots=True)
class Market:
    """Market prices in €/kWh: by hour if available, otherwise by month."""

    zonal: Mapping[float, float] = field(default_factory=dict)  # by UTC timestamp
    national: Mapping[float, float] = field(default_factory=dict)
    months: Mapping[tuple[int, int], float] = field(default_factory=dict)
    # Months of which only some hours are known: their average stands for the others
    averages: Mapping[tuple[int, int], float] = field(default_factory=dict)

    def at(self, stamp: float, month: tuple[int, int]) -> tuple[float, float, bool]:
        """Return the national and zonal prices, and whether they are estimates."""
        if (zonal := self.zonal.get(stamp)) is not None:
            return self.national.get(stamp, zonal), zonal, False
        if (price := self.months.get(month)) is not None:
            return price, price, False
        known = {**self.averages, **self.months}
        earlier = [other for other in known if other <= month]
        price = known[max(earlier) if earlier else min(known)]
        return price, price, True

    def completed(self, month_of: Mapping[float, tuple[int, int]]) -> Market:
        """Add the average of the hours for the months that have no price of their own."""
        sums: dict[tuple[int, int], list[float]] = {}
        for stamp, price in self.zonal.items():
            if (month := month_of.get(stamp)) and month not in self.months:
                sums.setdefault(month, []).append(price)
        averages = {month: sum(prices) / len(prices) for month, prices in sums.items()}
        return Market(self.zonal, self.national, self.months, averages)


def build_months(
    hours: Iterable[tuple[float, datetime, Flow]],
    tariffs: Mapping[date, Prices],
    market: Market,
) -> dict[tuple[int, int], Month]:
    """Add up the hours. Each one has its UTC timestamp, local time and energy."""
    hours = list(hours)
    market = market.completed(
        {stamp: (local.year, local.month) for stamp, local, _ in hours}
    )
    has_market = bool(market.months or market.averages)
    flows: dict[tuple[int, int], list[Flow]] = {}
    months: dict[tuple[int, int], Month] = {}
    tariff_of: dict[date, tuple[Prices, bool]] = {}
    for stamp, local, flow in hours:
        key, day = (local.year, local.month), local.date()
        month = months.setdefault(key, Month(flow))
        flows.setdefault(key, []).append(flow)
        if day not in tariff_of:
            tariff_of[day] = price_on(day, tariffs)
        prices, guessed = tariff_of[day]
        month.savings += flow.not_bought * prices[time_band(local) - 1]
        month.tariff_estimated |= guessed
        if not flow.is_plausible:
            month.wrong_kwh -= flow.consumed
        if has_market:
            national, zonal, guessed = market.at(stamp, key)
            month.bought += flow.imported * national
            month.sold += flow.exported * zonal
            month.market_estimated |= guessed
    for key, month in months.items():
        month.flow = total(flows[key])
    return dict(sorted(months.items()))


@dataclass(frozen=True, slots=True)
class Contract:
    """What is needed to compute what the GSE pays."""

    kind: str  # net_metering, dedicated_withdrawal or none
    flat_rates: Mapping[int, float] = field(default_factory=dict)
    keep_credit: bool = False
    minimum_price: float | None = None

    def flat_rate(self, year: int) -> tuple[float, bool]:
        """Return the rate of a year, or the closest known one."""
        if year in self.flat_rates:
            return self.flat_rates[year], False
        return self.flat_rates[
            min(self.flat_rates, key=lambda y: (abs(y - year), y))
        ], True


def build_years(
    months: Mapping[tuple[int, int], Month],
    contract: Contract,
    payments: Mapping[int, tuple[float, float | None]],
    has_market: bool,
    incomplete: frozenset[int] = frozenset(),
) -> dict[int, Year]:
    """Compute the years, and write in each month its part of what the GSE pays.

    The payments are the advances and the final balance, if it was already paid. They are
    not used for incomplete years, in which part of the energy was not measured.
    """
    years: dict[int, Year] = {}
    credit = 0.0
    for number in sorted({year for year, _ in months}):
        own = [month for (year, _), month in months.items() if year == number]
        flow = total(month.flow for month in own)
        year = Year(flow, sum(month.savings for month in own), None, None)
        year.estimated = any(m.tariff_estimated or m.market_estimated for m in own)
        years[number] = year
        rate = 0.0
        if contract.kind == "none":
            continue
        if has_market:
            if contract.kind == "net_metering":
                rate, guessed = contract.flat_rate(number)
                year.estimated |= guessed
                result = net_metering([_trade(month) for month in own], rate, credit)
                year.estimate = result.contribution
                if contract.keep_credit:
                    credit += result.surplus - result.credit_used
                else:
                    year.estimate += result.surplus
            else:
                year.estimate = dedicated_withdrawal(
                    [(m.flow.exported, _trade(m).zonal_price) for m in own],
                    contract.minimum_price,
                )
        year.gse = year.estimate
        if number in payments and number not in incomplete:
            year.advances, year.balance = payments[number]
            if year.balance is not None:
                year.gse = year.advances + year.balance
                year.settled = True
        if year.gse is not None:
            weights = [month.sold + rate * month.flow.exported for month in own]
            if not has_market:
                weights = [month.flow.exported for month in own]
            for month, part in zip(own, share_out(year.gse, weights), strict=True):
                month.gse = part
    return years


def _trade(month: Month) -> Trade:
    """Return the exchanges of a month at their average prices."""
    flow = month.flow
    return Trade(
        imported=flow.imported,
        exported=flow.exported,
        national_price=month.bought / flow.imported if flow.imported else 0.0,
        zonal_price=month.sold / flow.exported if flow.exported else 0.0,
    )
