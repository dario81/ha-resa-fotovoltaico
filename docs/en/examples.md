# Examples

[← Main page](../../README.en.md) · [Italiano](../it/esempi.md)

The entity names are those of an installation in English. If yours are different, you find them on
the page of the integration.

## The card

Add it from the user interface: **Add card → Resa Fotovoltaico**.

![The settings of the card](../images/en/editor.png)

In YAML, with all the options:

```yaml
type: custom:resa-fotovoltaico-card
title: Our roof   # "" to hide it
view: months      # or years
unit: money       # or energy
table: true       # false = summary and chart only
```

All the options are optional. With more than one system `entry` is needed too: choose it from the user interface.

For a whole page, use a view of type **Panel** with just this card.

| Energy | Dark theme |
|---|---|
| ![The view in kWh](../images/en/scheda-energia.png) | <img src="../images/en/telefono-scuro.png" alt="Dark theme on a phone" width="260"> |

## Four tiles

<img src="../images/en/riquadri.png" alt="Four tiles with yield, self-consumption and balance" width="480">

```yaml
type: grid
columns: 2
square: false
cards:
  - type: tile
    entity: sensor.resa_fotovoltaico_yield_this_year
    name: Yield this year
  - type: tile
    entity: sensor.resa_fotovoltaico_yield_this_month
    name: Yield this month
  - type: tile
    entity: sensor.resa_fotovoltaico_self_consumption_this_year
    name: Self-consumption
  - type: tile
    entity: sensor.resa_fotovoltaico_expected_balance
    name: Expected balance
```

## The report of the month, on your phone

On the first day of the month at 9 you receive the result of the month that has just ended. Replace
`notify.mobile_app_phone` with your phone.

```yaml
alias: Solar, report of the month
triggers:
  - trigger: time
    at: "09:00:00"
conditions:
  - condition: template
    value_template: "{{ now().day == 1 }}"
actions:
  - action: resa_fotovoltaico.get_report
    response_variable: report
  - variables:
      yesterday: "{{ (now() - timedelta(days=1)).strftime('%Y-%m-%d') }}"
      month_data: >-
        {{ report.months
           | selectattr('year', 'eq', yesterday[:4] | int)
           | selectattr('month', 'eq', yesterday[5:7] | int)
           | first | default(none) }}
  - condition: template
    value_template: "{{ month_data is not none }}"
  - action: notify.mobile_app_phone
    data:
      title: Your solar system last month
      message: >-
        It was worth €{{ month_data.total | round(0) | int }}:
        {{ month_data.produced | round(0) | int }} kWh produced,
        {{ (month_data.self_consumption * 100) | round(0) | int }}% used at home.
mode: single
```

## A reminder for the final balance

The final balance of scambio sul posto usually arrives between May and June of the following year. This
reminder, on 1 July, appears only if last year is still open.

```yaml
alias: Solar, final balance to enter
triggers:
  - trigger: time
    at: "10:00:00"
conditions:
  - condition: template
    value_template: "{{ now().month == 7 and now().day == 1 }}"
actions:
  - action: resa_fotovoltaico.get_report
    response_variable: report
  - condition: template
    value_template: >-
      {{ report.years
         | selectattr('year', 'eq', now().year - 1)
         | rejectattr('settled') | list | count > 0 }}
  - action: persistent_notification.create
    data:
      title: Final balance of the GSE
      message: >-
        Did the final balance of {{ now().year - 1 }} arrive? Enter it in Settings,
        Devices & services, Resa Fotovoltaico.
mode: single
```

## How much is left to pay back the system

A **Template → Sensor** helper, with unit `€`. Instead of 9000 enter what you spent, less the tax
deductions.

```jinja
{{ [9000 - states('sensor.resa_fotovoltaico_total_yield') | float, 0] | max | round(0) }}
```

*Total yield* starts on the first day with data. If the system is older, subtract from 9000 what it had
already yielded.

In **Availability** enter
`{{ has_value('sensor.resa_fotovoltaico_total_yield') }}`, so that no wrong value appears after a restart.

## The `resa_fotovoltaico.get_report` action

It returns the whole report. Try it in **Developer tools → Actions**.

```yaml
action: resa_fotovoltaico.get_report
response_variable: report
```

The answer contains the lists `months` and `years`. For each period:

| Field | Meaning |
|---|---|
| `year`, `month` | Year and month (the month only in `months`) |
| `produced`, `exported`, `imported` | Energy produced, exported and imported, in kWh |
| `charged`, `discharged` | Energy charged to and discharged from the battery, in kWh |
| `not_bought`, `consumed` | Energy not bought and consumption of the house, in kWh |
| `self_consumption`, `self_sufficiency` | Self-consumption and self-sufficiency, from 0 to 1 |
| `savings`, `gse`, `total` | Savings, GSE and their sum, in euros. `gse` is empty without a contract |
| `estimated` | True if a tariff or a price of that period is missing |
| `gse_estimate`, `advances`, `balance` | Only in `years`: estimate, advances and final balance, in euros |
| `whole` | Only in `months`: false for the running month, and for the first one if the meters started after day 1 |
| `settled` | Only in `years`: true if you entered the final balance |

`uses_gme` is true when the prices come from the GME. In that case they are for
[private use only](setup.md#gme-prices): do not publish the results.

With more than one system add `config_entry_id`.
