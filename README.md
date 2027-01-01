<img src="custom_components/resa_fotovoltaico/brand/icon@2x.png" alt="" width="96" align="right">

# Resa Fotovoltaico

**Italiano** · [English](README.en.md)

Integrazione per [Home Assistant](https://www.home-assistant.io) che calcola quanto rende
in euro un impianto fotovoltaico in Italia, mese per mese e anno per anno:

- quanto **risparmi** con l'energia che usi in casa invece di comprarla, anche con una batteria;
- quanto ti paga il **GSE** per quella che immetti in rete, con lo *scambio sul posto* o il *ritiro dedicato*.

Usa i contatori che hai già in Home Assistant e legge anche il passato: se le statistiche
ci sono, vedi subito gli anni precedenti.

![La scheda con i mesi dell'anno: riepilogo, grafico e tabella](docs/images/it/scheda-mesi.png)

*In tutta la documentazione l'impianto, i prezzi e i pagamenti sono inventati.*

## Che cosa offre

- **Configurazione dall'interfaccia**, con i contatori presi dalla dashboard Energia.
- **Una scheda** per le plance, per computer, tablet e telefono, in chiaro e in scuro.
  Dove c'è spazio, da 1080 pixel in su, la tabella sta accanto al grafico.
- **14 sensori** con risparmio, GSE, autoconsumo e autosufficienza del mese e dell'anno.
- **Un'azione** che restituisce tutto il resoconto, per notifiche e automazioni.
- **Tariffe che cambiano nel tempo**, a prezzo unico o a fasce. Ogni mese tiene il suo prezzo.
- **Pagamenti veri**: quando scrivi quelli ricevuti dal GSE, prendono il posto della stima.

## ⚠️ I prezzi del GME sono solo per uso privato

Per stimare quello che paga il GSE servono i prezzi del mercato elettrico, pubblicati dal
Gestore dei Mercati Energetici (GME). L'integrazione può scaricarli con le **tue** credenziali.

- Il GME consente di usare i suoi dati **solo a scopo privato e informativo**. Sono vietati
  ogni uso economico o commerciale e la diffusione dei dati ad altri.
- Se usi Home Assistant per un'attività, o se mostri i dati ad altri, **non scegliere il GME**.
- La configurazione mostra questo avviso e non va avanti finché non lo accetti.
- Puoi **disattivare il GME** quando vuoi: i prezzi scaricati e le credenziali vengono cancellati.
- In alternativa puoi usare un sensore o scrivere a mano i prezzi mensili.

Questa integrazione non contiene né distribuisce prezzi del GME.
[Come avere le credenziali e come disattivarlo](docs/it/configurazione.md#prezzi-del-gme).

## Installazione

Serve Home Assistant **2026.10** o successivo.

### Con HACS

1. Apri **HACS**, poi i tre puntini in alto a destra e **Archivi digitali personalizzati** (*Custom repositories*).
2. Aggiungi `https://github.com/dario81/ha-resa-fotovoltaico`, tipo **Integrazione**.
3. Cerca **Resa Fotovoltaico** e scaricala.
4. Riavvia Home Assistant.

### A mano

Copia la cartella `custom_components/resa_fotovoltaico` in `config/custom_components/` e
riavvia Home Assistant.

## Primi passi

1. Vai in **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** e cerca **Resa Fotovoltaico**.
2. Segui i passaggi: contatori, contratto, prezzi di mercato, prezzo di acquisto.
   La [guida alla configurazione](docs/it/configurazione.md) li spiega uno per uno.
3. Apri una plancia, scegli **Aggiungi scheda** e cerca **Resa Fotovoltaico**.
4. Aggiungi le [tariffe precedenti e i pagamenti del GSE](docs/it/configurazione.md#tariffe-pagamenti-e-prezzi):
   il passato diventa preciso.

## La scheda

| Tutti gli anni | Sul telefono |
|---|---|
| ![Confronto tra gli anni](docs/images/it/scheda-anni.png) | <img src="docs/images/it/telefono.png" alt="La scheda sul telefono" width="260"> |

- **Mesi / Anni**: un anno alla volta, o tutti insieme. Toccando un anno nella tabella si aprono i suoi mesi.
- **Euro / Energia**: la resa in euro, o i kWh prodotti. Cambiano il riepilogo, il grafico e la tabella.
- Il **trattino** su ogni colonna è lo stesso mese dell'anno prima.
- La colonna **Sul 2025** (o **Sull'anno prima**) è la differenza, in euro o in kWh. Conta solo i mesi interi
  presenti in entrambi gli anni: il mese in corso e un primo mese iniziato a metà restano fuori.
- Il segno **≈** indica una stima: sparisce quando scrivi il conguaglio del GSE.
- Toccando una colonna, o passandoci sopra, compaiono i valori precisi.

Le [opzioni della scheda](docs/it/esempi.md#la-scheda) si scelgono dall'interfaccia.

## I sensori

<img src="docs/images/it/sensori.png" alt="L'elenco dei sensori" width="340" align="right">

| Sensore | Che cosa dice |
|---|---|
| Risparmio | Euro non spesi grazie all'energia usata in casa |
| GSE | Euro dal GSE per l'energia immessa |
| Resa | Risparmio più GSE |
| Energia non comprata | kWh dell'impianto usati in casa |
| Autoconsumo | Parte della produzione che non è finita in rete |
| Autosufficienza | Parte dei consumi coperta dall'impianto |
| Conguaglio previsto | Quello che il GSE deve ancora pagare: per l'anno scorso, o per questo se quello è chiuso |
| Resa totale | Tutto, dal primo giorno con i dati |

I primi sei esistono per il **mese** e per l'**anno** in corso. Senza un contratto con il
GSE mancano *GSE*, *Resa* e *Conguaglio previsto*, che esiste solo con lo scambio sul posto.

I valori si aggiornano ogni ora. In **Resa totale** l'attributo `years` contiene il dettaglio di ogni anno.

<br clear="right">

## Quanto è precisa

- Il **risparmio** è un calcolo diretto: kWh non comprati per il prezzo che paghi.
- Il **GSE** è una stima, finché non scrivi i pagamenti veri. Per lo *scambio sul posto* segue la
  formula di ARERA. Provata su un impianto reale con i prezzi medi mensili, ha dato il 5-7% in
  più di quanto pagato in tre anni. I prezzi orari dovrebbero ridurre la differenza.
- Il **ritiro dedicato** è *sperimentale*: segue le regole, ma non è ancora stato confrontato con
  pagamenti reali. Se lo usi, [racconta com'è andata](https://github.com/dario81/ha-resa-fotovoltaico/issues).
- Il collegamento al **GME** segue la guida ufficiale, ma non è ancora stato provato con il
  servizio reale.

I conti sono spiegati in [Come sono fatti i calcoli](docs/it/calcoli.md). Non sostituiscono i
documenti del GSE e non vanno usati per dichiarazioni fiscali.

## Privacy

I calcoli avvengono nel tuo Home Assistant. L'unico servizio esterno è il GME, e solo se lo
scegli: riceve le tue credenziali e il periodo richiesto, mai la tua energia o i tuoi importi.
La diagnostica scaricabile nasconde nome utente e password.

## Altre guide

- [Configurazione, passo per passo](docs/it/configurazione.md)
- [Esempi: schede, notifiche e automazioni](docs/it/esempi.md)
- [Come sono fatti i calcoli](docs/it/calcoli.md)
- [Risoluzione dei problemi](docs/it/configurazione.md#se-qualcosa-non-va)
- [Per chi sviluppa](CONTRIBUTING.md) (in inglese)

## Note

Progetto indipendente, non collegato a GSE, GME o ARERA. Licenza [MIT](LICENSE): vale per il
codice, non per i dati del GME.
