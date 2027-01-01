"""Action that returns the report, for the card and for automations."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .calc import Flow, self_consumption, self_sufficiency
from .const import DOMAIN
from .coordinator import Report, ResaEntry

GET_REPORT = "get_report"
CONF_ENTRY = "config_entry_id"


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the action."""

    async def _get_report(call: ServiceCall) -> dict[str, Any]:
        entries = [
            entry
            for entry in hass.config_entries.async_entries(DOMAIN)
            if entry.state is ConfigEntryState.LOADED
            and call.data.get(CONF_ENTRY, entry.entry_id) == entry.entry_id
        ]
        if len(entries) != 1:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="choose_entry" if entries else "no_entry",
            )
        entry: ResaEntry = entries[0]
        return as_dict(entry.runtime_data.data)

    hass.services.async_register(
        DOMAIN,
        GET_REPORT,
        _get_report,
        schema=vol.Schema({vol.Optional(CONF_ENTRY): cv.string}),
        supports_response=SupportsResponse.ONLY,
    )


def as_dict(report: Report) -> dict[str, Any]:
    """Return the report as plain values."""
    now = dt_util.now()
    not_whole = {report.partial, (now.year, now.month)}
    return {
        "uses_gme": report.uses_gme,
        "months": [
            {
                "year": year,
                "month": number,
                "whole": (year, number) not in not_whole,
                **_energy(month.flow),
                "savings": round(month.savings, 2),
                "gse": _round(month.gse),
                "total": round(month.savings + (month.gse or 0), 2),
                "estimated": month.tariff_estimated
                or (month.market_estimated and not report.years[year].settled),
            }
            for (year, number), month in report.months.items()
        ],
        "years": [
            {
                "year": number,
                **_energy(year.flow),
                "savings": round(year.savings, 2),
                "gse": _round(year.gse),
                "total": round(year.savings + (year.gse or 0), 2),
                "gse_estimate": _round(year.estimate),
                "advances": _round(year.advances),
                "balance": _round(year.balance),
                "settled": year.settled,
                "estimated": year.estimated,
            }
            for number, year in report.years.items()
        ],
    }


def _energy(flow: Flow) -> dict[str, float | None]:
    return {
        "produced": round(flow.produced, 2),
        "exported": round(flow.exported, 2),
        "imported": round(flow.imported, 2),
        "charged": round(flow.charged, 2),
        "discharged": round(flow.discharged, 2),
        "not_bought": round(flow.not_bought, 2),
        "consumed": round(flow.consumed, 2),
        "self_consumption": _round(self_consumption(flow), 4),
        "self_sufficiency": _round(self_sufficiency(flow), 4),
    }


def _round(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)
