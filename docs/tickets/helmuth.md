# Ticket — Helmuth

Design doc: docs/designs/helmuth.md (commit e0c7ffe; D27 dal commit 7537274)
Criteri approvati: sì (2026-12-09); T22 sì (2026-12-10); T23 sì (2026-12-11); T24, T25, T26 e T16 rivisto: sì (2026-12-11); T27 sì (2026-12-11); T28 e T29 sì (2026-12-12)
Comando test: `cd backend && uv run pytest` · `cd forge-app && npm test`
Branch: feat/helmuth

Stati: `todo` · `in-corso` · `attesa-umano` · `fatto` · `bloccato`

Riferimenti: «Piano, file N» rimanda al file N di «Target Files to Create/Modify» nel design doc; «Piano, fase N» all'«Ordine di costruzione».

---

## T0 · Fondamenta del progetto e verifiche del giorno 1   [fatto]
Tipo: setup
Fonte: Decisioni (D10, D14, D15, D25); Piano, introduzione, file 2–5, 16, 18; Piano, fase 1
Dipende da: —
Codice esistente toccato: `.gitignore`
Esecutore: claude
Obiettivo: Il repository ha le cartelle `forge-app/`, `backend/`, `demo/`, `eval/`, `fixtures/` con strumenti di build, test e lint funzionanti. Un'app Forge minima, installata sul sito di sviluppo, raggiunge il backend su Fly. Gli esiti delle verifiche del giorno 1 sono scritti nel Registro di questo ticket e decidono D14, D15, D25 e gli interruttori di configurazione.
Accettazione:
- T0-A1 — Dato il repository appena clonato, quando si lanciano i comandi di build, test e lint del Verification Plan, allora terminano senza errori (con zero test, dove non ce ne sono ancora).
- T0-A2 — Dato il backend deployato su Fly con il database Neon, quando la pagina Helmuth del progetto Jira di sviluppo chiama `GET /health` con `invokeRemote`, allora riceve 200 e il backend ha verificato il token di invocazione Forge (FIT).
- T0-A3 — Dato l'elenco delle verifiche della fase 1 del piano, quando ognuna è stata provata, allora il Registro riporta per ciascuna l'esito (funziona / non funziona / alternativa scelta), e i valori di `PURGE_INACTIVE_ENABLED` e `CONFLUENCE_WRITE_ENABLED` sono fissati di conseguenza.
Fuori scope: tabelle del database, logica di dominio, interfaccia oltre alla pagina di prova.
Registro:
- base: aa8447e
- Ambiente: Forge CLI e flyctl non installati, nessun login Atlassian/Fly; demone Docker spento. A2 e A3 richiedono gli account dell'utente.
- test congelati: 5c0da79 — backend/tests/conftest.py, backend/tests/unit/test_fit.py, backend/tests/unit/test_health.py, backend/tests/unit/test_scaffold.py
- Non testabili in automatico: A2 end-to-end (sito Atlassian reale, Fly, Neon) e A3 (verifiche manuali del giorno 1); coperte da test solo le parti del backend di A2 (`/health`, `verify_fit`).
- esecutore: claude — commit 219f041
- Verificato in locale: `uv run pytest tests/unit` (32 passati), `ruff check`, `mypy helmuth`, `export_openapi` senza differenze, `npm run build`, `npm test` (zero test), `npm run lint`, `check:api`, `docker build` e `/health` nel container (200 senza FIT, 401 `invalid_fit` con FIT non valido).
- Non verificabile qui: `forge lint` (chiede `forge login`); la copertura del Verification Plan si potrà misurare solo quando esisteranno i moduli che elenca.
- Scelte locali: `GET /health` risponde 200 senza autenticazione (Fly, uptime) e, se arriva l'header `authorization`, verifica il FIT e risponde `fit: valid` oppure 401 `invalid_fit`: così A2 si prova sul sito. `release_command = "alembic upgrade head"` non è ancora in `fly.toml` perché Alembic e le tabelle sono fuori scope: entra con la prima migrazione (T1). TypeScript fissato alla serie 5 per compatibilità con typescript-eslint. `manifest.yml` ha un id app segnaposto finché non si esegue `forge register`.
- review: correttezza e conformità. IMPORTANTI corretti nel giro di fix (commit 176d915): `.pyc` tolti dall'indice, cartella `tests/integration` che esce con 0 senza test, test di `/health` con FIT valido e non valido (`test_health_fit.py`).
- Verifica del fix: il nuovo `tests/integration/conftest.py` ha lo stesso nome di modulo di `tests/conftest.py`, quindi `uv run pytest` lanciato su tutta la cartella `tests` (anche con `--cov`) si ferma con un errore di import in `test_fit.py`. `tests/unit` e `tests/integration` lanciati separatamente passano. Secondo giro non ammesso.
- MINORI: il JWKS si riscarica a ogni `kid` sconosciuto, senza un intervallo minimo; una risposta JWKS non JSON produce un 500 invece di `invalid_fit`.
- Nota: durante la verifica un revisore ha eseguito per errore `git checkout 219f041` e poi è tornato su `feat/helmuth`; stato controllato, nessun file cambiato.

- **Chiusura (2026-12-09):** sha finale 0214405. Review: correttezza e conformità, un giro di fix (176d915) più la correzione autorizzata dall'utente (885f10b); verifica delle modifiche successive alla review: correttezza OK, conformità OK dopo le decisioni dell'utente su D2 e D4. A1, A2 e A3 soddisfatti. Deviazioni: D1, D2, D4 accettate; D3 aperta (non riguarda T0, riguarda T13, T15, T17, T18). Design doc aggiornato il 2026-12-09 con D1, D2, gli esiti del giorno 1 e Q12 per D3 (aperta).
- MINORI: JWKS riscaricato a ogni `kid` sconosciuto senza intervallo minimo; risposta JWKS non JSON che produce 500; `.gitignore` esclude `.github/` (se servirà la CI va rivisto).
- Promemoria fuori dal codice: la pagina «Helmuth probe …» creata dalle prove è nello spazio personale Confluence dell'utente, da cancellare a mano.

**Storico, risolto:**
1. ~~*Errore sul comando `pytest` completo.*~~ Risolto su decisione dell'utente (2026-12-09): `backend/tests/integration/__init__.py`, commit 885f10b. Il revisore di conformità, in modalità verifica, conferma che `pytest`, `pytest --cov` (91%), `tests/unit` e `tests/integration` escono con 0 e che i test congelati sono intatti.
- Neon (2026-12-09): progetto `restless-smoke-92370268` collegato con `neon init --no-config` da `backend/` (niente `neon.ts`: il backend è Python). Regione aws-eu-central-1, Postgres 18, pgvector disponibile, connessione provata dal backend. Un solo branch, `production`. `backend/.env.local` (scritto da Neon) e `backend/.env` (con `DATABASE_URL` sull'endpoint diretto, schema `postgresql+psycopg`, DI19) sono esclusi da git. Plugin Neon installato in Claude Code (scope utente).
- Forge (2026-12-09): login fatto dall'utente; Developer Space `codegeist_hackathon` creato dall'utente; `forge register Helmuth` riuscito (termini accettati su autorizzazione dell'utente), id `ari:cloud:ecosystem::app/5c0757b0-719c-4ec6-a5cb-ce59e4f7b53b`, ambienti development, staging e production. Q11: il nome è libero. `FORGE_APP_ID` in `backend/.env`. `forge lint` pulito dopo aver aggiunto `storage.inScopeEUD: true` al remote: il lint lo richiede quando `operations` contiene `storage`; vale `true` perché il backend salva contenuti di Jira e Confluence e id di account (nessuna data residency, coerente con i Non-Goals su «Runs on Atlassian»). Il design non nomina il campo: da aggiungere al file 3.
- Nota per T17: `uv.lock` ha `mcp` 2.x, dove `FastMCP` è stato rinominato `MCPServer` (`mcp.server.mcpserver`) con altre API cambiate; il file 36 del design cita `FastMCP`. Da decidere in T17: adattare il file 36 alla 2.x oppure fissare `mcp<2`.
- Memoria misurata: il processo con tutte le dipendenze importate occupa circa 134 MB (RSS, prima di qualsiasi job).
- Fly (2026-12-09): app `helmuth-dev` (org personal, `fra`) creata, segreti `DATABASE_URL` e `FORGE_APP_ID` caricati da `backend/.env`, deploy con `--ha=false` riuscito. `https://helmuth-dev.fly.dev/health` risponde 200 senza token e 401 `invalid_fit` con un token finto. Configurazione secondo la deviazione D1.
- Forge sul sito (2026-12-09): `forge deploy -e development` riuscito; `forge install` su gr161803.atlassian.net per Jira e per Confluence, su autorizzazione dell'utente.
- **T0-A2 dimostrato** (2026-12-09): la pagina Helmuth del progetto Jira «My Kanban Space» mostra «Helmuth backend: ok, invocation token valid» (screenshot dell'utente). Nei log di Fly c'è la richiesta `GET /health` da 185.166.141.119 (Atlassian) con 200.
- Verifiche della fase 1 (A3), esiti finora:
  1. `invokeRemote` dalla pagina di progetto arriva al backend con FIT valido: **funziona**.
  2. `invokeRemote` con `path` completo e endpoint senza `route.path`: **funziona** (la UI passa `/health`). Forma del payload delle action Rovo: da verificare.
  3. Il modulo `confluence:spacePage` si installa (installazione su Confluence riuscita); lettura e scrittura di pagine con il token di sistema: da verificare.
  4. `baseUrl` per ambiente: non serve per ora (D1: `helmuth-prod` arriva in T21); la doc dei remotes ammette solo una stringa o una mappa per regione, quindi il ripiego previsto (copia del manifest generata dallo script `deploy`) è il candidato. Da verificare in T21.
  Restano da provare: Teamwork Graph (D14), token del repository Bitbucket (D15) e sua disponibilità sul piano gratuito, evento di disinstallazione verso il remote, parametro di OpenRouter che esclude i provider che conservano i dati, endpoint di reporting dei dati personali, modello per `JUDGE_MODEL` con schema JSON stretto e `data_collection: deny`, timeout di Forge Remote, scope delle proprietà di pagina Confluence, formato dell'URL della pagina di progetto e parametro `decision`.
- Link alla board (2026-12-09): l'URL della pagina di progetto è `https://gr161803.atlassian.net/jira/software/projects/KAN/apps/<app_uuid>/<environment_id>`, come nel design. Lettura del parametro `decision`: da verificare.
- Bitbucket, D15 (2026-12-09), token di accesso al repository creato dall'utente sul piano gratuito (quindi il token esiste sul piano gratuito): repository 200, commit 200, diff e diffstat dei commit 200, file (`/src`, con redirect) 200, scrittura rifiutata 403. Pull request 403: il token ha solo lo scope `repository`, l'API chiede anche `pullrequest`. In attesa di un token con lettura delle pull request.
- OpenRouter (2026-12-09), chiavi inserite dall'utente in `backend/.env`; spesa delle prove sotto 0,01 USD.
  - `provider.data_collection: "deny"` esiste e funziona; serve anche `require_parameters: true`, altrimenti un fornitore senza output strutturato può ricevere la richiesta e ignorare lo schema.
  - Con `deny` più schema stretto: **funzionano** `google/gemini-3.1-flash-lite` (Google, 2,3 s, verdetto giusto, circa 0,0003 USD), `mistralai/mistral-small-2603` (Mistral, 1,9 s, ha risposto `abandons` invece di `contradicts`), `deepseek/deepseek-v4.1-flash` (10,5 s, giusto) e `qwen/qwen3.7-plus` (29 s, sbagliato); questi ultimi due sono modelli che ragionano e con `max_tokens` basso restituiscono contenuto vuoto. **Non disponibili** con `deny`: `anthropic/claude-haiku-5.5` e `openai/gpt-6-luna` (404 nessun endpoint; senza `deny` rispondono), perché OpenRouter considera i loro fornitori come conservatori dei dati.
  - Embedding: il nome del modello su OpenRouter è `openai/text-embedding-3-small` (corretto in `.env.example`, `config.py` e `.env`); con `deny` risponde 1536 dimensioni.
  - Le risposte portano `usage.cost` in USD: il tetto di spesa (DI20) può usarlo al posto dei prezzi in configurazione. Da decidere nel ticket del budget (T2).
  - `JUDGE_MODEL`: candidato `google/gemini-3.1-flash-lite`; la scelta definitiva si misura con la valutazione (T11).
- Bitbucket, secondo token (2026-12-09): 401, il valore copiato non era il token. Terzo token (scope `repository` e `pullrequest`, prefisso `ATCTT`): repository, commit, file e elenco delle PR 200, scrittura 403. Il repository non ha ancora PR: commenti, commit e diff delle PR restano da provare. Una prima chiamata è andata in timeout a 20 secondi e ha risposto al tentativo successivo: i client di download devono avere timeout ampi e nuovi tentativi (file 24).
- `JUDGE_MODEL=google/gemini-3.1-flash-lite` in `backend/.env`, scelta dell'utente (2026-12-09), da confermare con la valutazione (T11).
- **Esiti finali delle verifiche della fase 1 (T0-A3), 2026-12-09.** Rotte di prova temporanee (`/probe/*`, pagina `Probe.tsx`) usate sul sito e poi tolte (commit cf29f9e).
  1. `invokeRemote` dalla pagina di progetto con FIT valido: **funziona**.
  2. Teamwork Graph (D14): **raggiungibile, traversata non verificata.** Dalla pagina, `requestTeamworkGraph` di `@forge/bridge` con il token dell'utente risponde; la query di prova è rifiutata perché serve un nome di operazione nella forma `azienda_operazione` (es. `query helmuth_echo { … }`). Documentazione: API in Preview, chiamabile da `requestTeamworkGraph` di `@forge/bridge` o da `api.asUser()`, query curate o Cypher persistite (Cypher libero non disponibile alle app nuove); la chiamata da un remote con il token utente non è documentata. **Alternativa scelta** come da D14: `link_map` dagli identificativi nei payload e dai link remoti; documenti di spec indicati a mano; la prova sul Teamwork Graph si rifà in T20. Scope `read:graph:issue:jira` e `read:graph:page:confluence` già nel manifest.
  3. Token del repository Bitbucket (D15): **funziona** per repository, commit, diff, diffstat, file ed elenco, commit, diffstat e diff delle PR; scrittura rifiutata. Servono gli scope `repository` e `pullrequest` (il wizard deve dirlo). Commenti delle PR: endpoint 200, ma la PR di prova non ha commenti pubblicati (`comment_count: 0`): contenuto **rinviato a T9** (deviazione D4, accettata). Token disponibile sul piano gratuito: **sì**.
  4. `baseUrl` per ambiente: la documentazione dei remotes ammette solo una stringa o una mappa per regione; **alternativa scelta**: copia del manifest generata dallo script `deploy` per la produzione, in T21.
  5. Evento di disinstallazione: **non esiste** (documentazione: nessun evento dopo la disinstallazione, FRGE-1246; `avi:forge:uninstalled:app` non è un evento reale, lo schema del manifest non controlla i nomi). **Alternativa**: modulo `preUninstall` con `endpoint`, provato disinstallando e reinstallando su Jira: il backend riceve `POST /forge/uninstalled` con FIT valido, `app.installation.id`, corpo `{}`, senza utente. Vedi deviazione D2.
  6. Token di sistema e Confluence (D25): **funziona** lettura degli spazi, creazione, lettura e aggiornamento di una pagina, scrittura e lettura della proprietà `helmuth.demo_date`. La cancellazione è rifiutata (manca lo scope di cancellazione; non serve all'app). La pagina «Helmuth probe …» è rimasta nello spazio personale dell'utente. La base delle API Confluence è `https://api.atlassian.com/ex/confluence/<cloudId>`: il FIT di una pagina Jira ha solo il contesto `jira`, e il token di sistema dell'installazione Jira funziona anche su Confluence.
  7. Parametro di OpenRouter `provider.data_collection: deny` (con `require_parameters: true`): **funziona**.
  8. Reporting dei dati personali: `POST https://api.atlassian.com/app/report-accounts/` con il token di sistema → 401 (manca lo scope `report:personal-data`); con il token dell'utente → 204, **funziona**. Alternativa già prevista dal file 35c: reporting con il token dell'utente nel replay.
  9. `invokeRemote` con `path` completo: **funziona**. Forma del payload delle action Rovo: **rinviata a T15** (deviazione D4, accettata).
  10. Modello per `JUDGE_MODEL` con schema stretto e `deny`: **`google/gemini-3.1-flash-lite`**, scelto dall'utente.
  11. Timeout di Forge Remote: documentato a 25 secondi per i moduli UI, 5 secondi per eventi e trigger. Misurato dalla pagina: 10 secondi **risponde** (10,5 s); 20 secondi **non funziona**: il backend risponde 200 dopo 20 s, ma la pagina non riceve la risposta e resta appesa (errore «Failed to fetch» dopo oltre 6 minuti, al deploy successivo). Vedi deviazione D3. 24 e 27 secondi non misurati (rotte già tolte, 404).
  12. Token di accesso al repository sul piano gratuito di Bitbucket: **disponibile**.
  13. Scope delle proprietà di pagina Confluence: **bastano** `read:content.property:confluence` e `write:content.property:confluence`.
  14. Formato dell'URL della pagina di progetto: **confermato**. Parametro `decision`: **funziona**: `view.getContext()` restituisce `extension.location` con l'URL completo, compreso `?decision=prova`; la pagina lo legge da lì (nel FIT non c'è).
  - **Interruttori fissati:** `PURGE_INACTIVE_ENABLED=false` (l'avviso `preUninstall` arriva al backend), `CONFLUENCE_WRITE_ENABLED=true` (il token di sistema scrive le pagine). Sono già i valori di `.env.example`.
  - Riepilogo della pagina di prova copiato dall'utente in chat (2026-12-09), da cui gli esiti 2, 11 e 14.
  - **Da riportare nel design doc:** il FIT contiene `context.siteUrl`, quindi `tenants.site_url` non richiede `serverInfo`; il FIT contiene `app.installation.id`, la chiave che la documentazione consiglia; base URL di Confluence dal `cloudId`; `storage.inScopeEUD: true` nel remote; nome del modello di embedding `openai/text-embedding-3-small`; le risposte di OpenRouter portano `usage.cost`; `mcp` 2.x ha rinominato `FastMCP` (file 36); D1 su Fly; D2 su `preUninstall`; D3 sul timeout; lettura di `decision` da `extension.location`; Teamwork Graph che richiede un nome di operazione `azienda_operazione`.
2. *Parte manuale di A2 e A3* (servono i tuoi account): installare la Forge CLI (`npm i -g @forge/cli`) e fare `forge login`; `forge register` per l'id reale dell'app (controlla anche il nome, Q11); app Fly `helmuth-dev` a `fra` e database Neon; `FORGE_APP_ID` nei segreti Fly; `forge deploy` e `forge install` sul sito di sviluppo; aprire la pagina Helmuth e controllare che mostri «invocation token valid». Poi le 14 verifiche della fase 1 del piano, con l'esito di ciascuna in questo Registro, e i valori di `PURGE_INACTIVE_ENABLED` e `CONFLUENCE_WRITE_ENABLED`. Opzioni: (a) le fai tu e mi riporti gli esiti; (b) colleghi gli account in questa sessione e le faccio io con te.

## T1 · Collegare un repository e vedere la board con le 7 tile   [fatto]
Tipo: tracer bullet
Fonte: CUJ 1 (prima parte); Decisioni (D6, D9, D19); Piano, «Event store: tipi di fatto», «API del backend» (errori, `GET /api/board`, `setup/repository/verify`, `setup/board`), file 6, 7, 8, 11, 17, 19–23, 27 (tile proposte), 35, 37, 39; Non-Functional Requirements (sicurezza)
Dipende da: T0
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: Da una pagina di progetto Jira senza board, l'utente incolla URL e token di un repository Bitbucket, l'app li verifica e crea la board con le 7 tile proposte. La pagina mostra la griglia esagonale con le 7 tile vuote. Il percorso attraversa tutti gli strati: interfaccia, Forge Remote, FIT e tenant, API, event store, proiezione, database.
Accettazione:
- T1-A1 — Dato un sito senza board, quando l'utente apre Helmuth nel progetto, allora vede il wizard di configurazione.
- T1-A2 — Dato un URL e un token che non leggono il repository, quando l'utente li verifica, allora l'app mostra che il token non è valido e non salva nulla.
- T1-A3 — Dato un URL e un token validi, quando l'utente crea la board, allora la pagina mostra la board in bozza con le 7 tile proposte nelle loro posizioni, e il token non compare mai in nessuna risposta del backend.
- T1-A4 — Dato un sito che ha già una board, quando qualcuno prova a crearne un'altra o apre Helmuth da un altro progetto, allora la seconda board viene rifiutata e l'altro progetto mostra il rimando al progetto della board.
- T1-A5 — Dati due siti diversi, quando ciascuno legge la propria board, allora nessuno dei due vede board, eventi o token dell'altro.
Fuori scope: estrazione delle decisioni, modifica delle tile nel wizard, documenti di specifica suggeriti, progetto demo.
Registro:
- Pagina Confluence «Helmuth probe …» delle prove di T0: cancellata dall'utente (confermato il 2026-12-09).
- Preflight: Antigravity disponibile (agy 1.5.27, prova riuscita; la risposta ripete il JSON più volte, vale il primo oggetto).
- base: 43fe5bf
- test congelati: 4e99f34 — backend/tests/integration/conftest.py, backend/tests/integration/data.py, backend/tests/integration/test_setup_repository.py, backend/tests/integration/test_tenancy.py, forge-app/static/board/src/setup/SetupWizard.test.tsx. Prima del congelamento ho tolto dalla fixture `fake_bitbucket` la sostituzione di `httpx.Client` sincrono: intercettava anche il `TestClient` di FastAPI e avrebbe fatto fallire i test anche con il codice giusto (il backend è tutto asincrono, DI8).
- Interrotto su richiesta dell'utente (riavvio della sessione) dopo il Passo 3. Si riprende dal Passo 4A: implementazione. Le integrazioni richiedono Docker acceso.
- Ripresa (2026-12-09): preflight rifatto, Antigravity disponibile (prova riuscita, `git status` invariato).
- Passo 4A: codice scritto (migrazione `0001_initial` con tutte le tabelle del file 17, `db/`, `domain/models.py`, `projection.py`, `default_tiles.py`, `eventstore.py`, `crypto.py`, `tenancy.py` con `require_context`, `ingest/bitbucket.py`, `services/setup.py`, `services/board_read.py`, router `board.py` e `setup.py`, gestori di 422 e 500; pagina con `SetupWizard`, `HexBoard`, client tipizzato). Non ancora committato: due test congelati sono sbagliati, deviazione D5.
- Con le due correzioni di D5 applicate in prova e poi annullate: backend 44 passati, frontend 5 passati; `ruff`, `mypy`, `eslint`, `build` e `check:api` puliti. File di test congelati intatti (`git diff 4e99f34` vuoto).
- D5 accettata dall'utente: test corretti nel commit 11b3da9. **Test congelati ora: 11b3da9** (stessi file).
- esecutore: claude — commit bc4de8f
- Scelte locali: le 7 tile proposte stanno anche in `src/setup/defaultTiles.ts`, perché il test congelato del wizard non prevede una chiamata che le legga dal backend (il design le vuole condivise con `default_tiles.py`); `POST /api/baseline/extract` dopo la creazione non si chiama ancora (T2); file 8 e 39 (proiezione della timeline e casi condivisi) rinviati ai ticket della timeline e delle pedine.
- review: correttezza e conformità, entrambe OK, nessun BLOCCANTE o IMPORTANTE, nessun commento segnalato; nessun giro di fix. Revisori: 44 test backend e 5 frontend passati, test congelati intatti rispetto a 11b3da9, `ruff`, `mypy`, `eslint`, `build`, `check:api` puliti. Immagine Docker costruita con `alembic.ini` e la migrazione `0001`.
- MINORI: (1) le 7 tile sono in due copie (`domain/default_tiles.py` e `src/setup/defaultTiles.ts`) senza un test che le leghi: da sistemare in T2 o T6, con un endpoint che le serva o un controllo di coerenza; (2) `eventstore._load_state` filtra `boards` e `tiles` solo per `board_id` (protetto dall'`UPDATE … WHERE tenant_id` precedente, ma la regola vuole `tenant_id` in ogni query); (3) con 409 `board_exists` il wizard mostra l'errore ma non ricarica la pagina, quindi il rimando all'altro progetto compare solo dopo un ricaricamento; (4) un URL del repository con query string viene rifiutato come non valido.
- **Chiusura (2026-12-09):** sha finale bc4de8f. A1–A5 soddisfatti. Deviazione D5 accettata (correzione di due test congelati).

## T2 · Estrarre le decisioni dai documenti di specifica   [fatto]
Tipo: fetta verticale
Fonte: CUJ 1; G2; Technical Plan, «Flusso della pipeline A (baseline)», «Livello modelli»; Riferimento di dominio, «Pipeline A», «Schema della decisione»; Decisioni (D3, D16, D18, D20); Piano, file 12 (sola lettura), 24, 25, 28 (Confluence e file del repository), 30, 32; Non-Functional Requirements (privacy, costi)
Dipende da: T1
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: Su una board in bozza, l'utente avvia l'estrazione dai documenti di specifica (pagine Confluence e README o `docs/**` del repository). Un job in background estrae le decisioni, verifica le citazioni, assegna le tile e toglie i doppioni. La board in bozza mostra ogni decisione con la sua citazione, nella tile assegnata oppure in «Altro». Ogni chiamata ai modelli passa dal tetto di spesa.
Accettazione:
- T2-A1 — Dato una board in bozza con una pagina Confluence e il README come documenti di specifica, quando l'utente avvia l'estrazione, allora vede l'avanzamento del job e, alla fine, le decisioni in bozza, ciascuna con la citazione evidenziata nel suo paragrafo e nella tile assegnata o in «Altro».
- T2-A2 — Dato un modello che restituisce una citazione assente dal documento, quando l'estrazione la verifica, allora quella decisione non compare nella bozza.
- T2-A3 — Dato un tenant che ha già speso il suo tetto giornaliero, quando avvia l'estrazione, allora l'app risponde che il tetto di spesa è raggiunto e non chiama i modelli.
- T2-A4 — Dato un'estrazione fallita (modello non disponibile o tetto raggiunto a metà), quando l'utente preme «Riprova l'estrazione», allora l'estrazione riparte da capo senza decisioni doppie.
Fuori scope: revisione e conferma della baseline, replay, Teamwork Graph.
Registro:
- base: 9177b5e
- test congelati: 89b7c3f — backend/tests/integration/baseline/__init__.py, backend/tests/integration/baseline/conftest.py, backend/tests/integration/baseline/test_extract.py, forge-app/static/board/src/review/BaselineReview.test.tsx. Interfacce fissate dai test: `helmuth.models.judge.call(schema, prompt)` e `helmuth.models.embeddings.embed(texts)` chiamati come attributi del modulo; `ModelUnavailable` e `BudgetExceeded` istanziabili senza argomenti; worker avviato nel `lifespan`; citazione evidenziata con `<mark>` nel testo del chunk.
- esecutore: claude — commit 8473eef. Suite: backend 63 passati, frontend 8 passati; `ruff`, `mypy`, `eslint`, `build`, `check:api` puliti.
- Scelte locali: (1) costo delle chiamate: si usa `usage.cost` restituito da OpenRouter quando c'è, altrimenti i prezzi in configurazione (la decisione rinviata a T2 dal Registro di T0); (2) il giudice e gli embedding addebitano la spesa al tenant del job tramite un contesto (`budget.scope`), perché la firma `judge.call(schema, prompt)` fissata dai test non porta il tenant; (3) oltre ai documenti indicati, il job aggiunge come documenti di specifica i README della radice e i file `.md`, `.markdown`, `.txt`, `.rst` sotto `docs/` (al massimo 50), come chiede «Pipeline A»; (4) i file del repository si leggono dal commit in testa al ramo principale, che dà anche `version_date` (se Bitbucket non lo dice, `HEAD` senza data); (5) i chunk senza testo, cioè quelli con il solo titolo, non si salvano; (6) la pagina mostra la bozza raggruppata per tile più «Other», con la citazione in `<mark>`; il pulsante è «Extract decisions», oppure «Retry extraction» dopo un job fallito.
- Nota sui test congelati: in `BaselineReview.test.tsx` gli offset della citazione Kafka sono sbagliati (32 invece di 30). La pagina usa `quote_start`/`quote_end` solo se il testo in quel punto coincide con `quote`, altrimenti cerca la citazione nel chunk. Con i dati veri del backend le due vie danno lo stesso risultato.
- review: correttezza e conformità, entrambe OK, nessun BLOCCANTE o IMPORTANTE, nessun commento segnalato; nessun giro di fix. Revisori: 63 test backend e 8 frontend passati, test congelati intatti rispetto a 89b7c3f, `ruff`, `mypy`, `eslint`, `build`, `check:api` puliti.
- MINORI: (1) la registrazione del job `build_baseline` dipende da un import in `main.py` tenuto vivo con `JOB_MODULES`: meglio una registrazione esplicita; (2) i `repo_file` cancellati dal repository restano in `spec_documents` e producono solo un avviso; (3) con `MODEL_CONCURRENCY` > 1 il tetto si può superare di poco, perché il controllo avviene prima di ogni chiamata; (4) il wizard ignora un errore all'avvio dell'estrazione dopo la creazione (per esempio il 429 del tetto): l'utente lo vede solo premendo «Extract decisions»; (5) `run.report` aggiorna `jobs` dopo ogni documento e ogni chunk, mentre il file 24 dice «al massimo ogni 30 secondi»; (6) un `repo_file` saltato perché manca il token del repository non lascia un avviso.
- **Chiusura (2026-12-09):** sha finale 8473eef. A1–A4 soddisfatti.

## T3 · Rivedere e confermare la baseline   [fatto]
Tipo: fetta verticale
Fonte: CUJ 1; G2; Decisioni (D20); Piano, `POST /api/baseline/review`, file 12, file 35 (servizio `baseline.py`), DI2, DI42
Dipende da: T2
Codice esistente toccato: nessuno
Esecutore: agy
Obiettivo: Sulla board in bozza l'utente accetta, scarta o sposta ogni decisione, poi conferma. Le decisioni accettate diventano la baseline, la board diventa attiva e il tempo zero è la data della versione più recente dei documenti.
Accettazione:
- T3-A1 — Dato una bozza con decisioni, quando l'utente scarta una decisione, ne sposta un'altra in un'altra tile e conferma, allora la board attiva contiene solo le decisioni non scartate, ciascuna nella tile scelta.
- T3-A2 — Dato una bozza con decisioni che l'utente non ha rivisto, quando preme «Conferma baseline», allora l'app avvisa quante saranno accettate e, dopo la conferma, le include nella baseline.
- T3-A3 — Dato una board già attiva, quando qualcuno prova a rivedere di nuovo la baseline, allora l'operazione viene rifiutata.
- T3-A4 — Dato la baseline confermata, quando si legge la board, allora la timeline ha un primo passo datato al tempo zero (la versione più recente dei documenti di specifica).
Fuori scope: primo replay dopo la conferma (T7), aspetto grafico definitivo delle pedine (T4).
Registro:
- base: 750b80b
- test congelati: 19a7f8b — backend/tests/integration/baseline/test_review.py, forge-app/static/board/src/review/BaselineConfirm.test.tsx. Prima del congelamento due test della UI si contraddicevano (un clic su «Confirm baseline» con bozze non riviste doveva sia inviare sia mostrare l'avviso): corretti dall'agente prima del commit. Regola: con bozze non riviste il primo clic mostra «N not reviewed will be accepted» e serve una seconda conferma; senza, il clic invia subito.
- agy: tentativo 1 avviato
- agy: conversation fd3ac8aa-39c3-4ce2-9d43-32166ea225b4, status SUCCESS, esito FATTO; verifica fallita: `eslint` con un errore in `Tile.tsx` (react-hooks/immutability), suite 172 verdi
- agy: tentativo 2 avviato
- agy: conversation fd3ac8aa-39c3-4ce2-9d43-32166ea225b4, status SUCCESS, esito FATTO; verifica superata: suite frontend 172 verdi, `tsc`, `eslint`, build; test congelati e caratterizzazione invariati; nessun commento; solo file di produzione toccati (più `BoardGuide.tsx` e `layout.ts` nuovi).
- esecutore: agy (tentativi 2) — commit 9cb9a58
- Anteprima in Chrome headless con 7 tile e 37 decisioni: crescita (Architecture 3 esagoni, Data model 2), meteo, «+», zoom e Fit, panchina, timeline e guida come nel design. Difetto visto: le etichette di alcune tile finiscono sotto le tile vicine e restano tagliate.
- review: correttezza OK (1 MINORE); conformità DA SISTEMARE: 1 IMPORTANTE (la guida dice sempre «7 tiles»), 6 MINORI. Aggiunto dal master come IMPORTANTE il difetto delle etichette coperte (impedisce A5).
- giro di fix affidato ad Antigravity (tentativo 3, stessa conversation)
- agy: tentativo 3, status SUCCESS, esito FATTO; verifica superata (172 verdi, `tsc`, `eslint`, build, test congelati invariati); fix in a514c0d: la guida usa il numero di tile vive, etichette in uno strato sopra tile e pedine (confermato nell'anteprima).
- verifica del fix: correttezza OK, conformità OK; nessun rilievo aperto.
- MINORI: (1) `layoutTiles` non gestisce due tile con lo stesso punto d'origine (il backend lo impedisce); (2) la guida descrive anche controlli in basso e modalità modifica, che arrivano con T16 e T26; (3) «to confirm» prende il massimo fra pedine provvisorie visibili e `pending_count`; (4) il contatore «N to confirm» è passato dal banner alla testata (il piano dei file lo metteva nel banner); (5) il bordo terracotta sulla tile con più drift è sostituito dal meteo; (6) `HEX_SHAPE` esportato e `sprites/marks.ts` non più usati; (7) «Fit» non scende sotto la scala 0.3; (8) l'ombra della tile sollevata non copre più pedine ed etichetta; (9) nessun test sul numero dinamico della guida.
- Da fare a mano: A5, confronto con il design sul sito con screenshot.
- **Chiusura (2026-12-11):** sha finale a514c0d. A1–A4 coperti dai test; A5 manuale.
- agy: conversation df00b14c-411f-4122-a80d-a72e9d6937aa, status SUCCESS, esito FATTO
- Verifica del master: HEAD invariato, solo file di produzione, backend 69 passati, frontend 13 passati, `ruff`, `mypy`, `eslint`, `build`, `check:api` puliti, test congelati intatti, nessun commento.
- esecutore: agy (tentativi 1) — commit d5df67b
- review: correttezza e conformità, entrambe OK, nessun BLOCCANTE o IMPORTANTE, nessun commento segnalato; nessun giro di fix. Revisori: 69 test backend e 13 frontend passati, test congelati intatti rispetto a 19a7f8b, `ruff`, `mypy`, `eslint`, `build`, `check:api` puliti.
- MINORI: (1) se `boards.time_zero` è nullo (conferma senza estrazione o senza documenti datati) la conferma usa l'ora corrente invece di rifiutare: per D20 andrebbe un 409 `invalid_state`; (2) `POST /api/baseline/review` non rifiuta la conferma mentre un `build_baseline` è in coda o in corso (la UI nasconde il pulsante, l'API no); (3) `layout.slot_capacity` non è ancora usata (servirà in T4); (4) `decisions[]` di `GET /api/board` non porta `created_at`, `tenant_id`, `board_id` (il design dice «le colonne tranne `embedding`»); (5) i test della revisione stanno in `BaselineConfirm.test.tsx` invece che in `BaselineReview.test.tsx` (file 15), perché quest'ultimo era già congelato da T2; (6) «Accept» su una bozza già spostata non cambia nulla (lo spostamento vale già come accettazione).
- **Chiusura (2026-12-09):** sha finale d5df67b. A1–A4 soddisfatti.

## T4 · Board esagonale con pedine, stati e spostamento manuale   [fatto]
Tipo: fetta verticale
Fonte: G5; CUJ 8 (spostamento); Riferimento di dominio, «Board e UX»; Decisioni (D19); Piano, file 9, 10, 13 (parte di lettura), 15 (`Pawn`, `HexBoard`), 22 (`layout`), `POST /api/decisions/{id}/move`, `GET /api/decisions/{id}/history`; DI17
Dipende da: T3
Codice esistente toccato: nessuno
Esecutore: agy
Obiettivo: La board attiva mostra le tile come biomi a pixel e le decisioni come pedine negli slot, con l'aspetto che dice lo stato. Il pannello della pedina mostra testo nella spec, testo attuale e cronologia con le prove. Trascinare una pedina in un'altra tile la sposta subito e salva un esempio etichettato.
Accettazione:
- T4-A1 — Dato una board attiva, quando l'utente la apre, allora vede tutte le decisioni su un solo schermo, ciascuna in uno slot della sua tile, senza sovrapposizioni, e quelle in «Altro» sulla panchina.
- T4-A2 — Dato una decisione in ciascuno degli stati (confermata, contestata, sostituita, abbandonata, nuova), quando la board la disegna, allora l'aspetto della pedina corrisponde alla tabella degli stati di «Board e UX».
- T4-A3 — Dato una pedina, quando l'utente la trascina in un'altra tile (o la sposta da tastiera), allora la pedina resta nella nuova tile anche ricaricando la pagina, senza lasciare rovine, e lo spostamento compare nella sua cronologia.
- T4-A4 — Dato una tile con più di 5 pedine, quando la board la disegna, allora la griglia della tile passa a 10 slot e lo slot di ogni pedina già presente non cambia.
Fuori scope: conferma e correzione delle transizioni (T8), riallineamento (T12, T13), timeline (T14).
Registro:
- base: 88fb8cc
- test congelati: 529fe32 — backend/tests/integration/baseline/test_move.py, backend/tests/unit/test_layout_slots.py, forge-app/static/board/src/board/HexBoard.test.tsx, forge-app/static/board/src/board/Pawn.test.tsx, forge-app/static/board/src/board/boardFixture.ts, forge-app/static/board/src/panel/PawnPanel.test.tsx. Attributi della UI fissati dai test: pedina `data-testid=pawn` con `data-state`, `data-accent`, `data-provisional`, `data-ruin`, `data-tile-id`, `data-slot`; rovina d'origine `data-testid=ruin`; tile `.hex-tile` con `data-tile-id` e `data-slot-count`; panchina `data-testid=bench` («Other»); pannello `role=dialog` con combobox «Move».
- agy: tentativo 1 avviato
- agy: conversation 8b45b929-5017-4f05-aff7-1e49349c0986, status SUCCESS, esito DEVIAZIONE (nessun file toccato). Motivo verificato dal master: fondato, vedi D6.
- D6 accettata dall'utente: test corretto nel commit 9fbd617. **Test congelati ora: 9fbd617** (stessi file).
- agy: tentativo 2 avviato
- agy: conversation 39f2e76b-1054-4f73-80fa-83cd78fc5dfc, status SUCCESS, esito DEVIAZIONE: codice scritto, test verdi, lint e build bloccati dall'import inutilizzato nei test (D7, accettata) e da un errore di lint suo in `PawnPanel.tsx` (non dichiarato).
- agy: tentativo 3 avviato (correzioni richieste: lint di `PawnPanel.tsx`)
- agy: conversation 39f2e76b-1054-4f73-80fa-83cd78fc5dfc, status SUCCESS, esito FATTO.
- Verifica del master: HEAD invariato, solo file di produzione, backend 81 passati, frontend 34 passati, `ruff`, `mypy`, `eslint`, `build`, `check:api` puliti, test congelati intatti rispetto a 7c2da9c, nessun commento né `eslint-disable`.
- esecutore: agy (tentativi 3: il primo fermato da D6, il secondo da D7 più un errore di lint suo) — commit cabe0c6
- review: correttezza OK; conformità DA SISTEMARE con 3 IMPORTANTI: (1) il pixel d'accento non lampeggia; (2) spostamento e cronologia in `services/decisions.py` invece di `services/tiles.py`, `services/drift.py` (`get_decision_history`) e `board_read.py`, con prove senza `source`/`url`/`excerpt` e senza `board_url`; (3) `decision_moved` non spegne `needs_reassign`. Giro di fix affidato ad Antigravity (rilievi nel task).
- agy: tentativo 4 avviato (rilievi della review)
- agy: conversation 39f2e76b-1054-4f73-80fa-83cd78fc5dfc, status SUCCESS, esito FATTO. Verifica del master: backend 83 passati, frontend 34, lint/build/`check:api` puliti, test congelati intatti, nessun commento. Commit ffdbbc7 (`fix(T4): review`).
- Verifica del fix: correttezza OK (tre rilievi risolti). Conformità: tre rilievi risolti, ma un IMPORTANTE nuovo: `board_read.read_decision_history` restituisce sempre `pending: []`, mentre prima leggeva le anteprime `pending` da `realign_previews` e il design (file 35) chiede di unirle. Causa: l'istruzione del master nel task («`pending` (lista vuota per ora)»). Secondo giro non ammesso.
- **Aperto per l'utente:** oggi non cambia nulla, perché le anteprime nascono solo con T12 e T13. Ma quando arriveranno, il pannello non le mostrerà e nessun test se ne accorgerà. Opzioni: (a) accettare così e rimettere la query in T12; (b) autorizzare la correzione adesso (una query su `realign_previews` filtrata per tenant e decisione, più un test); (c) rimandare a un ticket nuovo.
- Decisione dell'utente (2026-12-09): correggere ora. Il master ha rimesso la query su `realign_previews` (tenant, decisione, `status = pending`, ordinata per `created_at`) e aggiunto `backend/tests/integration/baseline/test_history_pending.py`; commit f208682. Backend 84 passati, frontend 34.
- Verifica sul punto aperto: correttezza OK, conformità OK (query filtrata per tenant e decisione, solo `pending`; il test lo verifica davvero).
- MINORI: (1) `move_decision` legge la decisione prima del lock sulla board: con due spostamenti concorrenti `from_tile` può essere vecchio; (2) spostare nella stessa tile (o in «Altro» se è già lì) scrive comunque `decision_moved` e un esempio etichettato (la UI lo evita, l'API no); (3) `move` non rifiuta decisioni con `dismissed_at`; (4) in panchina le pedine usano set e colore fissi; (5) il test delle anteprime non prova l'isolamento tra tenant (il filtro c'è nel codice).
- **Chiusura (2026-12-09):** sha finale f208682. A1–A4 soddisfatti. Deviazioni D6 e D7 accettate (due correzioni ai test congelati).

## T5 · Scenario del progetto demo   [fatto]
Tipo: fetta verticale
Fonte: G1, G3; Decisioni (D17, D22); Riferimento di dominio, «Valutazione»; Piano, file 40, DI37
Dipende da: T0
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: Esiste `scenario.yaml`, la verità nota del progetto demo: la spec con 25–35 decisioni annotate, 30–40 issue con commenti e cambi di stato, 3–5 pagine di lavoro con più versioni, 10–15 PR con commit e diff riassunti, 10–15 drift piantati e il 30% di rumore. Tutto è in inglese, con date simulate distribuite su 8 settimane, e diviso tra parte di taratura e parte di misura.
Accettazione:
- T5-A1 — Dato lo scenario, quando un controllo automatico lo valida, allora ogni decisione annotata ha una citazione presente nel testo della spec, ogni drift piantato rimanda a eventi esistenti, e ogni segnaposto di issue (`{{I12}}`) corrisponde a una issue dello scenario.
- T5-A2 — Dato lo scenario, quando si contano gli elementi, allora le quantità rientrano negli intervalli del piano, ogni tipo di drift (contestazione, sostituzione, abbandono, decisione nuova, cambio di tile) compare sia nella parte di taratura sia in quella di misura, e almeno un drift si prova solo con una pagina di lavoro.
- T5-A3 — Dato lo scenario, quando si controllano le date, allora tutti gli eventi cadono nelle 8 settimane dopo la data della spec, nell'ordine della storia.
Fuori scope: caricamento sul sito (T6), valutazione (T11).
Registro:
- base: 4f4e15b
- test congelati: c140dda — backend/tests/unit/test_scenario.py. Formato fissato dai test: chiavi del file 40; riferimenti agli eventi `issue:I12`, `status:I12:n`, `comment:I12:c1`, `page:P1:vn`, `pr:PR3`, `pr_comment:PR3:c1`, `commit:<hash>`; etichette `challenged`, `superseded`, `abandoned`, `new`, `tile_change`; rumore tra 25% e 35% degli eventi; quota `tune` tra 55% e 75%.
- esecutore: claude — commit 3f40e33. Scenario «Ledgerly» (fatturazione): 30 decisioni, 34 issue, 4 pagine di lavoro, 12 PR, 13 drift (DR7 provato solo dalla pagina P2), rumore circa 30%. Generato con uno script temporaneo fuori dal repository; nel repository c'è solo il YAML. Suite backend verde.
- review: correttezza DA SISTEMARE (1 BLOCCANTE: DR13 non era un cambio di tile; 3 IMPORTANTI: DR7 provato da una pagina pubblicata non può essere `challenged`, DR3 e DR11 con un'alternativa nel testo); conformità DA SISTEMARE (UP017 nel test congelato, nessuna issue `wont_do`, più DR13 e DR3). D8 accettata dall'utente (commit 47c5c7a).
- Giro di fix (e29c419): DR13 ora su D11 (fatture modificabili per 24 ore, tile Functional scope); DR7 `superseded` con decisione presa nella pagina P2 v2 (log a 7 giorni); descrizioni di I8 e I20 senza alternative; I19 c1 proposta esplicita; prove di DR1 completate (P1 v2, I4 c2, I5, commento della PR2); issue I35 «Migrate invoices to MongoDB» chiusa `wont_do` (né rumore né prova). Rumore 26,8%. Backend 108 passati, `ruff` pulito.
- Verifica del fix: conformità OK; correttezza con un residuo su DR3 (il commento di I8 citava i job «dentro ogni servizio», leggibile come alternativa). Decisione dell'utente: togliere la frase; fatto nel commit 44f5cc8, verificato OK.
- MINORI: il classificatore della tile potrebbe lasciare il nuovo testo di DR13 in Data model, da controllare in T11. Lo script che genera lo scenario non è nel repository: le modifiche future si fanno direttamente sul YAML.
- **Chiusura (2026-12-09):** sha finale 44f5cc8. A1–A3 soddisfatti. Deviazione D8 accettata.

## T6 · «Carica progetto demo»   [fatto]
Tipo: fetta verticale
Fonte: G1; CUJ 7; Decisioni (D17, D18, D25); Piano, `POST /api/setup/demo`, `GET /api/setup/confluence-spaces`, file 11 (percorso demo), 27, 28 (scritture Jira e Confluence, `adf.py`), DI15, DI21, DI29, DI40
Dipende da: T3, T5
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: Su un sito pulito, l'utente sceglie uno spazio Confluence e preme «Carica progetto demo». L'app crea le issue con commenti e stati nel progetto, poi la pagina di spec e le pagine di lavoro, carica lo storico Bitbucket preparato, crea la board con le 7 tile e avvia l'estrazione. L'utente arriva alla baseline da rivedere senza configurare nulla.
Accettazione:
- T6-A1 — Dato un progetto Jira vuoto e uno spazio Confluence, quando l'utente preme «Carica progetto demo», allora alla fine trova le issue con commenti e stati, la pagina di spec e le pagine di lavoro con i riferimenti alle chiavi reali delle issue, e la board in bozza con le decisioni estratte.
- T6-A2 — Dato un caricamento in corso, quando l'utente ricarica la pagina, allora vede l'avanzamento del caricamento e non il wizard da capo.
- T6-A3 — Dato un caricamento riuscito oggi, quando l'utente (anche dopo aver cancellato la board) prova a caricare di nuovo, allora l'app risponde che il limite di un caricamento al giorno è raggiunto; dato un caricamento fallito prima della creazione della board, il nuovo tentativo è permesso.
- T6-A4 — Dato un progetto in cui l'app non ha il permesso di creare issue, quando l'utente preme il pulsante, allora il caricamento si ferma subito e il wizard spiega come dare accesso all'app o usare un altro progetto.
- T6-A5 — Dato un workflow senza lo stato «Won't Do», quando lo scenario chiede di chiudere una issue come Won't Do, allora la issue finisce in Done con risoluzione o etichetta «Won't Do», e i casi non raggiungibili compaiono tra gli avvisi del caricamento.
Fuori scope: primo replay (T7), sito di sviluppo con repository vero (T20).
Registro:
- base: 504d9d0
- test congelati: 69cf3f4 — backend/tests/integration/demo/__init__.py, backend/tests/integration/demo/conftest.py (Jira e Confluence finti), backend/tests/integration/demo/test_load_demo.py, forge-app/static/board/src/setup/DemoSetup.test.tsx.
- review: correttezza DA SISTEMARE (IMPORTANTE: per «done» si prendeva la prima transizione di categoria Done, che poteva essere «Won't Do»); conformità DA SISTEMARE (IMPORTANTE: transizioni lette senza `expand=transitions.fields`, quindi la risoluzione «Won't Do» non si trovava mai; IMPORTANTE: formato di `helmuth.demo_version_dates` diverso dal design, deviazione D9 accettata dall'utente, design doc aggiornato).
- Giro di fix (1df6397): transizione verso lo stato «Done» per nome, mai verso uno stato «Won't Do»; `expand=transitions.fields`.
- esecutore: claude — commit 0fa3bab. Backend 129 passati, frontend 41; `ruff`, `mypy`, `eslint`, `build`, `check:api` puliti.
- Scelte locali: (1) archi `person_*` degli autori non scritti: lo scenario non ha autori e l'account dell'app non è noto al backend; (2) URL del link remoto `<site_url>/wiki/pages/viewpage.action?pageId=<id>`; (3) testo delle pagine convertito in formato storage (titoli `#` → `<h1>`…, paragrafi → `<p>`); (4) `dependency_diff` solo per file di dipendenze o di configurazione, con il commit più recente della PR; (5) per la board demo `build_baseline` prende il README dallo scenario e la data della pagina di spec dalla proprietà `helmuth.demo_date`, così `time_zero` è la data simulata (D17); (6) `JobProgress` spostato in `src/jobs/` e usato sia per l'estrazione sia per il caricamento demo; (7) un permesso mancante diverso da `CREATE_ISSUES` finisce tra gli avvisi invece di fermare il job.
- Verifica del fix: correttezza OK, conformità OK.
- MINORI: (1) se l'accodamento di `build_baseline` fallisce dopo il commit della board, la board resta in bozza senza estrazione (si può avviare con «Extract decisions»); (2) se una transizione manca, le successive della stessa issue non si tentano (c'è l'avviso); (3) dopo un caricamento fallito a metà, le issue e le pagine già create restano e un nuovo tentativo le duplica (il wizard lo dice); (4) un segnaposto verso una issue non ancora creata resterebbe letterale nella descrizione (lo scenario attuale non ne ha); (5) con zero spazi Confluence il wizard mostra un elenco vuoto senza spiegazione.
- **Chiusura (2026-12-09):** sha finale 700df97. A1–A5 soddisfatti. Deviazione D9 accettata, design doc aggiornato.
- Correzione dopo la prova sul sito (2026-12-10): il caricamento demo si fermava al 58% con `upstream_error` sulla issue `wont_do`: nel progetto Kanban del sito la transizione verso Done non ha campi, e Jira rifiuta l'etichetta `wont-do` passata insieme alla transizione. Ora l'etichetta si aggiunge con una modifica della issue (`PUT /issue/{key}`) e poi si fa la transizione; test nuovo `tests/unit/test_demo_wont_do_label.py`, test congelati di T6 invariati. Diagnosi: `AtlassianError` riporta metodo e percorso, il worker scrive nei log la causa dei job falliti. Suite backend verde (290).
- Seconda correzione dopo la prova sul demo site Forge (2026-12-10): `PUT` della pagina Confluence rifiutato con 409, perché la nuova versione era calcolata come 2, 3… invece di leggerla dalla pagina. Ora `ConfluenceClient.update_page` legge la versione attuale e usa la successiva; test nuovo `tests/unit/test_confluence_update_page_version.py`, test congelati di T6 invariati. Suite backend verde (291).

## T7 · «Aggiorna»: drift da Jira come transizioni provvisorie   [fatto]
Tipo: fetta verticale
Fonte: CUJ 2; G3, G4; Technical Plan, «Flusso della pipeline B (replay)»; Riferimento di dominio, «Pipeline B», «Classificazione della relazione», «Regole trasversali»; Decisioni (D1, D16, D20, D21); Piano, file 14 (banner), 22 (aggregazione, «Da verdetto a fatti»), 24 (ripartenza, errori dei modelli), 26 (Jira), 29, 31 (retrieval, classify, commitment), 33 (sola lettura), DI3, DI5, DI7, DI9, DI23, DI26, DI27, DI32–DI35, DI38, DI39, DI41
Dipende da: T3
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: Il replay parte alla conferma della baseline e a ogni «Aggiorna». Scarica gli eventi Jira nuovi (issue, commenti, cambi di stato), li raggruppa in cambiamenti, estrae le decisioni, le confronta con la board con il giudice e scrive transizioni provvisorie. Il banner mostra l'ultimo aggiornamento e il contatore «N da confermare».
Accettazione:
- T7-A1 — Dato una baseline con «PostgreSQL as primary database» e un commento Jira che propone MongoDB, quando l'utente preme «Aggiorna», allora la pedina diventa «contestata» con il segno «da confermare» e il contatore aumenta di uno.
- T7-A2 — Dato la stessa decisione contestata, quando la issue viene poi chiusa come Won't Do e l'utente preme «Aggiorna», allora la stessa transizione riceve la nuova prova e la decisione torna confermata senza chiedere una conferma; se invece arriva una issue Done che adotta MongoDB, la transizione propone «sostituita».
- T7-A3 — Dato eventi già elaborati, quando l'utente preme «Aggiorna» di nuovo, allora nessun evento produce fatti due volte; un secondo «Aggiorna» durante un job in corso restituisce il job in corso.
- T7-A4 — Dato un replay interrotto (riavvio durante l'elaborazione o modello non disponibile), quando riparte o l'utente preme di nuovo «Aggiorna», allora riprende dal primo evento non elaborato; se l'interruzione era durante il download, la board chiede di premere di nuovo «Aggiorna».
- T7-A5 — Dato commenti e cambi di stato precedenti al tempo zero, o issue create da Helmuth con il marcatore, quando il replay li legge, allora non producono transizioni.
Fuori scope: Confluence e Bitbucket (T9), decisioni nuove e primo contatto (T10), conferma (T8).
Registro:
- base: 229c4cb
- test congelati: 559dc95 — backend/tests/integration/replay/__init__.py, backend/tests/integration/replay/conftest.py (Jira finto e giudice finto), backend/tests/integration/replay/test_refresh.py, forge-app/static/board/src/pending/PendingBanner.test.tsx. Schema del giudice fissato dai test: `verdicts: list[RelationVerdict]` con `candidate` (indice nell'ordine del prompt), `nli`, `adds_detail`, `proposes_alternative`, `new_statement`, `rationale`, `confidence`.
- esecutore: claude — commit a1160c5. Backend 152 passati, frontend 47; `ruff`, `mypy`, `eslint`, `build`, `check:api` puliti.
- Scelte locali:
  - (1) l'id della transizione è scelto da chi scrive il fatto `transition_proposed`, e l'event store lo usa come id dell'evento;
  - (2) `evidence_added` porta il `to_state` ricalcolato con `aggregation.next_state` su tutte le prove della transizione aperta, così la proiezione resta pura;
  - (3) in fase `process` i cambiamenti si elaborano in serie, estrazione compresa (il design la vorrebbe in parallelo): un errore del modello lascia scritti i cambiamenti precedenti;
  - (4) a parità di istante gli eventi si ordinano per chiave della issue in ordine naturale e poi per tipo, in modo deterministico;
  - (5) ogni riga di `raw_events` porta un'istantanea della issue (stato, categoria, risoluzione) al momento del download, e l'impegno usa l'istantanea più recente;
  - (6) una prova per cambiamento, con tutti gli `raw_event_ids`;
  - (7) gli eventi Confluence e Bitbucket (già presenti per la board demo) restano non elaborati fino a T9;
  - (8) le decisioni nuove (tutti i candidati `unrelated`) si scartano fino a T10;
  - (9) `transition_reviewed` gestisce per ora solo `confirmed` (lo stato provvisorio diventa definitivo); la correzione è di T8.
- review: correttezza e conformità, entrambe OK, nessun BLOCCANTE o IMPORTANTE, nessun commento segnalato; nessun giro di fix.
- MINORI: (1) `_new_tile` chiama embedding e giudice dentro la transazione che tiene il lock sulla board: da spostare prima del lock (utile con T8); (2) `_transition_history` e `_snapshots` rileggono tutta la storia della board: da filtrare per decisione o transizione; (3) l'impegno usa l'istantanea più recente della issue (scelta locale 5); (4) il messaggio del banner per `budget_exceeded` dice che il replay riprende domani da solo, ma serve premere di nuovo «Refresh»; (5) il revisore di conformità chiede un test UI per `restart_during_download`, che però esiste già (`it.each` in `PendingBanner.test.tsx`).
- **Chiusura (2026-12-09):** sha finale a1160c5. A1–A5 soddisfatti.

## T8 · Confermare o correggere una transizione   [fatto]
Tipo: fetta verticale
Fonte: CUJ 3; G4; Riferimento di dominio, «Human in the loop»; Decisioni (D12); Piano, `POST /api/transitions/{id}/review`, `GET /api/transitions/pending`, file 13, 33 (`confirm_transition`), DI24, DI35
Dipende da: T4, T7
Codice esistente toccato: nessuno
Esecutore: agy
Obiettivo: Dal pannello di una pedina provvisoria l'utente legge prove e verdetto, poi conferma o corregge (stato, testo o tile). La transizione diventa definitiva, il segno «da confermare» sparisce e le correzioni diventano esempi etichettati.
Accettazione:
- T8-A1 — Dato una pedina provvisoria, quando l'utente preme «Conferma», allora lo stato proposto diventa definitivo, il segno sparisce e il contatore diminuisce di uno.
- T8-A2 — Dato una pedina provvisoria, quando l'utente sceglie «Correggi» e cambia stato, testo o tile, allora la pedina mostra la versione dell'utente (spostandosi senza rovina se cambia tile) e la correzione si salva come esempio etichettato.
- T8-A3 — Dato un pannello aperto su una transizione, quando nel frattempo un aggiornamento le ha aggiunto prove, allora la conferma viene rifiutata e il pannello mostra la versione nuova da guardare di nuovo.
- T8-A4 — Dato una decisione con una transizione più recente, quando l'utente prova a rivedere quella vecchia, allora l'operazione viene rifiutata.
Fuori scope: riallineamento (T12, T13), riassegnazione dopo la cancellazione di una tile (T16).
Registro:
- base: dbaf6a4
- test congelati: ef070dc — backend/tests/integration/replay/test_transitions.py, forge-app/static/board/src/panel/PawnReview.test.tsx. Scelte fissate dai test: solo le correzioni salvano esempi etichettati (`relation`, più `tile` se cambia la tile), la conferma no; `GET /api/transitions/pending` risponde `items[]`; il 409 `stale_seq` porta in `detail` lo stesso oggetto di `/pending`.
- agy: tentativo 1 avviato
- agy: conversation c46286ea-3ce4-44ba-946e-3a2dc1a846b8, status SUCCESS, esito DEVIAZIONE (nessun file toccato). Motivo verificato dal master: fondato, vedi D10.
- D10 accettata: test corretto nel commit 6700485. **Test congelati ora: 6700485**.
- agy: tentativo 2 avviato
- agy: conversation cd13e767-4e06-4810-9ced-b58b91d87bd5, status SUCCESS, esito FATTO. Verifica del master: HEAD invariato, solo file di produzione, backend 166 passati, frontend 54, `ruff`, `mypy`, `eslint`, `build`, `check:api` puliti, test congelati intatti, nessun commento.
- esecutore: agy (tentativi 2: il primo fermato da D10) — commit e89ec39
- review: correttezza DA SISTEMARE (IMPORTANTI: (a) una transizione già rivista si può rivedere di nuovo; (b) `tile_id` omesso nella correzione sposta la pedina in «Altro»); conformità DA SISTEMARE (IMPORTANTI: (c) campi in più in `transition_reviewed` non dichiarati, risolto con D11; (d) `expected_seq` confrontato con un valore diverso dal `last_seq` restituito in `detail`; MINORE: con `corrected` `state` e `tile_id` dovrebbero essere obbligatori).
- Obiezione del master su (a): il design (riga `transition_reviewed`) permette esplicitamente di rivedere di nuovo una transizione già confermata se è l'ultima della decisione, per annullare una sostituzione confermata. Non si corregge; resta aperto per la verifica.
- Giro di fix affidato ad Antigravity: (b) e il MINORE insieme (con `corrected` i campi `state` e `tile_id` obbligatori nel corpo, `null` ammesso = «Altro»), (d) `last_seq` unico per controllo e risposta, compresi i `transition_reviewed`.
- agy: tentativo 3 avviato (rilievi della review)
- agy: conversation cd13e767-4e06-4810-9ced-b58b91d87bd5, status SUCCESS, esito FATTO. Verifica del master: backend 171 passati (5 nuovi in `test_review_body.py`), frontend 54, lint/build/`check:api` puliti, test congelati intatti, nessun commento. Commit 14509ce (`fix(T8): review`).
- Verifica del fix: correttezza OK (obiezione del master accettata: la nuova revisione di una transizione già rivista è prevista dal design); conformità OK.
- MINORI: i pulsanti del pannello sono in inglese («Confirm», «Correct»), coerenti con il resto dell'interfaccia; `mypy .` sui test segnala annotazioni mancanti (solo test, non in CI).
- **Chiusura (2026-12-09):** sha finale 14509ce. A1–A4 soddisfatti. Deviazioni D10 e D11 accettate.

## T9 · Confluence e Bitbucket nel replay   [fatto]
Tipo: fetta verticale
Fonte: G3; Decisioni (D6, D15, D21); Piano, file 26 (Confluence, Bitbucket), 28 (`bitbucket.py`, `payload_links.py`, versioni Confluence), 29 (riassunto dei diff), DI16
Dipende da: T7
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: «Aggiorna» legge anche le nuove versioni delle pagine Confluence collegate alle issue (esclusi i documenti di specifica) e, con il token del repository, PR, commenti, commit e diff delle dipendenze e della configurazione. Gli eventi collegati tra fonti diverse formano un solo cambiamento. Per la board demo gli eventi Bitbucket vengono dai dati preparati.
Accettazione:
- T9-A1 — Dato una pagina di lavoro collegata a una issue, quando una sua nuova versione contraddice una decisione e l'utente preme «Aggiorna», allora la decisione riceve una transizione provvisoria con la prova che rimanda a quella versione.
- T9-A2 — Dato una modifica umana alla pagina di specifica dopo la baseline, quando l'utente preme «Aggiorna», allora non nasce nessun drift.
- T9-A3 — Dato una PR mergiata che cambia `package.json` e cita una issue già discussa, quando il replay la elabora, allora issue e PR formano un solo cambiamento, la prova riporta solo i pacchetti cambiati (mai il diff grezzo né valori di configurazione) e la PR conta come definitiva; una PR rifiutata conta come proposta.
- T9-A4 — Dato una board demo, quando l'utente preme «Aggiorna», allora gli eventi Bitbucket preparati entrano con le loro date simulate senza chiamare Bitbucket.
Fuori scope: Teamwork Graph (T20).
Registro:
- base: 14509ce
- Test scritti in anticipo (in `.egm/helmuth/next-tests/`) mentre Antigravity implementava T8, su decisione dell'utente («solo test in anticipo»).
- test congelati: 7b6d46e — backend/tests/integration/sources/__init__.py, conftest.py (Confluence e Bitbucket finti), test_confluence.py, test_bitbucket.py, test_demo_replay.py. 25 rossi per funzionalità mancante, 3 verdi che controllano un «non fare nulla» (pagina di specifica e pagina fuori perimetro non lette).
- Dal 2026-12-10 l'utente è assente fino al mattino e ha chiesto di applicare l'opzione consigliata a ogni scelta e di presentare le decisioni al rientro.
- esecutore: claude — commit 65cd1c7. Backend 199 passati, frontend 54; `ruff`, `mypy` puliti.
- Scelte locali:
  - (1) il riassunto dei diff sta in `ingest/diff_summary.py` e non in `normalize.py` (file 29), per tenere separate normalizzazione e parsing dei manifest;
  - (2) i collegamenti in `link_map` vengono da: link remoti delle issue (`GET /issue/{key}/remotelink`, 404 tollerato), chiavi delle issue nei titoli e nei rami delle PR e nei messaggi dei commit;
  - (3) il perimetro Confluence è: pagine `issue_page` in `link_map`, più pagine fonte delle tile, meno i documenti di specifica. Le versioni già presenti in `raw_events` non si rileggono, e il paragrafo precedente viene dal payload della versione precedente (`blocks`);
  - (4) una prova per cambiamento, con la fonte del primo evento; un cambiamento è impegnato se contiene una pagina pubblicata, una PR mergiata o una issue Done;
  - (5) il raggruppamento attraversa gli archi anche quando l'oggetto intermedio (per esempio la issue) non ha eventi nel replay corrente;
  - (6) i cursori di Jira e Bitbucket avanzano solo a download riuscito; per Confluence il cursore è l'elenco delle versioni già salvate.
- review: correttezza DA SISTEMARE (IMPORTANTE: nessun arco tra una PR e il suo commit di merge, quindi uno squash senza chiave restava fuori dal cambiamento); conformità DA SISTEMARE (IMPORTANTI: un link remoto verso una pagina inesistente o di un altro sito bloccava «Aggiorna» con `upstream_error`; la riga `pull_request` usava la data di creazione invece di `updated_on`, perdendo i merge dopo `time_zero`). MINORI: revisori delle PR non in `account_refs`; `commits_since` ignora in silenzio un codice inatteso; diff e diffstat riletti per i commit della finestra di sovrapposizione; `JSON_ENTRY` di `package.json` conta anche chiavi non di dipendenza.
- Giro di fix (f68d863): pagine che rispondono 404 o 403 saltate; link remoti accettati solo dal `site_url` del tenant (quando è noto); `occurred_at` della PR = `demo_date`, altrimenti `updated_on`, altrimenti `created_on`; arco `pr_commit` tra PR e commit di merge (deviazione D12); URL della prova Confluence con `pageVersion`. Tre test nuovi in `backend/tests/integration/sources/test_review_fixes.py`. Test di sources, replay e demo: 94 passati.
- Verifica del fix: correttezza OK, conformità OK.
- MINORI: revisori delle PR non in `account_refs`; `commits_since` ignora in silenzio un codice inatteso; diff e diffstat riletti per i commit della finestra di sovrapposizione; `JSON_ENTRY` di `package.json` conta anche chiavi non di dipendenza; mancano test per il filtro dei link di altri siti, per il 403 e per `pageVersion`.
- **Chiusura (2026-12-10):** sha finale 13674fb. A1–A4 soddisfatti. Deviazione D12 accettata dal master su autorizzazione dell'utente.

## T10 · Decisioni nuove e primo contatto   [fatto]
Tipo: fetta verticale
Fonte: G3; Riferimento di dominio, «Regole trasversali» (nessun legame forte), glossario (primo contatto); Decisioni (D24); Piano, file 22 (decisione nuova, precedenza), 31 (decisione nuova, `first_contact`)
Dipende da: T9
Codice esistente toccato: nessuno
Esecutore: agy
Obiettivo: Una decisione che non corrisponde a nessuna della board diventa una pedina «nuova», ma solo se il cambiamento è definitivo e il giudice conferma che è una decisione adottata. Ogni decisione mostra il primo contatto con il codice (prima PR o commit collegati).
Accettazione:
- T10-A1 — Dato una issue chiusa in Done che introduce Redis come cache, senza decisioni simili sulla board, quando l'utente preme «Aggiorna», allora nella tile assegnata compare una pedina «nuova» da confermare.
- T10-A2 — Dato la stessa idea solo proposta in un commento, oppure chiusa come Won't Do, quando il replay la elabora, allora non nasce nessuna pedina nuova.
- T10-A3 — Dato un cambiamento che contraddice una decisione esistente, quando il replay lo elabora, allora produce la transizione su quella decisione e non anche una decisione nuova.
- T10-A4 — Dato una decisione le cui prove citano issue collegate a PR o commit, quando l'utente apre il pannello, allora vede la data del primo contatto, cioè la più vecchia tra quelle PR e commit.
- T10-A5 — Dato una pedina nuova, quando l'utente la corregge con «nessuno stato», allora sparisce dalla board e resta nella cronologia.
Fuori scope: —
Registro:
- base: 0396a2f
- Test scritti in anticipo (in `.egm/helmuth/next-tests/T10/`).
- test congelati: bb49b9d — backend/tests/integration/newdecisions/__init__.py, backend/tests/integration/newdecisions/conftest.py, backend/tests/integration/newdecisions/test_new_decisions.py, forge-app/static/board/src/panel/FirstContact.test.tsx. 10 rossi per funzionalità mancante, 5 verdi di guardia (nessuna decisione nuova da commento, issue non chiusa o contraddizione; nessun primo contatto senza PR o commit); i 2 test del pannello sono di regressione (la riga «First contact» c'è già).
- agy: tentativo 1 avviato
- agy: conversation 6dbd89ff-37c8-4de2-b1d0-4d94606e8dae, status SUCCESS, esito FATTO. Verifica del master: nessun commit di Antigravity, solo file di produzione, backend 217 passati, frontend 75, `ruff`, `mypy`, `eslint`, `build`, `check:api` puliti, test congelati intatti, nessun commento.
- esecutore: agy (tentativi 1) — commit 56353b2
- review: correttezza OK (MINORI: due affermazioni quasi identiche nello stesso cambiamento possono creare due pedine nuove; il primo contatto non si aggiorna se poi compare una PR più vecchia); conformità DA SISTEMARE (IMPORTANTE: sotto `NEW_DECISION_THRESHOLD` il replay salta la classificazione dei candidati, quindi una contraddizione con coseno basso non produce più la transizione; MINORE: `first_contact` porta `decision_id`, che la tabella dei fatti non elencava; corretto dal master nel design doc, stessa logica di D11).
- agy: tentativo 2 avviato (rilievi della review)
- agy: conversation 6dbd89ff-37c8-4de2-b1d0-4d94606e8dae, status SUCCESS, esito DEVIAZIONE (nessun file toccato): con la classificazione sempre attiva, il giudice finto risponde `entail` a ogni candidato quando il testo contiene «Won't Do», e il test Won't Do di T10 fallirebbe. Motivo verificato dal master: fondato, vedi D13.
- D13 accettata (commit fd707a9). Il giro di fix non prevede un altro tentativo di Antigravity: la correzione l'ha fatta il master. Il replay classifica sempre i candidati e valuta la decisione nuova solo se nessun verdetto è non neutrale, il coseno migliore è sotto soglia e il cambiamento è impegnato. Test nuovo `backend/tests/integration/newdecisions/test_low_similarity.py`. Commit cd2f49c (`fix(T10): review`).
- esecutore aggiornato: agy (tentativi 1) più giro di fix del master.
- Verifica del fix: correttezza OK, conformità OK (D13 cambia solo ciò che dichiara).
- MINORI: due affermazioni quasi identiche nello stesso cambiamento possono creare due pedine nuove; il primo contatto non si aggiorna se poi compare una PR più vecchia; ora la classificazione costa una chiamata al giudice anche sotto soglia.
- **Chiusura (2026-12-10):** sha finale cd2f49c. A1–A5 soddisfatti. Deviazione D13 accettata dal master su autorizzazione dell'utente.

## T11 · Valutazione e taratura delle soglie   [fatto]
Tipo: fetta verticale
Fonte: G2, G3; Riferimento di dominio, «Valutazione»; Decisioni (D16, D22); Non-Functional Requirements (costi e latenza); Piano, file 42, DI14, DI31; Verification Plan (Valutazione)
Dipende da: T10
Codice esistente toccato: nessuno
Esecutore: agy
Obiettivo: Due comandi tarano le soglie sulla parte di taratura e misurano la pipeline sulla parte di misura, con modelli veri e senza sito Atlassian. Il report dice se G2, G3 e gli obiettivi di costo e durata sono raggiunti, con i conteggi accanto alle percentuali.
Accettazione:
- T11-A1 — Dato lo scenario, quando si lancia `tune.py`, allora produce un file di soglie, chiama i modelli una sola volta per ogni domanda distinta e si ferma se la spesa supera il limite indicato.
- T11-A2 — Dato le soglie tarate, quando si lancia `run_eval.py --split test`, allora il report riporta precision e recall dell'estrazione, recall@K, matrice di confusione delle relazioni, recall dei drift sulla parte di misura, falsi drift su tutto lo scenario, costo e durata del replay, ognuno con il suo conteggio.
- T11-A3 — Dato il report, quando un valore è sotto la soglia di G2, G3 o degli obiettivi di costo e durata, allora il report lo segnala come non raggiunto.
Fuori scope: cascata Jev e reranker (rinviati da D16).
Registro:
- base: cd2f49c
- Test scritti in anticipo (in `.egm/helmuth/next-tests/T11/`).
- test congelati: 6cba284 — backend/tests/unit/test_eval_metrics.py, backend/tests/unit/test_eval_tune.py, backend/tests/unit/test_eval_report.py. La misura reale con modelli veri, Postgres e `fake_ingest` non è coperta dai test automatici: va eseguita a mano (Verification Plan, Valutazione).
- agy: tentativo 1 avviato
- agy: conversation aa33717b-7afe-4f89-b5dd-e1b5412443dc, status SUCCESS, esito FATTO. Verifica del master: nessun commit di Antigravity, solo i quattro moduli nuovi in `eval/`, suite backend completa verde, `ruff` (anche su `eval/`), `mypy` puliti, test congelati intatti, nessun commento. Il `main()` di `run_eval.py` con modelli veri non è stato eseguito (costa): resta da lanciare a mano.
- esecutore: agy (tentativi 1) — commit aea124d
- review:
  - correttezza «OK» ma con 2 IMPORTANTI: il tetto giornaliero del tenant (3 USD) ferma la taratura prima di `--max-usd`; `run_eval.py` senza limite di spesa;
  - conformità DA SISTEMARE, 5 IMPORTANTI: tetto del tenant; candidati della taratura diversi dalla baseline estratta e transizioni contate più volte; drift contato solo dalla relazione del primo `transition_proposed`; precision con tutte le estrazioni senza corrispondenza nello split `test`; ciclo del replay copiato invece della pipeline vera;
  - MINORI: helper copiati da `load_demo`; obiettivo della tile come accuratezza e non F1; chiave della cache; soglie predefinite usate in silenzio; `tile_change` senza controllo di `new_tile_id`.
- agy: tentativo 2 avviato (rilievi della review)
- agy: conversation aa33717b-7afe-4f89-b5dd-e1b5412443dc, status SUCCESS, esito FATTO. Verifica del master: suite completa 250 passati (8 nuovi in `test_eval_review.py`), `ruff` e `mypy` puliti anche su `eval/`, test congelati intatti, nessun commento. Commit 55e4b63 (`fix(T11): review`).
- verifica dopo il fix: correttezza OK (2 su 2 risolti), conformità OK (7 su 7 risolti); nessun nuovo BLOCCANTE o IMPORTANTE, nessun commento.
- MINORI non corretti: `fake_ingest.py` usa membri privati di `load_demo`; nella taratura l'obiettivo della tile è l'accuratezza e non l'F1; la chiave della cache non coincide con quella delle registrazioni dei test.
- Resta a mano: eseguire `eval/tune.py` e `eval/run_eval.py` con i modelli veri (costo stimato sotto i 10 USD) e registrare nel README i numeri di G2 e G3.
- chiuso: sha finale 55e4b63.

## T12 · Riallineare: «Accetta» e «Apri ticket»   [fatto]
Tipo: fetta verticale
Fonte: CUJ 4; G6; Riferimento di dominio, «Human in the loop» (persone collegate); Decisioni (D7, D12, D19, D23); Piano, `POST /api/realign/preview`, `execute`, `GET /api/realign/{id}`, file 13 (`RealignPreview`), 34 (tabella delle azioni, `open_ticket`, `accept`), DI36
Dipende da: T8, T10
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: Su una decisione in drift con la transizione rivista, il pannello propone le azioni disponibili per il suo stato, con quella suggerita in evidenza. «Accetta» registra il motivo e toglie la decisione dal drift. «Apri ticket» mostra titolo, descrizione e assegnatario proposto, e dopo la conferma crea la issue con i permessi dell'utente.
Accettazione:
- T12-A1 — Dato una decisione sostituita e confermata, quando l'utente sceglie «Accetta» e scrive il motivo, allora la decisione torna confermata con il testo nuovo, esce dal drift e la cronologia mostra l'azione con il motivo; senza motivo l'azione non parte.
- T12-A2 — Dato una decisione in drift, quando l'utente sceglie «Apri ticket», allora vede l'anteprima con titolo, descrizione e assegnatario proposto, e la issue nasce solo dopo la conferma esplicita, con il marcatore di Helmuth; la decisione resta in drift con il ticket nella cronologia.
- T12-A3 — Dato un utente senza il permesso di creare issue nel progetto, quando conferma l'apertura del ticket, allora l'app mostra che Jira ha rifiutato la scrittura e non registra l'azione.
- T12-A4 — Dato un'azione eseguita su una transizione, quando l'utente rivede poi quella transizione, allora il pannello mostra l'avviso che l'azione è stata fatta su un verdetto poi corretto, con il link da sistemare a mano.
- T12-A5 — Dato una transizione ancora provvisoria, quando l'utente apre il pannello, allora le azioni di riallineamento non sono disponibili.
Fuori scope: «Aggiorna la spec» (T13).
Registro:
- base: 55e4b63
- Test scritti in anticipo (in `.egm/helmuth/next-tests/T12/`); prima prova: 15 rossi per funzionalità mancante (404 su `/api/realign/*`), 1 verde di guardia (nessun `realignment_stale` senza azione eseguita); 6 rossi nella pagina.
- test congelati: c8e59f1 — backend/tests/integration/realign/{__init__,conftest,test_realign}.py, forge-app/static/board/src/panel/RealignPreview.test.tsx.
- Antigravity disponibile (prova del preflight superata).
- esecutore: claude; feat 1d1c4e5. Scelte: `update_spec` risponde 409 `action_unavailable` fino a T13; anteprima di «Apri ticket» legge tipo di issue e assegnatari con il token dell'utente (in mancanza, quello di sistema); i fatti `realignment_*` della transizione contano per `last_seq`, così la revisione successiva usa il seq dell'ultimo fatto; `accepted_at` si azzera quando una revisione cambia lo stato (design, `decisions`); link della issue dal sito, altrimenti dal campo `self` della risposta di Jira.
- review: correttezza DA SISTEMARE (1 IMPORTANTE: chiave della issue persa se il salvataggio di `external_done` fallisce, quindi un nuovo «Conferma» crea una seconda issue); conformità OK.
- fix e49e917 (`fix(T12): review`): se il salvataggio fallisce dopo la creazione della issue, la chiave si riscrive in una transazione nuova. Suite verde (backend 266, frontend 83).
- verifica: correttezza OK (rilievo risolto); conformità DA SISTEMARE: resta aperto un caso.
- **Aperto (IMPORTANTE, conformità)** — Dopo che Jira ha creato la issue, l'app legge ancora l'indirizzo del sito dal database per costruire il link. Se proprio quella lettura fallisce, la chiave della issue non viene salvata e un nuovo «Conferma» creerebbe una seconda issue uguale su Jira. È raro (serve un guasto del database in quell'istante), ma è la stessa garanzia che il design chiede. Opzioni: (a) **consigliata**: spostare la lettura del link dopo il salvataggio della chiave (o usare il link restituito da Jira se la lettura fallisce), due righe, poi verifica dei revisori solo su questo punto; (b) accettare così; (c) rimandare a un nuovo ticket.
- Rilievi MINORE (non corretti): `realignment_stale` duplicato se la stessa transizione si rivede due volte; anteprima di «Apri ticket» che legge Jira con il token dell'utente invece di quello di sistema (D23); messaggio generico per `update_spec` e `refresh_embeddings` non chiamato (da fare in T13); ripiego senza lock tra rollback e nuovo salvataggio e nessun test del ripiego.
- Decisione dell'utente del 2026-12-10 sul rilievo aperto: opzione (a). Fix fb4711b: la chiave della issue si salva prima di leggere l'indirizzo del sito; il ripiego costruisce il link senza database (sito dal FIT, altrimenti link di Jira). Suite verde (backend 266). Verifica dei due revisori: OK, rilievo risolto.
- Rilievi MINORE della verifica: nel ripiego, se il FIT non porta il sito, il link salvato è quello REST di Jira; se fallisce anche il ripiego la chiave si perde (doppio guasto del database).
- chiuso: sha finale fb4711b. A1–A5 soddisfatti.

## T13 · Riallineare: «Aggiorna la spec»   [fatto]
Tipo: fetta verticale
Fonte: CUJ 4; G6; Decisioni (D21, D23, D25); Piano, file 34 (`update_spec`, `external_done`), `baseline_updated`, DI12
Dipende da: T12
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: Per una decisione che viene da una pagina Confluence, l'utente vede il diff del paragrafo proposto (marcato come testo generato dal modello) e, dopo la conferma, l'app scrive la nuova versione della pagina con i suoi permessi. La decisione torna confermata e il testo nella spec si aggiorna senza generare drift.
Accettazione:
- T13-A1 — Dato una decisione sostituita da una pagina Confluence, quando l'utente chiede l'anteprima e conferma, allora la pagina ha una nuova versione con il paragrafo aggiornato, la decisione torna confermata con testo nella spec uguale al testo attuale, e il replay successivo non crea drift da quella modifica.
- T13-A2 — Dato una pagina modificata da qualcuno dopo l'anteprima, quando l'utente conferma, allora l'app chiede una nuova anteprima e non scrive.
- T13-A3 — Dato una decisione che viene da un file del repository, oppure Confluence in sola lettura, quando l'utente apre il pannello, allora «Aggiorna la spec» non è disponibile.
- T13-A4 — Dato una scrittura riuscita su Confluence seguita da un errore del backend, quando l'utente riprova, allora l'app completa la registrazione senza scrivere di nuovo la pagina.
- T13-A5 — Dato una decisione già aggiornata una volta, quando cambia di nuovo e l'utente aggiorna la spec, allora l'app ritrova il paragrafo scritto la volta prima.
Fuori scope: aggiornamento di file del repository.
Registro:
- base: 265c26e
- Antigravity non serve: T13 ha `Esecutore: claude`. Suite di partenza verde (backend 425, frontend 244).
- test congelati: 3b48f5c — backend/tests/integration/realign/{conftest,test_update_spec}.py, forge-app/static/board/src/panel/RealignUpdateSpec.test.tsx. Prima prova: backend 10 rossi (409 `action_unavailable` su `update_spec`), 4 verdi di guardia su A3; frontend 3 rossi (manca «Update spec»), 1 verde (A3 con file del repository).
- implementazione (esecutore: claude): `update_spec` in `services/realign.py` (anteprima con il giudice e il diff a parole; esecuzione che rilegge la pagina con il token dell'utente, 409 `stale_page_version` se la versione è cambiata, scrittura della versione successiva, `external_done` con la versione scritta, poi `baseline_updated` + `realignment_executed` nella stessa transazione); blocco `<p>`/`<li>`/`<td>` trovato con `quote_check.locate` in `ingest/storage.py`; nuovo fatto `BaselineUpdated` nella proiezione (aggiorna `spec_statement`, `quote`, versione in `source`); pannello con «Update the spec» (solo per decisioni da Confluence o `new`), diff e avviso «Model-generated text». Scelte: `external_version` diventa un intero (migrazione 0002, API e fatto), come chiedono i test; per `new` il paragrafo si aggiunge dopo il blocco del primo candidato del retrieval con fonte Confluence; `refresh_embeddings` non serve perché `statement` non cambia. Rigenerati `openapi.json` e `schema.ts` (mancavano anche due endpoint di T19).
- Suite: frontend 248 verdi; backend 431 verdi e 6–8 test di T13 rossi a caso per D23 (dipende da quale delle due pedine uguali viene sostituita). Review non ancora fatta: si fa dopo la decisione su D23.
- D23 accettata dall'utente; giudice finto corretto. Correzione del codice trovata con A5: `TransitionProposed` ed `EvidenceAdded` azzerano `accepted_at` quando cambiano lo stato della decisione (prima lo azzerava solo la revisione, che però trovava lo stato già cambiato dalla proposta), così una decisione accettata o aggiornata torna in drift al cambiamento successivo. A5 aspetta D24.
- D24 accettata dall'utente; riga aggiunta al test A5. `tests/integration/realign`: 30 verdi.
- review: correttezza OK con 2 IMPORTANTE; conformità DA SISTEMARE con 1 IMPORTANTE. IMPORTANTE: (1) con Confluence in sola lettura il pannello mostra comunque «Update the spec» e il blocco arriva solo dopo il clic (A3; entrambi i revisori); (2) un paragrafo con link, grassetti o macro li perde nella nuova versione, e l'anteprima non lo dice (correttezza; MINORE per la conformità). MINORE: per `new` si usa il primo candidato con fonte Confluence, non il primo candidato in assoluto (tabella del file 34 ambigua rispetto alla riga 1203); `refresh_embeddings` non esiste nel codice (precede T13).
- fix (`fix(T13): review`): `board.spec_writable` nella risposta di `GET /api/board` (da `CONFLUENCE_WRITE_ENABLED`), passato al pannello, che con Confluence in sola lettura non mostra «Update the spec»; l'anteprima porta `drops_formatting` quando il paragrafo da sostituire contiene markup, e il pannello avvisa «This paragraph has links or formatting that the new text will not keep.». Test nuovi: `backend/tests/unit/test_t13_storage_blocks.py`, `forge-app/static/board/src/panel/RealignSpecWritable.test.tsx`. Suite verde: backend 466, frontend 250.
- verifica: correttezza OK (rilievi risolti); conformità OK (rilievo risolto).
- Design doc aggiornato con le scelte di T13: `board.spec_writable`, `drops_formatting` nell'anteprima, `external_version` intero.
- Rilievi MINORE (non corretti): per `new` si usa il primo candidato con fonte Confluence, non il primo in assoluto; `refresh_embeddings` non esiste nel codice (precede T13; con `update_spec` lo `statement` non cambia).
- chiuso: sha finale 7d04944. A1–A5 soddisfatti.

## T14 · Timeline: rivedere la storia   [fatto]
Tipo: fetta verticale
Fonte: CUJ 5; G5; Decisioni (D9, D20); Piano, file 8, 14 (timeline), 15 (`Timeline`, `projection.test`), `GET /api/board` (`steps[]`), DI1, DI23, DI42
Dipende da: T8
Codice esistente toccato: nessuno
Esecutore: agy
Obiettivo: Sotto la board uno slider a passi percorre tutti i fatti dal tempo zero a oggi, con barre per giorno e un pulsante play. La board mostra lo stato a ogni passo, comprese le tile poi cancellate, e si anima solo dove qualcosa cambia.
Accettazione:
- T14-A1 — Dato una board con transizioni, quando l'utente trascina lo slider indietro, allora la board mostra lo stato di quel passo, comprese le tile poi cancellate e le pedine non ancora nate assenti.
- T14-A2 — Dato lo slider su un passo passato, quando l'utente prova a confermare, spostare o riallineare, allora la board non lo permette finché non si torna all'ultimo passo.
- T14-A3 — Dato il play, quando parte, allora avanza di 2 passi al secondo e anima solo le pedine il cui stato cambia.
- T14-A4 — Dato l'ultimo passo, quando si confronta con la board di oggi, allora i due stati coincidono.
Fuori scope: —
Registro:
- base: 65cd1c7
- Test scritti in anticipo (in `.egm/helmuth/next-tests/T14/`). Prima del congelamento il master ha spostato il file condiviso in `fixtures/board_steps.json` nella radice del repository (file 39: «fixtures/», condiviso tra Python e TypeScript), e ha corretto di conseguenza il percorso negli import dei due test.
- test congelati: 3731138 — fixtures/board_steps.json, forge-app/static/board/src/state/projection.test.ts, forge-app/static/board/src/timeline/Timeline.test.tsx.
- agy: tentativo 1 avviato
- agy: conversation 02463434-d1d8-49d5-bbe9-fc72ae7e1806, status SUCCESS, esito FATTO. Verifica del master: nessun commit di Antigravity, solo file di produzione del frontend, frontend 72 passati, `eslint`, `build`, `check:api` puliti, test congelati intatti, nessun commento.
- esecutore: agy (tentativi 1) — commit 7913cea
- review: correttezza OK (MINORI: barre dei giorni non raggiungibili da tastiera; evidenziazione `data-changed` che resta dopo il play); conformità DA SISTEMARE (IMPORTANTE: se la board si ricarica durante il play, la riproduzione torna indietro da `playOrigin`; MINORI: `sameDecisionState` confronta un elenco fisso di campi; il ticket dice «Codice esistente toccato: nessuno», ma per la sola lettura e l'animazione cambiano App, Bench, HexBoard, Pawn, Tile, PawnPanel e PendingBanner, modifiche necessarie per A2 e A3; barre dei giorni senza tastiera).
- agy: tentativo 2 avviato (rilievi della review)
- agy: conversation 02463434-d1d8-49d5-bbe9-fc72ae7e1806, status SUCCESS, esito FATTO. Verifica del master: frontend 73 passati (1 nuovo, `TimelineReload.test.tsx`), lint e build puliti, test congelati intatti, nessun commento. Commit 1528ae5 (`fix(T14): review`).
- Verifica del fix: correttezza OK, conformità OK.
- MINORI: barre dei giorni non raggiungibili da tastiera (sono `div` cliccabili); evidenziazione `data-changed` che resta dopo il play; `sameDecisionState` confronta un elenco fisso di campi; codice esistente toccato (App, Bench, HexBoard, Pawn, Tile, PawnPanel, PendingBanner) per sola lettura e animazione, necessario per A2 e A3.
- **Chiusura (2026-12-10):** sha finale 1528ae5. A1–A4 soddisfatti.

## T15 · Agente Rovo «Helmuth»   [fatto]
Tipo: fetta verticale
Fonte: CUJ 6; G7; Technical Plan, «Rovo e MCP»; Riferimento di dominio, «Agente Rovo e server MCP»; Decisioni (D7, D23); Piano, file 3 (moduli Rovo), 33, 35 (`rovo.py`), «Link alla board», DI6, DI43
Dipende da: T10
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: Sul sito c'è l'agente Rovo «Helmuth» con quattro action in sola lettura. Chiedendo «we want to move to MongoDB, does it conflict with the spec?» o «what changed since October?», l'agente risponde citando la decisione, la sezione della spec, lo stato e il link alla pedina.
Accettazione:
- T15-A1 — Dato la board demo, quando un utente chiede a Rovo se passare a MongoDB contraddice la spec, allora la risposta cita la decisione «PostgreSQL», la sua sezione e il link alla pedina.
- T15-A2 — Dato la board demo, quando un utente chiede cosa è cambiato da una data, allora Rovo elenca i drift per tile e i cambiamenti principali dopo quella data.
- T15-A3 — Dato una qualsiasi delle quattro action, quando Rovo la chiama, allora non viene scritto nessun fatto e nessuna transizione viene confermata.
- T15-A4 — Dato un modello lento o il tetto di spesa raggiunto, quando Rovo chiama `check_against_spec`, allora riceve un errore chiaro entro il tempo limite di Forge.
Fuori scope: server MCP (T17).
Registro:
- base: 643a176
- D4 (forma del payload Rovo): documentazione Forge (manifest-reference/modules/rovo-action) — l'endpoint remoto riceve gli input dell'action come chiavi di primo livello più `context` (`cloudId`, `moduleKey`, eventuale `jira`/`confluence`); verifica sul sito ancora da fare.
- test congelati: 13bff37 — backend/tests/integration/rovo/{__init__,conftest,test_rovo_mcp}.py. Rossi per la ragione giusta: 404 su `/rovo/*`, `KeyError` sui moduli `rovo:action`/`rovo:agent` del manifest. Verifiche manuali sul sito (non automatizzabili): scelta dell'action e risposta del modello di Rovo (A1, A2), forma reale del payload (D4), errore di A4 visto da Rovo.
- esecutore: claude; feat ae0f1d1: `/rovo/<action>`, `drift.get_drift_summary`, `drift.check_against_spec`, `llm.synchronous_calls` (un nuovo tentativo, 12 s), moduli `action`/`rovo:agent` nel manifest (D15). Test congelati dopo D14 e D15: efe2804. Scelte: `items` di `get_drift_summary` è l'oggetto della funzione (`tiles`, `changes`); `since` facoltativo (se manca, il tempo zero); board non attiva → 409 `invalid_state`; senza board → 404 `no_board`. Suite verde (backend 289, frontend 83), `forge lint` pulito.
- review: correttezza OK (solo MINORE); conformità DA SISTEMARE (1 IMPORTANTE: `get_decision_history` di Rovo restituiva solo i fatti, senza l'oggetto `decision` del file 33).
- fix d052add (`items` = oggetto intero: rompeva un test congelato, che si aspetta i fatti in `items`; commit fatto prima di leggere l'esito della suite) e 8008d4f (fatti in `items`, decisione nel campo `decision`). Suite backend verde (289).
- verifica: correttezza OK; conformità: rilievo risolto, ma **BLOCCANTE nuovo**: il modello `DecisionHistoryResponse` di `api/rovo.py` ha lo stesso nome di quello di `api/decisions.py`; FastAPI rinomina entrambi gli schemi OpenAPI, `schema.ts` perde `DecisionHistoryResponse` e `tsc --noEmit` (quindi `npm run build` della board) fallisce. I test della pagina passano perché vitest non controlla i tipi.
- ~~Aperto (BLOCCANTE)~~ risolto — La board non si compilava per un nome doppio introdotto dal fix. Opzioni: (a) **consigliata**: rinominare il modello Rovo in `RovoDecisionHistoryResponse`, rigenerare `openapi.json` e `schema.ts`, controllare `tsc --noEmit` e build, poi verifica dei revisori solo su questo punto; (b) altra correzione indicata dall'utente.
- Rilievi MINORE: `items` di `get_drift_summary` è l'oggetto (`tiles`, `changes`) mentre le altre action hanno elenchi; `synchronous_calls` trasforma ogni `TimeoutError` del blocco in errore del modello (anche un timeout del database); `since` obbligatorio per Rovo nel manifest ma facoltativo nel backend; `_in_drift` di `drift.py` esclude le decisioni scartate ed è diverso da quello di `realign.py`; voce «Other» (`tile_id` nullo) in `tiles[]` per le decisioni senza tile, non prevista dal design.
- Verifiche manuali sul sito ancora da fare: scelta dell'action e risposta di Rovo (A1, A2), forma del payload (D4), `siteUrl` nel FIT delle action (D14), errore di A4 visto da Rovo.
- Decisione dell'utente del 2026-12-10: opzione (a). Fix 5a01167: modello Rovo rinominato in `RovoDecisionHistoryResponse`, `openapi.json` e `schema.ts` rigenerati; `tsc --noEmit`, build della board e `check:api` puliti; suite verde (backend 289, frontend 83); test congelati invariati da efe2804.
- Verifica sul solo punto: correttezza OK, conformità OK; nessun rilievo nuovo.
- **Chiusura (2026-12-10):** sha finale 5a01167. A1–A4 coperti dai test; restano le verifiche manuali sul sito elencate sopra.
- Prova sul demo site Forge (2026-12-10; il sito di sviluppo gratuito non ha Rovo): A1 verificato, la risposta cita «PostgreSQL 16», la sezione «Data model» e il testo. Payload delle action (D4) e `siteUrl` (D14) funzionano. Il link alla pedina non apriva la board: il FIT porta l'ambiente come ARI (`ari:cloud:ecosystem::environment/<app>/<env>`), e il link ora usa solo l'ultimo segmento; test nuovo `tests/unit/test_board_url_environment.py`. Due agenti «Helmuth» in Rovo (installazione Jira e Confluence): da decidere.
- Il link apriva la board senza il pannello: la lettura di `decision` da `extension.location` («Link alla board», verificata al giorno 1) non era in nessun ticket. Ora la pagina apre il pannello della decisione indicata; test nuovo `panel/DecisionLink.test.tsx`; frontend 86 test verdi, lint, tipi e build puliti.
- A2 sul demo site: «what changed since October?» risponde 0 cambiamenti, perché lo scenario demo ha date fisse tra gennaio e febbraio 2026 e Rovo intende ottobre 2026. Rovo ha inventato un link alla board (`helmuth.app/board`), perché il riepilogo non ne porta uno. «Other» ha 12 decisioni in drift. Da decidere.
- Verifica sul demo site dopo D16 (2026-12-10, nuova installazione): A1 e A2 verificati dall'utente. Il link apre la board con il pannello della decisione; «what changed since October?» elenca drift per tile e cambiamenti con il link vero della board. Resta da vedere solo l'errore di A4 in Rovo. Aperti: due agenti «Helmuth» (installazione Jira e Confluence), molte decisioni in «Other», stile della board diverso dal prototipo (`docs/designs/helmuth-prototipo.html`, mai citato nei ticket), `POST /forge/uninstalled` ancora 404 (T19).
- Decisioni dell'utente del 2026-12-10: due agenti «Helmuth» in Rovo (installazione Jira e Confluence; leggono lo stesso tenant, quello dell'installazione Jira): si lasciano così e il README lo spiega (in T21). «Altro»: deviazione D17, accettata. Stile della board: ticket T22, criteri approvati.

## T16 · Creare e cancellare tile   [fatto]
Tipo: fetta verticale
Fonte: CUJ 8; Riferimento di dominio, «Regole trasversali» (tile nuove, tile cancellate) e «Board e UX» (Forma, Editor della tile); Decisioni (D11, D19, D27); Piano, `POST /api/tiles`, `DELETE /api/tiles/{id}`, errori `position_taken` e `validation_error`, file 11 (`TileEditor`), 26b, DI13; design `docs/designs/Editor della tile-html.zip`
Dipende da: T8, T24
Codice esistente toccato: `forge-app/static/board/src/` (board, pannello laterale), `backend/helmuth/api/`, `backend/helmuth/jobs/` (riassegnazione)
Esecutore: claude
Obiettivo: Sulla board di oggi l'utente crea una tile da un «+» con l'editor del design (titolo, descrizione, bioma, set di pedine, colore, fonti suggerite, anteprima) e cancella una tile con la X, dopo una conferma. Cancellando, le pedine vanno in «Other» e il classificatore propone per ciascuna una tile rimasta come transizione da confermare; se nessuna è adatta resta in «Other». La rotellina apre la scheda della tile in sola lettura. Le tile non si modificano dopo la creazione.
Accettazione:
- T16-A1 — Dato uno spazio libero con «+» sulla board di oggi, quando l'utente compila l'editor e preme «Create the tile», allora la tile compare in quel punto, con titolo, bioma, set e colore scelti; finché titolo o descrizione sono vuoti il pulsante resta disabilitato, e «Cancel» chiude l'editor senza creare nulla.
- T16-A2 — Dato una tile con pedine, quando l'utente preme la X e conferma «Delete» nel riquadro che dice quante pedine passano in «Other», allora le pedine passano in «Other» e, dopo il job di riassegnazione, ciascuna mostra la tile proposta con il segno «da confermare», oppure resta in «Other» senza proposta; con «Cancel» non cambia nulla.
- T16-A3 — Dato una tile, quando l'utente preme la rotellina, allora a destra si apre la scheda della tile in sola lettura, con la spiegazione che le tile non si modificano e il pulsante per cancellarla.
- T16-A4 — Dato una posizione già occupata o fuori dal piano, quando arriva la richiesta di creare una tile lì, allora l'app rifiuta con un messaggio chiaro e non scrive nulla; sulla timeline al passato «+», X e rotellina di cancellazione non sono disponibili.
- T16-A5 — Dato una pedina con una transizione aperta nella tile cancellata, quando l'utente rivede quella transizione, allora la pedina riceve la sua proposta di tile.
Fuori scope: modifica di una tile esistente (D27); spostamento delle tile (T26); conferma della proposta dal pannello della pedina (T25).
Registro:
- Rivisto il 2026-12-11 per D27: editor e piano senza bordi del nuovo design; esecutore da `agy` a `claude` perché crea le API delle tile.
- base: 7c6e664
- caratterizzazione: nessun test nuovo; revisione delle transizioni, board, pannello della pedina e spostamento delle pedine sono già fissati dai test congelati di T4, T8, T22, T24, T25 e T26.
- test congelati: 2338a75 — backend/tests/integration/baseline/test_tiles.py, backend/tests/integration/replay/test_tile_delete_transition.py, forge-app/static/board/src/board/TileCreateDelete.test.tsx
- esecutore: claude. Backend: fatto `TileDeleted` (`tile_id`, `deleted_at`) e campo `reassign` di `TransitionProposed` in `domain/models.py`; proiezione di `tile_deleted` (tile marcata cancellata, pedine in «Other» con `needs_reassign`, proposte verso la tile cancellata azzerate) e `needs_reassign` spento dal `transition_proposed` con `reassign`; `services/tiles.create_tile` e `delete_tile` (409 `position_taken`, 422 `validation_error` per titolo o descrizione vuoti e punto fuori dal piano, 404 per tile cancellata o inesistente; in bozza le `draft_decisions` della tile passano a nessuna tile e non si accoda il job); `POST /api/tiles` e `DELETE /api/tiles/{id}` in `api/tiles.py`; job `jobs/reassign_tiles.py` (file 26b) registrato in `main.py`, che usa `tile_targets` e `choose_tile` di `jobs/replay.py` (resi pubblici); `confirm_transition` accoda `reassign_tiles` se la pedina rivista resta da riassegnare; `GET /api/board` senza le tile cancellate (D19). Frontend: `setup/TileEditor.tsx` (editor nuovo e scheda in sola lettura, testi inglesi del design), «+» di `EmptySlot` che apre l'editor e sparisce al passato, X e rotellina in `Tile.tsx` con il riquadro di conferma, `createTile`/`deleteTile` in `api/client.ts`, pannello a destra e barra di avanzamento della riassegnazione (`JobProgress`) in `App.tsx`.
- Modifiche a file di test autorizzate dall'utente (2026-12-11): `boardFixture.ts` (di T4) dichiara il tipo `FixtureTile` di `makeTiles()` con id, titolo, q e r non letterali, perché il test congelato di T16 non passava `tsc`; in `test_tile_delete_transition.py` (congelato di T16) tolto un import inutilizzato e accorciato il nome del test A5 (`test_t16_a5_transizione_aperta_nella_tile_cancellata_riceve_la_proposta_dopo_la_revisione`) per `ruff`. Nessun cambiamento di comportamento.
- Verificato: `npm test` 218 passati, `eslint`, `tsc`, build e `check:api` puliti; `uv run pytest` 338 passati, `ruff check` e `mypy` puliti. `ruff format --check` segnala solo `tests/unit/test_projection_tile_move.py` (congelato di T26), già così prima di T16.
- review: correttezza OK e conformità OK, nessun BLOCCANTE o IMPORTANTE, nessun giro di fix.
- MINORI: (1) `delete_tile` e `_installation_board`/`create_tile` in `services/tiles.py` duplicano parte della logica di lock e controllo dello stato della board; (2) se il job `reassign_tiles` finisce `failed`, la board si ricarica senza avviso e le pedine restano in «Other» senza spiegazione; (3) alla cancellazione di una tile le decisioni con `ruin_tile_id` su quella tile tengono il riferimento: con D19 la tile non arriva più al frontend e quella rovina d'origine non si disegna (caso limite).
- Da verificare a mano sul sito (A5/A6/A8 del Verification Plan): editor della tile e anteprima, X e rotellina al passaggio del mouse e da tastiera, riquadro di conferma, barra «Reclassifying the pawns…» e proposte «to confirm» in «Other» dopo il job reale con i modelli veri.
- **Chiusura (2026-12-11):** sha finale 3975d55.
- Aggiunte dopo la chiusura, su richiesta dell'utente (2026-12-11), solo frontend: il riquadro di conferma della cancellazione sta sopra le tile vicine (la tile che lo mostra alza il suo livello); dopo la creazione compare l'avviso «New tile» (`setup/NewTileNotice.tsx`, stile 8 bit, chiusura con «Got it» o Esc) che spiega che le pedine già sulla board restano dove sono e che la tile nuova entra fra le candidate del classificatore da quel momento («Tile nuove» del design). Test: `board/TileDeleteLayer.test.tsx`, `setup/NewTileNotice.test.tsx`.

## T17 · Server MCP con token per board   [todo]
Tipo: fetta verticale
Fonte: G7 (bonus MCP); Technical Plan, «Rovo e MCP»; Decisioni (D7, D23); Piano, `/mcp`, `mcp-tokens`, file 14 (`McpTokens`), 19 (`mcp_token.py`), 36, DI6
Dipende da: T15
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: Un amministratore del progetto genera un token MCP, che vede una sola volta. Con quel token, un agente esterno come Claude Code chiama le stesse quattro funzioni in sola lettura dell'agente Rovo.
Accettazione:
- T17-A1 — Dato un amministratore del progetto, quando genera un token, allora lo vede una sola volta e poi l'elenco mostra solo etichetta e ultimo uso.
- T17-A2 — Dato un utente senza il permesso di amministrazione del progetto, quando prova a creare o revocare un token, allora l'operazione viene rifiutata.
- T17-A3 — Dato un token valido, quando Claude Code si collega a `/mcp`, allora vede le quattro funzioni e `check_against_spec` risponde come l'action Rovo.
- T17-A4 — Dato un token revocato o inventato, quando un agente chiama `/mcp`, allora la chiamata viene rifiutata.
Fuori scope: funzioni che scrivono (D7).
Registro: —

## T18 · Pannello Helmuth nella issue   [todo]
Tipo: fetta verticale
Fonte: CUJ 9; G7; Decisioni (D11, D13, D18); Piano, `GET /api/issue-check`, file 3 (`jira:issuePanel`), 14b, 35b, DI18
Dipende da: T15, T22
Codice esistente toccato: nessuno
Esecutore: agy
Obiettivo: Aprendo una issue del progetto della board, il pannello Helmuth dice se titolo e descrizione contraddicono una decisione della spec, con citazione, sezione e link alla pedina, oppure che la issue è coerente. Riaprire una issue non modificata non richiama i modelli.
Accettazione:
- T18-A1 — Dato la board demo, quando qualcuno crea e apre la issue «Migrate orders to MongoDB», allora il pannello mostra «Contradicts: PostgreSQL as primary database» con la sezione della spec e il link alla pedina.
- T18-A2 — Dato una issue coerente con la spec, quando viene aperta, allora il pannello dice che è coerente con la spec.
- T18-A3 — Dato una issue già controllata e non modificata, quando viene riaperta, allora il pannello mostra lo stesso esito senza chiamare i modelli; dopo una conferma che cambia le decisioni, il controllo si rifà.
- T18-A4 — Dato una issue di un altro progetto, o un sito senza board, quando viene aperta, allora il pannello invita ad aprire Helmuth nel progetto giusto, senza chiamare i modelli.
Fuori scope: —
Registro: —

## T19 · Privacy: disinstallazione, cancellazione e dati personali   [fatto]
Tipo: fetta verticale
Fonte: Non-Functional Requirements (sicurezza e privacy); Decisioni (D23); Piano, `DELETE /api/board`, `POST /forge/uninstalled`, file 3 (trigger), 35 (`lifecycle.py`, `board_admin.py`), 35c, 35d, DI28, DI44
Dipende da: T9
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: Disinstallare l'app cancella tutti i dati del sito nel backend. Un amministratore del progetto può cancellare la board in qualsiasi momento. Gli account Atlassian salvati si segnalano periodicamente all'API dei dati personali, e quelli chiusi si anonimizzano. Se l'evento di disinstallazione non arriva, si attiva la pulizia dei siti inattivi.
Accettazione:
- T19-A1 — Dato un sito con board, eventi e token, quando l'app viene disinstallata, allora il backend non contiene più nessun dato di quel sito.
- T19-A2 — Dato un amministratore del progetto, quando cancella la board, allora tutti i dati della board spariscono e Jira e Confluence restano intatti; un utente senza quel permesso, o un job in corso, fanno rifiutare l'operazione.
- T19-A3 — Dato un account chiuso tra autori e attori salvati, quando il replay esegue il reporting (al massimo ogni 7 giorni), allora quell'id è sostituito da `deleted-account` in fatti, prove, eventi e collegamenti.
- T19-A4 — Dato la pulizia dei siti inattivi accesa, quando un sito non chiama il backend da più di 30 giorni, allora i suoi dati vengono cancellati; con la pulizia spenta restano.
Fuori scope: —
Registro:
- base: 13805f0
- test congelati: 524b24c — backend/tests/integration/privacy/ (conftest.py, test_uninstall.py, test_delete_board.py, test_personal_data.py, test_purge.py): 29 rossi per la ragione giusta, 1 verde di guardia (nessun reporting se l'ultima segnalazione è recente)
- assunzioni dei test: l'id chiuso si sostituisce in tutto il payload (non solo in campi autore noti); `DELETE /api/board` senza parametri, progetto preso dalla board; 409 con job `queued` o `running` di qualsiasi tipo
- sospeso su richiesta dell'utente dopo i test (passo 4 da fare)
- passo 4 (2026-12-12): implementati `POST /forge/uninstalled` (`api/lifecycle.py`), `DELETE /api/board` (`services/board_admin.py`), `services/personal_data.py` chiamato dal download del replay con il token dell'utente, `jobs/purge_inactive.py` con attività giornaliera nel worker (spenta di default, `PURGE_INACTIVE_ENABLED=false` come da D2). 29 test su 30 verdi; il trentesimo fallisce sul proprio controllo iniziale: deviazione D21. Codice non committato in attesa della decisione su D21.
- D21 accettata: test congelati aggiornati in 8e1e53d (solo il controllo iniziale di `test_uninstall.py`); 30 su 30 verdi, suite backend e Forge verdi.
- esecutore: claude — feat a37b989
- passo 5 da fare: gli agenti gr-correctness-reviewer e gr-compliance-reviewer non erano caricati (sessione avviata fuori dal repository); riprendere dalla review in una sessione aperta nella cartella del progetto.
- scelte: `deleted-account` sostituito anche in `labeled_examples.actor`; collegamenti che diventerebbero doppi dopo l'anonimizzazione si cancellano; errori del reporting non fermano il replay (si riprova al replay successivo); pulsante «Cancella board» nella UI rimandato a T17 (file 14, `McpTokens.tsx`).
- scelta aggiunta: la pulizia dei siti inattivi usa `last_seen_at` e, se manca, `created_at`, così un sito mai visto con FIT non resta per sempre.
- passo 5 (2026-12-12): suite completa al primo giro 424/425, fallito `test_T9_A3_un_secondo_aggiorna_non_ripete_la_transizione` (T9); da solo passa 6 volte su 6, insieme ai test di privacy passa, e al secondo giro completo 425/425: instabilità del test di T9, non legata a T19. `npm test` verde (244).
- review: correttezza OK, conformità OK; nessun BLOCCANTE o IMPORTANTE, nessun commento nel codice, nessun file toccato dai revisori. Nessun giro di fix.
- MINORI (non corretti): (1) la pulizia dei siti inattivi non esclude i tenant con un job `queued` o `running`, e un job in corso fallirebbe scrivendo su righe cancellate (pulizia spenta di default, caso improbabile); (2) un account anonimizzato ha `closed_at` e non si segnala più: eventi nuovi con lo stesso id resterebbero in chiaro (Atlassian non riusa gli id); (3) `_report_personal_data` intercetta solo gli errori Atlassian: un errore del database durante l'anonimizzazione fa fallire il replay, mentre le scelte dicono che il reporting non ferma il replay.
- **Chiusura (2026-12-12):** sha finale a37b989 (codice), review senza fix. A1, A2, A3, A4 soddisfatti. Deviazione D21 accettata, design doc invariato.

## T20 · Wizard completo e Teamwork Graph sul sito di sviluppo   [fatto]
Tipo: fetta verticale
Fonte: CUJ 1; G8; Technical Plan, «Teamwork Graph nel piano»; Riferimento di dominio, «Teamwork Graph»; Decisioni (D14); Piano, `GET /api/setup/suggested-docs`, file 11 (tile e documenti), 28 (`twg.py`), 41
Dipende da: T9
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: Per un repository vero, il wizard permette di tenere, cancellare o aggiungere tile partendo dalle 7 proposte, e propone come documenti di specifica le pagine collegate dal Teamwork Graph. `seed.py` popola il sito di sviluppo con lo scenario su un repository Bitbucket vero, e il perimetro e il raggruppamento della board vengono dal Teamwork Graph (se la verifica di D14 è riuscita).
Accettazione:
- T20-A1 — Dato un repository collegato, quando l'utente arriva al passo dei documenti, allora vede le pagine collegate alle epiche dal Teamwork Graph e può aggiungere URL di pagine e percorsi del repository; se il Teamwork Graph non risponde, l'elenco è vuoto e il wizard continua.
- T20-A2 — Dato il passo delle tile, quando l'utente toglie una tile proposta o ne aggiunge una con titolo, descrizione obbligatoria, bioma, set, colore e fonti, allora la board nasce con quelle tile.
- T20-A3 — Dato il sito di sviluppo vuoto, quando si lancia `seed.py`, allora crea progetto, spazio, pagine, issue, repository e PR dello scenario con le date simulate, e un replay sulla board produce gli stessi drift della board demo.
- T20-A4 — Dato la verifica di D14 riuscita, quando il replay costruisce i collegamenti, allora gli archi issue → PR → pagine vengono dal Teamwork Graph, oltre che dagli identificativi nei testi.
Fuori scope: —
Registro:
- base: 5a5c500
- Codice esistente toccato: il campo dice «nessuno», ma il ticket cambia `jobs/replay.py` (archi del Teamwork Graph in `link_map`), `api/setup.py` e `services/setup.py` (`suggested-docs`) e `SetupWizard.tsx` (passi tile e documenti). Nessuna caratterizzazione nuova: i comportamenti da non cambiare sono già fissati da `SetupWizard.test.tsx`, `DemoSetup.test.tsx`, `test_setup_repository.py` e dai test di `tests/integration/replay`, che restano nella suite.
- test congelati: 2d11c10 — backend/tests/integration/sources/test_t20_twg.py, backend/tests/integration/test_t20_suggested_docs.py, backend/tests/unit/test_t20_seed.py, forge-app/static/board/src/setup/SetupWizardTwg.test.tsx
- Non testabili in automatico: A3 sul sito vero (creazione di progetto, spazio, pagine, issue, repository e PR, e confronto dei drift con la board demo: servono il sito, Bitbucket e le credenziali); A4 con il Teamwork Graph vero (i test sostituiscono le funzioni di `twg`); l'elenco positivo di `suggested-docs` è coperto solo dal frontend.
- esecutore: claude — commit 60aa1f6
- Scelte locali: `twg.py` chiama `POST https://api.atlassian.com/graphql/twg` con il token dell'utente (o quello di sistema se manca), lo stesso percorso usato da `requestTeamworkGraph` di `@forge/api`. Archi issue → PR e issue → commit dalle query curate `jiraWorkItemLinkedExternalPullRequests` e `jiraWorkItemDevelopmentArtifacts`; repository → PR, issue → pagine e issue → persone da query Cypher persistite, le cui chiavi stanno nelle impostazioni `TWG_REPO_PULL_REQUESTS_QUERY`, `TWG_ISSUE_PAGES_QUERY`, `TWG_ISSUE_PEOPLE_QUERY` (vuote: la funzione restituisce nessun arco). Qualunque errore del Teamwork Graph salta solo quella chiamata, con un avviso nel log: il replay e il wizard continuano. Nel wizard, dopo la verifica del repository, restano due strade: «Next» per i passi tile e documenti, oppure «Create board with the proposed tiles» (il comportamento di prima, che i test di T1 usano). Le pagine proposte partono selezionate. `seed.py` usa token API Atlassian con email (Basic) sull'URL del sito e un token API con gli scope Bitbucket; variabili `SEED_SITE_URL`, `SEED_EMAIL`, `SEED_ATLASSIAN_TOKEN`, `SEED_BITBUCKET_WORKSPACE`, `SEED_BITBUCKET_TOKEN` (più chiavi e nomi opzionali). I diff riassunti dello scenario diventano modifiche vere ai file (`requirements.txt`, `docker-compose.yml`, configurazioni, migrazioni).
- Da verificare sul sito: forma delle risposte delle query curate, scope `read:graph:pull-request:external`, `read:graph:repository:external`, `read:graph:commit:external` nel manifest (aggiornamento maggiore), registrazione delle query persistite, esecuzione di `seed.py`.
- review: correttezza e conformità, DA SISTEMARE. IMPORTANTI: query Cypher non usate e chiavi persistite non configurabili; un errore su una issue scartava tutti gli archi; scope del Teamwork Graph mancanti nel manifest; `twg.py` senza test sul modulo vero; A3 non dimostrato; `suggested-docs` lento.
- giro di fix (b154c44): scope `read:graph:pull-request:external`, `read:graph:repository:external`, `read:graph:commit:external` nel manifest; errori catturati per singola issue (al massimo 100 issue); test `tests/unit/test_t20_twg_module.py` sul modulo vero; `demo/twg_queries.py` registra le query persistite e stampa le chiavi `TWG_*_QUERY` (in `.env.example`); `suggested-docs` legge le pagine in parallelo con timeout del Teamwork Graph a 8 s; `readableSlug` per URL malformati. A3 non corretto: si prova solo sul sito.
- verifica: correttezza OK; conformità DA SISTEMARE.
- **Aperto, in attesa dell'utente:**
  1. *Attesa lunga se il Teamwork Graph va in timeout.* Dopo il fix ogni issue riprova da sola: se il Teamwork Graph non risponde affatto (timeout invece di un errore), un «Aggiorna» può aspettare fino a circa un'ora prima di continuare con i soli identificativi. Opzioni: (a) fermare le chiamate al primo timeout o dopo pochi errori di fila (correzione piccola, consigliata); (b) chiamate in parallelo con un tempo massimo totale; (c) accettare così.
  2. *A3 non provato.* Che `seed.py` crei tutto e che il replay dia gli stessi drift della board demo si vede solo lanciandolo sul sito di sviluppo con le tue credenziali. Opzioni: (a) lo lanci tu (o mi dai le variabili d'ambiente in una sessione) e poi confrontiamo i drift; (b) chiudere T20 con A3 rimandato a T21, dove c'è la prova completa; (c) togliere A3 dal ticket.
  3. *Esito di D14 non registrato.* Il Teamwork Graph vero non è mai stato interrogato: serve un deploy con gli scope nuovi (aggiornamento maggiore, il sito chiede di nuovo il consenso), la registrazione delle query con `demo/twg_queries.py` e una prova. Opzioni: (a) farlo ora insieme ad A3; (b) farlo in T21.
- MINORI: relazione nuova `issue_person` non prevista dal design; firme di `twg.py` diverse dal file 28 (ricevono la mappa delle issue) e archi chiesti solo per le issue scaricate nel replay; `build_baseline` non aggiorna `link_map` dal Teamwork Graph (lo fa il replay); rimando al README non ancora scritto in `seed.py` (T21); `observed_at` degli archi TWG sempre «adesso»; `register_persisted_queries` non segnala una risposta senza `queryKey`; troncatura a 100 issue senza avviso nel log; `readableSlug` senza test; `register_persisted_queries`, `repo_pull_requests` e `issue_people` senza test diretti.
- Decisioni dell'utente del 2026-12-12: punto 1 opzione (a), punto 2 opzione (a) (l'utente lancia `seed.py`), punto 3 da fare ora insieme ad A3. Punto 1 applicato: al primo timeout, o dopo 3 errori di fila, le chiamate per issue si fermano con `TeamworkGraphUnavailable`; avviso nel log quando le issue superano 100; due test nuovi in `tests/unit/test_t20_twg_module.py`.
- Prova sul sito (2026-12-12): `seed.py` riuscito su gr161803 (progetto LEDG, spazio LEDG, repository gr161803/ledgerly con 12 PR). Registrazione automatica delle query non possibile (401): le tre query sono salvate a mano nel Query builder di TWG Labs e le chiavi sono nei secret di Fly `helmuth-dev` (`TWG_*_QUERY`). Esito di D14: le relazioni esistono; issue → pagina passa per `jira_work_item_links_jira_work_item_remote_link` (non c'è una relazione diretta verso `ConfluencePage`), il filtro funziona su `issue.ari`, non su `key` né su `url`; gli URL delle PR nel grafo usano gli identificativi interni di Bitbucket, riconosciuti dal backend con l'uuid del repository. Il wizard propone le pagine delle issue recenti quando il progetto non ha epiche (scelta locale: il design dice «epiche»). Aggiunti fuori ticket: pulsante «Delete board» (b626900) e ripetizione delle chiamate dopo il risveglio del backend su Fly (0ae16b0).
- Da fare per chiudere: la prova del 2026-12-12 è stata fatta sul demo site (progetto HD3), non su gr161803/LEDG, quindi senza pagine proposte e con il solo README (4 decisioni). Rifare su gr161803: cancellare la board KAN, creare la board da LEDG col repository gr161803/ledgerly e la pagina «Ledgerly — Technical Specification», confermare la baseline, «Aggiorna»; poi controllare in `link_map` gli archi con `source = 'twg'` e confrontare i drift con la board demo (A3).
- Prova su gr161803/LEDG (2026-12-18): board creata da LEDG con gr161803/ledgerly, tile tolte e aggiunte (A2 ✅), baseline di 34 decisioni. A1 ❌: nessuna pagina proposta (LEDG non ha epiche; LEDG-4, -18, -21, -33 hanno link remoti a pagine Confluence, ma il Teamwork Graph non ha restituito righe utili). A4 ❌: in `link_map` 38 archi, tutti `payload`, nessuno `twg`; nel replay due `TeamworkGraphUnavailable` e un `ConnectTimeout`, senza motivo nel log. A3 ❌: replay senza transizioni (la board demo HD2 ne ha 15), perché il tempo zero era la data vera della spec (12/12, creata da `seed.py`) e tutti gli eventi, con date simulate tra ottobre e il 9 dicembre, venivano scartati: `build_baseline` leggeva `helmuth.demo_date` solo sulle board demo.
- Correzioni (2026-12-18, decise dall'utente): `build_baseline` legge `helmuth.demo_date` su ogni pagina di spec che ce l'ha, non solo sulle board demo (se la proprietà non si legge resta la data vera); due test nuovi in `tests/integration/baseline/test_extract.py`. Log del Teamwork Graph con il motivo dell'errore (codice HTTP e testo), gli errori di una risposta parziale e le query persistite che non restituiscono righe. Aggiunta fuori ticket, chiesta dall'utente: guida «How to fill this step» in ogni passo del wizard (`setup/WizardGuide.tsx`), aperta nel passo del repository con i passi per creare il token di accesso del repository e il link alla pagina dei token.
- Bug corretto (2026-12-18): «Delete board» rispondeva 403 a un amministratore di Jira che non ha `ADMINISTER_PROJECTS` nello schema dei permessi del progetto (caso di gr161803/LEDG). Se manca `ADMINISTER_PROJECTS` si controlla anche `ADMINISTER`; test nuovo in `tests/integration/privacy/test_delete_board.py`.
- Seconda prova su gr161803/LEDG (2026-12-18): la spec prende la data simulata (16/10), ma il tempo zero resta 12/12 perché `README.md` prendeva la data dell'ultimo commit del repository (data vera). A3 ancora senza transizioni. Nei log del Teamwork Graph: le query curate chiedevano il campo `id` sul nodo, che non esiste (il nodo è direttamente l'unione `ExternalPullRequest`/`ExternalCommit`), e `first` = 50 oltre il massimo di 25, per cui anche le query persistite tornavano senza righe.
- Correzioni: un file del repository prende la data dell'ultimo commit che lo ha cambiato (`filehistory` di Bitbucket), con la riga `demo_date` del messaggio se c'è, e la data del commit di testa se la chiamata fallisce; query curate senza `id` e `data`, `PAGE_SIZE` a 25. Test nuovi in `test_extract.py` e `test_t20_twg_module.py`; suite backend 507 verde. Le query persistite restituiscono al massimo 25 righe per chiamata (nessuna paginazione con `after`): basta per lo scenario, da rivedere per progetti grandi.
- Terza prova su gr161803/LEDG (2026-12-18): A1 ✅, il wizard propone le 4 pagine collegate dalle issue (Architecture sync, ADR-007, Release retrospective, Observability review). A4: in `link_map` 12 archi `twg` repo → PR e 25 issue → persona; gli archi issue → PR e issue → pagina trovati dal Teamwork Graph coincidono con quelli degli identificativi e restano nella riga `payload` (una riga per arco). A3 ancora senza transizioni: le 4 pagine proposte erano rimaste selezionate come spec (40 decisioni) e hanno la data vera del 12/12, che torna a essere il tempo zero. Per la prova di A3 vanno deselezionate. Bug corretto: «Open» delle pagine proposte non apriva nulla nell'iframe di Forge; ora usa `SourceLink` (`router.open`), test in `setup/DocumentStepOpen.test.tsx`.
- Bug trovato, non corretto: nel wizard la ricerca delle fonti della tile risponde 404 (`/api/sources/search` cerca la board, che non esiste ancora); le fonti si aggiungono a mano.
- Bug corretto dopo la chiusura (2026-12-18, deciso dall'utente prima di T21): nuovo `POST /api/setup/sources/search` che cerca senza board, con il progetto del wizard (controllato con `BROWSE_PROJECTS` sul token dell'utente) e il repository e il token appena verificati, mandati nel corpo e non salvati; nel wizard l'editor della tile usa questa ricerca (prop `search` di `TileEditor`). Test in `tests/integration/baseline/test_setup_sources_search.py` e `setup/WizardSearch.test.tsx`.
- Quarta prova su gr161803/LEDG (2026-12-18), con la sola spec: tempo zero 16/10, 36 decisioni, 13 transizioni contro le 15 della board demo HD2. Le 12 deviazioni dello scenario coincidono (stesso esito e stesso ordine); differenze dovute all'estrazione: su LEDG una decisione nuova sul 429 con Retry-After, su HD2 due frasi generiche sul perimetro sostituite e una decisione nuova sul trigger della tabella di audit.
- **Chiusura (2026-12-18), decisione dell'utente:** A1, A2, A4 soddisfatti; A3 soddisfatto sui drift dello scenario (le differenze vengono dalla variabilità dell'estrazione, non dallo scenario). Restano aperti, non bloccanti: la ricerca delle fonti nel wizard risponde 404 (sopra, poi corretto); le query persistite del Teamwork Graph si fermano a 25 righe per chiamata, senza paginazione.

## T21 · Produzione, installazione dei giudici e prova completa   [fatto]
Tipo: fetta verticale
Fonte: G1; CUJ 7; Non-Functional Requirements (disponibilità, rilascio); Decisioni (D10, D18, D26); Appendice: strategia per Codegeist; Piano, file 1, fase 11, `GET /health/budget`, DI19, DI25; Verification Plan (E2E manuale)
Dipende da: T6, T12, T13, T14, T15, T20, T28, T29
Codice esistente toccato: nessuno
Esecutore: claude
Obiettivo: Backend e app sono in produzione, con un link di installazione che funziona su un sito pulito, un README con tutti i passi e un servizio esterno che manda una mail all'autore se il backend cade o la spesa del giorno supera metà del tetto. La prova completa del Verification Plan passa partendo dal link.
Accettazione:
- T21-A1 — Dato un sito Atlassian pulito, quando un giudice segue il README dal link di installazione e preme «Carica progetto demo», allora entro 15 minuti ha la board popolata e, dopo aver confermato la baseline, vede i drift, senza toccare il backend né creare credenziali.
- T21-A2 — Dato il backend di produzione fermo, oppure la spesa globale del giorno sopra metà del tetto, quando il servizio di uptime fa il controllo successivo, allora l'autore riceve una mail.
- T21-A3 — Dato la prova completa del Verification Plan (CUJ 1–8, issue nuova più «Aggiorna», repository vero, disinstallazione), quando si esegue sul sito pulito, allora ogni passo riesce. La chiamata MCP (T17) e la CUJ 9 (T18) sono fuori dalla prova finché T17 e T18 restano esclusi (D27).
Fuori scope: video (attività manuale, vedi Domande aperte); server MCP (T17) e pannello della issue (T18), esclusi (D27).
Registro:
- Nota del 2026-12-10 (decisione dell'utente su T15): il README deve dire che in Rovo compaiono due agenti «Helmuth», uno per l'installazione Jira e uno per quella Confluence, e che vanno bene tutti e due. Rovo non c'è sui siti di sviluppo gratuiti: le prove Rovo si fanno su un demo site Forge (`forge site provision`, `forge install --demo-site`).
- base: a34e373
- test congelati: e17d0e9 — backend/tests/unit/test_t21_produzione.py (16 rossi per README mancante e baseUrl fisso su helmuth-dev, 4 verdi di guardia sulla configurazione esistente)
- Non testabili in automatico: installazione dal link su un sito pulito, board entro 15 minuti e drift (A1); mail effettiva di UptimeRobot (A2); prova completa del Verification Plan (A3); deploy effettivi e blocco dei deploy dal 22 dicembre.
- scelta: il backend del manifest è la variabile `${...}` dichiarata in `environment.variables` con default `https://helmuth-dev.fly.dev`; il deploy di produzione la imposta a `https://helmuth-prod.fly.dev` (manifest variables della Forge CLI, verificate nella documentazione).
- produzione (2026-12-18, approvata dall'utente): branch Neon `helmuth-prod` (dal branch `production`, che è quello di sviluppo) con database vuoto `helmuth_prod`; il piano gratuito non permette di cambiare il tempo di sospensione di Neon. App Fly `helmuth-prod` con i segreti di `helmuth-dev` tranne `DATABASE_URL` e una `TOKEN_ENCRYPTION_KEY` nuova; deploy con migrazioni, ridotta a una macchina (Fly ne crea due di default); `/health` e `/health/budget` rispondono `ok`. Forge: `npm run deploy:production` riuscito al secondo tentativo (il primo si è interrotto per un errore di rete), versione 2.0.0 nell'ambiente production.
- link di installazione generato dall'utente nella developer console (Jira e Confluence) e messo nel README.
- esecutore: claude — feat 6dc1220; suite backend 534, frontend 294 verdi; test congelati invariati.
- review: correttezza DA SISTEMARE, conformità OK. IMPORTANTE (correttezza): il default della variabile è il backend di sviluppo, quindi un `forge deploy -e production` lanciato a mano, o uno `npm run deploy` con `HELMUTH_BACKEND_URL` rimasta esportata nella shell, punterebbe all'ambiente sbagliato.
- giro di fix: anche lo script `deploy` fissa `HELMUTH_BACKEND_URL=https://helmuth-dev.fly.dev`; il README avverte di fare sempre il deploy con i due script.
- verifica: correttezza OK (rilievo chiuso), conformità OK; nessun rilievo nuovo. Resta noto, accettato dai revisori: un `forge deploy -e production` lanciato a mano ricade ancora sul backend di sviluppo, e il README lo dice.
- **Aperto, in attesa dell'utente (prove manuali):**
  1. *A2:* creare il monitor UptimeRobot (Keyword su `https://helmuth-prod.fly.dev/health/budget`, keyword `"status":"ok"`, avviso se manca, ogni 120 minuti, mail dell'autore) e verificare che la mail arrivi con il backend fermo.
  2. *A1 e A3:* su un sito Atlassian pulito, installazione dal link del README, «Load demo project» entro 15 minuti, baseline e drift, issue nuova più «Refresh», repository vero, disinstallazione con i dati del sito cancellati in `helmuth-prod`.
  3. Dopo la prova: blocco dei deploy di produzione dal 22 dicembre (D26).
- Prova su sito pulito (2026-12-18, voceaddon.atlassian.net, account fuori dall'organizzazione dell'autore): la prima installazione falliva perché la distribuzione era «Sharing within organization»; con «Sharing» riuscita su Jira e Confluence. «Load demo project» alle 19:41, demo caricata alle 19:44, baseline di 34 decisioni alle 19:45, primo replay finito alle 19:50 (9 minuti in tutto) con 12 transizioni; costo 0,11 USD. Issue nuova HT-36 «Migrate invoices to MongoDB» più «Refresh»: proposta Confirmed → Under discussion su «PostgreSQL 16 is the primary datastore». CUJ 3, 4, 5, 8 riuscite (CUJ 6 secondo la disponibilità di Rovo sul sito). Disinstallazione: due `POST /forge/uninstalled` → 204, nessun dato del sito in `helmuth-prod` (resta solo il contatore anonimo `spend_global`).
- Repository vero non provato sul sito pulito, per scelta dell'utente: coperto dalle quattro prove di T20 su gr161803 con lo stesso codice.
- UptimeRobot: monitor a parola chiave su `/health/budget` ogni 120 minuti, mail di avviso arrivata nella prova dell'utente.
- Fuori ticket, chiesto dall'utente: icona dell'app (`forge-app/assets/helmuth-icon.png`), repository GitHub reso pubblico dopo il controllo dei segreti su tutta la history (nessun segreto), `feat/helmuth` portato su `main`.
- **Chiusura (2026-12-18):** sha finale 3a8ef13 (codice), review con un giro di fix. A1, A2 soddisfatti; A3 soddisfatto senza la prova del repository vero sul sito pulito (decisione dell'utente). Nessun rilievo MINORE aperto.


## T22 · Board con l'aspetto del prototipo   [fatto]
Tipo: fetta verticale
Fonte: Board e UX (Forma, Posizioni, Colore, tabella degli stati, Timeline, Pannello laterale, Stile, Pannello della pedina); prototipo `docs/designs/helmuth-prototipo.html` (riferimento visivo, testi da tradurre in inglese); Decisioni (D9, D19, D20)
Dipende da: T14
Codice esistente toccato: `forge-app/static/board/src/App.tsx`, `board/` (HexBoard, Tile, Pawn, Bench, EmptySlot), `panel/` (PawnPanel, RealignPreview), `timeline/`, `pending/PendingBanner.tsx`, `review/BaselineReview.tsx`, `setup/SetupWizard.tsx`, `index.html`
Esecutore: claude
Obiettivo: La board ha l'aspetto del prototipo, con i testi in inglese: fondo avorio, linee antracite da 1 px, accento terracotta solo per il drift, Inter per l'interfaccia e JetBrains Mono per date e contatori, intestazione con la spec e la data, legenda degli stati con i conteggi, esagoni con titolo e contatore drift/totale, panchina «Other», timeline con barre per giorno e play, pannello della pedina con bordo a pixel nel colore del bioma, sezioni «In the spec», «Today in the work», «History» e «Realign» con l'azione suggerita in evidenza. Le pedine si spostano tra le tile anche trascinandole. Il comportamento attuale non cambia.
Accettazione:
- T22-A1 — Dato una board attiva, quando l'utente la apre, allora in alto vede il titolo della spec, la data mostrata dalla timeline e la legenda degli stati (Confirmed, Under discussion, Superseded, Abandoned, New) con il numero di decisioni per stato e il totale di quelle in drift.
- T22-A2 — Dato una tile con decisioni, quando la board viene mostrata, allora la tile porta il suo titolo e il contatore «drift/totale» delle sue decisioni.
- T22-A3 — Dato una pedina, quando l'utente la trascina su un'altra tile e la rilascia, allora l'app chiama lo stesso spostamento del menu «Move…» e la pedina passa nel primo slot libero di quella tile; rilasciata fuori da una tile, non succede nulla.
- T22-A4 — Dato il pannello di una pedina, quando si apre, allora mostra le sezioni «In the spec», «Today in the work», «History» e, per le transizioni definitive, «Realign» con l'azione suggerita marcata «suggested».
- T22-A5 — Dato la board, quando viene caricata nel browser, allora i caratteri Inter e JetBrains Mono vengono dal pacchetto dell'app e nessuna richiesta va a domini esterni (la Custom UI di Forge li blocca).
- T22-A6 — Dato la board accanto al prototipo, quando l'utente li confronta (verifica manuale sul sito con screenshot), allora palette, caratteri, disposizione di intestazione, nido d'ape, panchina, timeline e pannello corrispondono, con i testi in inglese.
Fuori scope: creazione e cancellazione delle tile e scheda della tile (T16); tema scuro (il design lo rimanda); strato meteo e biomi animati oltre a quanto già c'è; pannello della issue (T18).
Registro:
- base: 384e9ab
- Antigravity non serve: T22 e T23 hanno `Esecutore: claude`.
- D18 (titolo della spec in `GET /api/board`) accettata dall'utente prima dei test: il ticket tocca anche `backend/helmuth/api/board.py`, `services/board_read.py`, `jobs/load_demo.py`, `openapi.json` e `src/api/schema.ts`.
- Scelta locale: Inter e JetBrains Mono sono i file woff2 (variabili, sottoinsieme latino, OFL) già incorporati nel prototipo, copiati in `src/fonts/` con le loro licenze; nessuna dipendenza npm nuova.
- caratterizzazione: c53e0a6 — forge-app/static/board/src/board/BoardCharacterization.test.tsx (clic sulle barre della timeline, Enter sulla pedina, Close del pannello, attributi tile/slot)
- test congelati: ad162a6 — forge-app/static/board/src/board/BoardPrototype.test.tsx, forge-app/static/board/src/fonts.test.ts, backend/tests/integration/demo/test_board_spec_title.py
- Non testabile in automatico: A6 (confronto visivo sul sito con screenshot) e il bordo a pixel del pannello; A3 «primo slot libero» lo decide il backend, il test controlla la chiamata.
- esecutore: claude — commit 6796f50
- Scelte locali: esagoni con il lato in alto come nel prototipo (stesse coordinate `q`, `r`); l'etichetta dello stato `challenged` diventa «Under discussion» anche nel pannello; «suggested» sta accanto al pulsante, così il nome del pulsante resta «Accept» / «Open ticket»; `css: true` in `vite.config.ts` perché i test leggano i CSS; il wizard e la revisione della baseline prendono lo stile dalle classi che avevano già.
- Verificato: frontend 106 test verdi, `tsc`, `eslint`, `check:api`, build (caratteri in `dist/assets`, nessun URL esterno); backend 300 verdi, `ruff`, `mypy`. Anteprima con dati di prova in Chrome headless: testata, legenda, nido d'ape, panchina, timeline e pannello come nel prototipo.
- review: correttezza OK, conformità OK; nessun BLOCCANTE o IMPORTANTE, nessun giro di fix. Nessun file toccato dai revisori.
- MINORI: (1) con `spec_title` nullo la testata mostra «Specification»; (2) con più pagine Confluence nella spec, `spec_title` prende la prima per `created_at, id`, ma le righe nascono nella stessa transazione, quindi la scelta tra più pagine non segue l'ordine indicato dall'utente; (3) riga vuota doppia in `styles.css`; (4) da controllare in A6: terracotta anche sull'etichetta «Today in the work» e sulle barre passate della timeline, come nel prototipo.
- Da fare a mano: A6, confronto con il prototipo sul sito con screenshot.
- **Chiusura (2026-12-11):** sha finale 6796f50. A1–A5 coperti dai test; A6 manuale.


## T23 · Barre di caricamento 8 bit che dicono cosa succede   [fatto]
Tipo: fetta verticale
Fonte: Board e UX (Stile); richiesta dell'utente del 2026-12-11 (l'apertura della board passa da almeno due attese senza spiegazione); Decisioni (D10: in sviluppo il backend si spegne quando non serve, deviazione D1)
Dipende da: T22
Codice esistente toccato: `forge-app/static/board/src/App.tsx`, `jobs/JobProgress.tsx`, `panel/PawnPanel.tsx`, `board/sprites/` (pedine), `index.html`
Esecutore: claude
Obiettivo: Ogni attesa della board mostra una barra a blocchi in stile 8 bit, con il carattere pixel Press Start 2P (OFL, nel pacchetto dell'app), la palette della board e una pedina sprite che avanza sopra la barra. La barra dice quale fase è in corso. La percentuale compare solo dove il backend la fornisce (job); nelle attese di una sola richiesta la barra avanza per fasi, senza numeri inventati. Un solo componente serve tutte le attese.
Accettazione:
- T23-A1 — Dato la board che si apre, quando il bundle React non è ancora partito, allora il frame mostra già una barra 8 bit fatta solo di HTML e CSS in `index.html`, che sparisce quando l'app si monta.
- T23-A2 — Dato l'apertura della board, quando l'app carica, allora la barra mostra in ordine le fasi «Connecting to Jira» (1/3), «Reaching the backend» (2/3) e «Reading the board» (3/3), con l'etichetta della fase corrente, e non mostra una percentuale.
- T23-A3 — Dato la fase «Reaching the backend», quando dura più di 2 secondi, allora l'etichetta diventa «Still waking the backend…»; se la risposta arriva prima, l'etichetta non cambia.
- T23-A4 — Dato un job in corso (caricamento del progetto demo, estrazione), quando la board ne legge lo stato, allora la barra riempie un numero di blocchi proporzionale a `progress` e mostra la percentuale; senza `progress` la barra è in attesa senza numero.
- T23-A5 — Dato una barra in corso, quando avanza, allora i blocchi si riempiono uno alla volta (nessun riempimento continuo) e una pedina sprite sta sopra l'ultimo blocco pieno; con `prefers-reduced-motion` la pedina e i blocchi si spostano senza animazione.
- T23-A6 — Dato la barra, quando è visibile, allora ha `role="progressbar"`, l'etichetta della fase come nome accessibile e, solo per i job, `aria-valuenow`.
- T23-A7 — Dato la board caricata nel browser, quando la barra è visibile, allora il carattere Press Start 2P viene dal pacchetto dell'app con la sua licenza OFL e nessuna richiesta va a domini esterni.
- T23-A8 — Dato il sito di sviluppo con la macchina Fly spenta, quando l'utente apre la board (verifica manuale con screenshot), allora vede la barra in `index.html`, le tre fasi con «Still waking the backend…» e poi la board.
Fuori scope: suoni; schermate di caricamento a tutta pagina o mini giochi; misurare l'avanzamento reale di una singola richiesta; cambiare i tempi del backend o tenere accesa la macchina di sviluppo.
Registro:
- base: b6f2ef7
- caratterizzazione: c4555a4 — forge-app/static/board/src/jobs/JobProgressCharacterization.test.tsx (fine job, job fallito, errore di rete, etichetta, errore di caricamento della board)
- test congelati: fffa3e2 — forge-app/static/board/src/loading/PageLoading.test.tsx, JobBar.test.tsx, PanelLoading.test.tsx, InitialBar.test.tsx, loadingHelpers.ts. Prima del congelamento ho fatto correggere all'agente un test di A2 che si aspettava la fase 3 con la board di prova già arrivata.
- Interfaccia fissata per i test: fase 2 = attesa di `GET /health`, fase 3 = attesa di `GET /api/board`; 12 blocchi (4 per fase; per i job `Math.round(progress·12/100)`); `data-testid` `progress-block` e `progress-pawn`, `data-motion` per il movimento ridotto.
- Non testabile in automatico: A8 (sito con la macchina Fly spenta, screenshot); il riempimento «un blocco alla volta» è un'animazione CSS sfalsata, i test controllano solo blocchi interi e senza transizioni; A7 «nessuna richiesta esterna» è controllato leggendo CSS e `index.html`.
- esecutore: claude — commit bd8753e
- Scelte locali: la richiesta della board parte subito e `/health` le va in parallelo (i test di T1 e della timeline vogliono la board come prima chiamata); la fase 2 dura finché `/health` risponde, un errore di `/health` non ferma il caricamento; fasi e `/health` solo alla prima apertura, i ricaricamenti dopo un job leggono solo la board. Press Start 2P preso dal pacchetto npm pubblico `@fontsource/press-start-2p` (file e licenza copiati in `src/fonts/`, nessuna dipendenza nuova). Anche «Preparing the ticket…» usa la barra.
- Verificato: frontend 137 test verdi, `tsc`, `eslint`, build (Press Start 2P riscritto verso `dist/assets` anche nella barra di `index.html`, nessun URL esterno); backend non toccato. Anteprima in Chrome headless con backend che non risponde: «Reaching the backend» 2/3, poi «Still waking the backend…» con 8 blocchi e la pedina sopra l'ultimo.
- review: correttezza OK, conformità OK; nessun BLOCCANTE o IMPORTANTE, nessun giro di fix. Nessun file toccato dai revisori.
- MINORI: (1) se `/health` resta appeso, un errore della board compare solo quando `/health` finisce; (2) `ariaValue` calcolato anche senza percentuale (nessun effetto); (3) cornice della barra da 2 px invece delle linee da 1 px del design (scelta 8 bit, da confermare in A8); (4) nell'attesa senza numero la pedina saltella sopra il blocco 0 vuoto; (5) al primo render la fase 1 riempie i 4 blocchi insieme e la pedina arriva un po' prima dell'ultimo blocco; (6) classe `page-loading` senza regole CSS; (7) `prefers-reduced-motion` letto solo al montaggio.
- Da fare a mano: A8, sul sito di sviluppo con la macchina Fly spenta.
- **Chiusura (2026-12-11):** sha finale bd8753e. A1–A7 coperti dai test (la parte visiva di A5 a occhio); A8 manuale.

## T24 · Board componibile: piano senza bordi e tile che crescono   [fatto]
Tipo: fetta verticale
Fonte: Decisioni (D27, D19, D9); Riferimento di dominio, «Board e UX» (Forma, Posizioni, Colore, Timeline, Pannello laterale, Stile); Pipeline A, passo 6 (Layout); Piano, file 9 e 10; design `docs/designs/Board personalizzabile a tile-html.zip`
Dipende da: T22
Codice esistente toccato: `forge-app/static/board/src/App.tsx`, `board/` (HexBoard, Tile, Pawn, Bench, EmptySlot, sprites), `timeline/Timeline.tsx`, `styles.css`
Esecutore: agy
Obiettivo: La board prende l'aspetto del nuovo design, con i testi in inglese. Gli esagoni hanno il lato in alto, su un piano senza bordi che si sposta trascinando lo sfondo, con «−», «+» e «Fit». Ogni esagono tiene al massimo 5 pedine: una tile con più decisioni si allarga di un esagono e, se serve, spinge le vicine verso l'esterno. In più: etichetta con titolo e «drift/totale», pedine sprite 5×5, strato meteo, legenda con le pedine dei cinque stati, «da confermare» nel conteggio in testata, guida «Your board» a destra quando nulla è selezionato. Il comportamento attuale non cambia.
Accettazione:
- T24-A1 — Dato una tile con N decisioni, quando la board si apre, allora la tile occupa un esagono ogni 5 slot (almeno uno), nessun esagono mostra più di 5 pedine e nessuna pedina si sovrappone a un'altra.
- T24-A2 — Dato una tile che deve crescere senza esagoni liberi accanto, quando la board si apre, allora le tile vicine si spostano verso l'esterno, nessuna tile si sovrappone a un'altra, e i punti d'origine salvati nel backend non cambiano.
- T24-A3 — Dato la board, quando l'utente trascina lo sfondo o preme «−», «+» o «Fit», allora la vista si sposta o cambia scala; «Fit» mostra tutte le tile; trascinare una pedina sposta la pedina, non la vista.
- T24-A4 — Dato una board attiva senza pedina selezionata, quando viene mostrata, allora ogni tile ha l'etichetta con titolo e «drift/totale», la testata dice quante decisioni ci sono, quante in drift e quante da confermare, la legenda mostra le pedine dei cinque stati e il meteo, e a destra c'è la guida «Your board» con le modifiche alla board di oggi.
- T24-A5 — Dato la board accanto al design (verifica manuale sul sito con screenshot), quando l'utente li confronta, allora palette, biomi, pedine, meteo, etichette, comandi di zoom, panchina «Other», timeline e guida corrispondono, con i testi in inglese.
Fuori scope: creazione e cancellazione delle tile (T16); spostamento delle tile (T26); nuovo pannello della pedina (T25); riquadro «Prova la crescita» del design (solo dimostrativo); tema scuro.
Registro:
- base: 4b500d5
- Antigravity disponibile: prova del 2026-12-11 con esito BLOCCATO «prova», working tree invariato.
- caratterizzazione: 2968907 — forge-app/static/board/src/board/ComposableCharacterization.test.tsx
- test congelati: ce12a22 — forge-app/static/board/src/board/layout.test.ts, forge-app/static/board/src/board/BoardComposable.test.tsx
- agy: tentativo 1 avviato

## T25 · Pannello della pedina del nuovo design   [fatto]
Tipo: fetta verticale
Fonte: Decisioni (D27, D19); Riferimento di dominio, «Board e UX» (Pannello della pedina) e «Primo contatto»; CUJ 3; Piano, fatto `first_contact`, `GET /api/decisions/{id}/history`; design `docs/designs/Pannello della pedina-html.zip`
Dipende da: T22
Codice esistente toccato: `forge-app/static/board/src/panel/` (PawnPanel, RealignPreview), `backend/helmuth/api/decisions.py`, `backend/helmuth/pipeline/first_contact.py`, `backend/helmuth/services/drift.py`
Esecutore: claude
Obiettivo: Il pannello della pedina prende l'aspetto del nuovo design, con i testi in inglese. Contiene: testata nel colore del bioma, «In the spec», «Today in the work», la cronologia «How it changed, with sources», la domanda sulla riclassificazione provvisoria, «Move to another tile», le azioni di riallineamento e la sezione «First contact» con il percorso decisione → issue → PR o commit. Per mostrare il primo contatto la storia della decisione porta anche il tipo, il titolo e la issue della prima PR o del primo commit.
Accettazione:
- T25-A1 — Dato una pedina, quando l'utente apre il pannello, allora la testata mostra la tile (con «tile d'origine → tile» se ha cambiato tile), bioma e set, stato ed eventuale «To confirm», e sotto ci sono «In the spec», «Today in the work» e «How it changed, with sources» con le fonti di ogni passo.
- T25-A2 — Dato una pedina riclassificata in automatico in una tile, quando l'utente apre il pannello, allora vede «Moved automatically to <tile>. Is that right?»: «Confirm» conferma la transizione e toglie il segno «da confermare»; scegliendo un'altra tile la transizione si corregge con quella tile.
- T25-A3 — Dato una decisione con primo contatto, quando si apre il pannello, allora «First contact» mostra la data, i giorni dopo la spec (o «born in the work»), se è la prima PR o il primo commit, riferimento e titolo, e il percorso decisione → issue → PR o commit con la provenienza di ogni anello; senza primo contatto la sezione non compare.
- T25-A4 — Dato il pannello aperto sulla board di oggi, quando l'utente sceglie una tile in «Move to another tile» e preme «Move», allora la pedina si sposta come con il trascinamento; sulla timeline al passato lo spostamento non è disponibile.
- T25-A5 — Dato il pannello accanto al design (verifica manuale sul sito con screenshot), quando l'utente li confronta, allora aspetto e sezioni corrispondono, con i testi in inglese.
Fuori scope: «Correggi il collegamento» del primo contatto (rinviato, D27); «Update the spec» (T13).
Registro:
- base: f34b164
- caratterizzazione: nessun test nuovo; i comportamenti che T25 non cambia sono già fissati dai test congelati di T4, T8, T10, T12, T14, T22 (pannello) e da `tests/integration/newdecisions` (storia e primo contatto).
- test congelati: 8e53410 — forge-app/static/board/src/panel/NewPanel.test.tsx, backend/tests/integration/newdecisions/test_first_contact_detail.py (spostati dall'agente in un file nuovo, così `test_new_decisions.py` di T10 resta intatto)
- Interfaccia fissata con i test: `GET /api/decisions/{id}/history` porta `first_contact` (data, giorni dopo la spec, nata nel lavoro, tipo, riferimento, titolo, url, issue, provenienza del collegamento), calcolato in lettura; il fatto salvato non cambia.
- Scelte locali imposte dai test congelati: l'intestazione resta «History» con sotto «How it changed, with sources» (test di T22); «Move to another tile» sposta appena si sceglie la tile, senza pulsante «Move» separato (test di T4); un solo elemento «First contact: <data>» (test di T10). La sezione «First contact» sta in fondo al pannello, come nel design.
- esecutore: claude — commit 648cc41
- Verificato: frontend 188 verdi, `tsc`, `eslint`, build, `check:api`; backend 305 verdi, `ruff`, `mypy`. Anteprima in Chrome headless: testata nel colore del bioma con «Architecture → Data model» e «Sea · Boats», sezioni, cronologia con fonti e primo contatto con il percorso a tre passi.
- review: correttezza OK (1 MINORE); conformità 1 IMPORTANTE (giorni negativi mostrati come «-3 days after the spec») e 2 MINORI.
- fix in 51daf69: il backend dà il numero vero, anche negativo; il pannello scrive «N days before the spec» («1 day before the spec») quando il codice è arrivato prima della spec. Verifica del fix: correttezza OK, conformità OK.
- MINORI: (1) blocchi del pannello non reindentati dopo i nuovi contenitori e una riga vuota doppia; (2) senza `issue_link` la provenienza ricade su «classifier» (oggi non succede); (3) nessun test sui giorni negativi.
- Da fare a mano: A5, confronto con il design sul sito con screenshot.
- **Chiusura (2026-12-11):** sha finale 51daf69. A1–A4 coperti dai test; A5 manuale.

## T26 · Spostare le tile in modalità modifica   [fatto]
Tipo: fetta verticale
Fonte: Decisioni (D27); CUJ 8; Riferimento di dominio, «Board e UX» (Forma); Piano, fatto `tile_moved`, `POST /api/tiles/{id}/move`, errore `validation_error`, file 9
Dipende da: T24
Codice esistente toccato: `backend/helmuth/domain/` (fatti, proiezione), `backend/helmuth/eventstore.py`, `backend/helmuth/api/`, `forge-app/static/board/src/board/`
Esecutore: claude
Obiettivo: Sulla board di oggi l'utente tiene premuta una tile per entrare in modalità modifica e la trascina su uno spazio libero, oppure su un'altra tile per scambiarle. Lo spostamento si salva come fatto `tile_moved` e la timeline lo rigioca. Le pedine restano nella loro tile.
Accettazione:
- T26-A1 — Dato la board di oggi, quando l'utente tiene premuta una tile, allora entra in modalità modifica: le tile oscillano e in alto una barra spiega cosa fare, con «Done» per uscire.
- T26-A2 — Dato la modalità modifica, quando l'utente trascina una tile su uno spazio libero, allora la tile si sposta lì con tutte le sue pedine e, ricaricando la pagina, è ancora lì.
- T26-A3 — Dato la modalità modifica, quando l'utente trascina una tile su un'altra tile, allora le due si scambiano di posto, e la timeline mostra lo scambio come un solo passo.
- T26-A4 — Dato la timeline su un passo passato, quando l'utente tiene premuta una tile, allora non entra in modalità modifica, e le tile stanno dove erano a quel passo.
- T26-A5 — Dato una richiesta di spostamento verso un punto fuori dal piano, o per una tile cancellata o inesistente, quando arriva al backend, allora viene rifiutata con un messaggio chiaro e non scrive nulla.
Fuori scope: creazione e cancellazione delle tile (T16); spostare più tile insieme.
Registro:
- base: e4216c5
- caratterizzazione: nessun test nuovo; proiezione delle tile, salvataggio, `GET /api/board` e trascinamento delle pedine sono già fissati dai test congelati (T1, T4, T14, T22, T24).
- test congelati: 7dcec0f — backend/tests/integration/baseline/test_tile_move.py, backend/tests/unit/test_projection_tile_move.py, forge-app/static/board/src/board/TileMove.test.tsx
- esecutore: claude. Backend: fatto `TileMoved`/`TileMove` in `domain/models.py`, proiezione in `domain/projection.py`, parcheggio delle tile in `eventstore._save_tiles` per lo scambio (l'indice unico sulla posizione non si può differire), `services/tiles.move_tile`, router `api/tiles.py` registrato in `main.py`, `GRID_RADIUS` da 2 a 12 (piano di D27; messaggio di setup «tile outside the board»), `openapi.json` e `schema.ts` rigenerati. Frontend: `moveTile` in `api/client.ts`, `handleMoveTile` in `App.tsx`; in `HexBoard.tsx` pressione lunga 550 ms con tolleranza 8 px, modalità modifica, trascinamento, bersaglio al rilascio e barra `edit-mode-bar` con «Done»; in `Tile.tsx` props `editing`, `dragOffset`, `onTilePointerDown`, attributi `data-editing`/`data-dragging`, traslazione con la proprietà CSS `translate` e `pointer-events: none` sulla tile trascinata; oscillazione `hm-tile-wobble` in `styles.css`, spenta con `prefers-reduced-motion`.
- Scelta locale: `stateAt` (`state/projection.ts`) all'ultimo passo restituisce la board di oggi (`tiles` e `decisions` della risposta) invece di rigiocare i passi. È il contratto di T14-A4 («l'ultimo passo coincide con la board di oggi»); i test congelati di T26 hanno un passo di baseline senza decisioni e si aspettano le pedine della board di oggi.
- Verificato: `npm test` 204 passati, `eslint`, `tsc` e build puliti; `uv run pytest` 321 passati, `ruff` e `mypy` puliti; test congelati invariati rispetto a 7dcec0f.
- review: correttezza OK e conformità OK, nessun BLOCCANTE o IMPORTANTE, nessun giro di fix.
- MINORI: (1) `handlePanUp` è collegato anche a `pointercancel`, quindi un annullamento del puntatore durante il trascinamento può salvare lo spostamento; (2) all'inizio del trascinamento di una tile non c'è `setPointerCapture`: rilasciando fuori dal viewport `tileDrag` resta attivo fino al rilascio successivo; (3) `editModeOn` resta acceso andando a un passo passato e la modalità ricompare tornando all'ultimo passo senza nuova pressione lunga; (4) `PARKING_Q = -1_000_000` in `eventstore.py` è un valore senza nome che ne spieghi il motivo; (5) tile cancellata o inesistente risponde 404 `not_found` (come dice il Piano per `POST /api/tiles/{id}/move`).
- Da verificare a mano sul sito (A5/A6/A8 del Verification Plan): pressione lunga e trascinamento con mouse e touch, oscillazione spenta con «riduci movimento».
- **Chiusura (2026-12-11):** sha finale ad6c4d0.

## T27 · Fonti della tile con ricerca, Browse e link incollati   [fatto]
Tipo: fetta verticale
Fonte: Decisioni (D27, D28); «Board e UX», «Editor della tile»; Piano, `GET /api/sources/search`, errori `validation_error` e `upstream_error`
Dipende da: T16
Codice esistente toccato: `forge-app/static/board/src/setup/TileEditor.tsx`, `forge-app/static/board/src/api/client.ts`, `backend/helmuth/api/`, `backend/helmuth/ingest/` (Jira, Confluence, Bitbucket)
Esecutore: claude
Obiettivo: Nell'editor di una nuova tile l'utente sceglie le fonti suggerite senza scriverle a mano: cerca mentre scrive, sfoglia con «Browse» o incolla un link, per Confluence, Jira e Bitbucket.
Accettazione:
- T27-A1 — Dato l'editor di una nuova tile, quando l'utente scrive almeno 2 caratteri nel campo di un gruppo, allora compare un menù con al massimo 10 risultati della fonte (pagine Confluence per titolo; epiche, componenti o label del progetto Jira secondo il tipo scelto; file e cartelle del repository), e scegliendone uno il riferimento entra nel gruppo.
- T27-A2 — Dato un gruppo, quando l'utente preme «Browse», allora vede l'elenco senza scrivere (pagine Confluence aggiornate di recente; tutte le epiche, i componenti o le label; le cartelle del repository dalla radice, con ingresso nelle sottocartelle) e può sceglierne uno.
- T27-A3 — Dato un link incollato (pagina Confluence, issue o epica Jira, file o cartella del repository della board), quando l'utente lo incolla nel campo, allora l'editor lo riconosce e aggiunge il riferimento al gruppo giusto con il nome leggibile; un link non riconosciuto mostra un messaggio e non aggiunge nulla.
- T27-A4 — Dato una richiesta di ricerca con un tipo non valido, o una fonte che risponde con un errore, quando arriva al backend, allora risponde con un errore chiaro (422 `validation_error` o 502 `upstream_error`) e l'editor dice che la ricerca non è disponibile, lasciando l'inserimento a mano.
- T27-A5 — Dato una tile creata con riferimenti scelti dalla ricerca, quando si salva, allora i riferimenti finiscono nelle `sources` della tile nello stesso formato di oggi.
Fuori scope: modificare le fonti di una tile esistente (D27); fonti diverse da Confluence, Jira e Bitbucket.
Registro:
- base: e4ef991
- caratterizzazione: nessun test nuovo; editor e creazione della tile sono già fissati dai test congelati di T16 (`TileCreateDelete.test.tsx`, `test_tiles.py`); l'inserimento a mano delle fonti lo coprono i test di T27-A4 e T27-A5.
- test congelati: b7a7c13 — backend/tests/integration/baseline/test_sources_search.py, forge-app/static/board/src/setup/TileSources.test.tsx
- esecutore: claude. Backend: `GET /api/sources/search` in `api/sources.py` e `services/sources.py` (Confluence con CQL sull'API v1 di ricerca e titolo della pagina dall'API v2; epiche con JQL su `/search/jql`; componenti e label filtrati dal backend; percorsi con `search_paths`, `list_paths` e `path_is_folder` aggiunti a `ingest/bitbucket.py` sul commit del ramo principale; link riconosciuti solo sul sito della board, nel progetto Jira della board e nel repository della board); `request_json` ha il parametro `attempts` e la ricerca fa un solo tentativo, così un errore della fonte risponde subito 502 `upstream_error`. Frontend: `searchSources` in `api/client.ts`; in `setup/TileEditor.tsx` ricerca con attesa di 300 ms da 2 caratteri, «Browse» per ogni gruppo, link riconosciuto quando il campo contiene un URL, menù con «Back», «Use this folder» (salva `<cartella>/**`) e «Close the list», messaggi «Search is not available right now…» e «This link was not recognised…».
- Scelte locali: il valore salvato è il titolo per le pagine Confluence, la chiave per le epiche, il nome per componenti e label, il percorso per i file e le cartelle; una issue Jira che non è un'epica, incollata come link, finisce nel gruppo delle epiche con il tipo tra parentesi nell'etichetta (il gruppo raccoglie i riferimenti Jira usati come indizi); scegliere una cartella nel menù la apre invece di aggiungerla.
- Verificato: `npm test` 237 passati, `eslint`, `tsc`, build e `check:api` puliti; `uv run pytest` 381 passati, `ruff check`, `ruff format` e `mypy` puliti.
- review: correttezza 2 IMPORTANTI (percorsi Bitbucket da `path` e dai link incollati senza validazione né codifica; risposta non JSON di Bitbucket che dava 500) e 2 MINORI; conformità 1 IMPORTANTE (label Jira di tutto il sito, una sola pagina, non dichiarato) e 3 MINORI.
- fix in d033c65: `safe_path` in `ingest/bitbucket.py` rifiuta `.`, `..`, `?`, `#`, `\` e caratteri di controllo e codifica ogni segmento (422 `validation_error` per `path`, nessun elemento per un link), JSON non valido diventa `upstream_error`, test `tests/unit/test_bitbucket_safe_path.py`; label Jira lette a pagine (fino a 10 da 1000) e deviazione D20 accettata dall'utente. Suite backend 391 passati. Verifica del fix: correttezza OK, conformità OK.
- MINORI: (1) un link Bitbucket a un ramo con `/` nel nome viene spezzato male (il primo segmento è preso come ref); (2) un 401/403 del repository diventa `upstream_error` generico, senza dire che il token è scaduto; (3) cambiando il tipo Jira con il menù aperto restano i risultati del tipo precedente; (4) nella lettura delle label `startAt` conta solo i nomi non vuoti; (5) il testo di T27-A1 dice ancora «label del progetto Jira» (vale D20).
- Da verificare a mano sul sito: ricerca, «Browse» e link incollati con Confluence, Jira e Bitbucket reali (la CQL, la JQL e il filtro `q` di Bitbucket sono provati solo con i finti dei test).
- **Chiusura (2026-12-11):** sha finale d033c65.
- Correzione dopo il deploy (2026-12-11, segnalata dall'utente sul sito): la ricerca Confluence rispondeva 502 perché l'API di ricerca CQL (`/wiki/rest/api/search`) richiede il permesso `search:confluence`, assente dal manifest; ora usa l'elenco delle pagine dell'API v2 (`read:page:confluence`, già concesso), ordinato per modifica e filtrato per titolo nel backend (fino a 4 pagine da 250). La ricerca nel repository rispondeva 502 sulla board demo, che non ha un repository vero (i commit vengono dallo scenario): ora la demo usa un repository virtuale con i percorsi dei file dello scenario (`demo/repository.py`). Il backend registra nel log la causa di ogni 502 della ricerca, senza token. Test nuovi: `tests/unit/test_demo_repository.py`.

## T28 · Spesa contenuta: database e backend che si fermano quando non servono   [fatto]
Tipo: fetta verticale
Fonte: Decisioni (D10, D18); Non-Functional Requirements (costi e latenza, disponibilità); Piano, file 16 (`fly.toml`), file 31 (`.env.example`), `jobs/worker.py`, `budget.py`; deviazione D22
Dipende da: T2, T19
Codice esistente toccato: `backend/helmuth/jobs/worker.py`, `backend/helmuth/jobs/queue.py`, `backend/helmuth/main.py`, `backend/.env.example`, configurazione Fly di produzione (nuova, `backend/fly.prod.toml`)
Esecutore: claude
Obiettivo: Quando nessuno usa Helmuth, né il backend né il database consumano risorse a pagamento, e la spesa dei modelli ha tetti più bassi: 0,50 USD al giorno per sito e 2 USD al giorno in totale. Chi usa l'app non nota differenze, a parte una prima risposta un po' più lenta dopo una pausa.
Accettazione:
- T28-A1 — Dato il backend acceso senza job in coda e senza richieste, quando passano 10 minuti, allora il worker interroga il database al massimo una volta ogni 5 minuti, così Neon può andare in pausa.
- T28-A2 — Dato il worker in attesa, quando una richiesta dell'utente crea un job (demo, baseline, «Aggiorna», tile), allora il job parte entro 2 secondi, senza aspettare il controllo periodico.
- T28-A3 — Dato un job rimasto a metà perché il backend si è fermato, quando il backend riparte, allora il job viene ripreso o chiuso con errore come oggi, senza aspettare una nuova richiesta.
- T28-A4 — Dato la configurazione predefinita, quando un sito ha speso 0,50 USD nel giorno (UTC), oppure tutti i siti insieme 2 USD, allora il job successivo si ferma con `budget_exceeded`; dopo la mezzanotte UTC lo stesso sito riparte. `GET /health/budget` passa a `warning` sopra 1 USD di spesa globale.
- T28-A5 — Dato la configurazione Fly di produzione, quando si legge, allora la macchina ha 512 MB senza swap, si sospende quando non riceve richieste (`auto_stop_machines = "suspend"`, `min_machines_running = 0`) e si risveglia alla prima richiesta.
Fuori scope: il deploy di produzione e la prova della ripresa dopo la sospensione sul sito (T21); il passaggio a piani a pagamento di Neon o Fly; i messaggi nella pagina (T29).
Registro:
- base: a5e23b8
- caratterizzazione: f7623d3 — backend/tests/integration/test_t28_characterization.py (recupero dei job fermi, riuso del job attivo, tetti letti dalla configurazione, spesa di ieri).
- test congelati: 5892d53 — backend/tests/integration/test_t28_spesa.py, backend/tests/unit/test_t28_config.py. Prima prova: 15 rossi (polling ogni secondo, tetti 3/50, `/health/budget` 404, `fly.prod.toml` assente), 4 verdi di guardia (A3 ×2, sito sotto il tetto, ripartenza dopo mezzanotte).
- esecutore: claude; feat 9f0042f. Scelte: `queue.enqueue` avvisa il worker (callback registrata da `Worker.start`, `call_soon_threadsafe`); il worker si sveglia anche quando un job finisce o quando `recover_orphans` rimette in coda un job (serviva al test di T7-A4 che simula un riavvio con il worker già acceso), e in mancanza controlla il database ogni 300 s (`FALLBACK_POLL_SECONDS`); `GET /health/budget` senza autenticazione risponde `ok`/`warning` (warning da metà del tetto globale in su) senza importi; `backend/fly.prod.toml` nuovo (`helmuth-prod`). Design doc aggiornato per D22 (D10, D18, file 16 e 31, worker, DI8, DI19, DI20). `.env` locale portato a 0,5/2; segreti Fly di `helmuth-dev` aggiornati dall'utente.
- Suite verde: backend 462, frontend 248.
- review: correttezza OK (1 MINORE: `/health/budget` passa a `warning` già a esattamente metà tetto, `>=`, come dice il design); conformità DA SISTEMARE (1 IMPORTANTE: il design doc riportava D22 solo in parte, e il controllo di uptime ogni 5 minuti avrebbe tenuto sempre accesi Fly e Neon).
- fix: decisione dell'utente (D25): un controllo di uptime ogni 120 minuti su `/health/budget`; design doc aggiornato (NFR disponibilità, D26, Neon sul piano gratuito, fase 11, DI25). Solo documentazione, codice invariato.
- verifica: correttezza OK; conformità OK (rilievo risolto).
- Rilievi MINORE (non corretti): `/health/budget` in `warning` già a esattamente metà tetto (`>=`, come il design); la riga di `GET /health` nella tabella degli endpoint (design, ~riga 833) dice ancora «usato … dal servizio di uptime esterno»: in T21 non va aggiunto un controllo su `/health` (D25).
- chiuso: sha finale 6ae6cb6. A1–A5 soddisfatti.

## T29 · Trasparenza sui costi: chi paga e come funzionano i limiti   [fatto]
Tipo: fetta verticale
Fonte: Decisioni (D18); deviazione D22; «Board e UX»; Piano, `GET /api/board`
Dipende da: T28, T22
Codice esistente toccato: `backend/helmuth/api/board.py`, `backend/helmuth/models/budget.py`, `forge-app/static/board/src/api/`, `forge-app/static/board/src/pending/PendingBanner.tsx`, `forge-app/static/board/src/setup/SetupWizard.tsx`, `forge-app/static/board/src/review/BaselineReview.tsx`
Esecutore: claude
Obiettivo: Chi usa Helmuth sa, prima e durante l'uso, che il servizio è gratuito perché l'autore paga i modelli e l'infrastruttura, quali limiti di spesa ci sono, quando ripartono e quanto costa circa caricare una board. Quando un limite è raggiunto, il messaggio dice quale e quando si potrà riprendere.
Accettazione:
- T29-A1 — Dato un utente nel wizard iniziale o sulla board, quando apre la voce sui costi (in inglese, come il resto dell'interfaccia), allora legge che Helmuth è gratuito e che modelli e server sono pagati dall'autore, che ogni sito ha un limite di 0,50 USD al giorno e tutti i siti insieme 2 USD al giorno, che i limiti ripartono a mezzanotte UTC, e che caricare per intero una board costa circa 0,11 USD.
- T29-A2 — Dato un sito che ha già usato i modelli oggi, quando l'utente apre la voce sui costi, allora vede la spesa di oggi del proprio sito rispetto al suo limite (es. «0.12 of 0.50 USD used today»); non vede la spesa degli altri siti.
- T29-A3 — Dato un limite raggiunto, quando la board, il wizard o la revisione della baseline mostrano il messaggio, allora il messaggio dice se è finito il limite del sito o quello di tutti i siti, a che ora riparte (mezzanotte UTC, con l'ora locale dell'utente) e che il lavoro già fatto non si perde.
- T29-A4 — Dato valori dei limiti cambiati nella configurazione del backend, quando l'utente apre la voce sui costi, allora vede i valori nuovi senza un nuovo deploy dell'app Forge.
Fuori scope: limiti pagati dall'utente o chiave propria (BYOK); importi della spesa globale; storico della spesa.
Registro:
- base: 1865fd8
- caratterizzazione: 336391e — backend/tests/integration/test_t29_characterization.py, forge-app/static/board/src/pending/T29Characterization.test.tsx.
- test congelati: a5062f2 — backend/tests/integration/test_t29_trasparenza_costi.py, forge-app/static/board/src/pending/T29Trasparenza.test.tsx. Prima prova: backend 10 rossi (manca `budget` nella risposta della board), frontend 10 rossi (manca la voce sui costi; il messaggio del tetto non dice quale limite, quando riparte e che il lavoro resta).
- D26 accettata dall'utente (fuso orario del test fissato passando da `globalThis`).
- esecutore: claude; feat 0673124. Scelte: `GET /api/board` porta sempre `budget` (`tenant_limit_usd`, `global_limit_usd`, `tenant_spent_usd` del solo sito, `exhausted`: `tenant`/`global`/null, `resets_at` = prossima mezzanotte UTC), anche senza board, così il wizard lo usa; nessun importo della spesa globale. Frontend: `costs/Costs.tsx` con il pulsante «Costs and limits» (nel wizard e nel banner della board) e `budgetLimitMessage` usato da banner, wizard (demo fermata) e revisione della baseline; il costo di 0,11 USD per board è fisso nel testo. Il vecchio messaggio «Daily model spending limit reached.» è sostituito.
- Suite verde: backend 478, frontend 264; build dell'app ok.
- review: correttezza OK (1 MINORE: `check()` duplicava il calcolo della spesa di `status()`); conformità DA SISTEMARE (2 IMPORTANTE: design doc non aggiornato con `budget` e la voce sui costi; con il tetto già raggiunto, le richieste respinte con 429 da «Load the demo», «Retry extraction» e «Refresh» mostravano solo il messaggio generico).
- fix 25d8f8e: `BudgetExceeded` porta il limite finito e il 429 lo espone in `detail.limit`; `budgetErrorMessage` usa il messaggio completo nel wizard, nella revisione della baseline e nel banner; `check()` usa `status()` (risolve anche il MINORE di correttezza); tolta la voce `budget_exceeded` ormai inutile da `JOB_ERRORS`; design doc aggiornato (`budget` in `GET /api/board`, `detail.limit` del 429, «Costi e limiti» in «Board e UX»). Test nuovi: `backend/tests/integration/test_t29_budget_error.py`, `forge-app/static/board/src/costs/BudgetError.test.tsx`. Suite verde: backend 480, frontend 266.
- verifica: correttezza OK; conformità OK (rilievi risolti).
- Rilievi MINORE (non corretti): se il caricamento della bozza nella revisione della baseline ricevesse un 429, il messaggio non mostrerebbe l'ora locale (il budget passato è nullo; caso raro, la lettura della bozza non spende); il 429 del banner e della revisione della baseline non ha un test proprio (stesso helper del wizard, che è testato).
- chiuso: sha finale 25d8f8e. A1–A4 soddisfatti.

---

## Copertura
| Sezione del doc | Requisito | Ticket |
|---|---|---|
| Goals, G1 | App installabile, demo caricata entro 15 minuti senza credenziali | T6, T21 |
| Goals, G2 | Baseline con citazione verificata, revisione, recall ≥ 0,8 e precision ≥ 0,7 | T2, T3, T11 |
| Goals, G3 | Drift sulle tre fonti, recall ≥ 0,7, al massimo 3 falsi drift | T7, T9, T10, T11 |
| Goals, G4 | Transizioni provvisorie con conferma o correzione ed esempi etichettati | T7, T8 |
| Goals, G5 | Board su un solo schermo, timeline, pannello della pedina | T4, T14 |
| Goals, G6 | Tre azioni di riallineamento con anteprima e conferma | T12, T13 |
| Goals, G7 | Agente Rovo con `check_against_spec`; pannello della issue | T15, T18 |
| Goals, G8 | Teamwork Graph sul sito di sviluppo | T20 |
| Goals, G9 | Video demo | — (attività manuale, Domande aperte) |
| D28 | Fonti della tile con ricerca, Browse e link incollati | T27 |
| Non-Goals | Una board per sito, un repository; tile non modificabili; niente lettura del codice; nessuna scrittura senza anteprima | T1, T9, T12, T13, T16 |
| Decisioni, D1 | Solo replay, unico trigger la disinstallazione | T7, T19 |
| Decisioni, D2, D10 | Backend FastAPI in container sempre acceso, Postgres con pgvector | T0, T1, T21 |
| Decisioni, D3 | Client compatibile OpenAI configurabile per livello | T2 |
| Decisioni, D4, D5 | Rinviate da D16 | — (rinviate) |
| Decisioni, D6 | Board in pagina di progetto; repository con token cifrato in sola lettura | T1, T9 |
| Decisioni, D7 | Rovo e MCP in sola lettura; conferme e riallineamenti solo dalla board | T15, T17, T12 |
| Decisioni, D8 | Notifiche solo nella board e via `list_pending_transitions` | T7, T15 |
| Decisioni, D9 | Passo della timeline = fatto; barre per giorno | T14 |
| Decisioni, D11 | Ordine di taglio dello scope al 16 dicembre | T16, T17, T18 (ordinati per ultimi) |
| Decisioni, D12 | `realignment_stale` senza annullamento automatico | T12 |
| Decisioni, D13 | Pannello della issue con cache | T18 |
| Decisioni, D14 | Teamwork Graph con ripiego sugli identificativi | T0, T9, T20 |
| Decisioni, D15 | Verifica del token del repository | T0, T9 |
| Decisioni, D16 | Solo giudice, retrieval top-K | T7 |
| Decisioni, D17 | Progetto demo caricato dall'app, date simulate | T5, T6 |
| Decisioni, D10 | Container di produzione che si sospende quando non serve (D22) | T28, T21 |
| Decisioni, D18 | Tetto di spesa per sito (0,50 USD) e globale (2 USD), mail a metà tetto, trasparenza verso l'utente (D22) | T2, T28, T29, T21 |
| Decisioni, D19 | Regole di dominio (sostituita, rovine, Accetta, tile cancellate) | T4, T12, T16 |
| Decisioni, D20 | Tempo zero; eventi precedenti scartati | T3, T7 |
| Decisioni, D21 | Modifiche umane alla spec escluse; «aggiorna la spec» aggiorna il testo | T9, T13 |
| Decisioni, D22 | Parte di taratura e parte di misura | T5, T11 |
| Decisioni, D23 | Letture col token di sistema, scritture col token dell'utente, token MCP solo per amministratori | T12, T13, T17 |
| Decisioni, D24 | Decisione nuova solo da cambiamento definitivo e confermata dal giudice | T10 |
| Decisioni, D25 | Modulo Confluence, verifica, ripiego senza «aggiorna la spec» | T0, T6, T13 |
| Decisioni, D26 | Deploy bloccati, riavvio, controllo esterno, backup | T21 |
| Decisioni, D27 | Board componibile: piano senza bordi, crescita delle tile, nuovo pannello, editor, spostamento delle tile | T24, T25, T16, T26 |
| CUJ 1 | Creare la board e fissare la baseline | T1, T2, T3, T20 |
| CUJ 2 | Aggiornare la board | T7, T9 |
| CUJ 3 | Confermare o correggere | T8 |
| CUJ 4 | Riallineare | T12, T13 |
| CUJ 5 | Timeline | T14 |
| CUJ 6 | Rovo | T15 |
| CUJ 7 | Installazione del giudice | T6, T21 |
| CUJ 8 | Creare, cancellare o spostare una tile, o spostare una pedina | T4, T16, T26 |
| CUJ 9 | Contraddizione nella issue | T18 |
| Non-Functional Requirements, sicurezza e privacy | FIT, filtro per tenant, token cifrati e hash, testi normalizzati, prompt injection, disinstallazione, dati personali | T0, T1, T2, T9, T17, T19 |
| Non-Functional Requirements, costi e latenza | Replay sotto 10 minuti e 2 USD, misurati; database e backend fermi quando non servono | T11, T28 |
| Non-Functional Requirements, disponibilità e rilascio | Uptime esterno, ambienti development e production, migrazioni | T0, T21 |
| Riferimento di dominio, Classificazione della relazione | Etichette risultanti, regola dell'impegno, aggregazione | T7, T9 |
| Riferimento di dominio, Board e UX | Biomi, set di pedine, palette, stati delle pedine | T4 |
| Piano, «API del backend» (errori) | Forma unica degli errori e codici | T1 (forma), ogni ticket per i suoi codici |

## Domande aperte
- **«Correggi il collegamento» del primo contatto (D27)** — rinviata dall'utente il 2026-12-11: niente ticket per ora.
- **Video (G9)** — risolta: niente ticket, il video resta un'attività manuale dopo T21.
- **Nome (Q11)** — risolta: si controlla in T0 con `forge register`; se il nome è preso, T0 va in `attesa-umano` per la scelta di un nome nuovo.
- **Paginazione del Teamwork Graph (passo futuro, deciso dall'utente il 2026-12-18)** — le query persistite (`issue_pages`, `issue_people`, `repo_pull_requests` in `ingest/twg.py`) chiedono una sola pagina di 25 righe, il massimo ammesso, senza seguire `pageInfo.endCursor`; le query curate per issue idem. Per Ledgerly basta (4 pagine, 12 PR), su progetti grandi si perdono archi (già oggi gli archi issue → persona si fermano a 25). Da fare dopo T21: ciclo con `after` finché `hasNextPage`, con un tetto di pagine. Va citato tra i limiti nel README di T21.

## Deviazioni
### D1 · T0 · Ambiente di sviluppo su Fly che si spegne quando non serve   [accettata]
Il design dice: container sempre acceso con `min_machines_running = 1` (D10, file 16), senza distinguere sviluppo e produzione.
La realtà: il piano Free di Fly include 5 USD al mese; due macchine sempre accese li superano e, oltre la soglia, si paga tutto il mese. Il backend appena avviato occupa circa 134 MB.
Proposta: `helmuth-dev` con 256 MB, `auto_stop_machines = "stop"`, `min_machines_running = 0` e 256 MB di swap; `helmuth-prod` con 512 MB sempre accesa, creata in T21. Limite: in sviluppo un job lungo si può interrompere se la macchina si spegne.
Impatto: file 16 (`fly.toml`, un file per ambiente), T21. Decisione dell'utente del 2026-12-09: accettata. Design doc aggiornato (D10, file 16).

### D2 · T0 · Disinstallazione con `preUninstall` invece del trigger   [accettata]
Il design dice: trigger sull'evento di disinstallazione dell'app verso `/forge/uninstalled`; se l'evento non c'è, il modulo si toglie e vale la pulizia dei siti inattivi (file 3, file 35d, DI44).
La realtà: l'evento di disinstallazione non esiste (documentazione Forge, FRGE-1246). Esiste il modulo `preUninstall`, che con un `endpoint` chiama il remote prima della disinstallazione, con FIT valido e `app.installation.id`; provato sul sito di sviluppo. Non blocca la disinstallazione: se il backend è giù in quel momento, i dati restano.
Proposta: tenere `preUninstall` (già nel manifest) come via principale per cancellare i dati del sito in T19, con `PURGE_INACTIVE_ENABLED=false`; valutare in T19 se accendere comunque la pulizia dei siti inattivi come rete di sicurezza.
Impatto: file 3, file 35 (`lifecycle.py`), file 35d, DI44, T19. T0 non ne dipende.
Decisione dell'utente del 2026-12-09: accettata; `preUninstall` e `PURGE_INACTIVE_ENABLED=false`; in T19 si valuta se accendere anche la pulizia come rete di sicurezza. Design doc aggiornato (D1, componenti, file 3, 35c, 35d, NFR, DI44).

### D4 · T0 · Due verifiche del giorno 1 rinviate ai ticket che le usano   [accettata]
Il design dice: alla fase 1 si verificano anche la forma del payload delle action Rovo e la lettura dei commenti delle PR con il token del repository (fase 1, file 3, D15).
La realtà: il payload Rovo richiede i moduli `rovo:action` e una domanda all'agente; la PR di prova non ha commenti pubblicati. Gli endpoint rispondono (path completo di `invokeRemote` funziona; `/pullrequests/{id}/comments` risponde 200).
Proposta: verificare il payload Rovo all'inizio di T15 e il contenuto dei commenti delle PR all'inizio di T9.
Impatto: T9, T15. Decisione dell'utente del 2026-12-09: accettata.

### D3 · T0 · Scadenza delle richieste sincrone sotto i 20 secondi   [accettata]
Il design dice: nelle richieste sincrone le chiamate ai modelli hanno una scadenza complessiva di 20 secondi, sotto il timeout di Forge Remote, stimato intorno ai 25 (DI43, «API del backend»).
La realtà: dalla pagina Helmuth una risposta del backend dopo 10 secondi arriva; una dopo 20 secondi non arriva (il backend risponde 200, la pagina resta appesa e poi fallisce). Il limite effettivo sta tra 10 e 20 secondi, oppure la risposta oltre una certa durata si perde.
Proposta: scadenza complessiva di 12 secondi per le chiamate sincrone ai modelli (un solo nuovo tentativo dentro quel limite) e un timeout lato pagina, così la UI riceve sempre un errore nella forma prevista; rimisurare il limite esatto quando si scrive il primo endpoint sincrono.
Impatto: DI43, «API del backend» (paragrafo sulle richieste sincrone), T13 (anteprima di `update_spec`), T15 (Rovo), T17 (MCP), T18 (pannello della issue). T0 non ne dipende.
Decisione del master del 2026-12-10, su autorizzazione dell'utente a scegliere l'opzione consigliata durante la notte: accettata la proposta (12 secondi complessivi, un solo nuovo tentativo, errore nella forma prevista oltre il limite). Design doc aggiornato (paragrafo sulle richieste sincrone e DI43). Il limite esatto si rimisura sul sito quando esiste il primo endpoint sincrono.

### D5 · T1 · Due test congelati di T1 sono sbagliati   [accettata]
Il design dice: i test di accettazione verificano il comportamento; `GET /api/board?projectKey=` porta la chiave del progetto nella query string («API del backend»), e così la chiamano i test del backend.
La realtà: (1) la fixture `pg` di `backend/tests/integration/conftest.py` svuota il database con `handle.rows("TRUNCATE …")`, che prova a leggere righe da un comando che non ne restituisce: tutti e 10 i test d'integrazione si fermano con `ResourceClosedError` prima di partire, qualunque sia il codice. (2) In `SetupWizard.test.tsx` la funzione `calls()` confronta il percorso esatto `/api/board`, mentre la pagina chiama `/api/board?projectKey=HELM`; `invokeRemote` non ha un campo per la query, quindi l'unico modo di far passare il test sarebbe spostare la chiave in un header, contro il design e i test del backend.
Proposta: due correzioni di una riga nei test, senza cambiare cosa verificano: (1) eseguire il `TRUNCATE` con `engine.begin()` e `execute`, senza leggere righe; (2) in `calls()` confrontare il percorso senza la query string (`c.path.split('?')[0] === path`). Provate: con entrambe passano tutti i test.
Impatto: solo T1 (file di test congelati al commit 4e99f34).
Decisione dell'utente del 2026-12-09: accettata, correggere i due test come proposto.

### D6 · T4 · Un test congelato del layout si contraddice   [accettata]
Il design dice: la griglia della tile ha 5 slot e passa a 10, 15… (file 22); T4-A4: «più di 5 pedine → 10 slot».
La realtà: in `backend/tests/unit/test_layout_slots.py` (congelato in 529fe32) `slot_capacity([0..4]) == 5` ma `slot_capacity(list(range(10))) == 15`: con 5 pedine la griglia resta a 5, con 10 pedine dovrebbe passare a 15. Nessuna regola soddisfa entrambe; gli altri test (anche `HexBoard.test.tsx`) seguono la regola «5 fino a 5 pedine, 10 fino a 10, poi 15».
Proposta: correggere quella riga in `slot_capacity(list(range(11))) == 15` (11 pedine → 15 slot) e aggiungere `slot_capacity(list(range(10))) == 10`.
Impatto: solo T4.
Decisione dell'utente del 2026-12-09: accettata, correggere il test come proposto.

### D7 · T4 · Import inutilizzato in tre test congelati   [accettata]
Il design dice: lint e build (`npm run lint`, `npm run build` con `noUnusedLocals`) devono passare.
La realtà: `HexBoard.test.tsx`, `Pawn.test.tsx` e `PawnPanel.test.tsx` (congelati in 529fe32) importano `bridgeMock` senza usarlo: lint e build falliscono qualunque sia il codice. Segnalato da Antigravity (tentativo 2, esito DEVIAZIONE), verificato dal master.
Proposta: togliere `bridgeMock` dall'import alla riga 3 dei tre file.
Impatto: solo T4.
Decisione dell'utente del 2026-12-09: accettata; tenere il codice di Antigravity e rimandarlo una volta a correggere l'errore di lint in `PawnPanel.tsx`.

### D8 · T5 · Stile del test congelato dello scenario   [accettata]
Il design dice: `ruff check` del backend deve passare (Verification Plan).
La realtà: `backend/tests/unit/test_scenario.py` (congelato in c140dda) usa `dt.timezone.utc`, che ruff segnala (UP017).
Proposta: sostituire con `dt.UTC`; il comportamento non cambia.
Impatto: solo T5.
Decisione dell'utente del 2026-12-09: accettata.

### D9 · T6 · Formato di `helmuth.demo_version_dates`   [accettata]
Il design dice: la proprietà è una «mappa numero di versione → data» (file 26, Confluence).
La realtà: il test congelato di T6 (`test_load_demo.py`) e il codice la scrivono come elenco di date nell'ordine delle versioni; l'informazione è la stessa.
Proposta: tenere l'elenco e aggiornare il design doc.
Impatto: T9 (download delle versioni Confluence nel replay).
Decisione dell'utente del 2026-12-09: accettata; design doc aggiornato (file 26).

### D10 · T8 · Due errori nel test congelato delle transizioni   [accettata]
Il design dice: nella correzione `tile_id` nullo vuol dire «Altro» (riga `transition_reviewed`); la conferma di `superseded` dà alla pedina `new_statement` (D19).
La realtà: in `backend/tests/integration/replay/test_transitions.py` (congelato in ef070dc) (1) l'helper `_correct` invia di default `tile_id: None` a una pedina che sta in «Data model», quindi ogni correzione sposta la pedina in «Altro», ma `test_T8_A2_la_correzione_salva_un_esempio_etichettato_di_tipo_relation` pretende nessun esempio `tile`; (2) `test_T8_A3_dopo_aver_riletto_la_transizione_la_conferma_riesce` dopo la conferma della sostituzione cerca la pedina con `stack.postgres()`, che filtra per il testo vecchio.
Proposta: (1) in `_correct` usare come predefinito la tile attuale della pedina (`stack.postgres()["tile_id"]`), come fa la UI che precompila il form; (2) in quel test leggere la decisione da `stack.board()["decisions"]` e verificare anche che il testo sia diventato «MongoDB is the primary database».
Impatto: solo T8.
Decisione dell'utente del 2026-12-09: accettata, correggere il test come proposto.

### D11 · T8 · Campi in più nel fatto `transition_reviewed`   [accettata]
Il design dice: `transition_reviewed` porta `transition_id`, `outcome` e i campi `corrected_*` (tabella «Event store: tipi di fatto»).
La realtà: per tenere pura la proiezione il fatto porta anche `decision_id`, `confirmed_state` e `new_statement` (stato e testo resi definitivi alla conferma, copiati dall'ultimo fatto della transizione) e `dismissed_at` (decisione `emerged` tolta dalla board). Il master l'aveva permesso nel task di Antigravity senza registrarlo; segnalato dal revisore di conformità.
Proposta: tenere i campi e aggiornare la riga del design doc.
Impatto: T10 (`dismissed_at`), T12, T13. Decisione del master del 2026-12-09, nel giro di fix di T8 (scelta di documentazione, nessun cambio di comportamento): design doc aggiornato.

### D12 · T9 · Arco `pr_commit` tra una PR e il suo commit di merge   [accettata]
Il design dice: le relazioni di `link_map` sono `issue_pr`, `issue_commit`, `issue_page`, `repo_pr` e `person_*` (file 17), e il raggruppamento usa `issue_pr`, `issue_commit`, `issue_page` (file 29).
La realtà: un commit di merge o di squash che non cita la chiave della issue restava fuori dal cambiamento della PR, con i suoi riassunti di dipendenze (rilievo IMPORTANTE della review di T9).
Proposta: relazione `pr_commit` (da `bitbucket:pr:<id>` a `bitbucket:commit:<hash>`, `source: payload`) dal campo `merge_commit` della PR, usata dal raggruppamento.
Impatto: file 17 e 29 del design, T10 (primo contatto).
Decisione del master del 2026-12-10, su autorizzazione dell'utente a scegliere l'opzione consigliata durante la notte: accettata; design doc aggiornato (commit 13674fb, file 17 e 29).



### D13 · T10 · Giudice finto di T10 neutrale per la decisione Redis   [accettata]
Il design dice: una decisione nuova si valuta solo se tutti i candidati sono `unrelated` e il coseno migliore è sotto soglia (file 31, condizione 1, e file 22 «Precedenza»): i candidati si classificano sempre.
La realtà: in `backend/tests/integration/newdecisions/conftest.py` (congelato in bb49b9d) il giudice finto eredita da quello di T7 la regola «"Won't Do" nel testo → `entail` per ogni candidato». Classificando sempre i candidati, la issue Redis chiusa Won't Do risulta `entail` su PostgreSQL (coseno 0), la precedenza blocca la domanda `confirm_new_decision` e `test_T10_A2_issue_chiusa_won_t_do_non_crea_decisioni_nuove` fallisce. Segnalato da Antigravity, verificato dal master.
Proposta: nel solo conftest di T10, quando la decisione estratta è «Use Redis as cache», il giudice finto risponde `neutral` per i candidati (un giudice vero non lega una cache Redis a PostgreSQL). Il conftest di T7 resta com'è.
Impatto: solo T10. Decisione del master del 2026-12-10, su autorizzazione dell'utente: accettata; correzione del test nel commit successivo.

### D14 · T15 · Il FIT dei test Rovo non porta l'indirizzo del sito   [accettata]
Il design dice: `board_url` è `<site_url>/jira/software/projects/<chiave>/apps/<app_id>/<environment_id>?decision=<id>`, con il sito preso dal FIT (`context.siteUrl`, presente nel FIT verificato al giorno 1) e salvato in `tenants` («Link alla board», «Autenticazione e tenant»).
La realtà: i test congelati di T15 (13bff37) usano il FIT di prova predefinito, che ha solo `context.cloudId`, senza `siteUrl`. Senza sito il link non si può costruire: tre test (`check_against_spec_cita_decisione_sezione_e_link`, `get_drift_summary_elenca_drift_per_tile_e_cambiamenti`, `list_pending_transitions_elenca_la_transizione_con_il_link`) trovano `board_url` nullo. L'app non ha altre fonti del sito (il Jira finto non risponde a `serverInfo`).
Proposta: nel solo `backend/tests/integration/rovo/conftest.py` aggiungere un fixture `headers_a` con il FIT che porta anche `context.siteUrl` (`https://site.example.net`), come il FIT reale. Nessun cambio a cosa verificano i test. Provata la logica: con il sito nel FIT il link ha la forma del design.
Impatto: solo T15 (test congelati). Da verificare sul sito che anche il FIT delle action Rovo porti `siteUrl` (parte di D4); se non lo porta, vale quello salvato in `tenants` dalla prima apertura della board.
Decisione dell'utente del 2026-12-10: accettata, opzione (a). Test corretto in 5ba348f; i 23 test di T15 passano.

### D15 · T15 · Il modulo Forge delle action si chiama `action`, non `rovo:action`   [accettata]
Il design dice: quattro moduli `rovo:action` nel manifest (file 3, DI6); i test congelati di T15 li leggono da `modules["rovo:action"]`.
La realtà: `forge lint` rifiuta `rovo:action` («invalid value 'rovo:action' in modules») e non riconosce le action dell'agente. La documentazione Forge (modulo Rovo action) usa la chiave `action`. Con `action` e gli stessi contenuti `forge lint` non trova problemi.
Proposta: manifest con `action:`; nei test congelati di T15 (`test_rovo_mcp.py`, funzione `_rovo_actions`) leggere `modules["action"]` invece di `modules["rovo:action"]`; aggiornare il design (file 3, DI6) con il nome giusto. Cosa verificano i test non cambia.
Impatto: T15 (4 test del manifest), design file 3.
Decisione dell'utente del 2026-12-10: accettata, usare la parola chiave della documentazione Forge (`action`). Test corretto in efe2804; design aggiornato (diagramma, bonus, «I pezzi», file 3, fase 8).

### D16 · T15 · Date della demo relative al giorno del caricamento   [accettata]
Il design dice: lo scenario demo ha date simulate fisse (D17, DI15), tra il 2 gennaio e il 28 febbraio 2026; la domanda della CUJ 6 è «what changed since October?».
La realtà: sul demo site, il 2026-12-10, Rovo intende «October» come ottobre 2026 e risponde 0 cambiamenti: con date fisse la domanda non funziona mai, e per i giudici la demo sembrerebbe vecchia di un anno.
Proposta: al caricamento tutte le date dello scenario si spostano dello stesso numero di giorni interi, così l'ultima cade 3 giorni prima del giorno del caricamento (`shifted_to` in `helmuth/demo/scenario.py`, usata da `load_demo`). Ordine, distanze e ora del giorno restano uguali; `scenario.yaml` e la valutazione (`eval/`) restano con le date fisse. Nei test congelati di T6 cambia solo il fixture `scenario` di `tests/integration/demo/conftest.py`, che restituisce lo scenario spostato al giorno del test; cosa verificano i test non cambia.
Impatto: T6 (fixture), T9 (`test_T9_A4_la_transizione_prende_la_data_simulata_degli_eventi_bitbucket`: la finestra 7–8 gennaio 2026 si sposta degli stessi giorni dello scenario), design (D17, file 27), README per i giudici (domanda relativa, es. «what changed in the last two months?»).
Decisione dell'utente del 2026-12-10: accettata, opzione (a). Implementata con il link alla board nel riepilogo del drift (Rovo ne inventava uno): test nuovi `tests/unit/test_scenario_shift.py`, `tests/integration/rovo/test_rovo_board_link.py`. Suite backend: 296 verdi più il test di T9 corretto (sources 31 verdi).

### D17 · T15 · Soglia bassa dell'assegnazione delle tile troppo alta   [accettata]
Il design dice: `TILE_ASSIGN_LOW=0.35`: sotto quel coseno la decisione va in «Altro» senza chiedere al giudice (file 30); il valore iniziale si tara con `eval/tune.py` (griglia da 0,2).
La realtà: sul demo site 26 decisioni su 37 erano in «Altro». Con `text-embedding-3-small` i coseni migliori tra decisione e tile stanno tra 0,15 e 0,52 (mediana 0,27). Interrogato a mano, il giudice ha messo in una tile sensata tutte le 22 decisioni provate tra quelle in «Altro» (es. «Python 3.12 and FastAPI» in Technology). `tune.py` non è mai stato eseguito con i modelli veri (T11).
Proposta: `TILE_ASSIGN_LOW=0.1` in `config.py`, `.env.example`, `.env` e nei segreti Fly; griglia di `tune.py` estesa a 0,1 e 0,15. Costo: circa una chiamata al giudice in più per decisione.
Impatto: file 30, `.env.example` (file 18), file 41 (griglia), T11 (taratura ancora da eseguire a mano). La board esistente non si riassegna: l'effetto si vede ricaricando la demo.
Decisione dell'utente del 2026-12-10: accettata.

### D18 · T22 · Il titolo della spec non arriva alla board   [accettata]
Il design dice: la risposta di `GET /api/board` porta `board` con `id`, `status`, `is_demo`, `jira_project_key`, `repository`, `time_zero`, `last_refresh_at`, `budget_exceeded` (Piano, «API del backend»); T22-A1 vuole il titolo della spec in testata.
La realtà: il titolo non è nella risposta. La baseline reale lo salva in `spec_documents.title`, il caricamento demo no.
Proposta: `board.spec_title` (titolo del primo documento Confluence della spec, nullo se manca) nella risposta; `load_demo` salva il titolo della pagina dello scenario in `spec_documents.title`.
Impatto: Piano, «API del backend» (`GET /api/board`), file del backend `api/board.py`, `services/board_read.py`, `jobs/load_demo.py`, `openapi.json`, `schema.ts`; T22.
Decisione dell'utente del 2026-12-11: accettata (prima dei test di T22).

### D19 · T16 · Le tile cancellate escono dalla risposta della board   [accettata]
Il design dice: `GET /api/board` restituisce `tiles[]` «con `q`, `r` e `deleted_at`» (Piano, «API del backend»), cioè anche le tile cancellate.
La realtà: i test congelati di T16 (2338a75, `test_tiles.py`) si aspettano che dopo `DELETE /api/tiles/{id}` la tile non sia più in `tiles` della risposta. Il frontend nasconde già le tile con `deleted_at`, e la timeline mostra quelle passate dai `changed_tiles` dei passi.
Proposta: `GET /api/board` restituisce solo le tile vive; le tile cancellate restano nei passi della timeline. Effetto collaterale: nel pannello della pedina, il nome della tile d'origine di una rovina non compare più se quella tile è stata cancellata.
Impatto: Piano, «API del backend» (`GET /api/board`); `services/board_read.py`; T16.
Decisione dell'utente del 2026-12-11: accettata (durante l'implementazione di T16). Design doc aggiornato alla chiusura di T16 (riga di `GET /api/board`).

### D20 · T27 · Le label Jira sono quelle di tutto il sito   [accettata]
Il design dice: la ricerca e «Browse» delle label mostrano le «label del progetto» (D28; Piano, `GET /api/sources/search`).
La realtà: Jira non ha un elenco di label per progetto; `GET /rest/api/3/label` restituisce le label di tutto il sito, ed è quello che simula il test congelato di T27 (b7a7c13).
Proposta: usare le label del sito, lette a pagine da 1000 fino a 10.000.
Impatto: Piano, riga di `GET /api/sources/search`; `services/sources.py`; T27.
Decisione dell'utente del 2026-12-11: accettata (nel giro di fix di T27). Design doc aggiornato.

### D21 · T19 · Un test congelato di T19 controlla dati che il secondo sito non ha   [accettata]
Il design dice: la disinstallazione cancella solo i dati del sito che si disinstalla (Non-Functional Requirements, privacy; file 35, `lifecycle.py`).
La realtà: `test_t19_a1_la_disinstallazione_non_tocca_i_dati_di_un_altro_sito` (524b24c) prima di chiamare il backend controlla che il secondo sito abbia righe in `boards`, `tiles`, `events`, `raw_events` e `decisions`. Il fixture crea il secondo sito solo con il wizard, senza «Aggiorna», quindi `raw_events` e `decisions` sono vuote e il test fallisce su questo controllo iniziale, anche senza il codice di T19. Gli altri 29 test passano.
Proposta: nel controllo iniziale, togliere `raw_events` e `decisions` dall'elenco (restano `boards`, `tiles`, `events`). Il controllo vero del test, cioè che i dati del secondo sito restino identici dopo la disinstallazione, non cambia.
Impatto: solo il test congelato `backend/tests/integration/privacy/test_uninstall.py`; T19.
Decisione dell'utente del 2026-12-12: accettata (prima solo `raw_events`, poi anche `decisions`, dopo aver visto che anche quella tabella è vuota). Il design doc non cambia.

### D22 · Gratuito per chi usa l'app, spesa dell'autore contenuta   [accettata]
Il design dice: container di produzione sempre acceso (`min_machines_running = 1`, D10); tetti di spesa di 3 USD al giorno per sito e 50 USD in totale (D18); il worker cerca job nel database ogni secondo (file 25, `POLL_SECONDS = 1.0`).
La realtà: con il worker che interroga il database ogni secondo, Neon non va mai in pausa: 0,25 CU per 730 ore fanno circa 182 CU-ore al mese, contro le 100 del piano Free (per progetto, condivise con il branch di sviluppo). Il database di produzione si fermerebbe dopo circa 17 giorni, oppure costerebbe circa 19 USD al mese sul piano Launch. Spesa misurata dei modelli: circa 0,11 USD per caricamento completo di una board demo (tabella `spend`, 2026-12-10). Una macchina Fly da 512 MB sempre accesa costa circa 3,7 USD al mese.
Proposta: (1) il worker si sveglia quando l'API crea un job e controlla il database solo ogni 5 minuti come ripiego; (2) produzione Fly con 512 MB senza swap, `auto_stop_machines = "suspend"` e `min_machines_running = 0`; (3) tetti a 0,50 USD al giorno per sito e 2 USD al giorno in totale, mail a metà tetto (1 USD); (4) la pagina spiega che il servizio è gratuito e pagato dall'autore, i due limiti, il reset a mezzanotte UTC e il costo stimato di una board.
Impatto: D10, D18, file 16, 25 e 31, Non-Functional Requirements (costi, disponibilità), `GET /api/board`; T28, T29, T21. Il rischio residuo è che un abuso esaurisca il tetto globale e fermi i modelli per tutti fino a mezzanotte UTC.
Decisione dell'utente del 2026-12-12: accettata, con tetti di 2 USD al giorno in totale e 0,50 USD al giorno per sito, e trasparenza verso l'utente. Il design doc (D10, D18) si aggiorna in T28.

### D23 · T13 · Il giudice finto dei test di T13 non riconosce due decisioni uguali   [accettata]
Il design dice: alla baseline, due decisioni con lo stesso testo in documenti diversi diventano una sola pedina, con le citazioni unite (dedupe, file 9 e 30); «Aggiorna la spec» è disponibile solo per una decisione che viene da una pagina Confluence (DI12).
La realtà: nei test congelati di T13 (3b48f5c) la board ha la pagina Confluence e, in automatico, anche il README del repository finto, e tutti e due contengono la frase su PostgreSQL. Il giudice finto `RewriteJudge` (`backend/tests/integration/realign/conftest.py`) risponde «non sono la stessa decisione» anche a due frasi identiche, perché riempie ogni campo sì/no con «no». Nascono così due pedine uguali, una dal README e una da Confluence, e a caso è quella del README a essere sostituita: in quel caso «Aggiorna la spec» risponde giustamente «non disponibile» e 6 test su 14 falliscono. Quando tocca alla pedina di Confluence, i test passano tutti.
Proposta: una riga nel giudice finto: alla domanda «sono la stessa decisione?» rispondere sì, come farebbe un giudice vero con due frasi identiche. Cosa verificano i test non cambia.
Impatto: solo il file congelato `backend/tests/integration/realign/conftest.py`; T13.
Decisione dell'utente del 2026-12-12: accettata, opzione (a). Con la correzione 13 test di T13 su 14 passano in modo stabile; resta A5 (D24).

### D24 · T13 · Il test A5 usa una issue da cui il finto non estrae nessuna decisione   [accettata]
Il design dice: il replay estrae le decisioni dal testo del cambiamento e le confronta con quelle della board (file 29–31); T13-A5 vuole che, dopo un secondo cambiamento, «Aggiorna la spec» ritrovi il paragrafo scritto la volta prima.
La realtà: il test A5 (3b48f5c) crea la issue «Adopt CockroachDB», ma il modello finto estrae decisioni solo da testi che contengono «PostgreSQL as the primary database» o «MongoDB». Dalla issue non esce nessuna decisione, non nasce nessuna transizione e il test si ferma prima di arrivare a «Aggiorna la spec». Facendo la prova, è emerso anche un difetto vero del codice, già corretto: dopo «Accetta» o «Aggiorna la spec», se la decisione cambia di nuovo, restava segnata come accettata e non tornava in drift.
Proposta: nel test A5 aggiungere una riga che insegna al finto la decisione «CockroachDB is the primary database» (`page_stack.models.extractions.append(...)`), con il relativo import. Provata su una copia del test: passa. Cosa verifica il test non cambia.
Impatto: solo il file congelato `backend/tests/integration/realign/test_update_spec.py`; T13.
Decisione dell'utente del 2026-12-12: accettata, opzione (a). Con la riga aggiunta i 30 test di `tests/integration/realign` passano.

### D25 · T28 · Controllo di uptime ogni 120 minuti invece che ogni 5   [accettata]
Il design dice: un servizio esterno di uptime controlla `GET /health` e `GET /health/budget` ogni 5 minuti e manda una mail all'autore (Non-Functional Requirements, disponibilità; D26; fase 11; DI25); Neon di produzione sul piano Launch.
La realtà: ogni controllo risveglia la macchina Fly e, con `/health/budget`, anche il database. Ogni 5 minuti né Fly né Neon si sospenderebbero mai, contro D22 e T28 (segnalato dal revisore di conformità di T28).
Proposta: un solo controllo di parola chiave su `GET /health/budget` ogni 120 minuti, che copre sia il backend giù sia la spesa sopra metà tetto; Neon di produzione sul piano gratuito con autosospensione. Limite: l'avviso può arrivare fino a due ore dopo.
Impatto: design (NFR disponibilità, D26, Neon nel file 16, fase 11, DI25); T21 (configurazione di UptimeRobot).
Decisione dell'utente del 2026-12-12: accettata, un controllo ogni 120 minuti per restare sicuramente nel piano gratuito. Design doc aggiornato nel giro di fix di T28.

### D26 · T29 · Il test congelato di T29 non compila con TypeScript   [accettata]
Il design dice: `npm run build` (che esegue `tsc --noEmit` anche sui test) deve passare (Verification Plan).
La realtà: `forge-app/static/board/src/pending/T29Trasparenza.test.tsx` (congelato in a5062f2) fissa il fuso orario con `process.env.TZ`; i tipi del frontend non includono Node (`@types/node` non è installato), quindi la build fallisce con TS2591, anche se tutti i test passano.
Proposta: nello stesso punto del test assegnare `TZ` passando da `globalThis`, senza dipendenze nuove. Cosa verifica il test non cambia.
Impatto: solo il test congelato di T29.
Decisione dell'utente del 2026-12-12: accettata, correggere la riga del test.

### D27 · T20, T21 · T21 senza T17 e T18, T20 prima di T21   [accettata]
Il design dice: la prova completa del Verification Plan copre le CUJ 1–9 e la chiamata MCP; T21 dipende dai ticket che la rendono possibile.
La realtà: T17 (server MCP) e T18 (pannello della issue) sono esclusi dall'implementazione per scelta dell'utente; T20 (wizard completo e Teamwork Graph) era escluso ma serve al percorso con il repository vero.
Proposta: togliere da T21-A3 la chiamata MCP e la CUJ 9; rimettere T20 tra i ticket da implementare e aggiungerlo alle dipendenze di T21.
Impatto: T20 (torna da implementare), T21 (dipendenze e A3). T17 e T18 restano esclusi.
Decisione dell'utente del 2026-12-12: accettata. Ordine: T20, poi T21.
