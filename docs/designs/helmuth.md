# Helmuth — design doc v0

Dec 4, 2026 · @Carlo Bianchi

## Sintesi

Helmuth è un'app Forge che estrae le decisioni da una spec iniziale, le segue mentre il lavoro avanza su Jira, Confluence e Bitbucket, e mostra su una board dove e come la realtà si è allontanata dalla spec.

**Problema.** Le decisioni prese all'inizio (tecnologie, API, perimetro) cambiano durante l'implementazione, ma la spec resta ferma. Chi arriva dopo legge una documentazione che non descrive più il sistema e non sa perché le cose sono cambiate.

**Proposta.** Un ciclo in tre tempi, come il drift nell'infrastruttura come codice:

1. **Rileva**: ogni evento su Jira, Confluence o Bitbucket viene filtrato, ne vengono estratte le decisioni e confrontate con quelle della spec.
2. **Spiega**: la board mostra quali decisioni sono confermate, contestate, sostituite, abbandonate o nuove, con la cronologia e le prove.
3. **Riallinea**: con un click l'utente aggiorna la spec, apre un ticket per tornare alla spec, oppure accetta il cambiamento registrandone il motivo.

Pitch in una riga: «terraform plan per le tue specifiche».

**Tagline.** «No spec survives first contact with the code.» In italiano: «Nessuna spec sopravvive al primo contatto con il codice».

**Il nome.** Helmuth viene da Helmuth von Moltke il Vecchio, a cui si attribuisce la frase «nessun piano sopravvive al contatto con il nemico». Una spec regge allo stesso modo fino al primo contatto con l'implementazione. Per Moltke il piano non si butta ma si adatta, ed è il passo Riallinea del ciclo.

## Contesto: Codegeist 2026

La consegna è il 22 dicembre 2026 alle 12:00 PST (21:00 in Italia), nella categoria Apps for Software Teams.

| Voce | Dettaglio |
| --- | --- |
| Requisito base | App Forge integrata con almeno uno tra Jira, Confluence, JSM, Bitbucket, Teamwork Graph, Rovo |
| Consegna | Link di installazione per i giudici, video demo pubblico sotto i 5 minuti, form Devpost |
| Criteri (20% ciascuno) | Implementazione tecnica, design, impatto potenziale, innovazione, presentazione |
| Bonus mirati | Rovo/agenti (`rovo:agent`, `rovo:action`, `rovo:skill`), server MCP, integrazione Teamwork Graph |
| Bonus opzionale | Pubblicazione sul Marketplace |
| Lingua della demo | Inglese |

I giudici premiano un'app funzionante e non banale rispetto a una demo hardcoded. Codegeist non dà crediti per i Forge LLM: LLM e modelli di classificazione girano su un backend esterno fornito da noi.

Fonte: [codegeist2026.devpost.com](https://codegeist2026.devpost.com)

## Strumenti e ambiente

**Passo zero, prima del giorno 1.**

1. Account developer Atlassian e sito cloud di sviluppo gratuito con Jira e Confluence.
2. Workspace Bitbucket Cloud con il repository del progetto demo.
3. Forge CLI installata e collegata all'account (`forge login`).

**Ciclo di sviluppo.** `forge create` per l'app, `forge deploy` sull'ambiente development, `forge install` sul sito e sul workspace Bitbucket, `forge tunnel` per sviluppare in locale. L'ambiente production serve ai giudici (link di installazione) e al Marketplace.

**Stack.** Custom UI (React) per board, editor della tile e pannello della pedina: la grafica a pixel e il trascinamento non si fanno in UI Kit. Resolver Forge sottili, backend nostro raggiunto tramite Forge Remote.

**Cosa dicono le regole di Codegeist sul backend.** Il regolamento chiede un'app costruita su Forge, con manifest e almeno un modulo, integrata con almeno un prodotto Atlassian e installabile dai giudici tramite link, con istruzioni per ogni passo di configurazione. Non chiede lo stato «Runs on Atlassian» e non vieta backend esterni: Forge Remote è ammesso. Il bonus Marketplace richiede l'app pubblicata oppure inviata in revisione (basta il link al ticket di revisione). Fonte: codegeist2026.devpost.com/rules

## Glossario

| Termine | Significato |
| --- | --- |
| Progetto | Un repository Bitbucket. Una board per repository. |
| Documenti di specifica | I documenti che l'utente indica come punto di partenza, in greenfield o brownfield: pagine Confluence o file del repository (es. README, cartella docs). |
| Decisione | Un enunciato atomico e verificabile su come deve essere il sistema, con la citazione da cui viene. |
| Fonti suggerite | Dove l'utente dice di trovare una parte del progetto: pagine Confluence (anche per sezione), epiche, componenti o label Jira, percorsi del repository Bitbucket (es. src/api/\*\*). Sono indizi per il classificatore, non filtri. |
| Bioma e set di pedine | L'aspetto di una tile: uno di 8 biomi a pixel (prateria, foresta, montagna, tundra, deserto, lava, mare, palude) e uno di 5 set di pedine (edifici, alberi, cristalli, barche, torri). |
| Altro | La panchina fuori dalla board per le decisioni che non hanno una tile, per esempio dopo la cancellazione di una tile. |
| Tile | Una parte del progetto definita dall'utente: titolo, descrizione, bioma, set di pedine, colore e fonti suggerite. La board parte con 7 tile proposte (Architettura, API e contratti, Modello dati, Non funzionali, Rilascio e processo, Perimetro funzionale, Tecnologia). Una tile non si modifica: si crea o si cancella. |
| Baseline | L'insieme delle decisioni estratte dai documenti di specifica e confermate dall'utente. È la board al tempo zero. |
| Primo contatto | Il momento in cui una decisione incontra per la prima volta il codice: la data più vecchia tra le PR e i commit collegati alle issue della decisione. Si calcola in modo deterministico dal Teamwork Graph. |
| Evento | Un cambiamento su Jira, Confluence o Bitbucket ricevuto da un trigger Forge o dalla scansione dello storico. |
| Cambiamento | Un gruppo di eventi collegati tra loro (commento, PR, chiusura) che parlano della stessa modifica. |
| Prova | Il frammento di un evento (commento, PR, diff) che sostiene un cambio di stato. |
| Mappa dei collegamenti | Copia nel backend dei collegamenti del Teamwork Graph nel perimetro del repository, usabile senza utente collegato. |
| Drift | Qualsiasi decisione con stato diverso da «confermata». |
| Pedina | La rappresentazione di una decisione sulla board. |
| Transizione | Il passaggio di una decisione da uno stato all'altro, prima provvisorio e poi definitivo. |

## Architettura

Tre blocchi: le fonti Atlassian, un'app Forge sottile e un backend nostro che fa tutto il lavoro di modello.

&#91;embedded content: architettura · 3 blocchi, un solo event store\]

I trigger dell'app Forge inoltrano gli eventi al backend, che li normalizza, raggruppa, filtra, estrae, recupera e classifica, e scrive tutto in un unico event store. Board, agente Rovo e server MCP leggono lo stesso store; le azioni di riallineamento scrivono su Confluence e Jira. Il Teamwork Graph, letto come utente, alimenta una mappa dei collegamenti salvata nel backend e usata anche quando nessun utente è collegato.

- **Backend.** Fornito da noi e raggiunto tramite Forge Remote: ospita Jev, l'LLM via OpenRouter (crediti nostri), embedding, indice BM25, reranker, event store e mappa dei collegamenti.
- **Teamwork Graph.** Nel percorso critico: definisce il perimetro della board, raggruppa gli eventi che parlano dello stesso cambiamento, dà una feature di vicinanza al retrieval e indica le persone da notificare. Dettagli nella sezione dedicata.
- **Perimetro.** Una board per repository Bitbucket.

## Teamwork Graph

Il Teamwork Graph (TWG) ci dà già pronto il «cosa è collegato a cosa» tra issue, pagine, PR e persone: lo usiamo per non ricostruirlo noi. La parte sul testo (estrazione, retrieval, NLI) resta nostra.

**Com'è fatto**

- **Oggetti**: work item, commenti, versioni e stati Jira; pagine, commenti e spazi Confluence; repository, branch, commit e PR come tipi «External» (Bitbucket non ha tipi propri); utenti e team.
- **Relazioni tipizzate**: issue ↔ PR (con stato della PR e revisori), repository → PR, commit ↔ issue, pagina ↔ issue, spazio Confluence ↔ spazio Jira, più le relazioni di comportamento (chi ha creato, contribuito, revisionato).
- **Interrogazione**: query curate (campi GraphQL tipizzati, mantenuti da Atlassian) oppure query Cypher persistite (registrate una volta, eseguite per chiave con parametri). La Cypher libera non è disponibile per le app nuove.
- **Limiti**: sola lettura; nessuna ricerca testuale, solo lookup per identificativo e attraversamento; pagine da 25 risultati; le chiamate girano sempre come utente corrente, mai come app; API in Preview, soggetta a modifiche con un mese di preavviso.

**Dove lo usiamo**

| Passaggio | Cosa dà il TWG | Effetto |
| --- | --- | --- |
| Perimetro della board | repository → PR → issue collegate → spazio Jira → spazio Confluence collegato → pagine collegate alle issue | Il perimetro si ricava dal repository, senza configurazione manuale |
| Raggruppamento degli eventi | Commento, PR e chiusura della issue sono collegati tra loro | Gli eventi sullo stesso cambiamento si raggruppano prima dell'NLI |
| Retrieval | Distanza nel grafo tra la prova e la sezione di spec o le issue già legate a una decisione | Feature del reranker e filtro dei candidati |
| Livello di impegno | Stato della PR sull'arco issue ↔ PR | Meno chiamate a Bitbucket |
| Persone | Chi ha creato, contribuito, revisionato | Destinatari della notifica di conferma e assegnatario dei ticket di riallineamento |
| Brownfield | Pagine collegate alle epiche del repository | Proposte all'utente come documenti di specifica |
| Primo contatto | Archi issue → PR e issue → commit collegati alle issue di una decisione | Data del primo incontro tra decisione e codice, calcolata senza modelli |

**Primo contatto.** Il momento in cui una decisione incontra per la prima volta il codice, calcolato senza modelli. Dalle issue legate alla decisione (citazioni della baseline e prove raccolte dal classificatore) una query Cypher persistita segue gli archi `jira_work_item_links_external_pull_request` e `jira_work_item_links_external_commit`. Il primo contatto è la data più vecchia tra apertura delle PR e commit trovati.

Le date vengono dalle API Bitbucket (data di creazione della PR, data del commit), perché la documentazione del TWG non ne riporta sugli oggetti External. Il calcolo usa la mappa dei collegamenti nel backend, quindi gira anche nei trigger. Il risultato è un evento `first_contact` nell'event store, scritto una volta per decisione, che nella cronologia della pedina segna il confine tra la spec sulla carta e la spec alla prova del codice. Una decisione senza issue collegate resta senza contatto finché non le viene legata una prova. Il percorso è deterministico; l'unico anello probabilistico è il legame decisione → issue, che l'utente conferma o corregge come le altre prove.

**Mappa dei collegamenti.** Le chiamate al TWG girano solo come utente, mentre trigger e action devono funzionare anche senza un utente collegato. Per questo il backend mantiene una copia locale dei collegamenti:

1. **Alla configurazione della board**, con l'utente presente: traversata completa del perimetro e salvataggio della mappa nel backend.
2. **A ogni sessione utente** (apertura della board, chiamata a Rovo): aggiornamento incrementale della mappa.
3. **Nei trigger e nelle action**: si usa la mappa salvata, integrata dagli identificativi presenti nel payload dell'evento (es. la chiave della issue nel titolo della PR).

**Fuori dall'MVP: decisioni nel grafo.** I connector importano dati nel TWG e li rendono disponibili in Rovo Search, Rovo Chat e negli agenti. Pubblicare ogni decisione come oggetto «Document» associato alle sue issue la renderebbe ricercabile da Rovo. Da verificare.

## Pipeline A: creazione della board

La board nasce dai documenti di specifica scelti dall'utente e diventa definitiva solo dopo la sua revisione.

1. **Costruzione della board.** L'utente parte da 7 tile proposte e le tiene, le cancella o ne aggiunge altre negli spazi vuoti. Per ogni tile indica titolo, descrizione e fonti suggerite: pagine Confluence, epiche, componenti o label Jira, percorsi del repository Bitbucket. Le fonti sono indizi, non filtri: tutti i documenti di specifica del repository (pagine Confluence, README, cartella docs) vengono processati comunque. Vale sia per greenfield sia per brownfield; nel brownfield l'app propone come fonti le pagine che il Teamwork Graph collega alle epiche del repository. Nello stesso momento, con l'utente presente, si costruisce la mappa dei collegamenti.
2. **Chunking per struttura.** I documenti si spezzano sui titoli. Ogni chunk tiene il percorso della sezione (es. «Pagamenti › Antifrode») e il riferimento alla versione del documento.
3. **Router (Jev, Noul).** Domanda: «questo paragrafo contiene una decisione di progetto?». Sotto soglia, il paragrafo si scarta. La soglia è bassa: un falso positivo costa una chiamata LLM, una decisione persa costa la board.
4. **Estrazione (LLM via OpenRouter).** Un solo passaggio per paragrafo restituisce JSON con schema fisso: tutte le decisioni, ciascuna assegnata alla tile più adatta. La classificazione confronta la decisione con titolo, descrizione e fonti delle tile (embedding) e passa all'LLM solo i casi incerti; sotto soglia la decisione va in «Altro» (vedi Schemi dati).
5. **Verifica della citazione.** Ogni decisione deve riportare un frammento testuale presente nel chunk. Se il frammento non c'è, la decisione è inventata e si scarta.
6. **Deduplica.** Embedding di ogni enunciato; le coppie molto simili vanno a una conferma via LLM e si fondono, unendo le citazioni.
7. **Grafo.** Ogni decisione diventa un nodo con archi verso la sezione di origine (`DERIVED_FROM`), le entità citate (`MENTIONS`: Kafka, `/orders`, PostgreSQL) e le decisioni più simili (`SIMILAR_TO`, kNN).
8. **Layout.** In ogni tile una griglia di 5 slot fissi: ogni decisione occupa uno slot, quindi nessuna pedina si sovrappone. La posizione non porta significato, perché lo stato si legge dall'icona della pedina. Lo slot si assegna una volta e non cambia; se la tile è piena, la griglia si allarga. Quando ci sono piu' di 5 pedine per tile, questo si allarga automaticamente diventando una tile che puo' ospitare 10 decisioni, e cosi' via.&#32;
9. **Revisione umana.** L'utente vede la board in bozza, accetta, scarta o ricategorizza le pedine. Alla conferma la baseline è fissata e la partita inizia.

RAPTOR resta fuori dall'MVP: i suoi nodi riassuntivi fondono più decisioni e perdono atomicità e citazione. La gerarchia territorio → gruppo → decisione copre già la stessa esigenza.

## Pipeline B: aggiornamento continuo

Ogni evento delle tre fonti attraversa lo stesso imbuto, dal passo più economico al più costoso. La maggior parte degli eventi esce ai primi due passi.

**Ingresso degli eventi**

| Fonte | Eventi | Cosa passa al normalizzatore |
| --- | --- | --- |
| Jira | issue create, aggiornate, commentate (`avi:jira:created:issue`, `avi:jira:updated:issue`, `avi:jira:commented:issue`) | Titolo della issue + ciò che è cambiato: nuovo commento, nuova descrizione, nuovo stato |
| Confluence | pagine create e aggiornate (`avi:confluence:created:page`, `avi:confluence:updated:page`) | Solo i paragrafi cambiati tra due versioni |
| Bitbucket | push e pull request (`avi:bitbucket:push:repository`; PR create, aggiornate, mergiate, rifiutate e i loro commenti: avi:bitbucket:created:pullrequest, avi:bitbucket:updated:pullrequest, avi:bitbucket:fulfilled:pullrequest, avi:bitbucket:rejected:pullrequest, avi:bitbucket:created:pullrequest-comment) | Titolo e descrizione della PR, messaggi dei commit, riassunto del diff di dipendenze e configurazione |

Per lo storico (brownfield e demo) una scansione iniziale rigioca gli eventi passati in ordine di data, con lo stesso imbuto.

**L'imbuto**

1. **Normalizzazione.** Ogni evento diventa un testo breve e autosufficiente, con i metadati: fonte, autore, data, stato della issue, PR mergiata sì/no, link.
2. **Raggruppamento per collegamento.** Con la mappa dei collegamenti, gli eventi legati tra loro (commento su una issue, PR che la chiude, chiusura della issue) si uniscono in un unico «cambiamento» con più prove.
3. **Router (Jev, Noul).** «Questo cambiamento contiene una decisione?». Se no, si scarta.
4. **Estrazione (LLM).** Stesso schema JSON della pipeline A.
5. **Retrieval dei candidati.** BM25 + similarità di embedding sulle decisioni della board (baseline e nuove), fusione dei risultati, poi reranker → top-K. Il reranker usa anche due feature dalla mappa: entità in comune e distanza nel grafo tra la prova e le fonti della decisione.
6. **Classificazione della relazione** su ogni coppia (cambiamento, candidato): vedi la sezione dedicata.
7. **Transizione provvisoria.** L'evento si registra con prove e confidenza, e la pedina cambia stato in modo provvisorio.
8. **Conferma umana.** Le persone collegate al cambiamento ricevono una notifica e confermano o correggono: vedi Human in the loop.

**Regole trasversali**

- **Modifiche ai documenti di specifica.** Non sono drift ma riallineamento: aggiornano la baseline invece di generare una transizione di deriva.
- **Una decisione, più eventi.** Grazie al raggruppamento, commento, PR e chiusura della issue sullo stesso cambiamento accumulano prove sulla stessa transizione, invece di creare tre drift. Eventi che arrivano dopo si agganciano alla transizione già aperta.
- **Niente cicli.** I trigger ignorano gli eventi generati dall'app stessa (spec aggiornata, ticket creato).
- **Nessun legame forte con la board.** Se il segnale è una decisione ma nessun candidato supera la soglia, nasce una decisione **nuova**, nel primo slot libero della tile assegnata.
- **Mappa mancante.** Un evento su un oggetto che la mappa non conosce si collega tramite gli identificativi nel payload; al primo accesso utente la mappa si aggiorna e l'evento si ricollega.
- **Tile nuove.** Una tile creata dopo la baseline classifica solo da quel momento: le decisioni già sulla board restano dove sono, a meno che l'utente non le trascini. La creazione è un evento (`tile_created`), così il replay mostra quando è nata.
- **Tile cancellate.** Le pedine della tile passano in «Altro» e il classificatore le riassegna in automatico alle tile rimaste, con una transizione provvisoria da confermare (evento `tile_deleted`).
- **Spostamenti manuali.** Trascinare una pedina su un'altra tile è una correzione umana (evento `decision_moved`): vale subito, entra nella cronologia della pedina e finisce negli esempi etichettati che tarano il classificatore.

## Schemi dati

Due oggetti reggono tutto: la decisione e l'evento. La board si ricostruisce rigiocando gli eventi fino al tempo scelto (event sourcing).

**Decisione** (output dell'estrazione, una per enunciato)

```json
{
  "id": "dec_042",
  "statement": "Inter-service events go through Kafka",
  "tileId": "tile_architecture",
  "rationale": "Decouple order and payment services",
  "alternatives": ["Direct REST calls"],
  "entities": ["Kafka", "order-service", "payment-service"],
  "quote": "All inter-service communication will use Kafka topics",
  "source": {"kind": "confluence", "ref": "page/12345@v1", "section": "Architecture > Messaging"},
  "origin": "baseline",
  "layout": {"x": -45, "y": 32}
}
```

- `tileId` è l'id di una tile della board oppure `other` (la panchina «Altro»).
- `origin` vale `baseline` oppure `emerged` (decisione nata durante il lavoro).
- `layout` è lo slot della pedina nella griglia della tile, assegnato alla creazione.
- **Tile** (oggetto nuovo): `id`, `title`, `description`, `biome`, `pawnSet`, `color`, `sources` (confluence, jira, bitbucket), `slot` (posizione sulla griglia esagonale), `createdAt`, `deletedAt`. Le tile non si modificano: si creano e si cancellano. Tre eventi nuovi nell'event store: `tile_created`, `tile_deleted`, `decision_moved` (manuale o automatico, con stato provvisorio).

**Evento** (una transizione con le sue prove)

```json
{
  "id": "evt_311",
  "decision_id": "dec_042",
  "timestamp": "2026-11-10T14:02:00Z",
  "from_state": "challenged",
  "to_state": "superseded",
  "relation": "supersedes",
  "new_statement": "SQS queues replace Kafka",
  "new_category": "architecture",
  "new_layout": {"x": 8, "y": 30},
  "evidence": [
    {"source": "bitbucket", "ref": "PR #412", "quote": "Replace Kafka producer with SQS", "committed": true},
    {"source": "jira", "ref": "CHK-131", "quote": "Done", "committed": true}
  ],
  "confidence": 0.87,
  "status": "provisional",
  "reviewed_by": null
}
```

**Stati della decisione:** `confirmed`, `challenged` (in discussione), `superseded` (sostituita), `abandoned`, `new`.

**Stato della transizione:** `provisional` finché l'utente non risponde, poi `confirmed` oppure `corrected`.

## Classificazione della relazione

La relazione tra un nuovo segnale e una decisione della board si decide con una cascata di domande semplici a Jev più regole sui metadati. L'LLM interviene solo sui casi incerti.

L'impostazione viene dal fact-checking in stile FEVER: la decisione è l'affermazione, l'evento è la prova, il verdetto è un'inferenza (NLI) tra i due.

**Cascata, per ogni coppia (segnale, candidato) del top-K**

1. **NLI (Jev, Choice a 3):** il segnale implica, contraddice o non dice nulla sulla decisione? Le coppie neutrali si scartano.
2. **Dettaglio (Jev, Noul),** solo se implica: «aggiunge dettagli senza cambiare la decisione?».
3. **Alternativa (Jev, Noul),** solo se contraddice: «propone una soluzione diversa?».
4. **Impegno (regola, nessun modello):** issue in stato Done o Won't Do, PR mergiata, pagina pubblicata = impegnato. Commento o PR aperta = proposta.
5. **Escalation:** se una risposta di Jev ha confidenza sotto soglia, la coppia passa a un LLM giudice che restituisce etichetta, motivazione e confidenza.

**Etichette risultanti**

| NLI | Alternativa | Impegno | Relazione | Effetto sulla pedina |
| --- | --- | --- | --- | --- |
| Implica | — | — | conferma | resta confermata, si aggiunge la prova |
| Implica + dettaglio | — | — | dettaglia | resta confermata, nessun drift |
| Contraddice | sì o no | proposta | contesta | in discussione |
| Contraddice | sì | impegnato | sostituisce | sostituita, nuova posizione |
| Contraddice | no | impegnato | abbandona | abbandonata |
| Neutrale | — | — | non correlato | nessun effetto |

**Aggregazione.** Lo stato di una decisione dipende dall'insieme delle prove, non dall'ultima: una contestazione seguita da una PR mergiata porta a sostituita, una discussione chiusa senza cambiamenti riporta a confermata.

**Accortezze**

- Il segnale passato a Jev include il contesto minimo: titolo della issue e commento precedente.
- Jev non ha risultati pubblicati in italiano e soffre sui testi lunghi: dati della demo in inglese, mai diff grezzi.
- La confidenza di Jev permette la predizione selettiva: le soglie si tarano sul dataset con verità nota.

## Human in the loop

I cambi di stato si applicano subito ma restano provvisori: diventano definitivi solo dopo la conferma dell'utente.

1. **Applicazione provvisoria.** La pipeline B registra la transizione con `status: provisional` e la board la mostra subito, con un segno visivo di «da confermare».
2. **Notifica.** L'utente riceve un avviso del tipo «3 decisioni hanno cambiato stato, controlla», con il link alla board filtrata sulle transizioni provvisorie.
3. **Revisione.** Per ogni transizione l'utente vede la decisione, le prove e il verdetto proposto, e sceglie:
   - **Conferma**: la transizione passa a `confirmed` e il passo N+1 diventa definitivo.
   - **Correggi**: l'utente cambia stato, testo o categoria («in realtà qui intendevo questo»); la transizione passa a `corrected` con la versione dell'utente.
4. **Apprendimento.** Le correzioni si salvano come esempi etichettati: servono a tarare le soglie e, più avanti, come esempi few-shot per l'LLM.

Le azioni di riallineamento (aggiorna la spec, apri un ticket, accetta e registra) sono separate dalla conferma e partono solo su transizioni definitive. Ogni scrittura su Confluence o Jira mostra prima un'anteprima e chiede conferma.

**Destinatari.** Le persone collegate al cambiamento nella mappa dei collegamenti (chi ha creato la issue, scritto il commento, aperto o revisionato la PR), più il responsabile della board. Il canale della notifica è da definire (vedi domande aperte).

## Board e UX

La board è una Custom UI di Forge (React) che legge un solo JSON di decisioni ed eventi; il principio guida è che si muove solo ciò che è cambiato. Prototipo cliccabile: [Helmuth Board](https://claude.ai/artifact/Lef32gxpgrMPPC1PrNXrQG).

**Forma.** Esagoni a nido d'ape: si parte da 7 tile proposte, con Architettura al centro, e intorno ci sono spazi tratteggiati per nuove tile (fino a 19 in tutto). Passando sopra una tile questa si solleva e mostra «Scheda» e «Cancella»; su uno spazio vuoto compare «+» per crearne una. Le decisioni senza tile stanno nella panchina «Altro» sotto la board. Si modifica la board solo a oggi: tornando indietro nella timeline si vede com'era, comprese le tile poi cancellate.

**Posizioni.** Dentro ogni tile le pedine stanno su una griglia di slot e non si sovrappongono mai. La posizione non dice nulla: lo stato si legge dall'icona. Una decisione nuova o sostitutiva prende il primo slot libero della sua tile; se cambia tile, la pedina passa al primo slot libero di quella.

**Colore.** Ogni tile è un bioma a pixel con il suo set di pedine, in un colore scelto da una palette ristretta (inchiostro, avorio, blu notte, verde abete, viola). Il terracotta resta riservato al drift: bordo d'accento sulle pedine sostituite o nuove, pixel lampeggiante su quelle in discussione o nuove, rovina grigia dove una decisione è stata abbandonata o da dove si è spostata. Il bioma si popola con il numero di decisioni distinte, e uno strato meteo (nuvole, poi pioggia) dice quanto drift c'è nella tile.

| Stato | Aspetto della pedina |
| --- | --- |
| Confermata | sprite del set nel colore della tile |
| In discussione | sprite con un pixel d'accento lampeggiante |
| Sostituita | rovina grigia all'origine, sprite con bordo d'accento nella nuova posizione |
| Abbandonata | rovina grigia, sempre cliccabile |
| Nuova | sprite con bordo d'accento e pixel lampeggiante |
| Provvisoria | stesso aspetto dello stato, più un riquadro tratteggiato «da confermare» |

**Timeline.** In basso uno slider a passi con una barra per periodo (quanti cambiamenti) e un tasto play che rigioca la partita.

**Pannello laterale.** Cliccando una pedina: categoria, stato, testo nella spec, testo di oggi, cronologia con le prove linkate, le tre azioni di riallineamento con quella suggerita in evidenza e l'anteprima di ciascuna.

**Agente Rovo.** Risponde in chat a domande come «cosa è cambiato rispetto alla spec da ottobre?» usando le stesse action che alimentano la board (vedi Agente Rovo e server MCP).

**Stile.** Fondo avorio, linee antracite da 1 px, accento terracotta, sans per l'interfaccia e monospace per date e contatori, animazioni brevi solo sulle pedine che cambiano. Tema scuro da aggiungere.

**Editor della tile.** Titolo, descrizione, bioma, set di pedine, colore e fonti suggerite (pagine Confluence, riferimenti Jira per epica, componente o label, percorsi Bitbucket), con anteprima della tile. Su una tile esistente l'editor si apre in sola lettura, con il pulsante per cancellarla.

**Pannello della pedina.** Finestra con bordo a pixel nel colore del bioma della tile: testo nella spec, testo di oggi, cronologia in cui ogni passo porta le sue fonti (pagina Confluence con sezione, issue Jira, PR), spostamento in un'altra tile come alternativa da tastiera al trascinamento, conferma delle riclassificazioni provvisorie e azioni di riallineamento.

Prototipo della nuova board: artboard «Board personalizzabile a tile», con «Editor della tile» e «Pannello della pedina», sullo stesso canvas del prototipo Spec Drift Board.

## Agente Rovo e server MCP

Le capacità di Helmuth sono esposte come action Rovo riutilizzabili, che anche altri agenti possono chiamare; il server MCP espone le stesse funzioni agli agenti esterni.

**I pezzi**

- **Action** (`rovo:action`): una funzione con nome e descrizione in testo semplice, che l'agente legge per decidere quando usarla. Con Forge Remote l'action punta a un endpoint del nostro backend, senza duplicare la logica.
- **Agente** (`rovo:agent`): «Helmuth», definito da un prompt e dall'elenco delle action.
- **Skill** (`rovo:skill`): «drift-review», un SKILL.md che descrive come fare una revisione settimanale del drift con le action. Durante l'EAP gli skill si distribuiscono solo in ambienti di sviluppo.
- **Server MCP**: stesse funzioni, per Claude, Cursor e altri agenti esterni.

**Action**

| Action | Tipo | A cosa serve |
| --- | --- | --- |
| `get_drift_summary` | GET | Drift per territorio e cambiamenti principali da una certa data |
| `get_decision_history` | GET | Genealogia di una decisione (archi `SUPERSEDES`) con le prove |
| `check_against_spec` | GET | Dato un testo qualsiasi, dice se contraddice una decisione della spec e quale |
| `list_pending_transitions` | GET | Transizioni provvisorie da confermare |
| `confirm_transition` | UPDATE | Conferma o corregge una transizione |
| `create_realignment_ticket` | CREATE | Apre il ticket per tornare alla spec, con assegnatario dalla mappa dei collegamenti |

**`check_against_spec` è l'action riutilizzabile per eccellenza.** Un agente di code review, uno di triage o Rovo stesso mentre qualcuno scrive una issue possono chiedere se una proposta contraddice la spec. Esempio: «passiamo a MongoDB» → «contraddice *PostgreSQL come database principale*, spec v1, sezione Dati». Il prodotto passa così da rilevare il drift a prevenirlo.

**Funzionamento senza utente.** Le action leggono l'event store e la mappa dei collegamenti nel backend, quindi non dipendono da chiamate al Teamwork Graph nel momento in cui vengono invocate.

**Limite noto.** Gli agenti avviati da regole di automazione non invocano action CREATE, UPDATE, DELETE e TRIGGER. Un controllo automatico alla creazione di una issue può usare `check_against_spec` (GET); come pubblicarne l'esito è da verificare.

## Valutazione

Il progetto della demo è anche il dataset di valutazione: un repository finto, in inglese, con drift piantati di cui conosciamo la verità.

- **Dataset.** Una spec (Confluence + README), 30–40 issue Jira con commenti e cambi di stato, 10–15 PR. Dentro, 10–15 drift piantati di ogni tipo (contestazione, sostituzione, abbandono, decisione nuova, cambio di categoria) e una quota di eventi rumorosi senza decisioni. Lo genera uno script, che serve anche ai giudici per popolare la loro installazione.
- **Metriche per stadio.** Router: recall (le decisioni perse non si recuperano). Estrazione: precision e recall delle decisioni rispetto a quelle annotate. Retrieval: recall@K del candidato giusto. Relazione: accuratezza e matrice di confusione sulle 6 etichette. End-to-end: precision e recall dei drift sulla board.
- **Confronti.** Cascata Jev contro solo LLM giudice: accuratezza, costo e latenza per evento.
- **Taratura.** Soglie di router ed escalation scelte sul dataset con predizione selettiva.

## Lettura da giudice

Se consegnato funzionante, il progetto vale circa 8/10 sui criteri di Codegeist ed è candidato al podio; il rischio principale è il tempo, non l'idea.

| Criterio (20% ciascuno) | Voto | Punto forte | Rischio |
| --- | --- | --- | --- |
| Implementazione tecnica | 8 | Pipeline reale su tre fonti, NLI a cascata, TWG nel percorso critico, valutazione con verità nota | Dati sintetici e backend esterno possono sembrare una demo preparata |
| Design | 9 | Board memorabile, diversa da ogni altra app Atlassian | Rifinitura nella Custom UI, tema scuro, coerenza con l'interfaccia Atlassian |
| Impatto potenziale | 7 | Documentazione che invecchia: problema noto a ogni team | Pubblico da rendere nitido; serve una spec iniziale per partire |
| Innovazione | 8 | Drift a livello di singola decisione, dinamica di popolazione visiva, prevenzione via Rovo | L'NLI va spiegata in una frase |
| Presentazione | 8 | Il tasto play è fatto per il video | Cinque minuti per problema, demo e tecnica |

**Mosse per alzare i voti**

1. **Prova dal vivo nel video**: una issue creata o una PR mergiata durante la registrazione, con la pedina che cambia stato in diretta.
2. **Un personaggio e un numero**: il tech lead che riapre la spec dopo tre mesi; «X decisioni su N non erano più vere», dalla valutazione sul progetto demo.
3. **Teamwork Graph essenziale**: perimetro e raggruppamento degli eventi ricavati dal grafo, mostrati nel video.
4. **Chiusura sulla prevenzione**: `check_against_spec` chiamata da Rovo mentre qualcuno scrive una issue.

## MVP e priorità

L'MVP copre il ciclo completo su un repository: baseline, tre fonti, board, conferma umana, riallineamento. Tutto il resto viene dopo.

**Dentro l'MVP**

- [ ] Giorno 1: mini app Forge che verifica l'accesso al Teamwork Graph e la traversata repository → PR → issue → pagine
- [ ] Script del progetto demo e dataset con verità nota
- [ ] Backend: router Jev, estrazione via OpenRouter, embedding, BM25, reranker, event store, mappa dei collegamenti
- [ ] Pipeline A con revisione umana della baseline e costruzione della mappa
- [ ] Pipeline B sulle tre fonti, con raggruppamento per collegamento e replay dello storico
- [ ] Cascata di classificazione con escalation all'LLM
- [ ] Board in Custom UI: esagoni, pedine, slider, play, pannello
- [ ] Costruzione della board: 7 tile proposte, spazi per tile nuove, editor della tile, cancellazione con riclassificazione, trascinamento delle pedine
- [ ] Transizioni provvisorie, notifica alle persone collegate e conferma
- [ ] Azioni di riallineamento con anteprima
- [ ] Agente Rovo con le action, incluso `check_against_spec`
- [ ] Server MCP sulle stesse funzioni
- [ ] Video demo sotto i 5 minuti

**Dopo l'MVP, se avanza tempo**

- Trigger in tempo reale oltre al replay
- Skill Rovo «drift-review»
- Decisioni pubblicate nel grafo tramite connector
- Tema scuro
- Pubblicazione sul Marketplace: per il bonus basta l'invio in revisione con il link al ticket, quindi conviene preparare listing, privacy e sicurezza dalla seconda settimana

Ordine di costruzione consigliato: verifica TWG → dataset → backend e pipeline A → pipeline B in replay → board statica → pannello e azioni → slider e animazioni → Rovo e MCP → video.

## Rischi e domande aperte

**Rischi**

| Rischio | Effetto | Contromisura |
| --- | --- | --- |
| Scope troppo ampio per 18 giorni | App incompleta alla consegna | Ordine di costruzione fisso; trigger live, skill e connector solo dopo l'MVP |
| Falsi allarmi di drift | L'utente smette di fidarsi della board | Regola dell'impegno, raggruppamento per collegamento, soglie tarate, conferma umana |
| Accesso al Teamwork Graph o query mancanti | Perimetro e raggruppamento da rifare a mano, bonus perso | Verifica il giorno 1; ripiego su configurazione manuale e link dalle API Jira e Bitbucket |
| TWG chiamabile solo come utente | Trigger e action senza dati di contesto | Mappa dei collegamenti nel backend, aggiornata a ogni sessione utente |
| API TWG in Preview | Schemi che cambiano durante lo sviluppo | Query curate dove possibile; accesso isolato in un solo modulo |
| Dati che escono da Atlassian verso il backend | Obiezioni su privacy e Marketplace | Inviare solo i testi normalizzati; dichiararlo nella pagina dell'app |
| Jev su testi lunghi o fuori dall'inglese | Classificazioni sbagliate | Normalizzatore che accorcia, escalation all'LLM, demo in inglese |
| La board consuma i giorni | Backend debole | Board a strati: statica, poi pannello, poi slider, animazioni per ultime |
| Backend esterno via Forge Remote | L'app non ottiene lo stato «Runs on Atlassian»; se il backend cade durante il giudizio l'app non funziona | Il regolamento Codegeist non chiede «Runs on Atlassian» e il bonus Marketplace accetta anche app in revisione. Backend multi-tenant senza configurazione manuale, monitorato fino alla fine del giudizio; egress e dati dichiarati nella pagina dell'app |
| Bitbucket fuori dal sito di sviluppo | Eventi di Bitbucket e di Jira e Confluence arrivano da installazioni diverse dell'app | Verifica il giorno 1; il backend unisce le installazioni per repository |
| Classificazione su tile create dall'utente | Decisioni nella tile sbagliata | Descrizione della tile obbligatoria, fonti come indizi, soglia verso «Altro», correzione per trascinamento salvata come esempio etichettato |
| Installazione da parte dei giudici | Il link non funziona nel loro ambiente: il primo stadio del giudizio è passa o non passa | Script del progetto demo e istruzioni per ogni passo di configurazione, come chiede il regolamento; prova completa su un sito pulito prima della consegna |

**Domande aperte**

- [ ] Quali query curate coprono la traversata repository → PR → issue → pagine, e quali vanno registrate come query persistite?
- [ ] Canale della notifica di conferma: email, commento Jira, notifica Confluence, banner nella board?
- [ ] Come pubblicare l'esito di `check_against_spec` quando lo chiama una regola di automazione?
- [ ] Cosa succede alle azioni di riallineamento se una transizione viene corretta dopo che l'azione è partita?
- [ ] Granularità temporale della timeline: per evento, per giorno o per sprint?
- [ ] Il nome «Helmuth» è libero sul Marketplace Atlassian e su Devpost? Da verificare prima di registrare l'app.
- [ ] Come un'unica app Forge collega l'installazione sul sito (Jira, Confluence) a quella sul workspace Bitbucket? E sul Marketplace serve un listing unico o uno per prodotto?
