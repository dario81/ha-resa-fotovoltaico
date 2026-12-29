"""Data to attach to an issue."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .coordinator import ResaEntry
from .services import as_dict


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ResaEntry
) -> dict[str, Any]:
    """Return the configuration and the report, without credentials and market prices."""
    coordinator = entry.runtime_data
    return {
        "data": dict(entry.data),
        "options": async_redact_data(entry.options, {CONF_USERNAME, CONF_PASSWORD}),
        "items": [
            {"type": item.subentry_type, "data": dict(item.data)}
            for item in entry.subentries.values()
        ],
        "last_update_success": coordinator.last_update_success,
        "report": as_dict(coordinator.data),
    }
