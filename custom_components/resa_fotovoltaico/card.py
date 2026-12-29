"""Makes the card available in the dashboards."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN

FILE = "resa-fotovoltaico-card.js"
URL = f"/{DOMAIN}/{FILE}"


async def async_register_card(hass: HomeAssistant) -> None:
    """Serve the card and load it. The version avoids an old copy in the browsers."""
    path = Path(__file__).parent / "frontend" / FILE
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL, str(path), True)]
    )
    version = (await async_get_integration(hass, DOMAIN)).version
    add_extra_js_url(hass, f"{URL}?v={version}")
