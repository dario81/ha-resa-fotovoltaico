"""Sensors of the current month, the current year and the whole period."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .calc import self_consumption, self_sufficiency
from .const import CONTRACT_NET_METERING, CONTRACT_NONE, DOMAIN, GME_SOURCE
from .coordinator import Report, ResaCoordinator, ResaEntry
from .report import Month, Year

PARALLEL_UPDATES = 0
_EURO = "EUR"


@dataclass(frozen=True, kw_only=True)
class ResaDescription(SensorEntityDescription):
    """A sensor and how to compute it."""

    value: Callable[[Report, datetime], float | None]
    details: Callable[[Report, datetime], dict[str, Any]] | None = None
    period: str | None = None  # when it starts again from zero
    needs: tuple[str, ...] = ()  # contracts for which it exists


type _Part = Callable[[Month | Year], float | None]


def _of(period: str, part: _Part) -> Callable[[Report, datetime], float | None]:
    def value(report: Report, now: datetime) -> float | None:
        item: Month | Year | None
        if period == "month":
            item = report.months.get((now.year, now.month))
        else:
            item = report.years.get(now.year)
        return None if item is None else part(item)

    return value


def _worth(item: Month | Year) -> float:
    return item.savings + (item.gse or 0)


def _percent(ratio: Callable[[Any], float | None]) -> _Part:
    def part(item: Month | Year) -> float | None:
        value = ratio(item.flow)
        return None if value is None else value * 100

    return part


def _balance_year(report: Report, now: datetime) -> int | None:
    """Return the first recent year whose final balance was not paid yet."""
    for number in (now.year - 1, now.year):
        year = report.years.get(number)
        if year and not year.settled and year.estimate is not None:
            return number
    return None


def _balance(report: Report, now: datetime) -> float | None:
    if (number := _balance_year(report, now)) is None:
        return None
    year = report.years[number]
    return (year.estimate or 0) - (year.advances or 0)


def _all_time(report: Report, _: datetime) -> float:
    return sum(_worth(year) for year in report.years.values())


_GSE = (CONTRACT_NET_METERING, "dedicated_withdrawal")


def _describe() -> list[ResaDescription]:
    result = []
    for period in ("month", "year"):
        for key, part, needs in (
            ("savings", lambda item: item.savings, ()),
            ("gse", lambda item: item.gse, _GSE),
            ("worth", _worth, _GSE),
        ):
            result.append(
                ResaDescription(
                    key=f"{period}_{key}",
                    translation_key=f"{period}_{key}",
                    device_class=SensorDeviceClass.MONETARY,
                    state_class=SensorStateClass.TOTAL,
                    native_unit_of_measurement=_EURO,
                    suggested_display_precision=2,
                    value=_of(period, part),
                    period=period,
                    needs=needs,
                )
            )
        result.append(
            ResaDescription(
                key=f"{period}_not_bought",
                translation_key=f"{period}_not_bought",
                device_class=SensorDeviceClass.ENERGY,
                state_class=SensorStateClass.TOTAL,
                native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
                suggested_display_precision=1,
                value=_of(period, lambda item: item.flow.not_bought),
                period=period,
            )
        )
        for key, ratio in (
            ("self_consumption", self_consumption),
            ("self_sufficiency", self_sufficiency),
        ):
            result.append(
                ResaDescription(
                    key=f"{period}_{key}",
                    translation_key=f"{period}_{key}",
                    native_unit_of_measurement=PERCENTAGE,
                    suggested_display_precision=0,
                    value=_of(period, _percent(ratio)),
                )
            )
    result.append(
        ResaDescription(
            key="balance",
            translation_key="balance",
            device_class=SensorDeviceClass.MONETARY,
            native_unit_of_measurement=_EURO,
            suggested_display_precision=2,
            value=_balance,
            details=lambda report, now: {"year": _balance_year(report, now)},
            needs=(CONTRACT_NET_METERING,),
        )
    )
    result.append(
        ResaDescription(
            key="total",
            translation_key="total",
            device_class=SensorDeviceClass.MONETARY,
            state_class=SensorStateClass.TOTAL,
            native_unit_of_measurement=_EURO,
            suggested_display_precision=2,
            value=_all_time,
            details=lambda report, _: {
                "since": "{}-{:02}".format(*min(report.months)),
                "years": {
                    str(number): round(_worth(year), 2)
                    for number, year in report.years.items()
                },
            },
        )
    )
    return result


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ResaEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors that make sense for the contract."""
    coordinator = entry.runtime_data
    async_add_entities(
        ResaSensor(coordinator, description)
        for description in _describe()
        if not description.needs or coordinator.contract.kind in description.needs
    )


class ResaSensor(CoordinatorEntity[ResaCoordinator], SensorEntity):
    """A value of the report."""

    _attr_has_entity_name = True
    entity_description: ResaDescription

    def __init__(
        self, coordinator: ResaCoordinator, description: ResaDescription
    ) -> None:
        """Initialize."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )
        if coordinator.uses_gme and coordinator.contract.kind != CONTRACT_NONE:
            self._attr_attribution = GME_SOURCE

    @property
    def native_value(self) -> float | None:
        """Return the value."""
        value = self.entity_description.value(self.coordinator.data, dt_util.now())
        return None if value is None else round(value, 4)

    @property
    def last_reset(self) -> datetime | None:
        """Return when the month or the year started."""
        midnight = dt_util.start_of_local_day()
        match self.entity_description.period:
            case "month":
                return dt_util.start_of_local_day(midnight.date().replace(day=1))
            case "year":
                return dt_util.start_of_local_day(
                    midnight.date().replace(month=1, day=1)
                )
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the details."""
        if details := self.entity_description.details:
            return details(self.coordinator.data, dt_util.now())
        return None
