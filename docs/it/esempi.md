# Esempi

[← Pagina principale](../../README.md) · [English](../en/examples.md)

I nomi delle entità sono quelli di un'installazione in italiano. Se i tuoi sono diversi, li trovi
nella pagina dell'integrazione.

## La scheda

Si aggiunge dall'interfaccia: **Aggiungi scheda → Resa Fotovoltaico**.

![Le impostazioni della scheda](../images/it/editor.png)

Da codice, con tutte le opzioni:

```yaml
type: custom:resa-fotovoltaico-card
title: Il nostro tetto   # "" per nasconderlo
view: months             # months = mesi, years = anni
unit: money              # money = euro, energy = kWh
table: true              # false = solo riepilogo e grafico
```

Tutte le opzioni sono facoltative. Con più impianti serve anche `entry`: sceglilo dall'interfaccia.

Per una pagina intera usa una vista di tipo **Pannello** con la sola scheda.

| Energia | Tema scuro |
|---|---|
| ![La vista in kWh](../images/it/scheda-energia.png) | <img src="../images/it/telefono-scuro.png" alt="Tema scuro sul telefono" width="260"> |

## Quattro riquadri

<img src="../images/it/riquadri.png" alt="Quattro riquadri con resa, autoconsumo e conguaglio" width="480">

```yaml
type: grid
columns: 2
square: false
cards:
  - type: tile
    entity: sensor.resa_fotovoltaico_resa_dell_anno
    name: Resa dell'anno
  - type: tile
    entity: sensor.resa_fotovoltaico_resa_del_mese
    name: Resa del mese
  - type: tile
    entity: sensor.resa_fotovoltaico_autoconsumo_dell_anno
    name: Autoconsumo
  - type: tile
    entity: sensor.resa_fotovoltaico_conguaglio_previsto
    name: Conguaglio previsto
```

## Il resoconto del mese, sul telefono

Il primo giorno del mese alle 9 arriva il risultato di quello appena finito. Cambia
`notify.mobile_app_telefono` con il tuo telefono.

```yaml
alias: Fotovoltaico, resoconto del mese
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
      ieri: "{{ (now() - timedelta(days=1)).strftime('%Y-%m-%d') }}"
      mese: >-
        {{ report.months
           | selectattr('year', 'eq', ieri[:4] | int)
           | selectattr('month', 'eq', ieri[5:7] | int)
           | first | default(none) }}
  - condition: template
    value_template: "{{ mese is not none }}"
  - action: notify.mobile_app_telefono
    data:
      title: Il fotovoltaico del mese scorso
      message: >-
        Ha reso {{ mese.total | round(0) | int }} €:
        {{ mese.produced | round(0) | int }} kWh prodotti,
        {{ (mese.self_consumption * 100) | round(0) | int }}% usati in casa.
mode: single
```

## Il promemoria del conguaglio

Il conguaglio dello scambio sul posto arriva di solito tra maggio e giugno dell'anno dopo. Questo
promemoria, il 1° luglio, compare solo se l'anno scorso è ancora aperto.

```yaml
alias: Fotovoltaico, conguaglio da scrivere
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
      title: Conguaglio del GSE
      message: >-
        È arrivato il conguaglio del {{ now().year - 1 }}? Scrivilo in Impostazioni,
        Dispositivi e servizi, Resa Fotovoltaico.
mode: single
```

## Quanto manca a ripagare l'impianto

Un aiutante **Template → Sensore**, con unità `€`. Al posto di 9000 scrivi quanto hai speso, tolte le
detrazioni fiscali.

```jinja
{{ [9000 - states('sensor.resa_fotovoltaico_resa_totale') | float, 0] | max | round(0) }}
```

*Resa totale* parte dal primo giorno con i dati. Se l'impianto è più vecchio, togli da 9000 quello che
aveva già reso.

In **Disponibilità** scrivi
`{{ has_value('sensor.resa_fotovoltaico_resa_totale') }}`, così dopo un riavvio non compare un valore sbagliato.

## L'azione `resa_fotovoltaico.get_report`

Restituisce tutto il resoconto. Provala in **Strumenti per sviluppatori → Azioni**.

```yaml
action: resa_fotovoltaico.get_report
response_variable: report
```

La risposta contiene le liste `months` e `years`. Per ogni periodo:

| Campo | Significato |
|---|---|
| `year`, `month` | Anno e mese (il mese solo in `months`) |
| `produced`, `exported`, `imported` | Energia prodotta, immessa e prelevata, in kWh |
| `charged`, `discharged` | Energia caricata e scaricata dalla batteria, in kWh |
| `not_bought`, `consumed` | Energia non comprata e consumo della casa, in kWh |
| `self_consumption`, `self_sufficiency` | Autoconsumo e autosufficienza, da 0 a 1 |
| `savings`, `gse`, `total` | Risparmio, GSE e somma, in euro. `gse` è vuoto senza contratto |
| `estimated` | Vero se manca una tariffa o un prezzo di quel periodo |
| `gse_estimate`, `advances`, `balance` | Solo in `years`: stima, acconti e conguaglio, in euro |
| `whole` | Solo in `months`: falso per il mese in corso e per il primo, se i contatori sono partiti dopo il giorno 1 |
| `settled` | Solo in `years`: vero se hai scritto il conguaglio |

`uses_gme` è vero quando i prezzi arrivano dal GME. In quel caso vale il
[solo uso privato](configurazione.md#prezzi-del-gme): non pubblicare i risultati.

Con più impianti aggiungi `config_entry_id`.
