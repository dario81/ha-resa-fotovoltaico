"""An invented system and an invented GME."""

import base64
from datetime import date, datetime, timedelta
import io
import json
import logging
from unittest.mock import patch
import zipfile

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from custom_components.resa_fotovoltaico import gme
from custom_components.resa_fotovoltaico.const import DOMAIN
from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.config_entries import ConfigSubentryData

# The test tools log every query: with years of hours it takes minutes
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

METERS = {
    "produced": ["test:produced"],
    "exported": ["test:exported"],
    "imported": ["test:imported"],
    "after_battery": False,
}
NOW = "2026-03-10 11:30:00+00:00"


def tariff(day="2025-01-01", **prices):
    """Return a tariff."""
    data = {"valid_from": day, **(prices or {"price": 0.25})}
    return item("tariff", data, day)


def item(kind, data, unique):
    """Return a subentry."""
    return ConfigSubentryData(
        data=data, subentry_type=kind, title=str(unique), unique_id=f"{kind}_{unique}"
    )


def make_entry(hass, options, *items, **data) -> MockConfigEntry:
    """Return an entry, not set up yet."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Resa Fotovoltaico",
        data={**METERS, **data},
        options=options,
        subentries_data=[tariff(), *items],
    )
    entry.add_to_hass(hass)
    return entry


async def start(hass, entry) -> None:
    """Set up an entry."""
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def add_meter(hass, name, hourly, first, last, unit="kWh") -> None:
    """Write the statistics of a meter: the energy of each hour, given the local time."""
    rows, total, moment = [], 0.0, first
    while moment < last:
        energy = hourly(moment)
        total += energy
        if energy or not rows:  # the empty hours would only make the tests slow
            rows.append({"start": moment, "state": total, "sum": total})
        moment = (moment.astimezone(gme.UTC) + timedelta(hours=1)).astimezone(gme.ITALY)
    async_add_external_statistics(
        hass,
        {
            "source": "test",
            "statistic_id": f"test:{name}",
            "name": name,
            "mean_type": StatisticMeanType.NONE,
            "has_sum": True,
            "unit_class": "energy",
            "unit_of_measurement": unit,
        },
        rows,
    )


def sun(local):
    """Two kWh in each hour from 10 to 14."""
    return 2.0 if 10 <= local.hour < 14 else 0.0


@pytest.fixture(autouse=True)
async def _home(recorder_mock, enable_custom_integrations, hass, freezer):
    """Use the Italian time, on an invented day."""
    freezer.move_to(NOW)
    await hass.config.async_set_time_zone("Europe/Rome")
    hass.config.language = "it"
    # The real one needs the package with all the pages of Home Assistant
    hass.config.components.add("frontend")
    with patch("custom_components.resa_fotovoltaico.card.add_extra_js_url") as loaded:
        yield loaded


@pytest.fixture
async def meters(hass):
    """From January 2025: 8 kWh produced a day, 4 exported, 6 imported."""
    first = datetime(2025, 1, 1, tzinfo=gme.ITALY)
    last = datetime(2026, 3, 10, 12, tzinfo=gme.ITALY)
    await add_meter(hass, "produced", sun, first, last)
    await add_meter(hass, "exported", lambda t: sun(t) / 2, first, last)
    await add_meter(hass, "imported", lambda t: 1.0 * (t.hour >= 18), first, last)
    await async_wait_recording_done(hass)


class Gme:
    """Answers like the API described in its guide."""

    def __init__(self, mock) -> None:
        """Initialize."""
        self.password = "right"
        self.down = False
        self.asked = []
        mock.post(f"{gme.URL}/Auth", side_effect=self.auth)
        mock.post(f"{gme.URL}/RequestData", side_effect=self.data)

    async def auth(self, method, url, data):
        """Token."""
        if self.down:
            raise TimeoutError
        good = data["Password"] == self.password
        answer = {
            "Success": good,
            "token": "abc" if good else "",
            "Reason": "" if good else "Wrong",
        }
        return AiohttpClientMockResponse(method, url, json=answer)

    async def data(self, method, url, data):
        """Prices: 100 €/MWh for the country and 80 for the zones."""
        self.asked.append((data["IntervalStart"], data["IntervalEnd"]))
        day = datetime.strptime(data["IntervalStart"], "%Y%m%d").date()
        last = datetime.strptime(data["IntervalEnd"], "%Y%m%d").date()
        assert (day >= date(2025, 10, 1)) == ("GranularityType" in data["Attributes"])
        rows = []
        while day <= last:
            hours = (
                gme.hour_start(day + timedelta(days=1), 1) - gme.hour_start(day, 1)
            ) // 3600
            rows += [
                {
                    "FlowDate": int(f"{day:%Y%m%d}"),
                    "Hour": hour + 1,
                    "Market": "MGP",
                    "Zone": zone,
                    "Price": price,
                    "Period": str(hour + 1),
                }
                for hour in range(hours)
                for zone, price in (("PUN", 100.0), ("NORD", 80.0), ("SUD", 10.0))
            ]
            day += timedelta(days=1)
        answer = {
            "requestId": "1",
            "formatType": ".json.zip",
            "resultRequest": "",
            "contentResponse": pack(rows),
        }
        return AiohttpClientMockResponse(method, url, json=answer)


def pack(rows) -> str:
    """Compress like the GME."""
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("data.json", json.dumps(rows))
    return base64.b64encode(memory.getvalue()).decode()


@pytest.fixture
def gme_site(aioclient_mock) -> Gme:
    """Return the GME."""
    return Gme(aioclient_mock)
