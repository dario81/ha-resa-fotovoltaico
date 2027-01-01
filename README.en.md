<img src="custom_components/resa_fotovoltaico/brand/icon@2x.png" alt="" width="96" align="right">

# Resa Fotovoltaico

[Italiano](README.md) · **English**

A [Home Assistant](https://www.home-assistant.io) integration that computes what a photovoltaic
system in Italy is worth in euros, month by month and year by year:

- how much you **save** with the energy you use at home instead of buying it, with a battery too;
- how much the **GSE** pays for the energy you export, under *scambio sul posto* or *ritiro dedicato*.

It uses the meters you already have in Home Assistant and reads the past as well: if the
statistics are there, you see the previous years at once.

![The card with the months of a year: summary, chart and table](docs/images/en/scheda-mesi.png)

*Throughout this documentation the system, the prices and the payments are invented.*

<details>
<summary>Italian terms used here</summary>

| Term | Meaning |
|---|---|
| **GSE** | *Gestore dei Servizi Energetici*, the state company that pays for exported energy |
| **GME** | *Gestore dei Mercati Energetici*, the company that runs the electricity market |
| **ARERA** | The Italian energy regulator |
| **Scambio sul posto** | Net metering: advances during the year and a final balance (*conguaglio*) the year after |
| **Ritiro dedicato** | The GSE buys the exported energy at the market price |
| **F1, F2, F3** | Time bands of the electricity price. *F23* means F2 and F3 together |
| **PUN** | The national electricity price |

</details>

## What you get

- **Setup from the user interface**, with the meters taken from the Energy dashboard.
- **A card** for your dashboards, for computers, tablets and phones, light and dark.
  Where there is room, from 1080 pixels up, the table sits beside the chart.
- **14 sensors** with savings, GSE, self-consumption and self-sufficiency of the month and the year.
- **An action** that returns the whole report, for notifications and automations.
- **Tariffs that change over time**, with one price or time bands. Each month keeps its own price.
- **Real payments**: when you enter those received from the GSE, they replace the estimate.

## ⚠️ GME prices are for private use only

Estimating what the GSE pays requires the prices of the electricity market, published by the
Gestore dei Mercati Energetici (GME). The integration can download them with **your** credentials.

- The GME allows its data to be used **only for private and informational purposes**. Any economic
  or commercial use, and sharing the data with others, is forbidden.
- If you use Home Assistant for a business, or show the data to others, **do not choose the GME**.
- The setup shows this warning and does not go on until you accept it.
- You can **turn off the GME** at any time: the downloaded prices and the credentials are deleted.
- Alternatively, use a sensor or enter the monthly prices by hand.

This integration does not contain or distribute GME prices.
[How to get the credentials and how to turn it off](docs/en/setup.md#gme-prices).

## Installation

Home Assistant **2026.10** or later is required.

### With HACS

1. Open **HACS**, then the three dots in the top right corner and **Custom repositories**.
2. Add `https://github.com/dario81/ha-resa-fotovoltaico`, type **Integration**.
3. Look for **Resa Fotovoltaico** and download it.
4. Restart Home Assistant.

### By hand

Copy the folder `custom_components/resa_fotovoltaico` to `config/custom_components/` and
restart Home Assistant.

## First steps

1. Go to **Settings → Devices & services → Add integration** and look for **Resa Fotovoltaico**.
2. Follow the steps: meters, contract, market prices, purchase price.
   The [setup guide](docs/en/setup.md) explains them one by one.
3. Open a dashboard, choose **Add card** and look for **Resa Fotovoltaico**.
4. Add your [earlier tariffs and the GSE payments](docs/en/setup.md#tariffs-payments-and-prices):
   the past becomes accurate.

## The card

| All the years | On a phone |
|---|---|
| ![Comparison of the years](docs/images/en/scheda-anni.png) | <img src="docs/images/en/telefono.png" alt="The card on a phone" width="260"> |

- **Months / Years**: one year at a time, or all together. Tap a year in the table to open its months.
- **Euro / Energy**: the yield in euros, or the kWh produced. The summary, the chart and the table all change.
- The **dash** on each column is the same month of the year before.
- The column **vs 2025** (or **vs year before**) is the difference, in euros or in kWh. It only counts the whole
  months that both years have: the running month, and a first month that started halfway, are left out.
- The **≈** sign marks an estimate: it disappears when you enter the final balance of the GSE.
- Tap a column, or hover over it, to see the exact values.

The [options of the card](docs/en/examples.md#the-card) are set from the user interface.

## The sensors

<img src="docs/images/en/sensori.png" alt="The list of the sensors" width="340" align="right">

| Sensor | What it tells |
|---|---|
| Savings | Euros not spent thanks to the energy used at home |
| GSE | Euros from the GSE for the exported energy |
| Yield | Savings plus GSE |
| Energy not bought | kWh of the system used at home |
| Self-consumption | Share of the production that was not exported |
| Self-sufficiency | Share of the consumption covered by the system |
| Expected balance | What the GSE still has to pay: for last year, or for this one if that is settled |
| Total yield | Everything, since the first day with data |

The first six exist for the current **month** and **year**. Without a contract with the GSE there is no
*GSE*, *Yield* or *Expected balance*; the last one exists only with scambio sul posto.

The values are updated every hour. In **Total yield** the `years` attribute holds the detail of each year.

<br clear="right">

## How accurate it is

- The **savings** are a direct calculation: kWh not bought times the price you pay.
- The **GSE** part is an estimate until you enter the real payments. For *scambio sul posto* it follows
  the ARERA formula. Tried on a real system with average monthly prices, it gave 5-7% more than what was
  paid over three years. Hourly prices should reduce the difference.
- **Ritiro dedicato** is *experimental*: it follows the rules, but has not been compared with real
  payments yet. If you use it, [tell how it went](https://github.com/dario81/ha-resa-fotovoltaico/issues).
- The connection to the **GME** follows the official guide, but has not been tried with the real
  service yet.

The sums are explained in [How the numbers are computed](docs/en/calculations.md). They do not replace the
documents of the GSE and must not be used for tax returns.

## Privacy

Everything is computed in your Home Assistant. The only external service is the GME, and only if you
choose it: it receives your credentials and the requested period, never your energy or your amounts.
The downloadable diagnostics hide the username and password.

## More guides

- [Setup, step by step](docs/en/setup.md)
- [Examples: cards, notifications and automations](docs/en/examples.md)
- [How the numbers are computed](docs/en/calculations.md)
- [Troubleshooting](docs/en/setup.md#troubleshooting)
- [For developers](CONTRIBUTING.md)

## Notes

An independent project, not connected with GSE, GME or ARERA. [MIT](LICENSE) licence: it covers the
code, not the data of the GME.
