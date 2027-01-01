"""The integration inside Home Assistant."""

from datetime import date, datetime, timedelta
import json
from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.resa_fotovoltaico import gme
from custom_components.resa_fotovoltaico.const import DOMAIN, GME_SOURCE
from custom_components.resa_fotovoltaico.diagnostics import (
    async_get_config_entry_diagnostics,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from .conftest import METERS, add_meter, item, make_entry, pack, start, sun

NEAR = pytest.approx
FOLDER = Path(__file__).parent.parent / "custom_components" / DOMAIN
SSP = {"contract": "net_metering", "customer": "home", "surplus": "paid"}
MANUAL = {**SSP, "market": "manual"}
WITH_GME = {
    **SSP,
    "market": "gme",
    "zone": "nord",
    "username": "user",
    "password": "right",
    "private_use": True,
}
PRICES = item(
    "market_year", {"year": 2025, **{str(m): 0.1 for m in range(1, 13)}}, 2025
)
DAYS = 365


def value(hass, key) -> float:
    """Return a sensor from its key."""
    return float(state(hass, key).state)


def state(hass, key):
    """Return a state from its key."""
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    entity = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{key}"
    )
    return hass.states.get(entity) if entity else None


async def report(hass, **data):
    """Call the action."""
    return await hass.services.async_call(
        DOMAIN, "get_report", data, blocking=True, return_response=True
    )


async def test_manual_prices(hass, meters):
    entry = make_entry(hass, MANUAL, PRICES)
    await start(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    year, running = (await report(hass))["years"]
    assert year["not_bought"] == NEAR(4 * DAYS, abs=0.1)
    assert year["savings"] == NEAR(DAYS, abs=0.1)
    assert year["gse"] == NEAR(4 * DAYS * (0.1 + 0.06487), abs=0.1)
    assert not year["estimated"]
    assert running["estimated"]
    months = (await report(hass))["months"]
    assert [m["month"] for m in months if not m["whole"]] == [3]  # the running one
    # Until 12 of 10 March 2026: 68 whole days and two hours of sun
    assert value(hass, "year_not_bought") == NEAR(68 * 4 + 2)
    assert value(hass, "month_savings") == NEAR((9 * 4 + 2) * 0.25)
    assert value(hass, "month_self_consumption") == NEAR(50)
    assert value(hass, "year_worth") == NEAR(
        value(hass, "year_savings") + value(hass, "year_gse")
    )
    assert value(hass, "balance") == NEAR(year["gse"], abs=0.1)
    assert state(hass, "balance").attributes["year"] == 2025
    assert (
        state(hass, "month_gse").attributes["last_reset"].startswith("2026-03-01T00:00")
    )
    assert "attribution" not in state(hass, "month_gse").attributes


async def test_first_month_started_late(hass):
    first = datetime(2026, 1, 15, tzinfo=gme.ITALY)
    for name in ("produced", "exported", "imported"):
        last = datetime(2026, 3, 10, 12, tzinfo=gme.ITALY)
        await add_meter(hass, name, sun, first, last)
    await async_wait_recording_done(hass)
    await start(hass, make_entry(hass, {"contract": "none", "market": "manual"}))
    months = (await report(hass))["months"]
    assert [(m["month"], m["whole"]) for m in months] == [
        (1, False),
        (2, True),
        (3, False),
    ]


async def test_payments(hass, meters):
    paid = item("payment", {"year": 2025, "advances": 50, "balance": 150}, 2025)
    await start(hass, make_entry(hass, MANUAL, PRICES, paid))
    answer = await report(hass)
    assert answer["years"][0]["gse"] == 200
    assert answer["years"][0]["settled"]
    assert sum(m["gse"] for m in answer["months"][:12]) == NEAR(200, abs=0.1)
    assert state(hass, "balance").attributes["year"] == 2026


async def test_only_self_consumption(hass, meters):
    await start(hass, make_entry(hass, {"contract": "none", "market": "manual"}))
    assert value(hass, "month_savings") > 0
    assert state(hass, "month_gse") is None
    assert state(hass, "balance") is None
    assert (await report(hass))["years"][0]["gse"] is None


async def test_without_any_market_price(hass, meters):
    await start(hass, make_entry(hass, MANUAL))
    assert state(hass, "year_gse").state == "unknown"
    assert state(hass, "balance").state == "unknown"
    assert value(hass, "year_worth") == value(hass, "year_savings")


async def test_price_sensor(hass, meters):
    """The unit of the sensor is converted."""
    hass.states.async_set(
        "sensor.zone",
        "90",
        {"unit_of_measurement": "€/MWh", "state_class": "measurement"},
    )
    from homeassistant.components.recorder.models import (  # noqa: PLC0415
        StatisticMeanType,
    )
    from homeassistant.components.recorder.statistics import (  # noqa: PLC0415
        async_import_statistics,
    )

    first = datetime(2025, 1, 1, tzinfo=gme.ITALY).astimezone(gme.UTC)
    async_import_statistics(
        hass,
        {
            "source": "recorder",
            "statistic_id": "sensor.zone",
            "name": None,
            "mean_type": StatisticMeanType.ARITHMETIC,
            "has_sum": False,
            "unit_class": None,
            "unit_of_measurement": "€/MWh",
        },
        [
            {"start": first + timedelta(hours=n), "mean": 90, "min": 90, "max": 90}
            for n in range(24 * DAYS)
            if n % 24 in (0, *range(9, 15), *range(17, 24))
        ],
    )
    await async_wait_recording_done(hass)
    options = {**SSP, "market": "sensor", "zonal_sensor": "sensor.zone"}
    await start(hass, make_entry(hass, options))
    assert (await report(hass))["years"][0]["gse"] == NEAR(
        4 * DAYS * (0.09 + 0.06487), abs=0.1
    )


async def test_gme(hass, meters, gme_site, freezer):
    entry = make_entry(hass, WITH_GME)
    await start(hass, entry)
    assert gme_site.asked == [
        ("20260301", "20260310"),
        ("20260201", "20260228"),
        ("20260101", "20260131"),
    ]
    assert state(hass, "month_gse").attributes["attribution"] == GME_SOURCE
    for _ in range(5):
        freezer.tick(timedelta(hours=1, minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert len(gme_site.asked) == 15
    year = (await report(hass))["years"][0]
    assert year["gse"] == NEAR(4 * DAYS * (0.08 + 0.06487), abs=0.1)
    assert not year["estimated"]
    # A restart does not ask again
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert len(gme_site.asked) == 15


async def test_gme_down(hass, meters, gme_site, caplog):
    """The rest goes on, with the prices written by hand."""
    gme_site.down = True
    await start(hass, make_entry(hass, WITH_GME, PRICES))
    assert value(hass, "month_savings") > 0
    assert (await report(hass))["years"][0]["gse"] == NEAR(4 * DAYS * 0.16487, abs=0.1)
    assert "Prices of the GME not updated" in caplog.text


async def test_expired_password(hass, meters, gme_site):
    gme_site.password = "new"
    entry = make_entry(hass, WITH_GME, PRICES)
    await start(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == "reauth"
    configure = hass.config_entries.flow.async_configure
    result = await configure(flow["flow_id"], {"username": "user", "password": "bad"})
    assert result["errors"] == {"base": "invalid_auth"}
    result = await configure(flow["flow_id"], {"username": "user", "password": "new"})
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.options["password"] == "new"
    assert entry.options["zone"] == "nord"
    assert gme_site.asked


async def test_turning_off_the_gme(hass, meters, gme_site, hass_storage):
    """Credentials and prices are deleted."""
    entry = make_entry(hass, WITH_GME)
    await start(hass, entry)
    key = f"{DOMAIN}.{entry.entry_id}"
    assert key in hass_storage
    options = hass.config_entries.options
    result = await options.async_init(entry.entry_id)
    for step, data in (
        ("contract", {"contract": "net_metering"}),
        ("net_metering", {"customer": "home", "surplus": "paid"}),
        ("market", {"market": "manual"}),
    ):
        assert result["step_id"] == step
        result = await options.async_configure(result["flow_id"], data)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert dict(entry.options) == MANUAL
    assert key not in hass_storage
    assert "attribution" not in state(hass, "month_gse").attributes


async def test_no_statistics(hass):
    entry = make_entry(hass, MANUAL)
    await start(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    with pytest.raises(ServiceValidationError):
        await report(hass)


async def test_battery_and_mixed_units(hass, meters):
    """Two inverters, one of them in Wh, and a battery."""
    first = datetime(2025, 1, 1, tzinfo=gme.ITALY)
    last = datetime(2026, 3, 10, 12, tzinfo=gme.ITALY)
    await add_meter(hass, "second", lambda t: sun(t) * 500, first, last, "Wh")
    await add_meter(hass, "charged", lambda t: sun(t) / 2, first, last)
    await add_meter(hass, "discharged", lambda t: 3.6 * (t.hour == 20), first, last)
    await async_wait_recording_done(hass)
    entry = make_entry(
        hass,
        {"contract": "none", "market": "manual"},
        produced=["test:produced", "test:second"],
        charged=["test:charged"],
        discharged=["test:discharged"],
    )
    await start(hass, entry)
    assert (await report(hass))["years"][0]["not_bought"] == NEAR((12 - 4 - 0.4) * DAYS)


async def test_wrong_meters_are_reported(hass, meters):
    """Production and export exchanged by mistake."""
    entry = make_entry(
        hass, MANUAL, produced=["test:exported"], exported=["test:produced"]
    )
    await start(hass, entry)
    issue = f"meters_{entry.entry_id}"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue)
    hass.config_entries.async_update_entry(entry, data=METERS)
    await hass.async_block_till_done()
    assert not ir.async_get(hass).async_get_issue(DOMAIN, issue)


async def test_first_configuration(hass, meters, gme_site):
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": "user"})

    async def step(expected, data, errors=None):
        nonlocal result
        assert result["step_id"] == expected
        result = await flow.async_configure(result["flow_id"], data)
        assert (result.get("errors") or {}) == (errors or {})

    await step("user", {**METERS, "charged": ["test:x"]}, {"base": "battery_half"})
    await step("user", {**METERS, "exported": ["test:produced"]}, {"base": "repeated"})
    await step("user", {**METERS, "exported": []}, {"exported": "required"})
    await step("user", METERS)
    await step("contract", {"contract": "net_metering"})
    await step("net_metering", {"customer": "home", "surplus": "paid"})
    await step("market", {"market": "gme"})
    data = {k: WITH_GME[k] for k in ("zone", "username", "password", "private_use")}
    refused = {**data, "private_use": False}
    await step("gme", refused, {"private_use": "private_use"})
    await step("gme", {**data, "password": "x"}, {"base": "invalid_auth"})
    await step("gme", data)
    bad = {"valid_from": "2025-01-01", "price": 0.3, "price_f3": 0.2}
    await step("tariff", bad, {"price_f2": "band_missing"})
    await step("tariff", {"valid_from": "2025-01-01", "price": 0.25})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.options == WITH_GME
    assert [sub.title for sub in entry.subentries.values()] == [
        "2025-01-01: 0,25 €/kWh"
    ]
    assert value(hass, "month_savings") > 0


async def test_energy_dashboard_is_suggested(hass, meters):
    from homeassistant.components.energy.data import (  # noqa: PLC0415
        async_get_manager,
    )

    hass.config.components.add("energy")
    manager = await async_get_manager(hass)
    manager.data = {
        "energy_sources": [
            {"type": "solar", "stat_energy_from": "test:produced"},
            {
                "type": "grid",
                "stat_energy_from": "test:imported",
                "stat_energy_to": "test:exported",
            },
        ]
    }
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    suggested = {
        str(key): (key.description or {}).get("suggested_value")
        for key in result["data_schema"].schema
    }
    assert suggested["produced"] == ["test:produced"]
    assert suggested["exported"] == ["test:exported"]
    assert suggested["imported"] == ["test:imported"]


async def test_items_over_time(hass, meters):
    """Add and change a payment: the report follows."""
    entry = make_entry(hass, MANUAL, PRICES)
    await start(hass, entry)
    flow = hass.config_entries.subentries
    kind = (entry.entry_id, "payment")
    data = {"year": 2025, "advances": 50, "balance": 100}
    result = await flow.async_init(kind, context={"source": "user"})
    result = await flow.async_configure(result["flow_id"], data)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert (await report(hass))["years"][0]["gse"] == 150
    result = await flow.async_init(kind, context={"source": "user"})
    result = await flow.async_configure(result["flow_id"], data)
    assert result["reason"] == "already_configured"
    (paid,) = [s for s in entry.subentries.values() if s.subentry_type == "payment"]
    result = await flow.async_init(
        kind, context={"source": "reconfigure", "subentry_id": paid.subentry_id}
    )
    result = await flow.async_configure(result["flow_id"], {**data, "balance": 200})
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert (await report(hass))["years"][0]["gse"] == 250


async def test_diagnostics_hide_the_credentials(hass, meters, gme_site):
    entry = make_entry(hass, WITH_GME)
    await start(hass, entry)
    text = json.dumps(
        await async_get_config_entry_diagnostics(hass, entry), default=str
    )
    assert "right" not in text
    assert "produced" in text


def test_hours_when_the_clock_changes():
    """25 hours in October and 23 in March."""
    for day, hours in ((date(2025, 10, 26), 25), (date(2026, 3, 29), 23)):
        following = gme.hour_start(day + timedelta(days=1), 1)
        assert following - gme.hour_start(day, 1) == hours * 3600


def test_quarters_become_hours():
    rows = [
        {"FlowDate": 20260101, "Hour": 1, "Zone": "NORD", "Price": price, "Period": "1"}
        for price in (80, 90, 100, 110)
    ]
    prices = gme.parse(pack(rows), "NORD")
    assert list(prices["NORD"].values()) == NEAR([0.095])
    for broken in ("%%%", pack({"a": 1}), pack([{"Zone": "NORD", "Price": 1}])):
        with pytest.raises(gme.GmeError):
            gme.parse(broken, "NORD")


def test_languages_match():
    def keys(data, path=""):
        if not isinstance(data, dict):
            return {path}
        return set().union(*(keys(v, f"{path}.{k}") for k, v in data.items()))

    texts = [
        json.loads((FOLDER / name).read_text(encoding="utf-8"))
        for name in ("strings.json", "translations/en.json", "translations/it.json")
    ]
    assert texts[0] == texts[1]
    assert keys(texts[0]) == keys(texts[2])


async def test_card_is_served(hass, meters, _home, hass_client_no_auth):
    await start(hass, make_entry(hass, MANUAL))
    ((_, url), _) = _home.call_args
    manifest = json.loads((FOLDER / "manifest.json").read_text())
    assert url.endswith(f"?v={manifest['version']}")
    answer = await (await hass_client_no_auth()).get(url)
    assert answer.status == 200
    assert "resa-fotovoltaico-card" in await answer.text()
