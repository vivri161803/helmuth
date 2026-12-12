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

L'app Forge è sottile: interfaccia (Custom UI in React) e resolver. Il lavoro sui modelli (estrazione, retrieval, classificazione) e l'event store stanno su un backend nostro, raggiunto tramite Forge Remote.

Tagline: «No spec survives first contact with the code.» Il nome viene da Helmuth von Moltke il Vecchio: il piano non si butta, si adatta, ed è il passo Riallinea.

## The Problem

Le decisioni prese all'inizio di un progetto (tecnologie, API, modello dati, perimetro) cambiano durante l'implementazione. La spec invece resta com'era. I cambiamenti restano sparsi in commenti Jira, descrizioni di PR e pagine Confluence riscritte a metà, e spesso nessuno li riporta nella spec.

Chi arriva dopo (un nuovo membro del team, un revisore, il tech lead che riapre la spec dopo tre mesi) legge un documento che non descrive più il sistema. Non sa quali parti sono ancora vere, e per quelle cambiate non sa quando, dove e perché sono cambiate. Ricostruirlo vuol dire leggere a mano issue, PR e cronologia delle pagine.

Gli strumenti che conosciamo trattano la spec come un documento intero (versioni, diff di pagina) oppure tracciano il lavoro (issue, PR) senza legarlo alle singole affermazioni della spec. Manca il legame tra **la singola decisione** e **le prove del lavoro che la confermano o la smentiscono**.

Helmuth crea quel legame: ogni decisione ha una citazione nella spec, uno stato, e una cronologia di transizioni sostenute da prove che rimandano agli eventi originali. Un modello propone ogni transizione e una persona la conferma o la corregge.

## Goals

Gli obiettivi valgono per la consegna del 22 dicembre. Ognuno si verifica sull'installazione di produzione con il progetto demo.

*   **G1 — App installabile dai giudici Codegeist.** Un link di installazione funziona su un sito Atlassian pulito. Seguendo le istruzioni scritte, il giudice Codegeist preme «Carica progetto demo» e ottiene la board popolata entro 15 minuti, senza toccare il backend e senza credenziali (D17).
*   **G2 — Baseline dalla spec.** Dai documenti di specifica del progetto demo (pagine Confluence e README), la pipeline A estrae le decisioni con citazione verificata. L'utente le rivede sulla board in bozza (accetta, scarta, sposta) e fissa la baseline. Obiettivo misurato: recall ≥ 0,8 e precision ≥ 0,7 sulle decisioni annotate della parte di misura del dataset (vedi Valutazione).
*   **G3 — Drift sulle tre fonti.** Gli eventi di Jira, Confluence e Bitbucket del progetto demo passano dalla pipeline B e producono transizioni sulla board. Obiettivo misurato: recall ≥ 0,7 dei drift piantati nella parte di misura del dataset, con al massimo 3 falsi drift su tutto il progetto demo. La parte di misura contiene pochi drift (D22): il report riporta i conteggi accanto alle percentuali. Se la verifica di D15 fallisce, la parte Bitbucket si riduce come dice D15.
*   **G4 — Transizioni provvisorie con conferma umana.** Ogni transizione proposta dal modello compare sulla board come «da confermare» al termine dell'aggiornamento che l'ha prodotta. L'utente la conferma o la corregge dal pannello della pedina, e le correzioni si salvano come esempi etichettati.
*   **G5 — Board leggibile e rigiocabile.** Su un solo schermo si vede lo stato di tutte le decisioni del progetto demo. Lo slider rigioca la cronologia dalla baseline a oggi, e il pannello della pedina mostra spec, testo attuale e prove linkate.
*   **G6 — Riallineamento con anteprima.** Da una transizione confermata l'utente sceglie tra tre azioni: aggiorna la pagina di spec, apre un ticket Jira, oppure accetta e registra il motivo. Ogni scrittura mostra prima l'anteprima e si esegue solo dopo una conferma esplicita.
*   **G7 — Prevenzione via Rovo e nella issue.** Un agente Rovo «Helmuth» risponde a domande sul drift e chiama `check_against_spec`. Dato un testo («passiamo a MongoDB»), l'action dice quale decisione della spec contraddice e con quale citazione. Lo stesso controllo compare nel pannello Helmuth all'apertura di ogni issue del progetto della board (D13, D18).
*   **G8 — Teamwork Graph nel percorso critico.** Sul nostro sito di sviluppo, con un repository vero, il perimetro della board (repository → PR → issue → pagine) e il raggruppamento degli eventi si ricavano dal Teamwork Graph, e il video lo mostra. Sul progetto demo dei giudici la mappa dei collegamenti viene dagli identificativi nei dati (D17).
*   **G9 — Video demo.** Video pubblico in inglese sotto i 5 minuti, che mostra il ciclo Rileva → Spiega → Riallinea sul progetto demo e la prevenzione via Rovo.

## Non-Goals

*   **Più repository per board, o board tra repository.** Una board vale per un solo repository Bitbucket.
*   **Più board per sito.** Nella prima versione c'è una board per installazione, cioè per sito; Rovo, MCP e il pannello della issue lavorano su quella.
*   **Altre fonti oltre Jira, Confluence e Bitbucket.** Niente GitHub, GitLab, Slack o JSM.
*   **Modifica delle tile.** Una tile si crea o si cancella, non si modifica.
*   **Spec in lingue diverse dall'inglese.** Il progetto demo e la valutazione sono in inglese. L'italiano e le altre lingue non sono misurati.
*   **Analisi del codice sorgente.** Helmuth legge titoli e descrizioni di PR, messaggi di commit e il riassunto del diff di dipendenze e configurazione. Non legge né interpreta il codice applicativo.
*   **Scrittura automatica sulla spec.** Nessuna azione di riallineamento parte senza anteprima e conferma.
*   **Stato «Runs on Atlassian».** Il backend è esterno per scelta: il regolamento Codegeist non lo richiede.
*   **Forge LLM.** LLM e classificatori girano sul backend nostro, con crediti nostri.
*   **RAPTOR o riassunti gerarchici delle decisioni.** Fondono più decisioni e perdono l'atomicità e la citazione.
*   **Ricostruzione della baseline dopo modifiche umane alla spec.** Dopo la baseline le modifiche umane ai documenti di specifica non generano drift e non cambiano la baseline; rifarla è un'azione manuale, fuori dalla prima versione.
*   **Aggiornamento automatico.** «Aggiorna» resta manuale; la board mostra quando è stato fatto l'ultimo.
*   **Dopo la consegna, se avanza tempo:** skill Rovo «drift-review», decisioni pubblicate nel Teamwork Graph tramite connector, tema scuro, pubblicazione sul Marketplace (per il bonus basta l'invio in revisione).

## Open Questions

*   **Q12 — Scadenza delle richieste sincrone (deviazione D3 di `docs/tickets/helmuth.md`).** Al giorno 1 una risposta del backend dopo 20 secondi non arriva alla pagina, mentre una dopo 10 secondi sì. La scadenza di 20 secondi di DI43 va quindi abbassata; proposta: 12 secondi complessivi e un timeout lato pagina. Da decidere prima di T13, T15, T17 e T18.
*   **Q11 — Nome (chiusa).** `forge register` del 9 dicembre ha registrato l'app «Helmuth» nel Developer Space `codegeist_hackathon`: il nome è libero. Resta il controllo alla creazione del listing.

## Decisioni

Le sigle Q2, Q5, Q6, Q8 e Q9 citate sotto sono domande aperte del v0, chiuse da queste decisioni: Q2 taglio di scope (D11), Q5 accesso al Teamwork Graph (D14), Q6 accesso a Bitbucket (D6, D15), Q8 prevenzione fuori dalla chat (D13), Q9 correzione dopo un riallineamento (D12). D16–D26 vengono dalla review del 9 dicembre.

| ID | Decisione | Motivo |
| :- | :-------- | :----- |
| D1 | Gli eventi di tutte e tre le fonti entrano solo con il replay dalle API, senza trigger Forge sugli eventi delle fonti (l'unico modulo di ciclo di vita è `preUninstall`, per cancellare i dati). Il replay parte alla conferma della baseline e ogni volta che un utente preme «Aggiorna». | È deterministico, la valutazione coincide con la demo, ed evita Q6 sul percorso live e il lavoro senza utente collegato. |
| D2 | Backend in Python (FastAPI) in container, con Postgres e pgvector. | Ecosistema per valutazione e taratura, processo lungo che regge un replay intero senza code esterne. |
| D3 | Il giudice (e Jev, se la cascata viene aggiunta: D16) sono LLM chiamati con un client compatibile OpenAI (OpenRouter o altro provider). `base_url` e `model` si configurano per livello. | Un solo client, si cambia fornitore senza toccare il codice. |
| D4 | *(Rinviata da D16: vale solo se la cascata Jev viene aggiunta.)* La confidenza di Jev viene dai `logprobs` di una risposta a un solo token. Il routing va solo ai provider che li restituiscono. | È una probabilità continua, tarabile con la predizione selettiva. |
| D5 | Embedding da un endpoint compatibile OpenAI. *(Rinviato da D16:)* reranker da un'API dedicata (predefinito Cohere Rerank, Jina come alternativa configurabile), solo se la valutazione mostra che serve. | Container leggero, nessun modello locale da caricare. |
| D6 | La board vive in una pagina di progetto Jira (`jira:projectPage`), e l'app si installa solo sul sito. Il repository si collega alla board in configurazione: l'utente incolla l'URL del repository e un token di accesso al repository in sola lettura. Il backend salva il token cifrato e con quello legge PR, commenti, commit, diff delle dipendenze e file di specifica (README, `docs/**`) dentro lo stesso replay di Jira e Confluence. | Un token Forge arriva solo dall'installazione da cui parte la chiamata: da Jira non si legge Bitbucket. Il token del repository dimostra che chi configura la board ha accesso al repository, evita una seconda installazione da abbinare al sito, e porta Bitbucket nello stesso «Aggiorna», senza il ritardo di un trigger orario. |
| D7 | Server MCP con token per board (mostrato una volta, salvato come hash). Rovo e MCP espongono le stesse quattro funzioni, tutte in sola lettura: `get_drift_summary`, `get_decision_history`, `check_against_spec`, `list_pending_transitions`. Conferme e riallineamenti si fanno solo dalla board. | Un agente non può confermare transizioni al posto di una persona (G4) né sporcare gli esempi etichettati, e nessuna scrittura su Atlassian parte senza conferma. Il bonus Rovo e MCP non richiede funzioni che scrivono. |
| D8 | Notifica delle transizioni provvisorie solo nella board (contatore, filtro) e via `list_pending_transitions`. | Nessuna scrittura esterna. Limite: le transizioni nascono solo quando qualcuno preme «Aggiorna». |
| D9 | Un passo della timeline è un fatto dell'event store. Le barre sotto lo slider raggruppano per giorno. | Il replay coincide con l'event store; il progetto demo ha 50–100 fatti. |
| D10 | Container su Fly.io, Postgres con pgvector su Neon, nella stessa regione. In produzione la macchina si sospende quando non riceve richieste e si risveglia alla prima (`auto_stop_machines = "suspend"`, `min_machines_running = 0`; deviazione D22); il worker non interroga il database più di una volta ogni 5 minuti quando è fermo, così anche Neon può andare in pausa. L'ambiente di sviluppo si spegne quando non serve (deviazione D1). | I giudici Codegeist arrivano a qualsiasi ora: la ripresa da sospensione dura pochi secondi, e la spesa resta nel piano gratuito di Neon e sotto i pochi dollari al mese di Fly. |
| D11 | Taglio di scope (Q2): controllo il 16 dicembre. Se la pipeline B in replay non produce transizioni sul progetto demo, si taglia nell'ordine: pannello della issue → server MCP → creazione e cancellazione delle tile (restano le 7 fisse). | Protegge board, timeline, pannello della pedina e pipeline completa, che reggono la demo. |
| D12 | Correzione dopo un riallineamento (Q9): nessun annullamento automatico. Si scrive `realignment_stale` e il pannello della pedina mostra l'azione eseguita su un verdetto poi corretto, con il link da sistemare a mano. | Nessuna scrittura automatica; poco codice. |
| D13 | Prevenzione fuori dalla chat (Q8): modulo `jira:issuePanel` che chiama `check_against_spec` su titolo e descrizione all'apertura della issue, con cache per versione della issue. | Nessuna dipendenza non verificata dall'automazione, nessuna configurazione per il giudice. |
| D14 | Teamwork Graph (Q5): limite di tempo a fine giorno 1 (10 dicembre). Se la traversata repository → PR → issue → pagine non funziona, `link_map` si costruisce dagli identificativi nei payload (chiavi delle issue in titolo e branch delle PR e nei commit) e dai link remoti Jira → Confluence. I documenti di spec si indicano a mano e G8 cade. | Il calendario è il rischio principale. |
| D15 | Bitbucket (Q6): verifica a fine giorno 1 che un token di accesso al repository in sola lettura legga PR, commenti, commit, diff e file. Se non li legge tutti, G3 si riduce alle fonti Jira e Confluence più i messaggi dei commit disponibili. | Tiene le tre fonti, commit, diff e date del primo contatto. |
| D16 | Classificazione con il solo giudice nella prima versione. Il retrieval prende i candidati più simili per embedding (top-K), e il giudice decide la relazione con ciascuno in una sola chiamata. Niente router separato, BM25, reranker o logprobs. La cascata Jev (D4) e il reranker (D5) si aggiungono solo se la valutazione mostra recall@K basso o costo e latenza sopra l'obiettivo. | Con circa 30 decisioni il solo giudice sta probabilmente nei 2 USD e nei 10 minuti del replay. Toglie un fornitore (Cohere), il vincolo dei provider con logprobs e diverse soglie da tarare. |
| D17 | Progetto demo caricato dall'app. In configurazione il pulsante «Carica progetto demo» crea, con il token di sistema dell'app, la pagina di spec nello spazio Confluence scelto e le issue con commenti e stati nel progetto Jira della board. Lo storico Bitbucket (PR, commenti, commit, diff) e il README entrano come dati preparati, con le date simulate. Le date simulate sono relative al giorno del caricamento: tutte si spostano dello stesso numero di giorni interi, così l'ultima cade 3 giorni prima del caricamento e domande come «what changed since October?» o «what changed in the last two months?» trovano i cambiamenti (deviazione D16). Le date simulate di issue, commenti e pagina stanno in una proprietà dell'entità, non nel testo. Date: i cursori di download usano sempre le date reali delle API; `occurred_at`, l'ordine di elaborazione e il tempo zero usano la data simulata quando c'è, altrimenti quella reale. La mappa dei collegamenti del progetto demo viene dalle chiavi delle issue nei titoli delle PR preparate e dai link della pagina, e il primo contatto la usa. Il caricamento si può fare una volta al giorno per installazione, e solo quando non c'è una board: per ricaricarlo si cancella prima la board dall'app. La pipeline gira davvero su questi dati, e una issue creata dopo a mano si elabora con «Aggiorna». Lo script `seed.py` resta per noi, per popolare il sito di sviluppo con un repository vero (video e G8). | Il giudice non lancia script e non crea credenziali (G1). Le date simulate non sporcano il testo che arriva ai modelli. |
| D18 | Tetto di spesa: contatore giornaliero dei costi dei modelli per installazione (0,50 USD) e tetto globale (2 USD; deviazione D22, spesa misurata circa 0,11 USD per caricamento completo di una board demo). Oltre il tetto i job si fermano con un messaggio nella board. Una mail all'autore parte quando la spesa globale del giorno supera la metà del tetto, così si può alzare a mano. Il pannello della issue lavora solo nel progetto della board. Stima, da misurare: un caricamento del progetto demo con baseline e primo replay fa circa 150 chiamate al giudice da circa 2.000 token ciascuna, circa 0,3 milioni di token, meno di 1 USD con un modello di fascia media; con il costo misurato il tetto globale regge circa 18 caricamenti al giorno. | Il link di installazione è pubblico e ogni installazione consuma i nostri crediti. Un tetto globale senza margine farebbe fermare i giudici se qualcuno consumasse il budget. |
| D19 | Regole di dominio. Una decisione sostituita resta la stessa pedina con il testo nuovo; se la sostituzione la porta in un'altra tile, lo slot d'origine mostra una rovina grigia. Una decisione abbandonata diventa essa stessa una rovina. Gli spostamenti manuali non lasciano rovine. La cronologia viene dai fatti. Cancellando una tile le pedine vanno alle tile rimaste o in «Altro», senza creare tile. «Accetta» rende la versione del lavoro quella di riferimento: una sostituita o nuova torna confermata con il testo nuovo, un'abbandonata resta rovina ma esce dal drift; la spec non si tocca. | Una sola versione di queste regole per tutto il documento. |
| D20 | Tempo zero della baseline: la data della versione più recente tra i documenti di specifica usati. Il primo replay elabora gli eventi da quella data in poi; quelli precedenti si scartano. | La timeline parte dalla spec che la baseline descrive. |
| D21 | Modifiche alla spec dopo la baseline: quelle scritte da Helmuth con «aggiorna la spec» aggiornano subito il testo della decisione (`baseline_updated`); quelle umane si escludono dalla pipeline B e non cambiano la baseline. | Nessuna modifica della baseline senza conferma umana, e nessun ciclo sulle scritture dell'app. |
| D22 | Valutazione con parte di misura separata: lo scenario si divide in due terzi per tarare le soglie e un terzo per misurare. G2, G3 e il numero del video vengono dalla parte di misura. | Le soglie tarate sugli stessi dati su cui si misura danno numeri ottimisti. Con pochi drift la stima resta rumorosa, e il report lo dice. |
| D23 | Permessi. Le letture del replay usano il token di sistema, quindi la board, le prove, le action Rovo, MCP e il pannello della issue mostrano il contenuto del perimetro a chiunque veda la pagina di progetto Jira. Le scritture di riallineamento (`execute`) usano il token dell'utente, così Confluence e Jira applicano i permessi di chi conferma. I token MCP si creano solo con il permesso di amministrazione del progetto. | Filtrare ogni prova per i permessi di chi guarda costa una chiamata per prova; il limite si dichiara nella pagina dell'app e nei Rischi. Le scritture con il token dell'utente impediscono di modificare pagine che l'utente non può modificare. |
| D24 | Una decisione nuova (`emerged`) nasce solo da un cambiamento impegnato (regola dell'impegno) e solo se il giudice, con una seconda domanda, conferma che è una decisione di progetto non coperta dai candidati. Altrimenti il cambiamento si scarta. | L'estrazione ha precision 0,7 (G2): senza questo filtro ogni estrazione sbagliata senza candidato diventerebbe un falso drift, oltre il limite di G3. |
| D25 | Accesso a Confluence: il manifest contiene anche un modulo Confluence (`confluence:spacePage` «Helmuth», con il link alla board), così l'installazione copre Jira e Confluence. Verifica a fine giorno 1 che il token di sistema legga e scriva pagine. Se non funziona, la spec del progetto demo entra come documento preparato (come il README) e «aggiorna la spec» non è disponibile. | D6 vale anche per Confluence: un token arriva dall'installazione del prodotto. Il caricamento del progetto demo, sul percorso di G1, scrive su Confluence. |
| D26 | Esercizio durante il giudizio: deploy di produzione bloccati dal 22 dicembre alla fine del giudizio, tranne correzioni di guasti; riavvio automatico della macchina sul controllo di salute di Fly; controllo esterno ogni 120 minuti su `GET /health/budget` con mail all'autore (deviazione D25, così macchina e database possono sospendersi); backup con il ripristino a un istante di Neon, nella finestra del piano gratuito. | Un solo processo e un solo database: servono ripristino e allarmi, non ridondanza. |
| D27 | Board componibile (decisione dell'utente del 2026-12-11). Riferimento visivo: i tre design in `docs/designs/` (`Board personalizzabile a tile-html.zip`, `Pannello della pedina-html.zip`, `Editor della tile-html.zip`), che sostituiscono `helmuth-prototipo.html`; i testi si traducono in inglese. La board non ha bordi. Ogni esagono tiene al massimo 5 pedine: una tile con più decisioni si allarga di un esagono alla volta e, se intorno non c'è spazio, spinge le tile vicine verso l'esterno. La disposizione si ricalcola nel frontend dal punto d'origine di ogni tile (`q`, `r`) e dagli slot delle pedine; il backend salva solo il punto d'origine. Le tile si spostano trascinandole in modalità modifica (fatto `tile_moved`, anche come scambio fra due tile), solo guardando la board di oggi. Il contenuto di una tile non cambia dopo la creazione. «Correggi il collegamento» del primo contatto è rinviato. | È il design definitivo scelto dall'utente; calcolare la crescita nel frontend evita un fatto per ogni spinta e tiene la timeline leggibile. |
| D28 | Fonti della tile con ricerca (decisione dell'utente del 2026-12-11). Nell'editor della tile ogni gruppo di fonti suggerite (pagine Confluence; epiche, componenti e label Jira; percorsi del repository) ha un campo che cerca mentre si scrive, con un menù di al massimo 10 risultati, un tasto «Browse» che mostra l'elenco senza scrivere, e il riconoscimento dei link incollati (pagina Confluence, issue o epica Jira, file o cartella del repository della board). Il backend espone `GET /api/sources/search` (token di sistema per Jira e Confluence, token del repository per Bitbucket). Il formato salvato in `sources` non cambia e l'inserimento a mano resta possibile. | Scrivere a mano riferimenti esatti è lento e facile da sbagliare; incollare un link è il gesto naturale. |

## Critical User Journeys (CUJs)

### CUJ 1: Creare la board e fissare la baseline

*   **Given**: L'app è installata sul sito Atlassian. Il repository Bitbucket ha una spec su Confluence e un README, e l'utente ha un token di accesso al repository in sola lettura. Non esiste ancora una board sul sito.
*   **When**: L'utente apre Helmuth, collega il repository incollando URL e token, e tiene, cancella o aggiunge tile partendo dalle 7 proposte. Indica i documenti di specifica (l'app propone le pagine collegate dal Teamwork Graph) e avvia l'estrazione.
*   **Then**: In pochi minuti (restando nei 15 minuti complessivi di G1) la board in bozza mostra le decisioni estratte, ognuna con la sua citazione e nella tile assegnata, oppure in «Altro». L'utente accetta, scarta o sposta le pedine e conferma. Da quel momento la baseline è fissata, la mappa dei collegamenti è salvata e parte il primo replay dello storico.

### CUJ 2: Aggiornare la board con il lavoro recente

*   **Given**: La baseline è fissata. Dopo l'ultimo aggiornamento sono stati creati commenti Jira, PR o commit, o pagine Confluence nel perimetro sono cambiate.
*   **When**: L'utente apre la board e preme «Aggiorna».
*   **Then**: Il backend legge dalle API gli eventi successivi all'ultimo elaborato, li passa nell'imbuto e mostra le transizioni provvisorie sulle pedine interessate, con il segno «da confermare». Gli eventi che non contengono decisioni non producono nulla. Un evento già elaborato non viene elaborato due volte.

### CUJ 3: Confermare o correggere una transizione

*   **Given**: Sulla board ci sono transizioni provvisorie.
*   **When**: L'utente apre il pannello di una pedina provvisoria, legge le prove e il verdetto proposto, e sceglie «Conferma» oppure «Correggi» (cambiando stato, testo o tile).
*   **Then**: La transizione passa a `confirmed` o `corrected` e il segno «da confermare» sparisce. Una correzione si salva come esempio etichettato. Se nel frattempo un aggiornamento ha aggiunto prove alla transizione, la conferma viene rifiutata e il pannello mostra la versione nuova.

### CUJ 4: Riallineare spec e lavoro

*   **Given**: Una decisione ha una transizione confermata (sostituita, abbandonata o nuova).
*   **When**: L'utente sceglie una delle tre azioni dal pannello: aggiorna la spec, apri un ticket, oppure accetta e registra il motivo.
*   **Then**: Per una decisione che viene da un file del repository «aggiorna la spec» non c'è, perché il token è in sola lettura: restano ticket e accetta. L'app mostra l'anteprima della scrittura: il diff del paragrafo di spec, il testo del ticket con l'assegnatario, oppure il motivo da registrare. Solo dopo la conferma scrive su Confluence o Jira, con i permessi dell'utente (D23), e registra l'azione nella cronologia della pedina. Se la pagina è cambiata dopo l'anteprima, l'app chiede una nuova anteprima. L'aggiornamento della spec cambia il testo della decisione senza generare un drift (D21). «Accetta» non scrive nulla fuori dall'app: la versione del lavoro diventa quella di riferimento (D19).

### CUJ 5: Rivedere la storia con la timeline

*   **Given**: La board ha transizioni nel tempo.
*   **When**: L'utente trascina lo slider indietro oppure preme play.
*   **Then**: La board mostra lo stato a quel momento, comprese le tile poi cancellate. Si muovono solo le pedine che cambiano tra un passo e l'altro, e la board non si può modificare finché non si torna a oggi.

### CUJ 6: Prevenire il drift con Rovo

*   **Given**: La board ha una baseline. L'agente Rovo «Helmuth» è disponibile sul sito.
*   **When**: Un utente chiede a Rovo «we want to move to MongoDB, does it conflict with the spec?» oppure «what changed since October?».
*   **Then**: Rovo chiama `check_against_spec` o `get_drift_summary` e risponde citando la decisione contraddetta, la sezione della spec e lo stato attuale.

### CUJ 7: Installazione da parte di un giudice Codegeist

*   **Given**: Un sito Atlassian pulito del giudice Codegeist, con un progetto Jira e uno spazio Confluence.
*   **When**: Il giudice Codegeist installa l'app dal link, apre Helmuth nel progetto e preme «Carica progetto demo» (D17).
*   **Then**: L'app crea la pagina di spec e le issue con i commenti, carica lo storico Bitbucket preparato, crea la board con le 7 tile ed estrae la baseline. Il giudice Codegeist conferma la baseline e, dopo il primo replay, vede i drift senza configurare il backend né creare credenziali. Se crea una issue nuova e preme «Aggiorna», la vede elaborata.

### CUJ 8: Creare, cancellare o spostare una tile, o spostare una pedina

*   **Given**: La board di oggi ha tile con pedine e spazi liberi intorno.
*   **When**: L'utente crea una tile in uno spazio libero, cancella una tile, tiene premuta una tile e la trascina in un altro punto, oppure trascina una pedina in un'altra tile.
*   **Then**: Una tile nuova classifica solo da quel momento. Cancellando una tile, le sue pedine passano in «Altro» e il classificatore propone per ciascuna una delle tile rimaste, come transizione provvisoria; se nessuna è adatta resta in «Altro» (D19). Spostando una tile su uno spazio libero la tile prende quel punto d'origine; su un'altra tile le due si scambiano; le pedine restano nella loro tile (D27). Trascinando una pedina, lo spostamento vale subito e si salva come esempio etichettato.

### CUJ 9: Contraddizione segnalata nella issue

*   **Given**: La board ha una baseline con la decisione «PostgreSQL come database principale».
*   **When**: Qualcuno crea la issue «Migrate orders to MongoDB» e la apre.
*   **Then**: Il pannello Helmuth della issue (nel progetto della board, D18) mostra «Contradicts: *PostgreSQL as primary database*», con la sezione della spec e il link alla pedina. Se non c'è contraddizione il pannello dice che la issue è coerente con la spec. Riaprire la issue senza modifiche non richiama i modelli.

## Technical Plan (Architecture)

### Componenti

```text
 Atlassian (sito) e Bitbucket (token del repository)  Backend Helmuth (container Python)
 ┌──────────────────────────────────────┐              ┌──────────────────────────────────────────┐
 │ App Forge (TypeScript)               │  Forge       │ FastAPI                                  │
 │  • Custom UI board (React)           │  Remote      │  auth: verifica FIT, tenant da           │
 │  • endpoint → remote (niente logica) │ ───────────▶ │        installationId                    │
 │  • rovo:agent + action               │  FIT +       │  api/: board, tile, decisioni,           │
 │    (endpoint → remote)               │  token sist. │        transizioni, azioni, rovo         │
 └──────────────────────────────────────┘  + token     │  ingest/: client Jira, Confluence,       │
          ▲             ▲                  utente      │           Bitbucket (token), TWG         │
          │ scritture   │ letture API                  │  pipeline/: A (baseline), B (imbuto)     │
          │ (con antep.)│ (replay)                     │  models/: giudice, embedding (via API)   │
 ┌────────┴─────────────┴───────────────┐              │  demo/: caricamento del progetto demo    │
 │ Jira · Confluence · Bitbucket · TWG  │ ◀─────────── │  worker: job in Postgres, tetto di spesa │
 └──────────────────────────────────────┘              │  mcp/: server MCP sulle stesse funzioni  │
                                                       └──────────────┬───────────────────────────┘
                                                                      │
                          OpenRouter / provider compatibile OpenAI ◀──┤──▶ API embedding
                                                                      ▼
                                                       Postgres + pgvector
                                                       (event store, decisioni, mappa, job)
```

**App Forge.** Non contiene logica di dominio. La Custom UI chiama il backend con `invokeRemote` su un `endpoint` legato al `remote`. L'endpoint ha abilitati `appSystemToken` (letture e scritture sulle API come app) e `appUserToken` (Teamwork Graph, che gira solo come utente). Le action Rovo puntano allo stesso remote. L'app si installa solo sul sito, su Jira e Confluence (D25): Bitbucket si legge dal backend con il token del repository (D6). L'unico modulo di ciclo di vita è `preUninstall`, che avvisa il backend prima della disinstallazione perché cancelli i dati del sito (vedi Non-Functional Requirements). Un evento dopo la disinstallazione non esiste in Forge.

**Autenticazione e tenant.** Ogni chiamata porta il Forge Invocation Token (FIT) nell'header `authorization`. Il backend lo verifica con le chiavi JWKS di Forge (issuer `forge/invocation-token`, audience = app id). Dal payload ricava installazione, sito e URL base delle API. Il tenant è l'installazione: tutte le tabelle hanno `tenant_id` e ogni query lo filtra. I token OAuth arrivano negli header `x-forge-oauth-system` e `x-forge-oauth-user`, sono opachi e brevi, e il backend non li salva. L'unico segreto salvato è il token del repository Bitbucket, cifrato (D6). I token OAuth servono ai job in background solo per scaricare: restano in memoria per la durata del job, e se il processo riparte durante il download il job chiede di premere di nuovo «Aggiorna». Le letture usano il token di sistema, le scritture di riallineamento il token dell'utente (D23). Esiti del giorno 1: il FIT contiene `app.installation.id` (la chiave che la documentazione consiglia per i dati del remote), `context.siteUrl` e `context.cloudId`; un FIT della pagina Jira ha `app.apiBaseUrl` e un solo contesto, Jira; le API di Confluence si chiamano su `https://api.atlassian.com/ex/confluence/<cloudId>`, con lo stesso token di sistema.

**Backend.** Un solo processo FastAPI con un worker in background nello stesso container. I job lunghi (estrazione della baseline, replay) si registrano in una tabella `jobs` e il worker li prende con `SELECT … FOR UPDATE SKIP LOCKED`. La UI interroga lo stato del job finché non è finito.

**Postgres.** Un solo database, con questi gruppi di tabelle:
- configurazione: `tenants`, `boards` (una per installazione, legata a un repository), `tiles`;
- documenti: `spec_documents`, `chunks` (testo, percorso della sezione, versione);
- decisioni: `decisions` (stato corrente, materializzato, con l'embedding usato dal retrieval);
- event store: `events`, solo in aggiunta. Ogni riga è un fatto (`decision_created`, `transition_proposed`, `evidence_added`, `transition_reviewed`, `tile_created`, `tile_deleted`, `decision_moved`, `first_contact`, `baseline_updated`, `realignment_executed`, `realignment_stale` e gli altri della tabella completa nel Detailed Implementation Plan), con payload JSON e `occurred_at` (data del fatto originale) distinto da `recorded_at`;
- ingresso: `raw_events` (evento grezzo dalle API, chiave unica `(tenant, fonte, id_esterno, versione)`), `ingest_cursors` (ultimo istante elaborato per fonte);
- grafo: `link_map` (archi del Teamwork Graph e degli identificativi nei payload);
- apprendimento: `labeled_examples`;
- costi: `spend` (spesa giornaliera dei modelli per installazione, D18).

Lo stato della board a un passo si ottiene rigiocando `events` nell'ordine di scrittura fino a quel passo; lo stesso ordine aggiorna lo stato di oggi, materializzato in `decisions` e `tiles` nella stessa transazione di ogni scrittura, quindi l'ultimo passo della timeline coincide sempre con la board di oggi. Le date originali (`occurred_at`) servono alle barre per giorno e all'aggregazione delle prove di una decisione, che le ordina per data.

### Flusso della pipeline A (baseline)

Riassunto dei passi; le regole di dettaglio sono in «Pipeline A» del Riferimento di dominio, che fa fede.


1. La UI salva tile e documenti di specifica e avvia il job `build_baseline`.
2. Il backend scarica le pagine Confluence con il token di sistema e i file del repository (README, `docs/**`) con il token del repository (D6), e li spezza sui titoli. Con il progetto demo i file del repository vengono dai dati preparati (D17).
3. Con il token utente traversa il Teamwork Graph e salva `link_map`.
4. Il giudice estrae le decisioni da ogni chunk in JSON con schema fisso; un chunk senza decisioni restituisce un elenco vuoto (D16). Una decisione la cui citazione non compare nel chunk si scarta.
5. La tile si assegna con la similarità di embedding tra la decisione e titolo, descrizione e fonti della tile. Nei casi incerti decide il giudice, e sotto soglia la decisione va in «Altro».
6. La deduplica unisce le coppie con similarità alta confermate dal giudice.
7. Le decisioni entrano in stato bozza. Alla conferma dell'utente si scrivono gli eventi `decision_created` con `origin: baseline` e parte il job `replay`.

### Flusso della pipeline B (replay)

Riassunto dei passi; le regole di dettaglio sono in «Pipeline B» del Riferimento di dominio, che fa fede.


1. Il job `replay` legge gli eventi successivi al cursore di ogni fonte:
   - Jira: issue, commenti, cambi di stato e changelog;
   - Confluence: versioni delle pagine nel perimetro, con diff dei paragrafi, esclusi i documenti di specifica (D21);
   - Bitbucket, con il token del repository (D6): PR con stato e commenti, messaggi dei commit e diff dei file di dipendenze e configurazione, con le date per il primo contatto.

   Al primo replay il cursore parte dal tempo zero della baseline (D20). Il replay elabora tutti i `raw_events` non ancora elaborati, di qualunque fonte, in ordine di data.

   Prima scarica tutto in `raw_events`, poi elabora. In questo modo un token che scade durante l'elaborazione non interrompe la lettura, e un replay ripreso non duplica nulla.
2. Gli eventi generati dall'app stessa (ticket creato) si riconoscono da un marcatore scritto dall'app e si scartano.
3. Normalizzazione, raggruppamento con `link_map`, estrazione, retrieval (candidati più simili per embedding), classificazione con il giudice (D16): vedi «Pipeline B» e «Classificazione della relazione» nel Riferimento di dominio.
4. Ogni verdetto diventa un evento `transition_proposed` con prove, confidenza e `status: provisional`.
5. Il cursore avanza solo a fine job riuscito.

### Livello modelli

- **Client unico** compatibile OpenAI, con configurazione per livello: `JUDGE_BASE_URL`, `JUDGE_MODEL`, `EMBED_BASE_URL`, `EMBED_MODEL`.
- **Giudice.** JSON con schema fisso per estrazione, conferma della deduplica, assegnazione incerta della tile e classificazione della relazione (D16). Il testo che viene da Jira, Confluence e Bitbucket entra nei prompt delimitato come dato non fidato (vedi Rischi).
- **Taratura.** Le soglie di assegnazione della tile, deduplica e nuova decisione stanno in configurazione e si scelgono sulla parte di taratura del dataset (D22).
- **Rinviato (D16).** Jev con logprobs e il reranker si aggiungono solo se la valutazione mostra che servono; le regole sono in «Cascata Jev» del Riferimento di dominio.

### Teamwork Graph nel piano

Le chiamate al Teamwork Graph girano solo come utente. Con D1 ogni replay parte da un'azione dell'utente, quindi il token utente c'è a ogni aggiornamento: la `link_map` si aggiorna all'inizio di ogni replay. Le action Rovo e il server MCP leggono la `link_map` salvata. Tutto l'accesso al Teamwork Graph sta in un solo modulo (`ingest/twg.py`), perché l'API è in Preview. Esiti del giorno 1: l'API risponde a `requestTeamworkGraph` di `@forge/bridge` con il token dell'utente; ogni query deve avere un nome di operazione nella forma `azienda_operazione` (es. `query helmuth_links { … }`); le app nuove usano query curate o Cypher persistite, non Cypher libero; la chiamata dal backend con il token dell'utente non è documentata. La traversata repository → PR → issue → pagine resta da provare (T20): fino ad allora vale il ripiego di D14.

### Scritture verso Atlassian

Le azioni di riallineamento hanno due chiamate:
- `preview`: calcola il testo e restituisce l'anteprima, senza scrivere;
- `execute`: riceve l'id dell'anteprima, scrive con il token dell'utente che conferma (D23) e registra `realignment_executed`.

Le issue e i commenti creati dall'app portano il marcatore che il replay usa per ignorarli. Le pagine di spec aggiornate dall'app non hanno bisogno di marcatore, perché i documenti di specifica sono esclusi dal replay (D21); l'esecuzione scrive direttamente `baseline_updated`.

### Rovo e MCP

Le quattro action, tutte in sola lettura (`get_drift_summary`, `get_decision_history`, `check_against_spec`, `list_pending_transitions`), sono funzioni del backend esposte due volte (D7):
- come endpoint per le action Rovo;
- come strumenti del server MCP, autenticato con un token per board.

`check_against_spec` usa lo stesso retrieval e lo stesso giudice della pipeline B, ma non scrive eventi.

## Riferimento di dominio

Questa sezione riprende dal v0 il contesto e le regole di dominio ancora valide, corrette secondo le decisioni D1–D26. Il Technical Plan e la Detailed Implementation rimandano qui.

### Contesto: Codegeist 2026

La consegna è il 22 dicembre 2026 alle 12:00 PST (21:00 in Italia), nella categoria Apps for Software Teams.

| Voce | Dettaglio |
| --- | --- |
| Requisito base | App Forge integrata con almeno uno tra Jira, Confluence, JSM, Bitbucket, Teamwork Graph, Rovo |
| Consegna | Link di installazione per i giudici, video demo pubblico sotto i 5 minuti, form Devpost |
| Criteri (20% ciascuno) | Implementazione tecnica, design, impatto potenziale, innovazione, presentazione |
| Bonus mirati | Rovo/agenti (`rovo:agent`, `action`, `rovo:skill`), server MCP, integrazione Teamwork Graph |
| Bonus opzionale | Pubblicazione sul Marketplace |
| Lingua della demo | Inglese |

Nella nostra lettura del regolamento, i giudici premiano un'app funzionante e non banale rispetto a una demo hardcoded. Codegeist non dà crediti per i Forge LLM: LLM e modelli di classificazione girano su un backend esterno fornito da noi.

Fonte: [codegeist2026.devpost.com](https://codegeist2026.devpost.com)

### Strumenti e ambiente

**Passo zero, prima del giorno 1.**

1. Account developer Atlassian e sito cloud di sviluppo gratuito con Jira e Confluence.
2. Workspace Bitbucket Cloud con il repository del progetto demo, collegato al sito Jira (serve perché i legami issue ↔ PR compaiano nel Teamwork Graph), e un token di accesso al repository in sola lettura.
3. Forge CLI installata e collegata all'account (`forge login`).

**Ciclo di sviluppo.** `forge create` per l'app, `forge deploy` sull'ambiente development, `forge install` sul sito, `forge tunnel` per sviluppare in locale. L'ambiente production serve ai giudici (link di installazione) e al Marketplace.

**Stack.** Custom UI (React) per board, editor della tile e pannello della pedina: secondo la nostra valutazione dei componenti di UI Kit, la grafica a pixel e il trascinamento non si fanno in UI Kit. Resolver Forge sottili, backend nostro raggiunto tramite Forge Remote.

**Cosa dicono le regole di Codegeist sul backend.** Il regolamento chiede un'app costruita su Forge, con manifest e almeno un modulo, integrata con almeno un prodotto Atlassian e installabile dai giudici tramite link, con istruzioni per ogni passo di configurazione. Non chiede lo stato «Runs on Atlassian» e non vieta backend esterni: Forge Remote è ammesso. Il bonus Marketplace richiede l'app pubblicata oppure inviata in revisione (basta il link al ticket di revisione). Fonte: [codegeist2026.devpost.com/rules](https://codegeist2026.devpost.com/rules)

### Glossario

| Termine | Significato |
| --- | --- |
| Progetto | Un repository Bitbucket. Una board per repository, e una board per sito nella prima versione. |
| Documenti di specifica | I documenti che l'utente indica come punto di partenza, in greenfield o brownfield: pagine Confluence o file del repository (es. README, cartella docs). |
| Decisione | Un enunciato atomico e verificabile su come deve essere il sistema, con la citazione da cui viene. |
| Fonti suggerite | Dove l'utente dice di trovare una parte del progetto: pagine Confluence (anche per sezione), epiche, componenti o label Jira, percorsi del repository Bitbucket (es. src/api/\*\*). Sono indizi per il classificatore, non filtri. |
| Bioma e set di pedine | L'aspetto di una tile: uno di 8 biomi a pixel (prateria, foresta, montagna, tundra, deserto, lava, mare, palude) e uno di 5 set di pedine (edifici, alberi, cristalli, barche, torri). |
| Altro (`other`) | La panchina fuori dalla board per le decisioni che non hanno una tile, per esempio dopo la cancellazione di una tile. |
| Tile | Una parte del progetto definita dall'utente: titolo, descrizione, bioma, set di pedine, colore e fonti suggerite. La board parte con 7 tile proposte (Architettura, API e contratti, Modello dati, Non funzionali, Rilascio e processo, Perimetro funzionale, Tecnologia). Una tile non si modifica: si crea o si cancella. |
| Baseline | L'insieme delle decisioni estratte dai documenti di specifica e confermate dall'utente. È la board al tempo zero, cioè alla data della versione più recente dei documenti di specifica usati (D20). |
| Primo contatto | Il momento in cui una decisione incontra per la prima volta il codice: la data più vecchia tra le PR e i commit collegati alle issue della decisione. Si calcola in modo deterministico dalla mappa dei collegamenti. |
| Evento | Un cambiamento su Jira, Confluence o Bitbucket letto dal replay. |
| Cambiamento | Un gruppo di eventi collegati tra loro (commento, PR, chiusura) che parlano della stessa modifica. |
| Prova | Il frammento di un evento (commento, PR, diff) che sostiene un cambio di stato. |
| Mappa dei collegamenti | Copia nel backend dei collegamenti del Teamwork Graph nel perimetro del repository, usabile senza utente collegato. |
| Drift | Qualsiasi decisione con stato diverso da «confermata» e non accettata con «Accetta» (D19). |
| Pedina | La rappresentazione di una decisione sulla board. |
| Transizione | Il passaggio di una decisione da uno stato all'altro, prima provvisorio e poi definitivo. |
| Jev | Il modello piccolo e veloce della cascata, rinviata da D16: risponde con un solo token tra etichette ammesse, e la probabilità di quel token è la sua confidenza. |
| Noul | Formato di domanda a Jev con risposta sì o no. |
| Choice a 3 | Formato di domanda a Jev con tre etichette (implica, contraddice, neutrale). |
| NLI | Natural Language Inference: decidere se un testo implica, contraddice o non dice nulla su un altro. |
| Giudice | L'LLM che estrae le decisioni e classifica la relazione tra un cambiamento e le decisioni (D16). I giudici dell'hackathon sono chiamati «giudici Codegeist». |
| Cascata | La sequenza di domande a Jev, con escalation al giudice sotto soglia. Rinviata da D16 (vedi «Cascata Jev»). |

### Teamwork Graph

Il Teamwork Graph (TWG) espone il «cosa è collegato a cosa» tra issue, pagine, PR e persone (API in Preview): lo usiamo per non ricostruirlo noi, con il ripiego di D14 se la traversata non funziona. La parte sul testo (estrazione, retrieval, NLI) resta nostra.

**Com'è fatto**

- **Oggetti**: work item, commenti, versioni e stati Jira; pagine, commenti e spazi Confluence; repository, branch, commit e PR come tipi «External» (Bitbucket non ha tipi propri); utenti e team.
- **Relazioni tipizzate**: issue ↔ PR (con stato della PR e revisori), repository → PR, commit ↔ issue, pagina ↔ issue, spazio Confluence ↔ spazio Jira, più le relazioni di comportamento (chi ha creato, contribuito, revisionato).
- **Interrogazione**: query curate (campi GraphQL tipizzati, mantenuti da Atlassian) oppure query Cypher persistite (registrate una volta, eseguite per chiave con parametri). La Cypher libera non è disponibile per le app nuove (da verificare al giorno 1, con D14).
- **Limiti**: sola lettura; nessuna ricerca testuale, solo lookup per identificativo e attraversamento; pagine da 25 risultati; le chiamate girano sempre come utente corrente, mai come app; API in Preview, soggetta a modifiche con un mese di preavviso.

**Dove lo usiamo**

| Passaggio | Cosa dà il TWG | Effetto |
| --- | --- | --- |
| Perimetro della board | repository → PR → issue collegate → spazio Jira → spazio Confluence collegato → pagine collegate alle issue | Il perimetro si ricava dal repository, senza configurazione manuale, se la traversata funziona (D14) |
| Raggruppamento degli eventi | Commento, PR e chiusura della issue sono collegati tra loro | Gli eventi sullo stesso cambiamento si raggruppano prima dell'NLI |
| Retrieval | Distanza nel grafo tra la prova e la sezione di spec o le issue già legate a una decisione | Feature del reranker, se aggiunto (D16) |
| Livello di impegno | Stato della PR sull'arco issue ↔ PR | Meno chiamate a Bitbucket |
| Persone | Chi ha creato, contribuito, revisionato | Assegnatario proposto dei ticket di riallineamento |
| Brownfield | Pagine collegate alle epiche del repository | Proposte all'utente come documenti di specifica |
| Primo contatto | Archi issue → PR e issue → commit collegati alle issue di una decisione | Data del primo incontro tra decisione e codice, calcolata senza modelli |

**Primo contatto.** Il momento in cui una decisione incontra per la prima volta il codice, calcolato senza modelli. Dalle issue legate alla decisione (citazioni della baseline e prove raccolte dal classificatore) una query Cypher persistita segue gli archi `jira_work_item_links_external_pull_request` e `jira_work_item_links_external_commit`. Il primo contatto è la data più vecchia tra apertura delle PR e commit trovati.

Le date vengono dalle API Bitbucket (data di creazione della PR, data del commit), perché la documentazione del TWG non ne riporta sugli oggetti External. Il calcolo usa la mappa dei collegamenti nel backend, quindi gira anche senza utente collegato. Il risultato è un evento `first_contact` nell'event store, scritto una volta per decisione, che nella cronologia della pedina segna il confine tra la spec sulla carta e la spec alla prova del codice. Una decisione senza issue collegate resta senza contatto finché non le viene legata una prova. Il percorso è deterministico; l'unico anello probabilistico è il legame decisione → issue, che l'utente conferma o corregge come le altre prove.

**Mappa dei collegamenti.** Le chiamate al TWG girano solo come utente, mentre le action devono funzionare anche senza un utente collegato. Per questo il backend mantiene una copia locale dei collegamenti:

1. **Alla configurazione della board**, con l'utente presente: traversata completa del perimetro e salvataggio della mappa nel backend.
2. **A ogni replay** («Aggiorna»), che parte sempre da un utente: aggiornamento incrementale della mappa.
3. **Nelle action Rovo e nel server MCP**: si usa la mappa salvata, integrata dagli identificativi presenti nel payload dell'evento (es. la chiave della issue nel titolo della PR).

**Fuori dall'MVP: decisioni nel grafo.** I connector importano dati nel TWG e li rendono disponibili in Rovo Search, Rovo Chat e negli agenti. Pubblicare ogni decisione come oggetto «Document» associato alle sue issue la renderebbe ricercabile da Rovo. Da verificare.

### Pipeline A: creazione della board

La board nasce dai documenti di specifica scelti dall'utente e diventa definitiva solo dopo la sua revisione.

1. **Costruzione della board.** L'utente parte da 7 tile proposte e le tiene, le cancella o ne aggiunge altre negli spazi vuoti. Per ogni tile indica titolo, descrizione e fonti suggerite: pagine Confluence, epiche, componenti o label Jira, percorsi del repository Bitbucket. Le fonti sono indizi, non filtri: tutti i documenti di specifica del repository (pagine Confluence, README, cartella docs) vengono processati comunque. Vale sia per greenfield sia per brownfield; nel brownfield l'app propone come fonti le pagine che il Teamwork Graph collega alle epiche del repository. Nello stesso momento, con l'utente presente, si costruisce la mappa dei collegamenti.
2. **Chunking per struttura.** I documenti si spezzano sui titoli. Ogni chunk tiene il percorso della sezione (es. «Pagamenti › Antifrode») e il riferimento alla versione del documento.
3. **Estrazione (LLM via API compatibile OpenAI, D3).** Un solo passaggio per chunk restituisce JSON con schema fisso con tutte le decisioni; un chunk senza decisioni restituisce un elenco vuoto, al posto del router separato (D16). Poi la tile si assegna confrontando la decisione con titolo, descrizione e fonti delle tile (embedding), e solo i casi incerti passano all'LLM; sotto soglia la decisione va in «Altro» (vedi Schema della decisione).
4. **Verifica della citazione.** Ogni decisione deve riportare un frammento testuale presente nel chunk. Se il frammento non c'è, la decisione non è verificabile e si scarta.
5. **Deduplica.** Embedding di ogni enunciato; le coppie molto simili vanno a una conferma via LLM e si fondono, unendo le citazioni.
6. **Layout.** In ogni tile una griglia di slot: ogni decisione occupa uno slot, quindi nessuna pedina si sovrappone. La posizione non porta significato, perché lo stato si legge dall'icona della pedina. Lo slot si assegna una volta e non cambia finché la pedina resta nella stessa tile. Ogni esagono della tile tiene 5 slot: quando la tile è piena la griglia passa a 10 slot e la tile si allarga di un esagono, poi a 15, e così via (D27).
7. **Revisione umana.** L'utente vede la board in bozza, accetta, scarta o ricategorizza le pedine. Alla conferma la baseline è fissata e la partita inizia.

RAPTOR resta fuori dall'MVP: i suoi nodi riassuntivi fondono più decisioni e perdono atomicità e citazione. La gerarchia tile → decisione copre già la stessa esigenza.

### Pipeline B: aggiornamento

Ogni evento delle tre fonti attraversa lo stesso imbuto, dal passo più economico al più costoso. Gli eventi senza decisioni escono all'estrazione (passo 3), prima di retrieval e classificazione.

**Ingresso degli eventi**

| Fonte | Come entra (D1, D6) | Cosa passa al normalizzatore |
| --- | --- | --- |
| Jira | replay su «Aggiorna»: issue create, aggiornate, commentate dopo il cursore | Titolo della issue + ciò che è cambiato: nuovo commento, nuova descrizione, nuovo stato |
| Confluence | replay su «Aggiorna»: nuove versioni delle pagine nel perimetro, esclusi i documenti di specifica (D21) | Solo i paragrafi cambiati tra due versioni |
| Bitbucket | replay su «Aggiorna», con il token del repository: PR create, aggiornate, mergiate, rifiutate e i loro commenti; commit | Titolo e descrizione della PR, messaggi dei commit, riassunto del diff di dipendenze e configurazione |

Il primo replay, alla conferma della baseline, rigioca lo storico dal tempo zero (D20) in ordine di data con lo stesso imbuto; gli eventi precedenti si scartano.

**L'imbuto**

1. **Normalizzazione.** Ogni evento diventa un testo breve e autosufficiente, con i metadati: fonte, autore, data, stato della issue, PR mergiata sì/no, link.
2. **Raggruppamento per collegamento.** Con la mappa dei collegamenti, gli eventi legati tra loro (commento su una issue, PR che la chiude, chiusura della issue) si uniscono in un unico «cambiamento» con più prove.
3. **Estrazione (LLM).** Stesso schema JSON della pipeline A. Un cambiamento senza decisioni restituisce un elenco vuoto e si scarta.
4. **Retrieval dei candidati.** Similarità di embedding sulle decisioni della board (baseline e nuove) → top-K (D16).
5. **Classificazione della relazione** tra il cambiamento e ciascun candidato: vedi la sezione dedicata.
6. **Transizione provvisoria.** L'evento si registra con prove e confidenza, e la pedina cambia stato in modo provvisorio.
7. **Conferma umana.** La board mostra la transizione come «da confermare» e un utente conferma o corregge: vedi Human in the loop.

**Regole trasversali**

- **Modifiche ai documenti di specifica (D21).** Dopo la baseline, le modifiche umane ai documenti di specifica non sono drift e non cambiano la baseline: il replay non le legge. Le modifiche scritte da Helmuth con «aggiorna la spec» aggiornano subito il testo della decisione.
- **Una decisione, più eventi.** Grazie al raggruppamento, commento, PR e chiusura della issue sullo stesso cambiamento accumulano prove sulla stessa transizione, invece di creare tre drift. Eventi che arrivano dopo si agganciano alla transizione già aperta.
- **Niente cicli.** Il replay ignora le issue e i commenti creati dall'app, riconosciuti dal marcatore `helmuth:generated`. Le pagine di spec aggiornate dall'app sono già escluse dalla regola precedente.
- **Nessun legame forte con la board.** Se il segnale è una decisione e nessun candidato supera la soglia di similarità (coseno degli embedding), nasce una decisione **nuova**, nel primo slot libero della tile assegnata, ma solo se il cambiamento è impegnato e il giudice conferma che è una decisione di progetto non coperta (D24).
- **Mappa mancante.** Un evento su un oggetto che la mappa non conosce si collega tramite gli identificativi nel payload; al primo accesso utente la mappa si aggiorna e l'evento si ricollega.
- **Tile nuove.** Una tile creata dopo la baseline classifica solo da quel momento: le decisioni già sulla board restano dove sono, a meno che l'utente non le trascini. La creazione è un evento (fatto `tile_created`), così il replay mostra quando è nata.
- **Tile cancellate.** Le pedine della tile passano in «Altro» e il classificatore le riassegna in automatico alle tile rimaste, con una transizione provvisoria da confermare (fatto `tile_deleted`). Non si creano tile nuove; una pedina senza tile adatta resta in «Altro» (D19).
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
- `slot` è l'indice della pedina nella griglia della tile, assegnato alla creazione e fisso finché la pedina resta nella stessa tile.
- **Tile**: `id`, `title`, `description`, `biome`, `pawnSet`, `color`, `sources` (confluence, jira, bitbucket), `slot` (posizione sulla griglia esagonale), `createdAt`, `deletedAt`.
- I fatti dell'event store sono nella tabella «Event store: tipi di fatto» della Detailed Implementation.

**Stati della decisione:** `confirmed`, `challenged` (in discussione), `superseded` (sostituita), `abandoned`, `new`.

**Stato della transizione:** `provisional` finché l'utente non risponde, poi `confirmed` oppure `corrected`.

### Classificazione della relazione

La relazione tra un nuovo segnale e una decisione della board si decide con il giudice più una regola sui metadati (D16).

L'impostazione viene dal fact-checking in stile FEVER (un dataset di verifica dei fatti in cui ogni affermazione si confronta con le prove): la decisione è l'affermazione, l'evento è la prova, il verdetto è un'inferenza (NLI) tra i due.

**Classificazione, per ogni cambiamento con i suoi candidati del top-K**

1. **Giudice (una chiamata per cambiamento).** Per ogni candidato restituisce in JSON con schema fisso: NLI (implica, contraddice, neutrale), se aggiunge dettagli senza cambiare la decisione (solo se implica), se propone una soluzione diversa (solo se contraddice), motivazione e confidenza. Le coppie neutrali si scartano. La confidenza dichiarata dal giudice si mostra nel pannello e ordina le transizioni da confermare, ma non decide nulla: le uniche soglie usano la similarità degli embedding, per l'argomento dell'Alternativa F.
2. **Impegno (regola, nessun modello):** issue con stato nella categoria Done (che comprende Done e Won't Do), PR mergiata, pagina pubblicata = impegnato. Commento, PR aperta e ogni altro stato = proposta.

**Etichette risultanti**

| NLI | Alternativa | Impegno | Relazione | Effetto sulla pedina |
| --- | --- | --- | --- | --- |
| Implica | — | — | conferma | resta confermata, si aggiunge la prova |
| Implica + dettaglio | — | — | dettaglia | resta confermata, nessun drift |
| Contraddice | sì o no | proposta | contesta | in discussione |
| Contraddice | sì | impegnato | sostituisce | sostituita: la stessa pedina prende il testo nuovo e lascia una rovina nello slot d'origine (D19) |
| Contraddice | no | impegnato | abbandona | abbandonata |
| Neutrale | — | — | non correlato | nessun effetto |

**Aggregazione.** Lo stato di una decisione dipende dall'insieme delle prove, non dall'ultima: una contestazione seguita da una PR mergiata che propone un'alternativa porta a sostituita (senza alternativa, ad abbandonata, come nella tabella), e una discussione chiusa senza cambiamenti riporta a confermata.

**Accortezze**

- Il segnale passato al giudice include il contesto minimo: titolo della issue e commento precedente.
- Dati della demo in inglese, mai diff grezzi.

### Cascata Jev (rinviata, D16)

Se la valutazione mostra che il solo giudice costa troppo o è lento, la classificazione diventa una cascata di domande semplici a Jev, con il giudice solo sui casi incerti:

1. **NLI (Jev, Choice a 3):** il segnale implica, contraddice o non dice nulla sulla decisione? Le coppie neutrali si scartano.
2. **Dettaglio (Jev, Noul),** solo se implica: «aggiunge dettagli senza cambiare la decisione?».
3. **Alternativa (Jev, Noul),** solo se contraddice: «propone una soluzione diversa?».
4. **Impegno:** la stessa regola sopra.
5. **Escalation:** se una risposta di Jev ha confidenza sotto soglia, la coppia passa al giudice.

Per quanto ne sappiamo Jev non ha risultati pubblicati in italiano, e potrebbe soffrire sui testi lunghi (da misurare sul dataset). La sua confidenza (D4) permette la predizione selettiva, con soglie tarate sulla parte di taratura del dataset.

### Human in the loop

I cambi di stato si applicano subito ma restano provvisori: diventano definitivi solo dopo la conferma dell'utente.

1. **Applicazione provvisoria.** La pipeline B registra la transizione con `status: provisional` e la board la mostra subito, con un segno visivo di «da confermare».
2. **Segnalazione.** In testa alla board il contatore «N da confermare» filtra le transizioni provvisorie, e Rovo le elenca con `list_pending_transitions`. Non ci sono notifiche esterne (D8).
3. **Revisione.** Per ogni transizione l'utente vede la decisione, le prove e il verdetto proposto, e sceglie:
   - **Conferma**: la transizione passa a `confirmed` e il nuovo stato della decisione diventa definitivo.
   - **Correggi**: l'utente cambia stato, testo o tile («in realtà qui intendevo questo»); la transizione passa a `corrected` con la versione dell'utente.
4. **Esempi etichettati.** Le correzioni si salvano come esempi etichettati: servono a tarare le soglie e, più avanti, come esempi few-shot per l'LLM.

Le azioni di riallineamento (aggiorna la spec, apri un ticket, accetta e registra) sono separate dalla conferma e partono solo su transizioni definitive e dalla board (D7). Ogni scrittura su Confluence o Jira mostra prima un'anteprima e chiede conferma. «Accetta» non scrive fuori dall'app: una decisione sostituita o nuova torna confermata con il testo nuovo, un'abbandonata resta rovina ma esce dal drift (D19).

**Persone collegate.** Le persone collegate al cambiamento nella mappa dei collegamenti (chi ha creato la issue, scritto il commento, aperto o revisionato la PR) servono come assegnatari proposti dei ticket di riallineamento.

### Board e UX

**Costi e limiti (T29, D18, D22).** Nel wizard iniziale e nel banner della board il pulsante «Costs and limits» spiega che Helmuth è gratuito e che modelli e server li paga l'autore, mostra i due tetti letti da `budget` (per sito e per tutti i siti), il reset a mezzanotte UTC, il costo indicativo di un caricamento completo (circa 0,11 USD, misurato) e la spesa di oggi del sito («0.12 of 0.50 USD used today»). Quando un tetto è raggiunto, il banner, il wizard e la revisione della baseline dicono quale tetto è finito, a che ora si riparte (mezzanotte UTC con l'ora locale) e che il lavoro già fatto non si perde, sia per un job fermato sia per una richiesta respinta con 429.

La board è una Custom UI di Forge (React) che legge un solo JSON di decisioni ed eventi; il principio guida è che si muove solo ciò che è cambiato. Riferimento visivo (D27): `docs/designs/Board personalizzabile a tile-html.zip` (board), `Pannello della pedina-html.zip` e `Editor della tile-html.zip`, con i testi tradotti in inglese. Il vecchio [helmuth-prototipo.html](helmuth-prototipo.html) resta solo come storia. Dei design si riproducono valori e comportamenti, non il codice; il riquadro «Prova la crescita» del design della board serve solo alla demo del design e non entra nell'app.

**Forma.** Esagoni a nido d'ape con il lato in alto, su un piano senza bordi con fondo a puntini: si trascina lo sfondo per muoversi, con «−», «+» e «Fit» in basso a destra. Si parte da 7 tile proposte, con Architettura al centro; intorno alle tile ci sono sempre spazi tratteggiati con «+» per crearne di nuove. Passando sopra una tile questa si solleva e sul lato in basso compaiono la X per cancellarla (con conferma: «le sue N pedine passano in Other e poi vengono riclassificate») e la rotellina per aprire la scheda. Tenendo premuta una tile si entra in modalità modifica: le tile oscillano e si trascinano su uno spazio libero o su un'altra tile per scambiarle; una barra in alto lo spiega, con «Done». Le decisioni senza tile stanno nella panchina «Other» sotto la board. Si modifica la board solo a oggi: tornando indietro nella timeline si vede com'era, comprese le tile poi cancellate o spostate (D27).

**Posizioni.** Dentro ogni tile le pedine stanno su una griglia di slot e non si sovrappongono mai: ogni esagono ne tiene al massimo 5. La posizione non dice nulla: lo stato si legge dall'icona. Una decisione nuova o sostitutiva prende il primo slot libero della sua tile; se cambia tile, la pedina passa al primo slot libero di quella. Quando una tile ha più decisioni dei suoi esagoni, si allarga di un esagono verso lo spazio libero che la tiene più compatta; se intorno non c'è spazio, spinge le tile vicine verso l'esterno, nella direzione che sposta meno esagoni. La disposizione si ricalcola a ogni apertura dal punto d'origine delle tile (D27). Sopra ogni tile un'etichetta con titolo e contatore «drift/totale», incorniciata nel colore del bioma.

**Colore.** Ogni tile è un bioma a pixel con il suo set di pedine (sprite 5×5 con contorno), in un colore scelto da una palette ristretta (inchiostro, avorio, blu notte, verde abete, viola). Il terracotta resta riservato al drift: riquadro tratteggiato sulle pedine provvisorie, pixel lampeggiante su quelle in discussione o nuove, rovina grigia dove una decisione è stata abbandonata o nello slot d'origine di una sostituita che ha cambiato tile (D19). Uno strato meteo (nuvole, poi pioggia) dice quanto drift c'è nella tile. In testata la legenda mostra le pedine dei cinque stati e il meteo.

| Stato | Aspetto della pedina |
| --- | --- |
| Confermata | sprite del set nel colore della tile |
| In discussione | sprite con un pixel d'accento lampeggiante |
| Sostituita | la stessa pedina con bordo d'accento e testo nuovo; rovina grigia nello slot d'origine se ha cambiato tile (D19) |
| Abbandonata | rovina grigia, sempre cliccabile; senza accento se accettata (D19) |
| Nuova | sprite con bordo d'accento e pixel lampeggiante |
| Provvisoria | stesso aspetto dello stato, più un riquadro tratteggiato «da confermare» |

**Timeline.** In basso uno slider con un passo per ogni fatto dell'event store (D9), dal tempo zero (D20), barre per giorno (quanti cambiamenti) e un tasto play che rigioca la partita. Sotto, una riga dice se si sta guardando oggi (modificabile) o il passato (sola lettura). Accanto a «Aggiorna» la board mostra la data dell'ultimo aggiornamento.

**Pannello laterale.** A destra della board. Senza selezione mostra la guida «Your board» (come si creano, cancellano e spostano le tile, quante decisioni tiene un esagono) e l'elenco delle modifiche fatte alla board oggi. Cliccando una pedina mostra il pannello della pedina; cliccando la rotellina di una tile o un «+» mostra l'editor della tile.

**Agente Rovo.** Risponde in chat a domande come «cosa è cambiato rispetto alla spec da ottobre?» con action di sola lettura sugli stessi dati della board (vedi Agente Rovo e server MCP).

**Stile.** Fondo avorio, linee antracite da 1 px, accento terracotta, sans per l'interfaccia e monospace per date e contatori, animazioni brevi solo sulle pedine che cambiano. Tema scuro da aggiungere. Le attese hanno una barra a blocchi in stile 8 bit, con il carattere pixel Press Start 2P (nel pacchetto dell'app) e una pedina sprite che avanza sopra la barra: la barra dice la fase in corso e mostra una percentuale solo quando il backend la fornisce (job); all'apertura della board le fasi sono «Connecting to Jira», «Reaching the backend» e «Reading the board», e dopo 2 secondi nella seconda l'etichetta diventa «Still waking the backend…» (T23).

**Editor della tile.** Due modi. Nuova tile: titolo, descrizione (serve al classificatore), bioma, set di pedine, colore delle pedine (il terracotta resta riservato al drift) e fonti suggerite (pagine Confluence, riferimenti Jira per epica, componente o label, percorsi Bitbucket), con anteprima; «Create the tile» e «Cancel», e la nota che solo le decisioni nuove possono finire nella tile. Tile esistente: la stessa scheda in sola lettura, con la spiegazione che le tile non si modificano dopo la creazione e il pulsante per cancellarla.

**Pannello della pedina.** Finestra con la testata nel colore del bioma della tile (tile, ed eventuale «tile d'origine → tile», bioma e set, stato, «To confirm»): testo nella spec, testo di oggi, cronologia «How it changed, with sources» in cui ogni passo porta le sue fonti (pagina Confluence con sezione, issue Jira, PR); per una riclassificazione provvisoria la domanda «Moved automatically to X. Is that right?» con «Confirm» o la scelta di un'altra tile; «Move to another tile» come alternativa da tastiera al trascinamento; le tre azioni di riallineamento; la sezione «First contact» (data, giorni dopo la spec o «born in the work», prima PR o primo commit che la tocca, e il percorso decisione → issue → PR o commit con la provenienza di ogni anello). «Correggi il collegamento» è rinviato (D27).

### Agente Rovo e server MCP

Le capacità di Helmuth sono esposte come action Rovo riutilizzabili e in sola lettura (D7), che anche altri agenti possono chiamare; il server MCP espone le stesse funzioni agli agenti esterni. Conferme e riallineamenti restano nella board.

**I pezzi**

- **Action** (modulo Forge `action`, deviazione D15): una funzione con nome e descrizione in testo semplice, che l'agente legge per decidere quando usarla. Con Forge Remote l'action punta a un endpoint del nostro backend, senza duplicare la logica.
- **Agente** (`rovo:agent`): «Helmuth», definito da un prompt e dall'elenco delle action.
- **Server MCP**: stesse funzioni, per Claude, Cursor e altri agenti esterni, autenticato con un token per board (D7).

**Action**

| Action | Tipo | A cosa serve |
| --- | --- | --- |
| `get_drift_summary` | GET | Drift per tile e cambiamenti principali da una certa data |
| `get_decision_history` | GET | Cronologia dei fatti di una decisione, con le prove |
| `check_against_spec` | GET | Dato un testo qualsiasi, dice se contraddice una decisione della spec e quale |
| `list_pending_transitions` | GET | Transizioni provvisorie da confermare, con il link alla board |

**`check_against_spec` è l'action più riutilizzabile.** Un agente di code review, uno di triage o Rovo stesso mentre qualcuno scrive una issue possono chiedere se una proposta contraddice la spec. Esempio: «passiamo a MongoDB» → «contraddice *PostgreSQL come database principale*, spec v1, sezione Dati».

**Funzionamento senza utente.** Le action leggono l'event store e la mappa dei collegamenti nel backend, quindi non dipendono da chiamate al Teamwork Graph nel momento in cui vengono invocate. Mostrano il contenuto del perimetro senza filtrare per i permessi di chi chiede (D23); MCP lo mostra a qualunque agente abbia il token.

**Limite noto.** Gli agenti avviati da regole di automazione non invocano action CREATE, UPDATE, DELETE e TRIGGER (dalla documentazione Rovo; da ricontrollare al giorno 1). Le nostre action sono tutte GET, ma la prevenzione fuori dalla chat passa comunque dal pannello della issue (D13), che non richiede di configurare un'automazione.

### Valutazione

Il progetto della demo è anche il dataset di valutazione: un repository finto, in inglese, con drift piantati di cui conosciamo la verità.

- **Dataset.** Una spec (Confluence + README), 30–40 issue Jira con commenti e cambi di stato, 10–15 PR. Dentro, 10–15 drift piantati di ogni tipo (contestazione → `challenges`, sostituzione → `supersedes`, abbandono → `abandons`, decisione nuova → decisione con `origin: emerged`, cambio di tile → `supersedes` con una tile nuova) e una quota di eventi rumorosi senza decisioni. Lo scriviamo noi in un file di scenario; l'app lo carica con «Carica progetto demo» (D17), e lo script `seed.py` lo usa per il nostro sito di sviluppo.
- **Divisione (D22).** Due terzi dei drift e delle decisioni annotate servono a tarare le soglie, un terzo a misurare. Le soglie si fissano prima della misura. G2, G3 e il numero del video vengono dalla parte di misura; con pochi drift la stima è rumorosa, e il report riporta i conteggi.
- **Metriche per stadio.** Estrazione (che fa anche da router, D16): recall (le decisioni perse non si recuperano) e precision rispetto alle decisioni annotate. Retrieval: recall@K del candidato giusto. Relazione: accuratezza e matrice di confusione sulle 6 etichette. End-to-end: precision e recall dei drift sulla board.
- **Costo e latenza.** Costo e latenza per evento del solo giudice, confrontati con l'obiettivo dei Non-Functional Requirements: decidono se aggiungere la cascata Jev o il reranker (D16). Se la cascata viene aggiunta, si confronta con il solo giudice su accuratezza, costo e latenza.
- **Taratura.** Soglie di assegnazione della tile, deduplica e nuova decisione scelte sulla parte di taratura.

## Rischi

Unico registro dei rischi: quelli di prodotto e calendario, e quelli tecnici del piano (ultime righe).

| Rischio | Effetto | Contromisura |
| --- | --- | --- |
| Scope troppo ampio per 13 giorni | App incompleta alla consegna | Ordine di costruzione fisso; skill e connector solo dopo la consegna; taglio di scope con controllo il 16 dicembre (D11) |
| Falsi allarmi di drift | L'utente smette di fidarsi della board | Regola dell'impegno, raggruppamento per collegamento, soglie tarate, conferma umana |
| Accesso al Teamwork Graph o query mancanti | Perimetro e raggruppamento da rifare a mano, bonus perso | Verifica entro fine giorno 1; ripiego su identificativi nei payload e link remoti Jira (D14) |
| TWG chiamabile solo come utente | Action Rovo e MCP senza dati di contesto | Mappa dei collegamenti nel backend, aggiornata a ogni replay |
| API TWG in Preview | Schemi che cambiano durante lo sviluppo | Query curate dove possibile; accesso isolato in un solo modulo |
| Dati che escono da Atlassian verso il backend | Obiezioni su privacy e Marketplace | Inviare solo i testi normalizzati; dichiararlo nella pagina dell'app |
| Modelli su testi lunghi o fuori dall'inglese | Classificazioni sbagliate | Normalizzatore che accorcia, demo in inglese |
| Testo manipolato nelle fonti (prompt injection) | Un commento, una PR o una pagina contengono istruzioni che spingono il giudice a un verdetto sbagliato, o a scrivere testo ostile in un'anteprima di riallineamento | Il testo delle fonti entra nei prompt delimitato come dato non fidato, con l'istruzione di non eseguirlo; output solo JSON con schema; i template dei prompt tengono le istruzioni separate dal testo delle prove, e un test lo controlla; le anteprime marcano il testo generato e ogni scrittura richiede conferma umana |
| Segreti nei file di configurazione | Un diff di configurazione contiene password, token o indirizzi interni, che finirebbero ai fornitori di modelli | Dei file di configurazione si riassumono solo i nomi delle chiavi cambiate, mai i valori; dei manifest delle dipendenze solo nomi e versioni dei pacchetti |
| Contenuti visibili oltre i permessi | Chi vede la pagina di progetto vede prove da pagine e issue che non potrebbe aprire; MCP le mostra a un agente esterno | Limite dichiarato nella pagina dell'app (D23); token MCP solo per amministratori del progetto; le scritture usano il token dell'utente |
| Correzioni manuali alla spec ignorate | Un team che sistema la spec a mano continua a vedere il drift | Limite della prima versione (D21): si chiude il drift con «Accetta», e la nuova baseline si rifà a mano |
| Token del repository salvato | Un furto del database espone accesso in lettura al repository | Token in sola lettura, cifrato con una chiave fuori dal database, cancellato con la board o alla disinstallazione (vedi Non-Functional Requirements) |
| Spesa dei modelli su installazioni pubbliche | Qualcuno installa più volte e consuma il tetto globale, e i giudici trovano i job fermi | Tetto per installazione, un caricamento demo al giorno per installazione, tetto globale con margine stimato di circa 50 caricamenti e mail all'autore a metà tetto (D18) |
| La board consuma i giorni | Backend debole | Board a strati: statica, poi pannello, poi slider, animazioni per ultime |
| Backend esterno via Forge Remote | L'app non ottiene lo stato «Runs on Atlassian»; se il backend cade durante il giudizio l'app non funziona | Il regolamento Codegeist non chiede «Runs on Atlassian» e il bonus Marketplace accetta anche app in revisione. Backend multi-tenant senza configurazione manuale; riavvio automatico, allarme all'autore, deploy bloccati e backup durante il giudizio (D26); egress e dati dichiarati nella pagina dell'app |
| Accesso a Confluence dall'installazione | Il token di sistema non legge o non scrive Confluence, e il caricamento del progetto demo fallisce | Modulo Confluence nel manifest e verifica a fine giorno 1; ripiego con la spec demo come documento preparato (D25) |
| Accesso a Bitbucket | Il token del repository non legge tutto ciò che serve (PR, commenti, commit, diff, file) | Verifica entro fine giorno 1 (D15); il progetto demo dei giudici non dipende da Bitbucket (D17) |
| Classificazione su tile create dall'utente | Decisioni nella tile sbagliata | Descrizione della tile obbligatoria, fonti come indizi, soglia verso «Altro», correzione per trascinamento salvata come esempio etichettato |
| Installazione da parte dei giudici | Il link non funziona nel loro ambiente: il primo stadio del giudizio è passa o non passa | Pulsante «Carica progetto demo» (D17) e istruzioni per ogni passo di configurazione, come chiede il regolamento; prova completa su un sito pulito prima della consegna |
| Progetto demo preparato | I dati Bitbucket preparati possono sembrare una demo hardcoded, e sul sito del giudice il Teamwork Graph non li vede | La pipeline gira davvero sui dati; una issue creata a mano si elabora dal vivo; il video usa il nostro sito con un repository vero (D17) |
| Durata dei token | I token OAuth di Forge Remote sono brevi e il download può superarne la durata | Il replay scarica prima e poi elabora (passo 1 della pipeline B). Se il solo download supera la durata del token, il job si ferma e la UI chiede di premere di nuovo «Aggiorna»: il cursore non avanza, e il replay successivo riparte dallo stesso punto senza doppioni grazie alla chiave unica di `raw_events` |
| Costo o latenza del solo giudice | Il replay supera 2 USD o 10 minuti | La valutazione lo misura; se succede si aggiunge la cascata Jev (D4, D16) |
| Container unico | API, worker e server MCP condividono un processo, e un replay pesante rallenta la UI | Accettabile per un repository demo; il worker si separa se la durata del replay supera l'obiettivo dei Non-Functional Requirements |

## Alternatives Considered

Le alternative vengono da tre fonti: le scelte scartate nel v0, le opzioni presentate in questo draft per D1–D5, e quelle valutate nella review del 9 dicembre per D6, D10, D16 e D17. Le motivazioni sono i compromessi considerati al momento della scelta.

### Alternative A: Trigger Forge live su tutte le fonti (contro D1)

*   **Pro**: Prova dal vivo nel video, notifica reale alle persone collegate, prodotto completo.
*   **Contro**: I trigger girano senza utente, quindi la mappa dei collegamenti deve funzionare da subito senza token utente. Servono deduplica tra replay e live ed esclusione degli eventi dell'app. Per Bitbucket servirebbe un'installazione separata sul workspace (Q6, vedi Alternativa N). È il pezzo che costa più giorni.
*   **Reason for Rejection**: costo in giorni troppo alto con 13 giorni rimasti, e rischio legato a Q6 sul percorso critico. Il pulsante «Aggiorna» mostra comunque un effetto reale quando un giudice crea una issue.

### Alternative B: Replay più trigger live solo su Jira (contro D1)

*   **Pro**: Prova dal vivo via Jira a circa metà costo, Q6 resta fuori dal percorso live.
*   **Contro**: Comportamento asimmetrico: una PR non produce effetto finché qualcuno non preme «Aggiorna». Codice dei trigger da estendere dopo.
*   **Reason for Rejection**: due percorsi d'ingresso da mantenere per un guadagno limitato alla sola demo.

### Alternative C: Backend TypeScript serverless su Vercel (contro D2)

*   **Pro**: Un solo linguaggio e tipi condivisi con Forge, nessun server da tenere acceso.
*   **Contro**: Le funzioni hanno limiti di durata, quindi il replay va spezzato in passi idempotenti con una coda o un workflow. Valutazione e taratura scomode in TypeScript.
*   **Reason for Rejection**: il replay di un intero storico sta meglio in un processo lungo, e la valutazione con verità nota è più rapida in Python.

### Alternative D: Backend TypeScript in container (contro D2)

*   **Pro**: Un solo linguaggio con Forge, replay in un processo lungo.
*   **Contro**: Server da tenere acceso come in D2, ma valutazione in TypeScript.
*   **Reason for Rejection**: prende lo svantaggio operativo del container senza il vantaggio dell'ecosistema Python per la valutazione.

### Alternative E: Confidenza di Jev con voto su più campioni (contro D4)

*   **Pro**: Funziona con qualsiasi modello e provider.
*   **Contro**: Costo e latenza moltiplicati per N su ogni domanda. La confidenza ha pochi valori possibili, quindi la taratura è grossolana. Un modello sicuro di sé può votare all'unanimità anche quando sbaglia.
*   **Reason for Rejection**: la predizione selettiva richiede una confidenza continua, e il costo per N del replay pesa sul budget.

### Alternative F: Confidenza auto-dichiarata da Jev (contro D4)

*   **Pro**: La soluzione più semplice ed economica.
*   **Contro**: Le confidenze dichiarate dagli LLM tendono a essere mal calibrate e raggruppate su pochi valori, quindi le soglie tarate non reggono.
*   **Reason for Rejection**: rende inutile la cascata, perché l'escalation non distingue i casi incerti.

### Alternative G: Embedding e reranker locali su CPU (contro D5)

*   **Pro**: Nessun fornitore in più, nessun costo per chiamata, i dati restano nel backend, risultati deterministici.
*   **Contro**: Secondo stime non misurate: immagine di diversi GB, circa 2 GB di RAM, avvio a freddo lento, centinaia di millisecondi per candidato sul reranker.
*   **Reason for Rejection**: il peso del container e l'avvio a freddo mettono a rischio l'installazione da parte dei giudici.

### Alternative H: Retrieval con BM25, fusione e reranker fin da subito (contro D16)

*   **Pro**: Meno rischio di perdere il candidato giusto, che crea decisioni «nuove» duplicate, cioè falsi drift.
*   **Contro**: Un fornitore in più (Cohere), un indice testuale da mantenere e pesi da tarare, per circa 30 decisioni.
*   **Reason for Rejection**: Con circa 30 decisioni un top-K più largo per embedding copre lo stesso rischio; il reranker torna se la valutazione mostra recall@K basso (D16). Era la scelta del primo draft.

### Alternative I: Forge LLM al posto del backend esterno (dal v0)

*   **Pro**: Niente backend da ospitare, possibile stato «Runs on Atlassian».
*   **Contro**: Codegeist non dà crediti per i Forge LLM. Secondo la nostra valutazione: pochi modelli, niente logprobs, niente controllo su embedding e reranker.
*   **Reason for Rejection**: costi senza crediti e pipeline di modelli non realizzabile dentro Forge.

### Alternative J: UI Kit invece di Custom UI (dal v0)

*   **Pro**: Aspetto coerente con Atlassian, meno codice di interfaccia.
*   **Contro**: Secondo la nostra valutazione dei componenti disponibili, non permette la grafica a pixel, gli esagoni, il trascinamento né le animazioni della timeline.
*   **Reason for Rejection**: la board è il punto forte sul criterio Design, e UI Kit non la rende possibile.

### Alternative K: RAPTOR per riassumere le decisioni (dal v0)

*   **Pro**: Struttura gerarchica pronta, retrieval su più livelli.
*   **Contro**: I nodi riassuntivi fondono più decisioni e perdono l'atomicità e la citazione.
*   **Reason for Rejection**: una decisione senza citazione non si può verificare. La gerarchia tile → decisione copre già lo stesso bisogno.

### Alternative L: Cascata Jev fin da subito (contro D16)

*   **Pro**: Costo e latenza per coppia più bassi, e una confidenza continua (D4) per la predizione selettiva.
*   **Contro**: Vincola ai provider che restituiscono logprobs, aggiunge quattro prompt e due soglie da tarare, e il solo giudice probabilmente sta già nel budget del replay.
*   **Reason for Rejection**: È un'ottimizzazione di costo prima di aver misurato il costo; si aggiunge se la valutazione la giustifica (D16). Era la scelta del primo draft.

### Alternative M: Tabelle di stato con log di audit invece dell'event store

*   **Pro**: Schema più semplice, nessuna proiezione da mantenere.
*   **Contro**: Lo stato a un istante passato si ricostruisce solo dal log, che diventa di fatto un event store scritto a parte.
*   **Reason for Rejection**: La timeline (G5, D9) rigioca la board a qualsiasi passo, e il replay delle fonti produce già fatti in ordine di data: l'event store coincide con quello che la timeline mostra.

### Alternative N: Seconda installazione sul workspace Bitbucket con trigger orario (contro D6)

*   **Pro**: Nessun token da chiedere all'utente; il trigger legge Bitbucket anche quando nessuno apre la board.
*   **Contro**: Il backend non sa se sito e workspace sono dello stesso cliente, quindi serve un passo di abbinamento per evitare che un sito colleghi il repository di un altro. Da Jira non si leggono README e `docs/**`. I dati delle PR arrivano con un ritardo stimato fino a un'ora, contro i 15 minuti di G1. Il repository creato dopo l'installazione non viene registrato.
*   **Reason for Rejection**: il token del repository risolve proprietà, lettura dei file e ritardo con un solo percorso d'ingresso.

### Alternative O: Il giudice Codegeist collega un repository pubblico di esempio (contro D17)

*   **Pro**: Dati veri su tutte e tre le fonti, Teamwork Graph incluso; niente dati preparati nel backend.
*   **Contro**: Il giudice deve creare un token Bitbucket, e issue e pagina vanno comunque create sul suo sito; più passi e più credenziali, contro i 15 minuti di G1.
*   **Reason for Rejection**: G1 è il primo stadio del giudizio, passa o non passa: conta togliere passi al giudice.

### Alternative P: Backend serverless che si spegne quando non serve (contro D10)

*   **Pro**: Costo quasi nullo quando nessuno usa l'app.
*   **Contro**: Avvio a freddo alla prima chiamata dei giudici, limiti di durata delle funzioni per replay e caricamento demo, e token in memoria non disponibili tra un'invocazione e l'altra.
*   **Reason for Rejection**: Il replay è un processo lungo che tiene i token in memoria (D2), e la prima impressione dei giudici non deve aspettare un avvio a freddo.

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Sicurezza e privacy.**
    *   Ogni chiamata dalla app Forge si verifica con il FIT, e ogni query filtra per `tenant_id`.
    *   I token OAuth di Forge non si salvano mai. I token MCP si salvano solo come hash SHA-256.
    *   Il token del repository Bitbucket (D6) è in sola lettura, si salva cifrato con una chiave tenuta fuori dal database (segreto del container), non compare mai nelle risposte delle API, e si cancella quando si cancella la board o si disinstalla l'app.
    *   Al backend e ai fornitori di modelli arrivano solo testi normalizzati e chunk di spec, mai diff grezzi; dei file di configurazione solo i nomi delle chiavi cambiate. Il routing di OpenRouter è configurato per escludere i provider che conservano o usano i dati (parametro di routing verificato al giorno 1).
    *   Permessi (D23): le letture mostrano il contenuto del perimetro a chi vede la pagina di progetto, e la pagina dell'app lo dichiara; le scritture usano il token dell'utente; i token MCP si creano solo con il permesso di amministrazione del progetto.
    *   Il testo delle fonti entra nei prompt come dato non fidato (vedi Rischi, prompt injection).
    *   Alla disinstallazione dell'app il backend cancella tutti i dati del sito (board, eventi, documenti, token). La cancellazione parte dal modulo `preUninstall` (deviazione D2): l'avviso arriva al backend prima della disinstallazione, con FIT valido, e non la blocca; se in quel momento il backend non risponde, i dati restano. Come rete di sicurezza il backend può cancellare i dati dei siti che non lo chiamano da 30 giorni (`PURGE_INACTIVE_ENABLED`, spento; si rivaluta in T19). Un amministratore del progetto può cancellare la board e i suoi dati dall'app in qualsiasi momento.
    *   Il backend salva id di account Atlassian (autori, attori, assegnatari): li segnala periodicamente all'API di reporting dei dati personali di Atlassian e cancella o anonimizza quelli degli account chiusi.
    *   La pagina dell'app dichiara gli egress (backend, OpenRouter, fornitore di embedding) e i dati conservati.
*   **Costi e latenza.** Obiettivo: replay del progetto demo completo sotto i 10 minuti, e costo modelli del replay sotto 2 USD. Il report di valutazione misura costo e latenza per evento. Tetto di spesa giornaliero per installazione e tetto globale (D18).
*   **Disponibilità durante il giudizio.** Il container si sospende quando non riceve richieste e si risveglia alla prima, con qualche secondo di attesa (deviazione D22); Fly lo riavvia se il controllo di salute fallisce. Un servizio esterno di uptime controlla `GET /health/budget` ogni 120 minuti fino alla fine del giudizio e manda una mail all'autore se il backend non risponde o se la spesa del giorno supera metà del tetto (deviazione D25). Un controllo più frequente terrebbe sempre accesi macchina e database. Deploy bloccati e backup come in D26.
*   **Limiti di scala.** Progettato per una board per sito, fino a circa 500 decisioni e 10.000 eventi per board (stime, non misurate). Oltre servono un indice vettoriale, un worker separato e più macchine; la prima versione non li prevede.
*   **Rilascio.** Ambiente Forge `development` per lo sviluppo, `production` per i giudici. Backend con due app Fly (`helmuth-dev`, `helmuth-prod`) e due branch Neon. Le migrazioni Alembic si applicano prima del deploy, e si torna indietro con `alembic downgrade -1` e il deploy dell'immagine precedente.

## Appendice: strategia per Codegeist

Questa appendice non fa parte della specifica: serve alla consegna e al video.

### Lettura da giudice

Autovalutazione dell'autore, non verificata: se consegnato funzionante, il progetto vale circa 8/10 sui criteri di Codegeist; il rischio principale è il tempo, non l'idea.

| Criterio (20% ciascuno) | Voto | Punto forte, se consegnato | Rischio |
| --- | --- | --- | --- |
| Implementazione tecnica | 8 | Pipeline reale su tre fonti, NLI con il giudice, TWG nel percorso critico, valutazione con verità nota su dati non usati per tarare | Dati sintetici e backend esterno possono sembrare una demo preparata |
| Design | 9 | Board visiva, diversa dalle app Atlassian che conosciamo | Rifinitura nella Custom UI, tema scuro, coerenza con l'interfaccia Atlassian |
| Impatto potenziale | 7 | Documentazione che invecchia: problema diffuso nei team software | Pubblico da rendere nitido; serve una spec iniziale per partire |
| Innovazione | 8 | Drift a livello di singola decisione, dinamica di popolazione visiva, prevenzione via Rovo | L'NLI va spiegata in una frase |
| Presentazione | 8 | Il tasto play si presta al video | Cinque minuti per problema, demo e tecnica |

**Mosse per alzare i voti**

1. **Prova dal vivo nel video**: una issue commentata o una PR aperta durante la registrazione, poi «Aggiorna» e la pedina che cambia stato.
2. **Un personaggio e un numero**: il tech lead che riapre la spec dopo tre mesi; «X decisioni su N non erano più vere», dalla valutazione sul progetto demo, detto nel video come dato di un progetto sintetico.
3. **Teamwork Graph essenziale**: perimetro e raggruppamento degli eventi ricavati dal grafo sul nostro sito di sviluppo, mostrati nel video (G8).
4. **Chiusura sulla prevenzione**: `check_against_spec` chiamata da Rovo mentre qualcuno scrive una issue.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

Monorepo con cinque cartelle: `forge-app/` (TypeScript), `backend/` (Python), `demo/` (script `seed.py` per il nostro sito di sviluppo), `eval/` (valutazione), `fixtures/` (casi condivisi tra i test Python e TypeScript). Librerie e strumenti:
*   **Python:** 3.12 con `uv`; `backend/` è un pacchetto installabile (`helmuth`, build con `hatchling`). FastAPI con `uvicorn`, SQLAlchemy Core (motore asincrono) con Alembic, `psycopg[binary]` 3, `pgvector`, `pydantic` v2 e `pydantic-settings`, `httpx`, SDK `openai`, `pyjwt[crypto]`, `cryptography` (Fernet), `pyyaml`, pacchetto MCP ufficiale `mcp`. Strumenti: `pytest`, `pytest-asyncio`, `pytest-cov`, `testcontainers[postgres]`, `ruff`, `mypy`. Le versioni si fissano in `uv.lock`.
*   **Frontend:** Vite, React 18, TypeScript, `@forge/bridge`, `vitest`, `@testing-library/react`, `eslint`, `openapi-typescript`. Il trascinamento usa il drag and drop nativo di HTML5, senza librerie. Le versioni si fissano in `package-lock.json`.
*   **`demo/` ed `eval/`** non hanno un progetto proprio: si lanciano da `backend/` con `uv run python ../demo/seed.py` e `uv run python ../eval/run_eval.py`, e importano il pacchetto `helmuth`.

Gli errori di tutte le API hanno la forma `{"error": <codice>, "message": <testo>, "detail": <oggetto o null>}`. Il client decide sul campo `error`, non solo sullo stato HTTP. `detail` porta i dati che servono a riprendere: per `stale_seq` la transizione aggiornata, nella stessa forma di `GET /api/transitions/pending`; per `validation_error` l'elenco dei campi non validi; negli altri casi è `null`. Un gestore delle eccezioni di FastAPI converte in questa forma anche gli errori di validazione di pydantic e le eccezioni non gestite.

| Stato | `error` | Quando |
| :---- | :------ | :----- |
| 400 | `invalid_repo_token` | il token del repository non legge il repository indicato (`setup/repository/verify`, `setup/board`) |
| 401 | `invalid_fit`, `invalid_mcp_token` | FIT o token MCP non validi o revocati |
| 403 | `forbidden` | permesso mancante (creazione o revoca di token MCP e `DELETE /api/board` senza `ADMINISTER_PROJECTS`, scrittura rifiutata da Confluence o Jira) |
| 404 | `not_found`, `no_board` | oggetto assente o di un altro tenant; endpoint che richiede una board quando non c'è |
| 409 | `board_exists` | seconda board per la stessa installazione |
| 409 | `stale_seq` | conferma su una transizione cambiata dopo che l'utente l'ha vista |
| 409 | `stale_page_version` | pagina Confluence cambiata dopo l'anteprima |
| 409 | `invalid_state` | operazione non ammessa nello stato attuale: revisione della baseline su una board già attiva, revisione di una transizione che non è l'ultima della sua decisione, anteprima su una transizione ancora provvisoria, `execute` su un'anteprima `executed` o `discarded` (su `external_done` l'esecuzione completa i fatti senza riscrivere fuori), `refresh` su una board in bozza |
| 409 | `position_taken` | nuova tile in una posizione già occupata |
| 409 | `action_unavailable` | azione di riallineamento non disponibile per la decisione (tabella in file 34) |
| 422 | `validation_error` | corpo o parametri non validi, compresa una tile fuori dal piano (distanza esagonale dal centro maggiore di 12; il piano non ha bordi visibili, il limite evita solo valori assurdi: D27) |
| 429 | `budget_exceeded` | tetto di spesa raggiunto (D18); `detail.limit` dice quale: `tenant` (il sito) o `global` (tutti i siti), T29 |
| 429 | `demo_daily_limit` | secondo caricamento demo nello stesso giorno UTC |
| 500 | `internal_error` | errore non previsto; il testo non contiene dati della richiesta |
| 502 | `upstream_error` | Jira, Confluence, Bitbucket o il fornitore dei modelli hanno risposto con un errore dopo i tentativi previsti |

Controllano il tetto di spesa prima di partire, e rispondono 429 `budget_exceeded` se è raggiunto: `POST /api/setup/demo`, `POST /api/baseline/extract`, `POST /api/refresh`, `POST /api/realign/preview` con `kind: update_spec`, `GET /api/issue-check`, l'action Rovo e la funzione MCP `check_against_spec`. Le letture senza modelli non lo controllano. Gli embedding ricalcolati dopo una revisione o un'esecuzione (`refresh_embeddings`) si addebitano ma non si controllano prima, perché la scrittura è già avvenuta.

Nelle richieste sincrone (anteprima di `update_spec`, `issue-check`, Rovo e MCP `check_against_spec`) le chiamate ai modelli fanno al massimo un nuovo tentativo e hanno una scadenza complessiva di 12 secondi (deviazione D3: dalla pagina una risposta dopo 10 secondi arriva, una dopo 20 no), sotto il timeout di Forge Remote: oltre, l'API risponde 502 `upstream_error`. La politica più lunga del file 24 vale solo nei job.

Un «Aggiorna» o un'estrazione con un job dello stesso tipo già in corso non è un errore: risponde 200 con l'id del job in corso.

I tipi condivisi passano dallo schema OpenAPI che FastAPI genera. La UI ne ricava i tipi TypeScript con `openapi-typescript`, e i file generati sono versionati.

### Event store: tipi di fatto

Ogni riga di `events` ha `id` (UUID), `seq` (intero crescente per board, ordine totale della timeline: `eventstore.append` lo prende con `UPDATE boards SET last_seq = last_seq + n … RETURNING last_seq` nella stessa transazione, che blocca la riga della board e mette in fila le scritture concorrenti), `tenant_id`, `board_id`, `type`, `decision_id` (può essere nullo), `occurred_at`, `recorded_at`, `payload` (JSON), `actor` (`system` oppure l'id dell'utente Atlassian).

- `occurred_at` è la data del fatto originale per i fatti nati da un evento delle fonti (`transition_proposed`, `evidence_added`, `evidence_attached`, `decision_created` con `origin: emerged`, `first_contact`): per un cambiamento con più eventi è la data dell'evento più recente del cambiamento. I fatti scritti prima della conferma (`board_created`, `tile_created` della bozza) hanno `occurred_at = recorded_at`, perché `time_zero` non esiste ancora; `decision_created` con `origin: baseline` e `baseline_confirmed` hanno `occurred_at = time_zero`. La timeline parte da `baseline_confirmed`: `projection.steps` raccoglie i fatti con `seq` fino a quello di `baseline_confirmed` in un unico passo 0, datato `time_zero`, così le barre per giorno partono dal tempo zero. Per i fatti nati da un'azione nell'app dopo la baseline (revisioni, spostamenti, tile, riallineamenti) vale `recorded_at`.
- La timeline segue `seq`, l'ordine di scrittura, che è lo stesso con cui si aggiorna la proiezione di oggi: l'ultimo passo coincide sempre con la board di oggi. Le barre per giorno raggruppano i passi per `occurred_at`. Il primo replay scrive i fatti storici in ordine di `occurred_at`, quindi per lo storico i due ordini coincidono.
- L'id di una transizione è l'`id` dell'evento `transition_proposed`. Una transizione è «aperta» finché non ha un `transition_reviewed`. Una decisione ha al massimo una transizione aperta: prove nuove sulla stessa decisione la aggiornano con `evidence_added`.
- **Insieme delle prove.** `aggregation.next_state` riceve `from_state` della transizione aperta e tutte le prove dei suoi fatti (`transition_proposed` ed `evidence_added`), ordinate per `occurred_at` e poi per `seq`. Le prove di transizioni già riviste non entrano: dopo una revisione, una prova nuova apre una transizione nuova che parte dallo stato rivisto (confermato o corretto).
- **Ritorno allo stato di partenza.** Se il `to_state` ricalcolato è uguale a `from_state` e non c'è `new_tile_id` (per esempio una contestazione chiusa senza cambiamenti), nello stesso `append` si scrive un `transition_reviewed` con `outcome: confirmed` e `actor: system`: non c'è nulla da far confermare. Non si salva un esempio etichettato.
- **Revisione di una transizione vecchia.** Si può rivedere solo l'ultima transizione di una decisione. Se la decisione ha una transizione più recente, aperta o chiusa, `review` risponde 409 `invalid_state`.
- Ogni prova (`evidence[]`) ha: `source`, `ref` (nel formato di `link_map`, es. `jira:issue:DEMO-12`), `url`, `excerpt`, `occurred_at`, `nli`, `adds_detail`, `proposes_alternative`, `committed`, `confidence`, `raw_event_ids`. Sono gli ingressi di `aggregation.next_state`.
- Ogni tipo della tabella è un membro distinto dell'unione `Fact`; le righe che elencano più tipi separati da «/» sono tipi distinti con lo stesso payload.

| `type` | Payload principale | Effetto sulla proiezione |
| :----- | :----------------- | :----------------------- |
| `board_created` | `jira_project_key`, repository (`workspace`, `slug`) o `demo: true` | crea la board in bozza. Si scrive nella stessa transazione della riga di `boards`: da `POST /api/setup/board`, oppure dal passo 4 di `load_demo` (creazione della board). `time_zero` non c'è ancora: lo fissa `build_baseline` e lo porta `baseline_confirmed` |
| `tile_created` / `tile_deleted` | oggetto tile / `tile_id` | aggiunge la tile / la marca cancellata, sposta le pedine in `other` e ne marca `needs_reassign`; le transizioni aperte che proponevano quella tile perdono `new_tile_id` (e la decisione `pending_tile_id`), e la decisione prende `needs_reassign`. Su una board in bozza le `draft_decisions` di quella tile passano a `tile_id` nullo («Altro»). Le tile iniziali sono `tile_created` scritti subito dopo `board_created`, nella stessa transazione |
| `tile_moved` | `moves[]` con `tile_id`, `q`, `r` (una mossa, o due per uno scambio) | cambia il punto d'origine delle tile; le pedine restano nella loro tile e nei loro slot (D27) |
| `decision_created` | oggetto decisione (vedi «Schema della decisione») | aggiunge la pedina nel primo slot libero della tile |
| `baseline_confirmed` | numero di decisioni, `time_zero` | chiude la bozza: `boards.status` passa ad `active` |
| `transition_proposed` | `from_state` (per una decisione `emerged` vale `null`), `to_state`, `relation`, `new_statement`, `new_tile_id`, `evidence[]` (`source`, `ref`, `url`, `excerpt`, `occurred_at`), `confidence`, `change_id`, `rationale` | stato provvisorio sulla pedina |
| `evidence_added` | `transition_id`, `evidence[]` | aggiunge prove a una transizione aperta (regola «Una decisione, più eventi») e ricalcola `to_state` con l'aggregazione |
| `evidence_attached` | `decision_id`, `evidence[]` | prove `confirms` o `details` su una decisione senza transizione aperta: nessun cambio di stato e nessun «da confermare», solo cronologia e primo contatto |
| `transition_reviewed` | `transition_id`, `decision_id`, `outcome` (`confirmed` o `corrected`); con `confirmed` anche `confirmed_state` e `new_statement` (stato e testo resi definitivi, copiati dall'ultimo fatto della transizione, così la proiezione resta pura); per una `emerged` tolta dalla board `dismissed_at` (deviazione D11); `corrected_state`, `corrected_statement`, `corrected_tile_id` (solo se `corrected`; tutti e tre obbligatori, la UI li precompila con i valori proposti; `corrected_tile_id` nullo vuol dire «Altro») | rende definitivo lo stato. Rifiutare una proposta sbagliata è una correzione con `corrected_state` uguale a `from_state`; per una decisione `emerged` la correzione con `corrected_state: null` la toglie dalla board (`decisions.dismissed_at`) e la lascia nella cronologia. Se `new_tile_id` è valorizzato, la conferma sposta la pedina con un `decision_moved` (`manual: false`) nella stessa transazione. Con `superseded` la stessa pedina prende `new_statement`; se cambia tile si sposta e lo slot d'origine mostra una rovina (D19). Una correzione che cambia tile scrive un `decision_moved` con `manual: true`, senza rovina; una correzione che riporta la decisione a `confirmed` toglie la rovina (`ruin_tile_id`, `ruin_slot`). Una transizione già confermata si può rivedere di nuovo con lo stesso endpoint, se è l'ultima della decisione: per annullare una sostituzione confermata l'utente corregge con lo stato e il testo di partenza, che la UI precompila da `from_state` e dal testo precedente. Svuota `open_transition_id`, `pending_state` e `pending_tile_id` |
| `decision_moved` | `from_tile`, `to_tile`, `manual` (vero o falso) | cambia tile e slot |
| `first_contact` | `decision_id`, `date`, `refs[]` | segna il primo contatto |
| `baseline_updated` | `decision_id`, nuovo testo, `new_quote` (testo del blocco scritto nella pagina), `document_ref`, versione del documento; `apply` aggiorna `spec_statement`, `quote` e la versione in `source`, così un riallineamento successivo ritrova il blocco | aggiorna il testo nella spec della decisione senza drift (scritto solo da «aggiorna la spec», D21) |
| `realignment_previewed` / `realignment_executed` / `realignment_stale` | `preview_id`, `transition_id`, `kind`, anteprima, riferimento creato (id esterno e versione), `reason` (solo `accept`) | cronologia della pedina. `realignment_executed` con `kind: accept` o `update_spec` applica D19 e D21: una decisione `superseded` o `new` torna `confirmed` con il testo nuovo (con `update_spec` anche `spec_statement` prende il testo nuovo, tramite il `baseline_updated` della stessa transazione); una `abandoned` resta tale con `accepted_at` valorizzato; in tutti i casi la decisione esce dal drift. Una `challenged` accettata resta `challenged` con `accepted_at` valorizzato, ed esce dal drift. Con `kind: open_ticket` lo stato non cambia: la decisione resta in drift con il ticket nella cronologia, finché l'utente non accetta oppure una transizione successiva, confermata o corretta, non la riporta a `confirmed`. `realignment_stale` lo scrive `confirm_transition` (file 33) quando rivede una transizione che ha già un `realignment_executed` |

Rispetto al v0 lo schema cambia in due punti: `layout {x, y}` diventa `slot` (indice nella griglia della tile, che passa da 5 a 10 slot e oltre), e `new_category` diventa `new_tile_id`. La posizione della tile sulla griglia esagonale non è uno slot: sono le coordinate assiali `q` ed `r`, con `(0,0)` al centro.

**Effetti sulla proiezione non scritti come fatto.** `apply` mantiene anche: `pending_state` e `pending_tile_id` (tile proposta dalla transizione aperta, mostrata sulla panchina) a ogni `transition_proposed` ed `evidence_added`; `needs_reassign`, che si accende con `tile_deleted` e si spegne con il `transition_proposed` di `reassign_tiles` o con un `decision_moved`; `embedding` a `NULL` quando cambia `statement` (vedi «Embedding» nel file 23).

### API del backend (prefisso `/api`, autenticazione FIT)

La colonna «Router» indica il file di `backend/helmuth/api/` che gestisce la rotta (file 35).

| Metodo e percorso | Router | Uso |
| :---------------- | :----- | :-- |
| `GET /api/board?projectKey=` | `board.py` | `projectKey` è la chiave del progetto da cui si apre la pagina (`view.getContext()`). Ogni risposta, anche `none` e `draft`, porta `job`: l'ultimo job del tenant (`id`, `type`, `status`, `error`), cercato per `tenant_id` perché `load_demo` non ha `board_id`; nullo se non ce ne sono. Senza board: `{"status": "none", "board_project_key": null}`. Se la board esiste in un altro progetto: `{"status": "other_project", "board_project_key": <chiave>}`, e la pagina mostra il rimando. Con la board in bozza: `status: draft`, `board` e `tiles[]`, senza passi. Con la board attiva: `status: active`, `board` (`id`, `status`, `is_demo`, `jira_project_key`, `repository`, `time_zero`, `last_refresh_at`, `budget_exceeded`, `spec_title`: titolo del primo documento Confluence della spec, nullo se manca, deviazione D18; `spec_writable`: valore di `CONFLUENCE_WRITE_ENABLED`, così il pannello nasconde «aggiorna la spec» quando Confluence è in sola lettura, T13), `budget` (in ogni risposta, anche `none` e `other_project`, T29: `tenant_limit_usd`, `global_limit_usd`, `tenant_spent_usd` del solo sito, `exhausted` = `tenant`, `global` o null, `resets_at` = prossima mezzanotte UTC; nessun importo della spesa globale), `tiles[]` (solo le tile vive, con `q` e `r`; le tile cancellate restano nei `changed_tiles` dei passi, deviazione D19 del file dei ticket), `decisions[]` (le colonne di `decisions` tranne `embedding`), `pending_count`, `steps[]`. Ogni passo ha `seq`, `type`, `occurred_at`, `changed_decisions[]` e `changed_tiles[]` con il loro stato dopo il fatto (file 8). |
| `POST /api/setup/repository/verify` | `setup.py` | Corpo: `repository_url`, `token`. Verifica il token leggendo il repository dall'API Bitbucket e restituisce `workspace`, `slug` e nome del repository. Non salva nulla: il token si salva solo con `POST /api/setup/board` (D6). Token non valido: 400 `invalid_repo_token`. |
| `GET /api/setup/confluence-spaces` | `setup.py` | Spazi Confluence del sito (`key`, `name`), per la scelta del caricamento demo. |
| `POST /api/setup/demo` | `setup.py` | Corpo: `jira_project_key`, `confluence_space_key`. Controlla prima di accodare: 409 `board_exists` se c'è già una board, 429 `demo_daily_limit` se `tenants.demo_loaded_on` è oggi (UTC), 429 `budget_exceeded`. Poi scrive `tenants.demo_loaded_on`, accoda `load_demo` (D17) e restituisce `job_id`. |
| `POST /api/setup/board` | `setup.py` | Corpo: `jira_project_key`, `repository_url` e `token` (verificati di nuovo e salvati: `repo_workspace`, `repo_slug`, `repo_token_encrypted` nella stessa riga della board), `tiles[]` (`title`, `description`, `biome`, `pawn_set`, `color`, `q`, `r`, `sources`: `confluence_pages[]`, `jira_epics[]`, `jira_components[]`, `jira_labels[]`, `repo_paths[]`), `spec_documents[]` (`kind`, `ref`). In una transazione scrive la riga della board in bozza, `board_created` e un `tile_created` per tile. Risponde `board_id`. Una sola board per installazione: una seconda chiamata risponde 409 `board_exists`. |
| `DELETE /api/board` | `board.py` | Cancella la board e tutti i suoi dati nel backend (non tocca Jira e Confluence). Richiede `ADMINISTER_PROJECTS`. Il limite giornaliero del demo resta, perché sta in `tenants`. |
| `GET /api/setup/suggested-docs` | `setup.py` | Pagine collegate alle epiche, dal Teamwork Graph (`twg.py`). Risposta: `pages[]` (`id`, `title`, `url`). Se il Teamwork Graph non risponde: `pages: []`. |
| `POST /api/tiles` / `DELETE /api/tiles/{id}` | `tiles.py` | Crea (corpo: un elemento di `tiles[]` di `setup/board`; scrive `tile_created`; risponde la tile) o cancella una tile (scrive `tile_deleted` e, con la board attiva, accoda `reassign_tiles`; risponde `job_id`, nullo in bozza). Posizione occupata: 409 `position_taken`; fuori dal piano: 422. |
| `POST /api/tiles/{id}/move` | `tiles.py` | Corpo: `q`, `r`. Solo con la board attiva o in bozza e sulla board di oggi. Se il punto è libero scrive `tile_moved` con una mossa; se è il punto d'origine di un'altra tile vive, scrive un solo `tile_moved` con le due mosse (scambio). Risponde il passo (`BoardStep`). Tile cancellata o inesistente: 404; fuori dal piano: 422 (D27). |
| `GET /api/sources/search?kind=&q=&path=` | `sources.py` | `kind`: `confluence_pages`, `jira_epics`, `jira_components`, `jira_labels`, `repo_paths` oppure `link`. Con `q` di almeno 2 caratteri cerca (Confluence per titolo con CQL, epiche per JQL nel progetto della board, componenti del progetto, label di tutto il sito perché Jira non le elenca per progetto (deviazione D20 del file dei ticket), file e cartelle del repository sul ramo principale); con `q` vuoto è «Browse» (pagine Confluence aggiornate di recente, tutte le epiche, componenti e label, contenuto della cartella `path` del repository). Con `kind: link` riconosce l'URL in `q` e risponde al massimo un elemento. Risponde `items[]` con `group` (chiave di `sources`), `value` (testo salvato nella tile), `label` e `folder` (solo per il repository), al massimo 10. Tipo non valido: 422 `validation_error`; fonte che risponde con un errore: 502 `upstream_error` (D28). |
| `POST /api/baseline/extract` | `baseline.py` | Avvia il job `build_baseline` e restituisce `job_id`. Solo con la board in bozza, altrimenti 409 `invalid_state`. |
| `GET /api/baseline/draft` | `baseline.py` | `items[]`: `draft_id`, decisione, `tile_id`, `status`, citazione, testo del chunk, `section_path`, `quote_start`, `quote_end`. |
| `POST /api/baseline/review` | `baseline.py` | Corpo: `items[]` con `draft_id`, `action` (`accept`, `discard`, `move`), `tile_id` (solo `move`), più `confirm` (vero o falso). Con `confirm: true` le bozze ancora `pending` (non elencate o senza azione) valgono come accettate, e la UI lo dice prima della conferma («N non riviste saranno accettate»); poi scrive `decision_created` per le decisioni accettate, `baseline_confirmed`, e avvia il job `replay`. Con la board già attiva: 409 `invalid_state`. Risponde `{"job_id": <id o null>}`. |
| `POST /api/refresh` | `jobs.py` | Avvia il job `replay` («Aggiorna») e restituisce `job_id`. Richiede una board `active`: senza board 404 `no_board`, in bozza 409 `invalid_state`. |
| `GET /api/jobs/{id}` | `jobs.py` | `id`, `type`, `status`, `phase`, `progress`, `error`, `result` (per esempio gli avvisi di `load_demo`). |
| `POST /api/decisions/{id}/move` | `decisions.py` | Spostamento manuale. Corpo: `tile_id` (nullo per «Altro»). Scrive `decision_moved` (`manual: true`) e un esempio etichettato di tipo `tile`; risponde il passo nuovo. |
| `GET /api/decisions/{id}/history` | `decisions.py` | Cronologia della pedina: risultato di `get_decision_history` (file 33), più le anteprime `pending` della decisione. |
| `GET /api/transitions/pending` | `transitions.py` | Risultato di `list_pending_transitions` (file 33). |
| `POST /api/transitions/{id}/review` | `transitions.py` | Conferma o correzione. Corpo: `outcome`, `expected_seq` (il `seq` dell'ultimo fatto della transizione che l'utente ha visto), e per `corrected` `state`, `statement`, `tile_id`. I campi del corpo diventano `corrected_*` nel fatto. Se nel frattempo è arrivato un `evidence_added`, risponde 409 `stale_seq` con la transizione aggiornata in `detail`. Risponde i passi nuovi (`steps[]`). |
| `POST /api/realign/preview` | `realign.py` | Corpo: `kind` (`update_spec`, `open_ticket`, `accept`), `decision_id`, `transition_id`, `reason` (solo `accept`). Risponde `preview_id`, `kind`, `suggested` (vero se è l'azione suggerita) e `body`: per `update_spec` `page_id`, `page_title`, `page_version`, `old_block`, `new_text`, `diff[]` (righe con `op`: `equal`, `delete`, `insert`, e `text`), `model_generated: true` e `drops_formatting` (vero se il blocco da sostituire contiene link o formattazione che il testo nuovo, senza markup, non conserva: il pannello lo avvisa, T13); per `open_ticket` `project_key`, `issue_type`, `summary`, `description`, `labels`, `assignee_account_id` (o null), `assignee_name`; per `accept` `reason`. Azione non disponibile: 409 `action_unavailable` con il motivo. |
| `GET /api/realign/{preview_id}` | `realign.py` | Rilegge un'anteprima, nella stessa forma della risposta di `preview`, più `status`. |
| `POST /api/realign/{preview_id}/execute` | `realign.py` | Nessun corpo. Scrive con il token dell'utente (D23). Risponde `status: executed`, `external_ref`, `external_url`, `external_version` (intero, la versione della pagina scritta; null per `accept` e `open_ticket`) e i passi nuovi (`steps[]`). Se la scrittura esterna riesce e quella nel backend no, risponde 502 `upstream_error` con `detail.status: external_done`: un nuovo `execute` completa i fatti. |
| `GET /api/mcp-tokens` / `POST /api/mcp-tokens` / `DELETE /api/mcp-tokens/{id}` | `mcp_tokens.py` | Elenco (`id`, `label`, `last_used_at`, `revoked_at`), creazione (corpo `label`, risposta con `token` mostrato una sola volta) e revoca dei token MCP. Creazione e revoca richiedono il permesso `ADMINISTER_PROJECTS` sul progetto della board, controllato con `GET /rest/api/3/mypermissions` e il token dell'utente (D23). |
| `GET /api/issue-check?issueKey=` | `issue_check.py` | Esito di `check_against_spec` per il pannello della issue, solo nel progetto della board, in cache per `(board, issue_key, issue_updated, baseline_seq)` (D13, D18). Risposta 200 con `status`: `contradiction`, `consistent`, `other_project` (la issue non è nel progetto della board) o `no_board` (il sito non ha una board); con `contradiction` `decision` (`id`, `statement`, `quote`, `section`, `board_url`) e `confidence`. |
| `POST /rovo/<action>` | `rovo.py` | Un percorso per ciascuna delle quattro action Rovo (es. `/rovo/check_against_spec`). Legge gli input dal payload che Forge passa all'endpoint dell'action (forma esatta verificata al giorno 1) e risponde un oggetto JSON con `summary` (testo breve in inglese che l'agente può citare) e `items[]`, gli stessi oggetti della funzione di `services/drift.py` (file 33). |
| `POST /forge/uninstalled` | `lifecycle.py` | Evento di disinstallazione: cancella tutti i dati del tenant. |
| `/mcp` | `mcp/server.py` | Server MCP in streamable HTTP, autenticato con `Bearer` e token MCP (file 36). |
| `GET /health` | `health.py` | Controllo di disponibilità, usato da Fly per il riavvio e dal servizio di uptime esterno. |
| `GET /health/budget` | `health.py` | Risponde 200 con `ok` finché la spesa globale del giorno (UTC) è sotto metà del tetto, poi 200 con `warning`; non espone importi. Il servizio di uptime lo controlla con una verifica di parola chiave e manda la mail all'autore (D18). |

**Link alla board.** `board_url` è `<site_url>/jira/software/projects/<jira_project_key>/apps/<app_id>/<environment_id>?decision=<id>`, con `app_id` ed `environment_id` presi dal FIT della prima chiamata e salvati in `tenants`. La pagina legge `decision` dalla query string di `extension.location`, l'URL completo che `view.getContext()` di `@forge/bridge` restituisce (verificato al giorno 1; il parametro non è nel FIT), e apre il pannello di quella pedina.

### Target Files to Create/Modify

#### Radice

##### 1. `README.md` (Create)
*   **Type / Scope**: Istruzioni per i giudici Codegeist e per lo sviluppo.
*   **Proposed Changes**: Installazione dal link sul sito, «Carica progetto demo» con la scelta dello spazio Confluence, conferma della baseline, uso di «Aggiorna», generazione del token MCP. Collegamento di un repository vero con URL e token in sola lettura. Sezione sviluppo con i comandi del Verification Plan e con `seed.py` per il sito di sviluppo. Il regolamento Codegeist chiede istruzioni per ogni passo di configurazione: è l'unico markdown di prodotto fuori da `docs/`, ammesso esplicitamente dalle regole di `CLAUDE.md`. Contiene il link di installazione di produzione (fase 11).

##### 2. `.gitignore` (Modify)
*   **Type / Scope**: Configurazione.
*   **Proposed Changes**: Aggiunge `node_modules/`, `dist/`, `.venv/`, `__pycache__/`, `.env`, `eval/results/`.

#### App Forge (`forge-app/`)

##### 3. `forge-app/manifest.yml` (Create)
*   **Type / Scope**: Manifest Forge.
*   **Proposed Changes**:
    *   Blocco `app:` con `id` restituito da `forge register` e `runtime.name: nodejs22.x`. Gli scope stanno sotto `permissions.scopes`.
    *   Modulo `jira:projectPage` «Helmuth» con risorsa Custom UI `static/board/dist` e `resolver: { endpoint: helmuth-api }`: è il legame modulo → endpoint → remote che `invokeRemote` di `@forge/bridge` usa.
    *   `remotes`: `helmuth-backend` con `baseUrl` del backend, `operations: [compute, storage]` (dichiarazione dei dati che escono) e `storage.inScopeEUD: true`, che `forge lint` richiede con `storage`: il backend salva contenuti di Jira e Confluence e id di account, quindi niente data residency (coerente con i Non-Goals). `invokeRemote` accetta un `path` completo con un endpoint senza `route.path` (verificato al giorno 1). `baseUrl` non ha valori per ambiente (solo una stringa o una mappa per regione): `forge deploy -e production` usa una copia del manifest con l'URL di produzione, generata dallo script `deploy` (T21).
    *   `endpoint` `helmuth-api` con `remote: helmuth-backend`, senza `route.path` (la UI passa il percorso completo `/api/...` a `invokeRemote`), con `appSystemToken` e `appUserToken` abilitati.
    *   Modulo `preUninstall` (`key: helmuth-pre-uninstall`) legato all'endpoint `helmuth-uninstalled` (`route.path: /forge/uninstalled`, con `appSystemToken`), deviazione D2. Un evento dopo la disinstallazione non esiste in Forge (FRGE-1246), e lo schema del manifest non controlla i nomi degli eventi dei `trigger`. Al giorno 1 il backend ha ricevuto `POST /forge/uninstalled` con FIT valido, `app.installation.id` e corpo `{}`.
    *   Modulo `jira:issuePanel` «Helmuth» con risorsa Custom UI `static/issue-panel/dist` e `resolver: { endpoint: helmuth-api }` (D13).
    *   Modulo `confluence:spacePage` con `title: Helmuth`, `route: helmuth` e risorsa Custom UI `static/space-link`, perché l'installazione copra anche Confluence (D25).
    *   Quattro moduli `action` (il nome Forge del modulo delle action Rovo; `rovo:action` è rifiutato da `forge lint`, deviazione D15), uno per action, tutti con `actionVerb: GET`, descrizione in testo semplice, `inputs` e un `endpoint` proprio (`helmuth-rovo-<action>`, `remote: helmuth-backend`, `route.path: /rovo/<action>`, con `appSystemToken`). Input: `get_drift_summary(since: data ISO)`, `get_decision_history(decision_id)`, `check_against_spec(text)`, `list_pending_transitions()`.
    *   `rovo:agent` «Helmuth» con prompt in inglese che elenca le quattro action per chiave.
    *   Scope: `read:jira-work`, `write:jira-work`, `read:jira-user`, `read:page:confluence`, `write:page:confluence`, `read:space:confluence`, `read:app-system-token`, `read:app-user-token`. Il token dell'utente serve al Teamwork Graph e alle scritture di riallineamento (D23). Per le proprietà delle pagine si aggiungono `read:content.property:confluence` e `write:content.property:confluence`, che bastano (verificato al giorno 1). Scope del Teamwork Graph: `read:graph:issue:jira` e `read:graph:page:confluence`, più quelli dei tipi attraversati in T20 (uno per tipo di oggetto letto); ogni scope nuovo è un aggiornamento maggiore e chiede di nuovo il consenso sul sito. Nessuno scope Bitbucket: Bitbucket si legge con il token del repository (D6).

##### 4. `forge-app/package.json` (Create)
*   **Type / Scope**: Configurazione.
*   **Proposed Changes**: Script `build` (compila `static/board` e `static/issue-panel`; `static/space-link` è HTML statico senza build), `deploy` (esegue `build`, poi `forge deploy`), `lint` e `test` (eseguono quelli dei due progetti). Dipendenze di sviluppo della Forge CLI.

##### 5. `forge-app/static/board/package.json`, `vite.config.ts`, `tsconfig.json`, `index.html`, `eslint.config.js` (Create)
*   **Type / Scope**: Configurazione del frontend.
*   **Proposed Changes**: Build Vite in `dist/` con `base: './'`, come richiesto dalla Custom UI. Script `test` (vitest), `lint`, `gen:api` (`openapi-typescript ../../../backend/openapi.json -o src/api/schema.ts`), `check:api` (rigenera in un file temporaneo e fallisce se differisce da `src/api/schema.ts`). `vite.config.ts` permette la lettura di `../../../fixtures` (`server.fs.allow`) per i test.

##### 6. `forge-app/static/board/src/main.tsx`, `src/App.tsx` (Create)
*   **Type / Scope**: Componente radice.
*   **Proposed Changes**: Chiama `GET /api/board?projectKey=` con la chiave del contesto. Con `status: none` mostra `SetupWizard`; con `other_project` il rimando al progetto della board; con `draft` mostra `BaselineReview`; con `active` mostra `Board` con `PendingBanner`, `Timeline` e il pannello. Se il contesto porta il parametro `decision`, apre il pannello di quella pedina. Gestisce un job in corso (campo `job` della risposta, in qualsiasi stato) interrogando `GET /api/jobs/{id}` ogni 2 secondi. Nella fase 4 `Board`, `PendingBanner` e `Timeline` non esistono ancora: `App.tsx` mostra al loro posto l'elenco testuale delle decisioni, sostituito nelle fasi 7 e 9.

##### 7. `forge-app/static/board/src/api/client.ts`, `src/api/schema.ts` (Create)
*   **Type / Scope**: Accesso al backend.
*   **Proposed Changes**: Funzioni tipizzate per ogni endpoint `/api` della tabella API, costruite su `invokeRemote({ path: '/api/...', method, body })` di `@forge/bridge`, che raggiunge il remote tramite `resolver.endpoint` del modulo (file 3). Con uno stato diverso da 2xx la funzione lancia `ApiError` con `status`, `error`, `message` e `detail` del corpo. `schema.ts` è generato da OpenAPI.

##### 8. `forge-app/static/board/src/state/projection.ts` (Create)
*   **Type / Scope**: Stato della timeline lato client.
*   **Proposed Changes**: `stateAt(board, stepIndex) → BoardState`: parte dallo stato al tempo zero e applica, passo dopo passo, le pedine e tile cambiate che `GET /api/board` allega a ogni passo. Non contiene regole di dominio: la proiezione esiste solo in `backend/helmuth/domain/projection.py`. Lo slider sceglie `stepIndex` e il play lo incrementa.

##### 9. `forge-app/static/board/src/board/HexBoard.tsx`, `Tile.tsx`, `Pawn.tsx`, `EmptySlot.tsx`, `Bench.tsx` (Create)
*   **Type / Scope**: Board.
*   **Proposed Changes**:
    *   Piano esagonale senza bordi, con pan e zoom; ogni tile ha il punto d'origine nelle sue coordinate assiali `q`, `r` e si allarga di un esagono ogni 5 slot, spingendo le vicine (D27). La disposizione è una funzione pura di tile e slot, testabile da sola.
    *   Sulla panchina «Altro», una pedina con `pending_tile_id` mostra il riquadro «da confermare» e il titolo della tile proposta.
    *   La tile mostra bioma, meteo (in base al numero di decisioni in drift) e pedine negli slot.
    *   La pedina si disegna con sprite del set nel colore della tile, e lo stato si legge dall'aspetto (tabella in «Board e UX» del Riferimento di dominio). Le pedine provvisorie hanno il riquadro tratteggiato; le rovine stanno negli slot d'origine delle pedine sostituite che hanno cambiato tile.
    *   Trascinamento della pedina verso un'altra tile, che chiama `move`. «+» sugli spazi vuoti, X e rotellina sulla tile, modalità modifica per spostare le tile (`POST /api/tiles/{id}/move`). «Altro» come panchina.
    *   Animazione solo sulle pedine il cui stato cambia tra due passi.

##### 10. `forge-app/static/board/src/board/sprites/biomes.ts`, `pawns.ts`, `marks.ts`, `palette.ts` (Create)
*   **Type / Scope**: Asset grafici.
*   **Proposed Changes**: Gli sprite sono matrici di pixel in TypeScript disegnate su canvas, senza file immagine. `biomes.ts`: 8 biomi. `pawns.ts`: 5 set di pedine. `marks.ts`: rovina grigia (sprite grigio della pedina senza colore della tile), pixel d'accento (un pixel terracotta in alto a destra dello sprite), bordo d'accento e riquadro tratteggiato. `palette.ts`: inchiostro, avorio, blu notte, verde abete, viola, con il terracotta riservato al drift.

##### 11. `forge-app/static/board/src/setup/SetupWizard.tsx`, `TileEditor.tsx` (Create)
*   **Type / Scope**: Configurazione della board.
*   **Proposed Changes**:
    *   La chiave del progetto viene da `view.getContext()` di `@forge/bridge` (`extension.project.key`) e va nel corpo di `setup/demo` e `setup/board`.
    *   Primo passo con due scelte: «Carica progetto demo» (scelta dello spazio Confluence da `GET /api/setup/confluence-spaces`, poi `POST /api/setup/demo`; il job crea anche la board e avvia l'estrazione), oppure collegamento di un repository (URL e token di accesso al repository con i permessi «Repositories: Read» e «Pull requests: Read», che il wizard indica; verificati con `POST /api/setup/repository/verify`; il wizard li tiene in memoria e li invia con `POST /api/setup/board`, poi chiama subito `POST /api/baseline/extract`).
    *   Se `GET /api/board` indica una board in un altro progetto, la pagina mostra solo il rimando a quel progetto.
    *   Per un repository vero, due passi in più: tile (7 proposte modificabili prima della creazione, con editor di titolo, descrizione obbligatoria, bioma, set, colore e fonti) e documenti di specifica (proposti da `suggested-docs`, più URL di pagine e percorsi del repository).
    *   L'editor di una tile esistente si apre in sola lettura, con il pulsante di cancellazione.

##### 12. `forge-app/static/board/src/review/BaselineReview.tsx` (Create)
*   **Type / Scope**: Revisione della baseline.
*   **Proposed Changes**: Board in bozza. Per ogni pedina, accetta, scarta o sposta, con la citazione evidenziata nel chunk. Legge la bozza da `GET /api/baseline/draft`. Il pulsante «Conferma baseline» chiama `POST /api/baseline/review`. Se l'ultimo job `build_baseline` è fallito, mostra l'errore e il pulsante «Riprova l'estrazione», che chiama `POST /api/baseline/extract`.

##### 13. `forge-app/static/board/src/panel/PawnPanel.tsx`, `RealignPreview.tsx` (Create)
*   **Type / Scope**: Pannello della pedina.
*   **Proposed Changes**:
    *   Testo nella spec e testo attuale, cronologia dei fatti con prove linkate (`GET /api/decisions/{id}/history`), primo contatto.
    *   «Conferma» e «Correggi» sulle transizioni provvisorie, spostamento da tastiera. Con 409 `stale_seq` il pannello sostituisce la transizione con quella in `detail` e chiede di guardarla di nuovo.
    *   Le azioni di riallineamento disponibili per lo stato della decisione (tabella nel file 34), con quella suggerita in evidenza, solo se l'ultima transizione è stata rivista. `RealignPreview` mostra il diff del paragrafo, il testo del ticket con l'assegnatario, oppure il campo del motivo per «Accetta», e chiede conferma prima di `execute`.
    *   Avviso `realignment_stale` (D12).

##### 14. `forge-app/static/board/src/timeline/Timeline.tsx`, `src/pending/PendingBanner.tsx`, `src/settings/McpTokens.tsx` (Create)
*   **Type / Scope**: Timeline, contatore, token.
*   **Proposed Changes**:
    *   Slider a passi su tutti i fatti dal tempo zero (D9, D20), barre per giorno, play a 2 passi al secondo. Fuori da oggi la board è in sola lettura.
    *   Banner con il pulsante «Aggiorna», la data dell'ultimo aggiornamento, il contatore «N da confermare» (che filtra le pedine provvisorie) e l'avviso di tetto di spesa raggiunto.
    *   Gestione dei token MCP: genera (mostra il valore una volta sola), elenca, revoca. Pulsante «Cancella board» per gli amministratori del progetto (`DELETE /api/board`).

##### 14b. `forge-app/static/issue-panel/` — `package.json`, `vite.config.ts`, `tsconfig.json`, `eslint.config.js`, `index.html`, `src/main.tsx`, `src/IssuePanel.tsx`, `src/IssuePanel.test.tsx` (Create)
*   **Type / Scope**: Pannello della issue (D13).
*   **Proposed Changes**: Legge la chiave della issue dal contesto di `@forge/bridge` e chiama `GET /api/issue-check`. Mostra la decisione contraddetta con citazione, sezione e link alla board, oppure «consistent with the spec». Se il progetto non è quello della board mostra un invito ad aprire Helmuth nel progetto giusto. Riusa il client di `static/board/src/api` tramite l'alias `@board-api` definito in `vite.config.ts` e `tsconfig.json` (`paths`), con `server.fs.allow` sulla cartella del board. Script `build`, `test`, `lint`. I testi dell'interfaccia sono in inglese, come la demo. Test: i quattro stati (`contradiction`, `consistent`, `other_project`, `no_board`).

##### 14c. `forge-app/static/space-link/index.html` (Create)
*   **Type / Scope**: Modulo Confluence (D25).
*   **Proposed Changes**: Pagina HTML statica, senza script: una riga in inglese che dice di aprire Helmuth dalla barra laterale del progetto Jira. Non chiama il backend e non usa `@forge/bridge`.

##### 15. Test del frontend in `forge-app/static/board/src/`: `state/projection.test.ts`, `board/Pawn.test.tsx`, `board/HexBoard.test.tsx`, `timeline/Timeline.test.tsx`, `panel/RealignPreview.test.tsx`, `review/BaselineReview.test.tsx`, `setup/SetupWizard.test.tsx`, `pending/PendingBanner.test.tsx`, `settings/McpTokens.test.tsx`, `panel/PawnPanel.test.tsx` (Create)
*   **Type / Scope**: Test del frontend.
*   **Proposed Changes**:
    *   `projection.test.ts`: `stateAt` sui passi di `fixtures/board_steps.json` (passo 0, passo intermedio, ultimo passo, ritorno indietro).
    *   `Pawn.test.tsx`: un caso per ogni riga della tabella degli stati della pedina, più il riquadro provvisorio e l'abbandonata accettata.
    *   `HexBoard.test.tsx`: pedine negli slot senza sovrapposizioni, rovina nello slot d'origine, tile cancellata visibile solo nel passato, trascinamento che chiama `move`.
    *   `Timeline.test.tsx`: board in sola lettura fuori da oggi, play a 2 passi al secondo.
    *   `RealignPreview.test.tsx`: `execute` non parte senza conferma esplicita; «Accetta» richiede il motivo; «Aggiorna la spec» assente per decisioni da file del repository.
    *   `BaselineReview.test.tsx`: accetta, scarta, sposta e conferma inviano il corpo previsto; avviso delle bozze non riviste; «Riprova l'estrazione» dopo un job fallito.
    *   `SetupWizard.test.tsx`: il percorso demo chiama `POST /api/setup/demo`; il percorso repository chiama `extract` dopo `setup/board`; un ricaricamento con `job` di `load_demo` in corso mostra l'avanzamento invece del wizard; il percorso repository non mostra mai il token dopo il salvataggio.
    *   `PendingBanner.test.tsx`, `McpTokens.test.tsx`, `PawnPanel.test.tsx`: contatore e avviso di tetto, token mostrato una sola volta, avviso `realignment_stale`, 409 `stale_seq` che ricarica la transizione.

#### Backend (`backend/`)

##### 16. `backend/pyproject.toml`, `backend/uv.lock`, `backend/Dockerfile`, `backend/fly.toml`, `backend/.env.example` (Create)
*   **Type / Scope**: Build e deploy.
*   **Proposed Changes**:
    *   Dipendenze come sopra, configurazione di `ruff`, `mypy` e della copertura di `pytest-cov`.
    *   Dockerfile multi-stage `python:3.12-slim` con `uv sync --frozen --no-dev`, che copia anche `helmuth/demo/scenario.yaml` e lancia `uvicorn helmuth.main:app --host 0.0.0.0 --port 8080 --proxy-headers --forwarded-allow-ips="*"`.
    *   Un `fly.toml` per ambiente (deviazione D1). Produzione (`helmuth-prod`, T21): regione `fra` (Francoforte, la stessa del progetto Neon in `aws-eu-central-1`), file `fly.prod.toml`, 512 MB senza swap, `[http_service]` con `internal_port = 8080`, `auto_stop_machines = "suspend"`, `auto_start_machines = true` e `min_machines_running = 0` (deviazione D22). Sviluppo (`helmuth-dev`): 256 MB con 256 MB di swap, `auto_stop_machines = "stop"` e `min_machines_running = 0`, per restare nei 5 USD al mese inclusi nel piano Free di Fly (in sviluppo un job lungo si può interrompere). Entrambi con controllo su `/health`, e `[deploy]` con `release_command = "alembic upgrade head"` e `strategy = "immediate"`. Il primo deploy usa `fly deploy --ha=false` e poi `fly scale count 1`: worker e token in memoria vivono in un solo processo. Un deploy interrompe i job in fase di download, che chiedono di premere di nuovo «Aggiorna».
    *   Neon: piano gratuito anche per il progetto di produzione, con l'autosospensione attiva (deviazione D22; il ripristino a un istante ha la finestra del piano gratuito); endpoint diretto, non quello in pool, per evitare problemi con i prepared statement di `psycopg` 3.
    *   `.env.example` elenca, con i valori iniziali delle soglie da tarare: `DATABASE_URL`, `FORGE_APP_ID` (l'ARI dell'app, `ari:cloud:ecosystem::app/<uuid>`, usato come audience del FIT), `JUDGE_BASE_URL`, `JUDGE_MODEL`, `JUDGE_API_KEY`, `JUDGE_PRICE_IN`, `JUDGE_PRICE_OUT` (USD per milione di token), `EMBED_BASE_URL`, `EMBED_MODEL` (predefinito `openai/text-embedding-3-small`, il nome su OpenRouter, 1536 dimensioni), `EMBED_API_KEY`, `EMBED_PRICE`, `TOKEN_ENCRYPTION_KEY` (chiave Fernet del token del repository), `TILE_ASSIGN_HIGH=0.55`, `TILE_ASSIGN_LOW=0.1` (era 0,35: con `text-embedding-3-small` i coseni tra decisione e tile stanno tra 0,15 e 0,52, e 26 decisioni demo su 37 finivano in «Altro» senza passare dal giudice; deviazione D17), `DEDUPE_THRESHOLD=0.9`, `RETRIEVAL_TOP_K=8`, `NEW_DECISION_THRESHOLD=0.3` (coseno del candidato migliore), `GROUPING_WINDOW_DAYS=14`, `WORKER_CONCURRENCY=4`, `MODEL_CONCURRENCY=8`, `TENANT_DAILY_BUDGET_USD=0.5`, `GLOBAL_DAILY_BUDGET_USD=2` (deviazione D22), `PURGE_INACTIVE_ENABLED=false`, `CONFLUENCE_WRITE_ENABLED=true` (falso nel ripiego di D25: «aggiorna la spec» non è disponibile e la spec del demo entra come documento preparato). Con OpenRouter le risposte di chat ed embedding portano `usage.cost` in USD, che il tetto di spesa può usare al posto dei prezzi in configurazione (da decidere in T2). Giudice scelto al giorno 1: `google/gemini-3.1-flash-lite`, che regge lo schema stretto con `provider.data_collection: deny` e `require_parameters: true`; i modelli Anthropic e OpenAI non hanno endpoint con `deny`. I valori tarati da `eval/tune.py` si copiano a mano in `.env.example` (committato) e nei segreti Fly con `fly secrets import`.

##### 17. `backend/alembic.ini`, `backend/migrations/env.py`, `backend/migrations/versions/0001_initial.py` (Create)
*   **Type / Scope**: Schema del database.
*   **Proposed Changes**:
    *   Estensione `vector`. Tutte le tabelle hanno `id` (UUID) e `created_at`; tutte tranne `tenants` e `spend_global` hanno `tenant_id`, con chiave esterna verso `tenants`.
    *   Tabelle e colonne:
        *   `tenants`: `installation_id` (unico), `site_url`, `api_base_url`, `app_id` (uuid ricavato dall'ARI del FIT) ed `environment_id` (dal FIT), per i link alla board; `site_url` viene dal FIT (`context.siteUrl`, verificato al giorno 1), `last_seen_at` (ultima chiamata con FIT), `personal_data_reported_at`, `demo_loaded_on` (data UTC dell'ultimo caricamento demo; sta nel tenant perché sopravviva alla cancellazione della board).
        *   `boards`: `jira_project_key`, `status` (`draft`/`active`), `last_seq`, `is_demo`, `repo_workspace`, `repo_slug`, `repo_token_encrypted` (nullo per la board demo), `confluence_space_key`, `time_zero`, `last_refresh_at`. Indice unico su `tenant_id` (una board per installazione).
        *   `tiles`: `board_id`, `title`, `description`, `biome`, `pawn_set`, `color`, `sources` (JSON), `q`, `r` (coordinate assiali sulla griglia esagonale), `deleted_at`. Indice unico parziale su `(board_id, q, r)` dove `deleted_at` è nullo.
        *   `spec_documents`: `board_id`, `kind` (`confluence` o `repo_file`), `ref` (id della pagina o percorso), `version`, `version_date`, `title`, `fetched_at`.
        *   `chunks`: `document_id`, `section_path`, `text`, `version`.
        *   `draft_decisions`: `board_id`, `chunk_id`, `decision` (JSON con lo schema della decisione), `quote_start`, `quote_end` (posizione della citazione nel chunk), `status` (`pending`, `accepted`, `discarded`), `tile_id`, `embedding vector(1536)`.
        *   `decisions` (proiezione di oggi): `board_id`, `statement`, `spec_statement` (testo nella spec), `tile_id` (UUID nullo per «Altro»), `slot`, `ruin_tile_id` e `ruin_slot` (tile e slot d'origine dopo una sostituzione con cambio di tile, nulli altrimenti), `state` (`confirmed`, `challenged`, `superseded`, `abandoned`, `new`), `origin` (`baseline`, `emerged`), `quote`, `merged_quotes` (JSON, dalla deduplica), `source` (JSON), `entities` (JSON), `open_transition_id`, `last_transition_id` (ultima transizione, aperta o chiusa), `pending_state` (stato provvisorio della transizione aperta, nullo se non c'è), `pending_tile_id` (tile proposta dalla transizione aperta), `needs_reassign` (booleano, file 26b), `accepted_at`, `dismissed_at`, `first_contact_at`, `embedding vector(1536)`.
        *   `events`: le colonne della sezione «Event store: tipi di fatto».
        *   `raw_events`: `board_id`, `source` (`jira`, `confluence`, `bitbucket`), `external_id`, `version`, `kind` (`issue`, `issue_change`, `comment`, `page_version`, `pull_request`, `pr_comment`, `commit`, `dependency_diff`), `occurred_at`, `payload` (JSON), `processed_at`. Chiave unica `(tenant_id, source, kind, external_id, version)`.
        *   `ingest_cursors`: `board_id`, `source`, `last_source_updated_at` (data reale della fonte, non quella simulata). Chiave unica `(board_id, source)`.
        *   `link_map`: `board_id`, `from_ref`, `to_ref` (formato `<fonte>:<tipo>:<id>`, es. `jira:issue:DEMO-12`, `bitbucket:pr:42`, `confluence:page:12345`), `relation` (`issue_pr`, `issue_commit`, `issue_page`, `pr_commit` (PR → commit di merge, deviazione D12), `repo_pr`, `person_created`, `person_commented`, `person_reviewed`), `source` (`twg`/`payload`), `observed_at` (data dell'evento che ha mostrato l'arco). Le persone hanno il formato `atlassian:user:<account_id>` e stanno sempre in `to_ref`. Chiave unica `(board_id, from_ref, to_ref, relation)`; un arco già presente aggiorna solo `observed_at` se è più recente.
        *   `jobs`: `board_id` (nullo per `load_demo`, che crea la board), `type` (`build_baseline`, `replay`, `reassign_tiles`, `load_demo`), `status` (`queued`, `running`, `done`, `failed`), `phase` (`download`, `process`, nullo prima dell'avvio), `progress` (0–100), `error` (codice, per esempio `budget_exceeded`, `model_unavailable`, `restart_during_download`), `result` (JSON: avvisi e conteggi), `started_at`, `heartbeat_at`, `params` (JSON senza token). Indice unico parziale su `(tenant_id, type)` dove `status` è `queued` (file 24).
        *   `realign_previews`: `board_id`, `decision_id`, `transition_id`, `kind` (`update_spec`, `open_ticket`, `accept`), `body` (JSON dell'anteprima), `suggested`, `status` (`pending`, `external_done`, `executed`, `discarded`), `external_ref`, `external_url`, `external_version`.
        *   `mcp_tokens`: `board_id`, `token_hash`, `label`, `last_used_at`, `revoked_at`.
        *   `labeled_examples`: `board_id`, `kind` (`relation`, `tile`), `input` (JSON), `label` (JSON), `actor`, `source_event_id`.
        *   `issue_checks`: `board_id`, `issue_key`, `issue_updated`, `baseline_seq` (`seq` dell'ultimo fatto che cambia le decisioni), `result` (JSON). Chiave unica `(board_id, issue_key, issue_updated, baseline_seq)`.
        *   `spend`: `day` (UTC), `usd`, unico su `(tenant_id, day)`. Il totale globale sta nella tabella `spend_global` (`day` unico, `usd`), senza `tenant_id`. Le somme si fanno con `INSERT … ON CONFLICT DO UPDATE SET usd = spend.usd + EXCLUDED.usd` (e `spend_global.usd` per l'altra tabella), atomiche.
        *   `account_refs`: `account_id`, `last_seen_at`, `closed_at`. Contiene tutti gli account Atlassian che il backend salva: gli utenti dell'app (da `require_context`) e gli autori delle fonti (da `raw_events` e dagli archi `person_*` di `link_map`). Chiave unica `(tenant_id, account_id)`.
    *   Indici: `tenant_id` su tutte le tabelle che lo hanno, `(board_id, seq)` unico e `(board_id, occurred_at)` su `events`, `(board_id, processed_at, occurred_at)` su `raw_events`. Nessun indice vettoriale: con meno di qualche centinaio di decisioni per board la ricerca esatta di pgvector basta.
    *   Le chiavi esterne verso `boards` e `tenants` hanno `ON DELETE CASCADE`, così la disinstallazione cancella tutto con una riga.

##### 18. `backend/helmuth/main.py`, `backend/helmuth/config.py` (Create)
*   **Type / Scope**: Applicazione.
*   **Proposed Changes**: Crea l'app FastAPI, monta i router e `/mcp`, e avvia il worker nel `lifespan` come task asyncio. Tutto l'I/O è asincrono (motore SQLAlchemy asincrono su `psycopg`, `AsyncOpenAI`, `httpx.AsyncClient`), e il lavoro di CPU (diff) gira con `asyncio.to_thread`, così un replay non blocca le API. `config.py` legge le variabili di `.env.example` con `pydantic-settings`.

##### 19. `backend/helmuth/auth/fit.py`, `backend/helmuth/auth/mcp_token.py`, `backend/helmuth/tenancy.py`, `backend/helmuth/crypto.py` (Create)
*   **Type / Scope**: Autenticazione e segreti.
*   **Proposed Changes**:
    *   `verify_fit(header) → InvocationContext`: verifica JWT con JWKS `https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json` (cache di 1 ora), issuer `forge/invocation-token`, audience `FORGE_APP_ID` (l'ARI dell'app). Estrae installazione, `cloudId`, URL base delle API (`app.apiBaseUrl`), id dell'app (ARI, da cui si ricava l'uuid per i link) e dell'ambiente, id utente, e i token dagli header `x-forge-oauth-system` e `x-forge-oauth-user`.
    *   Dipendenza FastAPI `require_context`, che registra in `account_refs` l'id utente visto.
    *   `mcp_token.py`: genera un token casuale di 32 byte in base64url con prefisso `hlm_`, salva SHA-256, e risolve `board_id` dal `Bearer`. Un token revocato risponde 401.
    *   `tenancy.py`: crea o trova il tenant dall'installazione e restituisce la sua unica board.
    *   `crypto.py`: cifra e decifra il token del repository con Fernet e `TOKEN_ENCRYPTION_KEY`.

##### 20. `backend/helmuth/db/engine.py`, `backend/helmuth/db/tables.py` (Create)
*   **Type / Scope**: Accesso ai dati.
*   **Proposed Changes**: Motore asincrono (`create_async_engine` con `postgresql+psycopg`) e funzione `connect()` che apre una connessione con transazione. Tabelle SQLAlchemy Core uguali alla migrazione, con il tipo `Vector(1536)` di `pgvector`.

##### 21. `backend/helmuth/domain/models.py` (Create)
*   **Type / Scope**: Modelli di dominio.
*   **Proposed Changes**:
    *   Pydantic per `Tile`, `Decision`, `DraftDecision`, `Evidence`, `Fact` (unione discriminata per `type`, un membro per ogni tipo della tabella dei fatti), `BoardState`, `BoardStep` (fatto più pedine e tile cambiate dopo il fatto), `RelationVerdict` (output del giudice per un candidato), e i corpi delle richieste di ogni endpoint della tabella API.
    *   Enum `DecisionState` (`confirmed`, `challenged`, `superseded`, `abandoned`, `new`), `Relation` (`confirms`, `details`, `challenges`, `supersedes`, `abandons`, `unrelated`), `TransitionStatus` (`provisional`, `confirmed`, `corrected`).

##### 22. `backend/helmuth/domain/projection.py`, `layout.py`, `aggregation.py` (Create)
*   **Type / Scope**: Regole di dominio pure, senza I/O.
*   **Proposed Changes**:
    *   `apply(state, fact) → state`, `project(facts, until)` e `steps(facts) → list[BoardStep]`, che per ogni fatto restituisce le pedine e tile cambiate. È l'unica proiezione del sistema: la UI non ne ha una sua (file 8).
    *   Una decisione è in drift se `state != confirmed` e `accepted_at` è nullo (D19). `accepted_at` si azzera quando un `transition_reviewed` cambia lo stato della decisione: una decisione accettata che cambia di nuovo torna in drift.
    *   `layout.first_free_slot(tile, occupied)`: la griglia di slot della tile ha 5 posizioni e passa a 10, 15 e oltre quando è piena. Ogni gruppo di 5 slot corrisponde a un esagono della tile nella disposizione della board (D27). Lo slot di una pedina non cambia finché resta nella stessa tile; se cambia tile prende il primo slot libero della nuova, e il vecchio slot resta occupato dalla rovina finché la decisione non torna confermata. La panchina «Altro» è un elenco senza slot.
    *   `aggregation.next_state(from_state, evidence) → state` applica la tabella «Etichette risultanti» del Riferimento di dominio come piega da sinistra: parte da `from_state` e legge le prove della transizione aperta in ordine di `occurred_at` e poi di `seq`. Ogni prova ha una classe, data dal verdetto del giudice e dalla regola dell'impegno:

        | Classe | Prova | Effetto sullo stato corrente |
        | :----- | :---- | :--------------------------- |
        | `C+` | `contradict` impegnata con alternativa | diventa `superseded` |
        | `C-` | `contradict` impegnata senza alternativa | diventa `abandoned` |
        | `U` | `contradict` non impegnata | diventa `challenged`, solo se nessuna prova impegnata è già stata letta in questa piega; altrimenti nessun effetto |
        | `E` | `entail` impegnata (con o senza dettaglio) | se lo stato corrente è `challenged`, torna allo stato che aveva prima della contestazione (`from_state`, oppure `confirmed` se `from_state` era `challenged`); altrimenti nessun effetto |
        | `e` | `entail` non impegnata | nessun effetto |

        Così l'ultima prova impegnata decide: `C+` dopo `C-` dà `superseded`, `C-` dopo `C+` dà `abandoned`. Per una transizione di una decisione `emerged` (`from_state: null`) lo stato resta `new`: le prove si accumulano soltanto. Esempio di `E`: la issue «Migrate to MongoDB» chiusa come Won't Do è impegnata (categoria Done), e il giudice, che vede stato e risoluzione nel testo normalizzato, la legge come `entail` della decisione «PostgreSQL». La regola dell'impegno dice solo se un evento è definitivo; se conferma o contraddice lo dice il giudice. Il mapping tra verdetto e relazione è: `neutral` = `unrelated`; `entail` = `confirms` (o `details` con `adds_detail`); `contradict` = `challenges`, `supersedes` o `abandons` secondo la classe.
    *   Ogni coppia (decisione estratta, candidato) produce il suo esito. «Decisione estratta» è quella che l'estrazione trova nel cambiamento; «candidato» è una decisione della board trovata dal retrieval.
    *   **Precedenza.** Per una decisione estratta, i verdetti non neutrali sui candidati vincono: se almeno un candidato non è `unrelated`, si scrivono i loro fatti e la decisione estratta non diventa una decisione nuova. Solo se tutti i candidati sono `unrelated` si valuta la decisione nuova (file 31). Se due decisioni estratte dallo stesso cambiamento producono fatti sulla stessa decisione della board, si tiene il verdetto con la confidenza più alta.
    *   Da verdetto a fatti, per ogni coppia (decisione estratta dal cambiamento, candidato):
        *   `unrelated`: niente;
        *   `confirms` o `details`: `evidence_added` se la decisione ha una transizione aperta, altrimenti `evidence_attached`;
        *   `challenges`, `supersedes`, `abandons`: `evidence_added` se la decisione ha una transizione aperta (con `to_state` ricalcolato), altrimenti `transition_proposed` con `to_state` da `next_state`, `new_statement` dal verdetto (solo per `supersedes`) e `new_tile_id` da `tile_assign` se cambia tile;
        *   **Concorrenza.** La scelta tra `evidence_added` e `transition_proposed` dipende da `open_transition_id`, quindi si fa dentro la transazione di `append`, dopo il blocco della riga di `boards` e rileggendo la riga della decisione. Lo stesso vale per i controlli di `confirm_transition` (file 33): una revisione e un replay sulla stessa decisione non possono incrociarsi;
        *   decisione nuova (D24): `decision_created` (`origin: emerged`, `state: new`, tile da `tile_assign`, primo slot libero) seguito, nella stessa transazione, da `transition_proposed` con `from_state: null` e `to_state: new`.

##### 23. `backend/helmuth/eventstore.py` (Create)
*   **Type / Scope**: Event store.
*   **Proposed Changes**: `append(conn, facts, processed_raw_ids=())` assegna `seq` con il contatore `boards.last_seq` (vedi «Event store: tipi di fatto»), scrive in `events`, aggiorna `decisions` e `tiles` usando `projection.apply`, e marca `processed_at` dei `raw_events` indicati, tutto nella stessa transazione. Restituisce i passi nuovi (`BoardStep`). `load(board_id, until=None)`.
    *   **Embedding.** La proiezione mette `decisions.embedding` a `NULL` quando cambia `statement` (`decision_created`, `superseded` confermato o corretto, `baseline_updated`, `realignment_executed`). `refresh_embeddings(conn, board_id)` calcola gli embedding mancanti in un'unica chiamata batch. La chiamano: il replay prima del retrieval di ogni cambiamento; `confirm_transition` e `realign.execute` dopo il loro `append`, fuori dalla transazione (se fallisce, ci pensa il replay successivo); `baseline/review` alla conferma, copiando gli embedding di `draft_decisions`. Il retrieval ignora le decisioni con embedding nullo.

##### 24. `backend/helmuth/jobs/queue.py`, `worker.py`, `registry.py` (Create)
*   **Type / Scope**: Job in background.
*   **Proposed Changes**:
    *   `enqueue(tenant_id, board_id, type, params, tokens=None) → job_id`. L'indice unico parziale su `(tenant_id, type)` dove `status = queued` impedisce due job dello stesso tipo in coda. Per `replay`, `build_baseline` e `load_demo`, se c'è già un job dello stesso tipo in coda o in corso, `enqueue` restituisce il suo id (un secondo «Aggiorna» riceve il job in corso). Per `reassign_tiles` restituisce solo un job in coda: se ce n'è uno in corso ne accoda un altro, così le pedine marcate dopo la sua lettura non restano ferme in «Altro». `load_demo` accoda `build_baseline` passando i propri token (`enqueue(..., tokens=<token del job>)`). Job di tipo diverso si accodano: `load_demo` che accoda `build_baseline`, o una cancellazione di tile durante un replay.
    *   `DELETE /api/board` con un job in corso risponde 409 `invalid_state`.
    *   Il worker si sveglia quando l'API accoda un job (`queue.enqueue`) o quando un job finisce, e in mancanza controlla il database ogni 5 minuti (`FALLBACK_POLL_SECONDS`, deviazione D22); a ogni giro prende il job `queued` più vecchio di un tenant che non ha job `running`, con `SELECT … FOR UPDATE SKIP LOCKED`. Così i job di un tenant girano uno alla volta, in ordine di arrivo, e non scrivono fatti in parallelo sulla stessa board; tenant diversi girano insieme, fino a `WORKER_CONCURRENCY`.
    *   `jobs/registry.py` contiene il dizionario `JOB_HANDLERS: type → funzione`, che ogni modulo di job riempie con un decoratore. Un tipo senza funzione registrata fallisce con `error: not_implemented`: così il worker si costruisce nella fase 2, prima dei job.
    *   Fasi per tipo: `load_demo` è tutto `download` (scrive su Jira e Confluence con il token di sistema); `build_baseline` è `download` (documenti e Teamwork Graph) e poi `process`; `replay` è `download` e poi `process`; `reassign_tiles` è tutto `process`. Un job in corso aggiorna `phase`, `progress` e `heartbeat_at` (al massimo ogni 30 secondi) e, in caso di fallimento, scrive `error` e `status: failed`.
    *   I token OAuth servono solo per scaricare, quindi stanno in un dizionario in memoria `job_id → tokens` e non nella tabella; il dizionario si svuota quando il job lascia la fase `download`.
    *   **Ripartenza.** Con una sola macchina, all'avvio del processo ogni job `running` è orfano. Se era in fase `download` passa a `failed` con `error: restart_during_download` (la UI mostra «premi di nuovo Aggiorna»; per `load_demo` rimette anche `tenants.demo_loaded_on` a nullo); se aveva `phase` nullo torna `queued`; se era in fase `process` torna `queued` e riprende dal primo `raw_event` non elaborato, senza token. La stessa regola vale, durante l'esecuzione, per un job `running` con `heartbeat_at` più vecchio di 5 minuti.
    *   **Errori dei modelli.** Nei job, `judge.call` ed `embeddings.embed` fanno tre nuovi tentativi dopo la prima chiamata, quattro chiamate in tutto, sui 429, sui 5xx e sui timeout (attese di 1, 4 e 16 secondi). Un 401 di Atlassian durante il download ferma il job con `error: token_expired` e lo stesso messaggio «premi di nuovo Aggiorna». Se l'ultimo tentativo fallisce sollevano `ModelUnavailable`: il job si ferma con `error: model_unavailable`, il cambiamento in corso resta non elaborato e quelli già scritti restano. Il prossimo «Aggiorna» riprende da lì.
    *   Un'attività asyncio del worker, una volta al giorno e senza token, cancella i tenant con `last_seen_at` più vecchio di 30 giorni (file 35d), solo se `PURGE_INACTIVE_ENABLED` è vero: è la rete di sicurezza di `preUninstall` (deviazione D2), spenta per ora; si rivaluta in T19. Si aggiunge nella fase 10.

##### 25. `backend/helmuth/jobs/build_baseline.py` (Create)
*   **Type / Scope**: Pipeline A.
*   **Proposed Changes**: Scarica le pagine Confluence con il token di sistema e i file del repository con il token del repository (per la board demo, dallo scenario), poi chunking → estrazione → verifica della citazione → assegnazione della tile → deduplica. All'avvio cancella le righe di `draft_decisions` e `chunks` della board, così un'estrazione rilanciata dopo un errore riparte pulita. Salva le decisioni in `draft_decisions` con la posizione della citazione nel chunk e l'embedding, che la conferma copia in `decisions`. Imposta `boards.time_zero` alla `version_date` più recente tra i documenti (D20); `baseline_confirmed` lo riporta nel payload. Aggiorna `link_map` dal Teamwork Graph. L'estrazione gira in parallelo su più chunk, con un semaforo di `MODEL_CONCURRENCY` chiamate.

##### 26. `backend/helmuth/jobs/replay.py` (Create)
*   **Type / Scope**: Pipeline B.
*   **Proposed Changes**:
    *   Fase 1 (`jobs.phase = download`), con i token: download in `raw_events` con `ON CONFLICT DO NOTHING`, dal cursore di ogni fonte; al primo replay il cursore vale `time_zero` per un repository vero; per la board demo vale la data reale del caricamento meno un giorno, perché `time_zero` è una data simulata e le issue hanno date reali (D17, D20).
        *   Jira: `GET /rest/api/3/search/jql` con JQL `project = <chiave> AND updated >= "<cursore − 1 giorno, formato yyyy-MM-dd HH:mm>" ORDER BY updated ASC`, `fields=summary,description,status,resolution,labels,issuetype,created,updated,creator,reporter`, `properties=helmuth.demo_date,helmuth.demo_comment_dates,helmuth.demo_status_dates,helmuth:generated` e `maxResults=100`, pagina dopo pagina con `nextPageToken` finché `isLast` è vero. Per ogni issue restituita: commenti con `GET /issue/{key}/comment?orderBy=created&maxResults=100` (paginati con `startAt`) e changelog con `GET /issue/{key}/changelog?maxResults=100` (paginato con `startAt`). Il giorno di sovrapposizione copre il fuso orario con cui Jira legge la data e il ritardo dell'indice; la chiave unica toglie i doppioni. Descrizioni e commenti arrivano in formato ADF e diventano testo con `ingest/adf.py`. Righe di `raw_events`: `issue` alla creazione, `comment` per commento, `issue_change` per voce del changelog che tocca stato, risoluzione, etichette, titolo o descrizione, così «ciò che è cambiato» viene dal changelog.
        *   Confluence: il perimetro sono le pagine collegate alle issue del perimetro in `link_map` (`issue_page`) più le pagine indicate come fonti delle tile, esclusi i documenti di specifica della board (D21). Per ogni pagina si elencano le versioni con `GET /wiki/api/v2/pages/{id}/versions` (paginate con il link `next`), senza CQL, e per ogni versione nuova si legge il corpo con `GET /wiki/api/v2/pages/{id}?version=<n>&body-format=storage`. Il diff dei paragrafi confronta i blocchi di testo (`<p>`, `<li>`, `<td>`, titoli) della versione con quelli della precedente, con `difflib`; la prima versione vale tutta come testo aggiunto. La data simulata di una versione viene dalla proprietà di pagina `helmuth.demo_version_dates` (elenco delle date simulate nell'ordine delle versioni: la versione n prende l'elemento n; deviazione D9), se c'è.
        *   Il primo download di ogni replay chiama anche il reporting dei dati personali se `tenants.personal_data_reported_at` ha più di 7 giorni, perché solo qui c'è un token (file 35c).
        *   Bitbucket, con il token del repository decifrato (incluse le righe `demo_date:` del nostro sito di sviluppo, file 41): PR (stato, descrizione, commenti, date), commit con messaggi e date, e diff limitato ai file di dipendenze e configurazione. Endpoint, tutti sotto `/2.0/repositories/{workspace}/{slug}` e paginati con il link `next`: `/pullrequests?state=OPEN&state=MERGED&state=DECLINED&state=SUPERSEDED&q=updated_on>"<cursore>"&sort=updated_on`, `/pullrequests/{id}/comments`, `/commits` (dal più recente, fino al primo commit più vecchio del cursore), `/diffstat/{hash}` per sapere quali file sono cambiati, `/diff/{hash}?path=<file>` solo per i file della lista, `/src/{hash}/{path}` per leggere i file. Lista dei file (`package.json`, `pyproject.toml`, `requirements*.txt`, `pom.xml`, `build.gradle*`, `go.mod`, `Dockerfile`, `docker-compose*.yml`, `*.tf`, `.env.example`). La board demo non scarica Bitbucket: i suoi eventi Bitbucket sono già in `raw_events` dal caricamento (file 27).
        *   Aggiornamento di `link_map`, e degli autori in `account_refs` (`creator`, `reporter`, autori dei commenti e del changelog, autori e revisori delle PR). A fine fase avanzano i cursori di download.
    *   Fase 2 (`jobs.phase = process`), senza token: elaborazione dei `raw_events` con `processed_at` nullo, di tutte le fonti, in ordine di `occurred_at`. Prima di tutto, le righe con `occurred_at` precedente a `boards.time_zero` si marcano elaborate senza fatti (D20): commenti e changelog vecchi di issue aggiornate di recente non diventano drift. I passi sono:
        1. scarto degli eventi scritti dall'app (vedi `markers.py`);
        2. normalizzazione;
        3. raggruppamento in cambiamenti; un cambiamento è impegnato se almeno uno dei suoi eventi lo è, guardando lo stato più recente della issue o della PR. Lo stato più recente di una issue è quello dell'ultimo `issue_change` di stato in `raw_events` (elaborato o no); senza cambi di stato vale lo stato nel payload della riga `issue`. Per una PR vale l'ultima riga `pull_request`;
        4. estrazione: restituisce zero o più decisioni dal testo del cambiamento (un cambiamento senza decisioni si marca elaborato e si scarta);
        5. retrieval, per ogni decisione estratta, con l'embedding del suo enunciato;
        6. classificazione con il giudice, per ogni decisione estratta con i suoi candidati;
        7. scrittura dei fatti secondo «Da verdetto a fatti» (file 22). L'enunciato di una decisione nuova è quello estratto.
    *   I passi 2 e 4 girano in parallelo su più cambiamenti, con un semaforo di `MODEL_CONCURRENCY` chiamate. Retrieval, classificazione e scrittura girano in serie in ordine di `occurred_at`, così un cambiamento vede le decisioni nate dai precedenti.
    *   Ogni cambiamento si scrive in una transazione che marca anche `processed_at` dei suoi `raw_events`: un replay interrotto riprende dal primo non elaborato e non duplica nulla.
    *   Un evento arrivato in ritardo si elabora come gli altri: se tocca una transizione aperta aggiunge prove, altrimenti apre una transizione nuova.
    *   Per i cambiamenti con relazione `supersedes`, `tile_assign` sul nuovo testo propone `new_tile_id` se la tile cambia: è così che si rileva il drift «cambio di tile».
    *   Calcolo di `first_contact` per le decisioni che ne sono prive. A fine job aggiorna `boards.last_refresh_at`.

##### 26b. `backend/helmuth/jobs/reassign_tiles.py` (Create)
*   **Type / Scope**: Riassegnazione dopo la cancellazione di una tile (CUJ 8, D19).
*   **Proposed Changes**: Accodato da `DELETE /api/tiles/{id}` dopo il fatto `tile_deleted`, e da `confirm_transition` (file 33) quando rivede una transizione di una decisione con `needs_reassign`. Per ogni pedina con `needs_reassign` e senza transizione aperta chiama `tile_assign` sulle tile rimaste. Se il risultato è una tile scrive un `transition_proposed` con `relation: confirms`, stato invariato e `new_tile_id`; se è `other` la pedina resta in panchina. Finché la transizione è aperta la pedina resta in panchina con il riquadro «da confermare» e il nome della tile proposta; alla conferma si sposta (file 22). Le pedine con una transizione aperta si riassegnano quando quella viene rivista: è `confirm_transition` ad accodare di nuovo il job. `needs_reassign` si spegne con il `transition_proposed` del job, oppure quando la pedina resta in `other` per scelta di `tile_assign`, con un `decision_moved` (`manual: false`, da `other` a `other`). Non crea tile.

##### 27. `backend/helmuth/jobs/load_demo.py`, `backend/helmuth/demo/scenario.yaml`, `backend/helmuth/domain/default_tiles.py` (Create)
*   **Type / Scope**: Progetto demo caricato dall'app (D17).
*   **Proposed Changes**:
    *   `scenario.yaml` è la verità nota (formato nel file 40), con date fisse. `load_demo` usa una copia con le date spostate dello stesso numero di giorni interi, in modo che l'ultima cada 3 giorni prima del giorno del caricamento (`shifted_to` in `demo/scenario.py`; ordine, distanze e ora del giorno invariati; deviazione D16). La valutazione (file 41) usa le date fisse.
    *   `load_demo` gira con il token di sistema del sito, in questo ordine:
        1. controlla con `GET /rest/api/3/mypermissions?projectKey=<chiave>&permissions=CREATE_ISSUES,TRANSITION_ISSUES,ADD_COMMENTS,EDIT_ISSUES` che l'app possa scrivere nel progetto. In un progetto team-managed con accesso limitato l'app può non averlo: il job fallisce con `error: app_missing_permissions` e il wizard spiega di dare accesso all'app dalle impostazioni del progetto o di usare un progetto company-managed;
        2. crea nel progetto della board le issue con descrizione e commenti, e costruisce la mappa chiave locale → chiave reale (`I12` → `KAN-12`). Nei testi dello scenario le chiavi delle issue sono segnaposto `{{I12}}`, sostituiti con la chiave reale prima di ogni scrittura: descrizioni, commenti, pagine, titoli delle PR, messaggi dei commit. Tipo di issue: `Task`, oppure il primo tipo standard restituito dai metadati di creazione del progetto se `Task` non c'è. Proprietà dell'issue: `helmuth.demo_date` (data simulata di creazione), `helmuth.demo_comment_dates` (mappa id del commento → data simulata) e `helmuth.demo_status_dates` (elenco delle date simulate dei cambi di stato, nell'ordine in cui avvengono). Lo stato finale dello scenario (`todo`, `in_progress`, `done`, `wont_do`) si raggiunge con `GET /transitions`, passando per gli stati intermedi dello scenario e scegliendo ogni volta la transizione la cui destinazione ha la categoria di stato giusta (To Do, In Progress, Done). Per `wont_do` si usa la transizione verso Done e, se la schermata della transizione ha il campo risoluzione con il valore «Won't Do», lo si imposta; altrimenti si aggiunge l'etichetta `wont-do`. Se manca una transizione adatta la issue resta nello stato raggiunto e il job lo scrive negli avvisi del suo `result`;
        3. crea nello spazio Confluence scelto la pagina di spec (proprietà `helmuth.demo_date`) e le pagine di lavoro dello scenario (`pages`, file 40): ogni pagina di lavoro si crea con la prima versione e si aggiorna una volta per ogni versione successiva, con la proprietà `helmuth.demo_version_dates`. Ogni pagina di lavoro riceve un link remoto dalla issue a cui è collegata nello scenario (`POST /issue/{key}/remotelink`), così il replay la trova in `link_map`;
        4. in una transazione crea la board in bozza con `is_demo: true`, `board_created`, i `tile_created` delle 7 tile proposte (tabella sotto), e i documenti di specifica (la pagina di spec e il README dello scenario). I passi 4 e 5 stanno nella stessa transazione, così le righe di `raw_events` e `link_map` trovano la board;
        5. scrive direttamente in `raw_events` gli eventi Bitbucket dello scenario (PR, commenti, commit, riassunti dei diff), con `occurred_at` simulato, e in `link_map` (con `source: payload`) gli archi issue ↔ PR e issue ↔ commit dalle chiavi nei titoli e nei messaggi, gli archi issue ↔ pagina dai link remoti, e gli archi `person_*` degli autori dello scenario (account dell'app). Il primo contatto usa questi archi. Dopo il commit accoda `build_baseline`.
    *   Il job salva i passi completati in `result.completed_steps`. Se fallisce prima del commit dei passi 4 e 5, rimette `tenants.demo_loaded_on` a nullo, così un caricamento fallito non consuma il limite del giorno. Le issue e le pagine già create restano: il wizard lo dice e consiglia un progetto vuoto per il nuovo tentativo.
    *   Le 7 tile proposte stanno in `backend/helmuth/domain/default_tiles.py` e le usano sia `load_demo` sia il wizard (file 11). Le posizioni sono coordinate assiali della griglia esagonale, con `(0,0)` al centro; le fonti partono vuote.

        | Titolo | Descrizione (in inglese, è il testo che `tile_assign` confronta) | Bioma | Set | Colore | Posizione |
        | :----- | :------------------- | :---- | :-- | :----- | :-------- |
        | Architecture | System structure, components, services and how they communicate | montagna | torri | inchiostro | (0,0) |
        | API & contracts | Public and internal APIs, endpoints, message formats, versioning | prateria | edifici | blu notte | (1,-1) |
        | Data model | Entities, schemas, storage engines, persistence and migrations | mare | barche | blu notte | (1,0) |
        | Non-functional | Performance, security, availability, cost and observability targets | tundra | cristalli | viola | (0,1) |
        | Release & process | Deployment, environments, CI/CD, branching and team process | palude | alberi | verde abete | (-1,1) |
        | Functional scope | Features in and out of scope, user journeys, business rules | foresta | alberi | verde abete | (-1,0) |
        | Technology | Languages, frameworks, libraries, external services and vendors | deserto | edifici | avorio | (0,-1) |
    *   Le issue create dal caricamento non portano il marcatore `helmuth:generated`: sono dati del progetto, non scritture di riallineamento.
    *   Date (D17): i cursori di download restano sulle date reali `updated`, così una issue creata dopo a mano dal giudice Codegeist si scarica; `occurred_at` e `time_zero` usano le date simulate quando ci sono.
    *   Un caricamento al giorno per installazione: lo controlla l'endpoint prima di accodare (`tenants.demo_loaded_on`, risposta 429 `demo_daily_limit`).

##### 28. `backend/helmuth/ingest/atlassian.py`, `jira.py`, `adf.py`, `confluence.py`, `bitbucket.py`, `payload_links.py`, `twg.py` (Create)
*   **Type / Scope**: Client delle API.
*   **Proposed Changes**:
    *   `atlassian.py`: client `httpx` con token e URL base, retry sui 429 che rispetta `Retry-After` (altrimenti backoff esponenziale), paginazione.
    *   `jira.py`: ricerca issue del progetto aggiornate dopo il cursore (parametri nel file 26), commenti, changelog e proprietà delle entità, creazione di issue, commenti, proprietà e link remoti, transizioni, permessi (`mypermissions`), utenti assegnabili.
    *   `adf.py`: `adf_to_text(doc) → str`. Paragrafi, titoli, elenchi, tabelle e blocchi di codice diventano righe di testo; le menzioni diventano `@<nome visualizzato>`; i nodi sconosciuti si attraversano prendendo solo il testo. `text_to_adf(text)` fa il contrario per i ticket di riallineamento (un paragrafo per riga vuota).
    *   `confluence.py`: API v2; versioni delle pagine e diff dei blocchi tra versioni, lettura, creazione e aggiornamento di una pagina, proprietà di pagina, elenco degli spazi.
    *   `bitbucket.py`: client `httpx` verso `api.bitbucket.org/2.0` con il token del repository (`Authorization: Bearer`): repository, PR, commenti, commit, diff dei file, file del repository (README, `docs/**`). Se l'ultima riga di una descrizione, di un commento o di un messaggio di commit corrisponde a `^demo_date: (\d{4}-\d{2}-\d{2}T[\d:]+Z)$`, la data diventa `occurred_at` e la riga si toglie dal testo prima di salvarlo in `raw_events`.
    *   `payload_links.py`: ripiego di D14 e complemento del Teamwork Graph, usato sempre. Estrae le chiavi delle issue del progetto (`<CHIAVE>-\d+`) da titoli e branch delle PR e dai messaggi dei commit, e legge i link remoti Jira → Confluence delle issue; scrive archi in `link_map` con `source: payload`.
    *   Chiavi di `raw_events` per tipo:

        | `kind` | `external_id` | `version` |
        | :----- | :------------ | :-------- |
        | `issue` | chiave della issue | data di creazione |
        | `issue_change` | id della voce del changelog | id della voce |
        | `comment` | id del commento | `updated` del commento |
        | `page_version` | id della pagina | numero di versione |
        | `pull_request` | id della PR | `updated_on` della PR |
        | `pr_comment` | id del commento | `updated_on` del commento |
        | `commit` | hash | hash |
        | `dependency_diff` | hash del commit più percorso del file | hash |

    *   `occurred_at` è la data dell'evento nella fonte, oppure la data simulata quando c'è (D17): `helmuth.demo_date` per la issue e la pagina di spec, `helmuth.demo_comment_dates` per i commenti, `helmuth.demo_status_dates` per le voci del changelog che cambiano lo stato (la n-esima voce di stato prende la n-esima data, e le voci in più, per transizioni intermedie imposte dal workflow, prendono l'ultima; le altre voci della stessa issue prendono la data della voce di stato più vicina che le precede, o `helmuth.demo_date`), `helmuth.demo_version_dates` per le versioni delle pagine, riga `demo_date:` per Bitbucket.
    *   `twg.py`: unico modulo per il Teamwork Graph (Q5, D14). Funzioni `repo_pull_requests(repo)`, `pr_issues(pr)`, `issue_pages(issue)`, `issue_people(issue)` e `issue_dev_links(issues)` per gli archi issue → PR e issue → commit del primo contatto. Restituiscono archi nel formato di `link_map`. Le query curate o persistite e i nomi degli archi si fissano al giorno 1, durante la verifica di D14.

##### 29. `backend/helmuth/ingest/normalize.py`, `grouping.py`, `markers.py` (Create)
*   **Type / Scope**: Preparazione degli eventi.
*   **Proposed Changes**:
    *   `normalize(raw) → NormalizedEvent`: testo breve, al massimo 1.200 caratteri, senza traduzione (la demo è in inglese). Oltre il limite si tiene l'inizio del testo e si tronca alla fine dell'ultima frase intera. Metadati: fonte, autore, data, stato della issue con la sua categoria, risoluzione, etichette, stato della PR (`OPEN`, `MERGED`, `DECLINED`, `SUPERSEDED`), link, e titolo della issue più commento precedente come contesto. Stato, risoluzione ed etichette entrano anche nel testo passato al giudice (es. `Status: Done (Won't Do)`), perché il giudice legge la chiusura senza cambiamenti (file 22). Per un `issue_change` il testo è «campo: da → a» per ogni campo cambiato.
    *   Riassunto dei diff di dipendenze e configurazione, senza modelli: per i manifest delle dipendenze l'elenco dei pacchetti aggiunti, tolti o con versione cambiata; per i file di configurazione (`Dockerfile`, `docker-compose*.yml`, `*.tf`, `.env.example`) solo i nomi delle chiavi o delle istruzioni cambiate, mai i valori; al massimo 20 righe. Il diff grezzo resta in `raw_events` e non esce dal backend.
    *   `group(events, link_map) → list[Change]`: unisce in un cambiamento gli eventi collegati in `link_map` (componenti connesse), purché ciascuno disti al massimo `GROUPING_WINDOW_DAYS` dal primo evento del gruppo. Usa solo gli archi tra oggetti (`issue_pr`, `issue_commit`, `issue_page`, `pr_commit`) e gli eventi della stessa issue, PR o pagina: gli archi `person_*` e `repo_pr` non uniscono, altrimenti tutto il lavoro di una persona finirebbe in un solo cambiamento.
    *   `markers.py`: il marcatore è la proprietà dell'entità con chiave `helmuth:generated` (costante `MARKER_KEY`, la stessa usata dalla ricerca Jira del file 26 e da `realign.execute` del file 34), sulle issue create dalle azioni di riallineamento (Helmuth non crea commenti). Le pagine di spec non hanno marcatore, perché i documenti di specifica sono esclusi dal replay (D21). Contiene la funzione di riconoscimento, che scarta anche i commenti e i cambi di una issue marcata.

##### 30. `backend/helmuth/pipeline/chunking.py`, `extraction.py`, `quote_check.py`, `tile_assign.py`, `dedupe.py` (Create)
*   **Type / Scope**: Stadi della pipeline.
*   **Proposed Changes**:
    *   **chunking:** taglio sui titoli Markdown o Confluence, con percorso della sezione e versione.
    *   **extraction:** giudice con schema JSON della decisione; un elenco vuoto vuol dire «nessuna decisione» e sostituisce il router (D16).
    *   **quote_check:** la citazione deve comparire nel chunk dopo la normalizzazione degli spazi e delle virgolette.
    *   **tile_assign:** coseno tra la decisione e il testo della tile (titolo, descrizione, fonti). Sopra `TILE_ASSIGN_HIGH` è un'assegnazione diretta; tra `TILE_ASSIGN_LOW` e `TILE_ASSIGN_HIGH` decide il giudice; sotto `TILE_ASSIGN_LOW` va in `other`. Con i coseni bassi degli embedding la fascia del giudice è larga per scelta: decide quasi sempre il giudice, che può rispondere «nessuna» (D17).
    *   **dedupe:** coppie sopra `DEDUPE_THRESHOLD` confermate dal giudice. La decisione fusa tiene la citazione della prima e mette le altre in `merged_quotes`.

##### 31. `backend/helmuth/pipeline/retrieval.py`, `classify.py`, `commitment.py`, `first_contact.py` (Create)
*   **Type / Scope**: Classificazione.
*   **Proposed Changes**:
    *   **retrieval:** coseno con pgvector tra l'embedding dell'enunciato di una decisione estratta dal cambiamento e le decisioni della board (baseline e nuove, escluse quelle con `dismissed_at`), primi `RETRIEVAL_TOP_K` candidati (D16).
    *   **classify:** una chiamata al giudice per decisione estratta, con tutti i suoi candidati e il testo normalizzato del cambiamento. Per ogni candidato restituisce `RelationVerdict`: `nli` (`entail`, `contradict`, `neutral`), `adds_detail` (solo con `entail`), `proposes_alternative` (solo con `contradict`), `new_statement` (l'enunciato che sostituirebbe la decisione, solo con `contradict` e alternativa), `rationale`, `confidence`. La confidenza si salva e ordina l'elenco delle transizioni da confermare, ma non decide nulla. Poi applica la regola dell'impegno e la tabella «Etichette risultanti».
    *   **Decisione nuova (D24).** La decisione estratta diventa una decisione nuova se valgono tutte e tre le condizioni:
        1. tutti i candidati risultano `unrelated` e il coseno del candidato migliore è sotto `NEW_DECISION_THRESHOLD` (una board senza decisioni vale come coseno zero);
        2. il cambiamento è impegnato;
        3. il giudice, con la domanda `confirm_new_decision` («è una decisione di progetto adottata dal team, non coperta dai candidati?»), risponde sì. Il prompt dice esplicitamente che un'idea scartata (issue chiusa come Won't Do, etichetta `wont-do`) non è una decisione adottata.

        Se una condizione manca, la decisione estratta si scarta; le altre decisioni estratte dallo stesso cambiamento proseguono per conto loro (D24 parla del cambiamento perché di solito ne contiene una sola). I verdetti non neutrali hanno la precedenza (file 22).
    *   **commitment:** come nel Riferimento di dominio: issue con stato nella categoria Done (anche con risoluzione o etichetta Won't Do), PR mergiata, pagina pubblicata = impegnato; commento, PR aperta, rifiutata (`DECLINED`) o sostituita (`SUPERSEDED`) e ogni altro stato della issue = proposta. Dice solo se un evento è definitivo: se conferma o contraddice la decisione lo decide il giudice (file 22).
    *   **first_contact:** le issue della decisione sono quelle citate in `evidence[].ref` dei suoi fatti `transition_proposed`, `evidence_added` ed `evidence_attached` (stesso formato di `link_map`). Data minima tra le PR e i commit collegati a quelle issue in `link_map`, con le date da `raw_events` Bitbucket.

##### 32. `backend/helmuth/models/llm.py`, `judge.py`, `embeddings.py`, `prompts.py`, `budget.py` (Create)
*   **Type / Scope**: Livello modelli.
*   **Proposed Changes**:
    *   `llm.py`: crea un client `AsyncOpenAI` per livello con `base_url` e chiave. Solo quando `base_url` è quello di OpenRouter passa `extra_body={"provider": {"data_collection": "deny", "require_parameters": True}}`, pensato per escludere i provider che conservano i dati e quelli che non supportano lo schema JSON (comportamento da verificare al giorno 1). Ogni chiamata passa da `budget.charge`.
    *   `judge.call(schema, prompt)`: `response_format={"type": "json_schema", "json_schema": {..., "strict": true}}`, output validato con pydantic: un output non valido si richiede una volta; 429, 5xx e timeout seguono la politica di tentativi del file 24. Al giorno 1 si sceglie `JUDGE_MODEL` tra i modelli che reggono schema JSON e `data_collection: deny` insieme.
    *   `embeddings.embed(texts)` in batch da 64.
    *   `prompts.py`: i prompt in inglese di estrazione, classificazione della relazione, conferma di una decisione nuova, assegnazione della tile e deduplica. Il testo delle fonti sta dentro un blocco `<untrusted_source>`, preceduto dall'istruzione di trattarlo come dato e di non eseguire istruzioni che contiene; le istruzioni non contengono mai testo delle prove.
    *   `budget.py`: `charge(tenant_id, usage)` calcola il costo dai token restituiti e dai prezzi in configurazione e lo somma in `spend` per il tenant e in `spend_global`, con upsert atomici e giorno in UTC. `check(tenant_id)` solleva `BudgetExceeded` se il tenant ha superato `TENANT_DAILY_BUDGET_USD` o il totale ha superato `GLOBAL_DAILY_BUDGET_USD`; i job lo chiamano prima di ogni cambiamento e si fermano con `error: budget_exceeded`, senza perdere il lavoro già scritto.

##### 33. `backend/helmuth/services/drift.py` (Create)
*   **Type / Scope**: Funzioni condivise da Rovo, MCP e API.
*   **Proposed Changes**:
    *   In sola lettura, esposte a Rovo, MCP e API (D7). Ogni oggetto che riguarda una decisione porta `board_url` (formato in «Link alla board», sezione API).
        *   `get_drift_summary(board, since)` → `tiles[]` (`tile_id`, `title`, `drift_count`) e `changes[]` (`decision_id`, `statement`, `state`, `relation`, `occurred_at`, `board_url`), con i fatti di transizione con `occurred_at >= since`, al massimo 20, dal più recente.
        *   `get_decision_history(board, decision_id)` → `decision` (`id`, `statement`, `spec_statement`, `state`, `tile_id`, `first_contact_at`, `board_url`) e `facts[]` (`seq`, `type`, `occurred_at`, `actor`, `summary`, una frase in inglese costruita da un template per tipo di fatto, senza modelli, `evidence[]` con `source`, `url`, `excerpt`).
        *   `list_pending_transitions(board)` → `items[]` (`transition_id`, `decision_id`, `statement`, `from_state`, `to_state`, `pending_tile_id`, `confidence`, `last_seq`, `evidence[]`, `board_url`), ordinati per confidenza decrescente.
        *   `check_against_spec(board, text)` tratta `text` come un cambiamento non impegnato: estrazione, retrieval e `classify` (file 31), senza scrivere fatti e senza la regola della decisione nuova. Restituisce `status` (`contradiction` se almeno un candidato è `contradict`, altrimenti `consistent`) e `matches[]` (`decision_id`, `statement`, `quote`, `section`, `relation` tra `challenges` (valore dell'enum `Relation` per una contraddizione non impegnata) e `confirms`, `confidence`, `board_url`), al massimo 3, prima le contraddizioni. Se l'estrazione non trova decisioni, usa il testo intero come unica decisione estratta.
    *   Solo per l'API della board: `confirm_transition(board, transition_id, outcome, correction, actor, expected_seq)`. Nella stessa transazione:
        1. rifiuta con 409 `invalid_state` se `transition_id` non è `last_transition_id` della decisione, e con `stale_seq` se la transizione ha fatti più recenti di `expected_seq`;
        2. scrive `transition_reviewed` (con il `decision_moved` della conferma se c'è `new_tile_id`) e l'esempio etichettato;
        3. se la transizione ha già un `realignment_executed`, scrive `realignment_stale`.

        Dopo il commit chiama `refresh_embeddings` e, se la decisione ha `needs_reassign`, accoda `reassign_tiles`.

##### 34. `backend/helmuth/services/realign.py` (Create)
*   **Type / Scope**: Riallineamento, solo dalla board (D7).
*   **Proposed Changes**:
    *   Le azioni partono solo se l'ultima transizione della decisione è stata rivista (altrimenti 409 `invalid_state`) e se la decisione è in drift. Azioni per stato (✓ disponibile, ★ suggerita):

        | Stato | `update_spec` | `open_ticket` | `accept` |
        | :---- | :------------ | :------------ | :------- |
        | `superseded` | ★ | ✓ | ✓ |
        | `abandoned` | ★ | ✓ | ✓ |
        | `new` | ✓ (solo se il primo candidato del retrieval viene da una pagina Confluence) | ✓ | ★ |
        | `challenged` | — | ★ | ✓ |

        `update_spec` non è disponibile anche quando la decisione viene da un file del repository (il token è in sola lettura) o quando `CONFLUENCE_WRITE_ENABLED` è falso (ripiego di D25). Un'azione non disponibile risponde 409 `action_unavailable`.
    *   `preview(kind, decision_id, transition_id)` scrive `realignment_previewed`; un'anteprima precedente della stessa decisione e dello stesso tipo passa a `discarded`, come quelle di una transizione rivista di nuovo. Tre tipi:
        *   `update_spec`: nuovo testo generato dal giudice, con il diff. Su Confluence il blocco da sostituire è l'elemento `<p>`, `<li>` o `<td>` del formato storage che contiene la citazione della decisione (confronto dopo la normalizzazione degli spazi); se la citazione non si trova, risponde 409 `action_unavailable`. Per `superseded` il testo nuovo sostituisce il blocco; per `abandoned` il blocco si riscrive dicendo che la decisione non vale più, con il motivo preso dalle prove; per `new`, che non ha una citazione nella spec, si aggiunge un `<p>` dopo il blocco della decisione della baseline più vicina (primo candidato del retrieval che viene da una pagina Confluence), e se non c'è l'azione non è disponibile;
        *   `open_ticket`: issue nel progetto `boards.jira_project_key`, tipo `Task` o, se manca, il primo tipo standard del progetto. Testo da template fisso, senza chiamate ai modelli: titolo `Realign: <spec_statement, troncato a 200 caratteri>`; descrizione con il testo nella spec, il testo attuale, le prove con i link e il link alla pedina; etichetta `helmuth` (un'etichetta per cercare i ticket, non il marcatore). Assegnatario: tra gli archi `person_*` delle issue, PR e pagine citate nelle prove dell'ultima transizione, la persona con l'`observed_at` più recente, se compare tra gli utenti assegnabili del progetto (`GET /rest/api/3/user/assignable/search`); altrimenti la issue resta non assegnata;
        *   `accept`: motivo richiesto.
    *   L'anteprima marca il testo generato dal modello come tale.
    *   `execute(preview_id, user_token)`:
        *   `update_spec`: rilegge la pagina e, se la versione è cambiata dopo l'anteprima, risponde 409 `stale_page_version` e chiede una nuova anteprima. Altrimenti scrive prima la nuova versione su Confluence, poi, in una transazione del backend, `baseline_updated` e `realignment_executed`. Se la scrittura su Confluence riesce e quella nel backend fallisce, l'anteprima passa a `external_done` con la versione scritta, e la richiesta successiva completa i fatti senza riscrivere la pagina.
        *   `open_ticket`: crea la issue (descrizione con `text_to_adf`) con la proprietà `MARKER_KEY` (`helmuth:generated`, file 29) già nel corpo della creazione (campo `properties`), così la issue non esiste mai senza marcatore; poi l'anteprima passa a `external_done` con la chiave creata, e infine si scrivono i fatti. Su un nuovo `execute` da `external_done` si controlla che la proprietà ci sia e, se manca, la si scrive prima dei fatti.
        *   `update_spec` e `open_ticket` scrivono con il token dell'utente che conferma (header `x-forge-oauth-user`): se l'utente non ha il permesso, Confluence o Jira rispondono 403 e l'API risponde 403 `forbidden` (D23).
        *   `accept`: nessuna scrittura esterna.
        *   In tutti i casi registra `realignment_executed` con id esterno e versione scritta (nulli per `accept`); l'effetto sullo stato è nella proiezione (tabella dei fatti). Dopo il commit chiama `refresh_embeddings`.

##### 35. `backend/helmuth/api/` — `board.py`, `setup.py`, `tiles.py`, `decisions.py`, `baseline.py`, `jobs.py`, `transitions.py`, `realign.py`, `mcp_tokens.py`, `rovo.py`, `lifecycle.py`, `health.py`, `errors.py`; `backend/helmuth/services/` — `board_read.py`, `setup.py`, `tiles.py`, `baseline.py`, `board_admin.py`, `mcp_tokens.py` (Create)
*   **Type / Scope**: Router FastAPI e servizi che non hanno un file proprio.
*   **Proposed Changes**:
    *   Un router per file, con le rotte indicate nella colonna «Router» della tabella API. Ognuno valida l'input con pydantic, ricava il contesto da `require_context` (tranne `health`) e delega ai servizi. `require_context` aggiorna `tenants.last_seen_at`, `app_id` ed `environment_id`. `lifecycle.py` gestisce `/forge/uninstalled`: verifica il FIT e cancella la riga del tenant, con la cascata su tutte le tabelle.
    *   `errors.py`: eccezione `ApiError(status, code, message, detail=None)` e gestori di FastAPI che portano `ApiError`, `RequestValidationError` (422 `validation_error`), `BudgetExceeded` (429), `ModelUnavailable` e gli errori HTTP delle fonti (502 `upstream_error`) e ogni altra eccezione (500 `internal_error`) nella forma unica degli errori.
    *   `services/board_read.py`: `read_board(tenant, project_key)` costruisce la risposta di `GET /api/board` dalla proiezione e da `projection.steps` sui fatti della board.
    *   `services/setup.py`: verifica del repository, creazione della board con `board_created` e tile iniziali, avvio del caricamento demo con i controlli dell'endpoint.
    *   `services/tiles.py`: creazione e cancellazione delle tile (con i controlli di posizione), spostamento manuale con l'esempio etichettato.
    *   `services/baseline.py`: avvio dell'estrazione, lettura della bozza, revisione e conferma (`decision_created` con gli embedding della bozza, `baseline_confirmed`, accodamento del replay).
    *   `services/board_admin.py`: «Aggiorna» e cancellazione della board (controllo di `ADMINISTER_PROJECTS` e dei job in corso).
    *   `services/mcp_tokens.py`: elenco, creazione e revoca dei token MCP con il controllo dei permessi.
    *   `board_read.py` costruisce anche la risposta di `GET /api/decisions/{id}/history`, unendo `get_decision_history` e le anteprime `pending`.
    *   `BudgetExceeded` sta in `models/budget.py`, `ModelUnavailable` in `models/llm.py`.

##### 35b. `backend/helmuth/services/issue_check.py`, `backend/helmuth/api/issue_check.py` (Create)
*   **Type / Scope**: Pannello della issue (D13).
*   **Proposed Changes**: Senza board risponde `no_board`; se la issue non è nel progetto della board risponde `other_project`; in entrambi i casi senza chiamare modelli (D18). Altrimenti legge titolo, descrizione e `updated` della issue con il token di sistema, cerca in `issue_checks` l'esito per `(board, issue_key, updated, baseline_seq)` e, se manca, chiama `check_against_spec` e lo salva. `baseline_seq` cambia quando cambiano le decisioni, così un esito non resta vecchio dopo una revisione. Restituisce decisione contraddetta, citazione, sezione e confidenza, oppure `consistent`.

##### 35c. `backend/helmuth/services/personal_data.py` (Create)
*   **Type / Scope**: Privacy.
*   **Proposed Changes**: Funzione `report(tenant, system_token)` chiamata dalla fase 1 del replay (la chiamata si aggiunge nella fase 10; prima il replay non la fa), che a fine report aggiorna `personal_data_reported_at`, quando c'è un token di sistema e l'ultimo reporting del tenant ha più di 7 giorni. Invia gli `account_id` di `account_refs` all'API di reporting dei dati personali di Atlassian, a blocchi da 90. Per gli account che l'API segnala come chiusi, sostituisce l'id con `deleted-account` in `events.actor`, nei payload delle prove, nei campi autore dei payload di `raw_events` e in `link_map` (`atlassian:user:deleted-account`), e valorizza `closed_at`. Endpoint: `POST https://api.atlassian.com/app/report-accounts/`. Al giorno 1 il token di sistema è rifiutato (manca lo scope 2LO `report:personal-data`) e il token dell'utente funziona (204): il reporting gira con il token dell'utente nello stesso punto del replay. La firma diventa `report(tenant, user_token)`.

##### 35d. `backend/helmuth/jobs/purge_inactive.py` (Create)
*   **Type / Scope**: Privacy, rete di sicurezza di `preUninstall` (deviazione D2).
*   **Proposed Changes**: Attività giornaliera del worker, senza token: cancella i tenant con `last_seen_at` più vecchio di 30 giorni, con la cascata su tutte le tabelle.

##### 36. `backend/helmuth/mcp/server.py` (Create)
*   **Type / Scope**: Server MCP.
*   **Proposed Changes**: Server MCP del pacchetto `mcp` (`FastMCP` con `streamable_http_path="/mcp"`; in `mcp` 2.x, la versione oggi in `uv.lock`, `FastMCP` si chiama `MCPServer` in `mcp.server.mcpserver` e altre API cambiano: in T17 si adatta il codice alla 2.x oppure si fissa `mcp<2`; la cui app si aggiunge come `Mount("/", …)` in fondo alle rotte di FastAPI, così risponde su `/mcp` senza il redirect a `/mcp/` che un `Mount("/mcp")` produrrebbe) con le quattro funzioni di sola lettura di `services/drift.py`, descrizioni in inglese, app streamable HTTP montata su `/mcp` con il suo `lifespan` collegato a quello di FastAPI. La protezione dell'host del pacchetto ammette l'hostname Fly dell'app (impostazioni di sicurezza del trasporto, da controllare sulla versione fissata in `uv.lock`). Il middleware risolve la board dal token MCP e aggiorna `last_used_at`.

##### 37. `backend/openapi.json` (Create, generato), `backend/helmuth/export_openapi.py` (Create)
*   **Type / Scope**: Contratto API.
*   **Proposed Changes**: `export_openapi.py` scrive lo schema di FastAPI in `backend/openapi.json`; si lancia con `uv run python -m helmuth.export_openapi`. Il frontend ne ricava i tipi.

##### 38. Test del backend (Create)
*   **Type / Scope**: Test.
*   **Proposed Changes**:
    *   `backend/tests/conftest.py`: fixture `recorded_models`, che sostituisce giudice ed embedding con le risposte registrate in `backend/tests/recordings/*.json` (chiave: hash SHA-256 di modello, schema e prompt). Con `HELMUTH_RECORD=1` la fixture chiama i modelli veri (chiavi dall'ambiente, tetto di spesa attivo) e scrive le risposte mancanti; senza, una risposta mancante fa fallire il test con il prompt che manca. Le registrazioni sono versionate; fixture `pg`, che avvia Postgres con pgvector tramite `testcontainers` (immagine `pgvector/pgvector:pg16`) e applica le migrazioni; fixture `fake_atlassian` e `fake_bitbucket` con `httpx.MockTransport`.
    *   `backend/tests/unit/`:
        *   `test_projection.py`: i casi di `fixtures/projection_cases.json`, più `steps()` che restituisce solo le pedine cambiate, più gli effetti di «Accetta» (anche su `challenged`) e della sostituzione con cambio di tile (D19), azzeramento di `accepted_at` a un nuovo cambio di stato, correzione che cambia tile senza rovina, `baseline_updated` che aggiorna la citazione, passo 0 che raccoglie i fatti fino a `baseline_confirmed`;
        *   `test_layout.py`: primo slot libero, passaggio da 5 a 10 slot, slot fisso nella stessa tile, nuovo slot e rovina al cambio di tile;
        *   `test_aggregation.py`: un caso per ogni classe della piega (file 22) partendo da ciascuno stato, `C+` e `C-` in entrambi gli ordini, `U` dopo una prova impegnata, `E` dopo una contestazione partita da `superseded`, transizione di una decisione `emerged`;
        *   `test_classify.py`: verdetti del giudice tradotti in relazioni, regola dell'impegno, decisione nuova solo se impegnata e confermata dal giudice (D24);
        *   `test_quote_check.py`, `test_commitment.py`, `test_normalize.py` (troncamento, riassunto dei diff, nessun diff grezzo e nessun valore di configurazione nel testo), `test_grouping.py` (finestra dal primo evento), `test_markers.py`;
        *   `test_prompts.py`: il testo delle fonti sta solo dentro `<untrusted_source>`;
        *   `test_crypto.py`: cifratura e decifratura del token, token assente dalle risposte serializzate;
        *   `test_fit.py`: firma, issuer, audience e scadenza con chiavi di test;
        *   `test_mcp_token.py`: token valido, sconosciuto e revocato;
        *   `test_payload_links.py`: chiavi delle issue da titoli, branch e commit; riga `demo_date:` letta e tolta dal testo Bitbucket;
        *   `test_verdict_to_facts.py`: un caso per ogni riga di «Da verdetto a fatti» (file 22), più rifiuto di una proposta e di una decisione `emerged`, precedenza dei verdetti non neutrali sulla decisione nuova, chiusura automatica quando `to_state` torna uguale a `from_state`;
        *   `test_adf.py`: paragrafi, elenchi, menzioni e nodi sconosciuti; andata e ritorno di `text_to_adf`;
        *   `test_registry.py`: un tipo di job senza funzione registrata fallisce con `not_implemented`.
    *   `backend/tests/integration/`:
        *   `test_eventstore.py`: `append` e proiezione nella stessa transazione, `seq` crescente, `processed_at` marcato insieme ai fatti, embedding azzerato al cambio di testo e ricalcolato da `refresh_embeddings`;
        *   `test_budget.py`: somma per tenant e globale, `BudgetExceeded` oltre i tetti, `GET /health/budget` in `warning` a metà tetto, 429 `budget_exceeded` dagli endpoint che controllano il tetto;
        *   `test_errors.py`: ogni riga della tabella degli errori nella forma `{"error", "message", "detail"}`, compresi 422 e 500;
        *   `test_replay.py`: pipeline B sulle risposte registrate con le tre fonti, paginazione Jira con `nextPageToken`, righe precedenti a `time_zero` marcate elaborate senza fatti, PR rifiutata trattata come proposta, versioni Confluence lette con il loro corpo, eventi della issue marcata scartati, archi `person_*` che non uniscono cambiamenti, primo replay dal tempo zero, documenti di specifica esclusi, replay interrotto e ripreso senza doppioni, idempotenza di `raw_events`, un solo `replay` per board, evento in ritardo che aggiunge prove, arresto per tetto di spesa;
        *   `test_baseline.py`: pipeline A sulle risposte registrate, bozza, revisione, conferma e `time_zero`;
        *   `test_load_demo.py`: issue create prima delle pagine e segnaposto sostituiti con le chiavi reali; proprietà delle date simulate; pagine di lavoro con più versioni e link remoti; eventi Bitbucket e archi di `link_map` creati; `occurred_at` simulato (compresi i cambi di stato) e cursori sulle date reali; secondo caricamento nello stesso giorno rifiutato anche dopo `DELETE /api/board`; caricamento fallito che libera il limite; permessi mancanti che fermano il job con `app_missing_permissions`;
        *   `test_setup_repository.py`: `verify` non salva nulla, token non valido rifiutato con 400, `setup/board` salva il token cifrato nella riga della board, seconda board rifiutata;
        *   `test_tenancy.py`: un tenant non legge board, eventi o token di un altro;
        *   `test_realign.py`: preview → execute per i tre tipi, scrittura con il token dell'utente e 403 senza permesso, conflitto di versione, `baseline_updated` dopo `update_spec` e decisione di nuovo `confirmed`, `open_ticket` che lascia la decisione in drift con il marcatore sulla issue, ripresa da `external_done`, tabella delle azioni per stato (409 `action_unavailable`), assegnatario solo se assegnabile, `realignment_stale`;
        *   `test_rovo_mcp.py`: le quattro funzioni rispondono con i campi del file 33 e `board_url`, nessuna scrive fatti; un utente senza `ADMINISTER_PROJECTS` non crea token MCP;
        *   `test_transitions.py`: conferma con `expected_seq` vecchio rifiutata con 409 `stale_seq` e transizione in `detail`; revisione di una transizione che non è l'ultima rifiutata con `invalid_state`; prova nuova dopo una revisione che apre una transizione nuova dallo stato rivisto;
        *   `test_issue_check.py`: progetto senza board senza chiamate ai modelli, cache colpita e mancata, invalidazione al cambio di `baseline_seq`;
        *   `test_tiles.py`: cancellazione di una tile che accoda `reassign_tiles`, transizioni provvisorie verso tile rimaste, nessuna tile creata; pedina con transizione aperta riassegnata dopo la sua revisione; posizione occupata (409) e fuori griglia (422); tile cancellata mentre una transizione la proponeva;
        *   `test_uninstall.py`: la disinstallazione cancella tutti i dati del tenant;
        *   `test_personal_data.py`: account chiusi anonimizzati; reporting chiamato dal replay solo dopo 7 giorni;
        *   `test_worker.py`: all'avvio un job `running` in fase `download` fallisce con `restart_during_download` e uno in fase `process` torna `queued`; stessa regola con `heartbeat_at` più vecchio di 5 minuti; un job di tipo diverso si accoda mentre un altro è in corso e parte dopo; un secondo job dello stesso tipo restituisce l'id del primo; `ModelUnavailable` ferma il job con `model_unavailable` senza marcare il cambiamento;
        *   `test_purge.py`: tenant inattivo da 30 giorni cancellato;
        *   `test_concurrency.py`: due `append` concorrenti sulla stessa board ottengono `seq` distinti e consecutivi; una revisione e un replay concorrenti sulla stessa decisione non scrivono `evidence_added` su una transizione chiusa;
        *   `test_mcp_http.py`: `POST /mcp` senza barra finale risponde senza redirect;

##### 39. `fixtures/projection_cases.json`, `fixtures/board_steps.json` (Create)
*   **Type / Scope**: Casi condivisi.
*   **Proposed Changes**: `projection_cases.json`: sequenze di fatti con lo stato atteso, per i test Python. `board_steps.json`: una risposta di `GET /api/board` con i suoi passi, per i test TypeScript di `stateAt`.

#### Progetto demo e valutazione

##### 40. Formato di `backend/helmuth/demo/scenario.yaml` (contenuto del file 27)
*   **Type / Scope**: Verità nota.
*   **Proposed Changes**:
    *   Chiavi: `spec` (pagina Confluence e README con testo e data simulata), `decisions` (id, testo, tile attesa, citazione, `split`), `issues` (chiave locale come `I12`, titolo, descrizione, `created_at` simulata, `status_changes[]` con stato di arrivo tra `todo`, `in_progress`, `done`, `wont_do` e data simulata, commenti con data simulata), `pages` (pagine di lavoro fuori dalla spec, come note di riunione o ADR: titolo, issue collegata, `versions[]` con testo e data simulata), `pull_requests` (titolo con chiave della issue, descrizione, stato, commenti, commit, riassunti dei diff, date simulate), `drifts` (decisione, etichetta attesa, eventi che lo provano, `split`), `noise` (id degli eventi senza decisioni).
    *   Nei testi le chiavi delle issue sono segnaposto `{{I12}}`; `load_demo`, `seed.py` e `fake_ingest` li sostituiscono con la chiave reale o con una chiave finta coerente (`DEMO-12`).
    *   `split` vale `tune` o `test`: due terzi `tune`, un terzo `test`, scelti in modo che ogni tipo di drift compaia in entrambe le parti (D22).
    *   Spec con 25–35 decisioni annotate.
    *   30–40 issue con commenti e cambi di stato, 3–5 pagine di lavoro con 2–3 versioni ciascuna, e 10–15 PR, tutti con date distribuite su 8 settimane dopo la data della spec. Almeno un drift piantato si prova solo con una versione di una pagina di lavoro, così la demo mostra anche il drift da Confluence.
    *   10–15 drift piantati, con l'etichetta attesa (contestazione, sostituzione, abbandono, decisione nuova, cambio di tile) e gli eventi che li provano. Un «cambio di tile» è una sostituzione il cui nuovo testo appartiene a un'altra tile.
    *   Il 30% degli eventi è rumore senza decisioni.

##### 41. `demo/seed.py` (Create)
*   **Type / Scope**: Script per il nostro sito di sviluppo (D17).
*   **Proposed Changes**: Legge `backend/helmuth/demo/scenario.yaml` e crea sul nostro sito e sul nostro workspace la pagina di spec, le issue con commenti e transizioni, il repository con README e i branch e le PR, con i collegamenti issue ↔ PR tramite chiave nel titolo. Serve al video e a mostrare il Teamwork Graph su un repository vero. Credenziali nostre: token API Atlassian con email per Jira e Confluence, e un token API Atlassian con gli scope Bitbucket di scrittura su repository e PR (un token del singolo repository non può creare il repository; i token del workspace possono richiedere un piano a pagamento), passati come variabili d'ambiente. Al giorno 1 si verifica anche che un token di accesso al repository sia disponibile sul piano gratuito di Bitbucket, per i repository veri (D15). Lo script crea anche il progetto Jira e lo spazio Confluence. Prerequisito, scritto nel README: il workspace Bitbucket collegato al sito Jira. Le date reali non si possono retrodatare: lo script scrive le date simulate nelle stesse proprietà di `load_demo` (`helmuth.demo_date`, `helmuth.demo_comment_dates` e `helmuth.demo_status_dates` sulla issue, `helmuth.demo_date` e `helmuth.demo_version_dates` sulle pagine), e per Bitbucket come riga `demo_date: <ISO>` in fondo a descrizioni, commenti e messaggi dei commit. Per le issue riusa la funzione di creazione di `load_demo`, così le due strade producono gli stessi dati in Jira. Il download di Bitbucket la legge, la usa come `occurred_at` e la toglie dal testo prima di salvarlo.

##### 42. `eval/run_eval.py`, `eval/metrics.py`, `eval/tune.py`, `eval/fake_ingest.py` (Create)
*   **Type / Scope**: Valutazione.
*   **Proposed Changes**:
    *   Ambiente: Postgres locale (lo stesso `testcontainers` dei test), modelli veri con il tetto di spesa, e nessun sito Atlassian: `eval/fake_ingest.py` trasforma lo scenario in `spec_documents`, `raw_events` delle tre fonti (comprese le versioni delle pagine di lavoro e i cambi di stato come `issue_change`) e archi di `link_map`, con le date simulate e la stessa logica del passo 4 di `load_demo` estesa a Jira e Confluence. Così la valutazione misura pipeline e modelli, non le API.
    *   Corrispondenze: una decisione estratta corrisponde a una annotata se una delle due citazioni contiene l'altra dopo la normalizzazione di `quote_check`, altrimenti se il coseno tra gli enunciati è almeno 0,85. Un drift piantato è trovato se la board ha una transizione sulla decisione annotata con la relazione attesa, o una decisione `emerged` che corrisponde alla decisione nuova annotata. Ogni transizione o decisione nuova senza drift piantato corrispondente è un falso drift.
    *   `tune.py` prova una griglia a passi di 0,05 per `TILE_ASSIGN_HIGH`, `TILE_ASSIGN_LOW` (da 0,1) e `DEDUPE_THRESHOLD` (obiettivo: F1 dell'assegnazione delle tile e della deduplica) e per `NEW_DECISION_THRESHOLD` (obiettivo: F1 dei drift con al massimo 3 falsi drift), sugli elementi `split: tune`, e scrive i valori in `eval/results/thresholds.env`. Le soglie non cambiano i prompt, quindi i modelli si chiamano una volta sola: `tune.py` calcola prima tutti gli embedding e tutte le risposte del giudice che una qualsiasi combinazione della griglia potrebbe chiedere (coppie nella fascia più larga di `tile_assign`, coppie sopra la soglia più bassa di deduplica, conferme di decisione nuova), le salva in `eval/results/cache/` con la chiave delle registrazioni dei test, e poi prova la griglia senza chiamate. Stima: meno di 5 USD per una corsa completa; `--max-usd` (predefinito 10) ferma la corsa se la spesa lo supera.
    *   `run_eval.py --split test` esegue pipeline A e B su tutto lo scenario (le pipeline girano sempre su tutti gli eventi), calcola recall e precision solo sugli elementi `split: test` e conta i falsi drift su tutto lo scenario. Lavora sui dati di `fake_ingest` con le soglie fissate e `scenario.yaml` come verità, e calcola le metriche per stadio (vedi «Valutazione»): precision e recall dell'estrazione, recall@K, matrice di confusione sulle 6 relazioni, drift end-to-end, con i conteggi accanto alle percentuali. Misura anche costo e latenza per evento, confrontati con l'obiettivo dei Non-Functional Requirements (D16).
    *   I risultati vanno in `eval/results/`, escluso da git.

#### Documentazione

##### 43. `docs/tickets/helmuth.md` (Create, da `to-tickets`)
*   **Type / Scope**: Ticket e stato dell'implementazione.
*   **Proposed Changes**: Scritto da `to-tickets` a partire da questo documento, aggiornato da `implement`.

### Ordine di costruzione

Ogni fase finisce con un criterio di uscita verificabile; la fase successiva parte solo quando il criterio regge.

1. **Giorno 1 (10 dicembre): verifiche.** In forma minima: file 3 (moduli `jira:projectPage`, `confluence:spacePage`, trigger di disinstallazione, remote ed endpoint), 4, 5, 6 e 7 (una pagina che chiama `GET /health` con `invokeRemote`), 14c, 16, 18, 19 e `api/health.py` del file 35, che serve anche al controllo di Fly. *Uscita:* esito scritto di queste verifiche, e decisione su D14 e D15:
    *   una chiamata `invokeRemote` dalla pagina di progetto arriva al backend con FIT valido;
    *   query del Teamwork Graph (D14);
    *   un token del repository legge PR, commenti, commit, diff e file (D15);
    *   `baseUrl` per ambiente;
    *   evento di disinstallazione verso il remote;
    *   il token di sistema legge e scrive pagine Confluence, con il modulo `confluence:spacePage` installato (D25);
    *   il parametro di OpenRouter che esclude i provider che conservano i dati;
    *   endpoint di reporting dei dati personali e token che accetta;
    *   `invokeRemote` con `path` completo e forma del payload delle action Rovo;
    *   un modello per `JUDGE_MODEL` che regge schema JSON stretto con `data_collection: deny`;
    *   timeout di una chiamata Forge Remote (atteso intorno ai 25 secondi);
    *   disponibilità del token di accesso al repository sul piano gratuito di Bitbucket;
    *   scope delle proprietà di pagina Confluence;
    *   formato dell'URL della pagina di progetto e lettura del parametro `decision` (link alla board).
2. **Fondamenta del backend.** File 2, 17, 20–24 (con `registry.py`: i tipi di job senza funzione falliscono con `not_implemented`), 38 (`conftest.py`), 39. Il file 1 si scrive nella fase 11, quando i passi sono stabili. *Uscita:* `uv run pytest tests/unit/test_projection.py tests/unit/test_layout.py tests/unit/test_registry.py tests/integration/test_eventstore.py tests/integration/test_concurrency.py` passa. In questa fase `test_eventstore.py` controlla solo che l'embedding si azzeri; il ricalcolo si prova nella fase 3, quando esiste `models/embeddings.py`.

   Regola per tutte le fasi: i casi di un test che riguardano un endpoint entrano nell'uscita della fase che crea quell'endpoint. `test_errors.py`, `test_budget.py` e `test_tenancy.py` crescono così di fase in fase: ogni fase aggiunge i casi dei suoi endpoint e la sua uscita richiede tutti i casi scritti fino a lì.
3. **Client e pipeline A.** File 25, 28 (con `adf.py`), 30, 32. *Uscita:* `test_baseline.py` (parte di estrazione), `test_budget.py` (parte di `charge` e `check`), `test_adf.py`, `test_payload_links.py` e il caso di ricalcolo di `test_eventstore.py` passano.
4. **API, UI minima e dati demo.** File 19 nella forma completa, 27, 35 (`errors.py`, `board.py`, `setup.py`, `baseline.py`, `jobs.py`, `health.py`; servizi `board_read.py`, `setup.py`, `baseline.py` e `board_admin.py`), 37, 40, 41, 5–7, 11, 12. `App.tsx` mostra l'elenco testuale delle decisioni al posto della board (file 6). Tra i test del frontend entrano `SetupWizard.test.tsx` e `BaselineReview.test.tsx`. *Uscita:* `test_load_demo.py`, `test_setup_repository.py`, `test_baseline.py` (revisione e conferma), `test_errors.py`, `test_budget.py` e `test_tenancy.py` nei casi di questa fase, e i due test del frontend passano, `seed.py` popola il sito di sviluppo, e la baseline del progetto demo si conferma dalla UI.
5. **Replay e classificazione.** File 26, 26b, 29, 31, 33 (tutto il file: le funzioni in sola lettura servono anche al pannello della pedina), 35 (`transitions.py`, `tiles.py`, `decisions.py`; servizio `tiles.py`). *Uscita:* `test_replay.py`, `test_verdict_to_facts.py`, `test_transitions.py`, `test_tiles.py` e `test_worker.py` passano; un replay sul progetto demo scrive transizioni.
6. **Valutazione.** File 42. Il 16 dicembre c'è la verifica di scope di D11. *Uscita:* `tune.py` e `run_eval.py --split test` producono soglie e metriche.
7. **Board e riallineamento.** File 8–10, 13, 15 (board, pannello, anteprima), 34, 35 (`realign.py`). *Uscita:* test del frontend di board, pannello e anteprima e `test_realign.py` passano; CUJ 1, 3 e 4 funzionano sul sito di sviluppo (CUJ 2, «Aggiorna», arriva con il banner nella fase 9).
8. **Rovo.** File 35 (`rovo.py`), moduli `action` e `rovo:agent` del file 3. *Uscita:* `test_rovo_mcp.py` (parte Rovo) passa e CUJ 6 funziona sul sito di sviluppo.
9. **Timeline e animazioni.** File 14 (timeline e banner), 15 (timeline, banner). *Uscita:* CUJ 2 e CUJ 5 funzionano.
10. **MCP, pannello della issue, privacy** (i primi tagli di D11 sono MCP e pannello). File 3 (modulo `jira:issuePanel`), 14 (token), 14b, 35 (`mcp_tokens.py`, `lifecycle.py`, servizio `mcp_tokens.py`), chiamata di `personal_data.report` nel replay, attività giornaliera di pulizia nel worker, 35b, 35c, 35d, 36. *Uscita:* CUJ 9, una chiamata MCP, `test_uninstall.py`, `test_personal_data.py` e `test_purge.py` passano.
11. **Produzione.** File 1. Deploy del backend su Fly (`fly deploy`) e dell'app con `forge deploy -e production`; nella developer console si attiva la distribuzione dell'app e si copia il link di installazione, che va nel README e nel form Devpost. Servizio di uptime esterno (UptimeRobot, piano gratuito) con un solo controllo di parola chiave su `/health/budget` ogni 120 minuti (deviazione D25), installazione dal link su un sito pulito, poi blocco dei deploy (D26). *Uscita:* l'E2E manuale del Verification Plan passa, partendo dal link di installazione.
12. **Video.** *Uscita:* video pubblico in inglese sotto i 5 minuti (G9).

Il file 43 non è in nessuna fase: lo scrive `to-tickets` prima di iniziare.

### Verification Plan

*   **Build**: `cd forge-app && npm run build` (compila board e pannello della issue); `cd backend && docker build .`; `cd forge-app && forge lint`.
*   **Unit Tests**: `cd backend && uv run pytest tests/unit`; `cd forge-app && npm test` (vitest dei due progetti).
*   **Integration**: `cd backend && uv run pytest tests/integration` (richiede Docker).
*   **Static Analysis**: `cd backend && uv run ruff check . && uv run mypy helmuth`; `cd forge-app && npm run lint`; `cd forge-app/static/board && npm run check:api`; `cd backend && uv run python -m helmuth.export_openapi && git diff --exit-code openapi.json`.
*   **Test Coverage Requirement**: `cd backend && uv run pytest --cov=helmuth --cov-fail-under=80`, con la copertura limitata in `pyproject.toml` a `helmuth/domain`, `helmuth/pipeline/commitment.py`, `helmuth/pipeline/quote_check.py`, `helmuth/pipeline/classify.py`, `helmuth/ingest/normalize.py`, `helmuth/ingest/grouping.py`, `helmuth/models/budget.py`, `helmuth/eventstore.py`.
*   **Valutazione**: `cd backend && uv run python ../eval/tune.py` e poi `uv run python ../eval/run_eval.py --split test`. Soglie di accettazione da G2 e G3 (recall e precision sugli elementi `split: test`, falsi drift su tutto lo scenario, come li riporta `run_eval.py`): estrazione con recall ≥ 0,8 e precision ≥ 0,7, drift con recall ≥ 0,7 e al massimo 3 falsi drift su tutto il progetto demo; costo del replay sotto 2 USD e durata sotto 10 minuti.
*   **E2E manuale**: su un sito pulito si eseguono:
    1. installazione e «Carica progetto demo»;
    2. CUJ 1–9 in ordine;
    3. una issue creata a mano seguita da «Aggiorna»;
    4. una chiamata MCP da Claude Code con il token;
    5. collegamento di un repository vero con un token;
    6. disinstallazione, controllando che i dati del sito spariscano.

### Decisioni implementative

- **DI1: La proiezione esiste solo nel backend; la timeline riceve i passi già calcolati.**
  Perché: le regole di stato scritte due volte (TypeScript e Python) possono divergere, e con 50–100 fatti i passi pesano pochi KB.
  Alternativa scartata: proiezione duplicata nella UI con fixture comuni, che raddoppia il codice di dominio.
  Difficile da cambiare: no
- **DI2: Le decisioni in bozza stanno in una tabella `draft_decisions`, fuori dall'event store, fino alla conferma della baseline.**
  Perché: l'architettura scrive i fatti `decision_created` solo alla conferma; la bozza è uno stato di lavoro.
  Alternativa scartata: uno stato `draft` nelle decisioni, che obbligherebbe a scrivere e poi annullare fatti.
  Difficile da cambiare: sì (schema dei dati)
- **DI3: `processed_at` si marca per cambiamento, nella stessa transazione dei fatti; i cursori coprono solo il download.**
  Perché: un replay interrotto deve riprendere senza doppioni e senza ripagare le chiamate ai modelli già fatte (lo verifica `test_replay.py`).
  Alternativa scartata: cursori e `processed_at` solo a fine job, che duplica i fatti dopo un crash.
  Difficile da cambiare: no
- **DI4: Colonne complete dello schema, con `seq` per ordinare la timeline ed embedding a 1536 dimensioni (`openai/text-embedding-3-small`), senza indice vettoriale.**
  Perché: chi implementa non deve progettare lo schema; con meno di qualche centinaio di decisioni la ricerca esatta basta.
  Alternativa scartata: un modello di embedding con dimensioni diverse; cambiare modello richiede una migrazione.
  Difficile da cambiare: sì (schema dei dati)
- **DI5: Le prove che arrivano su una transizione aperta si aggiungono con il fatto `evidence_added`; l'id di una transizione è l'id dell'evento `transition_proposed`.**
  Perché: la regola «Una decisione, più eventi» richiede di accumulare prove in un event store che accetta solo aggiunte.
  Alternativa scartata: un nuovo `transition_proposed` che sostituisce il precedente, che spezza la cronologia della pedina.
  Difficile da cambiare: sì (schema dei dati)
- **DI6: Le quattro action Rovo hanno un endpoint ciascuno (`/rovo/<action>`); `helmuth-api` non ha `route.path`.**
  Perché: `route.path` di un endpoint Forge è fisso, quindi un solo endpoint non può servire più percorsi.
  Alternativa scartata: un endpoint unico che smista per un campo del payload, che dipende da cosa Rovo mette nel payload (non verificato).
  Difficile da cambiare: no
- **DI7: Il giudice classifica una decisione estratta con tutti i suoi candidati in una sola chiamata, con output JSON per candidato.**
  Perché: con il solo giudice (D16) una chiamata per coppia moltiplicherebbe costo e latenza per K.
  Alternativa scartata: una chiamata per coppia, più semplice da valutare ma K volte più cara.
  Difficile da cambiare: no
- **DI8: Tutto l'I/O del backend è asincrono; un solo processo, una sola macchina Fly (`fly scale count 1`, sospesa quando non serve; deviazione D22), worker con fino a 4 job in parallelo su tenant diversi.**
  Perché: token in memoria e worker vivono nel processo; il parallelismo copre più giudici Codegeist insieme.
  Alternativa scartata: worker in un processo separato, che richiede di passare i token tra processi.
  Difficile da cambiare: no
- **DI9: Replay a due velocità: normalizzazione ed estrazione in parallelo; retrieval, classificazione e scrittura in serie per data.**
  Perché: è pensata per stare nei 10 minuti senza perdere l'ordine deterministico; la durata si misura con `run_eval.py`.
  Alternativa scartata: tutto in serie, che rende fragile l'obiettivo di durata.
  Difficile da cambiare: no
- **DI10: Il marcatore è la proprietà dell'entità con chiave `helmuth:generated` (costante `MARKER_KEY`), solo sulle issue create dai riallineamenti.**
  Perché: in un commento Jira (ADF) non esiste una riga invisibile, e le pagine di spec sono già escluse dal replay (D21).
  Alternativa scartata: proprietà sulla pagina e riga invisibile nel commento.
  Difficile da cambiare: no
- **DI11: Il token del repository sta in `boards.repo_token_encrypted`, cifrato con Fernet; la chiave è un segreto del container.**
  Perché: un furto del solo database non espone il token, e la cancellazione della board lo cancella.
  Alternativa scartata: una tabella separata dei segreti, una join in più senza vantaggi con una board per installazione.
  Difficile da cambiare: no
- **DI12: `update_spec` sostituisce l'elemento `<p>`, `<li>` o `<td>` del formato storage che contiene la citazione; non è disponibile per le decisioni che vengono da file del repository.**
  Perché: la citazione è il testo che `quote_check` ha già verificato nel documento, quindi è l'ancora per trovare il blocco; il token del repository è in sola lettura.
  Alternativa scartata: riscrivere tutta la sezione, che tocca testo non legato alla decisione.
  Difficile da cambiare: no
- **DI13: Il drift «cambio di tile» si rileva con `tile_assign` sul nuovo testo delle transizioni `supersedes`; la riassegnazione dopo la cancellazione di una tile è un job `reassign_tiles`.**
  Perché: la classificazione decide solo la relazione tra testi, non la tile.
  Alternativa scartata: riassegnazione sincrona nella `DELETE`, che rischia di superare il timeout di Forge Remote (valore da verificare al giorno 1).
  Difficile da cambiare: no
- **DI14: Soglie con valori iniziali in `.env.example`; la fascia incerta della tile ha due limiti (`TILE_ASSIGN_HIGH`, `TILE_ASSIGN_LOW`).**
  Perché: le fasi 4 e 5 devono girare prima della taratura.
  Alternativa scartata: nessun valore iniziale, che blocca i test end-to-end.
  Difficile da cambiare: no
- **DI15: Le date simulate della demo stanno nella proprietà `helmuth.demo_date` per Jira e Confluence, e diventano `raw_events.occurred_at` al download.**
  Perché: il replay ordina per `occurred_at` prima della normalizzazione, e le date non devono arrivare ai modelli (D17).
  Alternativa scartata: una riga nel testo letta dal normalizzatore, troppo tardi per l'ordinamento e visibile ai modelli.
  Difficile da cambiare: no
- **DI16: Riassunto dei diff di dipendenze e configurazione senza modelli (pacchetti e chiavi cambiati, al massimo 20 righe).**
  Perché: rispetta il vincolo «mai diff grezzi» ai fornitori di modelli, senza costi.
  Alternativa scartata: riassunto con il giudice, che manderebbe il diff grezzo al fornitore.
  Difficile da cambiare: no
- **DI17: Sprite come matrici di pixel in TypeScript disegnate su canvas; drag and drop nativo di HTML5.**
  Perché: nessun asset da produrre con strumenti esterni e nessuna dipendenza nuova.
  Alternativa scartata: file PNG e una libreria di drag and drop.
  Difficile da cambiare: no
- **DI18: Il pannello della issue è un progetto Vite separato che importa il client del board con un alias (`@board-api`).**
  Perché: la Custom UI vuole una cartella con `index.html` per risorsa; l'alias evita gli import relativi tra progetti.
  Alternativa scartata: un pacchetto condiviso, una cartella in più da mantenere.
  Difficile da cambiare: no
- **DI19: Neon con endpoint diretto e autosospensione attiva (piano Free); Fly e Neon a Francoforte.**
  Perché: l'endpoint diretto evita problemi con i prepared statement di `psycopg` 3; con l'autosospensione il database si ferma quando nessuno usa l'app e resta nelle ore del piano Free, al prezzo di qualche centinaio di millisecondi alla prima query dopo una pausa (deviazione D22).
  Alternativa scartata: endpoint in pool con prepared statement disattivati.
  Difficile da cambiare: no
- **DI20: Tetto di spesa calcolato dai token restituiti dai modelli e dai prezzi in configurazione: 0,50 USD al giorno per installazione, 2 USD al giorno in totale (D18, deviazione D22).**
  Perché: D18 chiede un tetto; i prezzi in configurazione evitano di dipendere da un'API di costo del fornitore.
  Alternativa scartata: leggere il costo dall'API di OpenRouter, che lega il calcolo a un solo fornitore.
  Difficile da cambiare: no
- **DI21: Il progetto demo usa lo stato Done con risoluzione o etichetta «Won't Do» al posto di uno stato dedicato; la regola dell'impegno guarda la categoria Done.**
  Perché: un sito pulito non ha uno stato «Won't Do» nel workflow predefinito, e l'app non deve modificare il workflow del giudice Codegeist.
  Alternativa scartata: creare uno stato nel workflow, che richiede permessi di amministrazione.
  Difficile da cambiare: no
- **DI22: OpenRouter con `provider.data_collection: deny`; il testo delle fonti nei prompt sta in un blocco `<untrusted_source>`.**
  Perché: requisiti di privacy e di prompt injection dei Non-Functional Requirements e dei Rischi.
  Alternativa scartata: elenco fisso di provider, da aggiornare a mano.
  Difficile da cambiare: no
- **DI23: La timeline segue l'ordine di scrittura (`seq`); le barre per giorno usano `occurred_at`.**
  Perché: con lo stesso ordine della proiezione l'ultimo passo coincide con la board di oggi, anche quando arrivano eventi in ritardo.
  Alternativa scartata: ordine per `occurred_at`, che può dare uno stato finale diverso da quello materializzato.
  Difficile da cambiare: no
- **DI24: Conferma ottimistica delle transizioni con `expected_seq`; 409 se nel frattempo sono arrivate prove.**
  Perché: l'utente non deve confermare uno stato che non ha visto.
  Alternativa scartata: blocco della transizione durante il replay, che ferma l'utente per tutta la durata del job.
  Difficile da cambiare: no
- **DI25: L'allarme di spesa e di disponibilità passa dal servizio di uptime esterno, con un controllo di parola chiave su `GET /health/budget` ogni 120 minuti.**
  Perché: nessuna dipendenza nuova per mandare mail; un backend giù non risponde con la parola chiave, quindi un solo controllo copre i due allarmi; ogni 120 minuti macchina e database restano sospesi quasi sempre (deviazione D25).
  Alternativa scartata: un servizio di invio mail nel backend.
  Difficile da cambiare: no
- **DI26: Da verdetto a fatti con `evidence_attached` per le conferme senza transizione aperta; rifiuto = correzione allo stato di partenza.**
  Perché: le conferme non devono riempire il contatore «da confermare», e l'architettura («Human in the loop») prevede solo gli esiti `confirmed` e `corrected`.
  Alternativa scartata: una transizione provvisoria anche per le conferme, che chiede all'utente di confermare cose che non cambiano.
  Difficile da cambiare: sì (schema dei dati)
- **DI27: Retrieval e classificazione per decisione estratta, non per cambiamento intero.**
  Perché: un cambiamento può contenere più decisioni, e l'embedding di un testo misto confonde i candidati.
  Alternativa scartata: un embedding per cambiamento, più economico ma meno preciso.
  Difficile da cambiare: no
- **DI28: Il reporting dei dati personali gira dentro il replay, quando c'è un token; la pulizia dei siti inattivi gira senza token.**
  Perché: i token Forge arrivano solo con una chiamata dell'utente; il worker li tiene in memoria solo per la fase di download dei job avviati da quella chiamata, e un'attività pianificata non ne ha.
  Alternativa scartata: un job settimanale, che non avrebbe un token con cui chiamare l'API.
  Difficile da cambiare: no
- **DI29: Le date simulate dei commenti stanno in una proprietà della issue (`helmuth.demo_comment_dates`).**
  Perché: la ricerca JQL restituisce le proprietà delle issue in una chiamata; quelle dei commenti richiederebbero una chiamata per commento.
  Alternativa scartata: proprietà su ogni commento.
  Difficile da cambiare: no
- **DI30: Le 7 tile proposte hanno descrizioni in inglese fisse in `default_tiles.py`.**
  Perché: la descrizione è il testo che `tile_assign` confronta, quindi decide l'assegnazione delle decisioni demo.
  Alternativa scartata: descrizioni generate dal giudice, non ripetibili tra un caricamento e l'altro.
  Difficile da cambiare: no
- **DI31: Valutazione su Postgres locale con `fake_ingest`, modelli veri e regole di corrispondenza per citazione o coseno ≥ 0,85.**
  Perché: misura pipeline e modelli senza dipendere dalle API Atlassian, e rende ripetibili G2 e G3.
  Alternativa scartata: valutazione su un sito vero, lenta e soggetta ai limiti delle API.
  Difficile da cambiare: no
- **DI32: I job di un tenant girano uno alla volta in ordine di arrivo; al massimo un job per tipo in coda o in corso (indice unico parziale su `jobs`).**
  Perché: replay, estrazione e riassegnazione scrivono fatti sulla stessa board, e un job di tipo diverso non deve essere scambiato per «già in corso».
  Alternativa scartata: un solo job per board di qualsiasi tipo, che fa sparire la riassegnazione o l'estrazione accodata durante un replay.
  Difficile da cambiare: sì (schema dei dati)
- **DI33: Ripartenza del worker decisa da `jobs.phase` e `heartbeat_at`: in download il job fallisce, in elaborazione riprende.**
  Perché: con una sola macchina ogni job `running` trovato all'avvio è orfano, e solo la fase di download ha bisogno dei token persi.
  Alternativa scartata: rimettere in coda tutti i job dopo 5 minuti, che riavvia un download senza token.
  Difficile da cambiare: sì (schema dei dati)
- **DI34: Una transizione il cui stato ricalcolato torna uguale a quello di partenza si chiude da sola con `actor: system`.**
  Perché: una contestazione chiusa senza cambiamenti non deve chiedere una conferma all'utente.
  Alternativa scartata: lasciarla aperta, che riempie il contatore di transizioni senza cambiamento.
  Difficile da cambiare: no
- **DI35: Si può rivedere solo l'ultima transizione di una decisione; le prove dopo una revisione aprono una transizione nuova.**
  Perché: rivedere una transizione vecchia mentre ce n'è una più recente renderebbe ambiguo lo stato attuale.
  Alternativa scartata: ricalcolare tutte le transizioni successive, che riscrive la cronologia.
  Difficile da cambiare: no
- **DI36: Azioni di riallineamento per stato (tabella nel file 34). «Aggiorna la spec» e «Accetta» riportano la decisione fuori dal drift; «Apri ticket» la lascia in drift.**
  Perché: dopo l'aggiornamento la spec dice la stessa cosa del progetto (D21); un ticket aperto è solo un impegno a tornare alla spec.
  Alternativa scartata: chiudere il drift anche con il ticket, che nasconde una differenza ancora reale.
  Difficile da cambiare: no
- **DI37: Il progetto demo crea prima le issue e poi le pagine, con segnaposto `{{I12}}` sostituiti dalle chiavi reali; include pagine di lavoro con più versioni.**
  Perché: le chiavi delle issue si conoscono solo dopo la creazione, e senza pagine fuori dalla spec la demo non mostrerebbe drift da Confluence.
  Alternativa scartata: chiavi fisse nel testo, che non corrispondono a quelle del sito del giudice.
  Difficile da cambiare: no
- **DI38: Embedding azzerato quando cambia il testo di una decisione e ricalcolato da `refresh_embeddings`.**
  Perché: la proiezione resta pura, senza chiamate ai modelli, e il retrieval non usa mai un embedding del testo vecchio.
  Alternativa scartata: calcolare l'embedding dentro `append`, che mette una chiamata di rete dentro la transazione.
  Difficile da cambiare: no
- **DI39: Il raggruppamento usa solo archi tra oggetti; gli archi verso le persone non uniscono cambiamenti.**
  Perché: una persona lavora su molte issue, e unirle tutte creerebbe cambiamenti enormi e senza senso.
  Alternativa scartata: usare tutti gli archi di `link_map`.
  Difficile da cambiare: no
- **DI40: Il limite giornaliero del demo sta in `tenants` e si libera se il caricamento fallisce prima di creare la board.**
  Perché: deve sopravvivere alla cancellazione della board, ma un errore non deve bloccare il giudice per un giorno.
  Alternativa scartata: limite nella riga della board, che si azzera cancellandola.
  Difficile da cambiare: no

- **DI41: L'aggregazione è una piega da sinistra con cinque classi di prova (tabella nel file 22); l'ultima prova impegnata decide.**
  Perché: rende `next_state` una funzione totale, testabile caso per caso, e segue la regola dell'architettura «lo stato dipende dall'insieme delle prove».
  Alternativa scartata: decidere sull'insieme senza ordine, che non distingue una sostituzione poi abbandonata da un abbandono poi sostituito.
  Difficile da cambiare: no
- **DI42: La timeline parte da `baseline_confirmed`: i fatti della bozza formano un unico passo 0 datato `time_zero`.**
  Perché: quando la board nasce `time_zero` non esiste ancora, e l'event store non riscrive i fatti.
  Alternativa scartata: riscrivere `occurred_at` alla conferma, che rompe la regola «solo aggiunte».
  Difficile da cambiare: no
- **DI43: Nelle richieste sincrone le chiamate ai modelli hanno un solo nuovo tentativo e una scadenza di 12 secondi (deviazione D3); i tentativi lunghi valgono solo nei job.**
  Perché: Forge Remote chiude la chiamata intorno ai 25 secondi, e la UI deve ricevere un errore nella forma prevista.
  Alternativa scartata: la stessa politica dei job, che supera il timeout e restituisce un errore di Forge.
  Difficile da cambiare: no
- **DI44: La pulizia dei siti inattivi e il ripiego di D25 sono interruttori di configurazione (`PURGE_INACTIVE_ENABLED`, `CONFLUENCE_WRITE_ENABLED`), decisi dalle verifiche del giorno 1: entrambi restano ai valori iniziali (`false`, `true`), perché `preUninstall` raggiunge il backend e il token di sistema scrive su Confluence.**
  Perché: sono ripieghi dell'architettura, da accendere solo se la verifica fallisce; la pulizia sempre accesa cancellerebbe board di valutatori tornati dopo 30 giorni.
  Alternativa scartata: comportamento fisso nel codice.
  Difficile da cambiare: no

--------------------------------------------------------------------------------

*Drafted with EGM*
