# Setup

[← Main page](../../README.en.md) · [Italiano](../it/configurazione.md)

- [Before you start](#before-you-start)
- [1. The meters](#1-the-meters)
- [2. The contract](#2-the-contract)
- [3. The market prices](#3-the-market-prices)
- [GME prices](#gme-prices)
- [4. The purchase price](#4-the-purchase-price)
- [Tariffs, payments and prices](#tariffs-payments-and-prices)
- [Changing your mind](#changing-your-mind)
- [Troubleshooting](#troubleshooting)

## Before you start

You need three energy meters in kWh (or Wh, or MWh) that grow over time:

| Meter | Where it usually comes from |
|---|---|
| Energy **produced** | Inverter |
| Energy **exported** to the grid | Meter at the entrance of the house, or inverter |
| Energy **imported** from the grid | Meter at the entrance of the house, or inverter |

With a battery you also need the energy **charged** and **discharged**.

If you already use the [Energy dashboard](https://www.home-assistant.io/docs/energy/), you have everything.
If you only have the power in watts, first create a *Riemann sum integral* helper for each measure.

Have an electricity bill at hand too and, for the past, the payments received from the GSE.

Then go to **Settings → Devices & services → Add integration** and look for **Resa Fotovoltaico**.

## 1. The meters

<img src="../images/en/contatori.png" alt="Choice of the meters" width="420">

The meters of the Energy dashboard are already filled in: usually you only have to check them.

- **More meters for one item**: choose them all, they are added up. Useful with several inverters, or if you
  replaced a meter and want to keep the old years.
- **Battery**: fill in both fields, or neither.
- **The production already includes the battery**: this concerns some hybrid inverters, which measure the
  energy *after* the battery. To find out, look at an evening with the battery in use: if the "production"
  grows at night, turn the option on.

The report starts on the first day on which all three meters exist.

## 2. The contract

<img src="../images/en/contratto.png" alt="Choice of the contract" width="420">

| Choice | When |
|---|---|
| **Scambio sul posto** | You receive advances, and a final balance the year after. It is closed to new systems, but those who have it keep it until it expires |
| **Ritiro dedicato** *(experimental)* | The GSE buys the exported energy |
| **Neither** | Only the savings count. The question about market prices is skipped too |

If you do not remember it, the contract is shown in the customer area of the GSE.

### Scambio sul posto

<img src="../images/en/scambio.png" alt="Options of scambio sul posto" width="420">

- **Supply**: *Home* for a house. It changes a part of the contribution, the flat unit rate.
- **Surplus**: *Paid out* if you asked the GSE to pay it, *Kept as credit* otherwise.
  It matters only in the years in which the exported energy is worth more than the imported one.

### Ritiro dedicato

Enter the **guaranteed minimum price** only if you asked the GSE for it. In that case, for each year, the
higher of the minimum and the market price is used.

## 3. The market prices

<img src="../images/en/prezzi.png" alt="Choice of the source of the prices" width="420">

| Source | Pros | Cons |
|---|---|---|
| **GME** | Hourly prices, automatic | Requires a free registration. **Private use only** |
| **A sensor** | Automatic, no registration with the GME | Requires a sensor with the hourly price; the past must be filled in by hand |
| **By hand** | No external service | Average monthly prices to keep up to date: less accurate estimate |

Monthly prices entered by hand work with every source: they fill the missing periods.

The **sensor** must be in €/kWh or €/MWh and keep statistics. Choose the price of your zone and, if you have
it, the national one (PUN).

## GME prices

<img src="../images/en/gme.png" alt="Warning about private use and GME credentials" width="420">

> ⚠️ **Private use only.** The GME allows its data to be used only for private and informational purposes. Any
> economic or commercial use, and sharing the data with others, is forbidden. If this is not your case, choose
> another source.

### Getting the credentials

1. Fill in the [registration request](https://api.mercatoelettrico.org/users/RegistrationForm/RegistrationRequest)
   on the GME website. It is free. The activation can take some days.
2. You will receive a temporary password: **change it on the GME website** before using it here, otherwise it
   is refused.
3. Enter the username and password in the setup and choose the **market zone** of your system.

In the meantime you can choose *Monthly prices written by hand* and switch to the GME later.

| Zone | Regions |
|---|---|
| North | Aosta Valley, Piedmont, Liguria, Lombardy, Trentino-Alto Adige, Veneto, Friuli-Venezia Giulia, Emilia-Romagna |
| Centre-North | Tuscany, Marche |
| Centre-South | Lazio, Abruzzo, Campania, Umbria |
| South | Molise, Apulia, Basilicata |
| Calabria, Sicily, Sardinia | The regions themselves |

### What happens next

- The prices arrive three months at a time, at each update, starting from the most recent. Completing several
  years takes some hours. Meanwhile the months without a price are marked as estimates.
- The password lasts **six months**. When it expires, Home Assistant asks you for the new one.
- If the GME does not answer, the prices already downloaded remain valid.

### Turning off the GME

1. Go to **Settings → Devices & services → Resa Fotovoltaico** and press the **gear**.
2. Confirm the contract. In **Market prices** choose another source.

The credentials and the downloaded prices are deleted. From then on the GME is no longer contacted.

## 4. The purchase price

<img src="../images/en/prezzo-acquisto.png" alt="Purchase price of the energy" width="420">

It is the price of **one more kWh**: what you do not pay when you use the energy of your roof.

1. Take a bill and add up all the items that depend on the kWh: energy, network, system charges, duties and VAT.
2. Divide by the kWh billed.
3. **Leave out** fixed fees, the power fee and the TV licence: you pay them anyway.

If you pay by time bands, fill in **F1** and **F2**. Add **F3** only if it differs from F2.

| Band | Hours |
|---|---|
| F1 | Monday to Friday 8-19 |
| F2 | Monday to Friday 7-8 and 19-23, Saturday 7-23 |
| F3 | Nights 23-7, Sundays and national holidays |

## Tariffs, payments and prices

After the first setup, the page of the integration has three more buttons.

![The page of the integration](../images/en/integrazione.png)

### Add a tariff

One for each period in which the price changed. The first day is enough: it lasts until the next one. The
oldest tariff is also used for the months before it, and their savings are marked as an estimate.

### Add a GSE payment

<img src="../images/en/pagamento.png" alt="GSE payment" width="420">

One for each year. What counts is the year **the money refers to**, not the one in which it arrived:

- **Advances**: the sum of those received for that year.
- **Final balance**: for scambio sul posto it arrives the year after. Leave it empty until then.

> **Example.** The advances of 2025 and the balance that arrived in June 2026 both go in **2025**.

With the final balance the year is closed: the real amounts replace the estimate and the ≈ sign disappears.
For ritiro dedicato, when you have received everything enter the total in the advances and **0** in the balance.

### Add market prices

The average price of each month in €/kWh. Divide €/MWh by 1000: 112.5 €/MWh becomes 0.1125.
Enter only the months you know.

## Changing your mind

| What | Where |
|---|---|
| Contract, source of the prices, credentials | **Gear** next to *Resa Fotovoltaico* |
| Meters and battery | Three dots → **Reconfigure** |
| A tariff, a payment, a year of prices | **Gear** on its row |
| Removing everything | Three dots → **Delete**. Statistics and meters stay where they are |

Everything is computed again each time: you can correct the past too, without losing anything.

## Troubleshooting

### These meters have no statistics yet

Home Assistant computes them every hour. If the meter is new, wait for the next hour. If nothing changes, check
it in **Developer tools → Statistics**.

### The solar meters do not agree

In *Settings → Repairs*. In some hours more energy leaves the house than was produced. Usually import and export
are swapped, or the production already includes the battery and the option is off.

### The first year looks low

The meters were probably created when the year had already started. The card says so, for example with *from Oct*.

### The GME refuses the password

The password received by email must first be changed on the GME website. After six months it expires.

### The GSE estimate is far from the payments

Check that the payments are in the year they refer to, the market zone and the *Supply* field.

### The card is not in the list

Reload the page after clearing the browser cache. In the phone app, reset the frontend cache from the settings of
the app.

### Anything else

Download the diagnostics from the three dots of the integration and
[open an issue](https://github.com/dario81/ha-resa-fotovoltaico/issues). The credentials are hidden, but your
amounts and consumption are there: look at the file before attaching it.
