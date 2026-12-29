"""Configuration from the user interface."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryData,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util

from . import gme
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
    CONF_PRIVATE_USE,
    CONF_PRODUCED,
    CONF_SURPLUS,
    CONF_YEAR,
    CONF_ZONAL_SENSOR,
    CONF_ZONE,
    CONTRACT_NET_METERING,
    CONTRACT_NONE,
    CONTRACTS,
    CUSTOMER_HOME,
    CUSTOMERS,
    DOMAIN,
    GME_REGISTRATION,
    MARKET_GME,
    MARKET_MANUAL,
    MARKET_SENSOR,
    MARKETS,
    SUB_MARKET,
    SUB_PAYMENT,
    SUB_TARIFF,
    SURPLUS_PAID,
    SURPLUSES,
    ZONES,
)


def _number(unit: str, top: float, step: float | str = "any") -> selector.Selector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0,
            max=top,
            step=step,
            unit_of_measurement=unit,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _choice(options: list[str], key: str) -> selector.Selector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=options,
            translation_key=key,
            mode=selector.SelectSelectorMode.LIST,
        )
    )


_PRICE = _number("€/kWh", 2)
_STATISTICS = selector.StatisticSelector(
    selector.StatisticSelectorConfig(multiple=True)
)
_SENSOR = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))

METERS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_PRODUCED): _STATISTICS,
        vol.Required(CONF_EXPORTED): _STATISTICS,
        vol.Required(CONF_IMPORTED): _STATISTICS,
        vol.Optional(CONF_CHARGED): _STATISTICS,
        vol.Optional(CONF_DISCHARGED): _STATISTICS,
        vol.Required(CONF_AFTER_BATTERY, default=False): selector.BooleanSelector(),
    }
)
TARIFF_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_FROM): selector.DateSelector(),
        vol.Required(CONF_F1): _PRICE,
        vol.Optional(CONF_F2): _PRICE,
        vol.Optional(CONF_F3): _PRICE,
    }
)
CREDENTIALS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): selector.TextSelector(
            selector.TextSelectorConfig(autocomplete="username")
        ),
        vol.Required(CONF_PASSWORD): selector.TextSelector(
            selector.TextSelectorConfig(
                type=selector.TextSelectorType.PASSWORD, autocomplete="current-password"
            )
        ),
    }
)


def _check_meters(data: dict[str, Any]) -> dict[str, str]:
    """Return the errors in the choice of the meters."""
    errors = {
        name: "required"
        for name in (CONF_PRODUCED, CONF_EXPORTED, CONF_IMPORTED)
        if not data.get(name)
    }
    if bool(data.get(CONF_CHARGED)) != bool(data.get(CONF_DISCHARGED)):
        errors["base"] = "battery_half"
    chosen = [
        meter for value in data.values() if isinstance(value, list) for meter in value
    ]
    if len(chosen) != len(set(chosen)):
        errors["base"] = "repeated"
    return errors


def _check_tariff(data: dict[str, Any]) -> dict[str, str]:
    """F2 alone stands for F23."""
    if CONF_F3 in data and CONF_F2 not in data:
        return {CONF_F2: "band_missing"}
    return {}


async def _energy_dashboard(hass: HomeAssistant) -> dict[str, list[str]]:
    """Return the meters already chosen in the energy dashboard."""
    # Imported here because it is only a help: the integration works without it
    from homeassistant.components.energy.data import (  # noqa: PLC0415
        async_get_manager,
    )

    found: dict[str, list[str]] = {}
    if "energy" not in hass.config.components:
        return found
    sources = ((await async_get_manager(hass)).data or {}).get("energy_sources", [])
    names = {
        ("solar", "stat_energy_from"): CONF_PRODUCED,
        ("grid", "stat_energy_from"): CONF_IMPORTED,
        ("grid", "stat_energy_to"): CONF_EXPORTED,
        ("battery", "stat_energy_from"): CONF_DISCHARGED,
        ("battery", "stat_energy_to"): CONF_CHARGED,
    }
    for source in sources:
        for (kind, key), name in names.items():
            if source["type"] == kind and source.get(key):
                found.setdefault(name, []).append(source[key])
    return found


async def _check_login(hass: HomeAssistant, data: Mapping[str, Any]) -> str | None:
    """Try the credentials of the GME. Return the error."""
    try:
        await gme.async_login(hass, data[CONF_USERNAME], data[CONF_PASSWORD])
    except gme.GmeAuthError:
        return "invalid_auth"
    except gme.GmeError:
        return "cannot_connect"
    return None


class _ContractSteps:
    """Steps shared by the first configuration and the options."""

    hass: HomeAssistant
    _options: dict[str, Any]

    async def _async_done(self) -> ConfigFlowResult:
        raise NotImplementedError

    def _form(
        self, step: str, fields: dict[Any, Any], **kwargs: Any
    ) -> ConfigFlowResult:
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(  # type: ignore[attr-defined]
                vol.Schema(fields), self._options
            ),
            **kwargs,
        )

    def _forget(self, *names: str) -> None:
        for name in names:
            self._options.pop(name, None)

    async def async_step_contract(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the contract with the GSE."""
        if user_input is not None:
            self._options |= user_input
            match user_input[CONF_CONTRACT]:
                case "net_metering":
                    self._forget(CONF_MINIMUM)
                    return await self.async_step_net_metering()
                case "dedicated_withdrawal":
                    self._forget(CONF_CUSTOMER, CONF_SURPLUS)
                    return await self.async_step_withdrawal()
            # Without a contract nothing is asked to the GME, and nothing of it is kept
            self._options = {CONF_CONTRACT: CONTRACT_NONE, CONF_MARKET: MARKET_MANUAL}
            return await self._async_done()
        return self._form(
            "contract",
            {
                vol.Required(CONF_CONTRACT, default=CONTRACT_NET_METERING): _choice(
                    CONTRACTS, CONF_CONTRACT
                )
            },
        )

    async def async_step_net_metering(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Details of "scambio sul posto"."""
        if user_input is not None:
            self._options |= user_input
            return await self.async_step_market()
        return self._form(
            CONTRACT_NET_METERING,
            {
                vol.Required(CONF_CUSTOMER, default=CUSTOMER_HOME): _choice(
                    CUSTOMERS, CONF_CUSTOMER
                ),
                vol.Required(CONF_SURPLUS, default=SURPLUS_PAID): _choice(
                    SURPLUSES, CONF_SURPLUS
                ),
            },
        )

    async def async_step_withdrawal(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Details of "ritiro dedicato"."""
        if user_input is not None:
            self._forget(CONF_MINIMUM)
            self._options |= user_input
            return await self.async_step_market()
        return self._form("withdrawal", {vol.Optional(CONF_MINIMUM): _PRICE})

    async def async_step_market(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose where the market prices come from."""
        if user_input is not None:
            self._options |= user_input
            source = user_input[CONF_MARKET]
            if source != MARKET_GME:
                self._forget(CONF_USERNAME, CONF_PASSWORD, CONF_ZONE, CONF_PRIVATE_USE)
            if source != MARKET_SENSOR:
                self._forget(CONF_ZONAL_SENSOR, CONF_NATIONAL_SENSOR)
            if source == MARKET_GME:
                return await self.async_step_gme()
            if source == MARKET_SENSOR:
                return await self.async_step_price_sensor()
            return await self._async_done()
        return self._form(
            "market",
            {
                vol.Required(CONF_MARKET, default=MARKET_GME): _choice(
                    MARKETS, CONF_MARKET
                )
            },
        )

    async def async_step_gme(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Warn about private use and ask for the credentials."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._options |= user_input
            if not user_input[CONF_PRIVATE_USE]:
                errors[CONF_PRIVATE_USE] = "private_use"
            elif error := await _check_login(self.hass, user_input):
                errors["base"] = error
            else:
                return await self._async_done()
        return self._form(
            MARKET_GME,
            {
                vol.Required(CONF_ZONE, default=ZONES[0]): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=ZONES,
                        translation_key=CONF_ZONE,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                **CREDENTIALS_SCHEMA.schema,
                vol.Required(
                    CONF_PRIVATE_USE, default=False
                ): selector.BooleanSelector(),
            },
            errors=errors,
            description_placeholders={"registration": GME_REGISTRATION},
        )

    async def async_step_price_sensor(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the sensors with the prices."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._forget(CONF_NATIONAL_SENSOR)
            self._options |= user_input
            for name, sensor in user_input.items():
                state = self.hass.states.get(sensor)
                unit = state.attributes.get("unit_of_measurement") if state else None
                if unit not in ("€/kWh", "EUR/kWh", "€/MWh", "EUR/MWh"):
                    errors[name] = "wrong_unit"
                elif "state_class" not in state.attributes:
                    errors[name] = "no_history"
            if not errors:
                return await self._async_done()
        return self._form(
            "price_sensor",
            {
                vol.Required(CONF_ZONAL_SENSOR): _SENSOR,
                vol.Optional(CONF_NATIONAL_SENSOR): _SENSOR,
            },
            errors=errors,
        )


class ResaConfigFlow(_ContractSteps, ConfigFlow, domain=DOMAIN):
    """First configuration."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize."""
        self._data: dict[str, Any] = {}
        self._options: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the meters."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _check_meters(user_input)
            if not errors:
                self._async_abort_entries_match(
                    {CONF_PRODUCED: user_input[CONF_PRODUCED]}
                )
                self._data = user_input
                return await self.async_step_contract()
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                METERS_SCHEMA, user_input or await _energy_dashboard(self.hass)
            ),
            errors=errors,
        )

    async def _async_done(self) -> ConfigFlowResult:
        return await self.async_step_tariff()

    async def async_step_tariff(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the first tariff."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _check_tariff(user_input)
            if not errors:
                return self.async_create_entry(
                    title="Resa Fotovoltaico",
                    data=self._data,
                    options=self._options,
                    subentries=[
                        ConfigSubentryData(
                            data=user_input,
                            subentry_type=SUB_TARIFF,
                            title=_tariff_title(self.hass, user_input),
                            unique_id=_unique(SUB_TARIFF, user_input),
                        )
                    ],
                )
        suggested = {
            CONF_FROM: dt_util.now().date().replace(month=1, day=1).isoformat()
        }
        return self.async_show_form(
            step_id="tariff",
            data_schema=self.add_suggested_values_to_schema(
                TARIFF_SCHEMA, user_input or suggested
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the meters."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _check_meters(user_input)
            if not errors:
                return self.async_update_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                METERS_SCHEMA, user_input or entry.data
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """The GME refused the password, which lasts six months."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the new password."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            if error := await _check_login(self.hass, user_input):
                errors["base"] = error
            else:
                return self.async_update_and_abort(
                    entry, options={**entry.options, **user_input}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                CREDENTIALS_SCHEMA, {CONF_USERNAME: entry.options.get(CONF_USERNAME)}
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ResaOptionsFlow:
        """Return the options."""
        return ResaOptionsFlow(config_entry)

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return what can be added over time."""
        types: dict[str, type[ConfigSubentryFlow]] = {SUB_TARIFF: TariffFlow}
        if config_entry.options[CONF_CONTRACT] != CONTRACT_NONE:
            types |= {SUB_PAYMENT: PaymentFlow, SUB_MARKET: MarketYearFlow}
        return types


class ResaOptionsFlow(_ContractSteps, OptionsFlow):
    """Change the contract or the source of the prices, for example to turn off the GME."""

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize."""
        self._options = dict(entry.options)

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Start from the contract."""
        return await self.async_step_contract()

    async def _async_done(self) -> ConfigFlowResult:
        return self.async_create_entry(data=self._options)


def _tariff_title(hass: HomeAssistant, data: Mapping[str, Any]) -> str:
    """Start with the date in the order that sorts: the list is in alphabetical order."""
    prices = [data[name] for name in (CONF_F1, CONF_F2, CONF_F3) if name in data]
    amounts = " / ".join(f"{price:g}" for price in prices)
    if hass.config.language == "it":
        amounts = amounts.replace(".", ",")
    return f"{data[CONF_FROM]}: {amounts} €/kWh"


def _unique(kind: str, data: Mapping[str, Any]) -> str:
    """Only one tariff for each day, and one payment or price list for each year."""
    return f"{kind}_{data[CONF_FROM] if kind == SUB_TARIFF else int(data[CONF_YEAR])}"


class _ItemFlow(ConfigSubentryFlow):
    """Add or change one item."""

    KIND: str
    SCHEMA: vol.Schema

    def _title(self, data: dict[str, Any]) -> str:
        return str(data[CONF_YEAR])

    def _check(self, data: dict[str, Any]) -> dict[str, str]:
        return {}

    def _suggested(self) -> dict[str, Any]:
        return {CONF_YEAR: dt_util.now().year}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add."""
        return await self._step("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change."""
        return await self._step("reconfigure", user_input)

    async def _step(
        self, step: str, user_input: dict[str, Any] | None
    ) -> SubentryFlowResult:
        change = self.source == SOURCE_RECONFIGURE
        errors: dict[str, str] = {}
        if user_input is not None:
            if CONF_YEAR in user_input:
                user_input[CONF_YEAR] = int(user_input[CONF_YEAR])
            errors = self._check(user_input)
            if not errors:
                title, unique = self._title(user_input), _unique(self.KIND, user_input)
                own = self._get_reconfigure_subentry() if change else None
                if any(
                    item.unique_id == unique and item is not own
                    for item in self._get_entry().subentries.values()
                ):
                    raise AbortFlow("already_configured")
                if own:
                    return self.async_update_and_abort(
                        self._get_entry(),
                        own,
                        title=title,
                        data=user_input,
                        unique_id=unique,
                    )
                return self.async_create_entry(
                    title=title, data=user_input, unique_id=unique
                )
        old = self._get_reconfigure_subentry().data if change else self._suggested()
        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(
                self.SCHEMA, user_input or old
            ),
            errors=errors,
        )


_YEAR = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=2009, max=2099, step=1, mode=selector.NumberSelectorMode.BOX
    )
)


class TariffFlow(_ItemFlow):
    """A purchase price, from a certain day."""

    KIND = SUB_TARIFF
    SCHEMA = TARIFF_SCHEMA

    def _title(self, data: dict[str, Any]) -> str:
        return _tariff_title(self.hass, data)

    def _check(self, data: dict[str, Any]) -> dict[str, str]:
        return _check_tariff(data)

    def _suggested(self) -> dict[str, Any]:
        return {CONF_FROM: dt_util.now().date().replace(day=1).isoformat()}


class PaymentFlow(_ItemFlow):
    """What the GSE paid for a year."""

    KIND = SUB_PAYMENT
    SCHEMA = vol.Schema(
        {
            vol.Required(CONF_YEAR): _YEAR,
            vol.Required(CONF_ADVANCES, default=0): _number("€", 100000, 0.01),
            vol.Optional(CONF_BALANCE): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=-100000,
                    max=100000,
                    step=0.01,
                    unit_of_measurement="€",
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
        }
    )


class MarketYearFlow(_ItemFlow):
    """The market prices of a year, written by hand."""

    KIND = SUB_MARKET
    SCHEMA = vol.Schema(
        {
            vol.Required(CONF_YEAR): _YEAR,
            **{vol.Optional(str(month)): _PRICE for month in range(1, 13)},
        }
    )

    def _check(self, data: dict[str, Any]) -> dict[str, str]:
        if not any(str(month) in data for month in range(1, 13)):
            return {"base": "no_prices"}
        return {}
