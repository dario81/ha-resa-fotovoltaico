# Come sono fatti i calcoli

[← Pagina principale](../../README.md) · [English](../en/calculations.md)

Tutto parte dalle statistiche orarie dei contatori. Ogni ora il resoconto viene ricalcolato da capo.

## Risparmio da autoconsumo

```
energia non comprata = prodotta − immessa
risparmio            = energia non comprata × prezzo di acquisto
```

Il calcolo si fa ora per ora, con la fascia e la tariffa valide in quel momento.

> **Esempio.** In un mese produci 400 kWh e ne immetti 280. I 120 kWh rimasti in casa, a 0,25 €/kWh,
> valgono 30 €.

### Con una batteria

```
energia non comprata = prodotta − immessa − caricata + scaricata
```

- L'energia messa in batteria conta **quando la usi**, al prezzo di quell'ora.
- Le perdite della batteria riducono il risparmio, come nella realtà.
- Se la batteria si carica dalla rete, quella è energia comprata: in quell'ora il risparmio è negativo,
  e si recupera quando la usi. Con le fasce si vede così anche il guadagno di spostare i consumi.
- Se la produzione misurata comprende già la batteria, le due voci non vengono contate di nuovo.

## Autoconsumo e autosufficienza

```
autoconsumo     = 1 − immessa ÷ prodotta
autosufficienza = energia non comprata ÷ consumo della casa
consumo         = energia non comprata + prelevata
```

La prima dice quanto usi del tuo sole. La seconda quanta parte della casa va avanti con il tuo sole.

## Scambio sul posto

È la formula del Testo integrato dello scambio sul posto
([ARERA 570/2012/R/efr](https://www.arera.it/atti-e-provvedimenti/dettaglio/12/570-12), articolo 7), per la
bassa tensione e per anno solare:

```
CS = min(OE ; CEi) + CUSf × ES
```

| Sigla | Che cos'è |
|---|---|
| **OE** | Valore dell'energia prelevata: kWh × prezzo nazionale (PUN) |
| **CEi** | Valore dell'energia immessa: kWh × prezzo della tua zona |
| **ES** | Energia scambiata: il minore tra kWh immessi e prelevati nell'anno |
| **CUSf** | Corrispettivo unitario forfetario: rimborsa parte dei costi di rete e degli oneri |

Se l'energia immessa vale più di quella prelevata, la differenza è un'**eccedenza**: viene pagata, oppure
resta a credito per gli anni dopo.

> **Esempio.** In un anno prelevi 1.900 kWh, che valgono 209 €, e ne immetti 4.200, che valgono 441 €.
> Il CUSf è 0,065 €/kWh.
> Contributo: 209 + 0,065 × 1.900 = **332,50 €**. Eccedenza: 441 − 209 = **232 €**. In tutto **564,50 €**.

Il CUSf usato, in €/kWh:

| Anno | Domestica | Altra in bassa tensione |
|---|---|---|
| 2022 | 0,02816 | 0,02875 |
| 2023 | 0,04714 | 0,05399 |
| 2024 | 0,06420 | 0,07429 |
| 2025 | 0,06487 | 0,07794 |

ARERA pubblica quello di un anno nel marzo successivo. Fino ad allora si usa l'ultimo conosciuto e l'anno è
indicato come stima. I nuovi valori arrivano con gli aggiornamenti dell'integrazione.

**Conguaglio previsto** = stima dell'anno − acconti che hai scritto.

Non sono compresi i costi amministrativi trattenuti dal GSE e le eventuali tasse sulle eccedenze.

## Ritiro dedicato

*Sperimentale: non ancora confrontato con pagamenti reali.*

```
ricavo = energia immessa × prezzo della tua zona, ora per ora
```

Con il **prezzo minimo garantito** si calcolano entrambi i totali dell'anno e vale il maggiore.

## I prezzi di mercato

Per ogni ora si usa il primo prezzo disponibile:

1. quello orario, dal GME o dal sensore;
2. quello medio del mese, scritto a mano;
3. una stima: la media delle ore conosciute di quel mese o, se non ce ne sono, il prezzo del mese più vicino
   tra i precedenti. In questo caso il periodo è indicato come stima.

I prezzi medi mensili fanno perdere precisione: a mezzogiorno, quando il fotovoltaico immette di più,
l'energia di solito vale meno della media.

*Fonte dei prezzi, quando attiva: Gestore dei Mercati Energetici S.p.A. Solo per uso privato.*

## Quando scrivi i pagamenti veri

Il GSE paga per periodi lunghi, la scheda mostra i mesi. Il totale vero dell'anno viene diviso tra i mesi **in
proporzione alla stima di ciascuno**: la somma è esatta, la divisione è indicativa.

Se i contatori sono nati ad anno iniziato e l'impianto produceva già, il pagamento di quell'anno non viene
usato: comprende mesi che Home Assistant non ha visto.

## Che cosa non c'è

- Detrazioni fiscali, costo dell'impianto e manutenzione.
- Il *Conto Energia* e gli altri incentivi sulla produzione.
- Le comunità energetiche e l'autoconsumo a distanza.
- La media e l'alta tensione.
