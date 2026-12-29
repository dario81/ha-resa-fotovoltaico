"""What a photovoltaic system is worth. This file does not use Home Assistant."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

# Below this, a negative consumption is only the meters not being read at the same instant
TOLERANCE_KWH = 0.05


@dataclass(frozen=True, slots=True)
class Flow:
    """Energy of one period, in kWh. Without a battery the last two stay at zero."""

    produced: float
    exported: float
    imported: float
    charged: float = 0.0
    discharged: float = 0.0
    # Some hybrid inverters report the production after the battery: already without
    # what was charged and with what was discharged
    after_battery: bool = False

    @property
    def not_bought(self) -> float:
        """Energy that did not have to be bought.

        Negative when the battery charges from the grid: it was bought in that hour and
        saves in the hour it is used. It is not limited to zero, or the totals would grow.
        """
        battery = 0.0 if self.after_battery else self.discharged - self.charged
        return self.produced - self.exported + battery

    @property
    def consumed(self) -> float:
        """Energy used by the house."""
        return self.not_bought + self.imported

    @property
    def is_plausible(self) -> bool:
        """Tell if the meters agree: a house cannot consume less than nothing."""
        return self.consumed >= -TOLERANCE_KWH


def total(flows: Iterable[Flow]) -> Flow:
    """Add up the periods."""
    flows = list(flows)
    if len({flow.after_battery for flow in flows}) > 1:
        raise ValueError("The periods measure the production in different ways")
    return Flow(
        produced=sum(flow.produced for flow in flows),
        exported=sum(flow.exported for flow in flows),
        imported=sum(flow.imported for flow in flows),
        charged=sum(flow.charged for flow in flows),
        discharged=sum(flow.discharged for flow in flows),
        after_battery=bool(flows) and flows[0].after_battery,
    )


def savings(periods: Iterable[tuple[Flow, float]]) -> float:
    """Return the euros not spent, from each period and its price in €/kWh.

    With time bands or a battery that charges from the grid, the periods must be hours.
    """
    return sum(flow.not_bought * price for flow, price in periods)


def self_sufficiency(flow: Flow) -> float | None:
    """Return the part of the consumption that was not bought, from 0 to 1."""
    if flow.consumed <= 0:
        return None
    return min(1.0, max(0.0, flow.not_bought / flow.consumed))


def self_consumption(flow: Flow) -> float | None:
    """Return the part of the production that was not exported, from 0 to 1.

    What the battery loses counts as not exported.
    """
    if flow.produced <= 0:
        return None
    return min(1.0, max(0.0, 1 - flow.exported / flow.produced))


# --- Purchase price -----------------------------------------------------------------


def price_on(day: date, history: Mapping[date, float]) -> tuple[float, bool]:
    """Return the price valid on a day, and whether it is only an estimate.

    The history gives the day each price started. Before the first one, that is used.
    """
    if not history:
        raise ValueError("No price")
    started = [start for start in history if start <= day]
    if started:
        return history[max(started)], False
    return history[min(history)], True


def easter(year: int) -> date:
    """Return Easter Sunday (Gregorian calendar, anonymous algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    month, day = divmod(h + k - 7 * m + 114, 31)
    return date(year, month, day + 1)


_HOLIDAYS = {
    (1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26),
}  # fmt: skip


def time_band(local: datetime) -> int:
    """Return the Italian time band, 1 to 3, of an hour given in local time."""
    day = local.date()
    holiday = (day.month, day.day) in _HOLIDAYS or day == easter(day.year) + timedelta(
        days=1
    )
    if day.weekday() == 6 or holiday or not 7 <= local.hour < 23:
        return 3
    if day.weekday() == 5 or not 8 <= local.hour < 19:
        return 2
    return 1


# --- What the GSE pays ----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Trade:
    """Energy exchanged with the grid in one period, and its market prices in €/kWh."""

    imported: float
    exported: float
    national_price: float
    zonal_price: float


@dataclass(frozen=True, slots=True)
class NetMetering:
    """A calendar year of "scambio sul posto", in euros."""

    contribution: float
    surplus: float
    credit_used: float = 0.0


def net_metering(
    trades: Iterable[Trade], flat_rate: float, credit: float = 0.0
) -> NetMetering:
    """Return the contribution of a calendar year: CS = min(OE; CEi) + CUSf * ES.

    For low and medium voltage, article 7 of the TISP (ARERA 570/2012/R/efr). The flat rate
    is in €/kWh. The credit is what remains of previous years, for those who do not have the
    surplus paid out: it only fills the gap when the exported energy is worth less than the
    imported one.
    """
    trades = list(trades)
    bought = sum(trade.imported * trade.national_price for trade in trades)
    sold = sum(trade.exported * trade.zonal_price for trade in trades)
    exchanged = min(
        sum(trade.imported for trade in trades), sum(trade.exported for trade in trades)
    )
    credit_used = min(credit, max(0.0, bought - sold))
    return NetMetering(
        contribution=min(bought, sold + credit_used) + flat_rate * exchanged,
        surplus=max(0.0, sold - bought),
        credit_used=credit_used,
    )


def dedicated_withdrawal(
    sales: Iterable[tuple[float, float]], minimum_price: float | None = None
) -> float:
    """Return what "ritiro dedicato" pays, from each period's exported kWh and its €/kWh.

    With a guaranteed minimum price, the larger of the two totals is paid.
    """
    sales = list(sales)
    market = sum(exported * price for exported, price in sales)
    if minimum_price is None:
        return market
    return max(market, minimum_price * sum(exported for exported, _ in sales))


def share_out(amount: float, weights: Sequence[float]) -> list[float]:
    """Split a real payment over the months, in proportion to their estimates."""
    whole = sum(weights)
    if whole <= 0:
        return [amount / len(weights)] * len(weights) if weights else []
    return [amount * weight / whole for weight in weights]
