# How the numbers are computed

[← Main page](../../README.en.md) · [Italiano](../it/calcoli.md)

Everything starts from the hourly statistics of the meters. Every hour the report is computed again from scratch.

## Savings from self-consumption

```
energy not bought = produced − exported
savings           = energy not bought × purchase price
```

This is done hour by hour, with the time band and the tariff valid at that moment.

> **Example.** In a month you produce 400 kWh and export 280. The 120 kWh left at home, at 0.25 €/kWh, are worth
> €30.

### With a battery

```
energy not bought = produced − exported − charged + discharged
```

- The energy stored in the battery counts **when you use it**, at the price of that hour.
- The losses of the battery reduce the savings, as they do in reality.
- If the battery charges from the grid, that energy is bought: the savings of that hour are negative, and are
  recovered when you use it. With time bands this also shows the gain of moving the consumption.
- If the measured production already includes the battery, the two items are not counted again.

## Self-consumption and self-sufficiency

```
self-consumption = 1 − exported ÷ produced
self-sufficiency = energy not bought ÷ consumption of the house
consumption      = energy not bought + imported
```

The first tells how much of your sun you use. The second how much of the house runs on your sun.

## Scambio sul posto

This is the formula of the rules on net metering
([ARERA 570/2012/R/efr](https://www.arera.it/atti-e-provvedimenti/dettaglio/12/570-12), article 7), for low
voltage and for a calendar year:

```
CS = min(OE ; CEi) + CUSf × ES
```

| Symbol | What it is |
|---|---|
| **OE** | Value of the imported energy: kWh × national price (PUN) |
| **CEi** | Value of the exported energy: kWh × price of your zone |
| **ES** | Exchanged energy: the smaller of the kWh exported and imported in the year |
| **CUSf** | Flat unit rate: refunds part of the network costs and charges |

If the exported energy is worth more than the imported one, the difference is a **surplus**: it is paid out, or
kept as a credit for the following years.

> **Example.** In a year you import 1,900 kWh, worth €209, and export 4,200, worth €441. The CUSf is 0.065 €/kWh.
> Contribution: 209 + 0.065 × 1,900 = **€332.50**. Surplus: 441 − 209 = **€232**. In total **€564.50**.

The CUSf used, in €/kWh:

| Year | Home | Other in low voltage |
|---|---|---|
| 2022 | 0.02816 | 0.02875 |
| 2023 | 0.04714 | 0.05399 |
| 2024 | 0.06420 | 0.07429 |
| 2025 | 0.06487 | 0.07794 |

ARERA publishes the rate of a year in the following March. Until then the last known one is used and the year is
marked as an estimate. New rates come with the updates of the integration.

**Expected balance** = estimate of the year − advances you entered.

The administrative costs withheld by the GSE and any taxes on the surplus are not included.

## Ritiro dedicato

*Experimental: not compared with real payments yet.*

```
revenue = exported energy × price of your zone, hour by hour
```

With the **guaranteed minimum price** both totals of the year are computed and the higher one is used.

## The market prices

For each hour the first available price is used:

1. the hourly one, from the GME or the sensor;
2. the average of the month, entered by hand;
3. an estimate: the average of the known hours of that month or, if there are none, the price of the closest
   earlier month. In this case the period is marked as an estimate.

Average monthly prices are less accurate: at noon, when solar systems export the most, energy is usually worth
less than the average.

*Source of the prices, when turned on: Gestore dei Mercati Energetici S.p.A. Private use only.*

## When you enter the real payments

The GSE pays for long periods, the card shows months. The real total of the year is divided among the months **in
proportion to the estimate of each one**: the sum is exact, the division is indicative.

If the meters were created when the year had already started and the system was already producing, the payment of
that year is not used: it includes months that Home Assistant did not see.

## What is not included

- Tax deductions, cost of the system and maintenance.
- The *Conto Energia* and the other incentives on production.
- Energy communities and remote self-consumption.
- Medium and high voltage.
