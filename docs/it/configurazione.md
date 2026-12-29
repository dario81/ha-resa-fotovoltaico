# Configurazione

[← Pagina principale](../../README.md) · [English](../en/setup.md)

- [Prima di cominciare](#prima-di-cominciare)
- [1. I contatori](#1-i-contatori)
- [2. Il contratto](#2-il-contratto)
- [3. I prezzi di mercato](#3-i-prezzi-di-mercato)
- [Prezzi del GME](#prezzi-del-gme)
- [4. Il prezzo di acquisto](#4-il-prezzo-di-acquisto)
- [Tariffe, pagamenti e prezzi](#tariffe-pagamenti-e-prezzi)
- [Cambiare idea](#cambiare-idea)
- [Se qualcosa non va](#se-qualcosa-non-va)

## Prima di cominciare

Servono tre contatori di energia in kWh (o Wh, o MWh), che crescono nel tempo:

| Contatore | Dove si trova di solito |
|---|---|
| Energia **prodotta** | Inverter |
| Energia **immessa** in rete | Misuratore all'ingresso di casa, o inverter |
| Energia **prelevata** dalla rete | Misuratore all'ingresso di casa, o inverter |

Con una batteria servono anche l'energia **caricata** e quella **scaricata**.

Se usi già la [dashboard Energia](https://www.home-assistant.io/docs/energy/), hai tutto. Se hai
solo la potenza in watt, crea prima un aiutante *Integrale di Riemann* per ogni misura.

Conviene avere anche una bolletta della luce e, per il passato, i pagamenti ricevuti dal GSE.

Poi vai in **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** e cerca **Resa Fotovoltaico**.

## 1. I contatori

<img src="../images/it/contatori.png" alt="Scelta dei contatori" width="420">

I contatori della dashboard Energia sono già compilati: di solito basta controllare.

- **Più contatori per una voce**: sceglili tutti, vengono sommati. Serve con più inverter, o se hai
  sostituito un contatore e vuoi conservare gli anni vecchi.
- **Batteria**: compila entrambe le voci, oppure nessuna.
- **La produzione comprende già la batteria**: riguarda alcuni inverter ibridi, che misurano
  l'energia *dopo* la batteria. Per capirlo guarda una sera con la batteria in uso: se di notte la
  "produzione" cresce, attiva l'opzione.

I calcoli partono dal primo giorno in cui esistono tutti e tre i contatori.

## 2. Il contratto

<img src="../images/it/contratto.png" alt="Scelta del contratto" width="420">

| Scelta | Quando |
|---|---|
| **Scambio sul posto** | Ricevi acconti e un conguaglio l'anno dopo. Non è più aperto ai nuovi impianti, ma chi ce l'ha lo mantiene fino alla scadenza |
| **Ritiro dedicato** *(sperimentale)* | Il GSE compra l'energia immessa |
| **Nessuno dei due** | Conta solo il risparmio. Salta anche la domanda sui prezzi di mercato |

Se non lo ricordi, il contratto è indicato nell'area clienti del GSE.

### Scambio sul posto

<img src="../images/it/scambio.png" alt="Opzioni dello scambio sul posto" width="420">

- **Fornitura**: *Domestica* per una casa. Cambia una parte del contributo, il corrispettivo unitario forfetario.
- **Eccedenze**: *Liquidate* se hai chiesto al GSE di pagarle, *Tenute a credito* altrimenti.
  Conta solo negli anni in cui l'energia immessa vale più di quella prelevata.

### Ritiro dedicato

Il **prezzo minimo garantito** si scrive solo se l'hai chiesto al GSE. In quel caso, per ogni
anno, si usa il maggiore tra il minimo e il prezzo di mercato.

## 3. I prezzi di mercato

<img src="../images/it/prezzi.png" alt="Scelta della fonte dei prezzi" width="420">

| Fonte | Pro | Contro |
|---|---|---|
| **GME** | Prezzi orari, automatici | Serve una registrazione gratuita. **Solo per uso privato** |
| **Un sensore** | Automatico, senza registrazione al GME | Serve un sensore con il prezzo orario; il passato va completato a mano |
| **A mano** | Nessun servizio esterno | Prezzi medi mensili da aggiornare: stima meno precisa |

I prezzi mensili scritti a mano funzionano con tutte le fonti: riempiono i periodi che mancano.

Il **sensore** deve essere in €/kWh o €/MWh e conservare le statistiche. Indica il prezzo della tua
zona e, se lo hai, quello nazionale (PUN).

## Prezzi del GME

<img src="../images/it/gme.png" alt="Avviso sul solo uso privato e credenziali del GME" width="420">

> ⚠️ **Solo per uso privato.** Il GME consente di usare i suoi dati solo a scopo privato e
> informativo. Sono vietati ogni uso economico o commerciale e la diffusione dei dati ad altri. Se
> non è il tuo caso, scegli un'altra fonte.

### Avere le credenziali

1. Compila la [richiesta di registrazione](https://api.mercatoelettrico.org/users/RegistrationForm/RegistrationRequest)
   sul sito del GME. È gratuita. L'attivazione può richiedere alcuni giorni.
2. Riceverai una password provvisoria: **cambiala sul sito del GME** prima di usarla qui, altrimenti
   viene rifiutata.
3. Scrivi nome utente e password nella configurazione e scegli la **zona di mercato** del tuo impianto.

Nel frattempo puoi scegliere *Prezzi mensili scritti a mano* e passare al GME più avanti.

| Zona | Regioni |
|---|---|
| Nord | Valle d'Aosta, Piemonte, Liguria, Lombardia, Trentino-Alto Adige, Veneto, Friuli-Venezia Giulia, Emilia-Romagna |
| Centro Nord | Toscana, Marche |
| Centro Sud | Lazio, Abruzzo, Campania, Umbria |
| Sud | Molise, Puglia, Basilicata |
| Calabria, Sicilia, Sardegna | Le rispettive regioni |

### Che cosa succede dopo

- I prezzi arrivano tre mesi alla volta, a ogni aggiornamento, dal più recente. Per completare
  diversi anni servono alcune ore. Intanto i mesi senza prezzo sono indicati come stime.
- La password dura **sei mesi**. Quando scade, Home Assistant ti chiede quella nuova.
- Se il GME non risponde, restano validi i prezzi già scaricati.

### Disattivare il GME

1. Vai in **Impostazioni → Dispositivi e servizi → Resa Fotovoltaico** e premi l'**ingranaggio**.
2. Conferma il contratto. In **Prezzi di mercato** scegli un'altra fonte.

Credenziali e prezzi scaricati vengono cancellati. Da quel momento il GME non viene più contattato.

## 4. Il prezzo di acquisto

<img src="../images/it/prezzo-acquisto.png" alt="Prezzo di acquisto dell'energia" width="420">

È il prezzo di **un kWh in più**: quello che non paghi quando usi l'energia del tetto.

1. Prendi una bolletta e somma tutte le voci che dipendono dai kWh: energia, rete, oneri, accise e IVA.
2. Dividi per i kWh fatturati.
3. **Lascia fuori** quote fisse, quota potenza e canone TV: le paghi comunque.

Se paghi a fasce, compila **F1** e **F2**. Aggiungi **F3** solo se è diversa da F2.

| Fascia | Ore |
|---|---|
| F1 | Lunedì-venerdì 8-19 |
| F2 | Lunedì-venerdì 7-8 e 19-23, sabato 7-23 |
| F3 | Notte 23-7, domeniche e festivi nazionali |

## Tariffe, pagamenti e prezzi

Dopo la prima configurazione, la pagina dell'integrazione ha tre pulsanti in più.

![La pagina dell'integrazione](../images/it/integrazione.png)

### Aggiungi una tariffa

Una per ogni periodo in cui il prezzo è cambiato. Basta il giorno di inizio: vale fino alla
successiva. Per i mesi prima della tariffa più vecchia si usa quella, e il risparmio è indicato come stima.

### Aggiungi un pagamento GSE

<img src="../images/it/pagamento.png" alt="Pagamento del GSE" width="420">

Uno per ogni anno. Conta l'anno **a cui si riferiscono i soldi**, non quello in cui sono arrivati:

- **Acconti**: la somma di quelli ricevuti per quell'anno.
- **Conguaglio**: per lo scambio sul posto arriva l'anno dopo. Fino ad allora lascia vuoto.

> **Esempio.** Gli acconti del 2025 e il conguaglio arrivato a giugno 2026 vanno tutti nel **2025**.

Con il conguaglio, l'anno è chiuso: gli importi veri sostituiscono la stima e il segno ≈ sparisce.
Per il ritiro dedicato, quando hai ricevuto tutto scrivi il totale negli acconti e **0** nel conguaglio.

### Aggiungi prezzi di mercato

Il prezzo medio di ogni mese in €/kWh. Da €/MWh si divide per 1000: 112,5 €/MWh diventa 0,1125.
Scrivi solo i mesi che conosci.

## Cambiare idea

| Che cosa | Dove |
|---|---|
| Contratto, fonte dei prezzi, credenziali | **Ingranaggio** accanto a *Resa Fotovoltaico* |
| Contatori e batteria | Tre puntini → **Riconfigura** |
| Una tariffa, un pagamento, un anno di prezzi | **Ingranaggio** sulla sua riga |
| Rimuovere tutto | Tre puntini → **Elimina**. Statistiche e contatori restano al loro posto |

I calcoli vengono rifatti da capo ogni volta: puoi correggere anche il passato senza perdere nulla.

## Se qualcosa non va

### Questi contatori non hanno ancora statistiche

Home Assistant le calcola ogni ora. Se il contatore è nuovo, aspetta la prossima ora. Se resta così,
controllalo in **Strumenti per sviluppatori → Statistiche**.

### I contatori del fotovoltaico non tornano

In *Impostazioni → Riparazioni*.

In alcune ore dalla casa esce più energia di quella prodotta. Di solito prelievo e immissione sono
scambiati, oppure la produzione comprende già la batteria e l'opzione non è attiva.

### Il primo anno sembra basso

Probabilmente i contatori sono nati ad anno iniziato. La scheda lo segnala, per esempio con *da ott*.

### Il GME rifiuta la password

La password ricevuta per email va prima cambiata sul sito del GME. Dopo sei mesi scade.

### La stima del GSE è lontana dai pagamenti

Controlla che i pagamenti siano nell'anno a cui si riferiscono, la zona di mercato e la voce *Fornitura*.

### La scheda non compare nell'elenco

Ricarica la pagina svuotando la memoria del browser. Nell'app del telefono, svuota la cache del
frontend dalle impostazioni dell'app.

### Altro

Scarica la diagnostica dai tre puntini dell'integrazione e
[apri una segnalazione](https://github.com/dario81/ha-resa-fotovoltaico/issues). Le credenziali sono
nascoste; i tuoi importi e consumi invece ci sono: guardala prima di allegarla.
