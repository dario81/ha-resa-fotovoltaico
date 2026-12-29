"""Constants of the Resa Fotovoltaico integration."""

DOMAIN = "resa_fotovoltaico"

# Meters
CONF_PRODUCED = "produced"
CONF_EXPORTED = "exported"
CONF_IMPORTED = "imported"
CONF_CHARGED = "charged"
CONF_DISCHARGED = "discharged"
CONF_AFTER_BATTERY = "after_battery"
METERS = [CONF_PRODUCED, CONF_EXPORTED, CONF_IMPORTED, CONF_CHARGED, CONF_DISCHARGED]

# Contract with the GSE
CONF_CONTRACT = "contract"
CONTRACT_NONE = "none"
CONTRACT_NET_METERING = "net_metering"
CONTRACT_WITHDRAWAL = "dedicated_withdrawal"
CONTRACTS = [CONTRACT_NET_METERING, CONTRACT_WITHDRAWAL, CONTRACT_NONE]
CONF_CUSTOMER = "customer"
CUSTOMER_HOME = "home"
CUSTOMERS = [CUSTOMER_HOME, "other"]
CONF_SURPLUS = "surplus"
SURPLUS_PAID = "paid"
SURPLUS_CREDIT = "credit"
SURPLUSES = [SURPLUS_PAID, SURPLUS_CREDIT]
CONF_MINIMUM = "minimum_price"

# Market prices
CONF_MARKET = "market"
MARKET_GME = "gme"
MARKET_SENSOR = "sensor"
MARKET_MANUAL = "manual"
MARKETS = [MARKET_GME, MARKET_SENSOR, MARKET_MANUAL]
CONF_ZONE = "zone"
# The GME writes them in capital letters
ZONES = ["nord", "cnor", "csud", "sud", "cala", "sici", "sard"]
CONF_PRIVATE_USE = "private_use"
CONF_ZONAL_SENSOR = "zonal_sensor"
CONF_NATIONAL_SENSOR = "national_sensor"
GME_SOURCE = "Fonte: Gestore dei Mercati Energetici S.p.A."
GME_REGISTRATION = (
    "https://api.mercatoelettrico.org/users/RegistrationForm/RegistrationRequest"
)

# What the user adds over time
SUB_TARIFF = "tariff"
CONF_FROM = "valid_from"
CONF_F1, CONF_F2, CONF_F3 = "price", "price_f2", "price_f3"
SUB_MARKET = "market_year"
SUB_PAYMENT = "payment"
CONF_YEAR = "year"
CONF_ADVANCES = "advances"
CONF_BALANCE = "balance"

# CUSf of a whole year in €/kWh, published by ARERA in the following March:
# https://www.arera.it/atti-e-provvedimenti/dettaglio/12/570-12
FLAT_RATES = {
    CUSTOMER_HOME: {2022: 0.02816, 2023: 0.04714, 2024: 0.06420, 2025: 0.06487},
    "other": {2022: 0.02875, 2023: 0.05399, 2024: 0.07429, 2025: 0.07794},
}
