"""Reads the statistics of the meters and the prices, and computes the report."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
import logging
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import (
    get_metadata,
    statistics_during_period,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import gme
from .calc import Flow
from .const import (
    CONF_ADVANCES,
    CONF_AFTER_BATTERY,
    CONF_BALANCE,
    CONF_CHARGED,
    CONF_CONTRACT,
    CONF_CUSTOMER,
    CONF_DISCHARGED,
    CONF_EXPORTED,
    CONF_F1,
    CONF_F2,
    CONF_F3,
    CONF_FROM,
    CONF_IMPORTED,
    CONF_MARKET,
    CONF_MINIMUM,
    CONF_NATIONAL_SENSOR,
    CONF_PRODUCED,
    CONF_SURPLUS,
    CONF_YEAR,
    CONF_ZONAL_SENSOR,
    CONF_ZONE,
    CONTRACT_NONE,
    CUSTOMER_HOME,
    DOMAIN,
    FLAT_RATES,
    MARKET_GME,
    MARKET_SENSOR,
    METERS,
    SUB_MARKET,
    SUB_PAYMENT,
    SUB_TARIFF,
    SURPLUS_CREDIT,
)
from .report import Contract, Market, Month, Prices, Year, build_months, build_years

_LOGGER = logging.getLogger(__name__)
_EVERY = timedelta(hours=1)
_BEGINNING = datetime(2000, 1, 1, tzinfo=UTC)
_REQUESTS = (
    3  # months of prices asked to the GME at each update, not to exceed its limits
)
_WRONG_SHARE = 0.05

type ResaEntry = ConfigEntry[ResaCoordinator]


@dataclass(slots=True)
class Report:
    """What the integration knows."""

    months: dict[tuple[int, int], Month] = field(default_factory=dict)
    years: dict[int, Year] = field(default_factory=dict)
    uses_gme: bool = False
    partial: tuple[int, int] | None = None  # first month, if it started late


def _store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, 1, f"{DOMAIN}.{entry_id}", private=True)


async def async_forget(hass: HomeAssistant, entry_id: str) -> None:
    """Delete the prices that were kept."""
    await _store(hass, entry_id).async_remove()
    ir.async_delete_issue(hass, DOMAIN, f"meters_{entry_id}")


class ResaCoordinator(DataUpdateCoordinator[Report]):
    """The report, updated every hour."""

    config_entry: ResaEntry

    def __init__(self, hass: HomeAssistant, entry: ResaEntry) -> None:
        """Initialize."""
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=_EVERY
        )
        self._prices: gme.HourPrices = {}
        self._failing = False
        self._refused = False
        self.uses_gme = _uses_gme(entry)
        self.contract = _contract(entry)

    async def _async_setup(self) -> None:
        """Load the prices already read, or delete them if the GME was turned off."""
        store = _store(self.hass, self.config_entry.entry_id)
        if not self.uses_gme:
            await store.async_remove()
            return
        zone = self.config_entry.options[CONF_ZONE].upper()
        saved = await store.async_load()
        if saved and saved["zone"] == zone:
            self._prices = {
                name: {int(stamp): price for stamp, price in hours.items()}
                for name, hours in saved["prices"].items()
            }

    async def _async_update_data(self) -> Report:
        """Compute everything again: the statistics of the past may have been corrected."""
        entry = self.config_entry
        needed = {name: entry.data.get(name, []) for name in METERS}
        ids = {meter for meters in needed.values() for meter in meters}
        rows = await self._statistics(ids, "change", {"energy": "kWh"})
        if missing := [
            name
            for name in (CONF_PRODUCED, CONF_EXPORTED, CONF_IMPORTED)
            if not any(rows.get(meter) for meter in needed[name])
        ]:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="no_statistics",
                translation_placeholders={
                    "meters": ", ".join(m for name in missing for m in needed[name])
                },
            )
        begin = max(
            min(rows[meter][0]["start"] for meter in needed[name] if rows.get(meter))
            for name in (CONF_PRODUCED, CONF_EXPORTED, CONF_IMPORTED)
        )
        hourly = await self._market(begin)
        report, wrong = await self.hass.async_add_executor_job(
            _compute, entry, rows, needed, begin, hourly, self.contract
        )
        self._report_meters(wrong)
        return report

    async def _statistics(
        self, ids: Iterable[str], kind: str, units: dict[str, str] | None = None
    ) -> dict[str, list[Any]]:
        return await get_instance(self.hass).async_add_executor_job(
            statistics_during_period,
            self.hass,
            _BEGINNING,
            None,
            set(ids),
            "hour",
            units,
            {kind},
        )

    async def _market(self, begin: float) -> Market:
        """Return the hourly prices of the chosen source."""
        options = self.config_entry.options
        if options[CONF_CONTRACT] == CONTRACT_NONE:
            return Market()
        if self.uses_gme:
            await self._read_gme(begin)
            return Market(
                self._prices.get(options[CONF_ZONE].upper(), {}),
                self._prices.get(gme.NATIONAL, {}),
            )
        if options[CONF_MARKET] != MARKET_SENSOR:
            return Market()
        zonal, national = (
            options.get(CONF_ZONAL_SENSOR),
            options.get(CONF_NATIONAL_SENSOR),
        )
        ids = {sensor for sensor in (zonal, national) if sensor}
        rows = await self._statistics(ids, "mean")
        metadata = await get_instance(self.hass).async_add_executor_job(
            lambda: get_metadata(self.hass, statistic_ids=ids)
        )

        def prices(sensor: str | None) -> dict[float, float]:
            if sensor not in metadata:
                return {}
            unit = metadata[sensor][1]["unit_of_measurement"] or ""
            scale = 1000 if "MWh" in unit else 1
            return {
                row["start"]: row["mean"] / scale
                for row in rows.get(sensor, [])
                if row.get("mean") is not None
            }

        return Market(prices(zonal), prices(national))

    async def _read_gme(self, begin: float) -> None:
        """Read the missing prices, a few months at a time and the most recent first."""
        today = dt_util.now(gme.ITALY).date()
        zone = self.config_entry.options[CONF_ZONE].upper()
        known = self._prices.get(zone, {})
        first = datetime.fromtimestamp(begin, gme.ITALY).date()
        wanted = [days for days in _months(first, today) if not _covered(known, *days)][
            -_REQUESTS:
        ]
        if not wanted or self._refused:
            return
        options = self.config_entry.options
        try:
            token = await gme.async_login(
                self.hass, options[CONF_USERNAME], options[CONF_PASSWORD]
            )
            for start, end in reversed(wanted):
                new = await gme.async_prices(self.hass, token, zone, start, end)
                for name, hours in new.items():
                    self._prices.setdefault(name, {}).update(hours)
        except gme.GmeAuthError as err:
            _LOGGER.warning("The GME refused the credentials: %s", err)
            self._refused = True  # do not insist with a wrong password
            self.config_entry.async_start_reauth(self.hass)
        except gme.GmeError as err:
            # The report goes on with the prices already known
            if not self._failing:
                _LOGGER.warning("Prices of the GME not updated: %s", err)
            self._failing = True
        else:
            self._failing = False
        await _store(self.hass, self.config_entry.entry_id).async_save(
            {"zone": zone, "prices": self._prices}
        )

    def _report_meters(self, wrong: float) -> None:
        """Tell the user when the chosen meters do not agree with each other."""
        issue = f"meters_{self.config_entry.entry_id}"
        if wrong < _WRONG_SHARE:
            ir.async_delete_issue(self.hass, DOMAIN, issue)
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="meters",
            translation_placeholders={"share": f"{wrong:.0%}"},
        )


def _months(first: date, last: date) -> list[tuple[date, date]]:
    """Split a period into calendar months."""
    result = []
    while first <= last:
        following = (first.replace(day=1) + timedelta(days=32)).replace(day=1)
        result.append((first, min(last, following - timedelta(days=1))))
        first = following
    return result


def _covered(known: dict[int, float], first: date, last: date) -> bool:
    """Tell if a period has all its prices, looking at the first hour of each day."""
    days = (last - first).days + 1
    return all(
        gme.hour_start(first + timedelta(days=day), 1) in known for day in range(days)
    )


def _uses_gme(entry: ResaEntry) -> bool:
    return entry.options[CONF_MARKET] == MARKET_GME


def _contract(entry: ResaEntry) -> Contract:
    options = entry.options
    return Contract(
        kind=options[CONF_CONTRACT],
        flat_rates=FLAT_RATES[options.get(CONF_CUSTOMER, CUSTOMER_HOME)],
        keep_credit=options.get(CONF_SURPLUS) == SURPLUS_CREDIT,
        minimum_price=options.get(CONF_MINIMUM),
    )


def _subentries(entry: ResaEntry, kind: str) -> list[dict[str, Any]]:
    return [
        dict(item.data)
        for item in entry.subentries.values()
        if item.subentry_type == kind
    ]


def _tariffs(entry: ResaEntry) -> dict[date, Prices]:
    result = {}
    for item in _subentries(entry, SUB_TARIFF):
        f1 = item[CONF_F1]
        f2 = item.get(CONF_F2, f1)
        result[date.fromisoformat(item[CONF_FROM])] = (f1, f2, item.get(CONF_F3, f2))
    return result


def _compute(
    entry: ResaEntry,
    rows: dict[str, list[Any]],
    needed: dict[str, list[str]],
    begin: float,
    hourly: Market,
    contract: Contract,
) -> tuple[Report, float]:
    """Compute the report, and which part of the production has meters that disagree."""
    energy: dict[float, dict[str, float]] = {}
    for name, meters in needed.items():
        for meter in meters:
            for row in rows.get(meter, []):
                if row["start"] >= begin and row.get("change") is not None:
                    hour = energy.setdefault(row["start"], {})
                    hour[name] = hour.get(name, 0.0) + row["change"]
    after = entry.data.get(CONF_AFTER_BATTERY, False)
    hours = [
        (
            stamp,
            dt_util.as_local(dt_util.utc_from_timestamp(stamp)),
            Flow(
                hour.get(CONF_PRODUCED, 0.0),
                hour.get(CONF_EXPORTED, 0.0),
                hour.get(CONF_IMPORTED, 0.0),
                hour.get(CONF_CHARGED, 0.0),
                hour.get(CONF_DISCHARGED, 0.0),
                after,
            ),
        )
        for stamp, hour in sorted(energy.items())
    ]
    written = {
        (int(item[CONF_YEAR]), month): item[str(month)]
        for item in _subentries(entry, SUB_MARKET)
        for month in range(1, 13)
        if item.get(str(month)) is not None
    }
    market = Market(hourly.zonal, hourly.national, written)
    months = build_months(hours, _tariffs(entry), market)
    payments = {
        int(item[CONF_YEAR]): (item.get(CONF_ADVANCES, 0.0), item.get(CONF_BALANCE))
        for item in _subentries(entry, SUB_PAYMENT)
    }
    # If the system already produced before the other meters existed, the first year is
    # not whole and its payments cannot be compared
    produced = min(
        rows[meter][0]["start"] for meter in needed[CONF_PRODUCED] if rows.get(meter)
    )
    start = dt_util.as_local(dt_util.utc_from_timestamp(begin))
    late = begin - produced > 2 * 86400 and (start.month, start.day) != (1, 1)
    incomplete = frozenset({start.year} if late else ())
    has_market = any(month.bought or month.sold for month in months.values())
    years = build_years(months, contract, payments, has_market, incomplete)
    recent = list(months.values())[-12:]
    whole = sum(month.flow.produced for month in recent)
    wrong = sum(month.wrong_kwh for month in recent) / whole if whole > 0 else 0.0
    partial = (start.year, start.month) if start.day > 1 else None
    uses_gme = bool(hourly.zonal) and _uses_gme(entry)
    return Report(months, years, uses_gme, partial), wrong
