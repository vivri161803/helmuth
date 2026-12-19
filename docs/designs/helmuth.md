# Helmuth

*   **Author:** Carlo Bianchi
*   **Status:** Proposed
*   **Date:** 2026-12-09
*   **Predecessor:** v0 of 2026-12-04 (same file, replaced by this version)

--------------------------------------------------------------------------------

## Overview

Helmuth is a Forge app for Codegeist 2026 (category Apps for Software Teams, submission on 22 December 2026 at 21:00 Italian time). It reads a project's specification documents, extracts the decisions one by one and follows them as the work moves forward in Jira, Confluence and Bitbucket. A hexagon board shows which decisions still hold and which have been challenged, superseded, abandoned or added, with the evidence for every change.

The cycle has three steps, borrowed from infrastructure-as-code drift ("terraform plan for your specs"):

1. **Detect**: every event from the three sources is filtered and compared with the decisions on the board.
2. **Explain**: the board shows the state of every decision, its history and the evidence.
3. **Realign**: the user updates the spec, opens a ticket to go back to the spec, or accepts the change and writes down the reason.

The Forge app is thin: interface (Custom UI in React) and resolver. The model work (extraction, retrieval, classification) and the event store live on our own backend, reached through Forge Remote.

Tagline: "No spec survives first contact with the code." The name comes from Helmuth von Moltke the Elder: the plan is not thrown away, it is adapted, and that is the Realign step.

## The Problem

The decisions taken at the start of a project (technologies, APIs, data model, scope) change during implementation. The spec, instead, stays as it was. The changes stay scattered across Jira comments, PR descriptions and half-rewritten Confluence pages, and often nobody brings them back into the spec.

Whoever arrives later (a new team member, a reviewer, the tech lead who reopens the spec after three months) reads a document that no longer describes the system. They don't know which parts are still true, and for the parts that changed they don't know when, where and why they changed. Reconstructing it means reading issues, PRs and page history by hand.

The tools we know treat the spec as a whole document (versions, page diffs) or track the work (issues, PRs) without tying it to the individual statements of the spec. What's missing is the link between **the single decision** and **the evidence from the work that confirms or contradicts it**.

Helmuth creates that link: every decision has a quote in the spec, a state, and a history of transitions backed by evidence that points to the original events. A model proposes every transition and a person confirms or corrects it.

## Goals

The goals apply to the 22 December submission. Each one is verified on the production installation with the demo project.

*   **G1 — App installable by the Codegeist judges.** An installation link works on a clean Atlassian site. Following the written instructions, the Codegeist judge presses "Load demo project" and gets the populated board within 15 minutes, without touching the backend and without credentials (D17).
*   **G2 — Baseline from the spec.** From the demo project's specification documents (Confluence pages and README), pipeline A extracts the decisions with a verified quote. The user reviews them on the draft board (accept, discard, move) and sets the baseline. Measured target: recall ≥ 0.8 and precision ≥ 0.7 on the annotated decisions of the dataset's test split (see Evaluation).
*   **G3 — Drift on the three sources.** The Jira, Confluence and Bitbucket events of the demo project go through pipeline B and produce transitions on the board. Measured target: recall ≥ 0.7 of the drifts planted in the dataset's test split, with at most 3 false drifts across the whole demo project. The test split contains few drifts (D22): the report shows the counts next to the percentages. If the D15 check fails, the Bitbucket part shrinks as D15 says.
*   **G4 — Provisional transitions with human confirmation.** Every transition proposed by the model appears on the board as "to confirm" at the end of the refresh that produced it. The user confirms or corrects it from the pawn panel, and corrections are saved as labelled examples.
*   **G5 — Readable, replayable board.** A single screen shows the state of all the demo project's decisions. The slider replays the history from the baseline to today, and the pawn panel shows spec, current text and linked evidence.
*   **G6 — Realignment with preview.** From a confirmed transition the user chooses between three actions: update the spec page, open a Jira ticket, or accept and record the reason. Every write shows the preview first and runs only after an explicit confirmation.
*   **G7 — Prevention via Rovo and in the issue.** A Rovo agent "Helmuth" answers questions about drift and calls `check_against_spec`. Given a text ("we are moving to MongoDB"), the action says which spec decision it contradicts and with which quote. The same check appears in the Helmuth panel when any issue of the board's project is opened (D13, D18).
*   **G8 — Teamwork Graph on the critical path.** On our development site, with a real repository, the board's scope (repository → PR → issue → pages) and the grouping of events come from the Teamwork Graph, and the video shows it. On the judges' demo project the link map comes from the identifiers in the data (D17).
*   **G9 — Demo video.** Public video in English under 5 minutes, showing the Detect → Explain → Realign cycle on the demo project and prevention via Rovo.

## Non-Goals

*   **Several repositories per board, or boards across repositories.** A board is for a single Bitbucket repository.
*   **Several boards per site.** In the first version there is one board per installation, that is per site; Rovo, MCP and the issue panel work on that one.
*   **Sources other than Jira, Confluence and Bitbucket.** No GitHub, GitLab, Slack or JSM.
*   **Editing tiles.** A tile is created or deleted, not edited.
*   **Specs in languages other than English.** The demo project and the evaluation are in English. Italian and other languages are not measured.
*   **Source code analysis.** Helmuth reads PR titles and descriptions, commit messages and the summary of the dependency and configuration diff. It does not read or interpret application code.
*   **Automatic writes to the spec.** No realignment action starts without preview and confirmation.
*   **"Runs on Atlassian" status.** The backend is external by choice: the Codegeist rules don't require it.
*   **Forge LLM.** LLMs and classifiers run on our backend, with our credits.
*   **RAPTOR or hierarchical summaries of decisions.** They merge several decisions and lose atomicity and the quote.
*   **Rebuilding the baseline after human edits to the spec.** After the baseline, human edits to the specification documents generate no drift and don't change the baseline; redoing it is a manual action, outside the first version.
*   **Automatic refresh.** "Refresh" stays manual; the board shows when the last one ran.
*   **After the submission, if time allows:** Rovo skill "drift-review", decisions published to the Teamwork Graph through a connector, dark theme, Marketplace publication (for the bonus, submitting for review is enough).

## Open Questions

*   **Q12 — Timeout of synchronous requests (deviation D3 of `docs/tickets/helmuth.md`).** On day 1 a backend response after 20 seconds does not reach the page, while one after 10 seconds does. The 20-second timeout of DI43 must therefore be lowered; proposal: 12 seconds overall and a page-side timeout. To decide before T13, T15, T17 and T18.
*   **Q11 — Name (closed).** The `forge register` of 9 December registered the app "Helmuth" in the Developer Space `codegeist_hackathon`: the name is free. The check at listing creation remains.

## Decisions

The labels Q2, Q5, Q6, Q8 and Q9 below are open questions of v0, closed by these decisions: Q2 scope cut (D11), Q5 Teamwork Graph access (D14), Q6 Bitbucket access (D6, D15), Q8 prevention outside the chat (D13), Q9 correction after a realignment (D12). D16–D26 come from the 9 December review.

| ID | Decision | Reason |
| :- | :------- | :----- |
| D1 | Events from all three sources come in only through replay from the APIs, without Forge triggers on source events (the only lifecycle module is `preUninstall`, to delete the data). Replay starts when the baseline is confirmed and every time a user presses "Refresh". | It is deterministic, the evaluation matches the demo, and it avoids Q6 on the live path and work without a logged-in user. |
| D2 | Python backend (FastAPI) in a container, with Postgres and pgvector. | Ecosystem for evaluation and tuning, long-running process that holds a whole replay without external queues. |
| D3 | The judge (and Jev, if the cascade is added: D16) are LLMs called with an OpenAI-compatible client (OpenRouter or another provider). `base_url` and `model` are configured per tier. | One client, the provider changes without touching the code. |
| D4 | *(Deferred by D16: applies only if the Jev cascade is added.)* Jev's confidence comes from the `logprobs` of a single-token answer. Routing goes only to providers that return them. | It is a continuous probability, tunable with selective prediction. |
| D5 | Embeddings from an OpenAI-compatible endpoint. *(Deferred by D16:)* reranker from a dedicated API (default Cohere Rerank, Jina as configurable alternative), only if the evaluation shows it is needed. | Light container, no local model to load. |
| D6 | The board lives in a Jira project page (`jira:projectPage`), and the app is installed only on the site. The repository is linked to the board during setup: the user pastes the repository URL and a read-only repository access token. The backend stores the token encrypted and uses it to read PRs, comments, commits, dependency diffs and specification files (README, `docs/**`) within the same replay as Jira and Confluence. | A Forge token only comes from the installation the call starts from: Bitbucket cannot be read from Jira. The repository token proves that whoever configures the board has access to the repository, avoids a second installation to pair with the site, and brings Bitbucket into the same "Refresh", without the delay of an hourly trigger. |
| D7 | MCP server with a per-board token (shown once, stored as a hash). Rovo and MCP expose the same four functions, all read-only: `get_drift_summary`, `get_decision_history`, `check_against_spec`, `list_pending_transitions`. Confirmations and realignments happen only on the board. | An agent cannot confirm transitions on a person's behalf (G4) or pollute the labelled examples, and no write to Atlassian starts without confirmation. The Rovo and MCP bonus does not require functions that write. |
| D8 | Notification of provisional transitions only on the board (counter, filter) and via `list_pending_transitions`. | No external writes. Limit: transitions are born only when someone presses "Refresh". |
| D9 | A timeline step is a fact of the event store. The bars under the slider group by day. | Replay matches the event store; the demo project has 50–100 facts. |
| D10 | Container on Fly.io, Postgres with pgvector on Neon, in the same region. In production the machine suspends when it receives no requests and wakes on the first one (`auto_stop_machines = "suspend"`, `min_machines_running = 0`; deviation D22); the worker does not query the database more than once every 5 minutes when idle, so Neon can pause too. The development environment shuts down when not needed (deviation D1). | Codegeist judges arrive at any time: resuming from suspension takes a few seconds, and spending stays within Neon's free plan and under a few dollars a month on Fly. |
| D11 | Scope cut (Q2): checkpoint on 16 December. If pipeline B in replay produces no transitions on the demo project, cut in this order: issue panel → MCP server → tile creation and deletion (the 7 fixed ones remain). | Protects board, timeline, pawn panel and full pipeline, which carry the demo. |
| D12 | Correction after a realignment (Q9): no automatic undo. `realignment_stale` is written and the pawn panel shows the action executed on a later-corrected verdict, with the link to fix by hand. | No automatic writes; little code. |
| D13 | Prevention outside the chat (Q8): `jira:issuePanel` module that calls `check_against_spec` on title and description when the issue is opened, with a cache per issue version. | No unverified dependency on automation, no configuration for the judge. |
| D14 | Teamwork Graph (Q5): time limit at the end of day 1 (10 December). If the repository → PR → issue → pages traversal does not work, `link_map` is built from the identifiers in the payloads (issue keys in PR titles and branches and in commits) and from Jira → Confluence remote links. Spec documents are given by hand and G8 falls. | The schedule is the main risk. |
| D15 | Bitbucket (Q6): check at the end of day 1 that a read-only repository access token reads PRs, comments, commits, diffs and files. If it doesn't read them all, G3 shrinks to the Jira and Confluence sources plus the available commit messages. | Keeps the three sources, commits, diffs and first-contact dates. |
| D16 | Classification with the judge only in the first version. Retrieval takes the most similar candidates by embedding (top-K), and the judge decides the relation with each of them in a single call. No separate router, BM25, reranker or logprobs. The Jev cascade (D4) and the reranker (D5) are added only if the evaluation shows low recall@K or cost and latency above target. | With about 30 decisions the judge alone probably stays within 2 USD and 10 minutes of replay. It removes a provider (Cohere), the constraint of providers with logprobs and several thresholds to tune. |
| D17 | Demo project loaded by the app. During setup the "Load demo project" button creates, with the app's system token, the spec page in the chosen Confluence space and the issues with comments and statuses in the board's Jira project. The Bitbucket history (PRs, comments, commits, diffs) and the README come in as prepared data, with simulated dates. The simulated dates are relative to the day of loading: they all shift by the same whole number of days, so the last one falls 3 days before loading and questions like "what changed since October?" or "what changed in the last two months?" find the changes (deviation D16). The simulated dates of issues, comments and page are stored in an entity property, not in the text. Dates: download cursors always use the real API dates; `occurred_at`, processing order and time zero use the simulated date when there is one, otherwise the real one. The demo project's link map comes from the issue keys in the prepared PR titles and from the page links, and first contact uses it. Loading can be done once a day per installation, and only when there is no board: to reload it, delete the board from the app first. The pipeline really runs on this data, and an issue created afterwards by hand is processed with "Refresh". The `seed.py` script stays for us, to populate the development site with a real repository (video and G8). | The judge runs no scripts and creates no credentials (G1). Simulated dates don't pollute the text that reaches the models. |
| D18 | Spending cap: daily counter of model costs per installation (0.50 USD) and a global cap (2 USD; deviation D22, measured spend about 0.11 USD per full load of a demo board; raised to 5 USD for the judging period, decision of 2026-12-19). Above the cap jobs stop with a message on the board. An email to the author is sent when the day's global spend exceeds half of the cap, so it can be raised by hand. The issue panel only works in the board's project. Estimate, to be measured: a demo project load with baseline and first replay makes about 150 judge calls of about 2,000 tokens each, about 0.3 million tokens, less than 1 USD with a mid-range model; with the measured cost the 2 USD global cap holds about 18 loads a day. | The installation link is public and every installation consumes our credits. A global cap without margin would stop the judges if someone used up the budget. |
| D19 | Domain rules. A superseded decision stays the same pawn with the new text; if the replacement takes it to another tile, the origin slot shows a grey ruin. An abandoned decision itself becomes a ruin. Manual moves leave no ruins. The history comes from the facts. Deleting a tile sends its pawns to the remaining tiles or to "Other", without creating tiles. "Accept" makes the work's version the reference one: a superseded or new one goes back to confirmed with the new text, an abandoned one stays a ruin but leaves the drift; the spec is not touched. | A single version of these rules for the whole document. |
| D20 | Baseline time zero: the date of the most recent version among the specification documents used. The first replay processes events from that date on; earlier ones are discarded. | The timeline starts from the spec the baseline describes. |
| D21 | Spec changes after the baseline: those written by Helmuth with "update the spec" immediately update the decision text (`baseline_updated`); human ones are excluded from pipeline B and don't change the baseline. | No baseline change without human confirmation, and no loop on the app's own writes. |
| D22 | Evaluation with a separate test split: the scenario is split into two thirds for tuning the thresholds and one third for measuring. G2, G3 and the video's number come from the test split. | Thresholds tuned on the same data they are measured on give optimistic numbers. With few drifts the estimate stays noisy, and the report says so. |
| D23 | Permissions. Replay reads use the system token, so the board, the evidence, the Rovo actions, MCP and the issue panel show the scope's content to anyone who can see the Jira project page. Realignment writes (`execute`) use the user's token, so Confluence and Jira apply the permissions of whoever confirms. MCP tokens can only be created with project administration permission. | Filtering every piece of evidence by the viewer's permissions costs one call per piece of evidence; the limit is stated on the app page and in Risks. Writes with the user's token prevent editing pages the user cannot edit. |
| D24 | A new decision (`emerged`) is born only from a committed change (commitment rule) and only if the judge, with a second question, confirms that it is a project decision not covered by the candidates. Otherwise the change is discarded. | Extraction has precision 0.7 (G2): without this filter every wrong extraction without a candidate would become a false drift, beyond the G3 limit. |
| D25 | Confluence access: the manifest also contains a Confluence module (`confluence:spacePage` "Helmuth", with the link to the board), so the installation covers Jira and Confluence. Check at the end of day 1 that the system token reads and writes pages. If it doesn't work, the demo project's spec comes in as a prepared document (like the README) and "update the spec" is not available. | D6 also applies to Confluence: a token comes from the product's installation. Loading the demo project, on the G1 path, writes to Confluence. |
| D26 | Operation during judging: production deploys frozen from 22 December to the end of judging, except fixes for failures; automatic machine restart on the Fly health check; external check every 120 minutes on `GET /health/budget` with an email to the author (deviation D25, so machine and database can suspend); backups with Neon's point-in-time restore, within the free-plan window. | A single process and a single database: we need restore and alerts, not redundancy. |
| D27 | Composable board (user decision of 2026-12-11). Visual reference: three design mockups (`Customizable tile board-html.zip`, `Pawn panel-html.zip`, `Tile editor-html.zip`, kept outside the repository because their texts are in Italian), which replace the earlier prototype `helmuth-prototype.html`; the app's texts are in English. The board has no borders. Each hexagon holds at most 5 pawns: a tile with more decisions grows one hexagon at a time and, if there is no room around it, pushes neighbouring tiles outward. The layout is recomputed in the frontend from each tile's origin (`q`, `r`) and from the pawn slots; the backend stores only the origin. Tiles are moved by dragging them in edit mode (fact `tile_moved`, also as a swap between two tiles), only when looking at today's board. A tile's content does not change after creation. "Fix the link" for first contact is deferred. | It is the final design chosen by the user; computing growth in the frontend avoids a fact for every push and keeps the timeline readable. |
| D28 | Tile sources with search (user decision of 2026-12-11). In the tile editor every group of suggested sources (Confluence pages; Jira epics, components and labels; repository paths) has a search-as-you-type field, with a menu of at most 10 results, a "Browse" button that shows the list without typing, and recognition of pasted links (Confluence page, Jira issue or epic, file or folder of the board's repository). The backend exposes `GET /api/sources/search` (system token for Jira and Confluence, repository token for Bitbucket). The format stored in `sources` does not change and manual entry is still possible. | Typing exact references by hand is slow and error-prone; pasting a link is the natural gesture. |

## Critical User Journeys (CUJs)

### CUJ 1: Create the board and set the baseline

*   **Given**: The app is installed on the Atlassian site. The Bitbucket repository has a spec on Confluence and a README, and the user has a read-only repository access token. There is no board on the site yet.
*   **When**: The user opens Helmuth, links the repository by pasting URL and token, and keeps, deletes or adds tiles starting from the 7 proposed ones. They point to the specification documents (the app proposes the pages linked from the Teamwork Graph) and start the extraction.
*   **Then**: In a few minutes (staying within the overall 15 minutes of G1) the draft board shows the extracted decisions, each with its quote and in the assigned tile, or in "Other". The user accepts, discards or moves the pawns and confirms. From that moment the baseline is set, the link map is saved and the first replay of the history starts.

### CUJ 2: Refresh the board with recent work

*   **Given**: The baseline is set. After the last refresh, Jira comments, PRs or commits were created, or Confluence pages in scope changed.
*   **When**: The user opens the board and presses "Refresh".
*   **Then**: The backend reads from the APIs the events after the last processed one, passes them through the funnel and shows the provisional transitions on the affected pawns, with the "to confirm" mark. Events that contain no decisions produce nothing. An event already processed is not processed twice.

### CUJ 3: Confirm or correct a transition

*   **Given**: There are provisional transitions on the board.
*   **When**: The user opens the panel of a provisional pawn, reads the evidence and the proposed verdict, and chooses "Confirm" or "Correct" (changing state, text or tile).
*   **Then**: The transition becomes `confirmed` or `corrected` and the "to confirm" mark disappears. A correction is saved as a labelled example. If in the meantime a refresh added evidence to the transition, the confirmation is rejected and the panel shows the new version.

### CUJ 4: Realign spec and work

*   **Given**: A decision has a confirmed transition (superseded, abandoned or new).
*   **When**: The user chooses one of the three actions from the panel: update the spec, open a ticket, or accept and record the reason.
*   **Then**: For a decision that comes from a repository file "update the spec" is not there, because the token is read-only: ticket and accept remain. The app shows the preview of the write: the diff of the spec paragraph, the ticket text with the assignee, or the reason to record. Only after confirmation does it write to Confluence or Jira, with the user's permissions (D23), and records the action in the pawn's history. If the page changed after the preview, the app asks for a new preview. Updating the spec changes the decision text without generating a drift (D21). "Accept" writes nothing outside the app: the work's version becomes the reference one (D19).

### CUJ 5: Review the history with the timeline

*   **Given**: The board has transitions over time.
*   **When**: The user drags the slider back or presses play.
*   **Then**: The board shows the state at that moment, including tiles later deleted. Only the pawns that change between one step and the next move, and the board cannot be edited until you go back to today.

### CUJ 6: Prevent drift with Rovo

*   **Given**: The board has a baseline. The Rovo agent "Helmuth" is available on the site.
*   **When**: A user asks Rovo "we want to move to MongoDB, does it conflict with the spec?" or "what changed since October?".
*   **Then**: Rovo calls `check_against_spec` or `get_drift_summary` and answers quoting the contradicted decision, the spec section and the current state.

### CUJ 7: Installation by a Codegeist judge

*   **Given**: A clean Atlassian site of the Codegeist judge, with a Jira project and a Confluence space.
*   **When**: The Codegeist judge installs the app from the link, opens Helmuth in the project and presses "Load demo project" (D17).
*   **Then**: The app creates the spec page and the issues with comments, loads the prepared Bitbucket history, creates the board with the 7 tiles and extracts the baseline. The Codegeist judge confirms the baseline and, after the first replay, sees the drifts without configuring the backend or creating credentials. If they create a new issue and press "Refresh", they see it processed.

### CUJ 8: Create, delete or move a tile, or move a pawn

*   **Given**: Today's board has tiles with pawns and free spaces around them.
*   **When**: The user creates a tile in a free space, deletes a tile, long-presses a tile and drags it to another spot, or drags a pawn to another tile.
*   **Then**: A new tile classifies only from that moment on. Deleting a tile, its pawns go to "Other" and the classifier proposes one of the remaining tiles for each, as a provisional transition; if none fits it stays in "Other" (D19). Moving a tile to a free space gives the tile that origin; onto another tile the two swap; the pawns stay in their tile (D27). Dragging a pawn, the move applies at once and is saved as a labelled example.

### CUJ 9: Contradiction flagged in the issue

*   **Given**: The board has a baseline with the decision "PostgreSQL as primary database".
*   **When**: Someone creates the issue "Migrate orders to MongoDB" and opens it.
*   **Then**: The issue's Helmuth panel (in the board's project, D18) shows "Contradicts: *PostgreSQL as primary database*", with the spec section and the link to the pawn. If there is no contradiction the panel says the issue is consistent with the spec. Reopening the issue without changes does not call the models again.

## Technical Plan (Architecture)

### Components

```text
 Atlassian (site) and Bitbucket (repository token)    Helmuth backend (Python container)
 ┌──────────────────────────────────────┐              ┌──────────────────────────────────────────┐
 │ Forge app (TypeScript)               │  Forge       │ FastAPI                                  │
 │  • Custom UI board (React)           │  Remote      │  auth: FIT check, tenant from            │
 │  • endpoint → remote (no logic)      │ ───────────▶ │        installationId                    │
 │  • rovo:agent + action               │  FIT +       │  api/: board, tiles, decisions,          │
 │    (endpoint → remote)               │  system tok. │        transitions, actions, rovo        │
 └──────────────────────────────────────┘  + user      │  ingest/: Jira, Confluence,              │
          ▲             ▲                  token       │           Bitbucket (token), TWG clients │
          │ writes      │ API reads                    │  pipeline/: A (baseline), B (funnel)     │
          │ (w/ preview)│ (replay)                     │  models/: judge, embeddings (via API)    │
 ┌────────┴─────────────┴───────────────┐              │  demo/: demo project loading             │
 │ Jira · Confluence · Bitbucket · TWG  │ ◀─────────── │  worker: jobs in Postgres, spending cap  │
 └──────────────────────────────────────┘              │  mcp/: MCP server on the same functions  │
                                                       └──────────────┬───────────────────────────┘
                                                                      │
                          OpenRouter / OpenAI-compatible provider ◀───┤──▶ embedding API
                                                                      ▼
                                                       Postgres + pgvector
                                                       (event store, decisions, map, jobs)
```

**Forge app.** It contains no domain logic. The Custom UI calls the backend with `invokeRemote` on an `endpoint` bound to the `remote`. The endpoint has `appSystemToken` (API reads and writes as the app) and `appUserToken` (Teamwork Graph, which runs only as a user) enabled. The Rovo actions point to the same remote. The app is installed only on the site, on Jira and Confluence (D25): Bitbucket is read from the backend with the repository token (D6). The only lifecycle module is `preUninstall`, which notifies the backend before uninstallation so it deletes the site's data (see Non-Functional Requirements). An event after uninstallation does not exist in Forge.

**Authentication and tenant.** Every call carries the Forge Invocation Token (FIT) in the `authorization` header. The backend verifies it with Forge's JWKS keys (issuer `forge/invocation-token`, audience = app id). From the payload it gets installation, site and API base URL. The tenant is the installation: every table has `tenant_id` and every query filters on it. OAuth tokens arrive in the `x-forge-oauth-system` and `x-forge-oauth-user` headers, are opaque and short-lived, and the backend does not store them. The only stored secret is the Bitbucket repository token, encrypted (D6). Background jobs need OAuth tokens only to download: they stay in memory for the duration of the job, and if the process restarts during the download the job asks to press "Refresh" again. Reads use the system token, realignment writes the user's token (D23). Day 1 results: the FIT contains `app.installation.id` (the key the documentation recommends for remote data), `context.siteUrl` and `context.cloudId`; a FIT from the Jira page has `app.apiBaseUrl` and a single context, Jira; the Confluence APIs are called on `https://api.atlassian.com/ex/confluence/<cloudId>`, with the same system token.

**Backend.** A single FastAPI process with a background worker in the same container. Long jobs (baseline extraction, replay) are recorded in a `jobs` table and the worker picks them up with `SELECT … FOR UPDATE SKIP LOCKED`. The UI polls the job state until it is done.

**Postgres.** A single database, with these groups of tables:
- configuration: `tenants`, `boards` (one per installation, tied to a repository), `tiles`;
- documents: `spec_documents`, `chunks` (text, section path, version);
- decisions: `decisions` (current, materialized state, with the embedding used by retrieval);
- event store: `events`, append-only. Each row is a fact (`decision_created`, `transition_proposed`, `evidence_added`, `transition_reviewed`, `tile_created`, `tile_deleted`, `decision_moved`, `first_contact`, `baseline_updated`, `realignment_executed`, `realignment_stale` and the others in the full table of the Detailed Implementation Plan), with a JSON payload and `occurred_at` (date of the original fact) distinct from `recorded_at`;
- ingestion: `raw_events` (raw event from the APIs, unique key `(tenant, source, external_id, version)`), `ingest_cursors` (last processed instant per source);
- graph: `link_map` (edges from the Teamwork Graph and from identifiers in the payloads);
- learning: `labeled_examples`;
- costs: `spend` (daily model spend per installation, D18).

The board state at a step is obtained by replaying `events` in write order up to that step; the same order updates today's state, materialized in `decisions` and `tiles` in the same transaction as every write, so the last timeline step always matches today's board. The original dates (`occurred_at`) serve the per-day bars and the aggregation of a decision's evidence, which sorts them by date.

### Pipeline A flow (baseline)

Summary of the steps; the detailed rules are in "Pipeline A" of the Domain reference, which is authoritative.


1. The UI saves tiles and specification documents and starts the `build_baseline` job.
2. The backend downloads the Confluence pages with the system token and the repository files (README, `docs/**`) with the repository token (D6), and splits them on headings. With the demo project the repository files come from the prepared data (D17).
3. With the user token it traverses the Teamwork Graph and saves `link_map`.
4. The judge extracts the decisions from each chunk as JSON with a fixed schema; a chunk without decisions returns an empty list (D16). A decision whose quote does not appear in the chunk is discarded.
5. The tile is assigned with embedding similarity between the decision and the tile's title, description and sources. In uncertain cases the judge decides, and below threshold the decision goes to "Other".
6. Deduplication merges the high-similarity pairs confirmed by the judge.
7. Decisions enter the draft state. On the user's confirmation the `decision_created` events with `origin: baseline` are written and the `replay` job starts.

### Pipeline B flow (replay)

Summary of the steps; the detailed rules are in "Pipeline B" of the Domain reference, which is authoritative.


1. The `replay` job reads the events after each source's cursor:
   - Jira: issues, comments, status changes and changelog;
   - Confluence: versions of the pages in scope, with paragraph diffs, excluding the specification documents (D21);
   - Bitbucket, with the repository token (D6): PRs with state and comments, commit messages and diffs of dependency and configuration files, with the dates for first contact.

   On the first replay the cursor starts from the baseline's time zero (D20). Replay processes all the `raw_events` not yet processed, from any source, in date order.

   It first downloads everything into `raw_events`, then processes. This way a token that expires during processing does not interrupt reading, and a resumed replay duplicates nothing.
2. Events generated by the app itself (ticket created) are recognised by a marker written by the app and discarded.
3. Normalization, grouping with `link_map`, extraction, retrieval (most similar candidates by embedding), classification with the judge (D16): see "Pipeline B" and "Relation classification" in the Domain reference.
4. Every verdict becomes a `transition_proposed` event with evidence, confidence and `status: provisional`.
5. The cursor advances only at the end of a successful job.

### Model layer

- **Single client**, OpenAI-compatible, with per-tier configuration: `JUDGE_BASE_URL`, `JUDGE_MODEL`, `EMBED_BASE_URL`, `EMBED_MODEL`.
- **Judge.** JSON with a fixed schema for extraction, deduplication confirmation, uncertain tile assignment and relation classification (D16). Text coming from Jira, Confluence and Bitbucket enters the prompts delimited as untrusted data (see Risks).
- **Tuning.** The thresholds for tile assignment, deduplication and new decision live in configuration and are chosen on the dataset's tuning split (D22).
- **Deferred (D16).** Jev with logprobs and the reranker are added only if the evaluation shows they are needed; the rules are in "Jev cascade" of the Domain reference.

### Teamwork Graph in the plan

Teamwork Graph calls run only as a user. With D1 every replay starts from a user action, so the user token is there at every refresh: `link_map` is updated at the start of every replay. The Rovo actions and the MCP server read the saved `link_map`. All Teamwork Graph access is in a single module (`ingest/twg.py`), because the API is in Preview. Day 1 results: the API answers `requestTeamworkGraph` from `@forge/bridge` with the user's token; every query must have an operation name in the form `company_operation` (e.g. `query helmuth_links { … }`); new apps use curated queries or persisted Cypher, not free Cypher; calling it from the backend with the user's token is not documented. The repository → PR → issue → pages traversal remains to be tried (T20): until then the D14 fallback applies.

### Writes to Atlassian

Realignment actions have two calls:
- `preview`: computes the text and returns the preview, without writing;
- `execute`: receives the preview id, writes with the token of the user who confirms (D23) and records `realignment_executed`.

Issues and comments created by the app carry the marker that replay uses to ignore them. Spec pages updated by the app need no marker, because the specification documents are excluded from replay (D21); execution directly writes `baseline_updated`.

### Rovo and MCP

The four actions, all read-only (`get_drift_summary`, `get_decision_history`, `check_against_spec`, `list_pending_transitions`), are backend functions exposed twice (D7):
- as endpoints for the Rovo actions;
- as tools of the MCP server, authenticated with a per-board token.

`check_against_spec` uses the same retrieval and the same judge as pipeline B, but writes no events.

## Domain reference

This section takes from v0 the context and the domain rules that are still valid, corrected according to decisions D1–D26. The Technical Plan and the Detailed Implementation refer here.

### Context: Codegeist 2026

The submission is on 22 December 2026 at 12:00 PST (21:00 in Italy), in the Apps for Software Teams category.

| Item | Detail |
| --- | --- |
| Base requirement | Forge app integrated with at least one of Jira, Confluence, JSM, Bitbucket, Teamwork Graph, Rovo |
| Submission | Installation link for the judges, public demo video under 5 minutes, Devpost form |
| Criteria (20% each) | Technological implementation, design, potential impact, innovation, presentation |
| Targeted bonuses | Rovo/agents (`rovo:agent`, `action`, `rovo:skill`), MCP server, Teamwork Graph integration |
| Optional bonus | Marketplace publication |
| Demo language | English |

In our reading of the rules, the judges reward a working, non-trivial app over a hardcoded demo. Codegeist gives no credits for Forge LLM: LLMs and classification models run on an external backend we provide.

Source: [codegeist2026.devpost.com](https://codegeist2026.devpost.com)

### Tools and environment

**Step zero, before day 1.**

1. Atlassian developer account and free cloud development site with Jira and Confluence.
2. Bitbucket Cloud workspace with the demo project's repository, linked to the Jira site (needed so that issue ↔ PR links show up in the Teamwork Graph), and a read-only repository access token.
3. Forge CLI installed and logged in to the account (`forge login`).

**Development cycle.** `forge create` for the app, `forge deploy` to the development environment, `forge install` on the site, `forge tunnel` to develop locally. The production environment serves the judges (installation link) and the Marketplace.

**Stack.** Custom UI (React) for board, tile editor and pawn panel: according to our assessment of the UI Kit components, pixel graphics and drag and drop cannot be done in UI Kit. Thin Forge resolvers, our backend reached through Forge Remote.

**What the Codegeist rules say about the backend.** The rules ask for an app built on Forge, with a manifest and at least one module, integrated with at least one Atlassian product and installable by the judges through a link, with instructions for every configuration step. They don't require "Runs on Atlassian" status and don't forbid external backends: Forge Remote is allowed. The Marketplace bonus requires the app published or submitted for review (the link to the review ticket is enough). Source: [codegeist2026.devpost.com/rules](https://codegeist2026.devpost.com/rules)

### Glossary

| Term | Meaning |
| --- | --- |
| Project | A Bitbucket repository. One board per repository, and one board per site in the first version. |
| Specification documents | The documents the user gives as the starting point, greenfield or brownfield: Confluence pages or repository files (e.g. README, docs folder). |
| Decision | An atomic, verifiable statement about how the system must be, with the quote it comes from. |
| Suggested sources | Where the user says a part of the project can be found: Confluence pages (also per section), Jira epics, components or labels, Bitbucket repository paths (e.g. src/api/\*\*). They are hints for the classifier, not filters. |
| Biome and pawn set | The look of a tile: one of 8 pixel biomes (grassland, forest, mountain, tundra, desert, lava, sea, swamp) and one of 5 pawn sets (buildings, trees, crystals, boats, towers). |
| Other (`other`) | The bench off the board for decisions that have no tile, for example after a tile is deleted. |
| Tile | A part of the project defined by the user: title, description, biome, pawn set, colour and suggested sources. The board starts with 7 proposed tiles (Architecture, APIs and contracts, Data model, Non-functional, Release and process, Functional scope, Technology). A tile is not edited: it is created or deleted. |
| Baseline | The set of decisions extracted from the specification documents and confirmed by the user. It is the board at time zero, that is at the date of the most recent version of the specification documents used (D20). |
| First contact | The moment a decision first meets the code: the oldest date among the PRs and commits linked to the decision's issues. It is computed deterministically from the link map. |
| Event | A change in Jira, Confluence or Bitbucket read by replay. |
| Change | A group of linked events (comment, PR, closure) that talk about the same modification. |
| Evidence | The fragment of an event (comment, PR, diff) that supports a state change. |
| Link map | Copy in the backend of the Teamwork Graph links within the repository's scope, usable without a logged-in user. |
| Drift | Any decision with a state other than "confirmed" and not accepted with "Accept" (D19). |
| Pawn | The representation of a decision on the board. |
| Transition | The passage of a decision from one state to another, first provisional and then final. |
| Jev | The small, fast model of the cascade, deferred by D16: it answers with a single token among allowed labels, and that token's probability is its confidence. |
| Noul | Question format for Jev with a yes or no answer. |
| Choice of 3 | Question format for Jev with three labels (entails, contradicts, neutral). |
| NLI | Natural Language Inference: deciding whether a text entails, contradicts or says nothing about another. |
| Judge | The LLM that extracts the decisions and classifies the relation between a change and the decisions (D16). The hackathon judges are called "Codegeist judges". |
| Cascade | The sequence of questions to Jev, with escalation to the judge below threshold. Deferred by D16 (see "Jev cascade"). |

### Teamwork Graph

The Teamwork Graph (TWG) exposes "what is linked to what" between issues, pages, PRs and people (API in Preview): we use it so we don't have to rebuild it ourselves, with the D14 fallback if the traversal doesn't work. The text part (extraction, retrieval, NLI) stays ours.

**What it looks like**

- **Objects**: Jira work items, comments, versions and statuses; Confluence pages, comments and spaces; repositories, branches, commits and PRs as "External" types (Bitbucket has no types of its own); users and teams.
- **Typed relations**: issue ↔ PR (with PR state and reviewers), repository → PR, commit ↔ issue, page ↔ issue, Confluence space ↔ Jira space, plus behavioural relations (who created, contributed, reviewed).
- **Querying**: curated queries (typed GraphQL fields, maintained by Atlassian) or persisted Cypher queries (registered once, run by key with parameters). Free Cypher is not available for new apps (to verify on day 1, with D14).
- **Limits**: read-only; no text search, only lookup by identifier and traversal; pages of 25 results; calls always run as the current user, never as the app; API in Preview, subject to change with one month's notice.

**Where we use it**

| Step | What the TWG gives | Effect |
| --- | --- | --- |
| Board scope | repository → PRs → linked issues → Jira space → linked Confluence space → pages linked to the issues | The scope is derived from the repository, without manual configuration, if the traversal works (D14) |
| Event grouping | Comment, PR and issue closure are linked to each other | Events about the same change are grouped before NLI |
| Retrieval | Graph distance between the evidence and the spec section or the issues already tied to a decision | Reranker feature, if added (D16) |
| Commitment level | PR state on the issue ↔ PR edge | Fewer calls to Bitbucket |
| People | Who created, contributed, reviewed | Proposed assignee of realignment tickets |
| Brownfield | Pages linked to the repository's epics | Proposed to the user as specification documents |
| First contact | Issue → PR and issue → commit edges linked to a decision's issues | Date of the first meeting between decision and code, computed without models |

**First contact.** The moment a decision first meets the code, computed without models. From the issues tied to the decision (baseline quotes and evidence gathered by the classifier) a persisted Cypher query follows the `jira_work_item_links_external_pull_request` and `jira_work_item_links_external_commit` edges. First contact is the oldest date among the opening of the PRs and the commits found.

The dates come from the Bitbucket APIs (PR creation date, commit date), because the TWG documentation reports none on External objects. The computation uses the link map in the backend, so it also runs without a logged-in user. The result is a `first_contact` event in the event store, written once per decision, which in the pawn's history marks the boundary between the spec on paper and the spec tested by the code. A decision without linked issues stays without contact until evidence is tied to it. The path is deterministic; the only probabilistic link is the decision → issue tie, which the user confirms or corrects like the other evidence.

**Link map.** TWG calls run only as a user, while actions must also work without a logged-in user. That's why the backend keeps a local copy of the links:

1. **When the board is configured**, with the user present: full traversal of the scope and the map saved in the backend.
2. **At every replay** ("Refresh"), which always starts from a user: incremental update of the map.
3. **In the Rovo actions and the MCP server**: the saved map is used, complemented by the identifiers in the event payload (e.g. the issue key in the PR title).

**Outside the MVP: decisions in the graph.** Connectors import data into the TWG and make it available in Rovo Search, Rovo Chat and agents. Publishing each decision as a "Document" object associated with its issues would make it searchable by Rovo. To be verified.

### Pipeline A: creating the board

The board is born from the specification documents chosen by the user and becomes final only after their review.

1. **Building the board.** The user starts from 7 proposed tiles and keeps them, deletes them or adds others in the empty spaces. For each tile they give title, description and suggested sources: Confluence pages, Jira epics, components or labels, Bitbucket repository paths. Sources are hints, not filters: all the repository's specification documents (Confluence pages, README, docs folder) are processed anyway. It applies to both greenfield and brownfield; in brownfield the app proposes as sources the pages that the Teamwork Graph links to the repository's epics. At the same time, with the user present, the link map is built.
2. **Chunking by structure.** Documents are split on headings. Each chunk keeps the section path (e.g. "Payments › Anti-fraud") and the reference to the document version.
3. **Extraction (LLM via OpenAI-compatible API, D3).** A single pass per chunk returns JSON with a fixed schema with all the decisions; a chunk without decisions returns an empty list, instead of the separate router (D16). Then the tile is assigned by comparing the decision with the tiles' title, description and sources (embeddings), and only the uncertain cases go to the LLM; below threshold the decision goes to "Other" (see Decision schema).
4. **Quote check.** Every decision must carry a text fragment present in the chunk. If the fragment isn't there, the decision is not verifiable and is discarded.
5. **Deduplication.** Embedding of each statement; very similar pairs go to an LLM confirmation and are merged, joining the quotes.
6. **Layout.** In each tile a grid of slots: each decision takes one slot, so no pawn overlaps. The position carries no meaning, because the state is read from the pawn's icon. The slot is assigned once and doesn't change while the pawn stays in the same tile. Each hexagon of the tile holds 5 slots: when the tile is full the grid goes to 10 slots and the tile grows by one hexagon, then to 15, and so on (D27).
7. **Human review.** The user sees the draft board and accepts, discards or recategorises the pawns. On confirmation the baseline is set and the game begins.

RAPTOR stays outside the MVP: its summary nodes merge several decisions and lose atomicity and the quote. The tile → decision hierarchy already covers the same need.

### Pipeline B: refresh

Every event from the three sources goes through the same funnel, from the cheapest step to the most expensive. Events without decisions leave at extraction (step 3), before retrieval and classification.

**Event ingestion**

| Source | How it comes in (D1, D6) | What goes to the normalizer |
| --- | --- | --- |
| Jira | replay on "Refresh": issues created, updated, commented after the cursor | Issue title + what changed: new comment, new description, new status |
| Confluence | replay on "Refresh": new versions of the pages in scope, excluding the specification documents (D21) | Only the paragraphs changed between two versions |
| Bitbucket | replay on "Refresh", with the repository token: PRs created, updated, merged, declined and their comments; commits | PR title and description, commit messages, summary of the dependency and configuration diff |

The first replay, on baseline confirmation, replays the history from time zero (D20) in date order through the same funnel; earlier events are discarded.

**The funnel**

1. **Normalization.** Each event becomes a short, self-contained text, with metadata: source, author, date, issue status, PR merged yes/no, link.
2. **Grouping by link.** With the link map, linked events (comment on an issue, PR that closes it, issue closure) are merged into a single "change" with several pieces of evidence.
3. **Extraction (LLM).** Same JSON schema as pipeline A. A change without decisions returns an empty list and is discarded.
4. **Candidate retrieval.** Embedding similarity on the board's decisions (baseline and new) → top-K (D16).
5. **Relation classification** between the change and each candidate: see the dedicated section.
6. **Provisional transition.** The event is recorded with evidence and confidence, and the pawn changes state provisionally.
7. **Human confirmation.** The board shows the transition as "to confirm" and a user confirms or corrects it: see Human in the loop.

**Cross-cutting rules**

- **Changes to the specification documents (D21).** After the baseline, human edits to the specification documents are not drift and don't change the baseline: replay doesn't read them. The edits written by Helmuth with "update the spec" immediately update the decision text.
- **One decision, several events.** Thanks to grouping, comment, PR and issue closure about the same change accumulate evidence on the same transition, instead of creating three drifts. Events that arrive later attach to the transition already open.
- **No loops.** Replay ignores the issues and comments created by the app, recognised by the `helmuth:generated` marker. Spec pages updated by the app are already excluded by the previous rule.
- **No strong tie to the board.** If the signal is a decision and no candidate exceeds the similarity threshold (embedding cosine), a **new** decision is born, in the first free slot of the assigned tile, but only if the change is committed and the judge confirms it is a project decision not covered (D24).
- **Missing map.** An event on an object the map doesn't know is linked through the identifiers in the payload; on the next user access the map is updated and the event is relinked.
- **New tiles.** A tile created after the baseline classifies only from that moment: decisions already on the board stay where they are, unless the user drags them. Creation is an event (fact `tile_created`), so replay shows when it was born.
- **Deleted tiles.** The tile's pawns go to "Other" and the classifier automatically reassigns them to the remaining tiles, with a provisional transition to confirm (fact `tile_deleted`). No new tiles are created; a pawn without a suitable tile stays in "Other" (D19).
- **Manual moves.** Dragging a pawn to another tile is a human correction (fact `decision_moved`): it applies at once, enters the pawn's history and ends up in the labelled examples that tune the classifier.

### Decision schema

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

- `tileId` is the id of a board tile or `other` (the "Other" bench).
- `origin` is `baseline` or `emerged` (decision born during the work).
- `slot` is the pawn's index in the tile's grid, assigned at creation and fixed while the pawn stays in the same tile.
- **Tile**: `id`, `title`, `description`, `biome`, `pawnSet`, `color`, `sources` (confluence, jira, bitbucket), `slot` (position on the hex grid), `createdAt`, `deletedAt`.
- The event store facts are in the table "Event store: fact types" of the Detailed Implementation.

**Decision states:** `confirmed`, `challenged` (under discussion), `superseded`, `abandoned`, `new`.

**Transition status:** `provisional` until the user answers, then `confirmed` or `corrected`.

### Relation classification

The relation between a new signal and a board decision is decided by the judge plus a rule on the metadata (D16).

The approach comes from FEVER-style fact-checking (a fact verification dataset where every claim is compared with evidence): the decision is the claim, the event is the evidence, the verdict is an inference (NLI) between the two.

**Classification, for each change with its top-K candidates**

1. **Judge (one call per change).** For each candidate it returns, as JSON with a fixed schema: NLI (entails, contradicts, neutral), whether it adds details without changing the decision (only if it entails), whether it proposes a different solution (only if it contradicts), rationale and confidence. Neutral pairs are discarded. The confidence declared by the judge is shown in the panel and sorts the transitions to confirm, but it decides nothing: the only thresholds use embedding similarity, for the argument of Alternative F.
2. **Commitment (rule, no model):** issue with a status in the Done category (which includes Done and Won't Do), merged PR, published page = committed. Comment, open PR and any other status = proposal.

**Resulting labels**

| NLI | Alternative | Commitment | Relation | Effect on the pawn |
| --- | --- | --- | --- | --- |
| Entails | — | — | confirms | stays confirmed, the evidence is added |
| Entails + detail | — | — | details | stays confirmed, no drift |
| Contradicts | yes or no | proposal | challenges | under discussion |
| Contradicts | yes | committed | supersedes | superseded: the same pawn takes the new text and leaves a ruin in the origin slot (D19) |
| Contradicts | no | committed | abandons | abandoned |
| Neutral | — | — | unrelated | no effect |

**Aggregation.** A decision's state depends on the whole set of evidence, not on the last piece: a challenge followed by a merged PR that proposes an alternative leads to superseded (without an alternative, to abandoned, as in the table), and a discussion closed without changes goes back to confirmed.

**Precautions**

- The signal passed to the judge includes the minimum context: issue title and previous comment.
- Demo data in English, never raw diffs.

### Jev cascade (deferred, D16)

If the evaluation shows that the judge alone costs too much or is slow, classification becomes a cascade of simple questions to Jev, with the judge only on uncertain cases:

1. **NLI (Jev, Choice of 3):** does the signal entail, contradict or say nothing about the decision? Neutral pairs are discarded.
2. **Detail (Jev, Noul),** only if it entails: "does it add details without changing the decision?".
3. **Alternative (Jev, Noul),** only if it contradicts: "does it propose a different solution?".
4. **Commitment:** the same rule above.
5. **Escalation:** if a Jev answer has confidence below threshold, the pair goes to the judge.

As far as we know Jev has no published results in Italian, and it might struggle on long texts (to measure on the dataset). Its confidence (D4) allows selective prediction, with thresholds tuned on the dataset's tuning split.

### Human in the loop

State changes apply at once but stay provisional: they become final only after the user's confirmation.

1. **Provisional application.** Pipeline B records the transition with `status: provisional` and the board shows it at once, with a visual "to confirm" mark.
2. **Signalling.** At the top of the board the "N to confirm" counter filters the provisional transitions, and Rovo lists them with `list_pending_transitions`. There are no external notifications (D8).
3. **Review.** For each transition the user sees the decision, the evidence and the proposed verdict, and chooses:
   - **Confirm**: the transition becomes `confirmed` and the decision's new state becomes final.
   - **Correct**: the user changes state, text or tile ("what I actually meant here is this"); the transition becomes `corrected` with the user's version.
4. **Labelled examples.** Corrections are saved as labelled examples: they serve to tune the thresholds and, later, as few-shot examples for the LLM.

Realignment actions (update the spec, open a ticket, accept and record) are separate from confirmation and start only on final transitions and from the board (D7). Every write to Confluence or Jira shows a preview first and asks for confirmation. "Accept" writes nothing outside the app: a superseded or new decision goes back to confirmed with the new text, an abandoned one stays a ruin but leaves the drift (D19).

**Linked people.** The people linked to the change in the link map (who created the issue, wrote the comment, opened or reviewed the PR) serve as proposed assignees of realignment tickets.

### Board and UX

**Costs and limits (T29, D18, D22).** In the initial wizard and in the board banner the "Costs and limits" button explains that Helmuth is free and that the author pays for models and servers, shows the two caps read from `budget` (per site and for all sites), the reset at midnight UTC, the indicative cost of a full load (about 0.11 USD, measured) and the site's spend today ("0.12 of 0.50 USD used today"). When a cap is reached, the banner, the wizard and the baseline review say which cap ran out, at what time it restarts (midnight UTC with local time) and that work already done is not lost, both for a stopped job and for a request rejected with 429.

The board is a Forge Custom UI (React) that reads a single JSON of decisions and events; the guiding principle is that only what changed moves. Visual reference (D27): the design mockups `Customizable tile board-html.zip` (board), `Pawn panel-html.zip` and `Tile editor-html.zip` (kept outside the repository), with the texts translated into English. The old prototype `helmuth-prototype.html` stays only as history, also outside the repository. From the designs we reproduce values and behaviours, not the code; the "Try the growth" box of the board design only serves the design demo and does not go into the app.

**Shape.** Flat-top honeycomb hexagons, on a borderless plane with a dotted background: drag the background to move around, with "−", "+" and "Fit" at the bottom right. It starts from 7 proposed tiles, with Architecture in the centre; around the tiles there are always dashed spaces with "+" to create new ones. Hovering over a tile lifts it and shows on the bottom side the X to delete it (with confirmation: "its N pawns move to Other and are then reclassified") and the gear to open its card. Long-pressing a tile enters edit mode: tiles wiggle and are dragged onto a free space or onto another tile to swap them; a bar at the top explains it, with "Done". Decisions without a tile sit on the "Other" bench below the board. The board is edited only at today: going back in the timeline shows how it was, including tiles later deleted or moved (D27).

**Positions.** Inside each tile the pawns sit on a grid of slots and never overlap: each hexagon holds at most 5. The position says nothing: the state is read from the icon. A new or replacing decision takes the first free slot of its tile; if it changes tile, the pawn moves to the first free slot of that one. When a tile has more decisions than its hexagons, it grows by one hexagon toward the free space that keeps it most compact; if there is no space around it, it pushes the neighbouring tiles outward, in the direction that moves the fewest hexagons. The layout is recomputed at every opening from the tiles' origins (D27). Above each tile a label with title and a "drift/total" counter, framed in the biome's colour.

**Colour.** Each tile is a pixel biome with its pawn set (5×5 sprites with outline), in a colour chosen from a restricted palette (ink, ivory, midnight blue, fir green, violet). Terracotta stays reserved for drift: dashed frame on provisional pawns, blinking pixel on those under discussion or new, grey ruin where a decision was abandoned or in the origin slot of a superseded one that changed tile (D19). A weather layer (clouds, then rain) says how much drift there is in the tile. In the header the legend shows the pawns of the five states and the weather.

| State | Pawn look |
| --- | --- |
| Confirmed | set sprite in the tile's colour |
| Under discussion | sprite with a blinking accent pixel |
| Superseded | the same pawn with accent border and new text; grey ruin in the origin slot if it changed tile (D19) |
| Abandoned | grey ruin, always clickable; without accent if accepted (D19) |
| New | sprite with accent border and blinking pixel |
| Provisional | same look as the state, plus a dashed "to confirm" frame |

**Timeline.** At the bottom a slider with one step for every event store fact (D9), from time zero (D20), per-day bars (how many changes) and a play button that replays the game. Below, a line says whether you are looking at today (editable) or the past (read-only). Next to "Refresh" the board shows the date of the last refresh.

**Side panel.** To the right of the board. With no selection it shows the "Your board" guide (how tiles are created, deleted and moved, how many decisions a hexagon holds) and the list of changes made to the board today. Clicking a pawn shows the pawn panel; clicking a tile's gear or a "+" shows the tile editor.

**Rovo agent.** Answers in chat questions like "what changed compared to the spec since October?" with read-only actions on the same data as the board (see Rovo agent and MCP server).

**Style.** Ivory background, 1 px anthracite lines, terracotta accent, sans for the interface and monospace for dates and counters, short animations only on the pawns that change. Dark theme to be added. Waits have an 8-bit block bar, with the pixel font Press Start 2P (in the app package) and a sprite pawn that advances above the bar: the bar says the current phase and shows a percentage only when the backend provides one (jobs); when the board opens the phases are "Connecting to Jira", "Reaching the backend" and "Reading the board", and after 2 seconds in the second one the label becomes "Still waking the backend…" (T23).

**Tile editor.** Two modes. New tile: title, description (used by the classifier), biome, pawn set, pawn colour (terracotta stays reserved for drift) and suggested sources (Confluence pages, Jira references by epic, component or label, Bitbucket paths), with preview; "Create the tile" and "Cancel", and the note that only new decisions can end up in the tile. Existing tile: the same card read-only, with the explanation that tiles are not edited after creation and the button to delete it.

**Pawn panel.** Window with the header in the colour of the tile's biome (tile, and any "origin tile → tile", biome and set, state, "To confirm"): text in the spec, today's text, "How it changed, with sources" history where each step carries its sources (Confluence page with section, Jira issue, PR); for a provisional reclassification the question "Moved automatically to X. Is that right?" with "Confirm" or the choice of another tile; "Move to another tile" as the keyboard alternative to dragging; the three realignment actions; the "First contact" section (date, days after the spec or "born in the work", first PR or first commit touching it, and the decision → issue → PR or commit path with the provenance of each link). "Fix the link" is deferred (D27).

### Rovo agent and MCP server

Helmuth's capabilities are exposed as reusable, read-only Rovo actions (D7), which other agents can call too; the MCP server exposes the same functions to external agents. Confirmations and realignments stay on the board.

**The pieces**

- **Action** (Forge module `action`, deviation D15): a function with a name and a plain-text description, which the agent reads to decide when to use it. With Forge Remote the action points to an endpoint of our backend, without duplicating the logic.
- **Agent** (`rovo:agent`): "Helmuth", defined by a prompt and the list of actions.
- **MCP server**: same functions, for Claude, Cursor and other external agents, authenticated with a per-board token (D7).

**Actions**

| Action | Type | What it is for |
| --- | --- | --- |
| `get_drift_summary` | GET | Drift per tile and main changes since a given date |
| `get_decision_history` | GET | History of a decision's facts, with the evidence |
| `check_against_spec` | GET | Given any text, says whether it contradicts a spec decision and which one |
| `list_pending_transitions` | GET | Provisional transitions to confirm, with the link to the board |

**`check_against_spec` is the most reusable action.** A code review agent, a triage agent or Rovo itself while someone writes an issue can ask whether a proposal contradicts the spec. Example: "we are moving to MongoDB" → "contradicts *PostgreSQL as primary database*, spec v1, Data section".

**Working without a user.** The actions read the event store and the link map in the backend, so they don't depend on Teamwork Graph calls at the moment they are invoked. They show the scope's content without filtering by the asker's permissions (D23); MCP shows it to any agent that has the token.

**Known limit.** Agents started by automation rules don't invoke CREATE, UPDATE, DELETE and TRIGGER actions (from the Rovo documentation; to recheck on day 1). Our actions are all GET, but prevention outside the chat goes through the issue panel anyway (D13), which requires no automation to be configured.

### Evaluation

The demo project is also the evaluation dataset: a fake repository, in English, with planted drifts whose ground truth we know.

- **Dataset.** A spec (Confluence + README), 30–40 Jira issues with comments and status changes, 10–15 PRs. Inside, 10–15 planted drifts of every kind (challenge → `challenges`, replacement → `supersedes`, abandonment → `abandons`, new decision → decision with `origin: emerged`, tile change → `supersedes` with a new tile) and a share of noisy events without decisions. We write it ourselves in a scenario file; the app loads it with "Load demo project" (D17), and the `seed.py` script uses it for our development site.
- **Split (D22).** Two thirds of the drifts and annotated decisions serve to tune the thresholds, one third to measure. The thresholds are fixed before measuring. G2, G3 and the video's number come from the test split; with few drifts the estimate is noisy, and the report shows the counts.
- **Per-stage metrics.** Extraction (which also acts as router, D16): recall (lost decisions are not recovered) and precision against the annotated decisions. Retrieval: recall@K of the right candidate. Relation: accuracy and confusion matrix on the 6 labels. End-to-end: precision and recall of the drifts on the board.
- **Cost and latency.** Cost and latency per event of the judge alone, compared with the Non-Functional Requirements target: they decide whether to add the Jev cascade or the reranker (D16). If the cascade is added, it is compared with the judge alone on accuracy, cost and latency.
- **Tuning.** Thresholds for tile assignment, deduplication and new decision chosen on the tuning split.

## Risks

Single risk register: product and schedule risks, and the plan's technical ones (last rows).

| Risk | Effect | Countermeasure |
| --- | --- | --- |
| Scope too large for 13 days | Incomplete app at submission | Fixed build order; skill and connector only after submission; scope cut with checkpoint on 16 December (D11) |
| False drift alarms | The user stops trusting the board | Commitment rule, grouping by link, tuned thresholds, human confirmation |
| Teamwork Graph access or missing queries | Scope and grouping to redo by hand, bonus lost | Check by the end of day 1; fallback on payload identifiers and Jira remote links (D14) |
| TWG callable only as a user | Rovo actions and MCP without context data | Link map in the backend, updated at every replay |
| TWG API in Preview | Schemas changing during development | Curated queries where possible; access isolated in a single module |
| Data leaving Atlassian for the backend | Privacy and Marketplace objections | Send only normalized texts; declare it on the app page |
| Models on long or non-English texts | Wrong classifications | Normalizer that shortens, demo in English |
| Manipulated text in the sources (prompt injection) | A comment, a PR or a page contains instructions that push the judge to a wrong verdict, or to write hostile text in a realignment preview | Source text enters the prompts delimited as untrusted data, with the instruction not to execute it; JSON-only output with a schema; the prompt templates keep instructions separate from the evidence text, and a test checks it; previews mark the generated text and every write requires human confirmation |
| Secrets in configuration files | A configuration diff contains passwords, tokens or internal addresses, which would reach the model providers | From configuration files only the names of the changed keys are summarized, never the values; from dependency manifests only package names and versions |
| Content visible beyond permissions | Whoever sees the project page sees evidence from pages and issues they couldn't open; MCP shows it to an external agent | Limit declared on the app page (D23); MCP tokens only for project administrators; writes use the user's token |
| Manual spec fixes ignored | A team that fixes the spec by hand keeps seeing the drift | First-version limit (D21): the drift is closed with "Accept", and the new baseline is redone by hand |
| Stored repository token | A database theft exposes read access to the repository | Read-only token, encrypted with a key outside the database, deleted with the board or on uninstall (see Non-Functional Requirements) |
| Model spend on public installations | Someone installs several times and uses up the global cap, and the judges find jobs stopped | Per-installation cap, one demo load per day per installation, global cap with an estimated margin of about 50 loads and an email to the author at half the cap (D18) |
| The board eats the days | Weak backend | Layered board: static, then panel, then slider, animations last |
| External backend via Forge Remote | The app doesn't get "Runs on Atlassian" status; if the backend goes down during judging the app doesn't work | The Codegeist rules don't require "Runs on Atlassian" and the Marketplace bonus also accepts apps in review. Multi-tenant backend without manual configuration; automatic restart, alert to the author, frozen deploys and backups during judging (D26); egress and data declared on the app page |
| Confluence access from the installation | The system token doesn't read or write Confluence, and loading the demo project fails | Confluence module in the manifest and check at the end of day 1; fallback with the demo spec as a prepared document (D25) |
| Bitbucket access | The repository token doesn't read everything needed (PRs, comments, commits, diffs, files) | Check by the end of day 1 (D15); the judges' demo project doesn't depend on Bitbucket (D17) |
| Classification on user-created tiles | Decisions in the wrong tile | Mandatory tile description, sources as hints, threshold toward "Other", correction by dragging saved as a labelled example |
| Installation by the judges | The link doesn't work in their environment: the first stage of judging is pass or fail | "Load demo project" button (D17) and instructions for every configuration step, as the rules ask; full test on a clean site before submission |
| Prepared demo project | The prepared Bitbucket data can look like a hardcoded demo, and on the judge's site the Teamwork Graph doesn't see it | The pipeline really runs on the data; an issue created by hand is processed live; the video uses our site with a real repository (D17) |
| Token lifetime | Forge Remote OAuth tokens are short-lived and the download can outlast them | Replay downloads first and processes afterwards (step 1 of pipeline B). If the download alone outlasts the token, the job stops and the UI asks to press "Refresh" again: the cursor doesn't advance, and the next replay restarts from the same point without duplicates thanks to the unique key of `raw_events` |
| Cost or latency of the judge alone | Replay exceeds 2 USD or 10 minutes | The evaluation measures it; if it happens the Jev cascade is added (D4, D16) |
| Single container | API, worker and MCP server share a process, and a heavy replay slows the UI | Acceptable for a demo repository; the worker is split off if replay duration exceeds the Non-Functional Requirements target |

## Alternatives Considered

The alternatives come from three sources: the choices discarded in v0, the options presented in this draft for D1–D5, and those assessed in the 9 December review for D6, D10, D16 and D17. The reasons are the trade-offs considered at the time of the choice.

### Alternative A: Live Forge triggers on all sources (against D1)

*   **Pro**: Live proof in the video, real notification to linked people, complete product.
*   **Con**: Triggers run without a user, so the link map must work from the start without a user token. Deduplication between replay and live and exclusion of the app's events are needed. Bitbucket would need a separate installation on the workspace (Q6, see Alternative N). It is the piece that costs the most days.
*   **Reason for Rejection**: cost in days too high with 13 days left, and risk tied to Q6 on the critical path. The "Refresh" button still shows a real effect when a judge creates an issue.

### Alternative B: Replay plus live triggers on Jira only (against D1)

*   **Pro**: Live proof via Jira at about half the cost, Q6 stays off the live path.
*   **Con**: Asymmetric behaviour: a PR has no effect until someone presses "Refresh". Trigger code to extend later.
*   **Reason for Rejection**: two ingestion paths to maintain for a gain limited to the demo.

### Alternative C: Serverless TypeScript backend on Vercel (against D2)

*   **Pro**: A single language and types shared with Forge, no server to keep running.
*   **Con**: Functions have duration limits, so the replay must be split into idempotent steps with a queue or a workflow. Evaluation and tuning are awkward in TypeScript.
*   **Reason for Rejection**: replaying a whole history fits better in a long-running process, and evaluation with known ground truth is faster in Python.

### Alternative D: TypeScript backend in a container (against D2)

*   **Pro**: A single language with Forge, replay in a long-running process.
*   **Con**: Server to keep running as in D2, but evaluation in TypeScript.
*   **Reason for Rejection**: it takes the container's operational downside without the advantage of the Python ecosystem for evaluation.

### Alternative E: Jev confidence by voting over several samples (against D4)

*   **Pro**: Works with any model and provider.
*   **Con**: Cost and latency multiplied by N on every question. The confidence has few possible values, so tuning is coarse. An overconfident model can vote unanimously even when wrong.
*   **Reason for Rejection**: selective prediction requires a continuous confidence, and the N-fold replay cost weighs on the budget.

### Alternative F: Self-declared Jev confidence (against D4)

*   **Pro**: The simplest and cheapest solution.
*   **Con**: LLM-declared confidences tend to be poorly calibrated and clustered on few values, so tuned thresholds don't hold.
*   **Reason for Rejection**: it makes the cascade useless, because escalation can't tell the uncertain cases apart.

### Alternative G: Local embeddings and reranker on CPU (against D5)

*   **Pro**: No extra provider, no per-call cost, data stays in the backend, deterministic results.
*   **Con**: According to unmeasured estimates: an image of several GB, about 2 GB of RAM, slow cold start, hundreds of milliseconds per candidate on the reranker.
*   **Reason for Rejection**: container weight and cold start put the judges' installation at risk.

### Alternative H: Retrieval with BM25, fusion and reranker from the start (against D16)

*   **Pro**: Less risk of missing the right candidate, which creates duplicate "new" decisions, i.e. false drifts.
*   **Con**: One more provider (Cohere), a text index to maintain and weights to tune, for about 30 decisions.
*   **Reason for Rejection**: With about 30 decisions a wider embedding top-K covers the same risk; the reranker comes back if the evaluation shows low recall@K (D16). It was the first draft's choice.

### Alternative I: Forge LLM instead of the external backend (from v0)

*   **Pro**: No backend to host, possible "Runs on Atlassian" status.
*   **Con**: Codegeist gives no credits for Forge LLM. According to our assessment: few models, no logprobs, no control over embeddings and reranker.
*   **Reason for Rejection**: costs without credits and a model pipeline not feasible inside Forge.

### Alternative J: UI Kit instead of Custom UI (from v0)

*   **Pro**: Look consistent with Atlassian, less interface code.
*   **Con**: According to our assessment of the available components, it doesn't allow pixel graphics, hexagons, drag and drop or the timeline animations.
*   **Reason for Rejection**: the board is the strong point on the Design criterion, and UI Kit doesn't make it possible.

### Alternative K: RAPTOR to summarize the decisions (from v0)

*   **Pro**: Ready-made hierarchical structure, multi-level retrieval.
*   **Con**: The summary nodes merge several decisions and lose atomicity and the quote.
*   **Reason for Rejection**: a decision without a quote cannot be verified. The tile → decision hierarchy already covers the same need.

### Alternative L: Jev cascade from the start (against D16)

*   **Pro**: Lower cost and latency per pair, and a continuous confidence (D4) for selective prediction.
*   **Con**: It ties us to providers that return logprobs, adds four prompts and two thresholds to tune, and the judge alone probably already fits the replay budget.
*   **Reason for Rejection**: It is a cost optimization before having measured the cost; it is added if the evaluation justifies it (D16). It was the first draft's choice.

### Alternative M: State tables with an audit log instead of the event store

*   **Pro**: Simpler schema, no projection to maintain.
*   **Con**: The state at a past instant can only be rebuilt from the log, which effectively becomes an event store written on the side.
*   **Reason for Rejection**: The timeline (G5, D9) replays the board at any step, and replaying the sources already produces facts in date order: the event store matches what the timeline shows.

### Alternative N: Second installation on the Bitbucket workspace with an hourly trigger (against D6)

*   **Pro**: No token to ask the user for; the trigger reads Bitbucket even when nobody opens the board.
*   **Con**: The backend doesn't know whether site and workspace belong to the same customer, so a pairing step is needed to prevent a site from linking someone else's repository. README and `docs/**` can't be read from Jira. PR data arrives with an estimated delay of up to an hour, against the 15 minutes of G1. A repository created after installation is not registered.
*   **Reason for Rejection**: the repository token solves ownership, file reading and delay with a single ingestion path.

### Alternative O: The Codegeist judge links a public example repository (against D17)

*   **Pro**: Real data on all three sources, Teamwork Graph included; no prepared data in the backend.
*   **Con**: The judge must create a Bitbucket token, and issues and page must still be created on their site; more steps and more credentials, against the 15 minutes of G1.
*   **Reason for Rejection**: G1 is the first stage of judging, pass or fail: what matters is removing steps for the judge.

### Alternative P: Serverless backend that shuts down when not needed (against D10)

*   **Pro**: Almost zero cost when nobody uses the app.
*   **Con**: Cold start on the judges' first call, function duration limits for replay and demo loading, and in-memory tokens not available between invocations.
*   **Reason for Rejection**: Replay is a long-running process that keeps the tokens in memory (D2), and the judges' first impression must not wait for a cold start.

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Security and privacy.**
    *   Every call from the Forge app is verified with the FIT, and every query filters by `tenant_id`.
    *   Forge OAuth tokens are never stored. MCP tokens are stored only as SHA-256 hashes.
    *   The Bitbucket repository token (D6) is read-only, stored encrypted with a key kept outside the database (container secret), never appears in API responses, and is deleted when the board is deleted or the app is uninstalled.
    *   The backend and the model providers receive only normalized texts and spec chunks, never raw diffs; from configuration files only the names of the changed keys. OpenRouter routing is configured to exclude providers that retain or use the data (routing parameter verified on day 1).
    *   Permissions (D23): reads show the scope's content to whoever sees the project page, and the app page states it; writes use the user's token; MCP tokens are created only with project administration permission.
    *   Source text enters the prompts as untrusted data (see Risks, prompt injection).
    *   When the app is uninstalled the backend deletes all the site's data (boards, events, documents, tokens). Deletion starts from the `preUninstall` module (deviation D2): the notice reaches the backend before uninstallation, with a valid FIT, and doesn't block it; if the backend doesn't answer at that moment, the data remains. As a safety net the backend can delete the data of sites that haven't called it for 30 days (`PURGE_INACTIVE_ENABLED`, off; reassessed in T19). A project administrator can delete the board and its data from the app at any time.
    *   The backend stores Atlassian account ids (authors, actors, assignees): it periodically reports them to Atlassian's personal data reporting API and deletes or anonymizes those of closed accounts.
    *   The app page declares the egress (backend, OpenRouter, embedding provider) and the data retained.
*   **Cost and latency.** Target: replay of the full demo project under 10 minutes, and model cost of the replay under 2 USD. The evaluation report measures cost and latency per event. Daily spending cap per installation and global cap (D18).
*   **Availability during judging.** The container suspends when it receives no requests and wakes on the first one, with a few seconds of wait (deviation D22); Fly restarts it if the health check fails. An external uptime service checks `GET /health/budget` every 120 minutes until the end of judging and emails the author if the backend doesn't answer or if the day's spend exceeds half the cap (deviation D25). A more frequent check would keep machine and database always on. Frozen deploys and backups as in D26.
*   **Scale limits.** Designed for one board per site, up to about 500 decisions and 10,000 events per board (estimates, not measured). Beyond that a vector index, a separate worker and more machines are needed; the first version doesn't provide them.
*   **Release.** Forge environment `development` for development, `production` for the judges. Backend with two Fly apps (`helmuth-dev`, `helmuth-prod`) and two Neon branches. Alembic migrations are applied before the deploy, and rollback is `alembic downgrade -1` plus deploying the previous image.

## Appendix: Codegeist strategy

This appendix is not part of the specification: it serves the submission and the video.

### Judge's reading

The author's self-assessment, not verified: if delivered working, the project is worth about 8/10 on the Codegeist criteria; the main risk is time, not the idea.

| Criterion (20% each) | Score | Strong point, if delivered | Risk |
| --- | --- | --- | --- |
| Technological implementation | 8 | Real pipeline on three sources, NLI with the judge, TWG on the critical path, evaluation with known ground truth on data not used for tuning | Synthetic data and external backend can look like a prepared demo |
| Design | 9 | Visual board, different from the Atlassian apps we know | Polish in the Custom UI, dark theme, consistency with the Atlassian interface |
| Potential impact | 7 | Documentation that goes stale: a widespread problem in software teams | Audience to make sharp; an initial spec is needed to start |
| Innovation | 8 | Drift at the level of the single decision, visual population dynamics, prevention via Rovo | NLI must be explained in one sentence |
| Presentation | 8 | The play button lends itself to the video | Five minutes for problem, demo and tech |

**Moves to raise the scores**

1. **Live proof in the video**: an issue commented or a PR opened during the recording, then "Refresh" and the pawn changing state.
2. **A character and a number**: the tech lead who reopens the spec after three months; "X decisions out of N were no longer true", from the evaluation on the demo project, said in the video as a figure from a synthetic project.
3. **Essential Teamwork Graph**: scope and event grouping derived from the graph on our development site, shown in the video (G8).
4. **Closing on prevention**: `check_against_spec` called by Rovo while someone writes an issue.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

Monorepo with five folders: `forge-app/` (TypeScript), `backend/` (Python), `demo/` (`seed.py` script for our development site), `eval/` (evaluation), `fixtures/` (cases shared between the Python and TypeScript tests). Libraries and tools:
*   **Python:** 3.12 with `uv`; `backend/` is an installable package (`helmuth`, built with `hatchling`). FastAPI with `uvicorn`, SQLAlchemy Core (async engine) with Alembic, `psycopg[binary]` 3, `pgvector`, `pydantic` v2 and `pydantic-settings`, `httpx`, `openai` SDK, `pyjwt[crypto]`, `cryptography` (Fernet), `pyyaml`, official MCP package `mcp`. Tools: `pytest`, `pytest-asyncio`, `pytest-cov`, `testcontainers[postgres]`, `ruff`, `mypy`. Versions are pinned in `uv.lock`.
*   **Frontend:** Vite, React 18, TypeScript, `@forge/bridge`, `vitest`, `@testing-library/react`, `eslint`, `openapi-typescript`. Drag and drop uses native HTML5 drag and drop, without libraries. Versions are pinned in `package-lock.json`.
*   **`demo/` and `eval/`** have no project of their own: they are run from `backend/` with `uv run python ../demo/seed.py` and `uv run python ../eval/run_eval.py`, and import the `helmuth` package.

Errors from all APIs have the shape `{"error": <code>, "message": <text>, "detail": <object or null>}`. The client decides on the `error` field, not only on the HTTP status. `detail` carries the data needed to resume: for `stale_seq` the updated transition, in the same shape as `GET /api/transitions/pending`; for `validation_error` the list of invalid fields; otherwise it is `null`. A FastAPI exception handler also converts pydantic validation errors and unhandled exceptions to this shape.

| Status | `error` | When |
| :----- | :------ | :--- |
| 400 | `invalid_repo_token` | the repository token doesn't read the given repository (`setup/repository/verify`, `setup/board`) |
| 401 | `invalid_fit`, `invalid_mcp_token` | invalid or revoked FIT or MCP token |
| 403 | `forbidden` | missing permission (creating or revoking MCP tokens and `DELETE /api/board` without `ADMINISTER_PROJECTS`, write rejected by Confluence or Jira) |
| 404 | `not_found`, `no_board` | object missing or of another tenant; endpoint that requires a board when there isn't one |
| 409 | `board_exists` | second board for the same installation |
| 409 | `stale_seq` | confirmation on a transition that changed after the user saw it |
| 409 | `stale_page_version` | Confluence page changed after the preview |
| 409 | `invalid_state` | operation not allowed in the current state: baseline review on an already active board, review of a transition that is not the last of its decision, preview on a still provisional transition, `execute` on an `executed` or `discarded` preview (on `external_done` execution completes the facts without writing outside again), `refresh` on a draft board |
| 409 | `position_taken` | new tile in an already occupied position |
| 409 | `action_unavailable` | realignment action not available for the decision (table in file 34) |
| 422 | `validation_error` | invalid body or parameters, including a tile off the plane (hex distance from the centre greater than 12; the plane has no visible borders, the limit only prevents absurd values: D27) |
| 429 | `budget_exceeded` | spending cap reached (D18); `detail.limit` says which: `tenant` (the site) or `global` (all sites), T29 |
| 429 | `demo_daily_limit` | second demo load on the same UTC day |
| 500 | `internal_error` | unexpected error; the text contains no request data |
| 502 | `upstream_error` | Jira, Confluence, Bitbucket or the model provider answered with an error after the planned retries |

These check the spending cap before starting, and answer 429 `budget_exceeded` if it is reached: `POST /api/setup/demo`, `POST /api/baseline/extract`, `POST /api/refresh`, `POST /api/realign/preview` with `kind: update_spec`, `GET /api/issue-check`, the Rovo action and the MCP function `check_against_spec`. Reads without models don't check it. Embeddings recomputed after a review or an execution (`refresh_embeddings`) are charged but not checked beforehand, because the write has already happened.

In synchronous requests (`update_spec` preview, `issue-check`, Rovo and MCP `check_against_spec`) model calls make at most one retry and have an overall deadline of 12 seconds (deviation D3: from the page a response after 10 seconds arrives, one after 20 doesn't), below the Forge Remote timeout: beyond that, the API answers 502 `upstream_error`. The longer policy of file 24 applies only in jobs.

A "Refresh" or an extraction with a job of the same kind already running is not an error: it answers 200 with the id of the running job.

Shared types go through the OpenAPI schema that FastAPI generates. The UI derives the TypeScript types from it with `openapi-typescript`, and the generated files are versioned.

### Event store: fact types

Every row of `events` has `id` (UUID), `seq` (increasing integer per board, the timeline's total order: `eventstore.append` takes it with `UPDATE boards SET last_seq = last_seq + n … RETURNING last_seq` in the same transaction, which locks the board row and queues concurrent writes), `tenant_id`, `board_id`, `type`, `decision_id` (may be null), `occurred_at`, `recorded_at`, `payload` (JSON), `actor` (`system` or the Atlassian user id).

- `occurred_at` is the date of the original fact for facts born from a source event (`transition_proposed`, `evidence_added`, `evidence_attached`, `decision_created` with `origin: emerged`, `first_contact`): for a change with several events it is the date of the change's most recent event. Facts written before confirmation (`board_created`, draft `tile_created`) have `occurred_at = recorded_at`, because `time_zero` doesn't exist yet; `decision_created` with `origin: baseline` and `baseline_confirmed` have `occurred_at = time_zero`. The timeline starts from `baseline_confirmed`: `projection.steps` gathers the facts with `seq` up to that of `baseline_confirmed` into a single step 0, dated `time_zero`, so the per-day bars start from time zero. For facts born from an action in the app after the baseline (reviews, moves, tiles, realignments) `recorded_at` applies.
- The timeline follows `seq`, the write order, which is the same order today's projection is updated in: the last step always matches today's board. The per-day bars group the steps by `occurred_at`. The first replay writes the historical facts in `occurred_at` order, so for the history the two orders match.
- A transition's id is the `id` of the `transition_proposed` event. A transition is "open" until it has a `transition_reviewed`. A decision has at most one open transition: new evidence on the same decision updates it with `evidence_added`.
- **Set of evidence.** `aggregation.next_state` receives the open transition's `from_state` and all the evidence of its facts (`transition_proposed` and `evidence_added`), sorted by `occurred_at` and then by `seq`. Evidence from already reviewed transitions doesn't count: after a review, new evidence opens a new transition that starts from the reviewed state (confirmed or corrected).
- **Return to the starting state.** If the recomputed `to_state` equals `from_state` and there is no `new_tile_id` (for example a challenge closed without changes), the same `append` writes a `transition_reviewed` with `outcome: confirmed` and `actor: system`: there is nothing to have confirmed. No labelled example is saved.
- **Review of an old transition.** Only the last transition of a decision can be reviewed. If the decision has a more recent transition, open or closed, `review` answers 409 `invalid_state`.
- Every piece of evidence (`evidence[]`) has: `source`, `ref` (in the `link_map` format, e.g. `jira:issue:DEMO-12`), `url`, `excerpt`, `occurred_at`, `nli`, `adds_detail`, `proposes_alternative`, `committed`, `confidence`, `raw_event_ids`. They are the inputs of `aggregation.next_state`.
- Every type in the table is a distinct member of the `Fact` union; rows that list several types separated by "/" are distinct types with the same payload.

| `type` | Main payload | Effect on the projection |
| :----- | :----------- | :----------------------- |
| `board_created` | `jira_project_key`, repository (`workspace`, `slug`) or `demo: true` | creates the draft board. It is written in the same transaction as the `boards` row: from `POST /api/setup/board`, or from step 4 of `load_demo` (board creation). `time_zero` isn't there yet: `build_baseline` sets it and `baseline_confirmed` carries it |
| `tile_created` / `tile_deleted` | tile object / `tile_id` | adds the tile / marks it deleted, moves the pawns to `other` and marks them `needs_reassign`; open transitions that proposed that tile lose `new_tile_id` (and the decision `pending_tile_id`), and the decision gets `needs_reassign`. On a draft board the `draft_decisions` of that tile get a null `tile_id` ("Other"). The initial tiles are `tile_created` facts written right after `board_created`, in the same transaction |
| `tile_moved` | `moves[]` with `tile_id`, `q`, `r` (one move, or two for a swap) | changes the tiles' origin; pawns stay in their tile and slots (D27) |
| `decision_created` | decision object (see "Decision schema") | adds the pawn in the first free slot of the tile |
| `baseline_confirmed` | number of decisions, `time_zero` | closes the draft: `boards.status` becomes `active` |
| `transition_proposed` | `from_state` (`null` for an `emerged` decision), `to_state`, `relation`, `new_statement`, `new_tile_id`, `evidence[]` (`source`, `ref`, `url`, `excerpt`, `occurred_at`), `confidence`, `change_id`, `rationale` | provisional state on the pawn |
| `evidence_added` | `transition_id`, `evidence[]` | adds evidence to an open transition (rule "One decision, several events") and recomputes `to_state` with aggregation |
| `evidence_attached` | `decision_id`, `evidence[]` | `confirms` or `details` evidence on a decision without an open transition: no state change and no "to confirm", only history and first contact |
| `transition_reviewed` | `transition_id`, `decision_id`, `outcome` (`confirmed` or `corrected`); with `confirmed` also `confirmed_state` and `new_statement` (state and text made final, copied from the transition's last fact, so the projection stays pure); for an `emerged` removed from the board `dismissed_at` (deviation D11); `corrected_state`, `corrected_statement`, `corrected_tile_id` (only if `corrected`; all three required, the UI prefills them with the proposed values; a null `corrected_tile_id` means "Other") | makes the state final. Rejecting a wrong proposal is a correction with `corrected_state` equal to `from_state`; for an `emerged` decision the correction with `corrected_state: null` removes it from the board (`decisions.dismissed_at`) and leaves it in the history. If `new_tile_id` is set, the confirmation moves the pawn with a `decision_moved` (`manual: false`) in the same transaction. With `superseded` the same pawn takes `new_statement`; if it changes tile it moves and the origin slot shows a ruin (D19). A correction that changes tile writes a `decision_moved` with `manual: true`, without a ruin; a correction that brings the decision back to `confirmed` removes the ruin (`ruin_tile_id`, `ruin_slot`). An already confirmed transition can be reviewed again with the same endpoint, if it is the decision's last: to undo a confirmed replacement the user corrects with the starting state and text, which the UI prefills from `from_state` and the previous text. It clears `open_transition_id`, `pending_state` and `pending_tile_id` |
| `decision_moved` | `from_tile`, `to_tile`, `manual` (true or false) | changes tile and slot |
| `first_contact` | `decision_id`, `date`, `refs[]` | marks the first contact |
| `baseline_updated` | `decision_id`, new text, `new_quote` (text of the block written in the page), `document_ref`, document version; `apply` updates `spec_statement`, `quote` and the version in `source`, so a later realignment finds the block again | updates the decision's spec text without drift (written only by "update the spec", D21) |
| `realignment_previewed` / `realignment_executed` / `realignment_stale` | `preview_id`, `transition_id`, `kind`, preview, created reference (external id and version), `reason` (only `accept`) | pawn history. `realignment_executed` with `kind: accept` or `update_spec` applies D19 and D21: a `superseded` or `new` decision goes back to `confirmed` with the new text (with `update_spec` `spec_statement` also takes the new text, through the `baseline_updated` of the same transaction); an `abandoned` one stays so with `accepted_at` set; in all cases the decision leaves the drift. An accepted `challenged` one stays `challenged` with `accepted_at` set, and leaves the drift. With `kind: open_ticket` the state doesn't change: the decision stays in drift with the ticket in the history, until the user accepts or a later transition, confirmed or corrected, brings it back to `confirmed`. `realignment_stale` is written by `confirm_transition` (file 33) when it reviews a transition that already has a `realignment_executed` |

Compared with v0 the schema changes in two places: `layout {x, y}` becomes `slot` (index in the tile's grid, which goes from 5 to 10 slots and beyond), and `new_category` becomes `new_tile_id`. A tile's position on the hex grid is not a slot: it is the axial coordinates `q` and `r`, with `(0,0)` in the centre.

**Projection effects not written as facts.** `apply` also maintains: `pending_state` and `pending_tile_id` (tile proposed by the open transition, shown on the bench) at every `transition_proposed` and `evidence_added`; `needs_reassign`, which is set by `tile_deleted` and cleared by the `transition_proposed` of `reassign_tiles` or by a `decision_moved`; `embedding` set to `NULL` when `statement` changes (see "Embedding" in file 23).

### Backend API (prefix `/api`, FIT authentication)

The "Router" column gives the file of `backend/helmuth/api/` that handles the route (file 35).

| Method and path | Router | Use |
| :-------------- | :----- | :-- |
| `GET /api/board?projectKey=` | `board.py` | `projectKey` is the key of the project the page is opened from (`view.getContext()`). Every response, including `none` and `draft`, carries `job`: the tenant's last job (`id`, `type`, `status`, `error`), looked up by `tenant_id` because `load_demo` has no `board_id`; null if there are none. Without a board: `{"status": "none", "board_project_key": null}`. If the board exists in another project: `{"status": "other_project", "board_project_key": <key>}`, and the page shows the pointer. With a draft board: `status: draft`, `board` and `tiles[]`, without steps. With an active board: `status: active`, `board` (`id`, `status`, `is_demo`, `jira_project_key`, `repository`, `time_zero`, `last_refresh_at`, `budget_exceeded`, `spec_title`: title of the spec's first Confluence document, null if missing, deviation D18; `spec_writable`: value of `CONFLUENCE_WRITE_ENABLED`, so the panel hides "update the spec" when Confluence is read-only, T13), `budget` (in every response, including `none` and `other_project`, T29: `tenant_limit_usd`, `global_limit_usd`, `tenant_spent_usd` of the site only, `exhausted` = `tenant`, `global` or null, `resets_at` = next midnight UTC; no amount of global spend), `tiles[]` (only live tiles, with `q` and `r`; deleted tiles stay in the steps' `changed_tiles`, deviation D19 of the tickets file), `decisions[]` (the columns of `decisions` except `embedding`), `pending_count`, `steps[]`. Each step has `seq`, `type`, `occurred_at`, `changed_decisions[]` and `changed_tiles[]` with their state after the fact (file 8). |
| `POST /api/setup/repository/verify` | `setup.py` | Body: `repository_url`, `token`. Verifies the token by reading the repository from the Bitbucket API and returns `workspace`, `slug` and the repository name. Saves nothing: the token is saved only with `POST /api/setup/board` (D6). Invalid token: 400 `invalid_repo_token`. |
| `GET /api/setup/confluence-spaces` | `setup.py` | The site's Confluence spaces (`key`, `name`), for choosing where to load the demo. |
| `POST /api/setup/demo` | `setup.py` | Body: `jira_project_key`, `confluence_space_key`. Checks before queueing: 409 `board_exists` if there is already a board, 429 `demo_daily_limit` if `tenants.demo_loaded_on` is today (UTC), 429 `budget_exceeded`. Then writes `tenants.demo_loaded_on`, queues `load_demo` (D17) and returns `job_id`. |
| `POST /api/setup/board` | `setup.py` | Body: `jira_project_key`, `repository_url` and `token` (verified again and saved: `repo_workspace`, `repo_slug`, `repo_token_encrypted` in the same board row), `tiles[]` (`title`, `description`, `biome`, `pawn_set`, `color`, `q`, `r`, `sources`: `confluence_pages[]`, `jira_epics[]`, `jira_components[]`, `jira_labels[]`, `repo_paths[]`), `spec_documents[]` (`kind`, `ref`). In one transaction it writes the draft board row, `board_created` and one `tile_created` per tile. Answers `board_id`. A single board per installation: a second call answers 409 `board_exists`. |
| `DELETE /api/board` | `board.py` | Deletes the board and all its data in the backend (doesn't touch Jira and Confluence). Requires `ADMINISTER_PROJECTS`. The daily demo limit remains, because it lives in `tenants`. |
| `GET /api/setup/suggested-docs` | `setup.py` | Pages linked to the epics, from the Teamwork Graph (`twg.py`). Response: `pages[]` (`id`, `title`, `url`). If the Teamwork Graph doesn't answer: `pages: []`. |
| `POST /api/tiles` / `DELETE /api/tiles/{id}` | `tiles.py` | Creates (body: one element of `setup/board`'s `tiles[]`; writes `tile_created`; answers the tile) or deletes a tile (writes `tile_deleted` and, with an active board, queues `reassign_tiles`; answers `job_id`, null on a draft). Position taken: 409 `position_taken`; off the plane: 422. |
| `POST /api/tiles/{id}/move` | `tiles.py` | Body: `q`, `r`. Only with an active or draft board and on today's board. If the spot is free it writes `tile_moved` with one move; if it is the origin of another live tile, it writes a single `tile_moved` with the two moves (swap). Answers the step (`BoardStep`). Deleted or missing tile: 404; off the plane: 422 (D27). |
| `GET /api/sources/search?kind=&q=&path=` | `sources.py` | `kind`: `confluence_pages`, `jira_epics`, `jira_components`, `jira_labels`, `repo_paths` or `link`. With a `q` of at least 2 characters it searches (Confluence by title with CQL, epics by JQL in the board's project, the project's components, labels of the whole site because Jira doesn't list them per project (deviation D20 of the tickets file), files and folders of the repository on the main branch); with an empty `q` it is "Browse" (recently updated Confluence pages, all epics, components and labels, contents of the repository's `path` folder). With `kind: link` it recognises the URL in `q` and answers at most one item. Answers `items[]` with `group` (key of `sources`), `value` (text saved in the tile), `label` and `folder` (repository only), at most 10. Invalid kind: 422 `validation_error`; source answering with an error: 502 `upstream_error` (D28). |
| `POST /api/baseline/extract` | `baseline.py` | Starts the `build_baseline` job and returns `job_id`. Only with a draft board, otherwise 409 `invalid_state`. |
| `GET /api/baseline/draft` | `baseline.py` | `items[]`: `draft_id`, decision, `tile_id`, `status`, quote, chunk text, `section_path`, `quote_start`, `quote_end`. |
| `POST /api/baseline/review` | `baseline.py` | Body: `items[]` with `draft_id`, `action` (`accept`, `discard`, `move`), `tile_id` (only `move`), plus `confirm` (true or false). With `confirm: true` drafts still `pending` (not listed or without an action) count as accepted, and the UI says so before confirming ("N unreviewed will be accepted"); then it writes `decision_created` for the accepted decisions, `baseline_confirmed`, and starts the `replay` job. With an already active board: 409 `invalid_state`. Answers `{"job_id": <id or null>}`. |
| `POST /api/refresh` | `jobs.py` | Starts the `replay` job ("Refresh") and returns `job_id`. Requires an `active` board: without a board 404 `no_board`, on a draft 409 `invalid_state`. |
| `GET /api/jobs/{id}` | `jobs.py` | `id`, `type`, `status`, `phase`, `progress`, `error`, `result` (for example the warnings of `load_demo`). |
| `POST /api/decisions/{id}/move` | `decisions.py` | Manual move. Body: `tile_id` (null for "Other"). Writes `decision_moved` (`manual: true`) and a labelled example of kind `tile`; answers the new step. |
| `GET /api/decisions/{id}/history` | `decisions.py` | The pawn's history: result of `get_decision_history` (file 33), plus the decision's `pending` previews. |
| `GET /api/transitions/pending` | `transitions.py` | Result of `list_pending_transitions` (file 33). |
| `POST /api/transitions/{id}/review` | `transitions.py` | Confirmation or correction. Body: `outcome`, `expected_seq` (the `seq` of the transition's last fact the user saw), and for `corrected` `state`, `statement`, `tile_id`. The body fields become `corrected_*` in the fact. If an `evidence_added` arrived in the meantime, it answers 409 `stale_seq` with the updated transition in `detail`. Answers the new steps (`steps[]`). |
| `POST /api/realign/preview` | `realign.py` | Body: `kind` (`update_spec`, `open_ticket`, `accept`), `decision_id`, `transition_id`, `reason` (only `accept`). Answers `preview_id`, `kind`, `suggested` (true if it is the suggested action) and `body`: for `update_spec` `page_id`, `page_title`, `page_version`, `old_block`, `new_text`, `diff[]` (lines with `op`: `equal`, `delete`, `insert`, and `text`), `model_generated: true` and `drops_formatting` (true if the block to replace contains links or formatting that the new, markup-free text doesn't keep: the panel warns about it, T13); for `open_ticket` `project_key`, `issue_type`, `summary`, `description`, `labels`, `assignee_account_id` (or null), `assignee_name`; for `accept` `reason`. Action not available: 409 `action_unavailable` with the reason. |
| `GET /api/realign/{preview_id}` | `realign.py` | Rereads a preview, in the same shape as the `preview` response, plus `status`. |
| `POST /api/realign/{preview_id}/execute` | `realign.py` | No body. Writes with the user's token (D23). Answers `status: executed`, `external_ref`, `external_url`, `external_version` (integer, the version of the page written; null for `accept` and `open_ticket`) and the new steps (`steps[]`). If the external write succeeds and the backend one doesn't, it answers 502 `upstream_error` with `detail.status: external_done`: a new `execute` completes the facts. |
| `GET /api/mcp-tokens` / `POST /api/mcp-tokens` / `DELETE /api/mcp-tokens/{id}` | `mcp_tokens.py` | List (`id`, `label`, `last_used_at`, `revoked_at`), creation (body `label`, response with `token` shown only once) and revocation of MCP tokens. Creation and revocation require the `ADMINISTER_PROJECTS` permission on the board's project, checked with `GET /rest/api/3/mypermissions` and the user's token (D23). |
| `GET /api/issue-check?issueKey=` | `issue_check.py` | Result of `check_against_spec` for the issue panel, only in the board's project, cached per `(board, issue_key, issue_updated, baseline_seq)` (D13, D18). 200 response with `status`: `contradiction`, `consistent`, `other_project` (the issue isn't in the board's project) or `no_board` (the site has no board); with `contradiction` `decision` (`id`, `statement`, `quote`, `section`, `board_url`) and `confidence`. |
| `POST /rovo/<action>` | `rovo.py` | One path for each of the four Rovo actions (e.g. `/rovo/check_against_spec`). Reads the inputs from the payload Forge passes to the action's endpoint (exact shape verified on day 1) and answers a JSON object with `summary` (short English text the agent can quote) and `items[]`, the same objects as the function in `services/drift.py` (file 33). |
| `POST /forge/uninstalled` | `lifecycle.py` | Uninstall event: deletes all the tenant's data. |
| `/mcp` | `mcp/server.py` | MCP server over streamable HTTP, authenticated with `Bearer` and an MCP token (file 36). |
| `GET /health` | `health.py` | Availability check, used by Fly for restarts and by the external uptime service. |
| `GET /health/budget` | `health.py` | Answers 200 with `ok` while the day's (UTC) global spend is below half the cap, then 200 with `warning`; exposes no amounts. The uptime service checks it with a keyword check and emails the author (D18). |

**Link to the board.** `board_url` is `<site_url>/jira/software/projects/<jira_project_key>/apps/<app_id>/<environment_id>?decision=<id>`, with `app_id` and `environment_id` taken from the FIT of the first call and saved in `tenants`. The page reads `decision` from the query string of `extension.location`, the full URL that `view.getContext()` of `@forge/bridge` returns (verified on day 1; the parameter is not in the FIT), and opens that pawn's panel.

### Target Files to Create/Modify

#### Root

##### 1. `README.md` (Create)
*   **Type / Scope**: Instructions for the Codegeist judges and for development.
*   **Proposed Changes**: Installation from the link on the site, "Load demo project" with the choice of the Confluence space, baseline confirmation, use of "Refresh", MCP token generation. Linking a real repository with URL and read-only token. Development section with the Verification Plan commands and with `seed.py` for the development site. The Codegeist rules ask for instructions for every configuration step: it is the only product markdown outside `docs/`, explicitly allowed by the rules in `CLAUDE.md`. It contains the production installation link (phase 11).

##### 2. `.gitignore` (Modify)
*   **Type / Scope**: Configuration.
*   **Proposed Changes**: Adds `node_modules/`, `dist/`, `.venv/`, `__pycache__/`, `.env`, `eval/results/`.

#### Forge app (`forge-app/`)

##### 3. `forge-app/manifest.yml` (Create)
*   **Type / Scope**: Forge manifest.
*   **Proposed Changes**:
    *   `app:` block with the `id` returned by `forge register` and `runtime.name: nodejs22.x`. Scopes go under `permissions.scopes`.
    *   `jira:projectPage` module "Helmuth" with Custom UI resource `static/board/dist` and `resolver: { endpoint: helmuth-api }`: it is the module → endpoint → remote link that `invokeRemote` of `@forge/bridge` uses.
    *   `remotes`: `helmuth-backend` with the backend's `baseUrl`, `operations: [compute, storage]` (declaration of outgoing data) and `storage.inScopeEUD: true`, which `forge lint` requires with `storage`: the backend stores Jira and Confluence content and account ids, so no data residency (consistent with the Non-Goals). `invokeRemote` accepts a full `path` with an endpoint without `route.path` (verified on day 1). `baseUrl` has no per-environment values (only a string or a per-region map): `forge deploy -e production` uses a copy of the manifest with the production URL, generated by the `deploy` script (T21).
    *   `endpoint` `helmuth-api` with `remote: helmuth-backend`, without `route.path` (the UI passes the full `/api/...` path to `invokeRemote`), with `appSystemToken` and `appUserToken` enabled.
    *   `preUninstall` module (`key: helmuth-pre-uninstall`) bound to the `helmuth-uninstalled` endpoint (`route.path: /forge/uninstalled`, with `appSystemToken`), deviation D2. An event after uninstallation doesn't exist in Forge (FRGE-1246), and the manifest schema doesn't check the event names of `trigger`s. On day 1 the backend received `POST /forge/uninstalled` with a valid FIT, `app.installation.id` and body `{}`.
    *   `jira:issuePanel` module "Helmuth" with Custom UI resource `static/issue-panel/dist` and `resolver: { endpoint: helmuth-api }` (D13).
    *   `confluence:spacePage` module with `title: Helmuth`, `route: helmuth` and Custom UI resource `static/space-link`, so the installation also covers Confluence (D25).
    *   Four `action` modules (the Forge name of the Rovo action module; `rovo:action` is rejected by `forge lint`, deviation D15), one per action, all with `actionVerb: GET`, a plain-text description, `inputs` and their own `endpoint` (`helmuth-rovo-<action>`, `remote: helmuth-backend`, `route.path: /rovo/<action>`, with `appSystemToken`). Inputs: `get_drift_summary(since: ISO date)`, `get_decision_history(decision_id)`, `check_against_spec(text)`, `list_pending_transitions()`.
    *   `rovo:agent` "Helmuth" with an English prompt that lists the four actions by key.
    *   Scopes: `read:jira-work`, `write:jira-work`, `read:jira-user`, `read:page:confluence`, `write:page:confluence`, `read:space:confluence`, `read:app-system-token`, `read:app-user-token`. The user's token serves the Teamwork Graph and the realignment writes (D23). For page properties `read:content.property:confluence` and `write:content.property:confluence` are added, which are enough (verified on day 1). Teamwork Graph scopes: `read:graph:issue:jira` and `read:graph:page:confluence`, plus those of the types traversed in T20 (one per object type read); every new scope is a major update and asks for consent again on the site. No Bitbucket scope: Bitbucket is read with the repository token (D6).

##### 4. `forge-app/package.json` (Create)
*   **Type / Scope**: Configuration.
*   **Proposed Changes**: `build` script (builds `static/board` and `static/issue-panel`; `static/space-link` is static HTML without a build), `deploy` (runs `build`, then `forge deploy`), `lint` and `test` (run those of the two projects). Forge CLI dev dependencies.

##### 5. `forge-app/static/board/package.json`, `vite.config.ts`, `tsconfig.json`, `index.html`, `eslint.config.js` (Create)
*   **Type / Scope**: Frontend configuration.
*   **Proposed Changes**: Vite build into `dist/` with `base: './'`, as Custom UI requires. Scripts `test` (vitest), `lint`, `gen:api` (`openapi-typescript ../../../backend/openapi.json -o src/api/schema.ts`), `check:api` (regenerates into a temporary file and fails if it differs from `src/api/schema.ts`). `vite.config.ts` allows reading `../../../fixtures` (`server.fs.allow`) for the tests.

##### 6. `forge-app/static/board/src/main.tsx`, `src/App.tsx` (Create)
*   **Type / Scope**: Root component.
*   **Proposed Changes**: Calls `GET /api/board?projectKey=` with the context's key. With `status: none` it shows `SetupWizard`; with `other_project` the pointer to the board's project; with `draft` it shows `BaselineReview`; with `active` it shows `Board` with `PendingBanner`, `Timeline` and the panel. If the context carries the `decision` parameter, it opens that pawn's panel. It handles a running job (the response's `job` field, in any state) by polling `GET /api/jobs/{id}` every 2 seconds. In phase 4 `Board`, `PendingBanner` and `Timeline` don't exist yet: `App.tsx` shows the text list of decisions in their place, replaced in phases 7 and 9.

##### 7. `forge-app/static/board/src/api/client.ts`, `src/api/schema.ts` (Create)
*   **Type / Scope**: Backend access.
*   **Proposed Changes**: Typed functions for every `/api` endpoint of the API table, built on `invokeRemote({ path: '/api/...', method, body })` of `@forge/bridge`, which reaches the remote through the module's `resolver.endpoint` (file 3). With a non-2xx status the function throws `ApiError` with the body's `status`, `error`, `message` and `detail`. `schema.ts` is generated from OpenAPI.

##### 8. `forge-app/static/board/src/state/projection.ts` (Create)
*   **Type / Scope**: Client-side timeline state.
*   **Proposed Changes**: `stateAt(board, stepIndex) → BoardState`: starts from the state at time zero and applies, step by step, the changed pawns and tiles that `GET /api/board` attaches to every step. It contains no domain rules: the projection exists only in `backend/helmuth/domain/projection.py`. The slider chooses `stepIndex` and play increments it.

##### 9. `forge-app/static/board/src/board/HexBoard.tsx`, `Tile.tsx`, `Pawn.tsx`, `EmptySlot.tsx`, `Bench.tsx` (Create)
*   **Type / Scope**: Board.
*   **Proposed Changes**:
    *   Borderless hex plane, with pan and zoom; each tile has its origin in its axial coordinates `q`, `r` and grows by one hexagon every 5 slots, pushing its neighbours (D27). The layout is a pure function of tiles and slots, testable on its own.
    *   On the "Other" bench, a pawn with `pending_tile_id` shows the "to confirm" frame and the title of the proposed tile.
    *   The tile shows biome, weather (based on the number of decisions in drift) and pawns in the slots.
    *   The pawn is drawn with the set's sprite in the tile's colour, and the state is read from its look (table in "Board and UX" of the Domain reference). Provisional pawns have the dashed frame; ruins sit in the origin slots of superseded pawns that changed tile.
    *   Dragging a pawn to another tile, which calls `move`. "+" on empty spaces, X and gear on the tile, edit mode to move tiles (`POST /api/tiles/{id}/move`). "Other" as a bench.
    *   Animation only on the pawns whose state changes between two steps.

##### 10. `forge-app/static/board/src/board/sprites/biomes.ts`, `pawns.ts`, `marks.ts`, `palette.ts` (Create)
*   **Type / Scope**: Graphic assets.
*   **Proposed Changes**: Sprites are pixel matrices in TypeScript drawn on canvas, without image files. `biomes.ts`: 8 biomes. `pawns.ts`: 5 pawn sets. `marks.ts`: grey ruin (grey sprite of the pawn without the tile's colour), accent pixel (a terracotta pixel at the top right of the sprite), accent border and dashed frame. `palette.ts`: ink, ivory, midnight blue, fir green, violet, with terracotta reserved for drift.

##### 11. `forge-app/static/board/src/setup/SetupWizard.tsx`, `TileEditor.tsx` (Create)
*   **Type / Scope**: Board configuration.
*   **Proposed Changes**:
    *   The project key comes from `view.getContext()` of `@forge/bridge` (`extension.project.key`) and goes into the body of `setup/demo` and `setup/board`.
    *   First step with two choices: "Load demo project" (choice of the Confluence space from `GET /api/setup/confluence-spaces`, then `POST /api/setup/demo`; the job also creates the board and starts the extraction), or linking a repository (URL and repository access token with the "Repositories: Read" and "Pull requests: Read" permissions, which the wizard points out; verified with `POST /api/setup/repository/verify`; the wizard keeps them in memory and sends them with `POST /api/setup/board`, then immediately calls `POST /api/baseline/extract`).
    *   If `GET /api/board` reports a board in another project, the page shows only the pointer to that project.
    *   For a real repository, two more steps: tiles (7 proposals editable before creation, with an editor for title, mandatory description, biome, set, colour and sources) and specification documents (proposed by `suggested-docs`, plus page URLs and repository paths).
    *   The editor of an existing tile opens read-only, with the delete button.

##### 12. `forge-app/static/board/src/review/BaselineReview.tsx` (Create)
*   **Type / Scope**: Baseline review.
*   **Proposed Changes**: Draft board. For each pawn, accept, discard or move, with the quote highlighted in the chunk. Reads the draft from `GET /api/baseline/draft`. The "Confirm baseline" button calls `POST /api/baseline/review`. If the last `build_baseline` job failed, it shows the error and the "Retry extraction" button, which calls `POST /api/baseline/extract`.

##### 13. `forge-app/static/board/src/panel/PawnPanel.tsx`, `RealignPreview.tsx` (Create)
*   **Type / Scope**: Pawn panel.
*   **Proposed Changes**:
    *   Spec text and current text, history of facts with linked evidence (`GET /api/decisions/{id}/history`), first contact.
    *   "Confirm" and "Correct" on provisional transitions, keyboard moving. With 409 `stale_seq` the panel replaces the transition with the one in `detail` and asks to look at it again.
    *   The realignment actions available for the decision's state (table in file 34), with the suggested one highlighted, only if the last transition has been reviewed. `RealignPreview` shows the paragraph diff, the ticket text with the assignee, or the reason field for "Accept", and asks for confirmation before `execute`.
    *   `realignment_stale` warning (D12).

##### 14. `forge-app/static/board/src/timeline/Timeline.tsx`, `src/pending/PendingBanner.tsx`, `src/settings/McpTokens.tsx` (Create)
*   **Type / Scope**: Timeline, counter, tokens.
*   **Proposed Changes**:
    *   Stepped slider over all facts from time zero (D9, D20), per-day bars, play at 2 steps per second. Away from today the board is read-only.
    *   Banner with the "Refresh" button, the date of the last refresh, the "N to confirm" counter (which filters the provisional pawns) and the spending-cap-reached warning.
    *   MCP token management: generate (shows the value only once), list, revoke. "Delete board" button for project administrators (`DELETE /api/board`).

##### 14b. `forge-app/static/issue-panel/` — `package.json`, `vite.config.ts`, `tsconfig.json`, `eslint.config.js`, `index.html`, `src/main.tsx`, `src/IssuePanel.tsx`, `src/IssuePanel.test.tsx` (Create)
*   **Type / Scope**: Issue panel (D13).
*   **Proposed Changes**: Reads the issue key from the `@forge/bridge` context and calls `GET /api/issue-check`. Shows the contradicted decision with quote, section and link to the board, or "consistent with the spec". If the project isn't the board's, it shows an invitation to open Helmuth in the right project. Reuses the client of `static/board/src/api` through the `@board-api` alias defined in `vite.config.ts` and `tsconfig.json` (`paths`), with `server.fs.allow` on the board folder. Scripts `build`, `test`, `lint`. Interface texts are in English, like the demo. Tests: the four states (`contradiction`, `consistent`, `other_project`, `no_board`).

##### 14c. `forge-app/static/space-link/index.html` (Create)
*   **Type / Scope**: Confluence module (D25).
*   **Proposed Changes**: Static HTML page, without scripts: one English line saying to open Helmuth from the Jira project's sidebar. It doesn't call the backend and doesn't use `@forge/bridge`.

##### 15. Frontend tests in `forge-app/static/board/src/`: `state/projection.test.ts`, `board/Pawn.test.tsx`, `board/HexBoard.test.tsx`, `timeline/Timeline.test.tsx`, `panel/RealignPreview.test.tsx`, `review/BaselineReview.test.tsx`, `setup/SetupWizard.test.tsx`, `pending/PendingBanner.test.tsx`, `settings/McpTokens.test.tsx`, `panel/PawnPanel.test.tsx` (Create)
*   **Type / Scope**: Frontend tests.
*   **Proposed Changes**:
    *   `projection.test.ts`: `stateAt` on the steps of `fixtures/board_steps.json` (step 0, intermediate step, last step, going back).
    *   `Pawn.test.tsx`: one case for each row of the pawn states table, plus the provisional frame and the accepted abandoned one.
    *   `HexBoard.test.tsx`: pawns in slots without overlaps, ruin in the origin slot, deleted tile visible only in the past, dragging that calls `move`.
    *   `Timeline.test.tsx`: read-only board away from today, play at 2 steps per second.
    *   `RealignPreview.test.tsx`: `execute` doesn't start without explicit confirmation; "Accept" requires the reason; "Update the spec" missing for decisions from repository files.
    *   `BaselineReview.test.tsx`: accept, discard, move and confirm send the expected body; warning about unreviewed drafts; "Retry extraction" after a failed job.
    *   `SetupWizard.test.tsx`: the demo path calls `POST /api/setup/demo`; the repository path calls `extract` after `setup/board`; a reload with a running `load_demo` `job` shows the progress instead of the wizard; the repository path never shows the token after saving.
    *   `PendingBanner.test.tsx`, `McpTokens.test.tsx`, `PawnPanel.test.tsx`: counter and cap warning, token shown only once, `realignment_stale` warning, 409 `stale_seq` that reloads the transition.

#### Backend (`backend/`)

##### 16. `backend/pyproject.toml`, `backend/uv.lock`, `backend/Dockerfile`, `backend/fly.toml`, `backend/.env.example` (Create)
*   **Type / Scope**: Build and deploy.
*   **Proposed Changes**:
    *   Dependencies as above, configuration of `ruff`, `mypy` and `pytest-cov` coverage.
    *   Multi-stage Dockerfile `python:3.12-slim` with `uv sync --frozen --no-dev`, which also copies `helmuth/demo/scenario.yaml` and runs `uvicorn helmuth.main:app --host 0.0.0.0 --port 8080 --proxy-headers --forwarded-allow-ips="*"`.
    *   One `fly.toml` per environment (deviation D1). Production (`helmuth-prod`, T21): region `fra` (Frankfurt, the same as the Neon project in `aws-eu-central-1`), file `fly.prod.toml`, 512 MB without swap, `[http_service]` with `internal_port = 8080`, `auto_stop_machines = "suspend"`, `auto_start_machines = true` and `min_machines_running = 0` (deviation D22). Development (`helmuth-dev`): 256 MB with 256 MB of swap, `auto_stop_machines = "stop"` and `min_machines_running = 0`, to stay within the 5 USD a month included in Fly's Free plan (in development a long job may be interrupted). Both with a check on `/health`, and `[deploy]` with `release_command = "alembic upgrade head"` and `strategy = "immediate"`. The first deploy uses `fly deploy --ha=false` and then `fly scale count 1`: worker and in-memory tokens live in a single process. A deploy interrupts jobs in the download phase, which ask to press "Refresh" again.
    *   Neon: free plan for the production project too, with autosuspend on (deviation D22; point-in-time restore has the free plan's window); direct endpoint, not the pooled one, to avoid problems with `psycopg` 3 prepared statements.
    *   `.env.example` lists, with the initial values of the thresholds to tune: `DATABASE_URL`, `FORGE_APP_ID` (the app's ARI, `ari:cloud:ecosystem::app/<uuid>`, used as the FIT audience), `JUDGE_BASE_URL`, `JUDGE_MODEL`, `JUDGE_API_KEY`, `JUDGE_PRICE_IN`, `JUDGE_PRICE_OUT` (USD per million tokens), `EMBED_BASE_URL`, `EMBED_MODEL` (default `openai/text-embedding-3-small`, the OpenRouter name, 1536 dimensions), `EMBED_API_KEY`, `EMBED_PRICE`, `TOKEN_ENCRYPTION_KEY` (Fernet key for the repository token), `TILE_ASSIGN_HIGH=0.55`, `TILE_ASSIGN_LOW=0.1` (it was 0.35: with `text-embedding-3-small` the cosines between decision and tile are between 0.15 and 0.52, and 26 demo decisions out of 37 ended up in "Other" without going through the judge; deviation D17), `DEDUPE_THRESHOLD=0.9`, `RETRIEVAL_TOP_K=8`, `NEW_DECISION_THRESHOLD=0.3` (cosine of the best candidate), `GROUPING_WINDOW_DAYS=14`, `WORKER_CONCURRENCY=4`, `MODEL_CONCURRENCY=8`, `TENANT_DAILY_BUDGET_USD=0.5`, `GLOBAL_DAILY_BUDGET_USD=2` (deviation D22; production runs with 5 during judging, D18), `PURGE_INACTIVE_ENABLED=false`, `CONFLUENCE_WRITE_ENABLED=true` (false in the D25 fallback: "update the spec" is not available and the demo spec comes in as a prepared document). With OpenRouter chat and embedding responses carry `usage.cost` in USD, which the spending cap can use instead of the configured prices (to decide in T2). Judge chosen on day 1: `google/gemini-3.1-flash-lite`, which holds the strict schema with `provider.data_collection: deny` and `require_parameters: true`; Anthropic and OpenAI models have no endpoints with `deny`. The values tuned by `eval/tune.py` are copied by hand into `.env.example` (committed) and into the Fly secrets with `fly secrets import`.

##### 17. `backend/alembic.ini`, `backend/migrations/env.py`, `backend/migrations/versions/0001_initial.py` (Create)
*   **Type / Scope**: Database schema.
*   **Proposed Changes**:
    *   `vector` extension. All tables have `id` (UUID) and `created_at`; all except `tenants` and `spend_global` have `tenant_id`, with a foreign key to `tenants`.
    *   Tables and columns:
        *   `tenants`: `installation_id` (unique), `site_url`, `api_base_url`, `app_id` (uuid derived from the FIT's ARI) and `environment_id` (from the FIT), for the board links; `site_url` comes from the FIT (`context.siteUrl`, verified on day 1), `last_seen_at` (last call with a FIT), `personal_data_reported_at`, `demo_loaded_on` (UTC date of the last demo load; it lives in the tenant so it survives board deletion).
        *   `boards`: `jira_project_key`, `status` (`draft`/`active`), `last_seq`, `is_demo`, `repo_workspace`, `repo_slug`, `repo_token_encrypted` (null for the demo board), `confluence_space_key`, `time_zero`, `last_refresh_at`. Unique index on `tenant_id` (one board per installation).
        *   `tiles`: `board_id`, `title`, `description`, `biome`, `pawn_set`, `color`, `sources` (JSON), `q`, `r` (axial coordinates on the hex grid), `deleted_at`. Partial unique index on `(board_id, q, r)` where `deleted_at` is null.
        *   `spec_documents`: `board_id`, `kind` (`confluence` or `repo_file`), `ref` (page id or path), `version`, `version_date`, `title`, `fetched_at`.
        *   `chunks`: `document_id`, `section_path`, `text`, `version`.
        *   `draft_decisions`: `board_id`, `chunk_id`, `decision` (JSON with the decision schema), `quote_start`, `quote_end` (position of the quote in the chunk), `status` (`pending`, `accepted`, `discarded`), `tile_id`, `embedding vector(1536)`.
        *   `decisions` (today's projection): `board_id`, `statement`, `spec_statement` (text in the spec), `tile_id` (null UUID for "Other"), `slot`, `ruin_tile_id` and `ruin_slot` (origin tile and slot after a replacement with a tile change, null otherwise), `state` (`confirmed`, `challenged`, `superseded`, `abandoned`, `new`), `origin` (`baseline`, `emerged`), `quote`, `merged_quotes` (JSON, from deduplication), `source` (JSON), `entities` (JSON), `open_transition_id`, `last_transition_id` (last transition, open or closed), `pending_state` (provisional state of the open transition, null if none), `pending_tile_id` (tile proposed by the open transition), `needs_reassign` (boolean, file 26b), `accepted_at`, `dismissed_at`, `first_contact_at`, `embedding vector(1536)`.
        *   `events`: the columns of the "Event store: fact types" section.
        *   `raw_events`: `board_id`, `source` (`jira`, `confluence`, `bitbucket`), `external_id`, `version`, `kind` (`issue`, `issue_change`, `comment`, `page_version`, `pull_request`, `pr_comment`, `commit`, `dependency_diff`), `occurred_at`, `payload` (JSON), `processed_at`. Unique key `(tenant_id, source, kind, external_id, version)`.
        *   `ingest_cursors`: `board_id`, `source`, `last_source_updated_at` (the source's real date, not the simulated one). Unique key `(board_id, source)`.
        *   `link_map`: `board_id`, `from_ref`, `to_ref` (format `<source>:<type>:<id>`, e.g. `jira:issue:DEMO-12`, `bitbucket:pr:42`, `confluence:page:12345`), `relation` (`issue_pr`, `issue_commit`, `issue_page`, `pr_commit` (PR → merge commit, deviation D12), `repo_pr`, `person_created`, `person_commented`, `person_reviewed`), `source` (`twg`/`payload`), `observed_at` (date of the event that showed the edge). People have the format `atlassian:user:<account_id>` and are always in `to_ref`. Unique key `(board_id, from_ref, to_ref, relation)`; an existing edge only updates `observed_at` if it is more recent.
        *   `jobs`: `board_id` (null for `load_demo`, which creates the board), `type` (`build_baseline`, `replay`, `reassign_tiles`, `load_demo`), `status` (`queued`, `running`, `done`, `failed`), `phase` (`download`, `process`, null before start), `progress` (0–100), `error` (code, for example `budget_exceeded`, `model_unavailable`, `restart_during_download`), `result` (JSON: warnings and counts), `started_at`, `heartbeat_at`, `params` (JSON without tokens). Partial unique index on `(tenant_id, type)` where `status` is `queued` (file 24).
        *   `realign_previews`: `board_id`, `decision_id`, `transition_id`, `kind` (`update_spec`, `open_ticket`, `accept`), `body` (preview JSON), `suggested`, `status` (`pending`, `external_done`, `executed`, `discarded`), `external_ref`, `external_url`, `external_version`.
        *   `mcp_tokens`: `board_id`, `token_hash`, `label`, `last_used_at`, `revoked_at`.
        *   `labeled_examples`: `board_id`, `kind` (`relation`, `tile`), `input` (JSON), `label` (JSON), `actor`, `source_event_id`.
        *   `issue_checks`: `board_id`, `issue_key`, `issue_updated`, `baseline_seq` (`seq` of the last fact that changes the decisions), `result` (JSON). Unique key `(board_id, issue_key, issue_updated, baseline_seq)`.
        *   `spend`: `day` (UTC), `usd`, unique on `(tenant_id, day)`. The global total lives in the `spend_global` table (unique `day`, `usd`), without `tenant_id`. Sums are done with `INSERT … ON CONFLICT DO UPDATE SET usd = spend.usd + EXCLUDED.usd` (and `spend_global.usd` for the other table), atomically.
        *   `account_refs`: `account_id`, `last_seen_at`, `closed_at`. It contains all the Atlassian accounts the backend stores: the app's users (from `require_context`) and the sources' authors (from `raw_events` and from the `person_*` edges of `link_map`). Unique key `(tenant_id, account_id)`.
    *   Indexes: `tenant_id` on all tables that have it, unique `(board_id, seq)` and `(board_id, occurred_at)` on `events`, `(board_id, processed_at, occurred_at)` on `raw_events`. No vector index: with fewer than a few hundred decisions per board pgvector's exact search is enough.
    *   Foreign keys to `boards` and `tenants` have `ON DELETE CASCADE`, so uninstallation deletes everything with one row.

##### 18. `backend/helmuth/main.py`, `backend/helmuth/config.py` (Create)
*   **Type / Scope**: Application.
*   **Proposed Changes**: Creates the FastAPI app, mounts the routers and `/mcp`, and starts the worker in the `lifespan` as an asyncio task. All I/O is asynchronous (SQLAlchemy async engine on `psycopg`, `AsyncOpenAI`, `httpx.AsyncClient`), and CPU work (diffs) runs with `asyncio.to_thread`, so a replay doesn't block the APIs. `config.py` reads the variables of `.env.example` with `pydantic-settings`.

##### 19. `backend/helmuth/auth/fit.py`, `backend/helmuth/auth/mcp_token.py`, `backend/helmuth/tenancy.py`, `backend/helmuth/crypto.py` (Create)
*   **Type / Scope**: Authentication and secrets.
*   **Proposed Changes**:
    *   `verify_fit(header) → InvocationContext`: verifies the JWT with the JWKS `https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json` (1 hour cache), issuer `forge/invocation-token`, audience `FORGE_APP_ID` (the app's ARI). Extracts installation, `cloudId`, API base URL (`app.apiBaseUrl`), app id (ARI, from which the uuid for links is derived) and environment id, user id, and the tokens from the `x-forge-oauth-system` and `x-forge-oauth-user` headers.
    *   FastAPI dependency `require_context`, which records the seen user id in `account_refs`.
    *   `mcp_token.py`: generates a random 32-byte base64url token with the `hlm_` prefix, stores SHA-256, and resolves `board_id` from the `Bearer`. A revoked token answers 401.
    *   `tenancy.py`: creates or finds the tenant from the installation and returns its single board.
    *   `crypto.py`: encrypts and decrypts the repository token with Fernet and `TOKEN_ENCRYPTION_KEY`.

##### 20. `backend/helmuth/db/engine.py`, `backend/helmuth/db/tables.py` (Create)
*   **Type / Scope**: Data access.
*   **Proposed Changes**: Async engine (`create_async_engine` with `postgresql+psycopg`) and a `connect()` function that opens a connection with a transaction. SQLAlchemy Core tables identical to the migration, with `pgvector`'s `Vector(1536)` type.

##### 21. `backend/helmuth/domain/models.py` (Create)
*   **Type / Scope**: Domain models.
*   **Proposed Changes**:
    *   Pydantic for `Tile`, `Decision`, `DraftDecision`, `Evidence`, `Fact` (union discriminated by `type`, one member for each type of the facts table), `BoardState`, `BoardStep` (fact plus pawns and tiles changed after the fact), `RelationVerdict` (the judge's output for one candidate), and the request bodies of every endpoint in the API table.
    *   Enums `DecisionState` (`confirmed`, `challenged`, `superseded`, `abandoned`, `new`), `Relation` (`confirms`, `details`, `challenges`, `supersedes`, `abandons`, `unrelated`), `TransitionStatus` (`provisional`, `confirmed`, `corrected`).

##### 22. `backend/helmuth/domain/projection.py`, `layout.py`, `aggregation.py` (Create)
*   **Type / Scope**: Pure domain rules, without I/O.
*   **Proposed Changes**:
    *   `apply(state, fact) → state`, `project(facts, until)` and `steps(facts) → list[BoardStep]`, which for every fact returns the changed pawns and tiles. It is the system's only projection: the UI has none of its own (file 8).
    *   A decision is in drift if `state != confirmed` and `accepted_at` is null (D19). `accepted_at` is reset when a `transition_reviewed` changes the decision's state: an accepted decision that changes again goes back into drift.
    *   `layout.first_free_slot(tile, occupied)`: the tile's slot grid has 5 positions and goes to 10, 15 and beyond when full. Each group of 5 slots corresponds to one hexagon of the tile in the board layout (D27). A pawn's slot doesn't change while it stays in the same tile; if it changes tile it takes the first free slot of the new one, and the old slot stays occupied by the ruin until the decision goes back to confirmed. The "Other" bench is a list without slots.
    *   `aggregation.next_state(from_state, evidence) → state` applies the "Resulting labels" table of the Domain reference as a left fold: it starts from `from_state` and reads the open transition's evidence in `occurred_at` order and then `seq`. Each piece of evidence has a class, given by the judge's verdict and the commitment rule:

        | Class | Evidence | Effect on the current state |
        | :---- | :------- | :-------------------------- |
        | `C+` | committed `contradict` with alternative | becomes `superseded` |
        | `C-` | committed `contradict` without alternative | becomes `abandoned` |
        | `U` | uncommitted `contradict` | becomes `challenged`, only if no committed evidence has already been read in this fold; otherwise no effect |
        | `E` | committed `entail` (with or without detail) | if the current state is `challenged`, goes back to the state before the challenge (`from_state`, or `confirmed` if `from_state` was `challenged`); otherwise no effect |
        | `e` | uncommitted `entail` | no effect |

        So the last committed evidence decides: `C+` after `C-` gives `superseded`, `C-` after `C+` gives `abandoned`. For a transition of an `emerged` decision (`from_state: null`) the state stays `new`: the evidence only accumulates. Example of `E`: the issue "Migrate to MongoDB" closed as Won't Do is committed (Done category), and the judge, which sees status and resolution in the normalized text, reads it as `entail` of the "PostgreSQL" decision. The commitment rule only says whether an event is final; whether it confirms or contradicts is said by the judge. The mapping between verdict and relation is: `neutral` = `unrelated`; `entail` = `confirms` (or `details` with `adds_detail`); `contradict` = `challenges`, `supersedes` or `abandons` according to the class.
    *   Every (extracted decision, candidate) pair produces its own outcome. "Extracted decision" is the one extraction finds in the change; "candidate" is a board decision found by retrieval.
    *   **Precedence.** For an extracted decision, non-neutral verdicts on the candidates win: if at least one candidate is not `unrelated`, their facts are written and the extracted decision does not become a new decision. Only if all candidates are `unrelated` is the new decision evaluated (file 31). If two decisions extracted from the same change produce facts on the same board decision, the verdict with the highest confidence is kept.
    *   From verdict to facts, for each (decision extracted from the change, candidate) pair:
        *   `unrelated`: nothing;
        *   `confirms` or `details`: `evidence_added` if the decision has an open transition, otherwise `evidence_attached`;
        *   `challenges`, `supersedes`, `abandons`: `evidence_added` if the decision has an open transition (with recomputed `to_state`), otherwise `transition_proposed` with `to_state` from `next_state`, `new_statement` from the verdict (only for `supersedes`) and `new_tile_id` from `tile_assign` if the tile changes;
        *   **Concurrency.** The choice between `evidence_added` and `transition_proposed` depends on `open_transition_id`, so it is made inside the `append` transaction, after locking the `boards` row and rereading the decision row. The same applies to the checks of `confirm_transition` (file 33): a review and a replay on the same decision cannot cross;
        *   new decision (D24): `decision_created` (`origin: emerged`, `state: new`, tile from `tile_assign`, first free slot) followed, in the same transaction, by `transition_proposed` with `from_state: null` and `to_state: new`.

##### 23. `backend/helmuth/eventstore.py` (Create)
*   **Type / Scope**: Event store.
*   **Proposed Changes**: `append(conn, facts, processed_raw_ids=())` assigns `seq` with the `boards.last_seq` counter (see "Event store: fact types"), writes to `events`, updates `decisions` and `tiles` using `projection.apply`, and marks `processed_at` of the given `raw_events`, all in the same transaction. It returns the new steps (`BoardStep`). `load(board_id, until=None)`.
    *   **Embedding.** The projection sets `decisions.embedding` to `NULL` when `statement` changes (`decision_created`, confirmed or corrected `superseded`, `baseline_updated`, `realignment_executed`). `refresh_embeddings(conn, board_id)` computes the missing embeddings in a single batch call. It is called by: replay before the retrieval of each change; `confirm_transition` and `realign.execute` after their `append`, outside the transaction (if it fails, the next replay takes care of it); `baseline/review` on confirmation, copying the embeddings of `draft_decisions`. Retrieval ignores decisions with a null embedding.

##### 24. `backend/helmuth/jobs/queue.py`, `worker.py`, `registry.py` (Create)
*   **Type / Scope**: Background jobs.
*   **Proposed Changes**:
    *   `enqueue(tenant_id, board_id, type, params, tokens=None) → job_id`. The partial unique index on `(tenant_id, type)` where `status = queued` prevents two queued jobs of the same type. For `replay`, `build_baseline` and `load_demo`, if a job of the same type is already queued or running, `enqueue` returns its id (a second "Refresh" gets the running job). For `reassign_tiles` it returns only a queued job: if one is running it queues another, so pawns marked after its read don't stay stuck in "Other". `load_demo` queues `build_baseline` passing its own tokens (`enqueue(..., tokens=<job's tokens>)`). Jobs of different types queue up: `load_demo` queueing `build_baseline`, or a tile deletion during a replay.
    *   `DELETE /api/board` with a running job answers 409 `invalid_state`.
    *   The worker wakes up when the API queues a job (`queue.enqueue`) or when a job ends, and otherwise checks the database every 5 minutes (`FALLBACK_POLL_SECONDS`, deviation D22); at every round it takes the oldest `queued` job of a tenant that has no `running` job, with `SELECT … FOR UPDATE SKIP LOCKED`. So a tenant's jobs run one at a time, in order of arrival, and don't write facts in parallel on the same board; different tenants run together, up to `WORKER_CONCURRENCY`.
    *   `jobs/registry.py` contains the `JOB_HANDLERS: type → function` dictionary, which every job module fills with a decorator. A type without a registered function fails with `error: not_implemented`: this way the worker is built in phase 2, before the jobs.
    *   Phases per type: `load_demo` is all `download` (it writes to Jira and Confluence with the system token); `build_baseline` is `download` (documents and Teamwork Graph) then `process`; `replay` is `download` then `process`; `reassign_tiles` is all `process`. A running job updates `phase`, `progress` and `heartbeat_at` (at most every 30 seconds) and, on failure, writes `error` and `status: failed`.
    *   OAuth tokens are needed only to download, so they live in an in-memory dictionary `job_id → tokens` and not in the table; the dictionary is cleared when the job leaves the `download` phase.
    *   **Restart.** With a single machine, at process start every `running` job is an orphan. If it was in the `download` phase it becomes `failed` with `error: restart_during_download` (the UI shows "press Refresh again"; for `load_demo` it also resets `tenants.demo_loaded_on` to null); if it had a null `phase` it goes back to `queued`; if it was in the `process` phase it goes back to `queued` and resumes from the first unprocessed `raw_event`, without tokens. The same rule applies, during execution, to a `running` job with `heartbeat_at` older than 5 minutes.
    *   **Model errors.** In jobs, `judge.call` and `embeddings.embed` make three retries after the first call, four calls in all, on 429s, 5xx and timeouts (waits of 1, 4 and 16 seconds). An Atlassian 401 during download stops the job with `error: token_expired` and the same "press Refresh again" message. If the last attempt fails they raise `ModelUnavailable`: the job stops with `error: model_unavailable`, the current change stays unprocessed and those already written remain. The next "Refresh" resumes from there.
    *   An asyncio task of the worker, once a day and without tokens, deletes the tenants with `last_seen_at` older than 30 days (file 35d), only if `PURGE_INACTIVE_ENABLED` is true: it is the safety net of `preUninstall` (deviation D2), off for now; reassessed in T19. Added in phase 10.

##### 25. `backend/helmuth/jobs/build_baseline.py` (Create)
*   **Type / Scope**: Pipeline A.
*   **Proposed Changes**: Downloads the Confluence pages with the system token and the repository files with the repository token (for the demo board, from the scenario), then chunking → extraction → quote check → tile assignment → deduplication. At start it deletes the board's `draft_decisions` and `chunks` rows, so an extraction relaunched after an error starts clean. It saves the decisions in `draft_decisions` with the quote's position in the chunk and the embedding, which confirmation copies into `decisions`. It sets `boards.time_zero` to the most recent `version_date` among the documents (D20); `baseline_confirmed` carries it in the payload. It updates `link_map` from the Teamwork Graph. Extraction runs in parallel over several chunks, with a semaphore of `MODEL_CONCURRENCY` calls.

##### 26. `backend/helmuth/jobs/replay.py` (Create)
*   **Type / Scope**: Pipeline B.
*   **Proposed Changes**:
    *   Phase 1 (`jobs.phase = download`), with the tokens: download into `raw_events` with `ON CONFLICT DO NOTHING`, from each source's cursor; on the first replay the cursor is `time_zero` for a real repository; for the demo board it is the real loading date minus one day, because `time_zero` is a simulated date and the issues have real dates (D17, D20).
        *   Jira: `GET /rest/api/3/search/jql` with JQL `project = <key> AND updated >= "<cursor − 1 day, format yyyy-MM-dd HH:mm>" ORDER BY updated ASC`, `fields=summary,description,status,resolution,labels,issuetype,created,updated,creator,reporter`, `properties=helmuth.demo_date,helmuth.demo_comment_dates,helmuth.demo_status_dates,helmuth:generated` and `maxResults=100`, page after page with `nextPageToken` until `isLast` is true. For every issue returned: comments with `GET /issue/{key}/comment?orderBy=created&maxResults=100` (paged with `startAt`) and changelog with `GET /issue/{key}/changelog?maxResults=100` (paged with `startAt`). The overlap day covers the time zone Jira reads the date in and the index delay; the unique key removes duplicates. Descriptions and comments arrive in ADF format and become text with `ingest/adf.py`. `raw_events` rows: `issue` at creation, `comment` per comment, `issue_change` per changelog entry touching status, resolution, labels, title or description, so "what changed" comes from the changelog.
        *   Confluence: the scope is the pages linked to the scope's issues in `link_map` (`issue_page`) plus the pages given as tile sources, excluding the board's specification documents (D21). For each page the versions are listed with `GET /wiki/api/v2/pages/{id}/versions` (paged with the `next` link), without CQL, and for every new version the body is read with `GET /wiki/api/v2/pages/{id}?version=<n>&body-format=storage`. The paragraph diff compares the version's text blocks (`<p>`, `<li>`, `<td>`, headings) with those of the previous one, with `difflib`; the first version counts entirely as added text. A version's simulated date comes from the page property `helmuth.demo_version_dates` (list of simulated dates in version order: version n takes element n; deviation D9), if present.
        *   The first download of every replay also calls personal data reporting if `tenants.personal_data_reported_at` is more than 7 days old, because only here is there a token (file 35c).
        *   Bitbucket, with the decrypted repository token (including the `demo_date:` lines of our development site, file 41): PRs (state, description, comments, dates), commits with messages and dates, and diffs limited to dependency and configuration files. Endpoints, all under `/2.0/repositories/{workspace}/{slug}` and paged with the `next` link: `/pullrequests?state=OPEN&state=MERGED&state=DECLINED&state=SUPERSEDED&q=updated_on>"<cursor>"&sort=updated_on`, `/pullrequests/{id}/comments`, `/commits` (from the most recent, until the first commit older than the cursor), `/diffstat/{hash}` to know which files changed, `/diff/{hash}?path=<file>` only for the listed files, `/src/{hash}/{path}` to read files. File list (`package.json`, `pyproject.toml`, `requirements*.txt`, `pom.xml`, `build.gradle*`, `go.mod`, `Dockerfile`, `docker-compose*.yml`, `*.tf`, `.env.example`). The demo board doesn't download Bitbucket: its Bitbucket events are already in `raw_events` from loading (file 27).
        *   Update of `link_map`, and of the authors in `account_refs` (`creator`, `reporter`, authors of comments and changelog, authors and reviewers of PRs). At the end of the phase the download cursors advance.
    *   Phase 2 (`jobs.phase = process`), without tokens: processing of `raw_events` with a null `processed_at`, from all sources, in `occurred_at` order. First of all, rows with `occurred_at` before `boards.time_zero` are marked processed without facts (D20): old comments and changelog of recently updated issues don't become drift. The steps are:
        1. discarding events written by the app (see `markers.py`);
        2. normalization;
        3. grouping into changes; a change is committed if at least one of its events is, looking at the most recent state of the issue or PR. An issue's most recent state is that of the last status `issue_change` in `raw_events` (processed or not); without status changes the state in the `issue` row's payload applies. For a PR the last `pull_request` row applies;
        4. extraction: returns zero or more decisions from the change's text (a change without decisions is marked processed and discarded);
        5. retrieval, for each extracted decision, with the embedding of its statement;
        6. classification with the judge, for each extracted decision with its candidates;
        7. writing the facts according to "From verdict to facts" (file 22). A new decision's statement is the extracted one.
    *   Steps 2 and 4 run in parallel over several changes, with a semaphore of `MODEL_CONCURRENCY` calls. Retrieval, classification and writing run serially in `occurred_at` order, so a change sees the decisions born from the previous ones.
    *   Each change is written in a transaction that also marks `processed_at` of its `raw_events`: an interrupted replay resumes from the first unprocessed one and duplicates nothing.
    *   A late event is processed like the others: if it touches an open transition it adds evidence, otherwise it opens a new transition.
    *   For changes with relation `supersedes`, `tile_assign` on the new text proposes `new_tile_id` if the tile changes: that is how the "tile change" drift is detected.
    *   Computing `first_contact` for decisions that lack it. At the end of the job it updates `boards.last_refresh_at`.

##### 26b. `backend/helmuth/jobs/reassign_tiles.py` (Create)
*   **Type / Scope**: Reassignment after a tile is deleted (CUJ 8, D19).
*   **Proposed Changes**: Queued by `DELETE /api/tiles/{id}` after the `tile_deleted` fact, and by `confirm_transition` (file 33) when it reviews a transition of a decision with `needs_reassign`. For every pawn with `needs_reassign` and without an open transition it calls `tile_assign` on the remaining tiles. If the result is a tile it writes a `transition_proposed` with `relation: confirms`, unchanged state and `new_tile_id`; if it is `other` the pawn stays on the bench. While the transition is open the pawn stays on the bench with the "to confirm" frame and the name of the proposed tile; on confirmation it moves (file 22). Pawns with an open transition are reassigned when that one is reviewed: it is `confirm_transition` that queues the job again. `needs_reassign` is cleared by the job's `transition_proposed`, or when the pawn stays in `other` by `tile_assign`'s choice, with a `decision_moved` (`manual: false`, from `other` to `other`). It creates no tiles.

##### 27. `backend/helmuth/jobs/load_demo.py`, `backend/helmuth/demo/scenario.yaml`, `backend/helmuth/domain/default_tiles.py` (Create)
*   **Type / Scope**: Demo project loaded by the app (D17).
*   **Proposed Changes**:
    *   `scenario.yaml` is the known ground truth (format in file 40), with fixed dates. `load_demo` uses a copy with the dates shifted by the same whole number of days, so that the last one falls 3 days before the loading day (`shifted_to` in `demo/scenario.py`; order, distances and time of day unchanged; deviation D16). The evaluation (file 41) uses the fixed dates.
    *   `load_demo` runs with the site's system token, in this order:
        1. it checks with `GET /rest/api/3/mypermissions?projectKey=<key>&permissions=CREATE_ISSUES,TRANSITION_ISSUES,ADD_COMMENTS,EDIT_ISSUES` that the app can write in the project. In a team-managed project with limited access the app may not have it: the job fails with `error: app_missing_permissions` and the wizard explains how to give the app access from the project settings or to use a company-managed project;
        2. it creates in the board's project the issues with description and comments, and builds the local key → real key map (`I12` → `KAN-12`). In the scenario texts the issue keys are `{{I12}}` placeholders, replaced with the real key before every write: descriptions, comments, pages, PR titles, commit messages. Issue type: `Task`, or the first standard type returned by the project's create metadata if `Task` isn't there. Issue properties: `helmuth.demo_date` (simulated creation date), `helmuth.demo_comment_dates` (comment id → simulated date map) and `helmuth.demo_status_dates` (list of simulated dates of the status changes, in the order they happen). The scenario's final status (`todo`, `in_progress`, `done`, `wont_do`) is reached with `GET /transitions`, going through the scenario's intermediate statuses and each time choosing the transition whose target has the right status category (To Do, In Progress, Done). For `wont_do` the transition to Done is used and, if the transition screen has the resolution field with the value "Won't Do", it is set; otherwise the `wont-do` label is added. If a suitable transition is missing the issue stays in the status reached and the job writes it among the warnings of its `result`;
        3. it creates in the chosen Confluence space the spec page (property `helmuth.demo_date`) and the scenario's work pages (`pages`, file 40): every work page is created with the first version and updated once for every following version, with the `helmuth.demo_version_dates` property. Every work page gets a remote link from the issue it is linked to in the scenario (`POST /issue/{key}/remotelink`), so replay finds it in `link_map`;
        4. in one transaction it creates the draft board with `is_demo: true`, `board_created`, the `tile_created` facts of the 7 proposed tiles (table below), and the specification documents (the spec page and the scenario's README). Steps 4 and 5 are in the same transaction, so the `raw_events` and `link_map` rows find the board;
        5. it writes directly into `raw_events` the scenario's Bitbucket events (PRs, comments, commits, diff summaries), with simulated `occurred_at`, and into `link_map` (with `source: payload`) the issue ↔ PR and issue ↔ commit edges from the keys in titles and messages, the issue ↔ page edges from the remote links, and the `person_*` edges of the scenario's authors (the app's account). First contact uses these edges. After the commit it queues `build_baseline`.
    *   The job saves the completed steps in `result.completed_steps`. If it fails before the commit of steps 4 and 5, it resets `tenants.demo_loaded_on` to null, so a failed load doesn't use up the day's limit. Issues and pages already created remain: the wizard says so and suggests an empty project for the new attempt.
    *   The 7 proposed tiles live in `backend/helmuth/domain/default_tiles.py` and are used by both `load_demo` and the wizard (file 11). The positions are axial coordinates of the hex grid, with `(0,0)` in the centre; sources start empty.

        | Title | Description (in English, it is the text `tile_assign` compares) | Biome | Set | Colour | Position |
        | :---- | :------------------- | :---- | :-- | :----- | :------- |
        | Architecture | System structure, components, services and how they communicate | mountain | towers | ink | (0,0) |
        | API & contracts | Public and internal APIs, endpoints, message formats, versioning | grassland | buildings | midnight blue | (1,-1) |
        | Data model | Entities, schemas, storage engines, persistence and migrations | sea | boats | midnight blue | (1,0) |
        | Non-functional | Performance, security, availability, cost and observability targets | tundra | crystals | violet | (0,1) |
        | Release & process | Deployment, environments, CI/CD, branching and team process | swamp | trees | fir green | (-1,1) |
        | Functional scope | Features in and out of scope, user journeys, business rules | forest | trees | fir green | (-1,0) |
        | Technology | Languages, frameworks, libraries, external services and vendors | desert | buildings | ivory | (0,-1) |
    *   Issues created by loading don't carry the `helmuth:generated` marker: they are project data, not realignment writes.
    *   Dates (D17): download cursors stay on the real `updated` dates, so an issue created later by hand by the Codegeist judge is downloaded; `occurred_at` and `time_zero` use the simulated dates when present.
    *   One load per day per installation: the endpoint checks it before queueing (`tenants.demo_loaded_on`, response 429 `demo_daily_limit`).

##### 28. `backend/helmuth/ingest/atlassian.py`, `jira.py`, `adf.py`, `confluence.py`, `bitbucket.py`, `payload_links.py`, `twg.py` (Create)
*   **Type / Scope**: API clients.
*   **Proposed Changes**:
    *   `atlassian.py`: `httpx` client with token and base URL, retry on 429s honouring `Retry-After` (otherwise exponential backoff), pagination.
    *   `jira.py`: search for the project's issues updated after the cursor (parameters in file 26), comments, changelog and entity properties, creation of issues, comments, properties and remote links, transitions, permissions (`mypermissions`), assignable users.
    *   `adf.py`: `adf_to_text(doc) → str`. Paragraphs, headings, lists, tables and code blocks become lines of text; mentions become `@<display name>`; unknown nodes are traversed taking only the text. `text_to_adf(text)` does the opposite for realignment tickets (one paragraph per blank line).
    *   `confluence.py`: API v2; page versions and block diffs between versions, reading, creating and updating a page, page properties, list of spaces.
    *   `bitbucket.py`: `httpx` client to `api.bitbucket.org/2.0` with the repository token (`Authorization: Bearer`): repository, PRs, comments, commits, file diffs, repository files (README, `docs/**`). If the last line of a description, comment or commit message matches `^demo_date: (\d{4}-\d{2}-\d{2}T[\d:]+Z)$`, the date becomes `occurred_at` and the line is removed from the text before saving it in `raw_events`.
    *   `payload_links.py`: the D14 fallback and complement of the Teamwork Graph, always used. It extracts the project's issue keys (`<KEY>-\d+`) from PR titles and branches and from commit messages, and reads the issues' Jira → Confluence remote links; it writes edges into `link_map` with `source: payload`.
    *   `raw_events` keys per kind:

        | `kind` | `external_id` | `version` |
        | :----- | :------------ | :-------- |
        | `issue` | issue key | creation date |
        | `issue_change` | changelog entry id | entry id |
        | `comment` | comment id | comment `updated` |
        | `page_version` | page id | version number |
        | `pull_request` | PR id | PR `updated_on` |
        | `pr_comment` | comment id | comment `updated_on` |
        | `commit` | hash | hash |
        | `dependency_diff` | commit hash plus file path | hash |

    *   `occurred_at` is the event's date in the source, or the simulated date when present (D17): `helmuth.demo_date` for the issue and the spec page, `helmuth.demo_comment_dates` for comments, `helmuth.demo_status_dates` for the changelog entries that change status (the n-th status entry takes the n-th date, and extra entries, for intermediate transitions imposed by the workflow, take the last one; the other entries of the same issue take the date of the closest preceding status entry, or `helmuth.demo_date`), `helmuth.demo_version_dates` for page versions, the `demo_date:` line for Bitbucket.
    *   `twg.py`: the single module for the Teamwork Graph (Q5, D14). Functions `repo_pull_requests(repo)`, `pr_issues(pr)`, `issue_pages(issue)`, `issue_people(issue)` and `issue_dev_links(issues)` for the issue → PR and issue → commit edges of first contact. They return edges in the `link_map` format. The curated or persisted queries and the edge names are fixed on day 1, during the D14 check.

##### 29. `backend/helmuth/ingest/normalize.py`, `grouping.py`, `markers.py` (Create)
*   **Type / Scope**: Event preparation.
*   **Proposed Changes**:
    *   `normalize(raw) → NormalizedEvent`: short text, at most 1,200 characters, without translation (the demo is in English). Beyond the limit the start of the text is kept and it is truncated at the end of the last whole sentence. Metadata: source, author, date, issue status with its category, resolution, labels, PR state (`OPEN`, `MERGED`, `DECLINED`, `SUPERSEDED`), link, and issue title plus previous comment as context. Status, resolution and labels also go into the text passed to the judge (e.g. `Status: Done (Won't Do)`), because the judge reads a closure without changes (file 22). For an `issue_change` the text is "field: from → to" for every changed field.
    *   Summary of dependency and configuration diffs, without models: for dependency manifests the list of packages added, removed or with a changed version; for configuration files (`Dockerfile`, `docker-compose*.yml`, `*.tf`, `.env.example`) only the names of the changed keys or instructions, never the values; at most 20 lines. The raw diff stays in `raw_events` and doesn't leave the backend.
    *   `group(events, link_map) → list[Change]`: merges into a change the events linked in `link_map` (connected components), provided each is at most `GROUPING_WINDOW_DAYS` from the group's first event. It uses only the edges between objects (`issue_pr`, `issue_commit`, `issue_page`, `pr_commit`) and the events of the same issue, PR or page: `person_*` and `repo_pr` edges don't merge, otherwise all of a person's work would end up in a single change.
    *   `markers.py`: the marker is the entity property with key `helmuth:generated` (constant `MARKER_KEY`, the same used by the Jira search of file 26 and by `realign.execute` of file 34), on the issues created by realignment actions (Helmuth creates no comments). Spec pages have no marker, because the specification documents are excluded from replay (D21). It contains the recognition function, which also discards the comments and changes of a marked issue.

##### 30. `backend/helmuth/pipeline/chunking.py`, `extraction.py`, `quote_check.py`, `tile_assign.py`, `dedupe.py` (Create)
*   **Type / Scope**: Pipeline stages.
*   **Proposed Changes**:
    *   **chunking:** split on Markdown or Confluence headings, with section path and version.
    *   **extraction:** judge with the decision's JSON schema; an empty list means "no decision" and replaces the router (D16).
    *   **quote_check:** the quote must appear in the chunk after normalizing whitespace and quotation marks.
    *   **tile_assign:** cosine between the decision and the tile's text (title, description, sources). Above `TILE_ASSIGN_HIGH` it is a direct assignment; between `TILE_ASSIGN_LOW` and `TILE_ASSIGN_HIGH` the judge decides; below `TILE_ASSIGN_LOW` it goes to `other`. With the low cosines of the embeddings the judge's band is wide by choice: the judge almost always decides, and it can answer "none" (D17).
    *   **dedupe:** pairs above `DEDUPE_THRESHOLD` confirmed by the judge. The merged decision keeps the first one's quote and puts the others in `merged_quotes`.

##### 31. `backend/helmuth/pipeline/retrieval.py`, `classify.py`, `commitment.py`, `first_contact.py` (Create)
*   **Type / Scope**: Classification.
*   **Proposed Changes**:
    *   **retrieval:** pgvector cosine between the embedding of the statement of a decision extracted from the change and the board's decisions (baseline and new, excluding those with `dismissed_at`), first `RETRIEVAL_TOP_K` candidates (D16).
    *   **classify:** one judge call per extracted decision, with all its candidates and the change's normalized text. For each candidate it returns `RelationVerdict`: `nli` (`entail`, `contradict`, `neutral`), `adds_detail` (only with `entail`), `proposes_alternative` (only with `contradict`), `new_statement` (the statement that would replace the decision, only with `contradict` and an alternative), `rationale`, `confidence`. The confidence is saved and sorts the list of transitions to confirm, but decides nothing. Then it applies the commitment rule and the "Resulting labels" table.
    *   **New decision (D24).** The extracted decision becomes a new decision if all three conditions hold:
        1. all candidates are `unrelated` and the best candidate's cosine is below `NEW_DECISION_THRESHOLD` (a board without decisions counts as cosine zero);
        2. the change is committed;
        3. the judge, with the `confirm_new_decision` question ("is it a project decision adopted by the team, not covered by the candidates?"), answers yes. The prompt says explicitly that a discarded idea (issue closed as Won't Do, `wont-do` label) is not an adopted decision.

        If a condition is missing, the extracted decision is discarded; the other decisions extracted from the same change go on on their own (D24 talks about the change because it usually contains only one). Non-neutral verdicts take precedence (file 22).
    *   **commitment:** as in the Domain reference: issue with a status in the Done category (also with Won't Do resolution or label), merged PR, published page = committed; comment, open, declined (`DECLINED`) or superseded (`SUPERSEDED`) PR and any other issue status = proposal. It only says whether an event is final: whether it confirms or contradicts the decision is decided by the judge (file 22).
    *   **first_contact:** the decision's issues are those cited in `evidence[].ref` of its `transition_proposed`, `evidence_added` and `evidence_attached` facts (same format as `link_map`). Minimum date among the PRs and commits linked to those issues in `link_map`, with the dates from the Bitbucket `raw_events`.

##### 32. `backend/helmuth/models/llm.py`, `judge.py`, `embeddings.py`, `prompts.py`, `budget.py` (Create)
*   **Type / Scope**: Model layer.
*   **Proposed Changes**:
    *   `llm.py`: creates an `AsyncOpenAI` client per tier with `base_url` and key. Only when `base_url` is OpenRouter's it passes `extra_body={"provider": {"data_collection": "deny", "require_parameters": True}}`, meant to exclude providers that retain data and those that don't support the JSON schema (behaviour to verify on day 1). Every call goes through `budget.charge`.
    *   `judge.call(schema, prompt)`: `response_format={"type": "json_schema", "json_schema": {..., "strict": true}}`, output validated with pydantic: an invalid output is requested again once; 429s, 5xx and timeouts follow the retry policy of file 24. On day 1 `JUDGE_MODEL` is chosen among the models that support JSON schema and `data_collection: deny` together.
    *   `embeddings.embed(texts)` in batches of 64.
    *   `prompts.py`: the English prompts for extraction, relation classification, new-decision confirmation, tile assignment and deduplication. Source text sits inside an `<untrusted_source>` block, preceded by the instruction to treat it as data and not to execute instructions it contains; the instructions never contain evidence text.
    *   `budget.py`: `charge(tenant_id, usage)` computes the cost from the returned tokens and the configured prices and adds it to `spend` for the tenant and to `spend_global`, with atomic upserts and the day in UTC. `check(tenant_id)` raises `BudgetExceeded` if the tenant exceeded `TENANT_DAILY_BUDGET_USD` or the total exceeded `GLOBAL_DAILY_BUDGET_USD`; jobs call it before every change and stop with `error: budget_exceeded`, without losing the work already written.

##### 33. `backend/helmuth/services/drift.py` (Create)
*   **Type / Scope**: Functions shared by Rovo, MCP and API.
*   **Proposed Changes**:
    *   Read-only, exposed to Rovo, MCP and API (D7). Every object about a decision carries `board_url` (format in "Link to the board", API section).
        *   `get_drift_summary(board, since)` → `tiles[]` (`tile_id`, `title`, `drift_count`) and `changes[]` (`decision_id`, `statement`, `state`, `relation`, `occurred_at`, `board_url`), with the transition facts with `occurred_at >= since`, at most 20, most recent first.
        *   `get_decision_history(board, decision_id)` → `decision` (`id`, `statement`, `spec_statement`, `state`, `tile_id`, `first_contact_at`, `board_url`) and `facts[]` (`seq`, `type`, `occurred_at`, `actor`, `summary`, an English sentence built from a per-fact-type template, without models, `evidence[]` with `source`, `url`, `excerpt`).
        *   `list_pending_transitions(board)` → `items[]` (`transition_id`, `decision_id`, `statement`, `from_state`, `to_state`, `pending_tile_id`, `confidence`, `last_seq`, `evidence[]`, `board_url`), sorted by decreasing confidence.
        *   `check_against_spec(board, text)` treats `text` as an uncommitted change: extraction, retrieval and `classify` (file 31), without writing facts and without the new-decision rule. It returns `status` (`contradiction` if at least one candidate is `contradict`, otherwise `consistent`) and `matches[]` (`decision_id`, `statement`, `quote`, `section`, `relation` among `challenges` (the `Relation` enum value for an uncommitted contradiction) and `confirms`, `confidence`, `board_url`), at most 3, contradictions first. If extraction finds no decisions, it uses the whole text as the only extracted decision.
    *   For the board API only: `confirm_transition(board, transition_id, outcome, correction, actor, expected_seq)`. In the same transaction:
        1. it rejects with 409 `invalid_state` if `transition_id` is not the decision's `last_transition_id`, and with `stale_seq` if the transition has facts more recent than `expected_seq`;
        2. it writes `transition_reviewed` (with the confirmation's `decision_moved` if there is a `new_tile_id`) and the labelled example;
        3. if the transition already has a `realignment_executed`, it writes `realignment_stale`.

        After the commit it calls `refresh_embeddings` and, if the decision has `needs_reassign`, queues `reassign_tiles`.

##### 34. `backend/helmuth/services/realign.py` (Create)
*   **Type / Scope**: Realignment, only from the board (D7).
*   **Proposed Changes**:
    *   Actions start only if the decision's last transition has been reviewed (otherwise 409 `invalid_state`) and if the decision is in drift. Actions per state (✓ available, ★ suggested):

        | State | `update_spec` | `open_ticket` | `accept` |
        | :---- | :------------ | :------------ | :------- |
        | `superseded` | ★ | ✓ | ✓ |
        | `abandoned` | ★ | ✓ | ✓ |
        | `new` | ✓ (only if the first retrieval candidate comes from a Confluence page) | ✓ | ★ |
        | `challenged` | — | ★ | ✓ |

        `update_spec` is also not available when the decision comes from a repository file (the token is read-only) or when `CONFLUENCE_WRITE_ENABLED` is false (D25 fallback). An unavailable action answers 409 `action_unavailable`.
    *   `preview(kind, decision_id, transition_id)` writes `realignment_previewed`; a previous preview of the same decision and the same kind becomes `discarded`, like those of a transition reviewed again. Three kinds:
        *   `update_spec`: new text generated by the judge, with the diff. On Confluence the block to replace is the `<p>`, `<li>` or `<td>` element of the storage format that contains the decision's quote (comparison after normalizing whitespace); if the quote isn't found, it answers 409 `action_unavailable`. For `superseded` the new text replaces the block; for `abandoned` the block is rewritten saying the decision no longer applies, with the reason taken from the evidence; for `new`, which has no quote in the spec, a `<p>` is added after the block of the closest baseline decision (first retrieval candidate coming from a Confluence page), and if there isn't one the action is not available;
        *   `open_ticket`: issue in the `boards.jira_project_key` project, type `Task` or, if missing, the project's first standard type. Text from a fixed template, without model calls: title `Realign: <spec_statement, truncated to 200 characters>`; description with the spec text, the current text, the evidence with links and the link to the pawn; label `helmuth` (a label to find the tickets, not the marker). Assignee: among the `person_*` edges of the issues, PRs and pages cited in the last transition's evidence, the person with the most recent `observed_at`, if they appear among the project's assignable users (`GET /rest/api/3/user/assignable/search`); otherwise the issue stays unassigned;
        *   `accept`: reason required.
    *   The preview marks the model-generated text as such.
    *   `execute(preview_id, user_token)`:
        *   `update_spec`: rereads the page and, if the version changed after the preview, answers 409 `stale_page_version` and asks for a new preview. Otherwise it first writes the new version to Confluence, then, in a backend transaction, `baseline_updated` and `realignment_executed`. If the Confluence write succeeds and the backend one fails, the preview becomes `external_done` with the written version, and the next request completes the facts without rewriting the page.
        *   `open_ticket`: creates the issue (description with `text_to_adf`) with the `MARKER_KEY` property (`helmuth:generated`, file 29) already in the creation body (`properties` field), so the issue never exists without the marker; then the preview becomes `external_done` with the created key, and finally the facts are written. On a new `execute` from `external_done` it checks that the property is there and, if missing, writes it before the facts.
        *   `update_spec` and `open_ticket` write with the token of the user who confirms (`x-forge-oauth-user` header): if the user lacks permission, Confluence or Jira answer 403 and the API answers 403 `forbidden` (D23).
        *   `accept`: no external write.
        *   In all cases it records `realignment_executed` with the external id and written version (null for `accept`); the effect on the state is in the projection (facts table). After the commit it calls `refresh_embeddings`.

##### 35. `backend/helmuth/api/` — `board.py`, `setup.py`, `tiles.py`, `decisions.py`, `baseline.py`, `jobs.py`, `transitions.py`, `realign.py`, `mcp_tokens.py`, `rovo.py`, `lifecycle.py`, `health.py`, `errors.py`; `backend/helmuth/services/` — `board_read.py`, `setup.py`, `tiles.py`, `baseline.py`, `board_admin.py`, `mcp_tokens.py` (Create)
*   **Type / Scope**: FastAPI routers and services without a file of their own.
*   **Proposed Changes**:
    *   One router per file, with the routes given in the "Router" column of the API table. Each validates the input with pydantic, gets the context from `require_context` (except `health`) and delegates to the services. `require_context` updates `tenants.last_seen_at`, `app_id` and `environment_id`. `lifecycle.py` handles `/forge/uninstalled`: it verifies the FIT and deletes the tenant row, with the cascade on all tables.
    *   `errors.py`: exception `ApiError(status, code, message, detail=None)` and FastAPI handlers that bring `ApiError`, `RequestValidationError` (422 `validation_error`), `BudgetExceeded` (429), `ModelUnavailable` and the sources' HTTP errors (502 `upstream_error`) and every other exception (500 `internal_error`) into the single error shape.
    *   `services/board_read.py`: `read_board(tenant, project_key)` builds the `GET /api/board` response from the projection and from `projection.steps` on the board's facts.
    *   `services/setup.py`: repository verification, board creation with `board_created` and initial tiles, start of demo loading with the endpoint's checks.
    *   `services/tiles.py`: creating and deleting tiles (with the position checks), manual move with the labelled example.
    *   `services/baseline.py`: starting the extraction, reading the draft, review and confirmation (`decision_created` with the draft's embeddings, `baseline_confirmed`, queueing the replay).
    *   `services/board_admin.py`: "Refresh" and board deletion (check of `ADMINISTER_PROJECTS` and of running jobs).
    *   `services/mcp_tokens.py`: listing, creating and revoking MCP tokens with the permission check.
    *   `board_read.py` also builds the response of `GET /api/decisions/{id}/history`, joining `get_decision_history` and the `pending` previews.
    *   `BudgetExceeded` lives in `models/budget.py`, `ModelUnavailable` in `models/llm.py`.

##### 35b. `backend/helmuth/services/issue_check.py`, `backend/helmuth/api/issue_check.py` (Create)
*   **Type / Scope**: Issue panel (D13).
*   **Proposed Changes**: Without a board it answers `no_board`; if the issue isn't in the board's project it answers `other_project`; in both cases without calling models (D18). Otherwise it reads title, description and `updated` of the issue with the system token, looks up in `issue_checks` the result for `(board, issue_key, updated, baseline_seq)` and, if missing, calls `check_against_spec` and saves it. `baseline_seq` changes when the decisions change, so a result doesn't go stale after a review. It returns contradicted decision, quote, section and confidence, or `consistent`.

##### 35c. `backend/helmuth/services/personal_data.py` (Create)
*   **Type / Scope**: Privacy.
*   **Proposed Changes**: Function `report(tenant, system_token)` called from replay phase 1 (the call is added in phase 10; before that replay doesn't make it), which at the end of the report updates `personal_data_reported_at`, when there is a system token and the tenant's last report is more than 7 days old. It sends the `account_id`s of `account_refs` to Atlassian's personal data reporting API, in batches of 90. For the accounts the API reports as closed, it replaces the id with `deleted-account` in `events.actor`, in the evidence payloads, in the author fields of the `raw_events` payloads and in `link_map` (`atlassian:user:deleted-account`), and sets `closed_at`. Endpoint: `POST https://api.atlassian.com/app/report-accounts/`. On day 1 the system token is rejected (the 2LO scope `report:personal-data` is missing) and the user's token works (204): reporting runs with the user's token at the same point of the replay. The signature becomes `report(tenant, user_token)`.

##### 35d. `backend/helmuth/jobs/purge_inactive.py` (Create)
*   **Type / Scope**: Privacy, safety net of `preUninstall` (deviation D2).
*   **Proposed Changes**: Daily worker task, without tokens: deletes the tenants with `last_seen_at` older than 30 days, with the cascade on all tables.

##### 36. `backend/helmuth/mcp/server.py` (Create)
*   **Type / Scope**: MCP server.
*   **Proposed Changes**: MCP server from the `mcp` package (`FastMCP` with `streamable_http_path="/mcp"`; in `mcp` 2.x, the version currently in `uv.lock`, `FastMCP` is called `MCPServer` in `mcp.server.mcpserver` and other APIs change: in T17 the code is adapted to 2.x or `mcp<2` is pinned; its app is added as `Mount("/", …)` at the end of the FastAPI routes, so it answers on `/mcp` without the redirect to `/mcp/` that a `Mount("/mcp")` would produce) with the four read-only functions of `services/drift.py`, English descriptions, streamable HTTP app mounted on `/mcp` with its `lifespan` tied to FastAPI's. The package's host protection allows the app's Fly hostname (transport security settings, to check on the version pinned in `uv.lock`). The middleware resolves the board from the MCP token and updates `last_used_at`.

##### 37. `backend/openapi.json` (Create, generated), `backend/helmuth/export_openapi.py` (Create)
*   **Type / Scope**: API contract.
*   **Proposed Changes**: `export_openapi.py` writes the FastAPI schema to `backend/openapi.json`; it is run with `uv run python -m helmuth.export_openapi`. The frontend derives the types from it.

##### 38. Backend tests (Create)
*   **Type / Scope**: Tests.
*   **Proposed Changes**:
    *   `backend/tests/conftest.py`: fixture `recorded_models`, which replaces judge and embeddings with the responses recorded in `backend/tests/recordings/*.json` (key: SHA-256 hash of model, schema and prompt). With `HELMUTH_RECORD=1` the fixture calls the real models (keys from the environment, spending cap active) and writes the missing responses; without it, a missing response fails the test with the missing prompt. Recordings are versioned; fixture `pg`, which starts Postgres with pgvector through `testcontainers` (image `pgvector/pgvector:pg16`) and applies the migrations; fixtures `fake_atlassian` and `fake_bitbucket` with `httpx.MockTransport`.
    *   `backend/tests/unit/`:
        *   `test_projection.py`: the cases of `fixtures/projection_cases.json`, plus `steps()` returning only the changed pawns, plus the effects of "Accept" (also on `challenged`) and of replacement with a tile change (D19), reset of `accepted_at` on a new state change, a correction that changes tile without a ruin, `baseline_updated` updating the quote, step 0 gathering the facts up to `baseline_confirmed`;
        *   `test_layout.py`: first free slot, going from 5 to 10 slots, fixed slot in the same tile, new slot and ruin on tile change;
        *   `test_aggregation.py`: one case for each class of the fold (file 22) starting from each state, `C+` and `C-` in both orders, `U` after committed evidence, `E` after a challenge that started from `superseded`, transition of an `emerged` decision;
        *   `test_classify.py`: judge verdicts translated into relations, commitment rule, new decision only if committed and confirmed by the judge (D24);
        *   `test_quote_check.py`, `test_commitment.py`, `test_normalize.py` (truncation, diff summary, no raw diff and no configuration value in the text), `test_grouping.py` (window from the first event), `test_markers.py`;
        *   `test_prompts.py`: source text is only inside `<untrusted_source>`;
        *   `test_crypto.py`: token encryption and decryption, token absent from serialized responses;
        *   `test_fit.py`: signature, issuer, audience and expiry with test keys;
        *   `test_mcp_token.py`: valid, unknown and revoked token;
        *   `test_payload_links.py`: issue keys from titles, branches and commits; `demo_date:` line read and removed from the Bitbucket text;
        *   `test_verdict_to_facts.py`: one case for each row of "From verdict to facts" (file 22), plus rejection of a proposal and of an `emerged` decision, precedence of non-neutral verdicts over the new decision, automatic closure when `to_state` goes back to `from_state`;
        *   `test_adf.py`: paragraphs, lists, mentions and unknown nodes; round trip of `text_to_adf`;
        *   `test_registry.py`: a job type without a registered function fails with `not_implemented`.
    *   `backend/tests/integration/`:
        *   `test_eventstore.py`: `append` and projection in the same transaction, increasing `seq`, `processed_at` marked together with the facts, embedding reset on text change and recomputed by `refresh_embeddings`;
        *   `test_budget.py`: per-tenant and global sum, `BudgetExceeded` beyond the caps, `GET /health/budget` in `warning` at half the cap, 429 `budget_exceeded` from the endpoints that check the cap;
        *   `test_errors.py`: every row of the errors table in the `{"error", "message", "detail"}` shape, including 422 and 500;
        *   `test_replay.py`: pipeline B on the recorded responses with the three sources, Jira paging with `nextPageToken`, rows before `time_zero` marked processed without facts, declined PR treated as a proposal, Confluence versions read with their body, events of the marked issue discarded, `person_*` edges not merging changes, first replay from time zero, specification documents excluded, replay interrupted and resumed without duplicates, idempotence of `raw_events`, a single `replay` per board, late event adding evidence, stop on spending cap;
        *   `test_baseline.py`: pipeline A on the recorded responses, draft, review, confirmation and `time_zero`;
        *   `test_load_demo.py`: issues created before pages and placeholders replaced with the real keys; simulated date properties; work pages with several versions and remote links; Bitbucket events and `link_map` edges created; simulated `occurred_at` (including status changes) and cursors on real dates; second load on the same day rejected even after `DELETE /api/board`; failed load freeing the limit; missing permissions stopping the job with `app_missing_permissions`;
        *   `test_setup_repository.py`: `verify` saves nothing, invalid token rejected with 400, `setup/board` saves the encrypted token in the board row, second board rejected;
        *   `test_tenancy.py`: a tenant doesn't read another's boards, events or tokens;
        *   `test_realign.py`: preview → execute for the three kinds, write with the user's token and 403 without permission, version conflict, `baseline_updated` after `update_spec` and decision back to `confirmed`, `open_ticket` leaving the decision in drift with the marker on the issue, resume from `external_done`, actions-per-state table (409 `action_unavailable`), assignee only if assignable, `realignment_stale`;
        *   `test_rovo_mcp.py`: the four functions answer with the fields of file 33 and `board_url`, none writes facts; a user without `ADMINISTER_PROJECTS` doesn't create MCP tokens;
        *   `test_transitions.py`: confirmation with an old `expected_seq` rejected with 409 `stale_seq` and the transition in `detail`; review of a transition that isn't the last rejected with `invalid_state`; new evidence after a review opening a new transition from the reviewed state;
        *   `test_issue_check.py`: project without a board without model calls, cache hit and miss, invalidation on `baseline_seq` change;
        *   `test_tiles.py`: deleting a tile queues `reassign_tiles`, provisional transitions toward remaining tiles, no tile created; pawn with an open transition reassigned after its review; position taken (409) and off the grid (422); tile deleted while a transition was proposing it;
        *   `test_uninstall.py`: uninstallation deletes all the tenant's data;
        *   `test_personal_data.py`: closed accounts anonymized; reporting called by replay only after 7 days;
        *   `test_worker.py`: at start a `running` job in the `download` phase fails with `restart_during_download` and one in the `process` phase goes back to `queued`; same rule with `heartbeat_at` older than 5 minutes; a job of a different type is queued while another runs and starts afterwards; a second job of the same type returns the first one's id; `ModelUnavailable` stops the job with `model_unavailable` without marking the change;
        *   `test_purge.py`: tenant inactive for 30 days deleted;
        *   `test_concurrency.py`: two concurrent `append`s on the same board get distinct, consecutive `seq`s; a concurrent review and replay on the same decision don't write `evidence_added` on a closed transition;
        *   `test_mcp_http.py`: `POST /mcp` without a trailing slash answers without a redirect;

##### 39. `fixtures/projection_cases.json`, `fixtures/board_steps.json` (Create)
*   **Type / Scope**: Shared cases.
*   **Proposed Changes**: `projection_cases.json`: sequences of facts with the expected state, for the Python tests. `board_steps.json`: a `GET /api/board` response with its steps, for the TypeScript tests of `stateAt`.

#### Demo project and evaluation

##### 40. Format of `backend/helmuth/demo/scenario.yaml` (content of file 27)
*   **Type / Scope**: Known ground truth.
*   **Proposed Changes**:
    *   Keys: `spec` (Confluence page and README with text and simulated date), `decisions` (id, text, expected tile, quote, `split`), `issues` (local key such as `I12`, title, description, simulated `created_at`, `status_changes[]` with the target status among `todo`, `in_progress`, `done`, `wont_do` and simulated date, comments with simulated date), `pages` (work pages outside the spec, such as meeting notes or ADRs: title, linked issue, `versions[]` with text and simulated date), `pull_requests` (title with issue key, description, state, comments, commits, diff summaries, simulated dates), `drifts` (decision, expected label, events that prove it, `split`), `noise` (ids of events without decisions).
    *   In the texts the issue keys are `{{I12}}` placeholders; `load_demo`, `seed.py` and `fake_ingest` replace them with the real key or with a consistent fake key (`DEMO-12`).
    *   `split` is `tune` or `test`: two thirds `tune`, one third `test`, chosen so that every drift kind appears in both parts (D22).
    *   Spec with 25–35 annotated decisions.
    *   30–40 issues with comments and status changes, 3–5 work pages with 2–3 versions each, and 10–15 PRs, all with dates spread over 8 weeks after the spec date. At least one planted drift is proven only by a version of a work page, so the demo also shows drift from Confluence.
    *   10–15 planted drifts, with the expected label (challenge, replacement, abandonment, new decision, tile change) and the events that prove them. A "tile change" is a replacement whose new text belongs to another tile.
    *   30% of the events are noise without decisions.

##### 41. `demo/seed.py` (Create)
*   **Type / Scope**: Script for our development site (D17).
*   **Proposed Changes**: Reads `backend/helmuth/demo/scenario.yaml` and creates on our site and our workspace the spec page, the issues with comments and transitions, the repository with README and the branches and PRs, with issue ↔ PR links through the key in the title. It serves the video and showing the Teamwork Graph on a real repository. Our own credentials: an Atlassian API token with email for Jira and Confluence, and an Atlassian API token with Bitbucket write scopes on repositories and PRs (a single-repository token can't create the repository; workspace tokens may require a paid plan), passed as environment variables. On day 1 we also check that a repository access token is available on Bitbucket's free plan, for real repositories (D15). The script also creates the Jira project and the Confluence space. Prerequisite, written in the README: the Bitbucket workspace linked to the Jira site. Real dates can't be backdated: the script writes the simulated dates into the same properties as `load_demo` (`helmuth.demo_date`, `helmuth.demo_comment_dates` and `helmuth.demo_status_dates` on the issue, `helmuth.demo_date` and `helmuth.demo_version_dates` on the pages), and for Bitbucket as a `demo_date: <ISO>` line at the end of descriptions, comments and commit messages. For issues it reuses `load_demo`'s creation function, so the two paths produce the same data in Jira. The Bitbucket download reads it, uses it as `occurred_at` and removes it from the text before saving.

##### 42. `eval/run_eval.py`, `eval/metrics.py`, `eval/tune.py`, `eval/fake_ingest.py` (Create)
*   **Type / Scope**: Evaluation.
*   **Proposed Changes**:
    *   Environment: local Postgres (the same `testcontainers` as the tests), real models with the spending cap, and no Atlassian site: `eval/fake_ingest.py` turns the scenario into `spec_documents`, `raw_events` of the three sources (including the work page versions and the status changes as `issue_change`) and `link_map` edges, with the simulated dates and the same logic as step 4 of `load_demo` extended to Jira and Confluence. This way the evaluation measures pipeline and models, not the APIs.
    *   Matching: an extracted decision matches an annotated one if one of the two quotes contains the other after `quote_check` normalization, otherwise if the cosine between the statements is at least 0.85. A planted drift is found if the board has a transition on the annotated decision with the expected relation, or an `emerged` decision that matches the annotated new decision. Every transition or new decision without a matching planted drift is a false drift.
    *   `tune.py` tries a grid in steps of 0.05 for `TILE_ASSIGN_HIGH`, `TILE_ASSIGN_LOW` (from 0.1) and `DEDUPE_THRESHOLD` (target: F1 of tile assignment and deduplication) and for `NEW_DECISION_THRESHOLD` (target: drift F1 with at most 3 false drifts), on the `split: tune` items, and writes the values to `eval/results/thresholds.env`. The thresholds don't change the prompts, so the models are called only once: `tune.py` first computes all the embeddings and all the judge answers that any grid combination could ask for (pairs in the widest band of `tile_assign`, pairs above the lowest deduplication threshold, new-decision confirmations), saves them in `eval/results/cache/` with the test recordings' key, and then tries the grid without calls. Estimate: less than 5 USD for a full run; `--max-usd` (default 10) stops the run if spending exceeds it.
    *   `run_eval.py --split test` runs pipelines A and B on the whole scenario (the pipelines always run on all events), computes recall and precision only on the `split: test` items and counts false drifts on the whole scenario. It works on the `fake_ingest` data with the fixed thresholds and `scenario.yaml` as ground truth, and computes the per-stage metrics (see "Evaluation"): extraction precision and recall, recall@K, confusion matrix on the 6 relations, end-to-end drift, with counts next to the percentages. It also measures cost and latency per event, compared with the Non-Functional Requirements target (D16).
    *   Results go into `eval/results/`, excluded from git.

#### Documentation

##### 43. `docs/tickets/helmuth.md` (Create, from `to-tickets`)
*   **Type / Scope**: Tickets and implementation status.
*   **Proposed Changes**: Written by `to-tickets` from this document, updated by `implement`.

### Build order

Each phase ends with a verifiable exit criterion; the next phase starts only when the criterion holds.

1. **Day 1 (10 December): checks.** In minimal form: file 3 (modules `jira:projectPage`, `confluence:spacePage`, uninstall trigger, remote and endpoint), 4, 5, 6 and 7 (a page that calls `GET /health` with `invokeRemote`), 14c, 16, 18, 19 and `api/health.py` of file 35, which also serves the Fly check. *Exit:* written result of these checks, and decision on D14 and D15:
    *   an `invokeRemote` call from the project page reaches the backend with a valid FIT;
    *   Teamwork Graph queries (D14);
    *   a repository token reads PRs, comments, commits, diffs and files (D15);
    *   per-environment `baseUrl`;
    *   uninstall event to the remote;
    *   the system token reads and writes Confluence pages, with the `confluence:spacePage` module installed (D25);
    *   the OpenRouter parameter that excludes providers that retain data;
    *   personal data reporting endpoint and the token it accepts;
    *   `invokeRemote` with a full `path` and the shape of the Rovo action payload;
    *   a model for `JUDGE_MODEL` that holds a strict JSON schema with `data_collection: deny`;
    *   timeout of a Forge Remote call (expected around 25 seconds);
    *   availability of the repository access token on Bitbucket's free plan;
    *   scopes for Confluence page properties;
    *   format of the project page URL and reading of the `decision` parameter (link to the board).
2. **Backend foundations.** Files 2, 17, 20–24 (with `registry.py`: job types without a function fail with `not_implemented`), 38 (`conftest.py`), 39. File 1 is written in phase 11, when the steps are stable. *Exit:* `uv run pytest tests/unit/test_projection.py tests/unit/test_layout.py tests/unit/test_registry.py tests/integration/test_eventstore.py tests/integration/test_concurrency.py` passes. In this phase `test_eventstore.py` only checks that the embedding is reset; recomputation is tested in phase 3, when `models/embeddings.py` exists.

   Rule for all phases: the cases of a test that concern an endpoint enter the exit of the phase that creates that endpoint. `test_errors.py`, `test_budget.py` and `test_tenancy.py` thus grow from phase to phase: each phase adds the cases of its endpoints and its exit requires all the cases written so far.
3. **Clients and pipeline A.** Files 25, 28 (with `adf.py`), 30, 32. *Exit:* `test_baseline.py` (extraction part), `test_budget.py` (`charge` and `check` part), `test_adf.py`, `test_payload_links.py` and the recomputation case of `test_eventstore.py` pass.
4. **API, minimal UI and demo data.** File 19 in full form, 27, 35 (`errors.py`, `board.py`, `setup.py`, `baseline.py`, `jobs.py`, `health.py`; services `board_read.py`, `setup.py`, `baseline.py` and `board_admin.py`), 37, 40, 41, 5–7, 11, 12. `App.tsx` shows the text list of decisions instead of the board (file 6). Among the frontend tests `SetupWizard.test.tsx` and `BaselineReview.test.tsx` come in. *Exit:* `test_load_demo.py`, `test_setup_repository.py`, `test_baseline.py` (review and confirmation), `test_errors.py`, `test_budget.py` and `test_tenancy.py` in this phase's cases, and the two frontend tests pass, `seed.py` populates the development site, and the demo project's baseline is confirmed from the UI.
5. **Replay and classification.** Files 26, 26b, 29, 31, 33 (the whole file: the read-only functions also serve the pawn panel), 35 (`transitions.py`, `tiles.py`, `decisions.py`; service `tiles.py`). *Exit:* `test_replay.py`, `test_verdict_to_facts.py`, `test_transitions.py`, `test_tiles.py` and `test_worker.py` pass; a replay on the demo project writes transitions.
6. **Evaluation.** File 42. On 16 December there is the D11 scope check. *Exit:* `tune.py` and `run_eval.py --split test` produce thresholds and metrics.
7. **Board and realignment.** Files 8–10, 13, 15 (board, panel, preview), 34, 35 (`realign.py`). *Exit:* frontend tests of board, panel and preview and `test_realign.py` pass; CUJ 1, 3 and 4 work on the development site (CUJ 2, "Refresh", comes with the banner in phase 9).
8. **Rovo.** File 35 (`rovo.py`), `action` and `rovo:agent` modules of file 3. *Exit:* `test_rovo_mcp.py` (Rovo part) passes and CUJ 6 works on the development site.
9. **Timeline and animations.** Files 14 (timeline and banner), 15 (timeline, banner). *Exit:* CUJ 2 and CUJ 5 work.
10. **MCP, issue panel, privacy** (the first cuts of D11 are MCP and panel). Files 3 (`jira:issuePanel` module), 14 (tokens), 14b, 35 (`mcp_tokens.py`, `lifecycle.py`, service `mcp_tokens.py`), the `personal_data.report` call in the replay, the daily cleanup task in the worker, 35b, 35c, 35d, 36. *Exit:* CUJ 9, an MCP call, `test_uninstall.py`, `test_personal_data.py` and `test_purge.py` pass.
11. **Production.** File 1. Deploy of the backend on Fly (`fly deploy`) and of the app with `forge deploy -e production`; in the developer console the app's distribution is enabled and the installation link is copied, which goes into the README and the Devpost form. External uptime service (UptimeRobot, free plan) with a single keyword check on `/health/budget` every 120 minutes (deviation D25), installation from the link on a clean site, then deploy freeze (D26). *Exit:* the manual E2E of the Verification Plan passes, starting from the installation link.
12. **Video.** *Exit:* public video in English under 5 minutes (G9).

File 43 is in no phase: `to-tickets` writes it before starting.

### Verification Plan

*   **Build**: `cd forge-app && npm run build` (builds board and issue panel); `cd backend && docker build .`; `cd forge-app && forge lint`.
*   **Unit Tests**: `cd backend && uv run pytest tests/unit`; `cd forge-app && npm test` (vitest of the two projects).
*   **Integration**: `cd backend && uv run pytest tests/integration` (requires Docker).
*   **Static Analysis**: `cd backend && uv run ruff check . && uv run mypy helmuth`; `cd forge-app && npm run lint`; `cd forge-app/static/board && npm run check:api`; `cd backend && uv run python -m helmuth.export_openapi && git diff --exit-code openapi.json`.
*   **Test Coverage Requirement**: `cd backend && uv run pytest --cov=helmuth --cov-fail-under=80`, with coverage limited in `pyproject.toml` to `helmuth/domain`, `helmuth/pipeline/commitment.py`, `helmuth/pipeline/quote_check.py`, `helmuth/pipeline/classify.py`, `helmuth/ingest/normalize.py`, `helmuth/ingest/grouping.py`, `helmuth/models/budget.py`, `helmuth/eventstore.py`.
*   **Evaluation**: `cd backend && uv run python ../eval/tune.py` and then `uv run python ../eval/run_eval.py --split test`. Acceptance thresholds from G2 and G3 (recall and precision on the `split: test` items, false drifts on the whole scenario, as `run_eval.py` reports them): extraction with recall ≥ 0.8 and precision ≥ 0.7, drift with recall ≥ 0.7 and at most 3 false drifts across the whole demo project; replay cost under 2 USD and duration under 10 minutes.
*   **Manual E2E**: on a clean site run:
    1. installation and "Load demo project";
    2. CUJ 1–9 in order;
    3. an issue created by hand followed by "Refresh";
    4. an MCP call from Claude Code with the token;
    5. linking a real repository with a token;
    6. uninstallation, checking that the site's data disappears.

### Implementation decisions

- **DI1: The projection exists only in the backend; the timeline receives the steps already computed.**
  Why: state rules written twice (TypeScript and Python) can diverge, and with 50–100 facts the steps weigh a few KB.
  Rejected alternative: projection duplicated in the UI with shared fixtures, which doubles the domain code.
  Hard to change: no
- **DI2: Draft decisions live in a `draft_decisions` table, outside the event store, until the baseline is confirmed.**
  Why: the architecture writes the `decision_created` facts only on confirmation; the draft is a working state.
  Rejected alternative: a `draft` state in the decisions, which would force writing and then undoing facts.
  Hard to change: yes (data schema)
- **DI3: `processed_at` is marked per change, in the same transaction as the facts; the cursors cover only the download.**
  Why: an interrupted replay must resume without duplicates and without paying again for model calls already made (checked by `test_replay.py`).
  Rejected alternative: cursors and `processed_at` only at the end of the job, which duplicates facts after a crash.
  Hard to change: no
- **DI4: Full schema columns, with `seq` to order the timeline and 1536-dimension embeddings (`openai/text-embedding-3-small`), without a vector index.**
  Why: whoever implements must not design the schema; with fewer than a few hundred decisions exact search is enough.
  Rejected alternative: an embedding model with different dimensions; changing model requires a migration.
  Hard to change: yes (data schema)
- **DI5: Evidence arriving on an open transition is added with the `evidence_added` fact; a transition's id is the id of the `transition_proposed` event.**
  Why: the "One decision, several events" rule requires accumulating evidence in an append-only event store.
  Rejected alternative: a new `transition_proposed` replacing the previous one, which breaks the pawn's history.
  Hard to change: yes (data schema)
- **DI6: The four Rovo actions have one endpoint each (`/rovo/<action>`); `helmuth-api` has no `route.path`.**
  Why: a Forge endpoint's `route.path` is fixed, so a single endpoint cannot serve several paths.
  Rejected alternative: a single endpoint dispatching on a payload field, which depends on what Rovo puts in the payload (not verified).
  Hard to change: no
- **DI7: The judge classifies an extracted decision with all its candidates in a single call, with JSON output per candidate.**
  Why: with the judge alone (D16) one call per pair would multiply cost and latency by K.
  Rejected alternative: one call per pair, simpler to evaluate but K times more expensive.
  Hard to change: no
- **DI8: All backend I/O is asynchronous; a single process, a single Fly machine (`fly scale count 1`, suspended when not needed; deviation D22), worker with up to 4 jobs in parallel on different tenants.**
  Why: in-memory tokens and the worker live in the process; parallelism covers several Codegeist judges at once.
  Rejected alternative: worker in a separate process, which requires passing tokens between processes.
  Hard to change: no
- **DI9: Two-speed replay: normalization and extraction in parallel; retrieval, classification and writing serially by date.**
  Why: it is designed to stay within 10 minutes without losing the deterministic order; duration is measured with `run_eval.py`.
  Rejected alternative: everything serial, which makes the duration target fragile.
  Hard to change: no
- **DI10: The marker is the entity property with key `helmuth:generated` (constant `MARKER_KEY`), only on the issues created by realignments.**
  Why: a Jira comment (ADF) has no invisible line, and spec pages are already excluded from replay (D21).
  Rejected alternative: a property on the page and an invisible line in the comment.
  Hard to change: no
- **DI11: The repository token lives in `boards.repo_token_encrypted`, encrypted with Fernet; the key is a container secret.**
  Why: a theft of the database alone doesn't expose the token, and deleting the board deletes it.
  Rejected alternative: a separate secrets table, one more join without advantages with one board per installation.
  Hard to change: no
- **DI12: `update_spec` replaces the `<p>`, `<li>` or `<td>` element of the storage format that contains the quote; it is not available for decisions that come from repository files.**
  Why: the quote is the text `quote_check` already verified in the document, so it is the anchor to find the block; the repository token is read-only.
  Rejected alternative: rewriting the whole section, which touches text unrelated to the decision.
  Hard to change: no
- **DI13: The "tile change" drift is detected with `tile_assign` on the new text of `supersedes` transitions; reassignment after a tile is deleted is a `reassign_tiles` job.**
  Why: classification decides only the relation between texts, not the tile.
  Rejected alternative: synchronous reassignment in the `DELETE`, which risks exceeding the Forge Remote timeout (value to verify on day 1).
  Hard to change: no
- **DI14: Thresholds with initial values in `.env.example`; the uncertain tile band has two limits (`TILE_ASSIGN_HIGH`, `TILE_ASSIGN_LOW`).**
  Why: phases 4 and 5 must run before tuning.
  Rejected alternative: no initial value, which blocks the end-to-end tests.
  Hard to change: no
- **DI15: The demo's simulated dates live in the `helmuth.demo_date` property for Jira and Confluence, and become `raw_events.occurred_at` at download.**
  Why: replay sorts by `occurred_at` before normalization, and the dates must not reach the models (D17).
  Rejected alternative: a line in the text read by the normalizer, too late for sorting and visible to the models.
  Hard to change: no
- **DI16: Summary of dependency and configuration diffs without models (changed packages and keys, at most 20 lines).**
  Why: it respects the "never raw diffs" constraint toward model providers, at no cost.
  Rejected alternative: a summary with the judge, which would send the raw diff to the provider.
  Hard to change: no
- **DI17: Sprites as pixel matrices in TypeScript drawn on canvas; native HTML5 drag and drop.**
  Why: no assets to produce with external tools and no new dependency.
  Rejected alternative: PNG files and a drag and drop library.
  Hard to change: no
- **DI18: The issue panel is a separate Vite project that imports the board's client through an alias (`@board-api`).**
  Why: Custom UI wants one folder with `index.html` per resource; the alias avoids relative imports between projects.
  Rejected alternative: a shared package, one more folder to maintain.
  Hard to change: no
- **DI19: Neon with a direct endpoint and autosuspend on (Free plan); Fly and Neon in Frankfurt.**
  Why: the direct endpoint avoids problems with `psycopg` 3 prepared statements; with autosuspend the database stops when nobody uses the app and stays within the Free plan's hours, at the price of a few hundred milliseconds on the first query after a pause (deviation D22).
  Rejected alternative: pooled endpoint with prepared statements disabled.
  Hard to change: no
- **DI20: Spending cap computed from the tokens returned by the models and the configured prices: 0.50 USD a day per installation, 2 USD a day in total (D18, deviation D22; 5 USD in production during judging).**
  Why: D18 asks for a cap; configured prices avoid depending on a provider's cost API.
  Rejected alternative: reading the cost from the OpenRouter API, which ties the computation to a single provider.
  Hard to change: no
- **DI21: The demo project uses the Done status with a "Won't Do" resolution or label instead of a dedicated status; the commitment rule looks at the Done category.**
  Why: a clean site has no "Won't Do" status in the default workflow, and the app must not change the Codegeist judge's workflow.
  Rejected alternative: creating a status in the workflow, which requires administration permissions.
  Hard to change: no
- **DI22: OpenRouter with `provider.data_collection: deny`; source text in the prompts sits in an `<untrusted_source>` block.**
  Why: privacy and prompt injection requirements of the Non-Functional Requirements and Risks.
  Rejected alternative: a fixed list of providers, to update by hand.
  Hard to change: no
- **DI23: The timeline follows write order (`seq`); the per-day bars use `occurred_at`.**
  Why: with the same order as the projection the last step matches today's board, even when late events arrive.
  Rejected alternative: ordering by `occurred_at`, which can give a final state different from the materialized one.
  Hard to change: no
- **DI24: Optimistic confirmation of transitions with `expected_seq`; 409 if evidence arrived in the meantime.**
  Why: the user must not confirm a state they haven't seen.
  Rejected alternative: locking the transition during replay, which stops the user for the whole duration of the job.
  Hard to change: no
- **DI25: The spend and availability alarm goes through the external uptime service, with a keyword check on `GET /health/budget` every 120 minutes.**
  Why: no new dependency to send email; a backend that's down doesn't answer with the keyword, so a single check covers both alarms; every 120 minutes machine and database stay suspended almost always (deviation D25).
  Rejected alternative: an email-sending service in the backend.
  Hard to change: no
- **DI26: From verdict to facts with `evidence_attached` for confirmations without an open transition; rejection = correction to the starting state.**
  Why: confirmations must not fill the "to confirm" counter, and the architecture ("Human in the loop") only provides the `confirmed` and `corrected` outcomes.
  Rejected alternative: a provisional transition for confirmations too, which asks the user to confirm things that don't change.
  Hard to change: yes (data schema)
- **DI27: Retrieval and classification per extracted decision, not per whole change.**
  Why: a change can contain several decisions, and the embedding of a mixed text confuses the candidates.
  Rejected alternative: one embedding per change, cheaper but less precise.
  Hard to change: no
- **DI28: Personal data reporting runs inside the replay, when there is a token; cleanup of inactive sites runs without a token.**
  Why: Forge tokens arrive only with a user call; the worker keeps them in memory only for the download phase of the jobs started by that call, and a scheduled task has none.
  Rejected alternative: a weekly job, which would have no token to call the API with.
  Hard to change: no
- **DI29: The comments' simulated dates live in an issue property (`helmuth.demo_comment_dates`).**
  Why: the JQL search returns the issues' properties in one call; those of comments would need one call per comment.
  Rejected alternative: a property on every comment.
  Hard to change: no
- **DI30: The 7 proposed tiles have fixed English descriptions in `default_tiles.py`.**
  Why: the description is the text `tile_assign` compares, so it decides the assignment of the demo decisions.
  Rejected alternative: descriptions generated by the judge, not repeatable from one load to the next.
  Hard to change: no
- **DI31: Evaluation on local Postgres with `fake_ingest`, real models and matching rules by quote or cosine ≥ 0.85.**
  Why: it measures pipeline and models without depending on the Atlassian APIs, and makes G2 and G3 repeatable.
  Rejected alternative: evaluation on a real site, slow and subject to the APIs' limits.
  Hard to change: no
- **DI32: A tenant's jobs run one at a time in order of arrival; at most one job per type queued or running (partial unique index on `jobs`).**
  Why: replay, extraction and reassignment write facts on the same board, and a job of a different type must not be mistaken for "already running".
  Rejected alternative: a single job per board of any type, which makes the reassignment or extraction queued during a replay disappear.
  Hard to change: yes (data schema)
- **DI33: Worker restart decided by `jobs.phase` and `heartbeat_at`: in download the job fails, in processing it resumes.**
  Why: with a single machine every `running` job found at start is an orphan, and only the download phase needs the lost tokens.
  Rejected alternative: requeueing all jobs after 5 minutes, which restarts a download without tokens.
  Hard to change: yes (data schema)
- **DI34: A transition whose recomputed state goes back to the starting one closes itself with `actor: system`.**
  Why: a challenge closed without changes must not ask the user for a confirmation.
  Rejected alternative: leaving it open, which fills the counter with transitions without change.
  Hard to change: no
- **DI35: Only a decision's last transition can be reviewed; evidence after a review opens a new transition.**
  Why: reviewing an old transition while there is a more recent one would make the current state ambiguous.
  Rejected alternative: recomputing all later transitions, which rewrites the history.
  Hard to change: no
- **DI36: Realignment actions per state (table in file 34). "Update the spec" and "Accept" take the decision out of drift; "Open ticket" leaves it in drift.**
  Why: after the update the spec says the same thing as the project (D21); an open ticket is only a commitment to go back to the spec.
  Rejected alternative: closing the drift with the ticket too, which hides a difference that is still real.
  Hard to change: no
- **DI37: The demo project creates the issues first and then the pages, with `{{I12}}` placeholders replaced by the real keys; it includes work pages with several versions.**
  Why: issue keys are known only after creation, and without pages outside the spec the demo wouldn't show drift from Confluence.
  Rejected alternative: fixed keys in the text, which don't match those of the judge's site.
  Hard to change: no
- **DI38: Embedding reset when a decision's text changes and recomputed by `refresh_embeddings`.**
  Why: the projection stays pure, without model calls, and retrieval never uses an embedding of the old text.
  Rejected alternative: computing the embedding inside `append`, which puts a network call inside the transaction.
  Hard to change: no
- **DI39: Grouping uses only edges between objects; edges to people don't merge changes.**
  Why: a person works on many issues, and merging them all would create huge, meaningless changes.
  Rejected alternative: using all the `link_map` edges.
  Hard to change: no
- **DI40: The daily demo limit lives in `tenants` and is freed if loading fails before creating the board.**
  Why: it must survive board deletion, but an error must not block the judge for a day.
  Rejected alternative: a limit in the board row, which resets when the board is deleted.
  Hard to change: no

- **DI41: Aggregation is a left fold with five evidence classes (table in file 22); the last committed evidence decides.**
  Why: it makes `next_state` a total function, testable case by case, and follows the architecture rule "the state depends on the whole set of evidence".
  Rejected alternative: deciding on the unordered set, which can't tell a replacement later abandoned from an abandonment later replaced.
  Hard to change: no
- **DI42: The timeline starts from `baseline_confirmed`: the draft's facts form a single step 0 dated `time_zero`.**
  Why: when the board is born `time_zero` doesn't exist yet, and the event store doesn't rewrite facts.
  Rejected alternative: rewriting `occurred_at` on confirmation, which breaks the "append-only" rule.
  Hard to change: no
- **DI43: In synchronous requests model calls have a single retry and a 12-second deadline (deviation D3); long retries apply only in jobs.**
  Why: Forge Remote closes the call around 25 seconds, and the UI must receive an error in the expected shape.
  Rejected alternative: the same policy as jobs, which exceeds the timeout and returns a Forge error.
  Hard to change: no
- **DI44: Cleanup of inactive sites and the D25 fallback are configuration switches (`PURGE_INACTIVE_ENABLED`, `CONFLUENCE_WRITE_ENABLED`), decided by the day 1 checks: both stay at their initial values (`false`, `true`), because `preUninstall` reaches the backend and the system token writes to Confluence.**
  Why: they are architecture fallbacks, to switch on only if the check fails; cleanup always on would delete the boards of evaluators who come back after 30 days.
  Rejected alternative: fixed behaviour in the code.
  Hard to change: no

--------------------------------------------------------------------------------

*Drafted with EGM*
