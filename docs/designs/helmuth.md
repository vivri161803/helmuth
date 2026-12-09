# Helmuth

*   **Author:** Carlo Bianchi
*   **Status:** Proposed
*   **Date:** 2026-12-09
*   **Predecessore:** v0 del 2026-12-04 (stesso file, sostituito da questa versione)

--------------------------------------------------------------------------------

## Overview

Helmuth è un'app Forge per Codegeist 2026 (categoria Apps for Software Teams, consegna 22 dicembre 2026 alle 21:00 ora italiana). Legge i documenti di specifica di un progetto, ne estrae le decisioni una per una e le segue mentre il lavoro avanza su Jira, Confluence e Bitbucket. Una board a esagoni mostra quali decisioni reggono ancora e quali sono state contestate, sostituite, abbandonate o aggiunte, con le prove di ogni cambiamento.

Il ciclo ha tre passi, presi dal drift dell'infrastruttura come codice («terraform plan per le tue specifiche»):

1. **Rileva**: ogni evento delle tre fonti viene filtrato e confrontato con le decisioni della board.
2. **Spiega**: la board mostra lo stato di ogni decisione, la cronologia e le prove.
3. **Riallinea**: l'utente aggiorna la spec, apre un ticket per tornare alla spec, oppure accetta il cambiamento scrivendo il motivo.

L'app Forge è sottile: interfaccia (Custom UI in React), trigger e resolver. Il lavoro sui modelli (router, estrazione, retrieval, classificazione) e l'event store stanno su un backend nostro, raggiunto tramite Forge Remote.

Tagline: «No spec survives first contact with the code.» Il nome viene da Helmuth von Moltke il Vecchio: il piano non si butta, si adatta, ed è il passo Riallinea.

## The Problem

Le decisioni prese all'inizio di un progetto (tecnologie, API, modello dati, perimetro) cambiano durante l'implementazione. La spec invece resta com'era. I cambiamenti restano sparsi in commenti Jira, descrizioni di PR e pagine Confluence riscritte a metà, e nessuno li riporta nella spec.

Chi arriva dopo (un nuovo membro del team, un revisore, il tech lead che riapre la spec dopo tre mesi) legge un documento che non descrive più il sistema. Non sa quali parti sono ancora vere, e per quelle cambiate non sa quando, dove e perché sono cambiate. Ricostruirlo vuol dire leggere a mano issue, PR e cronologia delle pagine.

Gli strumenti che esistono oggi trattano la spec come un documento intero (versioni, diff di pagina) oppure tracciano il lavoro (issue, PR) senza legarlo alle singole affermazioni della spec. Manca il legame tra **la singola decisione** e **le prove del lavoro che la confermano o la smentiscono**.

Helmuth crea quel legame: ogni decisione ha una citazione nella spec, uno stato, e una cronologia di transizioni sostenute da prove che rimandano agli eventi originali. Un modello propone ogni transizione e una persona la conferma o la corregge.

## Goals

Gli obiettivi valgono per la consegna del 22 dicembre. Ognuno si verifica sull'installazione di produzione con il progetto demo.

*   **G1 — App installabile dai giudici.** Un link di installazione funziona su un sito Atlassian pulito e su un workspace Bitbucket. Seguendo le istruzioni scritte, il giudice ottiene la board popolata entro 15 minuti, senza toccare il backend.
*   **G2 — Baseline dalla spec.** Dai documenti di specifica del progetto demo (pagine Confluence e README), la pipeline A estrae le decisioni con citazione verificata. L'utente le rivede sulla board in bozza (accetta, scarta, sposta) e fissa la baseline. Obiettivo misurato: recall ≥ 0,8 e precision ≥ 0,7 sulle decisioni annotate del dataset.
*   **G3 — Drift sulle tre fonti.** Gli eventi di Jira, Confluence e Bitbucket del progetto demo passano dalla pipeline B e producono transizioni sulla board. Obiettivo misurato: recall ≥ 0,7 dei drift piantati, con al massimo 3 falsi drift su tutto il progetto demo.
*   **G4 — Transizioni provvisorie con conferma umana.** Ogni transizione proposta dal modello compare subito sulla board come «da confermare». L'utente la conferma o la corregge dal pannello della pedina, e le correzioni si salvano come esempi etichettati.
*   **G5 — Board leggibile e rigiocabile.** Su un solo schermo si vede lo stato di tutte le decisioni del progetto demo. Lo slider rigioca la cronologia dalla baseline a oggi, e il pannello della pedina mostra spec, testo attuale e prove linkate.
*   **G6 — Riallineamento con anteprima.** Da una transizione confermata l'utente sceglie tra tre azioni: aggiorna la pagina di spec, apre un ticket Jira, oppure accetta e registra il motivo. Ogni scrittura mostra prima l'anteprima e si esegue solo dopo una conferma esplicita.
*   **G7 — Prevenzione via Rovo e nella issue.** Un agente Rovo «Helmuth» risponde a domande sul drift e chiama `check_against_spec`. Dato un testo («passiamo a MongoDB»), l'action dice quale decisione della spec contraddice e con quale citazione. Lo stesso controllo compare nel pannello Helmuth di ogni issue Jira (D13).
*   **G8 — Teamwork Graph nel percorso critico.** Il perimetro della board (repository → PR → issue → pagine) e il raggruppamento degli eventi si ricavano dal Teamwork Graph, e il video lo mostra.
*   **G9 — Video demo.** Video pubblico in inglese sotto i 5 minuti, che mostra il ciclo Rileva → Spiega → Riallinea sul progetto demo e la prevenzione via Rovo.

## Non-Goals

*   **Più repository per board, o board tra repository.** Una board vale per un solo repository Bitbucket.
*   **Altre fonti oltre Jira, Confluence e Bitbucket.** Niente GitHub, GitLab, Slack o JSM.
*   **Modifica delle tile.** Una tile si crea o si cancella, non si modifica.
*   **Spec in lingue diverse dall'inglese.** Il progetto demo e la valutazione sono in inglese. L'italiano e le altre lingue non sono misurati.
*   **Analisi del codice sorgente.** Helmuth legge titoli e descrizioni di PR, messaggi di commit e il riassunto del diff di dipendenze e configurazione. Non legge né interpreta il codice applicativo.
*   **Scrittura automatica sulla spec.** Nessuna azione di riallineamento parte senza anteprima e conferma.
*   **Stato «Runs on Atlassian».** Il backend è esterno per scelta: il regolamento Codegeist non lo richiede.
*   **Forge LLM.** LLM e classificatori girano sul backend nostro, con crediti nostri.
*   **RAPTOR o riassunti gerarchici delle decisioni.** Fondono più decisioni e perdono l'atomicità e la citazione.
*   **Dopo la consegna, se avanza tempo:** skill Rovo «drift-review», decisioni pubblicate nel Teamwork Graph tramite connector, tema scuro, pubblicazione sul Marketplace (per il bonus basta l'invio in revisione).

## Open Questions

*   **Q11 — Nome.** Una ricerca sul Marketplace Atlassian e su Devpost (9 dicembre) non ha trovato app o progetti chiamati «Helmuth». Non è una prova di disponibilità: il controllo definitivo avviene alla registrazione dell'app (`forge register`) e alla creazione del listing.

### Decisioni prese in questo draft

| ID | Decisione | Motivo |
| :- | :-------- | :----- |
| D1 | Gli eventi entrano solo con il replay dalle API, nessun trigger Forge. Il replay parte alla conferma della baseline e ogni volta che un utente preme «Aggiorna». | È deterministico, la valutazione coincide con la demo, ed evita Q6 sul percorso live e il lavoro senza utente collegato. |
| D2 | Backend in Python (FastAPI) in container, con Postgres e pgvector. | Ecosistema per valutazione e taratura, processo lungo che regge un replay intero senza code esterne. |
| D3 | Jev e il giudice sono LLM chiamati con un client compatibile OpenAI (OpenRouter o altro provider). `base_url` e `model` si configurano per livello. | Un solo client, si cambia fornitore senza toccare il codice. |
| D4 | La confidenza di Jev viene dai `logprobs` di una risposta a un solo token. Il routing va solo ai provider che li restituiscono. | È una probabilità continua, tarabile con la predizione selettiva. |
| D5 | Embedding da un endpoint compatibile OpenAI e reranker da un'API dedicata (predefinito Cohere Rerank, Jina come alternativa configurabile). | Container leggero, nessun modello locale da caricare. |
| D6 | La board vive in una pagina di progetto Jira (`jira:projectPage`). Bitbucket entra da uno `scheduledTrigger` orario dell'installazione Bitbucket che scarica PR, commenti, commit e diff delle dipendenze in `raw_events`. Il repository si collega alla board in configurazione, da un elenco registrato dall'installazione Bitbucket. Corregge D1: Jira e Confluence entrano solo con il replay, Bitbucket con il trigger pianificato. | Un token arriva solo dall'installazione da cui parte la chiamata: da Jira non si legge Bitbucket. Il trigger pianificato porta il token di sistema Bitbucket senza utente. |
| D7 | Server MCP con token per board (mostrato una volta, salvato come hash), sei funzioni esposte. `create_realignment_ticket` da MCP crea un'anteprima in attesa che si esegue solo dalla board. | Parità con Rovo senza scritture su Atlassian prive di conferma umana e di token. |
| D8 | Notifica delle transizioni provvisorie solo nella board (contatore, filtro) e via `list_pending_transitions`. | Nessuna scrittura esterna. Limite: le transizioni nate dal trigger Bitbucket restano provvisorie finché qualcuno non apre la board. |
| D9 | Un passo della timeline è un fatto dell'event store. Le barre sotto lo slider raggruppano per giorno. | Il replay coincide con l'event store; il progetto demo ha 50–100 fatti. |
| D10 | Container su Fly.io sempre acceso (`min_machines_running = 1`), Postgres con pgvector su Neon, nella stessa regione. | Trigger e giudici arrivano a qualsiasi ora; nessun avvio a freddo. |
| D11 | Taglio di scope (Q2): controllo il 16 dicembre. Se la pipeline B in replay non produce transizioni sul progetto demo, si taglia nell'ordine: pannello della issue → server MCP → creazione e cancellazione delle tile (restano le 7 fisse) → cascata Jev (resta solo il giudice). | Protegge board, timeline, pannello della pedina e pipeline completa, che reggono la demo. |
| D12 | Correzione dopo un riallineamento (Q9): nessun annullamento automatico. Si scrive `realignment_stale` e il pannello della pedina mostra l'azione eseguita su un verdetto poi corretto, con il link da sistemare a mano. | Nessuna scrittura automatica; poco codice. |
| D13 | Prevenzione fuori dalla chat (Q8): modulo `jira:issuePanel` che chiama `check_against_spec` su titolo e descrizione all'apertura della issue, con cache per versione della issue. | Nessuna dipendenza non verificata dall'automazione, nessuna configurazione per il giudice. |
| D14 | Teamwork Graph (Q5): limite di tempo a fine giorno 1 (10 dicembre). Se la traversata repository → PR → issue → pagine non funziona, `link_map` si costruisce dagli identificativi nei payload (chiavi delle issue in titolo e branch delle PR e nei commit) e dai link remoti Jira → Confluence. I documenti di spec si indicano a mano e G8 cade. | Il calendario è il rischio principale. |
| D15 | Bitbucket (Q6): limite di tempo a fine giorno 1. Se un'unica app non si installa su sito e workspace, o lo `scheduledTrigger` non raggiunge il remote con il token, l'utente incolla in configurazione un token di accesso al repository in sola lettura. Il backend lo salva cifrato, e un cron nel container legge Bitbucket ogni ora al posto del trigger. | Tiene le tre fonti, commit, diff e date del primo contatto. |

## Critical User Journeys (CUJs)

### CUJ 1: Creare la board e fissare la baseline

*   **Given**: L'app è installata sul sito Atlassian e sul workspace Bitbucket. Il repository ha una spec su Confluence e un README. Non esiste ancora una board per il repository.
*   **When**: L'utente apre Helmuth, sceglie il repository e tiene, cancella o aggiunge tile partendo dalle 7 proposte. Indica i documenti di specifica (l'app propone le pagine collegate dal Teamwork Graph) e avvia l'estrazione.
*   **Then**: Entro pochi minuti la board in bozza mostra le decisioni estratte, ognuna con la sua citazione e nella tile assegnata, oppure in «Altro». L'utente accetta, scarta o sposta le pedine e conferma. Da quel momento la baseline è fissata, la mappa dei collegamenti è salvata e parte il primo replay dello storico.

### CUJ 2: Aggiornare la board con il lavoro recente

*   **Given**: La baseline è fissata. Dopo l'ultimo aggiornamento sono stati creati commenti Jira o modifiche a pagine Confluence, e il trigger orario di Bitbucket ha già scaricato le PR e i commit nuovi.
*   **When**: L'utente apre la board e preme «Aggiorna».
*   **Then**: Il backend legge dalle API gli eventi successivi all'ultimo elaborato, li passa nell'imbuto e mostra le transizioni provvisorie sulle pedine interessate, con il segno «da confermare». Gli eventi che non contengono decisioni non producono nulla. Un evento già elaborato non viene elaborato due volte.

### CUJ 3: Confermare o correggere una transizione

*   **Given**: Sulla board ci sono transizioni provvisorie.
*   **When**: L'utente apre il pannello di una pedina provvisoria, legge le prove e il verdetto proposto, e sceglie «Conferma» oppure «Correggi» (cambiando stato, testo o tile).
*   **Then**: La transizione passa a `confirmed` o `corrected` e il segno «da confermare» sparisce. Una correzione si salva come esempio etichettato.

### CUJ 4: Riallineare spec e lavoro

*   **Given**: Una decisione ha una transizione confermata (sostituita, abbandonata o nuova).
*   **When**: L'utente sceglie una delle tre azioni dal pannello: aggiorna la spec, apri un ticket, oppure accetta e registra il motivo.
*   **Then**: L'app mostra l'anteprima della scrittura: il diff del paragrafo di spec o il testo del ticket con l'assegnatario. Solo dopo la conferma scrive su Confluence o Jira e registra l'azione nella cronologia della pedina. L'aggiornamento della spec non genera a sua volta un drift.

### CUJ 5: Rivedere la storia con la timeline

*   **Given**: La board ha transizioni nel tempo.
*   **When**: L'utente trascina lo slider indietro oppure preme play.
*   **Then**: La board mostra lo stato a quel momento, comprese le tile poi cancellate. Si muovono solo le pedine che cambiano tra un passo e l'altro, e la board non si può modificare finché non si torna a oggi.

### CUJ 6: Prevenire il drift con Rovo

*   **Given**: La board ha una baseline. L'agente Rovo «Helmuth» è disponibile sul sito.
*   **When**: Un utente chiede a Rovo «we want to move to MongoDB, does it conflict with the spec?» oppure «what changed since October?».
*   **Then**: Rovo chiama `check_against_spec` o `get_drift_summary` e risponde citando la decisione contraddetta, la sezione della spec e lo stato attuale.

### CUJ 7: Installazione da parte di un giudice

*   **Given**: Un sito Atlassian pulito e un workspace Bitbucket del giudice.
*   **When**: Il giudice installa l'app dal link, lancia lo script del progetto demo seguendo le istruzioni e apre Helmuth.
*   **Then**: Lo script crea spec, issue, commenti e PR con i drift piantati. Il giudice crea la board come in CUJ 1 e, dopo il primo replay, vede i drift senza configurare il backend. Se crea una issue nuova e preme «Aggiorna», la vede elaborata.

### CUJ 8: Cancellare una tile o spostare una pedina

*   **Given**: La board ha tile con pedine.
*   **When**: L'utente cancella una tile, oppure trascina una pedina in un'altra tile.
*   **Then**: Cancellando una tile, le sue pedine passano in «Altro» e il classificatore propone una nuova tile per ciascuna, come transizione provvisoria. Trascinando una pedina, lo spostamento vale subito e si salva come esempio etichettato.

### CUJ 9: Contraddizione segnalata nella issue

*   **Given**: La board ha una baseline con la decisione «PostgreSQL come database principale».
*   **When**: Qualcuno crea la issue «Migrate orders to MongoDB» e la apre.
*   **Then**: Il pannello Helmuth della issue mostra «Contradicts: *PostgreSQL as primary database*», con la sezione della spec e il link alla pedina. Se non c'è contraddizione il pannello dice che la issue è coerente con la spec. Riaprire la issue senza modifiche non richiama i modelli.

## Technical Plan (Architecture)

### Componenti

```text
 Atlassian (sito + workspace Bitbucket)                Backend Helmuth (container Python)
 ┌──────────────────────────────────────┐              ┌──────────────────────────────────────────┐
 │ App Forge (TypeScript)               │  Forge       │ FastAPI                                  │
 │  • Custom UI board (React)           │  Remote      │  auth: verifica FIT, tenant da           │
 │  • endpoint → remote (niente logica) │ ───────────▶ │        installationId                    │
 │  • rovo:agent + rovo:action          │  FIT +       │  api/: board, tile, decisioni,           │
 │    (endpoint → remote)               │  token sist. │        transizioni, azioni, rovo         │
 └──────────────────────────────────────┘  + token     │  ingest/: client Jira, Confluence,       │
          ▲             ▲                  utente      │           Bitbucket, Teamwork Graph      │
          │ scritture   │ letture API                  │  pipeline/: A (baseline), B (imbuto)     │
          │ (con antep.)│ (replay)                     │  models/: Jev, giudice, embedding,       │
 ┌────────┴─────────────┴───────────────┐              │           reranker (tutti via API)       │
 │ Jira · Confluence · Bitbucket · TWG  │ ◀─────────── │  worker: job in Postgres                 │
 └──────────────────────────────────────┘              │  mcp/: server MCP sulle stesse funzioni  │
                                                       └──────────────┬───────────────────────────┘
                                                                      │
                          OpenRouter / provider compatibile OpenAI ◀──┤──▶ API reranker
                                                                      ▼
                                                       Postgres + pgvector
                                                       (event store, decisioni, mappa, job)
```

**App Forge.** Non contiene logica di dominio. La Custom UI chiama il backend con `invokeRemote` su un `endpoint` legato al `remote`. L'endpoint ha abilitati `appSystemToken` (letture e scritture sulle API come app) e `appUserToken` (Teamwork Graph, che gira solo come utente). Le action Rovo puntano allo stesso remote. L'unico trigger è lo `scheduledTrigger` orario dell'installazione Bitbucket, legato a un endpoint con `appSystemToken` (D6). Non ci sono trigger su eventi.

**Autenticazione e tenant.** Ogni chiamata porta il Forge Invocation Token (FIT) nell'header `authorization`. Il backend lo verifica con le chiavi JWKS di Forge (issuer `forge/invocation-token`, audience = app id). Dal payload ricava installazione, sito e URL base delle API. Il tenant è l'installazione: tutte le tabelle hanno `tenant_id` e ogni query lo filtra. I token OAuth arrivano negli header `x-forge-oauth-system` e `x-forge-oauth-user`, sono opachi e brevi, e il backend non li salva.

**Backend.** Un solo processo FastAPI con un worker in background nello stesso container. I job lunghi (estrazione della baseline, replay) si registrano in una tabella `jobs` e il worker li prende con `SELECT … FOR UPDATE SKIP LOCKED`. La UI interroga lo stato del job finché non è finito.

**Postgres.** Un solo database, con questi gruppi di tabelle:
- configurazione: `tenants`, `boards` (una per repository), `tiles`;
- documenti: `spec_documents`, `chunks` (testo, percorso della sezione, versione, embedding);
- decisioni: `decisions` (stato corrente, materializzato) e la vista `decision_search` (embedding più indice di ricerca testuale per BM25);
- event store: `events`, solo in aggiunta. Ogni riga è un fatto: `decision_created`, `transition_proposed`, `transition_reviewed`, `tile_created`, `tile_deleted`, `decision_moved`, `first_contact`, `realignment_executed`, con payload JSON e `occurred_at` (data del fatto originale) distinto da `recorded_at`;
- ingresso: `raw_events` (evento grezzo dalle API, chiave unica `(tenant, fonte, id_esterno, versione)`), `ingest_cursors` (ultimo istante elaborato per fonte);
- grafo: `link_map` (archi del Teamwork Graph e degli identificativi nei payload);
- apprendimento: `labeled_examples`.

Lo stato della board a un istante si ottiene rigiocando `events` fino a quell'istante. Lo stato di oggi è materializzato in `decisions` e `tiles` per leggere velocemente. Ogni scrittura di evento aggiorna la proiezione nella stessa transazione.

### Flusso della pipeline A (baseline)

1. La UI salva tile e documenti di specifica e avvia il job `build_baseline`.
2. Il backend scarica le pagine Confluence e i file del repository (README, `docs/**`) con il token di sistema e li spezza sui titoli.
3. Con il token utente traversa il Teamwork Graph e salva `link_map`.
4. Ogni chunk passa dal router (Jev, sì/no con logprobs). Sotto soglia il chunk si scarta; la soglia è bassa.
5. Il giudice estrae le decisioni in JSON con schema fisso. Una decisione la cui citazione non compare nel chunk si scarta.
6. La tile si assegna con la similarità di embedding tra la decisione e titolo, descrizione e fonti della tile. Nei casi incerti decide il giudice, e sotto soglia la decisione va in «Altro».
7. La deduplica unisce le coppie con similarità alta confermate dal giudice.
8. Le decisioni entrano in stato bozza. Alla conferma dell'utente si scrivono gli eventi `decision_created` con `origin: baseline` e parte il job `replay`.

### Flusso della pipeline B (replay)

1. Il job `replay` legge gli eventi successivi al cursore di Jira e Confluence:
   - Jira: issue, commenti, cambi di stato e changelog;
   - Confluence: versioni delle pagine nel perimetro, con diff dei paragrafi.

   Bitbucket non si legge qui: lo `scheduledTrigger` orario dell'installazione Bitbucket ha già scaricato in `raw_events` PR con stato e commenti, messaggi dei commit e diff dei file di dipendenze e configurazione, con le date per il primo contatto (D6). Il replay elabora tutti i `raw_events` non ancora elaborati, di qualunque fonte, in ordine di data.

   Prima scarica tutto in `raw_events`, poi elabora. In questo modo un token che scade durante l'elaborazione non interrompe la lettura, e un replay ripreso non duplica nulla.
2. Gli eventi generati dall'app stessa (spec aggiornata, ticket creato) si riconoscono da un marcatore scritto dall'app e si scartano.
3. Normalizzazione, raggruppamento con `link_map`, router, estrazione, retrieval (BM25 più embedding fusi, poi reranker via API con le due feature del grafo), cascata di classificazione: vedi «Pipeline B» e «Classificazione della relazione» nel Riferimento di dominio.
4. Ogni verdetto diventa un evento `transition_proposed` con prove, confidenza e `status: provisional`. Le modifiche ai documenti di specifica aggiornano la baseline invece di generare drift.
5. Il cursore avanza solo a fine job riuscito.

### Livello modelli

- **Client unico** compatibile OpenAI, con configurazione per livello: `JEV_BASE_URL`, `JEV_MODEL`, `JUDGE_BASE_URL`, `JUDGE_MODEL`, `EMBED_BASE_URL`, `EMBED_MODEL`, più chiave e URL del reranker.
- **Jev.** Ogni domanda ha un prompt che obbliga a un solo token tra le etichette ammesse: `yes`/`no`, oppure `entail`/`contradict`/`neutral`. La richiesta chiede `logprobs` e `top_logprobs`, e il routing OpenRouter richiede i provider che supportano quei parametri. La confidenza è la probabilità dell'etichetta scelta, normalizzata sulle sole etichette ammesse. Se i logprobs mancano, la chiamata solleva un errore e la coppia passa al giudice.
- **Giudice.** JSON con schema fisso per estrazione, conferma della deduplica, assegnazione incerta della tile ed escalation della relazione.
- **Taratura.** Le soglie del router e dell'escalation stanno in configurazione e si scelgono sul dataset con verità nota.

### Teamwork Graph

Le chiamate al Teamwork Graph girano solo come utente. Con D1 ogni replay parte da un'azione dell'utente, quindi il token utente c'è a ogni aggiornamento: la `link_map` si aggiorna all'inizio di ogni replay. Le action Rovo e il server MCP leggono la `link_map` salvata. Tutto l'accesso al Teamwork Graph sta in un solo modulo (`ingest/twg.py`), perché l'API è in Preview.

### Scritture verso Atlassian

Le azioni di riallineamento hanno due chiamate:
- `preview`: calcola il testo e restituisce l'anteprima, senza scrivere;
- `execute`: riceve l'id dell'anteprima, scrive con il token di sistema e registra `realignment_executed`.

Ogni scrittura porta il marcatore che il replay usa per ignorarla.

### Rovo e MCP

Le sei action (`get_drift_summary`, `get_decision_history`, `check_against_spec`, `list_pending_transitions`, `confirm_transition`, `create_realignment_ticket`) sono funzioni del backend esposte due volte:
- come endpoint per le action Rovo;
- come strumenti del server MCP, autenticato con un token per board (D7). Da MCP, `create_realignment_ticket` crea un'anteprima in attesa che l'utente esegue dalla board.

`check_against_spec` usa lo stesso retrieval e la stessa cascata della pipeline B, ma non scrive eventi.

### Rischi tecnici di questo piano

- **Durata dei token.** I token OAuth di Forge Remote sono brevi. Il replay scarica prima e poi elabora (passo 1 della pipeline B). Se il solo download supera la durata del token, il job si ferma e la UI chiede di premere di nuovo «Aggiorna»: il cursore non avanza e niente si perde.
- **Provider con logprobs.** Se nessun modello economico con logprobs regge le domande NLI, la cascata manda tutto in escalation. Il costo per evento sale ma il risultato resta corretto. La valutazione lo misura nel confronto cascata contro solo giudice.
- **Container unico.** API, worker e server MCP condividono un processo, e un replay pesante rallenta la UI. Accettabile per un repository demo; il worker si separa se serve.

## Riferimento di dominio

Questa sezione riprende dal v0 il contesto e le regole di dominio ancora valide, corrette secondo le decisioni D1–D10. Il Technical Plan e la Detailed Implementation rimandano qui.

### Contesto: Codegeist 2026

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

### Strumenti e ambiente

**Passo zero, prima del giorno 1.**

1. Account developer Atlassian e sito cloud di sviluppo gratuito con Jira e Confluence.
2. Workspace Bitbucket Cloud con il repository del progetto demo.
3. Forge CLI installata e collegata all'account (`forge login`).

**Ciclo di sviluppo.** `forge create` per l'app, `forge deploy` sull'ambiente development, `forge install` sul sito e sul workspace Bitbucket, `forge tunnel` per sviluppare in locale. L'ambiente production serve ai giudici (link di installazione) e al Marketplace.

**Stack.** Custom UI (React) per board, editor della tile e pannello della pedina: la grafica a pixel e il trascinamento non si fanno in UI Kit. Resolver Forge sottili, backend nostro raggiunto tramite Forge Remote.

**Cosa dicono le regole di Codegeist sul backend.** Il regolamento chiede un'app costruita su Forge, con manifest e almeno un modulo, integrata con almeno un prodotto Atlassian e installabile dai giudici tramite link, con istruzioni per ogni passo di configurazione. Non chiede lo stato «Runs on Atlassian» e non vieta backend esterni: Forge Remote è ammesso. Il bonus Marketplace richiede l'app pubblicata oppure inviata in revisione (basta il link al ticket di revisione). Fonte: codegeist2026.devpost.com/rules

### Glossario

| Termine | Significato |
| --- | --- |
| Progetto | Un repository Bitbucket. Una board per repository. |
| Documenti di specifica | I documenti che l'utente indica come punto di partenza, in greenfield o brownfield: pagine Confluence o file del repository (es. README, cartella docs). |
| Decisione | Un enunciato atomico e verificabile su come deve essere il sistema, con la citazione da cui viene. |
| Fonti suggerite | Dove l'utente dice di trovare una parte del progetto: pagine Confluence (anche per sezione), epiche, componenti o label Jira, percorsi del repository Bitbucket (es. src/api/\*\*). Sono indizi per il classificatore, non filtri. |
| Bioma e set di pedine | L'aspetto di una tile: uno di 8 biomi a pixel (prateria, foresta, montagna, tundra, deserto, lava, mare, palude) e uno di 5 set di pedine (edifici, alberi, cristalli, barche, torri). |
| Altro (`other`) | La panchina fuori dalla board per le decisioni che non hanno una tile, per esempio dopo la cancellazione di una tile. |
| Tile | Una parte del progetto definita dall'utente: titolo, descrizione, bioma, set di pedine, colore e fonti suggerite. La board parte con 7 tile proposte (Architettura, API e contratti, Modello dati, Non funzionali, Rilascio e processo, Perimetro funzionale, Tecnologia). Una tile non si modifica: si crea o si cancella. |
| Baseline | L'insieme delle decisioni estratte dai documenti di specifica e confermate dall'utente. È la board al tempo zero. |
| Primo contatto | Il momento in cui una decisione incontra per la prima volta il codice: la data più vecchia tra le PR e i commit collegati alle issue della decisione. Si calcola in modo deterministico dal Teamwork Graph. |
| Evento | Un cambiamento su Jira, Confluence o Bitbucket letto dal replay o dal trigger pianificato di Bitbucket (D6). |
| Cambiamento | Un gruppo di eventi collegati tra loro (commento, PR, chiusura) che parlano della stessa modifica. |
| Prova | Il frammento di un evento (commento, PR, diff) che sostiene un cambio di stato. |
| Mappa dei collegamenti | Copia nel backend dei collegamenti del Teamwork Graph nel perimetro del repository, usabile senza utente collegato. |
| Drift | Qualsiasi decisione con stato diverso da «confermata». |
| Pedina | La rappresentazione di una decisione sulla board. |
| Transizione | Il passaggio di una decisione da uno stato all'altro, prima provvisorio e poi definitivo. |

### Teamwork Graph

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

Le date vengono dalle API Bitbucket (data di creazione della PR, data del commit), perché la documentazione del TWG non ne riporta sugli oggetti External. Il calcolo usa la mappa dei collegamenti nel backend, quindi gira anche senza utente collegato. Il risultato è un evento `first_contact` nell'event store, scritto una volta per decisione, che nella cronologia della pedina segna il confine tra la spec sulla carta e la spec alla prova del codice. Una decisione senza issue collegate resta senza contatto finché non le viene legata una prova. Il percorso è deterministico; l'unico anello probabilistico è il legame decisione → issue, che l'utente conferma o corregge come le altre prove.

**Mappa dei collegamenti.** Le chiamate al TWG girano solo come utente, mentre trigger e action devono funzionare anche senza un utente collegato. Per questo il backend mantiene una copia locale dei collegamenti:

1. **Alla configurazione della board**, con l'utente presente: traversata completa del perimetro e salvataggio della mappa nel backend.
2. **A ogni replay** («Aggiorna»), che parte sempre da un utente: aggiornamento incrementale della mappa.
3. **Nel trigger pianificato di Bitbucket, nelle action Rovo e nel server MCP**: si usa la mappa salvata, integrata dagli identificativi presenti nel payload dell'evento (es. la chiave della issue nel titolo della PR).

**Fuori dall'MVP: decisioni nel grafo.** I connector importano dati nel TWG e li rendono disponibili in Rovo Search, Rovo Chat e negli agenti. Pubblicare ogni decisione come oggetto «Document» associato alle sue issue la renderebbe ricercabile da Rovo. Da verificare.

### Pipeline A: creazione della board

La board nasce dai documenti di specifica scelti dall'utente e diventa definitiva solo dopo la sua revisione.

1. **Costruzione della board.** L'utente parte da 7 tile proposte e le tiene, le cancella o ne aggiunge altre negli spazi vuoti. Per ogni tile indica titolo, descrizione e fonti suggerite: pagine Confluence, epiche, componenti o label Jira, percorsi del repository Bitbucket. Le fonti sono indizi, non filtri: tutti i documenti di specifica del repository (pagine Confluence, README, cartella docs) vengono processati comunque. Vale sia per greenfield sia per brownfield; nel brownfield l'app propone come fonti le pagine che il Teamwork Graph collega alle epiche del repository. Nello stesso momento, con l'utente presente, si costruisce la mappa dei collegamenti.
2. **Chunking per struttura.** I documenti si spezzano sui titoli. Ogni chunk tiene il percorso della sezione (es. «Pagamenti › Antifrode») e il riferimento alla versione del documento.
3. **Router (Jev, Noul).** Domanda: «questo paragrafo contiene una decisione di progetto?». Sotto soglia, il paragrafo si scarta. La soglia è bassa: un falso positivo costa una chiamata LLM, una decisione persa costa la board.
4. **Estrazione (LLM via OpenRouter).** Un solo passaggio per paragrafo restituisce JSON con schema fisso: tutte le decisioni, ciascuna assegnata alla tile più adatta. La classificazione confronta la decisione con titolo, descrizione e fonti delle tile (embedding) e passa all'LLM solo i casi incerti; sotto soglia la decisione va in «Altro» (vedi Schemi dati).
5. **Verifica della citazione.** Ogni decisione deve riportare un frammento testuale presente nel chunk. Se il frammento non c'è, la decisione è inventata e si scarta.
6. **Deduplica.** Embedding di ogni enunciato; le coppie molto simili vanno a una conferma via LLM e si fondono, unendo le citazioni.
7. **Grafo.** Ogni decisione diventa un nodo con archi verso la sezione di origine (`DERIVED_FROM`), le entità citate (`MENTIONS`: Kafka, `/orders`, PostgreSQL) e le decisioni più simili (`SIMILAR_TO`, kNN).
8. **Layout.** In ogni tile una griglia di 5 slot: ogni decisione occupa uno slot, quindi nessuna pedina si sovrappone. La posizione non porta significato, perché lo stato si legge dall'icona della pedina. Lo slot si assegna una volta e non cambia. Quando la tile è piena la griglia passa a 10 slot, poi a 15, e così via.
9. **Revisione umana.** L'utente vede la board in bozza, accetta, scarta o ricategorizza le pedine. Alla conferma la baseline è fissata e la partita inizia.

RAPTOR resta fuori dall'MVP: i suoi nodi riassuntivi fondono più decisioni e perdono atomicità e citazione. La gerarchia territorio → gruppo → decisione copre già la stessa esigenza.

### Pipeline B: aggiornamento

Ogni evento delle tre fonti attraversa lo stesso imbuto, dal passo più economico al più costoso. La maggior parte degli eventi esce ai primi due passi.

**Ingresso degli eventi**

| Fonte | Come entra (D1, D6) | Cosa passa al normalizzatore |
| --- | --- | --- |
| Jira | replay su «Aggiorna»: issue create, aggiornate, commentate dopo il cursore | Titolo della issue + ciò che è cambiato: nuovo commento, nuova descrizione, nuovo stato |
| Confluence | replay su «Aggiorna»: nuove versioni delle pagine nel perimetro | Solo i paragrafi cambiati tra due versioni |
| Bitbucket | `scheduledTrigger` orario: PR create, aggiornate, mergiate, rifiutate e i loro commenti; commit | Titolo e descrizione della PR, messaggi dei commit, riassunto del diff di dipendenze e configurazione |

Il primo replay, alla conferma della baseline, rigioca tutto lo storico in ordine di data con lo stesso imbuto.

**L'imbuto**

1. **Normalizzazione.** Ogni evento diventa un testo breve e autosufficiente, con i metadati: fonte, autore, data, stato della issue, PR mergiata sì/no, link.
2. **Raggruppamento per collegamento.** Con la mappa dei collegamenti, gli eventi legati tra loro (commento su una issue, PR che la chiude, chiusura della issue) si uniscono in un unico «cambiamento» con più prove.
3. **Router (Jev, Noul).** «Questo cambiamento contiene una decisione?». Se no, si scarta.
4. **Estrazione (LLM).** Stesso schema JSON della pipeline A.
5. **Retrieval dei candidati.** BM25 + similarità di embedding sulle decisioni della board (baseline e nuove), fusione dei risultati, poi reranker → top-K. Il reranker usa anche due feature dalla mappa: entità in comune e distanza nel grafo tra la prova e le fonti della decisione.
6. **Classificazione della relazione** su ogni coppia (cambiamento, candidato): vedi la sezione dedicata.
7. **Transizione provvisoria.** L'evento si registra con prove e confidenza, e la pedina cambia stato in modo provvisorio.
8. **Conferma umana.** La board mostra la transizione come «da confermare» e un utente conferma o corregge: vedi Human in the loop.

**Regole trasversali**

- **Modifiche ai documenti di specifica.** Non sono drift ma riallineamento: aggiornano la baseline invece di generare una transizione di deriva.
- **Una decisione, più eventi.** Grazie al raggruppamento, commento, PR e chiusura della issue sullo stesso cambiamento accumulano prove sulla stessa transizione, invece di creare tre drift. Eventi che arrivano dopo si agganciano alla transizione già aperta.
- **Niente cicli.** Replay e trigger ignorano gli eventi generati dall'app stessa (spec aggiornata, ticket creato), riconosciuti dal marcatore `helmuth:generated`.
- **Nessun legame forte con la board.** Se il segnale è una decisione ma nessun candidato supera la soglia, nasce una decisione **nuova**, nel primo slot libero della tile assegnata.
- **Mappa mancante.** Un evento su un oggetto che la mappa non conosce si collega tramite gli identificativi nel payload; al primo accesso utente la mappa si aggiorna e l'evento si ricollega.
- **Tile nuove.** Una tile creata dopo la baseline classifica solo da quel momento: le decisioni già sulla board restano dove sono, a meno che l'utente non le trascini. La creazione è un evento (fatto `tile_created`), così il replay mostra quando è nata.
- **Tile cancellate.** Le pedine della tile passano in «Altro» e il classificatore le riassegna in automatico alle tile rimaste, con una transizione provvisoria da confermare (fatto `tile_deleted`).
- **Spostamenti manuali.** Trascinare una pedina su un'altra tile è una correzione umana (fatto `decision_moved`): vale subito, entra nella cronologia della pedina e finisce negli esempi etichettati che tarano il classificatore.

### Schema della decisione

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
  "slot": 3
}
```

- `tileId` è l'id di una tile della board oppure `other` (la panchina «Altro»).
- `origin` vale `baseline` oppure `emerged` (decisione nata durante il lavoro).
- `slot` è l'indice della pedina nella griglia della tile, assegnato alla creazione e mai cambiato.
- **Tile**: `id`, `title`, `description`, `biome`, `pawnSet`, `color`, `sources` (confluence, jira, bitbucket), `slot` (posizione sulla griglia esagonale), `createdAt`, `deletedAt`.
- I fatti dell'event store sono nella tabella «Event store: tipi di fatto» della Detailed Implementation.

**Stati della decisione:** `confirmed`, `challenged` (in discussione), `superseded` (sostituita), `abandoned`, `new`.

**Stato della transizione:** `provisional` finché l'utente non risponde, poi `confirmed` oppure `corrected`.

### Classificazione della relazione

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

### Human in the loop

I cambi di stato si applicano subito ma restano provvisori: diventano definitivi solo dopo la conferma dell'utente.

1. **Applicazione provvisoria.** La pipeline B registra la transizione con `status: provisional` e la board la mostra subito, con un segno visivo di «da confermare».
2. **Segnalazione.** In testa alla board il contatore «N da confermare» filtra le transizioni provvisorie, e Rovo le elenca con `list_pending_transitions`. Non ci sono notifiche esterne (D8).
3. **Revisione.** Per ogni transizione l'utente vede la decisione, le prove e il verdetto proposto, e sceglie:
   - **Conferma**: la transizione passa a `confirmed` e il passo N+1 diventa definitivo.
   - **Correggi**: l'utente cambia stato, testo o categoria («in realtà qui intendevo questo»); la transizione passa a `corrected` con la versione dell'utente.
4. **Apprendimento.** Le correzioni si salvano come esempi etichettati: servono a tarare le soglie e, più avanti, come esempi few-shot per l'LLM.

Le azioni di riallineamento (aggiorna la spec, apri un ticket, accetta e registra) sono separate dalla conferma e partono solo su transizioni definitive. Ogni scrittura su Confluence o Jira mostra prima un'anteprima e chiede conferma.

**Persone collegate.** Le persone collegate al cambiamento nella mappa dei collegamenti (chi ha creato la issue, scritto il commento, aperto o revisionato la PR) servono come assegnatari proposti dei ticket di riallineamento.

### Board e UX

La board è una Custom UI di Forge (React) che legge un solo JSON di decisioni ed eventi; il principio guida è che si muove solo ciò che è cambiato. Prototipo: [helmuth-prototipo.html](helmuth-prototipo.html) e [Helmuth Board](https://claude.ai/artifact/Lef32gxpgrMPPC1PrNXrQG).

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

**Timeline.** In basso uno slider con un passo per ogni fatto dell'event store (D9), barre per giorno (quanti cambiamenti) e un tasto play che rigioca la partita.

**Pannello laterale.** Cliccando una pedina: categoria, stato, testo nella spec, testo di oggi, cronologia con le prove linkate, le tre azioni di riallineamento con quella suggerita in evidenza e l'anteprima di ciascuna.

**Agente Rovo.** Risponde in chat a domande come «cosa è cambiato rispetto alla spec da ottobre?» usando le stesse action che alimentano la board (vedi Agente Rovo e server MCP).

**Stile.** Fondo avorio, linee antracite da 1 px, accento terracotta, sans per l'interfaccia e monospace per date e contatori, animazioni brevi solo sulle pedine che cambiano. Tema scuro da aggiungere.

**Editor della tile.** Titolo, descrizione, bioma, set di pedine, colore e fonti suggerite (pagine Confluence, riferimenti Jira per epica, componente o label, percorsi Bitbucket), con anteprima della tile. Su una tile esistente l'editor si apre in sola lettura, con il pulsante per cancellarla.

**Pannello della pedina.** Finestra con bordo a pixel nel colore del bioma della tile: testo nella spec, testo di oggi, cronologia in cui ogni passo porta le sue fonti (pagina Confluence con sezione, issue Jira, PR), spostamento in un'altra tile come alternativa da tastiera al trascinamento, conferma delle riclassificazioni provvisorie e azioni di riallineamento.

### Agente Rovo e server MCP

Le capacità di Helmuth sono esposte come action Rovo riutilizzabili, che anche altri agenti possono chiamare; il server MCP espone le stesse funzioni agli agenti esterni.

**I pezzi**

- **Action** (`rovo:action`): una funzione con nome e descrizione in testo semplice, che l'agente legge per decidere quando usarla. Con Forge Remote l'action punta a un endpoint del nostro backend, senza duplicare la logica.
- **Agente** (`rovo:agent`): «Helmuth», definito da un prompt e dall'elenco delle action.
- **Server MCP**: stesse funzioni, per Claude, Cursor e altri agenti esterni, autenticato con un token per board (D7).

**Action**

| Action | Tipo | A cosa serve |
| --- | --- | --- |
| `get_drift_summary` | GET | Drift per territorio e cambiamenti principali da una certa data |
| `get_decision_history` | GET | Genealogia di una decisione (archi `SUPERSEDES`) con le prove |
| `check_against_spec` | GET | Dato un testo qualsiasi, dice se contraddice una decisione della spec e quale |
| `list_pending_transitions` | GET | Transizioni provvisorie da confermare |
| `confirm_transition` | UPDATE | Conferma o corregge una transizione |
| `create_realignment_ticket` | CREATE | Prepara il ticket per tornare alla spec, con assegnatario dalla mappa dei collegamenti. Da MCP crea un'anteprima in attesa eseguita dalla board (D7) |

**`check_against_spec` è l'action riutilizzabile per eccellenza.** Un agente di code review, uno di triage o Rovo stesso mentre qualcuno scrive una issue possono chiedere se una proposta contraddice la spec. Esempio: «passiamo a MongoDB» → «contraddice *PostgreSQL come database principale*, spec v1, sezione Dati». Il prodotto passa così da rilevare il drift a prevenirlo.

**Funzionamento senza utente.** Le action leggono l'event store e la mappa dei collegamenti nel backend, quindi non dipendono da chiamate al Teamwork Graph nel momento in cui vengono invocate.

**Limite noto.** Gli agenti avviati da regole di automazione non invocano action CREATE, UPDATE, DELETE e TRIGGER. Per questo la prevenzione fuori dalla chat non passa dall'automazione, ma dal pannello della issue (D13).

### Valutazione

Il progetto della demo è anche il dataset di valutazione: un repository finto, in inglese, con drift piantati di cui conosciamo la verità.

- **Dataset.** Una spec (Confluence + README), 30–40 issue Jira con commenti e cambi di stato, 10–15 PR. Dentro, 10–15 drift piantati di ogni tipo (contestazione, sostituzione, abbandono, decisione nuova, cambio di categoria) e una quota di eventi rumorosi senza decisioni. Lo genera uno script, che serve anche ai giudici per popolare la loro installazione.
- **Metriche per stadio.** Router: recall (le decisioni perse non si recuperano). Estrazione: precision e recall delle decisioni rispetto a quelle annotate. Retrieval: recall@K del candidato giusto. Relazione: accuratezza e matrice di confusione sulle 6 etichette. End-to-end: precision e recall dei drift sulla board.
- **Confronti.** Cascata Jev contro solo LLM giudice: accuratezza, costo e latenza per evento.
- **Taratura.** Soglie di router ed escalation scelte sul dataset con predizione selettiva.

### Lettura da giudice

Se consegnato funzionante, il progetto vale circa 8/10 sui criteri di Codegeist ed è candidato al podio; il rischio principale è il tempo, non l'idea.

| Criterio (20% ciascuno) | Voto | Punto forte | Rischio |
| --- | --- | --- | --- |
| Implementazione tecnica | 8 | Pipeline reale su tre fonti, NLI a cascata, TWG nel percorso critico, valutazione con verità nota | Dati sintetici e backend esterno possono sembrare una demo preparata |
| Design | 9 | Board memorabile, diversa da ogni altra app Atlassian | Rifinitura nella Custom UI, tema scuro, coerenza con l'interfaccia Atlassian |
| Impatto potenziale | 7 | Documentazione che invecchia: problema noto a ogni team | Pubblico da rendere nitido; serve una spec iniziale per partire |
| Innovazione | 8 | Drift a livello di singola decisione, dinamica di popolazione visiva, prevenzione via Rovo | L'NLI va spiegata in una frase |
| Presentazione | 8 | Il tasto play è fatto per il video | Cinque minuti per problema, demo e tecnica |

**Mosse per alzare i voti**

1. **Prova dal vivo nel video**: una issue commentata durante la registrazione, poi «Aggiorna» e la pedina che cambia stato. Per una PR si lancia a mano il trigger Bitbucket invece di aspettare l'ora.
2. **Un personaggio e un numero**: il tech lead che riapre la spec dopo tre mesi; «X decisioni su N non erano più vere», dalla valutazione sul progetto demo.
3. **Teamwork Graph essenziale**: perimetro e raggruppamento degli eventi ricavati dal grafo, mostrati nel video.
4. **Chiusura sulla prevenzione**: `check_against_spec` chiamata da Rovo mentre qualcuno scrive una issue.

### Rischi

| Rischio | Effetto | Contromisura |
| --- | --- | --- |
| Scope troppo ampio per 13 giorni | App incompleta alla consegna | Ordine di costruzione fisso; skill e connector solo dopo la consegna; taglio di scope con controllo il 16 dicembre (D11) |
| Falsi allarmi di drift | L'utente smette di fidarsi della board | Regola dell'impegno, raggruppamento per collegamento, soglie tarate, conferma umana |
| Accesso al Teamwork Graph o query mancanti | Perimetro e raggruppamento da rifare a mano, bonus perso | Verifica entro fine giorno 1; ripiego su identificativi nei payload e link remoti Jira (D14) |
| TWG chiamabile solo come utente | Trigger Bitbucket e action senza dati di contesto | Mappa dei collegamenti nel backend, aggiornata a ogni replay |
| API TWG in Preview | Schemi che cambiano durante lo sviluppo | Query curate dove possibile; accesso isolato in un solo modulo |
| Dati che escono da Atlassian verso il backend | Obiezioni su privacy e Marketplace | Inviare solo i testi normalizzati; dichiararlo nella pagina dell'app |
| Jev su testi lunghi o fuori dall'inglese | Classificazioni sbagliate | Normalizzatore che accorcia, escalation all'LLM, demo in inglese |
| La board consuma i giorni | Backend debole | Board a strati: statica, poi pannello, poi slider, animazioni per ultime |
| Backend esterno via Forge Remote | L'app non ottiene lo stato «Runs on Atlassian»; se il backend cade durante il giudizio l'app non funziona | Il regolamento Codegeist non chiede «Runs on Atlassian» e il bonus Marketplace accetta anche app in revisione. Backend multi-tenant senza configurazione manuale, monitorato fino alla fine del giudizio; egress e dati dichiarati nella pagina dell'app |
| Bitbucket fuori dal sito di sviluppo | Eventi di Bitbucket e di Jira e Confluence arrivano da installazioni diverse dell'app | Trigger pianificato sull'installazione Bitbucket e collegamento repository ↔ board in configurazione (D6); verifica entro fine giorno 1; ripiego sul token del repository inserito dall'utente (D15) |
| Classificazione su tile create dall'utente | Decisioni nella tile sbagliata | Descrizione della tile obbligatoria, fonti come indizi, soglia verso «Altro», correzione per trascinamento salvata come esempio etichettato |
| Installazione da parte dei giudici | Il link non funziona nel loro ambiente: il primo stadio del giudizio è passa o non passa | Script del progetto demo e istruzioni per ogni passo di configurazione, come chiede il regolamento; prova completa su un sito pulito prima della consegna |

## Alternatives Considered

Le alternative vengono da due fonti: le scelte scartate nel v0 e le opzioni presentate in questo draft per D1–D5. Le motivazioni sono i compromessi discussi al momento della scelta.

### Alternative A: Trigger Forge live su tutte le fonti (contro D1)

*   **Pro**: Prova dal vivo nel video, notifica reale alle persone collegate, prodotto completo.
*   **Contro**: I trigger girano senza utente, quindi la mappa dei collegamenti deve funzionare da subito senza token utente. Servono deduplica tra replay e live ed esclusione degli eventi dell'app. Dipende da Q6 (installazione Bitbucket separata). È il pezzo che costa più giorni.
*   **Reason for Rejection**: Rejected by author: costo in giorni troppo alto con 13 giorni rimasti, e rischio legato a Q6 sul percorso critico. Il pulsante «Aggiorna» mostra comunque un effetto reale quando un giudice crea una issue.

### Alternative B: Replay più trigger live solo su Jira (contro D1)

*   **Pro**: Prova dal vivo via Jira a circa metà costo, Q6 resta fuori dal percorso live.
*   **Contro**: Comportamento asimmetrico: una PR non produce effetto finché qualcuno non preme «Aggiorna». Codice dei trigger da estendere dopo.
*   **Reason for Rejection**: Rejected by author: due percorsi d'ingresso da mantenere per un guadagno limitato alla sola demo.

### Alternative C: Backend TypeScript serverless su Vercel (contro D2)

*   **Pro**: Un solo linguaggio e tipi condivisi con Forge, nessun server da tenere acceso.
*   **Contro**: Le funzioni hanno limiti di durata, quindi il replay va spezzato in passi idempotenti con una coda o un workflow. Valutazione e taratura scomode in TypeScript.
*   **Reason for Rejection**: Rejected by author: il replay di un intero storico sta meglio in un processo lungo, e la valutazione con verità nota è più rapida in Python.

### Alternative D: Backend TypeScript in container (contro D2)

*   **Pro**: Un solo linguaggio con Forge, replay in un processo lungo.
*   **Contro**: Server da tenere acceso come in D2, ma valutazione in TypeScript.
*   **Reason for Rejection**: Rejected by author: prende lo svantaggio operativo del container senza il vantaggio dell'ecosistema Python per la valutazione.

### Alternative E: Confidenza di Jev con voto su più campioni (contro D4)

*   **Pro**: Funziona con qualsiasi modello e provider.
*   **Contro**: Costo e latenza moltiplicati per N su ogni domanda. La confidenza ha pochi valori possibili, quindi la taratura è grossolana. Un modello sicuro di sé vota all'unanimità anche quando sbaglia.
*   **Reason for Rejection**: Rejected by author: la predizione selettiva richiede una confidenza continua, e il costo per N del replay pesa sul budget.

### Alternative F: Confidenza auto-dichiarata da Jev (contro D4)

*   **Pro**: La soluzione più semplice ed economica.
*   **Contro**: Gli LLM dichiarano confidenze mal calibrate e raggruppate su pochi valori, quindi le soglie tarate non reggono.
*   **Reason for Rejection**: Rejected by author: rende inutile la cascata, perché l'escalation non distingue i casi incerti.

### Alternative G: Embedding e reranker locali su CPU (contro D5)

*   **Pro**: Nessun fornitore in più, nessun costo per chiamata, i dati restano nel backend, risultati deterministici.
*   **Contro**: Immagine di diversi GB, circa 2 GB di RAM, avvio a freddo lento, centinaia di millisecondi per candidato sul reranker.
*   **Reason for Rejection**: Rejected by author: il peso del container e l'avvio a freddo mettono a rischio l'installazione da parte dei giudici.

### Alternative H: Retrieval senza reranker (contro D5)

*   **Pro**: Un componente in meno da costruire e tarare.
*   **Contro**: Più coppie arrivano alla cascata, e il top-K dipende da pesi tarati a mano.
*   **Reason for Rejection**: Rejected by author: il rischio di perdere il candidato giusto crea decisioni «nuove» duplicate, cioè falsi drift, che è il rischio principale per la fiducia nella board.

### Alternative I: Forge LLM al posto del backend esterno (dal v0)

*   **Pro**: Niente backend da ospitare, possibile stato «Runs on Atlassian».
*   **Contro**: Codegeist non dà crediti per i Forge LLM. Pochi modelli, niente logprobs, niente controllo su embedding e reranker.
*   **Reason for Rejection**: Rejected by author: costi senza crediti e pipeline di modelli non realizzabile dentro Forge.

### Alternative J: UI Kit invece di Custom UI (dal v0)

*   **Pro**: Aspetto coerente con Atlassian, meno codice di interfaccia.
*   **Contro**: Non permette la grafica a pixel, gli esagoni, il trascinamento né le animazioni della timeline.
*   **Reason for Rejection**: Rejected by author: la board è il punto forte sul criterio Design, e UI Kit non la rende possibile.

### Alternative K: RAPTOR per riassumere le decisioni (dal v0)

*   **Pro**: Struttura gerarchica pronta, retrieval su più livelli.
*   **Contro**: I nodi riassuntivi fondono più decisioni e perdono l'atomicità e la citazione.
*   **Reason for Rejection**: Rejected by author: una decisione senza citazione non si può verificare. La gerarchia tile → decisione copre già lo stesso bisogno.

### Alternative L: Solo LLM giudice, senza cascata Jev (dal v0, tenuta come confronto)

*   **Pro**: Un solo modello, un solo prompt, meno taratura.
*   **Contro**: Costo e latenza per coppia più alti, e nessuna confidenza continua per la predizione selettiva.
*   **Reason for Rejection**: Non scartata del tutto: resta come confronto nella valutazione e come ultimo taglio di scope (D11).

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Sicurezza e privacy.**
    *   Ogni chiamata dalla app Forge si verifica con il FIT, e ogni query filtra per `tenant_id`.
    *   I token OAuth di Forge non si salvano mai. I token MCP si salvano solo come hash SHA-256.
    *   Al backend e ai fornitori di modelli arrivano solo testi normalizzati e chunk di spec, mai diff grezzi del codice applicativo.
    *   La pagina dell'app dichiara gli egress: backend, OpenRouter, fornitore di embedding, Cohere.
*   **Costi e latenza.** Obiettivo: replay del progetto demo completo sotto i 10 minuti, e costo modelli del replay sotto 2 USD. Il report di valutazione misura costo e latenza per evento, separando cascata e solo giudice.
*   **Disponibilità durante il giudizio.** Il container è sempre acceso. Un controllo esterno su `GET /health` gira ogni 5 minuti fino alla fine del giudizio, e il backend è monitorato.
*   **Rilascio.** Ambiente Forge `development` per lo sviluppo, `production` per i giudici. Backend con due app Fly (`helmuth-dev`, `helmuth-prod`) e due branch Neon. Le migrazioni Alembic si applicano prima del deploy, e si torna indietro con `alembic downgrade -1` e il deploy dell'immagine precedente.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

Monorepo con quattro cartelle: `forge-app/` (TypeScript), `backend/` (Python), `demo/` (script del progetto demo), `eval/` (valutazione). Scelte meccaniche:
*   **Python:** 3.12 con `uv`, FastAPI, SQLAlchemy Core con Alembic, `psycopg` 3, `pydantic` v2 e `pydantic-settings`, `httpx`, SDK `openai`, `rank_bm25`, `pyjwt[crypto]`, SDK MCP ufficiale per Python. Strumenti: `pytest`, `ruff`, `mypy`.
*   **Frontend:** Vite, React 18, TypeScript, `@forge/bridge`, `vitest`, `eslint`.

I tipi condivisi passano dallo schema OpenAPI che FastAPI genera. La UI ne ricava i tipi TypeScript con `openapi-typescript`, e i file generati sono versionati.

### Event store: tipi di fatto

Ogni riga di `events` ha `id`, `tenant_id`, `board_id`, `type`, `decision_id` (può essere nullo), `occurred_at`, `recorded_at`, `payload` (JSON), `actor` (`system`, l'id dell'utente Atlassian, oppure `mcp:<token_id>`).

| `type` | Payload principale | Effetto sulla proiezione |
| :----- | :----------------- | :----------------------- |
| `board_created` | repository, tile iniziali | crea la board |
| `tile_created` / `tile_deleted` | oggetto tile / `tile_id` | aggiunge la tile / la marca cancellata e sposta le pedine in `other` |
| `decision_created` | oggetto decisione (vedi «Schema della decisione») | aggiunge la pedina nel primo slot libero della tile |
| `baseline_confirmed` | numero di decisioni | chiude la bozza |
| `transition_proposed` | `from_state`, `to_state`, `relation`, `new_statement`, `new_tile_id`, `evidence[]`, `confidence`, `change_id` | stato provvisorio sulla pedina |
| `transition_reviewed` | `transition_id`, `outcome` (`confirmed` o `corrected`), valori corretti | rende definitivo lo stato |
| `decision_moved` | `from_tile`, `to_tile`, `manual` (vero o falso) | cambia tile e slot |
| `first_contact` | `date`, `refs[]` | segna il primo contatto |
| `baseline_updated` | `decision_id`, nuovo testo, versione del documento | aggiorna la spec senza drift |
| `realignment_previewed` / `realignment_executed` / `realignment_stale` | tipo di azione, anteprima, riferimento creato | cronologia della pedina |

Rispetto al v0 lo schema cambia in due punti: `layout {x, y}` diventa `slot` (indice nella griglia della tile, che passa da 5 a 10 slot e oltre), e `new_category` diventa `new_tile_id`.

### API del backend (prefisso `/api`, autenticazione FIT)

| Metodo e percorso | Uso |
| :---------------- | :-- |
| `GET /api/board` | Stato attuale più l'elenco completo dei fatti, per la timeline (D9). |
| `POST /api/setup/board` | Crea la board: repository scelto, tile, documenti di specifica. |
| `GET /api/setup/repositories` | Repository registrati dall'installazione Bitbucket, per il collegamento (D6). |
| `GET /api/setup/suggested-docs` | Pagine collegate alle epiche, dal Teamwork Graph. |
| `POST /api/tiles` / `DELETE /api/tiles/{id}` | Crea o cancella una tile. |
| `POST /api/baseline/extract` | Avvia il job `build_baseline` e restituisce `job_id`. |
| `POST /api/baseline/review` | Accetta, scarta o sposta le decisioni in bozza e conferma la baseline. |
| `POST /api/refresh` | Avvia il job `replay` («Aggiorna»). |
| `GET /api/jobs/{id}` | Stato e avanzamento di un job. |
| `POST /api/decisions/{id}/move` | Spostamento manuale. |
| `POST /api/transitions/{id}/review` | Conferma o correzione. |
| `POST /api/realign/preview` / `POST /api/realign/{preview_id}/execute` | Riallineamento in due passi. |
| `GET /api/realign/pending` | Anteprime in attesa create da MCP (D7). |
| `POST /api/mcp-tokens` / `DELETE /api/mcp-tokens/{id}` | Gestione dei token MCP. |
| `POST /rovo/{action}` | Le sei action Rovo. |
| `POST /bitbucket/pull` | Endpoint dello `scheduledTrigger` Bitbucket. |
| `POST /bitbucket/lifecycle` | Registra il workspace e i repository all'installazione. |
| `/mcp` | Server MCP in streamable HTTP, autenticato con `Bearer` e token MCP. |
| `GET /api/issue-check?issueKey=` | Esito di `check_against_spec` per il pannello della issue, in cache per `(issueKey, versione)` (D13). |
| `PUT /api/setup/bitbucket-token` | Solo nel ripiego D15: salva cifrato il token del repository. |
| `GET /health` | Controllo di disponibilità. |

### Target Files to Create/Modify

#### Radice

##### 1. `README.md` (Create)
*   **Type / Scope**: Istruzioni per i giudici e per lo sviluppo.
*   **Proposed Changes**: Installazione dal link su sito e workspace, lancio dello script demo con le credenziali richieste, creazione della board, uso di «Aggiorna», generazione del token MCP. Sezione sviluppo con i comandi del Verification Plan. Il regolamento Codegeist chiede istruzioni per ogni passo di configurazione: è l'unico markdown di prodotto fuori da `docs/`.

##### 2. `.gitignore` (Modify)
*   **Type / Scope**: Configurazione.
*   **Proposed Changes**: Aggiunge `node_modules/`, `dist/`, `.venv/`, `__pycache__/`, `.env`, `eval/results/`.

#### App Forge (`forge-app/`)

##### 3. `forge-app/manifest.yml` (Create)
*   **Type / Scope**: Manifest Forge.
*   **Proposed Changes**:
    *   Modulo `jira:projectPage` «Helmuth» con risorsa Custom UI `static/board/dist`.
    *   `remotes`: `helmuth-backend` con `baseUrl` del backend per ambiente.
    *   `endpoint` `helmuth-api`, con `appSystemToken` e `appUserToken` abilitati.
    *   `endpoint` `helmuth-bitbucket` (`route.path: /bitbucket/pull`), con `appSystemToken`, legato a `scheduledTrigger` `bitbucket-pull` con `interval: hour`.
    *   Evento di installazione verso `/bitbucket/lifecycle`.
    *   Modulo `jira:issuePanel` «Helmuth» con risorsa Custom UI `static/issue-panel/dist`, legato a `helmuth-api` (D13).
    *   `rovo:agent` «Helmuth» con prompt in inglese ed elenco delle sei action, ciascuna con descrizione in testo semplice e schema degli input, legata a `helmuth-api` sul percorso `/rovo/{action}`.
    *   Scope: lettura e scrittura Jira (issue e commenti), lettura e scrittura Confluence (pagine), lettura repository e PR Bitbucket, `read:app-system-token`, `read:app-user-token`, più gli scope richiesti dal Teamwork Graph.

##### 4. `forge-app/package.json` (Create)
*   **Type / Scope**: Configurazione.
*   **Proposed Changes**: Script `build` (compila `static/board`), `deploy`, `lint`, `test`. Dipendenze di sviluppo della Forge CLI.

##### 5. `forge-app/static/board/package.json`, `vite.config.ts`, `tsconfig.json`, `index.html`, `eslint.config.js` (Create)
*   **Type / Scope**: Configurazione del frontend.
*   **Proposed Changes**: Build Vite in `dist/` con `base: './'`, come richiesto dalla Custom UI. Script `test` (vitest), `lint`, `gen:api` (`openapi-typescript` da `backend/openapi.json`).

##### 6. `forge-app/static/board/src/main.tsx`, `src/App.tsx` (Create)
*   **Type / Scope**: Componente radice.
*   **Proposed Changes**: Senza board mostra `SetupWizard`. Con la board in bozza mostra `BaselineReview`. Altrimenti mostra `Board` con `PendingBanner`, `Timeline` e il pannello. Gestisce un job in corso interrogando `GET /api/jobs/{id}` ogni 2 secondi.

##### 7. `forge-app/static/board/src/api/client.ts`, `src/api/schema.ts` (Create)
*   **Type / Scope**: Accesso al backend.
*   **Proposed Changes**: Funzioni tipizzate per ogni endpoint della tabella API, costruite su `invokeRemote` di `@forge/bridge` verso `helmuth-api`. `schema.ts` è generato da OpenAPI.

##### 8. `forge-app/static/board/src/state/projection.ts` (Create)
*   **Type / Scope**: Proiezione lato client.
*   **Proposed Changes**: `project(facts, untilIndex) → BoardState`, con le regole della tabella dei fatti. Serve alla timeline: lo slider sceglie `untilIndex` e il play lo incrementa. Le regole sono le stesse di `backend/helmuth/domain/projection.py`. Un test comune su `fixtures/projection_cases.json` garantisce che le due proiezioni diano lo stesso risultato.

##### 9. `forge-app/static/board/src/board/HexBoard.tsx`, `Tile.tsx`, `Pawn.tsx`, `EmptySlot.tsx`, `Bench.tsx` (Create)
*   **Type / Scope**: Board.
*   **Proposed Changes**:
    *   Griglia esagonale fino a 19 posizioni, con Architettura al centro.
    *   La tile mostra bioma, meteo (in base al numero di decisioni non confermate) e pedine negli slot.
    *   La pedina si disegna con sprite del set nel colore della tile, e lo stato si legge dall'aspetto (tabella in «Board e UX» del Riferimento di dominio). Le pedine provvisorie hanno il riquadro tratteggiato.
    *   Trascinamento della pedina verso un'altra tile, che chiama `move`. «+» sugli spazi vuoti. «Altro» come panchina.
    *   Animazione solo sulle pedine il cui stato cambia tra due proiezioni.

##### 10. `forge-app/static/board/src/board/sprites/` (Create)
*   **Type / Scope**: Asset grafici.
*   **Proposed Changes**: Sprite a pixel per 8 biomi e 5 set di pedine, rovina grigia, pixel d'accento. Palette in `palette.ts`: inchiostro, avorio, blu notte, verde abete, viola, con il terracotta riservato al drift.

##### 11. `forge-app/static/board/src/setup/SetupWizard.tsx`, `TileEditor.tsx` (Create)
*   **Type / Scope**: Configurazione della board.
*   **Proposed Changes**:
    *   Tre passi: scelta del repository (da `GET /api/setup/repositories`), tile (7 proposte modificabili prima della creazione, con editor di titolo, descrizione obbligatoria, bioma, set, colore e fonti), documenti di specifica (proposti da `suggested-docs`, più URL di pagine e percorsi del repository).
    *   L'editor di una tile esistente si apre in sola lettura, con il pulsante di cancellazione.

##### 12. `forge-app/static/board/src/review/BaselineReview.tsx` (Create)
*   **Type / Scope**: Revisione della baseline.
*   **Proposed Changes**: Board in bozza. Per ogni pedina, accetta, scarta o sposta, con la citazione evidenziata nel chunk. Il pulsante «Conferma baseline» chiama `POST /api/baseline/review`.

##### 13. `forge-app/static/board/src/panel/PawnPanel.tsx`, `RealignPreview.tsx` (Create)
*   **Type / Scope**: Pannello della pedina.
*   **Proposed Changes**:
    *   Testo nella spec e testo di oggi, cronologia con prove linkate, primo contatto.
    *   «Conferma» e «Correggi» sulle transizioni provvisorie, spostamento da tastiera.
    *   Le tre azioni di riallineamento con quella suggerita in evidenza. `RealignPreview` mostra il diff del paragrafo o il testo del ticket con l'assegnatario, e chiede conferma prima di `execute`.
    *   Avviso `realignment_stale` (Q9).

##### 14. `forge-app/static/board/src/timeline/Timeline.tsx`, `src/pending/PendingBanner.tsx`, `src/settings/McpTokens.tsx` (Create)
*   **Type / Scope**: Timeline, contatore, token.
*   **Proposed Changes**:
    *   Slider a passi su tutti i fatti (D9), barre per giorno, play a 2 passi al secondo. Fuori da oggi la board è in sola lettura.
    *   Banner con il pulsante «Aggiorna», il contatore «N da confermare» (che filtra le pedine provvisorie) e le anteprime in attesa da MCP.
    *   Gestione dei token MCP: genera (mostra il valore una volta sola), elenca, revoca.

##### 14b. `forge-app/static/issue-panel/` — `package.json`, `vite.config.ts`, `index.html`, `src/main.tsx`, `src/IssuePanel.tsx`, `src/IssuePanel.test.tsx` (Create)
*   **Type / Scope**: Pannello della issue (D13).
*   **Proposed Changes**: Legge la chiave della issue dal contesto di `@forge/bridge` e chiama `GET /api/issue-check`. Mostra la decisione contraddetta con citazione, sezione e link alla board, oppure «consistent with the spec». Se non esiste una board attiva per il progetto mostra un invito a crearla. Riusa il client di `static/board/src/api` tramite import relativo. Test: i tre stati (contraddizione, coerente, nessuna board).

##### 15. `forge-app/static/board/src/**/*.test.tsx`, `forge-app/static/board/src/state/projection.test.ts` (Create)
*   **Type / Scope**: Test del frontend.
*   **Proposed Changes**: Proiezione sui casi condivisi, assegnazione degli slot, rendering degli stati della pedina, timeline in sola lettura fuori da oggi, conferma obbligatoria prima di `execute`.

#### Backend (`backend/`)

##### 16. `backend/pyproject.toml`, `backend/uv.lock`, `backend/Dockerfile`, `backend/fly.toml`, `backend/.env.example` (Create)
*   **Type / Scope**: Build e deploy.
*   **Proposed Changes**:
    *   Dipendenze come sopra, configurazione di `ruff` e `mypy`.
    *   Dockerfile multi-stage `python:3.12-slim`, che lancia `uvicorn helmuth.main:app`.
    *   `fly.toml` con `min_machines_running = 1`, controllo su `/health` e regione vicina al branch Neon.
    *   `.env.example` elenca: `DATABASE_URL`, `FORGE_APP_ID`, `JEV_BASE_URL`, `JEV_MODEL`, `JEV_API_KEY`, `JUDGE_BASE_URL`, `JUDGE_MODEL`, `JUDGE_API_KEY`, `EMBED_BASE_URL`, `EMBED_MODEL`, `EMBED_API_KEY`, `RERANK_PROVIDER`, `RERANK_API_KEY`, `RERANK_MODEL`, `TOKEN_ENCRYPTION_KEY` (solo ripiego D15), e le soglie `ROUTER_THRESHOLD`, `TILE_ASSIGN_THRESHOLD`, `DEDUPE_THRESHOLD`, `RETRIEVAL_TOP_K`, `NEW_DECISION_THRESHOLD`, `ESCALATION_THRESHOLD`.

##### 17. `backend/alembic.ini`, `backend/migrations/env.py`, `backend/migrations/versions/0001_initial.py` (Create)
*   **Type / Scope**: Schema del database.
*   **Proposed Changes**:
    *   Estensione `vector`.
    *   Tabelle: `tenants`, `bitbucket_installations` (workspace, repository registrati), `boards` (`tenant_id`, `repository_uuid`, `jira_project_key`, `status` `draft`/`active`), `tiles`, `spec_documents`, `chunks` (`embedding vector`), `decisions` (proiezione corrente, `embedding vector`), `events`, `raw_events` (chiave unica `(tenant_id, source, external_id, version)`, `processed_at`), `ingest_cursors`, `link_map` (`from_ref`, `to_ref`, `relation`, `source` `twg`/`payload`), `jobs` (`type`, `status`, `progress`, `error`, `locked_at`), `realign_previews` (`status` `pending`/`executed`/`discarded`, `origin` `board`/`rovo`/`mcp`), `mcp_tokens` (`token_hash`, `board_id`, `revoked_at`), `labeled_examples`, `issue_checks` (`issue_key`, `issue_updated`, esito JSON), `bitbucket_tokens` (`board_id`, token cifrato; solo ripiego D15).
    *   Indici: `tenant_id` su tutte le tabelle, `(board_id, occurred_at)` su `events`, HNSW su `decisions.embedding` e `chunks.embedding`.

##### 18. `backend/helmuth/main.py`, `backend/helmuth/config.py` (Create)
*   **Type / Scope**: Applicazione.
*   **Proposed Changes**: Crea l'app FastAPI, monta i router e `/mcp`, e avvia il worker allo startup come task asyncio. `config.py` legge le variabili di `.env.example` con `pydantic-settings`.

##### 19. `backend/helmuth/auth/fit.py`, `backend/helmuth/auth/mcp_token.py`, `backend/helmuth/tenancy.py` (Create)
*   **Type / Scope**: Autenticazione.
*   **Proposed Changes**:
    *   `verify_fit(header) → InvocationContext`: verifica JWT con JWKS `https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json` (cache di 1 ora), issuer `forge/invocation-token`, audience `FORGE_APP_ID`. Estrae installazione, sito o workspace, URL base delle API, id utente, e i token dagli header `x-forge-oauth-system` e `x-forge-oauth-user`.
    *   Dipendenza FastAPI `require_context`.
    *   `mcp_token.py`: genera un token casuale di 32 byte, salva SHA-256, e risolve `board_id` dal `Bearer`.
    *   `tenancy.py`: crea o trova il tenant dall'installazione. Collega l'installazione Bitbucket alla board tramite `boards.repository_uuid`.

##### 20. `backend/helmuth/db/engine.py`, `backend/helmuth/db/tables.py` (Create)
*   **Type / Scope**: Accesso ai dati.
*   **Proposed Changes**: Engine e sessioni. Tabelle SQLAlchemy Core uguali alla migrazione.

##### 21. `backend/helmuth/domain/models.py` (Create)
*   **Type / Scope**: Modelli di dominio.
*   **Proposed Changes**:
    *   Pydantic per `Tile`, `Decision`, `Evidence`, `Fact` (unione discriminata per `type`, uno per riga della tabella dei fatti), `BoardState`.
    *   Enum `DecisionState` (`confirmed`, `challenged`, `superseded`, `abandoned`, `new`), `Relation` (`confirms`, `details`, `challenges`, `supersedes`, `abandons`, `unrelated`), `TransitionStatus` (`provisional`, `confirmed`, `corrected`).

##### 22. `backend/helmuth/domain/projection.py`, `layout.py`, `aggregation.py` (Create)
*   **Type / Scope**: Regole di dominio pure, senza I/O.
*   **Proposed Changes**:
    *   `apply(state, fact) → state` e `project(facts, until)`.
    *   `layout.first_free_slot(tile, occupied)`: la griglia ha 5 slot e passa a 10, 15 e oltre quando è piena. Lo slot di una pedina non cambia.
    *   `aggregation.next_state(decision, evidence_set)`: lo stato dipende da tutte le prove della decisione. Contestazione più prova impegnata con alternativa porta a `superseded`. Contestazione chiusa senza prove impegnate e con una prova che implica la decisione riporta a `confirmed`.

##### 23. `backend/helmuth/eventstore.py` (Create)
*   **Type / Scope**: Event store.
*   **Proposed Changes**: `append(conn, facts)` scrive in `events` e aggiorna `decisions` e `tiles` nella stessa transazione, usando `projection.apply`. `load(board_id, until=None)`.

##### 24. `backend/helmuth/jobs/queue.py`, `worker.py` (Create)
*   **Type / Scope**: Job in background.
*   **Proposed Changes**:
    *   `enqueue(type, payload)`. Il worker prende i job con `SELECT … FOR UPDATE SKIP LOCKED` ogni secondo, aggiorna `progress` e scrive `error` in caso di fallimento.
    *   Un solo job `replay` alla volta per board: un secondo «Aggiorna» restituisce il job già in corso.
    *   I token OAuth servono durante il job, quindi viaggiano nel payload in memoria e non nella tabella. Se il processo riparte, il job fallisce con «premi di nuovo Aggiorna».

##### 25. `backend/helmuth/jobs/build_baseline.py` (Create)
*   **Type / Scope**: Pipeline A.
*   **Proposed Changes**: Scarica i documenti, poi chunking → router → estrazione → verifica della citazione → assegnazione della tile → deduplica. Salva le decisioni in bozza. Aggiorna `link_map` dal Teamwork Graph.

##### 26. `backend/helmuth/jobs/replay.py` (Create)
*   **Type / Scope**: Pipeline B.
*   **Proposed Changes**:
    *   Fase 1: download di Jira e Confluence dal cursore in `raw_events` (con `ON CONFLICT DO NOTHING`) e aggiornamento di `link_map`.
    *   Fase 2: elaborazione dei `raw_events` non elaborati di tutte le fonti, in ordine di `occurred_at`: scarto dei marcati dall'app → normalizzazione → raggruppamento → router → estrazione → retrieval → cascata → `transition_proposed`, oppure `decision_created` con `origin: emerged`. Le modifiche ai documenti di specifica producono `baseline_updated`.
    *   Calcolo di `first_contact` per le decisioni che ne sono prive.
    *   Avanzamento dei cursori e di `processed_at` a fine job.

##### 27. `backend/helmuth/jobs/bitbucket_pull.py` (Create)
*   **Type / Scope**: Ingresso Bitbucket.
*   **Proposed Changes**: Chiamato da `/bitbucket/pull` con il token di sistema Bitbucket. Per ogni repository collegato a una board scarica PR (stato, descrizione, commenti, date), commit con messaggi e date, e diff limitato ai file di dipendenze e configurazione (`package.json`, `pyproject.toml`, `requirements*.txt`, `pom.xml`, `build.gradle*`, `go.mod`, `Dockerfile`, `docker-compose*.yml`, `*.tf`, `.env.example`). Scrive solo in `raw_events` e non elabora.

##### 28. `backend/helmuth/ingest/atlassian.py`, `jira.py`, `confluence.py`, `bitbucket.py`, `twg.py` (Create)
*   **Type / Scope**: Client delle API.
*   **Proposed Changes**:
    *   `atlassian.py`: client `httpx` con token e URL base, retry con backoff sui 429, paginazione.
    *   `jira.py`: ricerca issue del progetto aggiornate dopo il cursore, commenti, changelog, creazione di issue e commenti.
    *   `confluence.py`: versioni delle pagine e diff dei paragrafi tra versioni, lettura e aggiornamento di una pagina con il marcatore.
    *   `bitbucket.py`: PR, commenti, commit, diff dei file.
    *   `twg.py`: unico modulo per il Teamwork Graph. Traversata repository → PR → issue → pagine, archi issue → PR e issue → commit, persone collegate. Restituisce archi per `link_map`, con una funzione per ogni query curata o persistita (Q5).

##### 29. `backend/helmuth/ingest/normalize.py`, `grouping.py`, `markers.py` (Create)
*   **Type / Scope**: Preparazione degli eventi.
*   **Proposed Changes**:
    *   `normalize(raw) → NormalizedEvent`: testo breve in inglese, al massimo 1.200 caratteri, con metadati (fonte, autore, data, stato della issue, PR mergiata, link) e titolo della issue più commento precedente come contesto.
    *   `group(events, link_map) → list[Change]`: unisce gli eventi collegati in una finestra di 14 giorni.
    *   `markers.py`: il marcatore `helmuth:generated` è una proprietà della pagina e della issue, e una riga invisibile nel commento. Contiene la funzione di riconoscimento.

##### 30. `backend/helmuth/pipeline/chunking.py`, `router.py`, `extraction.py`, `quote_check.py`, `tile_assign.py`, `dedupe.py` (Create)
*   **Type / Scope**: Stadi della pipeline.
*   **Proposed Changes**:
    *   **chunking:** taglio sui titoli Markdown o Confluence, con percorso della sezione e versione.
    *   **router:** Jev, domanda sì o no, scarto sotto `ROUTER_THRESHOLD`.
    *   **extraction:** giudice con schema JSON della decisione.
    *   **quote_check:** la citazione deve comparire nel chunk dopo la normalizzazione degli spazi e delle virgolette.
    *   **tile_assign:** coseno tra la decisione e il testo della tile (titolo, descrizione, fonti). Sopra soglia è un'assegnazione diretta; nella fascia incerta decide il giudice; sotto soglia va in `other`.
    *   **dedupe:** coppie sopra `DEDUPE_THRESHOLD` confermate dal giudice, con unione delle citazioni.

##### 31. `backend/helmuth/pipeline/retrieval.py`, `cascade.py`, `commitment.py`, `first_contact.py` (Create)
*   **Type / Scope**: Classificazione.
*   **Proposed Changes**:
    *   **retrieval:** BM25 (`rank_bm25`, indice costruito per board in memoria e invalidato a ogni nuova decisione) più coseno con pgvector, fusi con Reciprocal Rank Fusion. Poi il reranker sui primi 20, con le feature del grafo (entità in comune, distanza in `link_map`) sommate con pesi da configurazione, e `RETRIEVAL_TOP_K` candidati.
    *   **cascade:** NLI (Jev a 3 etichette) → dettaglio o alternativa (Jev sì o no) → impegno (regola) → escalation al giudice sotto `ESCALATION_THRESHOLD`. Restituisce relazione, confidenza e motivazione. Se nessun candidato supera `NEW_DECISION_THRESHOLD` si crea una decisione nuova.
    *   **commitment:** issue Done o Won't Do, PR mergiata, pagina pubblicata = impegnato; commento o PR aperta = proposta.
    *   **first_contact:** data minima tra le PR e i commit collegati alle issue della decisione in `link_map`, con le date da `raw_events` Bitbucket.

##### 32. `backend/helmuth/models/llm.py`, `jev.py`, `judge.py`, `embeddings.py`, `rerank.py`, `prompts.py` (Create)
*   **Type / Scope**: Livello modelli.
*   **Proposed Changes**:
    *   `llm.py`: crea un client `openai` per livello con `base_url` e chiave. Per OpenRouter aggiunge `provider.require_parameters = true`.
    *   `jev.ask_binary(prompt) → (label, p)` e `jev.ask_choice(prompt, labels) → (label, p)`: `max_tokens = 1`, `temperature = 0`, `logprobs = true`, `top_logprobs = 5`, normalizzazione sulle etichette ammesse. Solleva `NoLogprobsError` se mancano.
    *   `judge.call(schema, prompt)`: output JSON con schema, validato con pydantic, un nuovo tentativo in caso di errore.
    *   `embeddings.embed(texts)` in batch da 64.
    *   `rerank.rerank(query, docs)` con implementazioni Cohere e Jina scelte da `RERANK_PROVIDER`.
    *   `prompts.py`: i prompt in inglese di router, estrazione, NLI, dettaglio, alternativa, assegnazione della tile, deduplica, escalation.

##### 33. `backend/helmuth/services/drift.py` (Create)
*   **Type / Scope**: Funzioni condivise da Rovo, MCP e API.
*   **Proposed Changes**:
    *   `get_drift_summary(board, since)`, `get_decision_history(board, decision_id)`, `list_pending_transitions(board)`.
    *   `check_against_spec(board, text)`: retrieval più cascata, senza scrivere fatti.
    *   `confirm_transition(board, transition_id, outcome, correction, actor)`, che salva anche l'esempio etichettato.
    *   `create_realignment_ticket(board, decision_id, origin)`: crea l'anteprima. La esegue solo se l'origine ha un token di sistema e c'è una conferma (D7).

##### 34. `backend/helmuth/services/realign.py` (Create)
*   **Type / Scope**: Riallineamento.
*   **Proposed Changes**:
    *   `preview(kind, decision_id)` con tre tipi:
        *   `update_spec`: nuovo paragrafo generato dal giudice, con il diff;
        *   `open_ticket`: titolo, descrizione e assegnatario dalle persone in `link_map`;
        *   `accept`: motivo richiesto.
    *   `execute(preview_id, token)`: scrive con il marcatore e registra `realignment_executed`.
    *   Una `transition_reviewed` corretta dopo un'esecuzione scrive `realignment_stale`.

##### 35. `backend/helmuth/api/` — `board.py`, `setup.py`, `baseline.py`, `jobs.py`, `transitions.py`, `realign.py`, `mcp_tokens.py`, `rovo.py`, `bitbucket.py`, `health.py` (Create)
*   **Type / Scope**: Router FastAPI.
*   **Proposed Changes**: Un router per gruppo della tabella API. Ognuno valida l'input con pydantic, ricava il contesto da `require_context` (tranne `health`) e delega ai servizi.

##### 35b. `backend/helmuth/services/issue_check.py`, `backend/helmuth/api/issue_check.py` (Create)
*   **Type / Scope**: Pannello della issue (D13).
*   **Proposed Changes**: Legge titolo, descrizione e `updated` della issue con il token di sistema. Cerca in `issue_checks` l'esito per `(tenant, issue_key, updated)` e, se manca, chiama `check_against_spec` e lo salva. Restituisce decisione contraddetta, citazione, sezione e confidenza, oppure `consistent`.

##### 35c. `backend/helmuth/jobs/bitbucket_token_pull.py`, `backend/helmuth/crypto.py` (Create, solo nel ripiego D15)
*   **Type / Scope**: Ripiego Bitbucket.
*   **Proposed Changes**: `crypto.py` cifra e decifra con Fernet usando la chiave `TOKEN_ENCRYPTION_KEY`. `bitbucket_token_pull.py` riusa la logica di `bitbucket_pull.py` con il token salvato, avviato ogni ora da un cron asyncio nel worker. Si scrive solo se la verifica di fine giorno 1 su Q6 fallisce.

##### 36. `backend/helmuth/mcp/server.py` (Create)
*   **Type / Scope**: Server MCP.
*   **Proposed Changes**: Server MCP con le sei funzioni di `services/drift.py`, descrizioni in inglese, streamable HTTP montato su `/mcp`. Il middleware risolve la board dal token MCP.

##### 37. `backend/openapi.json` (Create, generato)
*   **Type / Scope**: Contratto API.
*   **Proposed Changes**: Esportato con `uv run python -m helmuth.export_openapi` (file `backend/helmuth/export_openapi.py`). Il frontend ne ricava i tipi.

##### 38. `backend/tests/` (Create)
*   **Type / Scope**: Test.
*   **Proposed Changes**:
    *   Unità: `domain/` (proiezione sui casi di `fixtures/projection_cases.json`, slot, aggregazione), `quote_check`, `commitment`, `normalize`, `grouping`, `markers`, normalizzazione dei logprobs in `jev` con risposte finte, verifica FIT con chiavi di test.
    *   Integrazione con Postgres in Docker (fixture `pytest` che applica le migrazioni): `eventstore.append` e proiezione nella stessa transazione, idempotenza di `raw_events`, un solo `replay` per board, isolamento per tenant, flusso preview → execute.
    *   I modelli si sostituiscono con risposte registrate.

##### 39. `fixtures/projection_cases.json` (Create)
*   **Type / Scope**: Casi condivisi.
*   **Proposed Changes**: Sequenze di fatti con lo stato atteso, usate sia dai test Python sia da quelli TypeScript.

#### Progetto demo e valutazione

##### 40. `demo/scenario.yaml` (Create)
*   **Type / Scope**: Verità nota.
*   **Proposed Changes**:
    *   Spec (pagina Confluence e README) con 25–35 decisioni annotate (testo, tile attesa, citazione).
    *   30–40 issue con commenti e cambi di stato, e 10–15 PR, tutti con date distribuite su 8 settimane.
    *   10–15 drift piantati, con l'etichetta attesa (contestazione, sostituzione, abbandono, decisione nuova, cambio di tile) e gli eventi che li provano.
    *   Il 30% degli eventi è rumore senza decisioni.

##### 41. `demo/seed.py` (Create)
*   **Type / Scope**: Script del progetto demo.
*   **Proposed Changes**: Legge `scenario.yaml` e crea sul sito e sul workspace del giudice la pagina di spec, le issue con commenti e transizioni, il repository con README e i branch e le PR, con i collegamenti issue ↔ PR tramite chiave nel titolo. Credenziali: token API Atlassian ed email del giudice, token di accesso al repository Bitbucket, passati come variabili d'ambiente. Le date reali non si possono retrodatare, quindi lo script registra nell'evento e nel testo la data simulata, e il normalizzatore usa la data simulata quando è presente (`demo_date:` nel testo).

##### 42. `eval/run_eval.py`, `eval/metrics.py`, `eval/tune.py` (Create)
*   **Type / Scope**: Valutazione.
*   **Proposed Changes**:
    *   `run_eval.py` esegue pipeline A e B sul progetto demo con `scenario.yaml` come verità e calcola le metriche per stadio (vedi «Valutazione»): recall del router, precision e recall dell'estrazione, recall@K, matrice di confusione sulle 6 relazioni, drift end-to-end. Misura anche costo e latenza per evento, in due modalità: `--mode cascade` e `--mode judge-only`.
    *   `tune.py` sceglie le soglie con la predizione selettiva.
    *   I risultati vanno in `eval/results/`, escluso da git.

#### Documentazione

##### 43. `docs/tickets/helmuth.md` (Create, da `to-tickets`)
*   **Type / Scope**: Ticket e stato dell'implementazione.
*   **Proposed Changes**: Scritto da `to-tickets` a partire da questo documento, aggiornato da `implement`.

### Ordine di costruzione

1. Giorno 1 (10 dicembre): app Forge minima su sito e workspace, FIT verificato dal backend, query del Teamwork Graph, `scheduledTrigger` Bitbucket che raggiunge il remote. A fine giornata si decide se applicare i ripieghi D14 e D15.
2. `scenario.yaml` e `seed.py`.
3. Schema, event store, proiezione, worker.
4. Pipeline A e revisione della baseline in una UI minima.
5. Pull Bitbucket e replay.
6. Cascata, poi valutazione e taratura. Il 16 dicembre c'è il controllo di D11.
7. Board statica, poi pannello e riallineamento, poi timeline e animazioni.
8. Rovo, poi MCP, poi pannello della issue.
9. Deploy di produzione e prova su un sito pulito.
10. Video.

### Verification Plan

*   **Build**: `cd forge-app/static/board && npm run build`; `cd backend && docker build .`; `forge lint`.
*   **Unit Tests**: `cd backend && uv run pytest tests/unit`; `cd forge-app/static/board && npm test`.
*   **Integration**: `cd backend && uv run pytest tests/integration` (richiede Docker).
*   **Static Analysis**: `uv run ruff check . && uv run mypy helmuth`; `npm run lint`.
*   **Test Coverage Requirement**: 80% delle righe su `backend/helmuth/domain`, `pipeline/commitment.py`, `pipeline/quote_check.py`, `ingest/normalize.py`, `ingest/grouping.py`, `eventstore.py`.
*   **Valutazione**: `uv run python eval/run_eval.py --mode cascade` e `--mode judge-only`. Soglie di accettazione da G2 e G3: estrazione con recall ≥ 0,8 e precision ≥ 0,7, drift con recall ≥ 0,7 e al massimo 3 falsi drift.
*   **E2E manuale**: su un sito pulito si eseguono installazione, `seed.py`, CUJ 1–9 in ordine, una issue creata a mano seguita da «Aggiorna», e una chiamata MCP da Claude Code con il token.

--------------------------------------------------------------------------------

*Drafted with EGM*
