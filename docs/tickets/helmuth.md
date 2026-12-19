# Tickets — Helmuth

Design doc: docs/designs/helmuth.md (commit e0c7ffe; D27 from commit 7537274)
Criteria approved: yes (2026-12-09); T22 yes (2026-12-10); T23 yes (2026-12-11); T24, T25, T26 and revised T16: yes (2026-12-11); T27 yes (2026-12-11); T28 and T29 yes (2026-12-12)
Test command: `cd backend && uv run pytest` · `cd forge-app && npm test`
Branch: feat/helmuth

States: `todo` · `in-progress` · `awaiting-human` · `done` · `blocked`

References: "Plan, file N" points to file N of "Target Files to Create/Modify" in the design doc; "Plan, phase N" to the "Build order".

---

## T0 · Project foundations and day 1 checks   [done]
Type: setup
Source: Decisions (D10, D14, D15, D25); Plan, introduction, files 2–5, 16, 18; Plan, phase 1
Depends on: —
Existing code touched: `.gitignore`
Executor: claude
Goal: The repository has the folders `forge-app/`, `backend/`, `demo/`, `eval/`, `fixtures/` with working build, test and lint tools. A minimal Forge app, installed on the development site, reaches the backend on Fly. The results of the day 1 checks are written in this ticket's Log and decide D14, D15, D25 and the configuration switches.
Acceptance:
- T0-A1 — Given the freshly cloned repository, when the build, test and lint commands of the Verification Plan are run, then they finish without errors (with zero tests, where there are none yet).
- T0-A2 — Given the backend deployed on Fly with the Neon database, when the Helmuth page of the development Jira project calls `GET /health` with `invokeRemote`, then it receives 200 and the backend has verified the Forge invocation token (FIT).
- T0-A3 — Given the list of checks of the plan's phase 1, when each has been tried, then the Log reports the result for each (works / doesn't work / alternative chosen), and the values of `PURGE_INACTIVE_ENABLED` and `CONFLUENCE_WRITE_ENABLED` are set accordingly.
Out of scope: database tables, domain logic, interface beyond the test page.
Log:
- base: aa8447e
- Environment: Forge CLI and flyctl not installed, no Atlassian/Fly login; Docker daemon off. A2 and A3 require the user's accounts.
- frozen tests: 5c0da79 — backend/tests/conftest.py, backend/tests/unit/test_fit.py, backend/tests/unit/test_health.py, backend/tests/unit/test_scaffold.py
- Not testable automatically: A2 end-to-end (real Atlassian site, Fly, Neon) and A3 (manual day 1 checks); only the backend parts of A2 (`/health`, `verify_fit`) are covered by tests.
- executor: claude — commit 219f041
- Verified locally: `uv run pytest tests/unit` (32 passed), `ruff check`, `mypy helmuth`, `export_openapi` with no differences, `npm run build`, `npm test` (zero tests), `npm run lint`, `check:api`, `docker build` and `/health` in the container (200 without FIT, 401 `invalid_fit` with an invalid FIT).
- Not verifiable here: `forge lint` (asks for `forge login`); the Verification Plan coverage can be measured only once the modules it lists exist.
- Local choices: `GET /health` answers 200 without authentication (Fly, uptime) and, if the `authorization` header arrives, verifies the FIT and answers `fit: valid` or 401 `invalid_fit`: this way A2 is tested on the site. `release_command = "alembic upgrade head"` is not in `fly.toml` yet because Alembic and the tables are out of scope: it comes with the first migration (T1). TypeScript pinned to the 5 series for compatibility with typescript-eslint. `manifest.yml` has a placeholder app id until `forge register` is run.
- review: correctness and compliance. IMPORTANT findings fixed in the fix round (commit 176d915): `.pyc` files removed from the index, `tests/integration` folder exiting with 0 without tests, `/health` tests with valid and invalid FIT (`test_health_fit.py`).
- Fix verification: the new `tests/integration/conftest.py` has the same module name as `tests/conftest.py`, so `uv run pytest` run on the whole `tests` folder (also with `--cov`) stops with an import error in `test_fit.py`. `tests/unit` and `tests/integration` run separately pass. Second round not allowed.
- MINOR: the JWKS is downloaded again on every unknown `kid`, without a minimum interval; a non-JSON JWKS response produces a 500 instead of `invalid_fit`.
- Note: during verification a reviewer ran `git checkout 219f041` by mistake and then went back to `feat/helmuth`; state checked, no file changed.

- **Closure (2026-12-09):** final sha 0214405. Review: correctness and compliance, one fix round (176d915) plus the correction authorized by the user (885f10b); verification of the changes after the review: correctness OK, compliance OK after the user's decisions on D2 and D4. A1, A2 and A3 satisfied. Deviations: D1, D2, D4 accepted; D3 open (doesn't concern T0, concerns T13, T15, T17, T18). Design doc updated on 2026-12-09 with D1, D2, the day 1 results and Q12 for D3 (open).
- MINOR: JWKS downloaded again on every unknown `kid` without a minimum interval; non-JSON JWKS response producing a 500; `.gitignore` excludes `.github/` (to revisit if CI is needed).
- Reminder outside the code: the "Helmuth probe …" page created by the tests is in the user's personal Confluence space, to delete by hand.

**History, resolved:**
1. ~~*Error on the full `pytest` command.*~~ Resolved by the user's decision (2026-12-09): `backend/tests/integration/__init__.py`, commit 885f10b. The compliance reviewer, in verification mode, confirms that `pytest`, `pytest --cov` (91%), `tests/unit` and `tests/integration` exit with 0 and that the frozen tests are intact.
- Neon (2026-12-09): project `restless-smoke-92370268` linked with `neon init --no-config` from `backend/` (no `neon.ts`: the backend is Python). Region aws-eu-central-1, Postgres 18, pgvector available, connection tested from the backend. A single branch, `production`. `backend/.env.local` (written by Neon) and `backend/.env` (with `DATABASE_URL` on the direct endpoint, `postgresql+psycopg` scheme, DI19) are excluded from git. Neon plugin installed in Claude Code (user scope).
- Forge (2026-12-09): login done by the user; Developer Space `codegeist_hackathon` created by the user; `forge register Helmuth` succeeded (terms accepted with the user's authorization), id `ari:cloud:ecosystem::app/5c0757b0-719c-4ec6-a5cb-ce59e4f7b53b`, environments development, staging and production. Q11: the name is free. `FORGE_APP_ID` in `backend/.env`. `forge lint` clean after adding `storage.inScopeEUD: true` to the remote: lint requires it when `operations` contains `storage`; it is `true` because the backend stores Jira and Confluence content and account ids (no data residency, consistent with the Non-Goals on "Runs on Atlassian"). The design doesn't name the field: to add to file 3.
- Note for T17: `uv.lock` has `mcp` 2.x, where `FastMCP` was renamed `MCPServer` (`mcp.server.mcpserver`) with other APIs changed; file 36 of the design cites `FastMCP`. To decide in T17: adapt file 36 to 2.x or pin `mcp<2`.
- Measured memory: the process with all dependencies imported takes about 134 MB (RSS, before any job).
- Fly (2026-12-09): app `helmuth-dev` (org personal, `fra`) created, secrets `DATABASE_URL` and `FORGE_APP_ID` loaded from `backend/.env`, deploy with `--ha=false` succeeded. `https://helmuth-dev.fly.dev/health` answers 200 without a token and 401 `invalid_fit` with a fake token. Configuration according to deviation D1.
- Forge on the site (2026-12-09): `forge deploy -e development` succeeded; `forge install` on gr161803.atlassian.net for Jira and for Confluence, with the user's authorization.
- **T0-A2 demonstrated** (2026-12-09): the Helmuth page of the Jira project "My Kanban Space" shows "Helmuth backend: ok, invocation token valid" (user's screenshot). The Fly logs have the `GET /health` request from 185.166.141.119 (Atlassian) with 200.
- Phase 1 checks (A3), results so far:
  1. `invokeRemote` from the project page reaches the backend with a valid FIT: **works**.
  2. `invokeRemote` with a full `path` and an endpoint without `route.path`: **works** (the UI passes `/health`). Shape of the Rovo action payload: to verify.
  3. The `confluence:spacePage` module installs (installation on Confluence succeeded); reading and writing pages with the system token: to verify.
  4. Per-environment `baseUrl`: not needed for now (D1: `helmuth-prod` comes in T21); the remotes docs allow only a string or a per-region map, so the planned fallback (manifest copy generated by the `deploy` script) is the candidate. To verify in T21.
  Still to try: Teamwork Graph (D14), Bitbucket repository token (D15) and its availability on the free plan, uninstall event to the remote, OpenRouter parameter excluding providers that retain data, personal data reporting endpoint, model for `JUDGE_MODEL` with strict JSON schema and `data_collection: deny`, Forge Remote timeout, scopes for Confluence page properties, project page URL format and `decision` parameter.
- Link to the board (2026-12-09): the project page URL is `https://gr161803.atlassian.net/jira/software/projects/KAN/apps/<app_uuid>/<environment_id>`, as in the design. Reading the `decision` parameter: to verify.
- Bitbucket, D15 (2026-12-09), repository access token created by the user on the free plan (so the token exists on the free plan): repository 200, commits 200, commit diff and diffstat 200, files (`/src`, with redirect) 200, write rejected 403. Pull requests 403: the token has only the `repository` scope, the API also asks for `pullrequest`. Waiting for a token with pull request read access.
- OpenRouter (2026-12-09), keys entered by the user in `backend/.env`; test spend under 0.01 USD.
  - `provider.data_collection: "deny"` exists and works; `require_parameters: true` is also needed, otherwise a provider without structured output can receive the request and ignore the schema.
  - With `deny` plus strict schema: **work** `google/gemini-3.1-flash-lite` (Google, 2.3 s, right verdict, about 0.0003 USD), `mistralai/mistral-small-2603` (Mistral, 1.9 s, answered `abandons` instead of `contradicts`), `deepseek/deepseek-v4.1-flash` (10.5 s, right) and `qwen/qwen3.7-plus` (29 s, wrong); the last two are reasoning models and with a low `max_tokens` return empty content. **Not available** with `deny`: `anthropic/claude-haiku-5.5` and `openai/gpt-6-luna` (404 no endpoint; without `deny` they answer), because OpenRouter considers their providers as retaining data.
  - Embeddings: the model name on OpenRouter is `openai/text-embedding-3-small` (fixed in `.env.example`, `config.py` and `.env`); with `deny` it answers with 1536 dimensions.
  - Responses carry `usage.cost` in USD: the spending cap (DI20) can use it instead of the configured prices. To decide in the budget ticket (T2).
  - `JUDGE_MODEL`: candidate `google/gemini-3.1-flash-lite`; the final choice is measured with the evaluation (T11).
- Bitbucket, second token (2026-12-09): 401, the copied value wasn't the token. Third token (scopes `repository` and `pullrequest`, prefix `ATCTT`): repository, commits, files and PR list 200, write 403. The repository has no PRs yet: PR comments, commits and diffs remain to try. A first call timed out at 20 seconds and answered on the next attempt: the download clients must have generous timeouts and retries (file 24).
- `JUDGE_MODEL=google/gemini-3.1-flash-lite` in `backend/.env`, user's choice (2026-12-09), to confirm with the evaluation (T11).
- **Final results of the phase 1 checks (T0-A3), 2026-12-09.** Temporary test routes (`/probe/*`, page `Probe.tsx`) used on the site and then removed (commit cf29f9e).
  1. `invokeRemote` from the project page with a valid FIT: **works**.
  2. Teamwork Graph (D14): **reachable, traversal not verified.** From the page, `requestTeamworkGraph` of `@forge/bridge` with the user's token answers; the test query is rejected because an operation name in the form `company_operation` is required (e.g. `query helmuth_echo { … }`). Documentation: API in Preview, callable from `requestTeamworkGraph` of `@forge/bridge` or from `api.asUser()`, curated queries or persisted Cypher (free Cypher not available to new apps); calling from a remote with the user token is not documented. **Alternative chosen** as per D14: `link_map` from the payload identifiers and from the remote links; spec documents given by hand; the Teamwork Graph test is redone in T20. Scopes `read:graph:issue:jira` and `read:graph:page:confluence` already in the manifest.
  3. Bitbucket repository token (D15): **works** for repository, commits, diff, diffstat, files and PR list, commits, diffstat and diff; write rejected. The `repository` and `pullrequest` scopes are needed (the wizard must say so). PR comments: endpoint 200, but the test PR has no published comments (`comment_count: 0`): content **deferred to T9** (deviation D4, accepted). Token available on the free plan: **yes**.
  4. Per-environment `baseUrl`: the remotes documentation allows only a string or a per-region map; **alternative chosen**: manifest copy generated by the `deploy` script for production, in T21.
  5. Uninstall event: **doesn't exist** (documentation: no event after uninstallation, FRGE-1246; `avi:forge:uninstalled:app` is not a real event, the manifest schema doesn't check the names). **Alternative**: `preUninstall` module with `endpoint`, tested by uninstalling and reinstalling on Jira: the backend receives `POST /forge/uninstalled` with a valid FIT, `app.installation.id`, body `{}`, without a user. See deviation D2.
  6. System token and Confluence (D25): **works** reading spaces, creating, reading and updating a page, writing and reading the `helmuth.demo_date` property. Deletion is rejected (the delete scope is missing; the app doesn't need it). The "Helmuth probe …" page remained in the user's personal space. The Confluence API base is `https://api.atlassian.com/ex/confluence/<cloudId>`: the FIT of a Jira page has only the `jira` context, and the Jira installation's system token also works on Confluence.
  7. OpenRouter parameter `provider.data_collection: deny` (with `require_parameters: true`): **works**.
  8. Personal data reporting: `POST https://api.atlassian.com/app/report-accounts/` with the system token → 401 (the `report:personal-data` scope is missing); with the user's token → 204, **works**. Alternative already planned in file 35c: reporting with the user's token in the replay.
  9. `invokeRemote` with a full `path`: **works**. Shape of the Rovo action payload: **deferred to T15** (deviation D4, accepted).
  10. Model for `JUDGE_MODEL` with strict schema and `deny`: **`google/gemini-3.1-flash-lite`**, chosen by the user.
  11. Forge Remote timeout: documented at 25 seconds for UI modules, 5 seconds for events and triggers. Measured from the page: 10 seconds **answers** (10.5 s); 20 seconds **doesn't work**: the backend answers 200 after 20 s, but the page doesn't receive the response and hangs ("Failed to fetch" error after more than 6 minutes, at the next deploy). See deviation D3. 24 and 27 seconds not measured (routes already removed, 404).
  12. Repository access token on Bitbucket's free plan: **available**.
  13. Scopes for Confluence page properties: `read:content.property:confluence` and `write:content.property:confluence` **are enough**.
  14. Project page URL format: **confirmed**. `decision` parameter: **works**: `view.getContext()` returns `extension.location` with the full URL, including `?decision=prova`; the page reads it from there (it isn't in the FIT).
  - **Switches set:** `PURGE_INACTIVE_ENABLED=false` (the `preUninstall` notice reaches the backend), `CONFLUENCE_WRITE_ENABLED=true` (the system token writes pages). They are already the values in `.env.example`.
  - Summary of the test page copied by the user into the chat (2026-12-09), from which results 2, 11 and 14 come.
  - **To bring into the design doc:** the FIT contains `context.siteUrl`, so `tenants.site_url` doesn't need `serverInfo`; the FIT contains `app.installation.id`, the key the documentation recommends; Confluence base URL from the `cloudId`; `storage.inScopeEUD: true` in the remote; embedding model name `openai/text-embedding-3-small`; OpenRouter responses carry `usage.cost`; `mcp` 2.x renamed `FastMCP` (file 36); D1 on Fly; D2 on `preUninstall`; D3 on the timeout; reading `decision` from `extension.location`; Teamwork Graph requiring a `company_operation` operation name.
2. *Manual part of A2 and A3* (your accounts are needed): install the Forge CLI (`npm i -g @forge/cli`) and run `forge login`; `forge register` for the real app id (also check the name, Q11); Fly app `helmuth-dev` in `fra` and Neon database; `FORGE_APP_ID` in the Fly secrets; `forge deploy` and `forge install` on the development site; open the Helmuth page and check that it shows "invocation token valid". Then the 14 checks of the plan's phase 1, with the result of each in this Log, and the values of `PURGE_INACTIVE_ENABLED` and `CONFLUENCE_WRITE_ENABLED`. Options: (a) you do them and report the results to me; (b) you connect the accounts in this session and I do them with you.

## T1 · Link a repository and see the board with the 7 tiles   [done]
Type: tracer bullet
Source: CUJ 1 (first part); Decisions (D6, D9, D19); Plan, "Event store: fact types", "Backend API" (errors, `GET /api/board`, `setup/repository/verify`, `setup/board`), files 6, 7, 8, 11, 17, 19–23, 27 (proposed tiles), 35, 37, 39; Non-Functional Requirements (security)
Depends on: T0
Existing code touched: none
Executor: claude
Goal: From a Jira project page without a board, the user pastes the URL and token of a Bitbucket repository, the app verifies them and creates the board with the 7 proposed tiles. The page shows the hex grid with the 7 empty tiles. The path crosses all layers: interface, Forge Remote, FIT and tenant, API, event store, projection, database.
Acceptance:
- T1-A1 — Given a site without a board, when the user opens Helmuth in the project, then they see the setup wizard.
- T1-A2 — Given a URL and a token that don't read the repository, when the user verifies them, then the app shows that the token is invalid and saves nothing.
- T1-A3 — Given a valid URL and token, when the user creates the board, then the page shows the draft board with the 7 proposed tiles in their positions, and the token never appears in any backend response.
- T1-A4 — Given a site that already has a board, when someone tries to create another or opens Helmuth from another project, then the second board is rejected and the other project shows the pointer to the board's project.
- T1-A5 — Given two different sites, when each reads its own board, then neither sees the other's boards, events or tokens.
Out of scope: extracting decisions, editing tiles in the wizard, suggested specification documents, demo project.
Log:
- Confluence page "Helmuth probe …" from the T0 tests: deleted by the user (confirmed on 2026-12-09).
- Preflight: Antigravity available (agy 1.5.27, test succeeded; the answer repeats the JSON several times, the first object counts).
- base: 43fe5bf
- frozen tests: 4e99f34 — backend/tests/integration/conftest.py, backend/tests/integration/data.py, backend/tests/integration/test_setup_repository.py, backend/tests/integration/test_tenancy.py, forge-app/static/board/src/setup/SetupWizard.test.tsx. Before freezing I removed from the `fake_bitbucket` fixture the replacement of the synchronous `httpx.Client`: it also intercepted FastAPI's `TestClient` and would have made the tests fail even with the right code (the backend is fully asynchronous, DI8).
- Interrupted at the user's request (session restart) after Step 3. Resuming from Step 4A: implementation. The integration tests require Docker running.
- Resumed (2026-12-09): preflight redone, Antigravity available (test succeeded, `git status` unchanged).
- Step 4A: code written (migration `0001_initial` with all the tables of file 17, `db/`, `domain/models.py`, `projection.py`, `default_tiles.py`, `eventstore.py`, `crypto.py`, `tenancy.py` with `require_context`, `ingest/bitbucket.py`, `services/setup.py`, `services/board_read.py`, routers `board.py` and `setup.py`, 422 and 500 handlers; page with `SetupWizard`, `HexBoard`, typed client). Not committed yet: two frozen tests are wrong, deviation D5.
- With the two D5 corrections applied as a trial and then reverted: backend 44 passed, frontend 5 passed; `ruff`, `mypy`, `eslint`, `build` and `check:api` clean. Frozen test files intact (`git diff 4e99f34` empty).
- D5 accepted by the user: tests corrected in commit 11b3da9. **Frozen tests now: 11b3da9** (same files).
- executor: claude — commit bc4de8f
- Local choices: the 7 proposed tiles also live in `src/setup/defaultTiles.ts`, because the wizard's frozen test doesn't expect a call that reads them from the backend (the design wants them shared with `default_tiles.py`); `POST /api/baseline/extract` after creation isn't called yet (T2); files 8 and 39 (timeline projection and shared cases) deferred to the timeline and pawn tickets.
- review: correctness and compliance, both OK, no BLOCKING or IMPORTANT, no comments flagged; no fix round. Reviewers: 44 backend and 5 frontend tests passed, frozen tests intact against 11b3da9, `ruff`, `mypy`, `eslint`, `build`, `check:api` clean. Docker image built with `alembic.ini` and migration `0001`.
- MINOR: (1) the 7 tiles exist in two copies (`domain/default_tiles.py` and `src/setup/defaultTiles.ts`) without a test tying them: to fix in T2 or T6, with an endpoint that serves them or a consistency check; (2) `eventstore._load_state` filters `boards` and `tiles` only by `board_id` (protected by the preceding `UPDATE … WHERE tenant_id`, but the rule wants `tenant_id` in every query); (3) with 409 `board_exists` the wizard shows the error but doesn't reload the page, so the pointer to the other project appears only after a reload; (4) a repository URL with a query string is rejected as invalid.
- **Closure (2026-12-09):** final sha bc4de8f. A1–A5 satisfied. Deviation D5 accepted (correction of two frozen tests).

## T2 · Extract the decisions from the specification documents   [done]
Type: vertical slice
Source: CUJ 1; G2; Technical Plan, "Pipeline A flow (baseline)", "Model layer"; Domain reference, "Pipeline A", "Decision schema"; Decisions (D3, D16, D18, D20); Plan, files 12 (read-only), 24, 25, 28 (Confluence and repository files), 30, 32; Non-Functional Requirements (privacy, costs)
Depends on: T1
Existing code touched: none
Executor: claude
Goal: On a draft board, the user starts the extraction from the specification documents (Confluence pages and the repository's README or `docs/**`). A background job extracts the decisions, checks the quotes, assigns the tiles and removes duplicates. The draft board shows each decision with its quote, in the assigned tile or in "Other". Every model call goes through the spending cap.
Acceptance:
- T2-A1 — Given a draft board with a Confluence page and the README as specification documents, when the user starts the extraction, then they see the job's progress and, at the end, the draft decisions, each with its quote highlighted in its paragraph and in the assigned tile or in "Other".
- T2-A2 — Given a model that returns a quote missing from the document, when extraction checks it, then that decision doesn't appear in the draft.
- T2-A3 — Given a tenant that has already spent its daily cap, when it starts the extraction, then the app answers that the spending cap is reached and doesn't call the models.
- T2-A4 — Given a failed extraction (model unavailable or cap reached halfway), when the user presses "Retry extraction", then the extraction restarts from scratch without duplicate decisions.
Out of scope: baseline review and confirmation, replay, Teamwork Graph.
Log:
- base: 9177b5e
- frozen tests: 89b7c3f — backend/tests/integration/baseline/__init__.py, backend/tests/integration/baseline/conftest.py, backend/tests/integration/baseline/test_extract.py, forge-app/static/board/src/review/BaselineReview.test.tsx. Interfaces fixed by the tests: `helmuth.models.judge.call(schema, prompt)` and `helmuth.models.embeddings.embed(texts)` called as module attributes; `ModelUnavailable` and `BudgetExceeded` instantiable without arguments; worker started in the `lifespan`; quote highlighted with `<mark>` in the chunk text.
- executor: claude — commit 8473eef. Suite: backend 63 passed, frontend 8 passed; `ruff`, `mypy`, `eslint`, `build`, `check:api` clean.
- Local choices: (1) cost of the calls: `usage.cost` returned by OpenRouter is used when present, otherwise the configured prices (the decision deferred to T2 by the T0 Log); (2) judge and embeddings charge the spend to the job's tenant through a context (`budget.scope`), because the `judge.call(schema, prompt)` signature fixed by the tests doesn't carry the tenant; (3) besides the given documents, the job adds as specification documents the root READMEs and the `.md`, `.markdown`, `.txt`, `.rst` files under `docs/` (at most 50), as "Pipeline A" asks; (4) repository files are read from the commit at the head of the main branch, which also gives `version_date` (if Bitbucket doesn't say, `HEAD` without a date); (5) chunks without text, i.e. those with only the heading, are not saved; (6) the page shows the draft grouped by tile plus "Other", with the quote in `<mark>`; the button is "Extract decisions", or "Retry extraction" after a failed job.
- Note on the frozen tests: in `BaselineReview.test.tsx` the offsets of the Kafka quote are wrong (32 instead of 30). The page uses `quote_start`/`quote_end` only if the text at that point matches `quote`, otherwise it searches for the quote in the chunk. With the backend's real data the two paths give the same result.
- review: correctness and compliance, both OK, no BLOCKING or IMPORTANT, no comments flagged; no fix round. Reviewers: 63 backend and 8 frontend tests passed, frozen tests intact against 89b7c3f, `ruff`, `mypy`, `eslint`, `build`, `check:api` clean.
- MINOR: (1) registration of the `build_baseline` job depends on an import in `main.py` kept alive with `JOB_MODULES`: explicit registration would be better; (2) `repo_file`s deleted from the repository stay in `spec_documents` and produce only a warning; (3) with `MODEL_CONCURRENCY` > 1 the cap can be slightly exceeded, because the check happens before each call; (4) the wizard ignores an error when starting the extraction after creation (for example the cap's 429): the user only sees it by pressing "Extract decisions"; (5) `run.report` updates `jobs` after every document and every chunk, while file 24 says "at most every 30 seconds"; (6) a `repo_file` skipped because the repository token is missing leaves no warning.
- **Closure (2026-12-09):** final sha 8473eef. A1–A4 satisfied.

## T3 · Review and confirm the baseline   [done]
Type: vertical slice
Source: CUJ 1; G2; Decisions (D20); Plan, `POST /api/baseline/review`, file 12, file 35 (service `baseline.py`), DI2, DI42
Depends on: T2
Existing code touched: none
Executor: agy
Goal: On the draft board the user accepts, discards or moves each decision, then confirms. The accepted decisions become the baseline, the board becomes active and time zero is the date of the most recent version of the documents.
Acceptance:
- T3-A1 — Given a draft with decisions, when the user discards a decision, moves another to another tile and confirms, then the active board contains only the non-discarded decisions, each in the chosen tile.
- T3-A2 — Given a draft with decisions the user hasn't reviewed, when they press "Confirm baseline", then the app warns how many will be accepted and, after confirmation, includes them in the baseline.
- T3-A3 — Given an already active board, when someone tries to review the baseline again, then the operation is rejected.
- T3-A4 — Given the confirmed baseline, when the board is read, then the timeline has a first step dated at time zero (the most recent version of the specification documents).
Out of scope: first replay after confirmation (T7), final graphic look of the pawns (T4).
Log:
- base: 750b80b
- frozen tests: 19a7f8b — backend/tests/integration/baseline/test_review.py, forge-app/static/board/src/review/BaselineConfirm.test.tsx. Before freezing, two UI tests contradicted each other (a click on "Confirm baseline" with unreviewed drafts had to both send and show the warning): fixed by the agent before the commit. Rule: with unreviewed drafts the first click shows "N not reviewed will be accepted" and a second confirmation is needed; without them, the click sends at once.
- agy: attempt 1 started
- agy: conversation fd3ac8aa-39c3-4ce2-9d43-32166ea225b4, status SUCCESS, outcome DONE; verification failed: `eslint` with an error in `Tile.tsx` (react-hooks/immutability), suite 172 green
- agy: attempt 2 started
- agy: conversation fd3ac8aa-39c3-4ce2-9d43-32166ea225b4, status SUCCESS, outcome DONE; verification passed: frontend suite 172 green, `tsc`, `eslint`, build; frozen and characterization tests unchanged; no comments; only production files touched (plus new `BoardGuide.tsx` and `layout.ts`).
- executor: agy (2 attempts) — commit 9cb9a58
- Preview in headless Chrome with 7 tiles and 37 decisions: growth (Architecture 3 hexagons, Data model 2), weather, "+", zoom and Fit, bench, timeline and guide as in the design. Defect seen: the labels of some tiles end up under neighbouring tiles and stay cut off.
- review: correctness OK (1 MINOR); compliance NEEDS FIXING: 1 IMPORTANT (the guide always says "7 tiles"), 6 MINOR. The master added as IMPORTANT the covered-labels defect (it prevents A5).
- fix round given to Antigravity (attempt 3, same conversation)
- agy: attempt 3, status SUCCESS, outcome DONE; verification passed (172 green, `tsc`, `eslint`, build, frozen tests unchanged); fix in a514c0d: the guide uses the number of live tiles, labels in a layer above tiles and pawns (confirmed in the preview).
- fix verification: correctness OK, compliance OK; no open finding.
- MINOR: (1) `layoutTiles` doesn't handle two tiles with the same origin (the backend prevents it); (2) the guide also describes bottom controls and edit mode, which come with T16 and T26; (3) "to confirm" takes the maximum between visible provisional pawns and `pending_count`; (4) the "N to confirm" counter moved from the banner to the header (the file plan put it in the banner); (5) the terracotta border on the tile with the most drift is replaced by the weather; (6) `HEX_SHAPE` exported and `sprites/marks.ts` no longer used; (7) "Fit" doesn't go below scale 0.3; (8) the lifted tile's shadow no longer covers pawns and label; (9) no test on the guide's dynamic number.
- To do by hand: A5, comparison with the design on the site with screenshots.
- **Closure (2026-12-11):** final sha a514c0d. A1–A4 covered by tests; A5 manual.
- agy: conversation df00b14c-411f-4122-a80d-a72e9d6937aa, status SUCCESS, outcome DONE
- Master's verification: HEAD unchanged, only production files, backend 69 passed, frontend 13 passed, `ruff`, `mypy`, `eslint`, `build`, `check:api` clean, frozen tests intact, no comments.
- executor: agy (1 attempt) — commit d5df67b
- review: correctness and compliance, both OK, no BLOCKING or IMPORTANT, no comments flagged; no fix round. Reviewers: 69 backend and 13 frontend tests passed, frozen tests intact against 19a7f8b, `ruff`, `mypy`, `eslint`, `build`, `check:api` clean.
- MINOR: (1) if `boards.time_zero` is null (confirmation without extraction or without dated documents) confirmation uses the current time instead of rejecting: per D20 it should be a 409 `invalid_state`; (2) `POST /api/baseline/review` doesn't reject the confirmation while a `build_baseline` is queued or running (the UI hides the button, the API doesn't); (3) `layout.slot_capacity` isn't used yet (it will be needed in T4); (4) `decisions[]` of `GET /api/board` doesn't carry `created_at`, `tenant_id`, `board_id` (the design says "the columns except `embedding`"); (5) the review tests live in `BaselineConfirm.test.tsx` instead of `BaselineReview.test.tsx` (file 15), because the latter was already frozen by T2; (6) "Accept" on an already moved draft changes nothing (the move already counts as acceptance).
- **Closure (2026-12-09):** final sha d5df67b. A1–A4 satisfied.

## T4 · Hex board with pawns, states and manual moves   [done]
Type: vertical slice
Source: G5; CUJ 8 (move); Domain reference, "Board and UX"; Decisions (D19); Plan, files 9, 10, 13 (read part), 15 (`Pawn`, `HexBoard`), 22 (`layout`), `POST /api/decisions/{id}/move`, `GET /api/decisions/{id}/history`; DI17
Depends on: T3
Existing code touched: none
Executor: agy
Goal: The active board shows the tiles as pixel biomes and the decisions as pawns in the slots, with a look that tells the state. The pawn panel shows spec text, current text and history with the evidence. Dragging a pawn to another tile moves it at once and saves a labelled example.
Acceptance:
- T4-A1 — Given an active board, when the user opens it, then they see all the decisions on a single screen, each in a slot of its tile, without overlaps, and those in "Other" on the bench.
- T4-A2 — Given a decision in each of the states (confirmed, challenged, superseded, abandoned, new), when the board draws it, then the pawn's look matches the states table of "Board and UX".
- T4-A3 — Given a pawn, when the user drags it to another tile (or moves it from the keyboard), then the pawn stays in the new tile even on reload, without leaving ruins, and the move appears in its history.
- T4-A4 — Given a tile with more than 5 pawns, when the board draws it, then the tile's grid goes to 10 slots and the slot of every pawn already there doesn't change.
Out of scope: confirming and correcting transitions (T8), realignment (T12, T13), timeline (T14).
Log:
- base: 88fb8cc
- frozen tests: 529fe32 — backend/tests/integration/baseline/test_move.py, backend/tests/unit/test_layout_slots.py, forge-app/static/board/src/board/HexBoard.test.tsx, forge-app/static/board/src/board/Pawn.test.tsx, forge-app/static/board/src/board/boardFixture.ts, forge-app/static/board/src/panel/PawnPanel.test.tsx. UI attributes fixed by the tests: pawn `data-testid=pawn` with `data-state`, `data-accent`, `data-provisional`, `data-ruin`, `data-tile-id`, `data-slot`; origin ruin `data-testid=ruin`; tile `.hex-tile` with `data-tile-id` and `data-slot-count`; bench `data-testid=bench` ("Other"); panel `role=dialog` with a "Move" combobox.
- agy: attempt 1 started
- agy: conversation 8b45b929-5017-4f05-aff7-1e49349c0986, status SUCCESS, outcome DEVIATION (no file touched). Reason verified by the master: well-founded, see D6.
- D6 accepted by the user: test corrected in commit 9fbd617. **Frozen tests now: 9fbd617** (same files).
- agy: attempt 2 started
- agy: conversation 39f2e76b-1054-4f73-80fa-83cd78fc5dfc, status SUCCESS, outcome DEVIATION: code written, tests green, lint and build blocked by the unused import in the tests (D7, accepted) and by a lint error of its own in `PawnPanel.tsx` (not declared).
- agy: attempt 3 started (fixes requested: lint of `PawnPanel.tsx`)
- agy: conversation 39f2e76b-1054-4f73-80fa-83cd78fc5dfc, status SUCCESS, outcome DONE.
- Master's verification: HEAD unchanged, only production files, backend 81 passed, frontend 34 passed, `ruff`, `mypy`, `eslint`, `build`, `check:api` clean, frozen tests intact against 7c2da9c, no comments or `eslint-disable`.
- executor: agy (3 attempts: the first stopped by D6, the second by D7 plus a lint error of its own) — commit cabe0c6
- review: correctness OK; compliance NEEDS FIXING with 3 IMPORTANT: (1) the accent pixel doesn't blink; (2) move and history in `services/decisions.py` instead of `services/tiles.py`, `services/drift.py` (`get_decision_history`) and `board_read.py`, with evidence without `source`/`url`/`excerpt` and without `board_url`; (3) `decision_moved` doesn't clear `needs_reassign`. Fix round given to Antigravity (findings in the task).
- agy: attempt 4 started (review findings)
- agy: conversation 39f2e76b-1054-4f73-80fa-83cd78fc5dfc, status SUCCESS, outcome DONE. Master's verification: backend 83 passed, frontend 34, lint/build/`check:api` clean, frozen tests intact, no comments. Commit ffdbbc7 (`fix(T4): review`).
- Fix verification: correctness OK (three findings resolved). Compliance: three findings resolved, but a new IMPORTANT: `board_read.read_decision_history` always returns `pending: []`, while before it read the `pending` previews from `realign_previews` and the design (file 35) asks to join them. Cause: the master's instruction in the task ("`pending` (empty list for now)"). Second round not allowed.
- **Open for the user:** today nothing changes, because previews are only born with T12 and T13. But when they arrive, the panel won't show them and no test will notice. Options: (a) accept as is and put the query back in T12; (b) authorize the fix now (a query on `realign_previews` filtered by tenant and decision, plus a test); (c) defer to a new ticket.
- User's decision (2026-12-09): fix now. The master put back the query on `realign_previews` (tenant, decision, `status = pending`, ordered by `created_at`) and added `backend/tests/integration/baseline/test_history_pending.py`; commit f208682. Backend 84 passed, frontend 34.
- Verification of the open point: correctness OK, compliance OK (query filtered by tenant and decision, only `pending`; the test really checks it).
- MINOR: (1) `move_decision` reads the decision before locking the board: with two concurrent moves `from_tile` can be stale; (2) moving within the same tile (or to "Other" if it's already there) still writes `decision_moved` and a labelled example (the UI avoids it, the API doesn't); (3) `move` doesn't reject decisions with `dismissed_at`; (4) on the bench pawns use a fixed set and colour; (5) the previews test doesn't check tenant isolation (the filter is in the code).
- **Closure (2026-12-09):** final sha f208682. A1–A4 satisfied. Deviations D6 and D7 accepted (two corrections to frozen tests).

## T5 · Demo project scenario   [done]
Type: vertical slice
Source: G1, G3; Decisions (D17, D22); Domain reference, "Evaluation"; Plan, file 40, DI37
Depends on: T0
Existing code touched: none
Executor: claude
Goal: `scenario.yaml` exists, the demo project's known ground truth: the spec with 25–35 annotated decisions, 30–40 issues with comments and status changes, 3–5 work pages with several versions, 10–15 PRs with commits and summarized diffs, 10–15 planted drifts and 30% noise. Everything is in English, with simulated dates spread over 8 weeks, and split between tuning and test parts.
Acceptance:
- T5-A1 — Given the scenario, when an automatic check validates it, then every annotated decision has a quote present in the spec text, every planted drift points to existing events, and every issue placeholder (`{{I12}}`) matches an issue of the scenario.
- T5-A2 — Given the scenario, when the elements are counted, then the quantities fall within the plan's ranges, every drift kind (challenge, replacement, abandonment, new decision, tile change) appears in both the tuning and the test part, and at least one drift is proven only by a work page.
- T5-A3 — Given the scenario, when the dates are checked, then all events fall within the 8 weeks after the spec date, in story order.
Out of scope: loading on the site (T6), evaluation (T11).
Log:
- base: 4f4e15b
- frozen tests: c140dda — backend/tests/unit/test_scenario.py. Format fixed by the tests: keys of file 40; event references `issue:I12`, `status:I12:n`, `comment:I12:c1`, `page:P1:vn`, `pr:PR3`, `pr_comment:PR3:c1`, `commit:<hash>`; labels `challenged`, `superseded`, `abandoned`, `new`, `tile_change`; noise between 25% and 35% of events; `tune` share between 55% and 75%.
- executor: claude — commit 3f40e33. Scenario "Ledgerly" (invoicing): 30 decisions, 34 issues, 4 work pages, 12 PRs, 13 drifts (DR7 proven only by page P2), noise about 30%. Generated with a temporary script outside the repository; the repository has only the YAML. Backend suite green.
- review: correctness NEEDS FIXING (1 BLOCKING: DR13 wasn't a tile change; 3 IMPORTANT: DR7 proven by a published page can't be `challenged`, DR3 and DR11 with an alternative in the text); compliance NEEDS FIXING (UP017 in the frozen test, no `wont_do` issue, plus DR13 and DR3). D8 accepted by the user (commit 47c5c7a).
- Fix round (e29c419): DR13 now on D11 (invoices editable for 24 hours, Functional scope tile); DR7 `superseded` with a decision taken in page P2 v2 (7-day log); descriptions of I8 and I20 without alternatives; I19 c1 explicit proposal; DR1 evidence completed (P1 v2, I4 c2, I5, PR2 comment); issue I35 "Migrate invoices to MongoDB" closed `wont_do` (neither noise nor evidence). Noise 26.8%. Backend 108 passed, `ruff` clean.
- Fix verification: compliance OK; correctness with a residue on DR3 (the I8 comment mentioned jobs "inside each service", readable as an alternative). User's decision: remove the sentence; done in commit 44f5cc8, verified OK.
- MINOR: the tile classifier might leave DR13's new text in Data model, to check in T11. The script that generates the scenario isn't in the repository: future changes are made directly on the YAML.
- **Closure (2026-12-09):** final sha 44f5cc8. A1–A3 satisfied. Deviation D8 accepted.

## T6 · "Load demo project"   [done]
Type: vertical slice
Source: G1; CUJ 7; Decisions (D17, D18, D25); Plan, `POST /api/setup/demo`, `GET /api/setup/confluence-spaces`, files 11 (demo path), 27, 28 (Jira and Confluence writes, `adf.py`), DI15, DI21, DI29, DI40
Depends on: T3, T5
Existing code touched: none
Executor: claude
Goal: On a clean site, the user chooses a Confluence space and presses "Load demo project". The app creates the issues with comments and statuses in the project, then the spec page and the work pages, loads the prepared Bitbucket history, creates the board with the 7 tiles and starts the extraction. The user reaches the baseline to review without configuring anything.
Acceptance:
- T6-A1 — Given an empty Jira project and a Confluence space, when the user presses "Load demo project", then at the end they find the issues with comments and statuses, the spec page and the work pages with references to the issues' real keys, and the draft board with the extracted decisions.
- T6-A2 — Given a load in progress, when the user reloads the page, then they see the loading progress and not the wizard from the start.
- T6-A3 — Given a load that succeeded today, when the user (even after deleting the board) tries to load again, then the app answers that the limit of one load per day is reached; given a load that failed before the board was created, a new attempt is allowed.
- T6-A4 — Given a project where the app has no permission to create issues, when the user presses the button, then loading stops at once and the wizard explains how to give the app access or use another project.
- T6-A5 — Given a workflow without the "Won't Do" status, when the scenario asks to close an issue as Won't Do, then the issue ends up in Done with a "Won't Do" resolution or label, and the unreachable cases appear among the load's warnings.
Out of scope: first replay (T7), development site with a real repository (T20).
Log:
- base: 504d9d0
- frozen tests: 69cf3f4 — backend/tests/integration/demo/__init__.py, backend/tests/integration/demo/conftest.py (fake Jira and Confluence), backend/tests/integration/demo/test_load_demo.py, forge-app/static/board/src/setup/DemoSetup.test.tsx.
- review: correctness NEEDS FIXING (IMPORTANT: for "done" the first transition of the Done category was taken, which could be "Won't Do"); compliance NEEDS FIXING (IMPORTANT: transitions read without `expand=transitions.fields`, so the "Won't Do" resolution was never found; IMPORTANT: format of `helmuth.demo_version_dates` different from the design, deviation D9 accepted by the user, design doc updated).
- Fix round (1df6397): transition to the "Done" status by name, never to a "Won't Do" status; `expand=transitions.fields`.
- executor: claude — commit 0fa3bab. Backend 129 passed, frontend 41; `ruff`, `mypy`, `eslint`, `build`, `check:api` clean.
- Local choices: (1) `person_*` edges of the authors not written: the scenario has no authors and the app's account isn't known to the backend; (2) remote link URL `<site_url>/wiki/pages/viewpage.action?pageId=<id>`; (3) page text converted to storage format (`#` headings → `<h1>`…, paragraphs → `<p>`); (4) `dependency_diff` only for dependency or configuration files, with the PR's most recent commit; (5) for the demo board `build_baseline` takes the README from the scenario and the spec page's date from the `helmuth.demo_date` property, so `time_zero` is the simulated date (D17); (6) `JobProgress` moved to `src/jobs/` and used for both extraction and demo loading; (7) a missing permission other than `CREATE_ISSUES` ends up among the warnings instead of stopping the job.
- Fix verification: correctness OK, compliance OK.
- MINOR: (1) if queueing `build_baseline` fails after the board's commit, the board stays in draft without extraction (it can be started with "Extract decisions"); (2) if a transition is missing, the following ones of the same issue aren't attempted (there is the warning); (3) after a load that failed halfway, the issues and pages already created remain and a new attempt duplicates them (the wizard says so); (4) a placeholder pointing to an issue not yet created would stay literal in the description (the current scenario has none); (5) with zero Confluence spaces the wizard shows an empty list without explanation.
- **Closure (2026-12-09):** final sha 700df97. A1–A5 satisfied. Deviation D9 accepted, design doc updated.
- Fix after the test on the site (2026-12-10): demo loading stopped at 58% with `upstream_error` on the `wont_do` issue: in the site's Kanban project the transition to Done has no fields, and Jira rejects the `wont-do` label passed together with the transition. Now the label is added with an issue edit (`PUT /issue/{key}`) and then the transition is made; new test `tests/unit/test_demo_wont_do_label.py`, T6 frozen tests unchanged. Diagnosis: `AtlassianError` reports method and path, the worker logs the cause of failed jobs. Backend suite green (290).
- Second fix after the test on the Forge demo site (2026-12-10): the Confluence page `PUT` was rejected with 409, because the new version was computed as 2, 3… instead of reading it from the page. Now `ConfluenceClient.update_page` reads the current version and uses the next one; new test `tests/unit/test_confluence_update_page_version.py`, T6 frozen tests unchanged. Backend suite green (291).

## T7 · "Refresh": drift from Jira as provisional transitions   [done]
Type: vertical slice
Source: CUJ 2; G3, G4; Technical Plan, "Pipeline B flow (replay)"; Domain reference, "Pipeline B", "Relation classification", "Cross-cutting rules"; Decisions (D1, D16, D20, D21); Plan, files 14 (banner), 22 (aggregation, "From verdict to facts"), 24 (restart, model errors), 26 (Jira), 29, 31 (retrieval, classify, commitment), 33 (read-only), DI3, DI5, DI7, DI9, DI23, DI26, DI27, DI32–DI35, DI38, DI39, DI41
Depends on: T3
Existing code touched: none
Executor: claude
Goal: Replay starts when the baseline is confirmed and at every "Refresh". It downloads the new Jira events (issues, comments, status changes), groups them into changes, extracts the decisions, compares them with the board with the judge and writes provisional transitions. The banner shows the last refresh and the "N to confirm" counter.
Acceptance:
- T7-A1 — Given a baseline with "PostgreSQL as primary database" and a Jira comment proposing MongoDB, when the user presses "Refresh", then the pawn becomes "challenged" with the "to confirm" mark and the counter increases by one.
- T7-A2 — Given the same challenged decision, when the issue is then closed as Won't Do and the user presses "Refresh", then the same transition receives the new evidence and the decision goes back to confirmed without asking for a confirmation; if instead a Done issue adopting MongoDB arrives, the transition proposes "superseded".
- T7-A3 — Given already processed events, when the user presses "Refresh" again, then no event produces facts twice; a second "Refresh" during a running job returns the running job.
- T7-A4 — Given an interrupted replay (restart during processing or model unavailable), when it restarts or the user presses "Refresh" again, then it resumes from the first unprocessed event; if the interruption was during the download, the board asks to press "Refresh" again.
- T7-A5 — Given comments and status changes before time zero, or issues created by Helmuth with the marker, when replay reads them, then they produce no transitions.
Out of scope: Confluence and Bitbucket (T9), new decisions and first contact (T10), confirmation (T8).
Log:
- base: 229c4cb
- frozen tests: 559dc95 — backend/tests/integration/replay/__init__.py, backend/tests/integration/replay/conftest.py (fake Jira and fake judge), backend/tests/integration/replay/test_refresh.py, forge-app/static/board/src/pending/PendingBanner.test.tsx. Judge schema fixed by the tests: `verdicts: list[RelationVerdict]` with `candidate` (index in the prompt's order), `nli`, `adds_detail`, `proposes_alternative`, `new_statement`, `rationale`, `confidence`.
- executor: claude — commit a1160c5. Backend 152 passed, frontend 47; `ruff`, `mypy`, `eslint`, `build`, `check:api` clean.
- Local choices:
  - (1) the transition id is chosen by whoever writes the `transition_proposed` fact, and the event store uses it as the event id;
  - (2) `evidence_added` carries the `to_state` recomputed with `aggregation.next_state` on all the open transition's evidence, so the projection stays pure;
  - (3) in the `process` phase changes are processed serially, extraction included (the design wants it in parallel): a model error leaves the previous changes written;
  - (4) at equal instants events are sorted by issue key in natural order and then by kind, deterministically;
  - (5) every `raw_events` row carries a snapshot of the issue (status, category, resolution) at download time, and commitment uses the most recent snapshot;
  - (6) one piece of evidence per change, with all the `raw_event_ids`;
  - (7) Confluence and Bitbucket events (already present for the demo board) stay unprocessed until T9;
  - (8) new decisions (all candidates `unrelated`) are discarded until T10;
  - (9) `transition_reviewed` handles only `confirmed` for now (the provisional state becomes final); correction is T8's.
- review: correctness and compliance, both OK, no BLOCKING or IMPORTANT, no comments flagged; no fix round.
- MINOR: (1) `_new_tile` calls embeddings and judge inside the transaction that holds the board lock: to move before the lock (useful with T8); (2) `_transition_history` and `_snapshots` reread the board's whole history: to filter by decision or transition; (3) commitment uses the issue's most recent snapshot (local choice 5); (4) the banner message for `budget_exceeded` says the replay resumes tomorrow by itself, but pressing "Refresh" again is needed; (5) the compliance reviewer asks for a UI test for `restart_during_download`, which already exists (`it.each` in `PendingBanner.test.tsx`).
- **Closure (2026-12-09):** final sha a1160c5. A1–A5 satisfied.

## T8 · Confirm or correct a transition   [done]
Type: vertical slice
Source: CUJ 3; G4; Domain reference, "Human in the loop"; Decisions (D12); Plan, `POST /api/transitions/{id}/review`, `GET /api/transitions/pending`, files 13, 33 (`confirm_transition`), DI24, DI35
Depends on: T4, T7
Existing code touched: none
Executor: agy
Goal: From a provisional pawn's panel the user reads evidence and verdict, then confirms or corrects (state, text or tile). The transition becomes final, the "to confirm" mark disappears and corrections become labelled examples.
Acceptance:
- T8-A1 — Given a provisional pawn, when the user presses "Confirm", then the proposed state becomes final, the mark disappears and the counter decreases by one.
- T8-A2 — Given a provisional pawn, when the user chooses "Correct" and changes state, text or tile, then the pawn shows the user's version (moving without a ruin if it changes tile) and the correction is saved as a labelled example.
- T8-A3 — Given a panel open on a transition, when in the meantime a refresh has added evidence to it, then the confirmation is rejected and the panel shows the new version to look at again.
- T8-A4 — Given a decision with a more recent transition, when the user tries to review the old one, then the operation is rejected.
Out of scope: realignment (T12, T13), reassignment after a tile is deleted (T16).
Log:
- base: dbaf6a4
- frozen tests: ef070dc — backend/tests/integration/replay/test_transitions.py, forge-app/static/board/src/panel/PawnReview.test.tsx. Choices fixed by the tests: only corrections save labelled examples (`relation`, plus `tile` if the tile changes), confirmation doesn't; `GET /api/transitions/pending` answers `items[]`; the 409 `stale_seq` carries in `detail` the same object as `/pending`.
- agy: attempt 1 started
- agy: conversation c46286ea-3ce4-44ba-946e-3a2dc1a846b8, status SUCCESS, outcome DEVIATION (no file touched). Reason verified by the master: well-founded, see D10.
- D10 accepted: test corrected in commit 6700485. **Frozen tests now: 6700485**.
- agy: attempt 2 started
- agy: conversation cd13e767-4e06-4810-9ced-b58b91d87bd5, status SUCCESS, outcome DONE. Master's verification: HEAD unchanged, only production files, backend 166 passed, frontend 54, `ruff`, `mypy`, `eslint`, `build`, `check:api` clean, frozen tests intact, no comments.
- executor: agy (2 attempts: the first stopped by D10) — commit e89ec39
- review: correctness NEEDS FIXING (IMPORTANT: (a) an already reviewed transition can be reviewed again; (b) `tile_id` omitted in the correction moves the pawn to "Other"); compliance NEEDS FIXING (IMPORTANT: (c) extra fields in `transition_reviewed` not declared, resolved with D11; (d) `expected_seq` compared with a value different from the `last_seq` returned in `detail`; MINOR: with `corrected` `state` and `tile_id` should be required).
- Master's objection on (a): the design (`transition_reviewed` row) explicitly allows reviewing an already confirmed transition again if it is the decision's last, to undo a confirmed replacement. Not fixed; left open for the verification.
- Fix round given to Antigravity: (b) and the MINOR together (with `corrected` the `state` and `tile_id` fields required in the body, `null` allowed = "Other"), (d) a single `last_seq` for check and response, including the `transition_reviewed` facts.
- agy: attempt 3 started (review findings)
- agy: conversation cd13e767-4e06-4810-9ced-b58b91d87bd5, status SUCCESS, outcome DONE. Master's verification: backend 171 passed (5 new in `test_review_body.py`), frontend 54, lint/build/`check:api` clean, frozen tests intact, no comments. Commit 14509ce (`fix(T8): review`).
- Fix verification: correctness OK (master's objection accepted: a new review of an already reviewed transition is planned by the design); compliance OK.
- MINOR: the panel buttons are in English ("Confirm", "Correct"), consistent with the rest of the interface; `mypy .` on the tests reports missing annotations (tests only, not in CI).
- **Closure (2026-12-09):** final sha 14509ce. A1–A4 satisfied. Deviations D10 and D11 accepted.

## T9 · Confluence and Bitbucket in the replay   [done]
Type: vertical slice
Source: G3; Decisions (D6, D15, D21); Plan, files 26 (Confluence, Bitbucket), 28 (`bitbucket.py`, `payload_links.py`, Confluence versions), 29 (diff summary), DI16
Depends on: T7
Existing code touched: none
Executor: claude
Goal: "Refresh" also reads the new versions of the Confluence pages linked to the issues (excluding the specification documents) and, with the repository token, PRs, comments, commits and dependency and configuration diffs. Events linked across different sources form a single change. For the demo board the Bitbucket events come from the prepared data.
Acceptance:
- T9-A1 — Given a work page linked to an issue, when a new version of it contradicts a decision and the user presses "Refresh", then the decision gets a provisional transition with the evidence pointing to that version.
- T9-A2 — Given a human edit to the specification page after the baseline, when the user presses "Refresh", then no drift is born.
- T9-A3 — Given a merged PR that changes `package.json` and cites an issue already discussed, when replay processes it, then issue and PR form a single change, the evidence reports only the changed packages (never the raw diff nor configuration values) and the PR counts as final; a declined PR counts as a proposal.
- T9-A4 — Given a demo board, when the user presses "Refresh", then the prepared Bitbucket events come in with their simulated dates without calling Bitbucket.
Out of scope: Teamwork Graph (T20).
Log:
- base: 14509ce
- Tests written ahead (in `.egm/helmuth/next-tests/`) while Antigravity was implementing T8, by the user's decision ("tests ahead only").
- frozen tests: 7b6d46e — backend/tests/integration/sources/__init__.py, conftest.py (fake Confluence and Bitbucket), test_confluence.py, test_bitbucket.py, test_demo_replay.py. 25 red for missing functionality, 3 green checking a "do nothing" (specification page and out-of-scope page not read).
- From 2026-12-10 the user is away until the morning and asked to apply the recommended option at every choice and to present the decisions on their return.
- executor: claude — commit 65cd1c7. Backend 199 passed, frontend 54; `ruff`, `mypy` clean.
- Local choices:
  - (1) the diff summary lives in `ingest/diff_summary.py` and not in `normalize.py` (file 29), to keep normalization and manifest parsing separate;
  - (2) the `link_map` links come from: the issues' remote links (`GET /issue/{key}/remotelink`, 404 tolerated), issue keys in PR titles and branches and in commit messages;
  - (3) the Confluence scope is: `issue_page` pages in `link_map`, plus tile source pages, minus the specification documents. Versions already in `raw_events` aren't reread, and the previous paragraph comes from the previous version's payload (`blocks`);
  - (4) one piece of evidence per change, with the source of the first event; a change is committed if it contains a published page, a merged PR or a Done issue;
  - (5) grouping crosses edges even when the intermediate object (for example the issue) has no events in the current replay;
  - (6) the Jira and Bitbucket cursors advance only on a successful download; for Confluence the cursor is the list of already saved versions.
- review: correctness NEEDS FIXING (IMPORTANT: no edge between a PR and its merge commit, so a squash without a key stayed out of the change); compliance NEEDS FIXING (IMPORTANT: a remote link to a missing page or to another site blocked "Refresh" with `upstream_error`; the `pull_request` row used the creation date instead of `updated_on`, losing merges after `time_zero`). MINOR: PR reviewers not in `account_refs`; `commits_since` silently ignores an unexpected code; diff and diffstat reread for the commits of the overlap window; `package.json`'s `JSON_ENTRY` also counts non-dependency keys.
- Fix round (f68d863): pages answering 404 or 403 skipped; remote links accepted only from the tenant's `site_url` (when known); PR `occurred_at` = `demo_date`, otherwise `updated_on`, otherwise `created_on`; `pr_commit` edge between PR and merge commit (deviation D12); Confluence evidence URL with `pageVersion`. Three new tests in `backend/tests/integration/sources/test_review_fixes.py`. Sources, replay and demo tests: 94 passed.
- Fix verification: correctness OK, compliance OK.
- MINOR: PR reviewers not in `account_refs`; `commits_since` silently ignores an unexpected code; diff and diffstat reread for the commits of the overlap window; `package.json`'s `JSON_ENTRY` also counts non-dependency keys; tests missing for the other-site link filter, for the 403 and for `pageVersion`.
- **Closure (2026-12-10):** final sha 13674fb. A1–A4 satisfied. Deviation D12 accepted by the master with the user's authorization.

## T10 · New decisions and first contact   [done]
Type: vertical slice
Source: G3; Domain reference, "Cross-cutting rules" (no strong tie), glossary (first contact); Decisions (D24); Plan, files 22 (new decision, precedence), 31 (new decision, `first_contact`)
Depends on: T9
Existing code touched: none
Executor: agy
Goal: A decision that matches none on the board becomes a "new" pawn, but only if the change is final and the judge confirms it is an adopted decision. Every decision shows its first contact with the code (first linked PR or commit).
Acceptance:
- T10-A1 — Given an issue closed as Done that introduces Redis as a cache, without similar decisions on the board, when the user presses "Refresh", then a "new" pawn to confirm appears in the assigned tile.
- T10-A2 — Given the same idea only proposed in a comment, or closed as Won't Do, when replay processes it, then no new pawn is born.
- T10-A3 — Given a change that contradicts an existing decision, when replay processes it, then it produces the transition on that decision and not also a new decision.
- T10-A4 — Given a decision whose evidence cites issues linked to PRs or commits, when the user opens the panel, then they see the first contact date, i.e. the oldest of those PRs and commits.
- T10-A5 — Given a new pawn, when the user corrects it with "no state", then it disappears from the board and stays in the history.
Out of scope: —
Log:
- base: 0396a2f
- Tests written ahead (in `.egm/helmuth/next-tests/T10/`).
- frozen tests: bb49b9d — backend/tests/integration/newdecisions/__init__.py, backend/tests/integration/newdecisions/conftest.py, backend/tests/integration/newdecisions/test_new_decisions.py, forge-app/static/board/src/panel/FirstContact.test.tsx. 10 red for missing functionality, 5 green guards (no new decision from a comment, an open issue or a contradiction; no first contact without a PR or commit); the 2 panel tests are regression tests (the "First contact" row is already there).
- agy: attempt 1 started
- agy: conversation 6dbd89ff-37c8-4de2-b1d0-4d94606e8dae, status SUCCESS, outcome DONE. Master's verification: no commit from Antigravity, only production files, backend 217 passed, frontend 75, `ruff`, `mypy`, `eslint`, `build`, `check:api` clean, frozen tests intact, no comments.
- executor: agy (1 attempt) — commit 56353b2
- review: correctness OK (MINOR: two nearly identical statements in the same change can create two new pawns; first contact isn't updated if an older PR shows up later); compliance NEEDS FIXING (IMPORTANT: below `NEW_DECISION_THRESHOLD` the replay skips the candidates' classification, so a contradiction with a low cosine no longer produces the transition; MINOR: `first_contact` carries `decision_id`, which the facts table didn't list; fixed by the master in the design doc, same logic as D11).
- agy: attempt 2 started (review findings)
- agy: conversation 6dbd89ff-37c8-4de2-b1d0-4d94606e8dae, status SUCCESS, outcome DEVIATION (no file touched): with classification always on, the fake judge answers `entail` to every candidate when the text contains "Won't Do", and T10's Won't Do test would fail. Reason verified by the master: well-founded, see D13.
- D13 accepted (commit fd707a9). The fix round doesn't include another Antigravity attempt: the master made the fix. The replay always classifies the candidates and evaluates the new decision only if no verdict is non-neutral, the best cosine is below threshold and the change is committed. New test `backend/tests/integration/newdecisions/test_low_similarity.py`. Commit cd2f49c (`fix(T10): review`).
- executor updated: agy (1 attempt) plus the master's fix round.
- Fix verification: correctness OK, compliance OK (D13 changes only what it declares).
- MINOR: two nearly identical statements in the same change can create two new pawns; first contact isn't updated if an older PR shows up later; classification now costs a judge call even below threshold.
- **Closure (2026-12-10):** final sha cd2f49c. A1–A5 satisfied. Deviation D13 accepted by the master with the user's authorization.

## T11 · Evaluation and threshold tuning   [done]
Type: vertical slice
Source: G2, G3; Domain reference, "Evaluation"; Decisions (D16, D22); Non-Functional Requirements (cost and latency); Plan, file 42, DI14, DI31; Verification Plan (Evaluation)
Depends on: T10
Existing code touched: none
Executor: agy
Goal: Two commands tune the thresholds on the tuning part and measure the pipeline on the test part, with real models and without an Atlassian site. The report says whether G2, G3 and the cost and duration targets are reached, with the counts next to the percentages.
Acceptance:
- T11-A1 — Given the scenario, when `tune.py` is run, then it produces a thresholds file, calls the models only once for each distinct question and stops if spending exceeds the given limit.
- T11-A2 — Given the tuned thresholds, when `run_eval.py --split test` is run, then the report gives extraction precision and recall, recall@K, the relations' confusion matrix, drift recall on the test part, false drifts on the whole scenario, replay cost and duration, each with its count.
- T11-A3 — Given the report, when a value is below the threshold of G2, G3 or the cost and duration targets, then the report flags it as not reached.
Out of scope: Jev cascade and reranker (deferred by D16).
Log:
- base: cd2f49c
- Tests written ahead (in `.egm/helmuth/next-tests/T11/`).
- frozen tests: 6cba284 — backend/tests/unit/test_eval_metrics.py, backend/tests/unit/test_eval_tune.py, backend/tests/unit/test_eval_report.py. The real measurement with real models, Postgres and `fake_ingest` isn't covered by the automatic tests: it has to be run by hand (Verification Plan, Evaluation).
- agy: attempt 1 started
- agy: conversation aa33717b-7afe-4f89-b5dd-e1b5412443dc, status SUCCESS, outcome DONE. Master's verification: no commit from Antigravity, only the four new modules in `eval/`, full backend suite green, `ruff` (also on `eval/`), `mypy` clean, frozen tests intact, no comments. The `main()` of `run_eval.py` with real models wasn't run (it costs): still to run by hand.
- executor: agy (1 attempt) — commit aea124d
- review:
  - correctness "OK" but with 2 IMPORTANT: the tenant's daily cap (3 USD) stops tuning before `--max-usd`; `run_eval.py` without a spending limit;
  - compliance NEEDS FIXING, 5 IMPORTANT: tenant cap; tuning candidates different from the extracted baseline and transitions counted several times; drift counted only from the relation of the first `transition_proposed`; precision with all the unmatched extractions in the `test` split; replay loop copied instead of the real pipeline;
  - MINOR: helpers copied from `load_demo`; tile target as accuracy and not F1; cache key; default thresholds used silently; `tile_change` without a `new_tile_id` check.
- agy: attempt 2 started (review findings)
- agy: conversation aa33717b-7afe-4f89-b5dd-e1b5412443dc, status SUCCESS, outcome DONE. Master's verification: full suite 250 passed (8 new in `test_eval_review.py`), `ruff` and `mypy` clean also on `eval/`, frozen tests intact, no comments. Commit 55e4b63 (`fix(T11): review`).
- verification after the fix: correctness OK (2 of 2 resolved), compliance OK (7 of 7 resolved); no new BLOCKING or IMPORTANT, no comments.
- MINOR not fixed: `fake_ingest.py` uses private members of `load_demo`; in tuning the tile target is accuracy and not F1; the cache key doesn't match that of the test recordings.
- Still by hand: run `eval/tune.py` and `eval/run_eval.py` with the real models (estimated cost under 10 USD) and record the G2 and G3 numbers in the README.
- closed: final sha 55e4b63.

## T12 · Realign: "Accept" and "Open ticket"   [done]
Type: vertical slice
Source: CUJ 4; G6; Domain reference, "Human in the loop" (linked people); Decisions (D7, D12, D19, D23); Plan, `POST /api/realign/preview`, `execute`, `GET /api/realign/{id}`, files 13 (`RealignPreview`), 34 (actions table, `open_ticket`, `accept`), DI36
Depends on: T8, T10
Existing code touched: none
Executor: claude
Goal: On a decision in drift with a reviewed transition, the panel offers the actions available for its state, with the suggested one highlighted. "Accept" records the reason and takes the decision out of drift. "Open ticket" shows title, description and proposed assignee, and after confirmation creates the issue with the user's permissions.
Acceptance:
- T12-A1 — Given a superseded and confirmed decision, when the user chooses "Accept" and writes the reason, then the decision goes back to confirmed with the new text, leaves the drift and the history shows the action with the reason; without a reason the action doesn't start.
- T12-A2 — Given a decision in drift, when the user chooses "Open ticket", then they see the preview with title, description and proposed assignee, and the issue is created only after explicit confirmation, with Helmuth's marker; the decision stays in drift with the ticket in the history.
- T12-A3 — Given a user without permission to create issues in the project, when they confirm opening the ticket, then the app shows that Jira rejected the write and doesn't record the action.
- T12-A4 — Given an action executed on a transition, when the user later reviews that transition, then the panel shows the warning that the action was taken on a verdict later corrected, with the link to fix by hand.
- T12-A5 — Given a still provisional transition, when the user opens the panel, then the realignment actions are not available.
Out of scope: "Update the spec" (T13).
Log:
- base: 55e4b63
- Tests written ahead (in `.egm/helmuth/next-tests/T12/`); first run: 15 red for missing functionality (404 on `/api/realign/*`), 1 green guard (no `realignment_stale` without an executed action); 6 red in the page.
- frozen tests: c8e59f1 — backend/tests/integration/realign/{__init__,conftest,test_realign}.py, forge-app/static/board/src/panel/RealignPreview.test.tsx.
- Antigravity available (preflight test passed).
- executor: claude; feat 1d1c4e5. Choices: `update_spec` answers 409 `action_unavailable` until T13; the "Open ticket" preview reads issue type and assignees with the user's token (otherwise the system one); the transition's `realignment_*` facts count for `last_seq`, so the next review uses the seq of the last fact; `accepted_at` is reset when a review changes the state (design, `decisions`); issue link from the site, otherwise from the `self` field of Jira's response.
- review: correctness NEEDS FIXING (1 IMPORTANT: issue key lost if saving `external_done` fails, so a new "Confirm" creates a second issue); compliance OK.
- fix e49e917 (`fix(T12): review`): if saving fails after the issue is created, the key is rewritten in a new transaction. Suite green (backend 266, frontend 83).
- verification: correctness OK (finding resolved); compliance NEEDS FIXING: one case stays open.
- **Open (IMPORTANT, compliance)** — After Jira has created the issue, the app still reads the site address from the database to build the link. If exactly that read fails, the issue key isn't saved and a new "Confirm" would create a second identical issue on Jira. It's rare (it needs a database failure at that instant), but it's the same guarantee the design asks for. Options: (a) **recommended**: move the link read after saving the key (or use the link returned by Jira if the read fails), two lines, then reviewers' verification on this point only; (b) accept as is; (c) defer to a new ticket.
- MINOR findings (not fixed): `realignment_stale` duplicated if the same transition is reviewed twice; "Open ticket" preview reading Jira with the user's token instead of the system one (D23); generic message for `update_spec` and `refresh_embeddings` not called (to do in T13); fallback without a lock between rollback and new save and no test of the fallback.
- User's decision of 2026-12-10 on the open finding: option (a). Fix fb4711b: the issue key is saved before reading the site address; the fallback builds the link without the database (site from the FIT, otherwise Jira's link). Suite green (backend 266). Both reviewers' verification: OK, finding resolved.
- MINOR findings of the verification: in the fallback, if the FIT doesn't carry the site, the saved link is Jira's REST one; if the fallback fails too the key is lost (double database failure).
- closed: final sha fb4711b. A1–A5 satisfied.

## T13 · Realign: "Update the spec"   [done]
Type: vertical slice
Source: CUJ 4; G6; Decisions (D21, D23, D25); Plan, file 34 (`update_spec`, `external_done`), `baseline_updated`, DI12
Depends on: T12
Existing code touched: none
Executor: claude
Goal: For a decision that comes from a Confluence page, the user sees the diff of the proposed paragraph (marked as model-generated text) and, after confirmation, the app writes the page's new version with their permissions. The decision goes back to confirmed and the text in the spec is updated without generating drift.
Acceptance:
- T13-A1 — Given a decision superseded from a Confluence page, when the user asks for the preview and confirms, then the page has a new version with the updated paragraph, the decision goes back to confirmed with the spec text equal to the current text, and the next replay creates no drift from that edit.
- T13-A2 — Given a page edited by someone after the preview, when the user confirms, then the app asks for a new preview and doesn't write.
- T13-A3 — Given a decision that comes from a repository file, or a read-only Confluence, when the user opens the panel, then "Update the spec" is not available.
- T13-A4 — Given a successful Confluence write followed by a backend error, when the user retries, then the app completes the recording without writing the page again.
- T13-A5 — Given a decision already updated once, when it changes again and the user updates the spec, then the app finds the paragraph written the previous time.
Out of scope: updating repository files.
Log:
- base: 265c26e
- Antigravity not needed: T13 has `Executor: claude`. Starting suite green (backend 425, frontend 244).
- frozen tests: 3b48f5c — backend/tests/integration/realign/{conftest,test_update_spec}.py, forge-app/static/board/src/panel/RealignUpdateSpec.test.tsx. First run: backend 10 red (409 `action_unavailable` on `update_spec`), 4 green guards on A3; frontend 3 red ("Update spec" missing), 1 green (A3 with a repository file).
- implementation (executor: claude): `update_spec` in `services/realign.py` (preview with the judge and a word diff; execution that rereads the page with the user's token, 409 `stale_page_version` if the version changed, writing the next version, `external_done` with the written version, then `baseline_updated` + `realignment_executed` in the same transaction); `<p>`/`<li>`/`<td>` block found with `quote_check.locate` in `ingest/storage.py`; new `BaselineUpdated` fact in the projection (updates `spec_statement`, `quote`, version in `source`); panel with "Update the spec" (only for decisions from Confluence or `new`), diff and "Model-generated text" warning. Choices: `external_version` becomes an integer (migration 0002, API and fact), as the tests ask; for `new` the paragraph is added after the block of the first retrieval candidate with a Confluence source; `refresh_embeddings` isn't needed because `statement` doesn't change. Regenerated `openapi.json` and `schema.ts` (two T19 endpoints were also missing).
- Suite: frontend 248 green; backend 431 green and 6–8 T13 tests red at random because of D23 (it depends on which of the two identical pawns gets replaced). Review not done yet: it happens after the decision on D23.
- D23 accepted by the user; fake judge fixed. Code fix found with A5: `TransitionProposed` and `EvidenceAdded` reset `accepted_at` when they change the decision's state (before, only the review reset it, but it found the state already changed by the proposal), so an accepted or updated decision goes back into drift at the next change. A5 waits for D24.
- D24 accepted by the user; line added to test A5. `tests/integration/realign`: 30 green.
- review: correctness OK with 2 IMPORTANT; compliance NEEDS FIXING with 1 IMPORTANT. IMPORTANT: (1) with read-only Confluence the panel still shows "Update the spec" and the block comes only after the click (A3; both reviewers); (2) a paragraph with links, bold or macros loses them in the new version, and the preview doesn't say so (correctness; MINOR for compliance). MINOR: for `new` the first candidate with a Confluence source is used, not the first candidate overall (file 34's table ambiguous with respect to line 1203); `refresh_embeddings` doesn't exist in the code (predates T13).
- fix (`fix(T13): review`): `board.spec_writable` in the `GET /api/board` response (from `CONFLUENCE_WRITE_ENABLED`), passed to the panel, which with read-only Confluence doesn't show "Update the spec"; the preview carries `drops_formatting` when the paragraph to replace contains markup, and the panel warns "This paragraph has links or formatting that the new text will not keep.". New tests: `backend/tests/unit/test_t13_storage_blocks.py`, `forge-app/static/board/src/panel/RealignSpecWritable.test.tsx`. Suite green: backend 466, frontend 250.
- verification: correctness OK (findings resolved); compliance OK (finding resolved).
- Design doc updated with T13's choices: `board.spec_writable`, `drops_formatting` in the preview, integer `external_version`.
- MINOR findings (not fixed): for `new` the first candidate with a Confluence source is used, not the first overall; `refresh_embeddings` doesn't exist in the code (predates T13; with `update_spec` the `statement` doesn't change).
- closed: final sha 7d04944. A1–A5 satisfied.

## T14 · Timeline: review the history   [done]
Type: vertical slice
Source: CUJ 5; G5; Decisions (D9, D20); Plan, files 8, 14 (timeline), 15 (`Timeline`, `projection.test`), `GET /api/board` (`steps[]`), DI1, DI23, DI42
Depends on: T8
Existing code touched: none
Executor: agy
Goal: Under the board a stepped slider goes through all the facts from time zero to today, with per-day bars and a play button. The board shows the state at each step, including tiles later deleted, and animates only where something changes.
Acceptance:
- T14-A1 — Given a board with transitions, when the user drags the slider back, then the board shows that step's state, including tiles later deleted and with pawns not yet born absent.
- T14-A2 — Given the slider on a past step, when the user tries to confirm, move or realign, then the board doesn't allow it until you go back to the last step.
- T14-A3 — Given play, when it starts, then it advances 2 steps per second and animates only the pawns whose state changes.
- T14-A4 — Given the last step, when compared with today's board, then the two states match.
Out of scope: —
Log:
- base: 65cd1c7
- Tests written ahead (in `.egm/helmuth/next-tests/T14/`). Before freezing, the master moved the shared file to `fixtures/board_steps.json` at the repository root (file 39: "fixtures/", shared between Python and TypeScript), and fixed the path in the two tests' imports accordingly.
- frozen tests: 3731138 — fixtures/board_steps.json, forge-app/static/board/src/state/projection.test.ts, forge-app/static/board/src/timeline/Timeline.test.tsx.
- agy: attempt 1 started
- agy: conversation 02463434-d1d8-49d5-bbe9-fc72ae7e1806, status SUCCESS, outcome DONE. Master's verification: no commit from Antigravity, only frontend production files, frontend 72 passed, `eslint`, `build`, `check:api` clean, frozen tests intact, no comments.
- executor: agy (1 attempt) — commit 7913cea
- review: correctness OK (MINOR: day bars not reachable from the keyboard; `data-changed` highlight that stays after play); compliance NEEDS FIXING (IMPORTANT: if the board reloads during play, playback goes back to `playOrigin`; MINOR: `sameDecisionState` compares a fixed list of fields; the ticket says "Existing code touched: none", but for read-only and animation App, Bench, HexBoard, Pawn, Tile, PawnPanel and PendingBanner change, changes needed for A2 and A3; day bars without keyboard).
- agy: attempt 2 started (review findings)
- agy: conversation 02463434-d1d8-49d5-bbe9-fc72ae7e1806, status SUCCESS, outcome DONE. Master's verification: frontend 73 passed (1 new, `TimelineReload.test.tsx`), lint and build clean, frozen tests intact, no comments. Commit 1528ae5 (`fix(T14): review`).
- Fix verification: correctness OK, compliance OK.
- MINOR: day bars not reachable from the keyboard (they are clickable `div`s); `data-changed` highlight that stays after play; `sameDecisionState` compares a fixed list of fields; existing code touched (App, Bench, HexBoard, Pawn, Tile, PawnPanel, PendingBanner) for read-only and animation, needed for A2 and A3.
- **Closure (2026-12-10):** final sha 1528ae5. A1–A4 satisfied.

## T15 · Rovo agent "Helmuth"   [done]
Type: vertical slice
Source: CUJ 6; G7; Technical Plan, "Rovo and MCP"; Domain reference, "Rovo agent and MCP server"; Decisions (D7, D23); Plan, files 3 (Rovo modules), 33, 35 (`rovo.py`), "Link to the board", DI6, DI43
Depends on: T10
Existing code touched: none
Executor: claude
Goal: The site has the Rovo agent "Helmuth" with four read-only actions. Asking "we want to move to MongoDB, does it conflict with the spec?" or "what changed since October?", the agent answers quoting the decision, the spec section, the state and the link to the pawn.
Acceptance:
- T15-A1 — Given the demo board, when a user asks Rovo whether moving to MongoDB contradicts the spec, then the answer quotes the "PostgreSQL" decision, its section and the link to the pawn.
- T15-A2 — Given the demo board, when a user asks what changed since a date, then Rovo lists the drift per tile and the main changes after that date.
- T15-A3 — Given any of the four actions, when Rovo calls it, then no fact is written and no transition is confirmed.
- T15-A4 — Given a slow model or the spending cap reached, when Rovo calls `check_against_spec`, then it receives a clear error within Forge's time limit.
Out of scope: MCP server (T17).
Log:
- base: 643a176
- D4 (Rovo payload shape): Forge documentation (manifest-reference/modules/rovo-action) — the remote endpoint receives the action's inputs as top-level keys plus `context` (`cloudId`, `moduleKey`, possibly `jira`/`confluence`); check on the site still to do.
- frozen tests: 13bff37 — backend/tests/integration/rovo/{__init__,conftest,test_rovo_mcp}.py. Red for the right reason: 404 on `/rovo/*`, `KeyError` on the manifest's `rovo:action`/`rovo:agent` modules. Manual checks on the site (not automatable): Rovo's action choice and model answer (A1, A2), real payload shape (D4), A4's error as seen by Rovo.
- executor: claude; feat ae0f1d1: `/rovo/<action>`, `drift.get_drift_summary`, `drift.check_against_spec`, `llm.synchronous_calls` (one retry, 12 s), `action`/`rovo:agent` modules in the manifest (D15). Frozen tests after D14 and D15: efe2804. Choices: `items` of `get_drift_summary` is the function's object (`tiles`, `changes`); `since` optional (if missing, time zero); board not active → 409 `invalid_state`; without a board → 404 `no_board`. Suite green (backend 289, frontend 83), `forge lint` clean.
- review: correctness OK (MINOR only); compliance NEEDS FIXING (1 IMPORTANT: Rovo's `get_decision_history` returned only the facts, without file 33's `decision` object).
- fix d052add (`items` = whole object: it broke a frozen test, which expects the facts in `items`; committed before reading the suite result) and 8008d4f (facts in `items`, decision in the `decision` field). Backend suite green (289).
- verification: correctness OK; compliance: finding resolved, but **new BLOCKING**: the `DecisionHistoryResponse` model of `api/rovo.py` has the same name as the one in `api/decisions.py`; FastAPI renames both OpenAPI schemas, `schema.ts` loses `DecisionHistoryResponse` and `tsc --noEmit` (so the board's `npm run build`) fails. The page tests pass because vitest doesn't check types.
- ~~Open (BLOCKING)~~ resolved — The board didn't compile because of a duplicate name introduced by the fix. Options: (a) **recommended**: rename the Rovo model to `RovoDecisionHistoryResponse`, regenerate `openapi.json` and `schema.ts`, check `tsc --noEmit` and build, then reviewers' verification on this point only; (b) another fix given by the user.
- MINOR findings: `items` of `get_drift_summary` is the object (`tiles`, `changes`) while the other actions have lists; `synchronous_calls` turns every `TimeoutError` of the block into a model error (even a database timeout); `since` required for Rovo in the manifest but optional in the backend; `_in_drift` of `drift.py` excludes discarded decisions and differs from the one in `realign.py`; "Other" entry (null `tile_id`) in `tiles[]` for decisions without a tile, not planned by the design.
- Manual checks on the site still to do: Rovo's action choice and answer (A1, A2), payload shape (D4), `siteUrl` in the actions' FIT (D14), A4's error as seen by Rovo.
- User's decision of 2026-12-10: option (a). Fix 5a01167: Rovo model renamed to `RovoDecisionHistoryResponse`, `openapi.json` and `schema.ts` regenerated; `tsc --noEmit`, board build and `check:api` clean; suite green (backend 289, frontend 83); frozen tests unchanged since efe2804.
- Verification on that point only: correctness OK, compliance OK; no new findings.
- **Closure (2026-12-10):** final sha 5a01167. A1–A4 covered by tests; the manual checks on the site listed above remain.
- Test on the Forge demo site (2026-12-10; the free development site has no Rovo): A1 verified, the answer quotes "PostgreSQL 16", the "Data model" section and the text. Action payload (D4) and `siteUrl` (D14) work. The link to the pawn didn't open the board: the FIT carries the environment as an ARI (`ari:cloud:ecosystem::environment/<app>/<env>`), and the link now uses only the last segment; new test `tests/unit/test_board_url_environment.py`. Two "Helmuth" agents in Rovo (Jira and Confluence installation): to decide.
- The link opened the board without the panel: reading `decision` from `extension.location` ("Link to the board", verified on day 1) wasn't in any ticket. Now the page opens the panel of the given decision; new test `panel/DecisionLink.test.tsx`; frontend 86 tests green, lint, types and build clean.
- A2 on the demo site: "what changed since October?" answers 0 changes, because the demo scenario has fixed dates between January and February 2026 and Rovo understands October 2026. Rovo invented a link to the board (`helmuth.app/board`), because the summary doesn't carry one. "Other" has 12 decisions in drift. To decide.
- Check on the demo site after D16 (2026-12-10, new installation): A1 and A2 verified by the user. The link opens the board with the decision's panel; "what changed since October?" lists drift per tile and changes with the real board link. Only A4's error in Rovo remains to see. Open: two "Helmuth" agents (Jira and Confluence installation), many decisions in "Other", board style different from the prototype (`helmuth-prototype.html` (design mockup kept outside the repository), never cited in the tickets), `POST /forge/uninstalled` still 404 (T19).
- User's decisions of 2026-12-10: two "Helmuth" agents in Rovo (Jira and Confluence installation; they read the same tenant, the Jira installation's): left as is and the README explains it (in T21). "Other": deviation D17, accepted. Board style: ticket T22, criteria approved.

## T16 · Create and delete tiles   [done]
Type: vertical slice
Source: CUJ 8; Domain reference, "Cross-cutting rules" (new tiles, deleted tiles) and "Board and UX" (Shape, Tile editor); Decisions (D11, D19, D27); Plan, `POST /api/tiles`, `DELETE /api/tiles/{id}`, errors `position_taken` and `validation_error`, files 11 (`TileEditor`), 26b, DI13; design `Tile editor-html.zip` (design mockup kept outside the repository)
Depends on: T8, T24
Existing code touched: `forge-app/static/board/src/` (board, side panel), `backend/helmuth/api/`, `backend/helmuth/jobs/` (reassignment)
Executor: claude
Goal: On today's board the user creates a tile from a "+" with the design's editor (title, description, biome, pawn set, colour, suggested sources, preview) and deletes a tile with the X, after a confirmation. On deletion, the pawns go to "Other" and the classifier proposes a remaining tile for each as a transition to confirm; if none fits it stays in "Other". The gear opens the tile's card read-only. Tiles are not edited after creation.
Acceptance:
- T16-A1 — Given a free space with "+" on today's board, when the user fills in the editor and presses "Create the tile", then the tile appears at that spot, with the chosen title, biome, set and colour; while title or description are empty the button stays disabled, and "Cancel" closes the editor without creating anything.
- T16-A2 — Given a tile with pawns, when the user presses the X and confirms "Delete" in the box that says how many pawns move to "Other", then the pawns move to "Other" and, after the reassignment job, each shows the proposed tile with the "to confirm" mark, or stays in "Other" without a proposal; with "Cancel" nothing changes.
- T16-A3 — Given a tile, when the user presses the gear, then the tile's read-only card opens on the right, with the explanation that tiles aren't edited and the button to delete it.
- T16-A4 — Given a position already taken or off the plane, when the request to create a tile there arrives, then the app rejects it with a clear message and writes nothing; on a past timeline step "+", X and delete gear are not available.
- T16-A5 — Given a pawn with an open transition in the deleted tile, when the user reviews that transition, then the pawn receives its tile proposal.
Out of scope: editing an existing tile (D27); moving tiles (T26); confirming the proposal from the pawn panel (T25).
Log:
- Revised on 2026-12-11 for D27: editor and borderless plane of the new design; executor from `agy` to `claude` because it creates the tile APIs.
- base: 7c6e664
- characterization: no new tests; transition review, board, pawn panel and pawn moves are already fixed by the frozen tests of T4, T8, T22, T24, T25 and T26.
- frozen tests: 2338a75 — backend/tests/integration/baseline/test_tiles.py, backend/tests/integration/replay/test_tile_delete_transition.py, forge-app/static/board/src/board/TileCreateDelete.test.tsx
- executor: claude. Backend: `TileDeleted` fact (`tile_id`, `deleted_at`) and `reassign` field of `TransitionProposed` in `domain/models.py`; projection of `tile_deleted` (tile marked deleted, pawns in "Other" with `needs_reassign`, proposals toward the deleted tile cleared) and `needs_reassign` cleared by the `transition_proposed` with `reassign`; `services/tiles.create_tile` and `delete_tile` (409 `position_taken`, 422 `validation_error` for empty title or description and a spot off the plane, 404 for a deleted or missing tile; on a draft the tile's `draft_decisions` get no tile and the job isn't queued); `POST /api/tiles` and `DELETE /api/tiles/{id}` in `api/tiles.py`; job `jobs/reassign_tiles.py` (file 26b) registered in `main.py`, which uses `tile_targets` and `choose_tile` of `jobs/replay.py` (made public); `confirm_transition` queues `reassign_tiles` if the reviewed pawn still needs reassignment; `GET /api/board` without the deleted tiles (D19). Frontend: `setup/TileEditor.tsx` (new editor and read-only card, the design's English texts), "+" of `EmptySlot` opening the editor and disappearing in the past, X and gear in `Tile.tsx` with the confirmation box, `createTile`/`deleteTile` in `api/client.ts`, right panel and reassignment progress bar (`JobProgress`) in `App.tsx`.
- Changes to test files authorized by the user (2026-12-11): `boardFixture.ts` (T4's) declares the `FixtureTile` type of `makeTiles()` with non-literal id, title, q and r, because T16's frozen test didn't pass `tsc`; in `test_tile_delete_transition.py` (T16's frozen) an unused import removed and the A5 test name shortened (`test_t16_a5_open_transition_in_deleted_tile_gets_proposal_after_review`) for `ruff`. No behaviour change.
- Verified: `npm test` 218 passed, `eslint`, `tsc`, build and `check:api` clean; `uv run pytest` 338 passed, `ruff check` and `mypy` clean. `ruff format --check` flags only `tests/unit/test_projection_tile_move.py` (T26's frozen), already so before T16.
- review: correctness OK and compliance OK, no BLOCKING or IMPORTANT, no fix round.
- MINOR: (1) `delete_tile` and `_installation_board`/`create_tile` in `services/tiles.py` duplicate part of the lock and board-state check logic; (2) if the `reassign_tiles` job ends `failed`, the board reloads without a warning and the pawns stay in "Other" without explanation; (3) when a tile is deleted, decisions with `ruin_tile_id` on that tile keep the reference: with D19 the tile no longer reaches the frontend and that origin ruin isn't drawn (edge case).
- To check by hand on the site (A5/A6/A8 of the Verification Plan): tile editor and preview, X and gear on hover and from the keyboard, confirmation box, "Reclassifying the pawns…" bar and "to confirm" proposals in "Other" after the real job with the real models.
- **Closure (2026-12-11):** final sha 3975d55.
- Additions after closure, at the user's request (2026-12-11), frontend only: the deletion confirmation box sits above the neighbouring tiles (the tile showing it raises its layer); after creation the "New tile" notice appears (`setup/NewTileNotice.tsx`, 8-bit style, closed with "Got it" or Esc) explaining that the pawns already on the board stay where they are and that the new tile joins the classifier's candidates from that moment ("New tiles" in the design). Tests: `board/TileDeleteLayer.test.tsx`, `setup/NewTileNotice.test.tsx`.

## T17 · MCP server with a per-board token   [todo]
Type: vertical slice
Source: G7 (MCP bonus); Technical Plan, "Rovo and MCP"; Decisions (D7, D23); Plan, `/mcp`, `mcp-tokens`, files 14 (`McpTokens`), 19 (`mcp_token.py`), 36, DI6
Depends on: T15
Existing code touched: none
Executor: claude
Goal: A project administrator generates an MCP token, which they see only once. With that token, an external agent such as Claude Code calls the same four read-only functions as the Rovo agent.
Acceptance:
- T17-A1 — Given a project administrator, when they generate a token, then they see it only once and afterwards the list shows only label and last use.
- T17-A2 — Given a user without the project administration permission, when they try to create or revoke a token, then the operation is rejected.
- T17-A3 — Given a valid token, when Claude Code connects to `/mcp`, then it sees the four functions and `check_against_spec` answers like the Rovo action.
- T17-A4 — Given a revoked or made-up token, when an agent calls `/mcp`, then the call is rejected.
Out of scope: functions that write (D7).
Log: —

## T18 · Helmuth panel in the issue   [todo]
Type: vertical slice
Source: CUJ 9; G7; Decisions (D11, D13, D18); Plan, `GET /api/issue-check`, files 3 (`jira:issuePanel`), 14b, 35b, DI18
Depends on: T15, T22
Existing code touched: none
Executor: agy
Goal: Opening an issue of the board's project, the Helmuth panel says whether title and description contradict a spec decision, with quote, section and link to the pawn, or that the issue is consistent. Reopening an unchanged issue doesn't call the models again.
Acceptance:
- T18-A1 — Given the demo board, when someone creates and opens the issue "Migrate orders to MongoDB", then the panel shows "Contradicts: PostgreSQL as primary database" with the spec section and the link to the pawn.
- T18-A2 — Given an issue consistent with the spec, when it is opened, then the panel says it is consistent with the spec.
- T18-A3 — Given an issue already checked and not changed, when it is reopened, then the panel shows the same result without calling the models; after a confirmation that changes the decisions, the check is redone.
- T18-A4 — Given an issue of another project, or a site without a board, when it is opened, then the panel invites to open Helmuth in the right project, without calling the models.
Out of scope: —
Log: —

## T19 · Privacy: uninstallation, deletion and personal data   [done]
Type: vertical slice
Source: Non-Functional Requirements (security and privacy); Decisions (D23); Plan, `DELETE /api/board`, `POST /forge/uninstalled`, files 3 (trigger), 35 (`lifecycle.py`, `board_admin.py`), 35c, 35d, DI28, DI44
Depends on: T9
Existing code touched: none
Executor: claude
Goal: Uninstalling the app deletes all the site's data in the backend. A project administrator can delete the board at any time. The stored Atlassian accounts are periodically reported to the personal data API, and closed ones are anonymized. If the uninstall event doesn't arrive, the cleanup of inactive sites kicks in.
Acceptance:
- T19-A1 — Given a site with board, events and tokens, when the app is uninstalled, then the backend no longer contains any data of that site.
- T19-A2 — Given a project administrator, when they delete the board, then all the board's data disappears and Jira and Confluence stay intact; a user without that permission, or a running job, make the operation be rejected.
- T19-A3 — Given a closed account among the stored authors and actors, when the replay runs the reporting (at most every 7 days), then that id is replaced by `deleted-account` in facts, evidence, events and links.
- T19-A4 — Given the cleanup of inactive sites switched on, when a site hasn't called the backend for more than 30 days, then its data is deleted; with the cleanup off it remains.
Out of scope: —
Log:
- base: 13805f0
- frozen tests: 524b24c — backend/tests/integration/privacy/ (conftest.py, test_uninstall.py, test_delete_board.py, test_personal_data.py, test_purge.py): 29 red for the right reason, 1 green guard (no reporting if the last report is recent)
- test assumptions: the closed id is replaced in the whole payload (not only in known author fields); `DELETE /api/board` without parameters, project taken from the board; 409 with a `queued` or `running` job of any type
- suspended at the user's request after the tests (step 4 to do)
- step 4 (2026-12-12): implemented `POST /forge/uninstalled` (`api/lifecycle.py`), `DELETE /api/board` (`services/board_admin.py`), `services/personal_data.py` called by the replay's download with the user's token, `jobs/purge_inactive.py` with a daily task in the worker (off by default, `PURGE_INACTIVE_ENABLED=false` as per D2). 29 tests out of 30 green; the thirtieth fails on its own initial check: deviation D21. Code not committed pending the decision on D21.
- D21 accepted: frozen tests updated in 8e1e53d (only the initial check of `test_uninstall.py`); 30 out of 30 green, backend and Forge suites green.
- executor: claude — feat a37b989
- step 5 to do: the gr-correctness-reviewer and gr-compliance-reviewer agents weren't loaded (session started outside the repository); resume from the review in a session opened in the project folder.
- choices: `deleted-account` also replaced in `labeled_examples.actor`; links that would become duplicates after anonymization are deleted; reporting errors don't stop the replay (retried at the next replay); "Delete board" button in the UI deferred to T17 (file 14, `McpTokens.tsx`).
- added choice: the cleanup of inactive sites uses `last_seen_at` and, if missing, `created_at`, so a site never seen with a FIT doesn't stay forever.
- step 5 (2026-12-12): full suite on the first run 424/425, `test_T9_A3_second_refresh_does_not_repeat_transition` (T9) failed; on its own it passes 6 times out of 6, together with the privacy tests it passes, and on the second full run 425/425: flakiness of the T9 test, unrelated to T19. `npm test` green (244).
- review: correctness OK, compliance OK; no BLOCKING or IMPORTANT, no comments in the code, no file touched by the reviewers. No fix round.
- MINOR (not fixed): (1) the cleanup of inactive sites doesn't exclude tenants with a `queued` or `running` job, and a running job would fail writing to deleted rows (cleanup off by default, unlikely case); (2) an anonymized account has `closed_at` and is no longer reported: new events with the same id would stay in clear (Atlassian doesn't reuse ids); (3) `_report_personal_data` catches only Atlassian errors: a database error during anonymization makes the replay fail, while the choices say reporting doesn't stop the replay.
- **Closure (2026-12-12):** final sha a37b989 (code), review without fixes. A1, A2, A3, A4 satisfied. Deviation D21 accepted, design doc unchanged.

## T20 · Full wizard and Teamwork Graph on the development site   [done]
Type: vertical slice
Source: CUJ 1; G8; Technical Plan, "Teamwork Graph in the plan"; Domain reference, "Teamwork Graph"; Decisions (D14); Plan, `GET /api/setup/suggested-docs`, files 11 (tiles and documents), 28 (`twg.py`), 41
Depends on: T9
Existing code touched: none
Executor: claude
Goal: For a real repository, the wizard lets the user keep, delete or add tiles starting from the 7 proposed ones, and proposes as specification documents the pages linked from the Teamwork Graph. `seed.py` populates the development site with the scenario on a real Bitbucket repository, and the board's scope and grouping come from the Teamwork Graph (if the D14 check succeeded).
Acceptance:
- T20-A1 — Given a linked repository, when the user reaches the documents step, then they see the pages linked to the epics from the Teamwork Graph and can add page URLs and repository paths; if the Teamwork Graph doesn't answer, the list is empty and the wizard continues.
- T20-A2 — Given the tiles step, when the user removes a proposed tile or adds one with title, mandatory description, biome, set, colour and sources, then the board is born with those tiles.
- T20-A3 — Given the empty development site, when `seed.py` is run, then it creates the scenario's project, space, pages, issues, repository and PRs with the simulated dates, and a replay on the board produces the same drifts as the demo board.
- T20-A4 — Given the D14 check succeeded, when the replay builds the links, then the issue → PR → pages edges come from the Teamwork Graph, as well as from the identifiers in the texts.
Out of scope: —
Log:
- base: 5a5c500
- Existing code touched: the field says "none", but the ticket changes `jobs/replay.py` (Teamwork Graph edges in `link_map`), `api/setup.py` and `services/setup.py` (`suggested-docs`) and `SetupWizard.tsx` (tiles and documents steps). No new characterization: the behaviours not to change are already fixed by `SetupWizard.test.tsx`, `DemoSetup.test.tsx`, `test_setup_repository.py` and by the tests in `tests/integration/replay`, which stay in the suite.
- frozen tests: 2d11c10 — backend/tests/integration/sources/test_t20_twg.py, backend/tests/integration/test_t20_suggested_docs.py, backend/tests/unit/test_t20_seed.py, forge-app/static/board/src/setup/SetupWizardTwg.test.tsx
- Not testable automatically: A3 on the real site (creating project, space, pages, issues, repository and PRs, and comparing the drifts with the demo board: the site, Bitbucket and credentials are needed); A4 with the real Teamwork Graph (the tests replace the `twg` functions); the positive list of `suggested-docs` is covered only by the frontend.
- executor: claude — commit 60aa1f6
- Local choices: `twg.py` calls `POST https://api.atlassian.com/graphql/twg` with the user's token (or the system one if missing), the same path used by `requestTeamworkGraph` of `@forge/api`. Issue → PR and issue → commit edges from the curated queries `jiraWorkItemLinkedExternalPullRequests` and `jiraWorkItemDevelopmentArtifacts`; repository → PR, issue → pages and issue → people from persisted Cypher queries, whose keys are in the settings `TWG_REPO_PULL_REQUESTS_QUERY`, `TWG_ISSUE_PAGES_QUERY`, `TWG_ISSUE_PEOPLE_QUERY` (empty: the function returns no edges). Any Teamwork Graph error skips only that call, with a warning in the log: replay and wizard continue. In the wizard, after the repository check, there are two paths: "Next" for the tiles and documents steps, or "Create board with the proposed tiles" (the previous behaviour, which T1's tests use). Proposed pages start selected. `seed.py` uses Atlassian API tokens with email (Basic) on the site URL and an API token with the Bitbucket scopes; variables `SEED_SITE_URL`, `SEED_EMAIL`, `SEED_ATLASSIAN_TOKEN`, `SEED_BITBUCKET_WORKSPACE`, `SEED_BITBUCKET_TOKEN` (plus optional keys and names). The scenario's summarized diffs become real file changes (`requirements.txt`, `docker-compose.yml`, configurations, migrations).
- To check on the site: shape of the curated queries' responses, scopes `read:graph:pull-request:external`, `read:graph:repository:external`, `read:graph:commit:external` in the manifest (major update), registration of the persisted queries, running `seed.py`.
- review: correctness and compliance, NEEDS FIXING. IMPORTANT: Cypher queries unused and persisted keys not configurable; an error on one issue discarded all the edges; Teamwork Graph scopes missing from the manifest; `twg.py` without tests on the real module; A3 not demonstrated; `suggested-docs` slow.
- fix round (b154c44): scopes `read:graph:pull-request:external`, `read:graph:repository:external`, `read:graph:commit:external` in the manifest; errors caught per issue (at most 100 issues); test `tests/unit/test_t20_twg_module.py` on the real module; `demo/twg_queries.py` registers the persisted queries and prints the `TWG_*_QUERY` keys (in `.env.example`); `suggested-docs` reads the pages in parallel with a Teamwork Graph timeout of 8 s; `readableSlug` for malformed URLs. A3 not fixed: it can only be tested on the site.
- verification: correctness OK; compliance NEEDS FIXING.
- **Open, waiting for the user:**
  1. *Long wait if the Teamwork Graph times out.* After the fix each issue retries on its own: if the Teamwork Graph doesn't answer at all (timeout instead of an error), a "Refresh" can wait up to about an hour before continuing with the identifiers only. Options: (a) stop the calls at the first timeout or after a few errors in a row (small fix, recommended); (b) parallel calls with an overall time limit; (c) accept as is.
  2. *A3 not tested.* That `seed.py` creates everything and that the replay gives the same drifts as the demo board can only be seen by running it on the development site with your credentials. Options: (a) you run it (or give me the environment variables in a session) and then we compare the drifts; (b) close T20 with A3 deferred to T21, where the full test is; (c) remove A3 from the ticket.
  3. *D14 result not recorded.* The real Teamwork Graph has never been queried: it needs a deploy with the new scopes (major update, the site asks for consent again), registering the queries with `demo/twg_queries.py` and a test. Options: (a) do it now together with A3; (b) do it in T21.
- MINOR: new relation `issue_person` not planned by the design; `twg.py` signatures different from file 28 (they receive the issue map) and edges requested only for the issues downloaded in the replay; `build_baseline` doesn't update `link_map` from the Teamwork Graph (the replay does); pointer to the README not yet written in `seed.py` (T21); `observed_at` of TWG edges always "now"; `register_persisted_queries` doesn't flag a response without `queryKey`; truncation at 100 issues without a log warning; `readableSlug` without tests; `register_persisted_queries`, `repo_pull_requests` and `issue_people` without direct tests.
- User's decisions of 2026-12-12: point 1 option (a), point 2 option (a) (the user runs `seed.py`), point 3 to do now together with A3. Point 1 applied: at the first timeout, or after 3 errors in a row, the per-issue calls stop with `TeamworkGraphUnavailable`; log warning when issues exceed 100; two new tests in `tests/unit/test_t20_twg_module.py`.
- Test on the site (2026-12-12): `seed.py` succeeded on gr161803 (project LEDG, space LEDG, repository gr161803/ledgerly with 12 PRs). Automatic registration of the queries not possible (401): the three queries were saved by hand in TWG Labs' Query builder and the keys are in the Fly `helmuth-dev` secrets (`TWG_*_QUERY`). D14 result: the relations exist; issue → page goes through `jira_work_item_links_jira_work_item_remote_link` (there is no direct relation to `ConfluencePage`), the filter works on `issue.ari`, not on `key` or `url`; PR URLs in the graph use Bitbucket's internal identifiers, recognised by the backend with the repository's uuid. The wizard proposes the pages of recent issues when the project has no epics (local choice: the design says "epics"). Added outside the ticket: "Delete board" button (b626900) and retrying calls after the backend wakes up on Fly (0ae16b0).
- To do to close: the 2026-12-12 test was done on the demo site (project HD3), not on gr161803/LEDG, so without proposed pages and with only the README (4 decisions). Redo on gr161803: delete the KAN board, create the board from LEDG with the gr161803/ledgerly repository and the "Ledgerly — Technical Specification" page, confirm the baseline, "Refresh"; then check in `link_map` the edges with `source = 'twg'` and compare the drifts with the demo board (A3).
- Test on gr161803/LEDG (2026-12-18): board created from LEDG with gr161803/ledgerly, tiles removed and added (A2 ✅), baseline of 34 decisions. A1 ❌: no proposed page (LEDG has no epics; LEDG-4, -18, -21, -33 have remote links to Confluence pages, but the Teamwork Graph returned no useful rows). A4 ❌: in `link_map` 38 edges, all `payload`, none `twg`; in the replay two `TeamworkGraphUnavailable` and one `ConnectTimeout`, without a reason in the log. A3 ❌: replay without transitions (the demo board HD2 has 15), because time zero was the spec's real date (12/12, created by `seed.py`) and all events, with simulated dates between October and 9 December, were discarded: `build_baseline` read `helmuth.demo_date` only on demo boards.
- Fixes (2026-12-18, decided by the user): `build_baseline` reads `helmuth.demo_date` on every spec page that has it, not only on demo boards (if the property can't be read the real date stays); two new tests in `tests/integration/baseline/test_extract.py`. Teamwork Graph log with the reason for the error (HTTP code and text), the errors of a partial response and the persisted queries that return no rows. Added outside the ticket, requested by the user: "How to fill this step" guide in every wizard step (`setup/WizardGuide.tsx`), open in the repository step with the steps to create the repository access token and the link to the tokens page.
- Bug fixed (2026-12-18): "Delete board" answered 403 to a Jira administrator who doesn't have `ADMINISTER_PROJECTS` in the project's permission scheme (the case of gr161803/LEDG). If `ADMINISTER_PROJECTS` is missing `ADMINISTER` is also checked; new test in `tests/integration/privacy/test_delete_board.py`.
- Second test on gr161803/LEDG (2026-12-18): the spec takes the simulated date (16/10), but time zero stays 12/12 because `README.md` took the date of the repository's last commit (real date). A3 still without transitions. In the Teamwork Graph logs: the curated queries asked for the `id` field on the node, which doesn't exist (the node is directly the `ExternalPullRequest`/`ExternalCommit` union), and `first` = 50 above the maximum of 25, so the persisted queries also came back without rows.
- Fixes: a repository file takes the date of the last commit that changed it (Bitbucket's `filehistory`), with the message's `demo_date` line if present, and the head commit's date if the call fails; curated queries without `id` and `data`, `PAGE_SIZE` at 25. New tests in `test_extract.py` and `test_t20_twg_module.py`; backend suite 507 green. Persisted queries return at most 25 rows per call (no paging with `after`): enough for the scenario, to revisit for large projects.
- Third test on gr161803/LEDG (2026-12-18): A1 ✅, the wizard proposes the 4 pages linked from the issues (Architecture sync, ADR-007, Release retrospective, Observability review). A4: in `link_map` 12 `twg` repo → PR edges and 25 issue → person; the issue → PR and issue → page edges found by the Teamwork Graph match those from the identifiers and stay in the `payload` row (one row per edge). A3 still without transitions: the 4 proposed pages had stayed selected as spec (40 decisions) and have the real date of 12/12, which becomes time zero again. For the A3 test they must be deselected. Bug fixed: "Open" on the proposed pages opened nothing in the Forge iframe; now it uses `SourceLink` (`router.open`), test in `setup/DocumentStepOpen.test.tsx`.
- Bug found, not fixed: in the wizard the tile source search answers 404 (`/api/sources/search` looks for the board, which doesn't exist yet); sources are added by hand.
- Bug fixed after closure (2026-12-18, decided by the user before T21): new `POST /api/setup/sources/search` that searches without a board, with the wizard's project (checked with `BROWSE_PROJECTS` on the user's token) and the just-verified repository and token, sent in the body and not saved; in the wizard the tile editor uses this search (`search` prop of `TileEditor`). Tests in `tests/integration/baseline/test_setup_sources_search.py` and `setup/WizardSearch.test.tsx`.
- Fourth test on gr161803/LEDG (2026-12-18), with the spec only: time zero 16/10, 36 decisions, 13 transitions against the 15 of the demo board HD2. The scenario's 12 deviations match (same outcome and same order); differences due to extraction: on LEDG a new decision on 429 with Retry-After, on HD2 two generic scope sentences superseded and a new decision on the audit table trigger.
- **Closure (2026-12-18), user's decision:** A1, A2, A4 satisfied; A3 satisfied on the scenario's drifts (the differences come from extraction variability, not from the scenario). Still open, not blocking: the source search in the wizard answers 404 (above, later fixed); the Teamwork Graph persisted queries stop at 25 rows per call, without paging.

## T21 · Production, judges' installation and full test   [done]
Type: vertical slice
Source: G1; CUJ 7; Non-Functional Requirements (availability, release); Decisions (D10, D18, D26); Appendix: Codegeist strategy; Plan, file 1, phase 11, `GET /health/budget`, DI19, DI25; Verification Plan (manual E2E)
Depends on: T6, T12, T13, T14, T15, T20, T28, T29
Existing code touched: none
Executor: claude
Goal: Backend and app are in production, with an installation link that works on a clean site, a README with all the steps and an external service that emails the author if the backend goes down or the day's spend exceeds half the cap. The Verification Plan's full test passes starting from the link.
Acceptance:
- T21-A1 — Given a clean Atlassian site, when a judge follows the README from the installation link and presses "Load demo project", then within 15 minutes they have the populated board and, after confirming the baseline, see the drifts, without touching the backend or creating credentials.
- T21-A2 — Given the production backend down, or the day's global spend above half the cap, when the uptime service runs the next check, then the author receives an email.
- T21-A3 — Given the Verification Plan's full test (CUJ 1–8, new issue plus "Refresh", real repository, uninstallation), when it runs on the clean site, then every step succeeds. The MCP call (T17) and CUJ 9 (T18) are out of the test while T17 and T18 stay excluded (D27).
Out of scope: video (manual activity, see Open questions); MCP server (T17) and issue panel (T18), excluded (D27).
Log:
- Note of 2026-12-10 (user's decision on T15): the README must say that two "Helmuth" agents appear in Rovo, one for the Jira installation and one for the Confluence one, and that both are fine. Rovo isn't on free development sites: Rovo tests are done on a Forge demo site (`forge site provision`, `forge install --demo-site`).
- base: a34e373
- frozen tests: e17d0e9 — backend/tests/unit/test_t21_production.py (16 red for missing README and baseUrl fixed on helmuth-dev, 4 green guards on the existing configuration)
- Not testable automatically: installation from the link on a clean site, board within 15 minutes and drifts (A1); UptimeRobot's actual email (A2); the Verification Plan's full test (A3); actual deploys and the deploy freeze from 22 December.
- choice: the manifest's backend is the `${...}` variable declared in `environment.variables` with default `https://helmuth-dev.fly.dev`; the production deploy sets it to `https://helmuth-prod.fly.dev` (Forge CLI manifest variables, checked in the documentation).
- production (2026-12-18, approved by the user): Neon branch `helmuth-prod` (from the `production` branch, which is the development one) with an empty `helmuth_prod` database; the free plan doesn't allow changing Neon's suspend time. Fly app `helmuth-prod` with the secrets of `helmuth-dev` except `DATABASE_URL` and a new `TOKEN_ENCRYPTION_KEY`; deploy with migrations, scaled down to one machine (Fly creates two by default); `/health` and `/health/budget` answer `ok`. Forge: `npm run deploy:production` succeeded on the second attempt (the first was interrupted by a network error), version 2.0.0 in the production environment.
- installation link generated by the user in the developer console (Jira and Confluence) and put in the README.
- executor: claude — feat 6dc1220; backend suite 534, frontend 294 green; frozen tests unchanged.
- review: correctness NEEDS FIXING, compliance OK. IMPORTANT (correctness): the variable's default is the development backend, so a `forge deploy -e production` run by hand, or an `npm run deploy` with `HELMUTH_BACKEND_URL` left exported in the shell, would point to the wrong environment.
- fix round: the `deploy` script also sets `HELMUTH_BACKEND_URL=https://helmuth-dev.fly.dev`; the README warns to always deploy with the two scripts.
- verification: correctness OK (finding closed), compliance OK; no new findings. Known and accepted by the reviewers: a `forge deploy -e production` run by hand still falls back to the development backend, and the README says so.
- **Open, waiting for the user (manual tests):**
  1. *A2:* create the UptimeRobot monitor (Keyword on `https://helmuth-prod.fly.dev/health/budget`, keyword `"status":"ok"`, alert if missing, every 120 minutes, author's email) and check that the email arrives with the backend down.
  2. *A1 and A3:* on a clean Atlassian site, installation from the README's link, "Load demo project" within 15 minutes, baseline and drifts, new issue plus "Refresh", real repository, uninstallation with the site's data deleted in `helmuth-prod`.
  3. After the test: freeze of production deploys from 22 December (D26).
- Test on a clean site (2026-12-18, voceaddon.atlassian.net, account outside the author's organization): the first installation failed because distribution was "Sharing within organization"; with "Sharing" it succeeded on Jira and Confluence. "Load demo project" at 19:41, demo loaded at 19:44, baseline of 34 decisions at 19:45, first replay finished at 19:50 (9 minutes in all) with 12 transitions; cost 0.11 USD. New issue HT-36 "Migrate invoices to MongoDB" plus "Refresh": proposal Confirmed → Under discussion on "PostgreSQL 16 is the primary datastore". CUJ 3, 4, 5, 8 succeeded (CUJ 6 depending on Rovo's availability on the site). Uninstallation: two `POST /forge/uninstalled` → 204, no data of the site in `helmuth-prod` (only the anonymous `spend_global` counter remains).
- Real repository not tested on the clean site, by the user's choice: covered by T20's four tests on gr161803 with the same code.
- UptimeRobot: keyword monitor on `/health/budget` every 120 minutes, alert email received in the user's test.
- Outside the ticket, requested by the user: app icon (`forge-app/assets/helmuth-icon.png`), GitHub repository made public after checking for secrets across the whole history (no secrets), `feat/helmuth` brought onto `main`.
- **Closure (2026-12-18):** final sha 3a8ef13 (code), review with one fix round. A1, A2 satisfied; A3 satisfied without the real repository test on the clean site (user's decision). No MINOR finding open.
- Submission preparation (2026-12-19, user's decision): global daily cap on `helmuth-prod` raised to 5 USD for the judging period (Fly secret `GLOBAL_DAILY_BUDGET_USD`); repository translated to English (Codegeist language rule), Italian test names, file names and documents included.


## T22 · Board with the prototype's look   [done]
Type: vertical slice
Source: Board and UX (Shape, Positions, Colour, states table, Timeline, Side panel, Style, Pawn panel); prototype `helmuth-prototype.html` (design mockup kept outside the repository) (visual reference, texts to translate into English); Decisions (D9, D19, D20)
Depends on: T14
Existing code touched: `forge-app/static/board/src/App.tsx`, `board/` (HexBoard, Tile, Pawn, Bench, EmptySlot), `panel/` (PawnPanel, RealignPreview), `timeline/`, `pending/PendingBanner.tsx`, `review/BaselineReview.tsx`, `setup/SetupWizard.tsx`, `index.html`
Executor: claude
Goal: The board has the prototype's look, with English texts: ivory background, 1 px anthracite lines, terracotta accent only for drift, Inter for the interface and JetBrains Mono for dates and counters, header with the spec and the date, legend of the states with counts, hexagons with title and drift/total counter, "Other" bench, timeline with per-day bars and play, pawn panel with a pixel border in the biome's colour, sections "In the spec", "Today in the work", "History" and "Realign" with the suggested action highlighted. Pawns also move between tiles by dragging them. Current behaviour doesn't change.
Acceptance:
- T22-A1 — Given an active board, when the user opens it, then at the top they see the spec title, the date shown by the timeline and the states legend (Confirmed, Under discussion, Superseded, Abandoned, New) with the number of decisions per state and the total of those in drift.
- T22-A2 — Given a tile with decisions, when the board is shown, then the tile carries its title and the "drift/total" counter of its decisions.
- T22-A3 — Given a pawn, when the user drags it onto another tile and drops it, then the app calls the same move as the "Move…" menu and the pawn goes into the first free slot of that tile; dropped outside a tile, nothing happens.
- T22-A4 — Given a pawn's panel, when it opens, then it shows the sections "In the spec", "Today in the work", "History" and, for final transitions, "Realign" with the suggested action marked "suggested".
- T22-A5 — Given the board, when it loads in the browser, then the Inter and JetBrains Mono fonts come from the app package and no request goes to external domains (Forge's Custom UI blocks them).
- T22-A6 — Given the board next to the prototype, when the user compares them (manual check on the site with screenshots), then palette, fonts, layout of header, honeycomb, bench, timeline and panel match, with English texts.
Out of scope: creating and deleting tiles and the tile card (T16); dark theme (the design defers it); weather layer and animated biomes beyond what already exists; issue panel (T18).
Log:
- base: 384e9ab
- Antigravity not needed: T22 and T23 have `Executor: claude`.
- D18 (spec title in `GET /api/board`) accepted by the user before the tests: the ticket also touches `backend/helmuth/api/board.py`, `services/board_read.py`, `jobs/load_demo.py`, `openapi.json` and `src/api/schema.ts`.
- Local choice: Inter and JetBrains Mono are the woff2 files (variable, Latin subset, OFL) already embedded in the prototype, copied into `src/fonts/` with their licences; no new npm dependency.
- characterization: c53e0a6 — forge-app/static/board/src/board/BoardCharacterization.test.tsx (click on the timeline bars, Enter on the pawn, panel Close, tile/slot attributes)
- frozen tests: ad162a6 — forge-app/static/board/src/board/BoardPrototype.test.tsx, forge-app/static/board/src/fonts.test.ts, backend/tests/integration/demo/test_board_spec_title.py
- Not testable automatically: A6 (visual comparison on the site with screenshots) and the panel's pixel border; A3 "first free slot" is decided by the backend, the test checks the call.
- executor: claude — commit 6796f50
- Local choices: flat-top hexagons as in the prototype (same `q`, `r` coordinates); the `challenged` state label becomes "Under discussion" in the panel too; "suggested" sits next to the button, so the button name stays "Accept" / "Open ticket"; `css: true` in `vite.config.ts` so the tests read the CSS; the wizard and the baseline review take their style from the classes they already had.
- Verified: frontend 106 tests green, `tsc`, `eslint`, `check:api`, build (fonts in `dist/assets`, no external URL); backend 300 green, `ruff`, `mypy`. Preview with test data in headless Chrome: header, legend, honeycomb, bench, timeline and panel as in the prototype.
- review: correctness OK, compliance OK; no BLOCKING or IMPORTANT, no fix round. No file touched by the reviewers.
- MINOR: (1) with a null `spec_title` the header shows "Specification"; (2) with several Confluence pages in the spec, `spec_title` takes the first by `created_at, id`, but the rows are born in the same transaction, so the choice among several pages doesn't follow the order given by the user; (3) double blank line in `styles.css`; (4) to check in A6: terracotta also on the "Today in the work" label and on the timeline's past bars, as in the prototype.
- To do by hand: A6, comparison with the prototype on the site with screenshots.
- **Closure (2026-12-11):** final sha 6796f50. A1–A5 covered by tests; A6 manual.


## T23 · 8-bit loading bars that say what is happening   [done]
Type: vertical slice
Source: Board and UX (Style); user's request of 2026-12-11 (opening the board goes through at least two unexplained waits); Decisions (D10: in development the backend shuts down when not needed, deviation D1)
Depends on: T22
Existing code touched: `forge-app/static/board/src/App.tsx`, `jobs/JobProgress.tsx`, `panel/PawnPanel.tsx`, `board/sprites/` (pawns), `index.html`
Executor: claude
Goal: Every wait on the board shows an 8-bit block bar, with the pixel font Press Start 2P (OFL, in the app package), the board's palette and a sprite pawn advancing above the bar. The bar says which phase is in progress. The percentage appears only where the backend provides it (jobs); in single-request waits the bar advances by phases, without made-up numbers. A single component serves all the waits.
Acceptance:
- T23-A1 — Given the board opening, when the React bundle hasn't started yet, then the frame already shows an 8-bit bar made only of HTML and CSS in `index.html`, which disappears when the app mounts.
- T23-A2 — Given the board opening, when the app loads, then the bar shows in order the phases "Connecting to Jira" (1/3), "Reaching the backend" (2/3) and "Reading the board" (3/3), with the current phase's label, and shows no percentage.
- T23-A3 — Given the "Reaching the backend" phase, when it lasts more than 2 seconds, then the label becomes "Still waking the backend…"; if the response arrives earlier, the label doesn't change.
- T23-A4 — Given a running job (demo project loading, extraction), when the board reads its state, then the bar fills a number of blocks proportional to `progress` and shows the percentage; without `progress` the bar is waiting with no number.
- T23-A5 — Given a bar in progress, when it advances, then the blocks fill one at a time (no continuous fill) and a sprite pawn sits above the last full block; with `prefers-reduced-motion` pawn and blocks move without animation.
- T23-A6 — Given the bar, when it is visible, then it has `role="progressbar"`, the phase label as accessible name and, only for jobs, `aria-valuenow`.
- T23-A7 — Given the board loaded in the browser, when the bar is visible, then the Press Start 2P font comes from the app package with its OFL licence and no request goes to external domains.
- T23-A8 — Given the development site with the Fly machine stopped, when the user opens the board (manual check with screenshots), then they see the bar in `index.html`, the three phases with "Still waking the backend…" and then the board.
Out of scope: sounds; full-page loading screens or mini games; measuring the real progress of a single request; changing the backend's timings or keeping the development machine on.
Log:
- base: b6f2ef7
- characterization: c4555a4 — forge-app/static/board/src/jobs/JobProgressCharacterization.test.tsx (job end, failed job, network error, label, board loading error)
- frozen tests: fffa3e2 — forge-app/static/board/src/loading/PageLoading.test.tsx, JobBar.test.tsx, PanelLoading.test.tsx, InitialBar.test.tsx, loadingHelpers.ts. Before freezing I had the agent fix an A2 test that expected phase 3 with the test board already arrived.
- Interface fixed for the tests: phase 2 = waiting for `GET /health`, phase 3 = waiting for `GET /api/board`; 12 blocks (4 per phase; for jobs `Math.round(progress·12/100)`); `data-testid` `progress-block` and `progress-pawn`, `data-motion` for reduced motion.
- Not testable automatically: A8 (site with the Fly machine stopped, screenshots); the "one block at a time" fill is a staggered CSS animation, the tests only check whole blocks and no transitions; A7 "no external request" is checked by reading the CSS and `index.html`.
- executor: claude — commit bd8753e
- Local choices: the board request starts at once and `/health` runs in parallel (the T1 and timeline tests want the board as the first call); phase 2 lasts until `/health` answers, a `/health` error doesn't stop loading; phases and `/health` only on first opening, reloads after a job read only the board. Press Start 2P taken from the public npm package `@fontsource/press-start-2p` (file and licence copied into `src/fonts/`, no new dependency). "Preparing the ticket…" also uses the bar.
- Verified: frontend 137 tests green, `tsc`, `eslint`, build (Press Start 2P rewritten to `dist/assets` also in the `index.html` bar, no external URL); backend not touched. Preview in headless Chrome with a backend that doesn't answer: "Reaching the backend" 2/3, then "Still waking the backend…" with 8 blocks and the pawn above the last one.
- review: correctness OK, compliance OK; no BLOCKING or IMPORTANT, no fix round. No file touched by the reviewers.
- MINOR: (1) if `/health` hangs, a board error appears only when `/health` finishes; (2) `ariaValue` computed even without a percentage (no effect); (3) bar frame of 2 px instead of the design's 1 px lines (8-bit choice, to confirm in A8); (4) in the no-number wait the pawn bounces above the empty block 0; (5) on first render phase 1 fills the 4 blocks together and the pawn arrives slightly before the last block; (6) `page-loading` class without CSS rules; (7) `prefers-reduced-motion` read only at mount.
- To do by hand: A8, on the development site with the Fly machine stopped.
- **Closure (2026-12-11):** final sha bd8753e. A1–A7 covered by tests (the visual part of A5 by eye); A8 manual.

## T24 · Composable board: borderless plane and growing tiles   [done]
Type: vertical slice
Source: Decisions (D27, D19, D9); Domain reference, "Board and UX" (Shape, Positions, Colour, Timeline, Side panel, Style); Pipeline A, step 6 (Layout); Plan, files 9 and 10; design `Customizable tile board-html.zip` (design mockup kept outside the repository)
Depends on: T22
Existing code touched: `forge-app/static/board/src/App.tsx`, `board/` (HexBoard, Tile, Pawn, Bench, EmptySlot, sprites), `timeline/Timeline.tsx`, `styles.css`
Executor: agy
Goal: The board takes the new design's look, with English texts. Hexagons are flat-top, on a borderless plane that pans by dragging the background, with "−", "+" and "Fit". Each hexagon holds at most 5 pawns: a tile with more decisions grows by one hexagon and, if needed, pushes its neighbours outward. Also: label with title and "drift/total", 5×5 sprite pawns, weather layer, legend with the pawns of the five states, "to confirm" in the header count, "Your board" guide on the right when nothing is selected. Current behaviour doesn't change.
Acceptance:
- T24-A1 — Given a tile with N decisions, when the board opens, then the tile takes one hexagon every 5 slots (at least one), no hexagon shows more than 5 pawns and no pawn overlaps another.
- T24-A2 — Given a tile that must grow without free hexagons next to it, when the board opens, then the neighbouring tiles move outward, no tile overlaps another, and the origins saved in the backend don't change.
- T24-A3 — Given the board, when the user drags the background or presses "−", "+" or "Fit", then the view pans or changes scale; "Fit" shows all the tiles; dragging a pawn moves the pawn, not the view.
- T24-A4 — Given an active board with no pawn selected, when it is shown, then every tile has the label with title and "drift/total", the header says how many decisions there are, how many in drift and how many to confirm, the legend shows the pawns of the five states and the weather, and on the right there is the "Your board" guide with the changes to today's board.
- T24-A5 — Given the board next to the design (manual check on the site with screenshots), when the user compares them, then palette, biomes, pawns, weather, labels, zoom controls, "Other" bench, timeline and guide match, with English texts.
Out of scope: creating and deleting tiles (T16); moving tiles (T26); new pawn panel (T25); the design's "Try the growth" box (demo only); dark theme.
Log:
- base: 4b500d5
- Antigravity available: test of 2026-12-11 with outcome BLOCKED "test", working tree unchanged.
- characterization: 2968907 — forge-app/static/board/src/board/ComposableCharacterization.test.tsx
- frozen tests: ce12a22 — forge-app/static/board/src/board/layout.test.ts, forge-app/static/board/src/board/BoardComposable.test.tsx
- agy: attempt 1 started

## T25 · Pawn panel of the new design   [done]
Type: vertical slice
Source: Decisions (D27, D19); Domain reference, "Board and UX" (Pawn panel) and "First contact"; CUJ 3; Plan, `first_contact` fact, `GET /api/decisions/{id}/history`; design `Pawn panel-html.zip` (design mockup kept outside the repository)
Depends on: T22
Existing code touched: `forge-app/static/board/src/panel/` (PawnPanel, RealignPreview), `backend/helmuth/api/decisions.py`, `backend/helmuth/pipeline/first_contact.py`, `backend/helmuth/services/drift.py`
Executor: claude
Goal: The pawn panel takes the new design's look, with English texts. It contains: header in the biome's colour, "In the spec", "Today in the work", the "How it changed, with sources" history, the question on the provisional reclassification, "Move to another tile", the realignment actions and the "First contact" section with the decision → issue → PR or commit path. To show first contact the decision's history also carries the kind, title and issue of the first PR or first commit.
Acceptance:
- T25-A1 — Given a pawn, when the user opens the panel, then the header shows the tile (with "origin tile → tile" if it changed tile), biome and set, state and any "To confirm", and below there are "In the spec", "Today in the work" and "How it changed, with sources" with the sources of each step.
- T25-A2 — Given a pawn automatically reclassified into a tile, when the user opens the panel, then they see "Moved automatically to <tile>. Is that right?": "Confirm" confirms the transition and removes the "to confirm" mark; choosing another tile corrects the transition with that tile.
- T25-A3 — Given a decision with first contact, when the panel opens, then "First contact" shows the date, the days after the spec (or "born in the work"), whether it is the first PR or the first commit, reference and title, and the decision → issue → PR or commit path with the provenance of each link; without first contact the section doesn't appear.
- T25-A4 — Given the panel open on today's board, when the user chooses a tile in "Move to another tile" and presses "Move", then the pawn moves as with dragging; on a past timeline step moving is not available.
- T25-A5 — Given the panel next to the design (manual check on the site with screenshots), when the user compares them, then look and sections match, with English texts.
Out of scope: "Fix the link" for first contact (deferred, D27); "Update the spec" (T13).
Log:
- base: f34b164
- characterization: no new tests; the behaviours T25 doesn't change are already fixed by the frozen tests of T4, T8, T10, T12, T14, T22 (panel) and by `tests/integration/newdecisions` (history and first contact).
- frozen tests: 8e53410 — forge-app/static/board/src/panel/NewPanel.test.tsx, backend/tests/integration/newdecisions/test_first_contact_detail.py (moved by the agent to a new file, so T10's `test_new_decisions.py` stays intact)
- Interface fixed with the tests: `GET /api/decisions/{id}/history` carries `first_contact` (date, days after the spec, born in the work, kind, reference, title, url, issue, provenance of the link), computed on read; the saved fact doesn't change.
- Local choices imposed by the frozen tests: the heading stays "History" with "How it changed, with sources" below (T22's test); "Move to another tile" moves as soon as the tile is chosen, without a separate "Move" button (T4's test); a single "First contact: <date>" element (T10's test). The "First contact" section sits at the bottom of the panel, as in the design.
- executor: claude — commit 648cc41
- Verified: frontend 188 green, `tsc`, `eslint`, build, `check:api`; backend 305 green, `ruff`, `mypy`. Preview in headless Chrome: header in the biome's colour with "Architecture → Data model" and "Sea · Boats", sections, history with sources and first contact with the three-step path.
- review: correctness OK (1 MINOR); compliance 1 IMPORTANT (negative days shown as "-3 days after the spec") and 2 MINOR.
- fix in 51daf69: the backend gives the real number, negative too; the panel writes "N days before the spec" ("1 day before the spec") when the code arrived before the spec. Fix verification: correctness OK, compliance OK.
- MINOR: (1) panel blocks not reindented after the new containers and a double blank line; (2) without `issue_link` the provenance falls back to "classifier" (it doesn't happen today); (3) no test on negative days.
- To do by hand: A5, comparison with the design on the site with screenshots.
- **Closure (2026-12-11):** final sha 51daf69. A1–A4 covered by tests; A5 manual.

## T26 · Move tiles in edit mode   [done]
Type: vertical slice
Source: Decisions (D27); CUJ 8; Domain reference, "Board and UX" (Shape); Plan, `tile_moved` fact, `POST /api/tiles/{id}/move`, `validation_error` error, file 9
Depends on: T24
Existing code touched: `backend/helmuth/domain/` (facts, projection), `backend/helmuth/eventstore.py`, `backend/helmuth/api/`, `forge-app/static/board/src/board/`
Executor: claude
Goal: On today's board the user long-presses a tile to enter edit mode and drags it onto a free space, or onto another tile to swap them. The move is saved as a `tile_moved` fact and the timeline replays it. Pawns stay in their tile.
Acceptance:
- T26-A1 — Given today's board, when the user long-presses a tile, then they enter edit mode: the tiles wiggle and a bar at the top explains what to do, with "Done" to exit.
- T26-A2 — Given edit mode, when the user drags a tile onto a free space, then the tile moves there with all its pawns and, reloading the page, it is still there.
- T26-A3 — Given edit mode, when the user drags a tile onto another tile, then the two swap places, and the timeline shows the swap as a single step.
- T26-A4 — Given the timeline on a past step, when the user long-presses a tile, then they don't enter edit mode, and the tiles stay where they were at that step.
- T26-A5 — Given a move request toward a spot off the plane, or for a deleted or missing tile, when it reaches the backend, then it is rejected with a clear message and writes nothing.
Out of scope: creating and deleting tiles (T16); moving several tiles together.
Log:
- base: e4216c5
- characterization: no new tests; tile projection, saving, `GET /api/board` and pawn dragging are already fixed by the frozen tests (T1, T4, T14, T22, T24).
- frozen tests: 7dcec0f — backend/tests/integration/baseline/test_tile_move.py, backend/tests/unit/test_projection_tile_move.py, forge-app/static/board/src/board/TileMove.test.tsx
- executor: claude. Backend: `TileMoved`/`TileMove` fact in `domain/models.py`, projection in `domain/projection.py`, parking of the tiles in `eventstore._save_tiles` for the swap (the unique index on the position can't be deferred), `services/tiles.move_tile`, `api/tiles.py` router registered in `main.py`, `GRID_RADIUS` from 2 to 12 (D27's plane; setup message "tile outside the board"), `openapi.json` and `schema.ts` regenerated. Frontend: `moveTile` in `api/client.ts`, `handleMoveTile` in `App.tsx`; in `HexBoard.tsx` long press of 550 ms with 8 px tolerance, edit mode, dragging, drop target and `edit-mode-bar` with "Done"; in `Tile.tsx` props `editing`, `dragOffset`, `onTilePointerDown`, attributes `data-editing`/`data-dragging`, translation with the CSS `translate` property and `pointer-events: none` on the dragged tile; `hm-tile-wobble` wiggle in `styles.css`, off with `prefers-reduced-motion`.
- Local choice: `stateAt` (`state/projection.ts`) at the last step returns today's board (`tiles` and `decisions` of the response) instead of replaying the steps. It is T14-A4's contract ("the last step matches today's board"); T26's frozen tests have a baseline step without decisions and expect the pawns of today's board.
- Verified: `npm test` 204 passed, `eslint`, `tsc` and build clean; `uv run pytest` 321 passed, `ruff` and `mypy` clean; frozen tests unchanged against 7dcec0f.
- review: correctness OK and compliance OK, no BLOCKING or IMPORTANT, no fix round.
- MINOR: (1) `handlePanUp` is also bound to `pointercancel`, so a pointer cancellation during dragging can save the move; (2) at the start of a tile drag there's no `setPointerCapture`: dropping outside the viewport leaves `tileDrag` active until the next drop; (3) `editModeOn` stays on going to a past step and the mode reappears going back to the last step without a new long press; (4) `PARKING_Q = -1_000_000` in `eventstore.py` is an unnamed value that doesn't explain its reason; (5) a deleted or missing tile answers 404 `not_found` (as the Plan says for `POST /api/tiles/{id}/move`).
- To check by hand on the site (A5/A6/A8 of the Verification Plan): long press and dragging with mouse and touch, wiggle off with "reduce motion".
- **Closure (2026-12-11):** final sha ad6c4d0.

## T27 · Tile sources with search, Browse and pasted links   [done]
Type: vertical slice
Source: Decisions (D27, D28); "Board and UX", "Tile editor"; Plan, `GET /api/sources/search`, errors `validation_error` and `upstream_error`
Depends on: T16
Existing code touched: `forge-app/static/board/src/setup/TileEditor.tsx`, `forge-app/static/board/src/api/client.ts`, `backend/helmuth/api/`, `backend/helmuth/ingest/` (Jira, Confluence, Bitbucket)
Executor: claude
Goal: In a new tile's editor the user chooses the suggested sources without typing them by hand: they search as they type, browse with "Browse" or paste a link, for Confluence, Jira and Bitbucket.
Acceptance:
- T27-A1 — Given a new tile's editor, when the user types at least 2 characters in a group's field, then a menu appears with at most 10 results from the source (Confluence pages by title; the Jira project's epics, components or labels depending on the chosen kind; the repository's files and folders), and choosing one adds the reference to the group.
- T27-A2 — Given a group, when the user presses "Browse", then they see the list without typing (recently updated Confluence pages; all the epics, components or labels; the repository's folders from the root, with entry into subfolders) and can choose one.
- T27-A3 — Given a pasted link (Confluence page, Jira issue or epic, file or folder of the board's repository), when the user pastes it into the field, then the editor recognises it and adds the reference to the right group with the readable name; an unrecognised link shows a message and adds nothing.
- T27-A4 — Given a search request with an invalid kind, or a source answering with an error, when it reaches the backend, then it answers with a clear error (422 `validation_error` or 502 `upstream_error`) and the editor says search is not available, leaving manual entry.
- T27-A5 — Given a tile created with references chosen from search, when it is saved, then the references end up in the tile's `sources` in today's format.
Out of scope: editing the sources of an existing tile (D27); sources other than Confluence, Jira and Bitbucket.
Log:
- base: e4ef991
- characterization: no new tests; tile editor and creation are already fixed by T16's frozen tests (`TileCreateDelete.test.tsx`, `test_tiles.py`); manual entry of sources is covered by the T27-A4 and T27-A5 tests.
- frozen tests: b7a7c13 — backend/tests/integration/baseline/test_sources_search.py, forge-app/static/board/src/setup/TileSources.test.tsx
- executor: claude. Backend: `GET /api/sources/search` in `api/sources.py` and `services/sources.py` (Confluence with CQL on the v1 search API and the page title from the v2 API; epics with JQL on `/search/jql`; components and labels filtered by the backend; paths with `search_paths`, `list_paths` and `path_is_folder` added to `ingest/bitbucket.py` on the main branch's commit; links recognised only on the board's site, in the board's Jira project and in the board's repository); `request_json` has the `attempts` parameter and the search makes a single attempt, so a source error answers at once 502 `upstream_error`. Frontend: `searchSources` in `api/client.ts`; in `setup/TileEditor.tsx` search with a 300 ms wait from 2 characters, "Browse" for each group, link recognised when the field contains a URL, menu with "Back", "Use this folder" (saves `<folder>/**`) and "Close the list", messages "Search is not available right now…" and "This link was not recognised…".
- Local choices: the saved value is the title for Confluence pages, the key for epics, the name for components and labels, the path for files and folders; a Jira issue that isn't an epic, pasted as a link, goes into the epics group with the type in parentheses in the label (the group collects the Jira references used as hints); choosing a folder in the menu opens it instead of adding it.
- Verified: `npm test` 237 passed, `eslint`, `tsc`, build and `check:api` clean; `uv run pytest` 381 passed, `ruff check`, `ruff format` and `mypy` clean.
- review: correctness 2 IMPORTANT (Bitbucket paths from `path` and from pasted links without validation or encoding; a non-JSON Bitbucket response that gave 500) and 2 MINOR; compliance 1 IMPORTANT (Jira labels of the whole site, a single page, not declared) and 3 MINOR.
- fix in d033c65: `safe_path` in `ingest/bitbucket.py` rejects `.`, `..`, `?`, `#`, `\` and control characters and encodes every segment (422 `validation_error` for `path`, no item for a link), invalid JSON becomes `upstream_error`, test `tests/unit/test_bitbucket_safe_path.py`; Jira labels read page by page (up to 10 of 1000) and deviation D20 accepted by the user. Backend suite 391 passed. Fix verification: correctness OK, compliance OK.
- MINOR: (1) a Bitbucket link to a branch with `/` in its name is split wrongly (the first segment is taken as the ref); (2) a 401/403 from the repository becomes a generic `upstream_error`, without saying the token expired; (3) changing the Jira kind with the menu open keeps the previous kind's results; (4) when reading labels `startAt` counts only non-empty names; (5) T27-A1's text still says "the Jira project's labels" (D20 applies).
- To check by hand on the site: search, "Browse" and pasted links with real Confluence, Jira and Bitbucket (CQL, JQL and Bitbucket's `q` filter are tested only with the tests' fakes).
- **Closure (2026-12-11):** final sha d033c65.
- Fix after the deploy (2026-12-11, reported by the user on the site): Confluence search answered 502 because the CQL search API (`/wiki/rest/api/search`) requires the `search:confluence` permission, missing from the manifest; now it uses the v2 API's page list (`read:page:confluence`, already granted), sorted by modification and filtered by title in the backend (up to 4 pages of 250). Repository search answered 502 on the demo board, which has no real repository (the commits come from the scenario): now the demo uses a virtual repository with the scenario's file paths (`demo/repository.py`). The backend logs the cause of every search 502, without tokens. New tests: `tests/unit/test_demo_repository.py`.

## T28 · Contained spending: database and backend that stop when not needed   [done]
Type: vertical slice
Source: Decisions (D10, D18); Non-Functional Requirements (cost and latency, availability); Plan, file 16 (`fly.toml`), file 31 (`.env.example`), `jobs/worker.py`, `budget.py`; deviation D22
Depends on: T2, T19
Existing code touched: `backend/helmuth/jobs/worker.py`, `backend/helmuth/jobs/queue.py`, `backend/helmuth/main.py`, `backend/.env.example`, production Fly configuration (new, `backend/fly.prod.toml`)
Executor: claude
Goal: When nobody uses Helmuth, neither the backend nor the database consume paid resources, and model spending has lower caps: 0.50 USD a day per site and 2 USD a day in total. Users notice no difference, apart from a slightly slower first response after a pause.
Acceptance:
- T28-A1 — Given the backend on with no queued jobs and no requests, when 10 minutes pass, then the worker queries the database at most once every 5 minutes, so Neon can pause.
- T28-A2 — Given the worker waiting, when a user request creates a job (demo, baseline, "Refresh", tile), then the job starts within 2 seconds, without waiting for the periodic check.
- T28-A3 — Given a job left halfway because the backend stopped, when the backend restarts, then the job is resumed or closed with an error as today, without waiting for a new request.
- T28-A4 — Given the default configuration, when a site has spent 0.50 USD in the (UTC) day, or all sites together 2 USD, then the next job stops with `budget_exceeded`; after midnight UTC the same site restarts. `GET /health/budget` turns `warning` above 1 USD of global spend.
- T28-A5 — Given the production Fly configuration, when it is read, then the machine has 512 MB without swap, suspends when it receives no requests (`auto_stop_machines = "suspend"`, `min_machines_running = 0`) and wakes on the first request.
Out of scope: the production deploy and the test of resuming after suspension on the site (T21); moving to paid Neon or Fly plans; the messages on the page (T29).
Log:
- base: a5e23b8
- characterization: f7623d3 — backend/tests/integration/test_t28_characterization.py (recovery of stalled jobs, reuse of the active job, caps read from configuration, yesterday's spend).
- frozen tests: 5892d53 — backend/tests/integration/test_t28_spending.py, backend/tests/unit/test_t28_config.py. First run: 15 red (polling every second, caps 3/50, `/health/budget` 404, `fly.prod.toml` missing), 4 green guards (A3 ×2, site under the cap, restart after midnight).
- executor: claude; feat 9f0042f. Choices: `queue.enqueue` notifies the worker (callback registered by `Worker.start`, `call_soon_threadsafe`); the worker also wakes up when a job ends or when `recover_orphans` requeues a job (needed by the T7-A4 test that simulates a restart with the worker already on), and otherwise checks the database every 300 s (`FALLBACK_POLL_SECONDS`); `GET /health/budget` without authentication answers `ok`/`warning` (warning from half the global cap up) without amounts; new `backend/fly.prod.toml` (`helmuth-prod`). Design doc updated for D22 (D10, D18, files 16 and 31, worker, DI8, DI19, DI20). Local `.env` brought to 0.5/2; `helmuth-dev` Fly secrets updated by the user.
- Suite green: backend 462, frontend 248.
- review: correctness OK (1 MINOR: `/health/budget` turns `warning` already at exactly half the cap, `>=`, as the design says); compliance NEEDS FIXING (1 IMPORTANT: the design doc reported D22 only partly, and an uptime check every 5 minutes would have kept Fly and Neon always on).
- fix: user's decision (D25): an uptime check every 120 minutes on `/health/budget`; design doc updated (availability NFR, D26, Neon on the free plan, phase 11, DI25). Documentation only, code unchanged.
- verification: correctness OK; compliance OK (finding resolved).
- MINOR findings (not fixed): `/health/budget` in `warning` already at exactly half the cap (`>=`, as the design); the `GET /health` row in the endpoints table (design, ~line 833) still says "used … by the external uptime service": in T21 no check on `/health` should be added (D25).
- closed: final sha 6ae6cb6. A1–A5 satisfied.

## T29 · Cost transparency: who pays and how the limits work   [done]
Type: vertical slice
Source: Decisions (D18); deviation D22; "Board and UX"; Plan, `GET /api/board`
Depends on: T28, T22
Existing code touched: `backend/helmuth/api/board.py`, `backend/helmuth/models/budget.py`, `forge-app/static/board/src/api/`, `forge-app/static/board/src/pending/PendingBanner.tsx`, `forge-app/static/board/src/setup/SetupWizard.tsx`, `forge-app/static/board/src/review/BaselineReview.tsx`
Executor: claude
Goal: Whoever uses Helmuth knows, before and during use, that the service is free because the author pays for models and infrastructure, what spending limits there are, when they restart and roughly how much loading a board costs. When a limit is reached, the message says which one and when it will be possible to resume.
Acceptance:
- T29-A1 — Given a user in the initial wizard or on the board, when they open the costs item (in English, like the rest of the interface), then they read that Helmuth is free and that models and servers are paid by the author, that every site has a limit of 0.50 USD a day and all sites together 2 USD a day, that the limits restart at midnight UTC, and that fully loading a board costs about 0.11 USD.
- T29-A2 — Given a site that has already used the models today, when the user opens the costs item, then they see their own site's spend today against its limit (e.g. "0.12 of 0.50 USD used today"); they don't see the other sites' spend.
- T29-A3 — Given a limit reached, when the board, the wizard or the baseline review show the message, then the message says whether the site's limit or that of all sites ran out, at what time it restarts (midnight UTC, with the user's local time) and that work already done is not lost.
- T29-A4 — Given limit values changed in the backend configuration, when the user opens the costs item, then they see the new values without a new deploy of the Forge app.
Out of scope: user-paid limits or own key (BYOK); global spend amounts; spend history.
Log:
- base: 1865fd8
- characterization: 336391e — backend/tests/integration/test_t29_characterization.py, forge-app/static/board/src/pending/T29Characterization.test.tsx.
- frozen tests: a5062f2 — backend/tests/integration/test_t29_cost_transparency.py, forge-app/static/board/src/pending/T29Transparency.test.tsx. First run: backend 10 red (`budget` missing from the board response), frontend 10 red (costs item missing; the cap message doesn't say which limit, when it restarts and that work is kept).
- D26 accepted by the user (the test's time zone set through `globalThis`).
- executor: claude; feat 0673124. Choices: `GET /api/board` always carries `budget` (`tenant_limit_usd`, `global_limit_usd`, `tenant_spent_usd` of the site only, `exhausted`: `tenant`/`global`/null, `resets_at` = next midnight UTC), even without a board, so the wizard uses it; no global spend amount. Frontend: `costs/Costs.tsx` with the "Costs and limits" button (in the wizard and in the board banner) and `budgetLimitMessage` used by banner, wizard (stopped demo) and baseline review; the 0.11 USD per board cost is fixed in the text. The old "Daily model spending limit reached." message is replaced.
- Suite green: backend 478, frontend 264; app build ok.
- review: correctness OK (1 MINOR: `check()` duplicated `status()`'s spend computation); compliance NEEDS FIXING (2 IMPORTANT: design doc not updated with `budget` and the costs item; with the cap already reached, the requests rejected with 429 by "Load the demo", "Retry extraction" and "Refresh" showed only the generic message).
- fix 25d8f8e: `BudgetExceeded` carries the exhausted limit and the 429 exposes it in `detail.limit`; `budgetErrorMessage` uses the full message in the wizard, in the baseline review and in the banner; `check()` uses `status()` (also resolves the correctness MINOR); removed the now useless `budget_exceeded` entry from `JOB_ERRORS`; design doc updated (`budget` in `GET /api/board`, `detail.limit` of the 429, "Costs and limits" in "Board and UX"). New tests: `backend/tests/integration/test_t29_budget_error.py`, `forge-app/static/board/src/costs/BudgetError.test.tsx`. Suite green: backend 480, frontend 266.
- verification: correctness OK; compliance OK (findings resolved).
- MINOR findings (not fixed): if loading the draft in the baseline review received a 429, the message wouldn't show the local time (the budget passed is null; rare case, reading the draft doesn't spend); the 429 of the banner and of the baseline review has no test of its own (same helper as the wizard, which is tested).
- closed: final sha 25d8f8e. A1–A4 satisfied.

---

## Coverage
| Doc section | Requirement | Tickets |
|---|---|---|
| Goals, G1 | Installable app, demo loaded within 15 minutes without credentials | T6, T21 |
| Goals, G2 | Baseline with verified quote, review, recall ≥ 0.8 and precision ≥ 0.7 | T2, T3, T11 |
| Goals, G3 | Drift on the three sources, recall ≥ 0.7, at most 3 false drifts | T7, T9, T10, T11 |
| Goals, G4 | Provisional transitions with confirmation or correction and labelled examples | T7, T8 |
| Goals, G5 | Board on a single screen, timeline, pawn panel | T4, T14 |
| Goals, G6 | Three realignment actions with preview and confirmation | T12, T13 |
| Goals, G7 | Rovo agent with `check_against_spec`; issue panel | T15, T18 |
| Goals, G8 | Teamwork Graph on the development site | T20 |
| Goals, G9 | Demo video | — (manual activity, Open questions) |
| D28 | Tile sources with search, Browse and pasted links | T27 |
| Non-Goals | One board per site, one repository; tiles not editable; no code reading; no write without preview | T1, T9, T12, T13, T16 |
| Decisions, D1 | Replay only, the only trigger is uninstallation | T7, T19 |
| Decisions, D2, D10 | FastAPI backend in an always-on container, Postgres with pgvector | T0, T1, T21 |
| Decisions, D3 | OpenAI-compatible client configurable per tier | T2 |
| Decisions, D4, D5 | Deferred by D16 | — (deferred) |
| Decisions, D6 | Board in a project page; repository with an encrypted read-only token | T1, T9 |
| Decisions, D7 | Read-only Rovo and MCP; confirmations and realignments only from the board | T15, T17, T12 |
| Decisions, D8 | Notifications only on the board and via `list_pending_transitions` | T7, T15 |
| Decisions, D9 | Timeline step = fact; per-day bars | T14 |
| Decisions, D11 | Scope cut order on 16 December | T16, T17, T18 (ordered last) |
| Decisions, D12 | `realignment_stale` without automatic undo | T12 |
| Decisions, D13 | Issue panel with cache | T18 |
| Decisions, D14 | Teamwork Graph with fallback on identifiers | T0, T9, T20 |
| Decisions, D15 | Repository token check | T0, T9 |
| Decisions, D16 | Judge only, top-K retrieval | T7 |
| Decisions, D17 | Demo project loaded by the app, simulated dates | T5, T6 |
| Decisions, D10 | Production container that suspends when not needed (D22) | T28, T21 |
| Decisions, D18 | Spending cap per site (0.50 USD) and global (2 USD), email at half the cap, transparency toward the user (D22) | T2, T28, T29, T21 |
| Decisions, D19 | Domain rules (superseded, ruins, Accept, deleted tiles) | T4, T12, T16 |
| Decisions, D20 | Time zero; earlier events discarded | T3, T7 |
| Decisions, D21 | Human spec edits excluded; "update the spec" updates the text | T9, T13 |
| Decisions, D22 | Tuning part and test part | T5, T11 |
| Decisions, D23 | Reads with the system token, writes with the user's token, MCP tokens only for administrators | T12, T13, T17 |
| Decisions, D24 | New decision only from a final change and confirmed by the judge | T10 |
| Decisions, D25 | Confluence module, check, fallback without "update the spec" | T0, T6, T13 |
| Decisions, D26 | Frozen deploys, restart, external check, backups | T21 |
| Decisions, D27 | Composable board: borderless plane, tile growth, new panel, editor, tile moves | T24, T25, T16, T26 |
| CUJ 1 | Create the board and set the baseline | T1, T2, T3, T20 |
| CUJ 2 | Refresh the board | T7, T9 |
| CUJ 3 | Confirm or correct | T8 |
| CUJ 4 | Realign | T12, T13 |
| CUJ 5 | Timeline | T14 |
| CUJ 6 | Rovo | T15 |
| CUJ 7 | Judge's installation | T6, T21 |
| CUJ 8 | Create, delete or move a tile, or move a pawn | T4, T16, T26 |
| CUJ 9 | Contradiction in the issue | T18 |
| Non-Functional Requirements, security and privacy | FIT, tenant filter, encrypted and hashed tokens, normalized texts, prompt injection, uninstallation, personal data | T0, T1, T2, T9, T17, T19 |
| Non-Functional Requirements, cost and latency | Replay under 10 minutes and 2 USD, measured; database and backend stopped when not needed | T11, T28 |
| Non-Functional Requirements, availability and release | External uptime, development and production environments, migrations | T0, T21 |
| Domain reference, Relation classification | Resulting labels, commitment rule, aggregation | T7, T9 |
| Domain reference, Board and UX | Biomes, pawn sets, palette, pawn states | T4 |
| Plan, "Backend API" (errors) | Single error shape and codes | T1 (shape), every ticket for its codes |

## Open questions
- **"Fix the link" for first contact (D27)** — deferred by the user on 2026-12-11: no ticket for now.
- **Video (G9)** — resolved: no ticket, the video stays a manual activity after T21.
- **Name (Q11)** — resolved: checked in T0 with `forge register`; if the name is taken, T0 goes to `awaiting-human` to choose a new name.
- **Teamwork Graph paging (future step, decided by the user on 2026-12-18)** — the persisted queries (`issue_pages`, `issue_people`, `repo_pull_requests` in `ingest/twg.py`) ask for a single page of 25 rows, the maximum allowed, without following `pageInfo.endCursor`; the curated per-issue queries likewise. For Ledgerly it's enough (4 pages, 12 PRs), on large projects edges are lost (already today the issue → person edges stop at 25). To do after T21: a loop with `after` while `hasNextPage`, with a cap on pages. To be cited among the limits in T21's README.

## Deviations
### D1 · T0 · Development environment on Fly that shuts down when not needed   [accepted]
The design says: an always-on container with `min_machines_running = 1` (D10, file 16), without distinguishing development and production.
Reality: Fly's Free plan includes 5 USD a month; two always-on machines exceed it and, beyond the threshold, the whole month is paid. The freshly started backend takes about 134 MB.
Proposal: `helmuth-dev` with 256 MB, `auto_stop_machines = "stop"`, `min_machines_running = 0` and 256 MB of swap; `helmuth-prod` with 512 MB always on, created in T21. Limit: in development a long job may be interrupted if the machine stops.
Impact: file 16 (`fly.toml`, one file per environment), T21. User's decision of 2026-12-09: accepted. Design doc updated (D10, file 16).

### D2 · T0 · Uninstallation with `preUninstall` instead of the trigger   [accepted]
The design says: trigger on the app's uninstall event to `/forge/uninstalled`; if the event doesn't exist, the module is removed and the cleanup of inactive sites applies (file 3, file 35d, DI44).
Reality: the uninstall event doesn't exist (Forge documentation, FRGE-1246). There is the `preUninstall` module, which with an `endpoint` calls the remote before uninstallation, with a valid FIT and `app.installation.id`; tested on the development site. It doesn't block uninstallation: if the backend is down at that moment, the data remains.
Proposal: keep `preUninstall` (already in the manifest) as the main way to delete the site's data in T19, with `PURGE_INACTIVE_ENABLED=false`; assess in T19 whether to switch on the cleanup of inactive sites anyway as a safety net.
Impact: file 3, file 35 (`lifecycle.py`), file 35d, DI44, T19. T0 doesn't depend on it.
User's decision of 2026-12-09: accepted; `preUninstall` and `PURGE_INACTIVE_ENABLED=false`; in T19 we assess whether to also switch on the cleanup as a safety net. Design doc updated (D1, components, files 3, 35c, 35d, NFR, DI44).

### D4 · T0 · Two day 1 checks deferred to the tickets that use them   [accepted]
The design says: in phase 1 the shape of the Rovo action payload and the reading of PR comments with the repository token are also checked (phase 1, file 3, D15).
Reality: the Rovo payload requires the `rovo:action` modules and a question to the agent; the test PR has no published comments. The endpoints answer (`invokeRemote`'s full path works; `/pullrequests/{id}/comments` answers 200).
Proposal: check the Rovo payload at the start of T15 and the content of PR comments at the start of T9.
Impact: T9, T15. User's decision of 2026-12-09: accepted.

### D3 · T0 · Timeout of synchronous requests under 20 seconds   [accepted]
The design says: in synchronous requests model calls have an overall deadline of 20 seconds, below the Forge Remote timeout, estimated around 25 (DI43, "Backend API").
Reality: from the Helmuth page a backend response after 10 seconds arrives; one after 20 seconds doesn't (the backend answers 200, the page hangs and then fails). The actual limit is between 10 and 20 seconds, or the response beyond a certain duration is lost.
Proposal: overall deadline of 12 seconds for synchronous model calls (a single retry within that limit) and a page-side timeout, so the UI always receives an error in the expected shape; remeasure the exact limit when writing the first synchronous endpoint.
Impact: DI43, "Backend API" (paragraph on synchronous requests), T13 (`update_spec` preview), T15 (Rovo), T17 (MCP), T18 (issue panel). T0 doesn't depend on it.
Master's decision of 2026-12-10, with the user's authorization to choose the recommended option overnight: proposal accepted (12 seconds overall, a single retry, error in the expected shape beyond the limit). Design doc updated (paragraph on synchronous requests and DI43). The exact limit is remeasured on the site when the first synchronous endpoint exists.

### D5 · T1 · Two T1 frozen tests are wrong   [accepted]
The design says: the acceptance tests check behaviour; `GET /api/board?projectKey=` carries the project key in the query string ("Backend API"), and that's how the backend tests call it.
Reality: (1) the `pg` fixture of `backend/tests/integration/conftest.py` empties the database with `handle.rows("TRUNCATE …")`, which tries to read rows from a command that returns none: all 10 integration tests stop with `ResourceClosedError` before starting, whatever the code. (2) In `SetupWizard.test.tsx` the `calls()` function compares the exact path `/api/board`, while the page calls `/api/board?projectKey=HELM`; `invokeRemote` has no field for the query, so the only way to make the test pass would be moving the key into a header, against the design and the backend tests.
Proposal: two one-line fixes in the tests, without changing what they check: (1) run the `TRUNCATE` with `engine.begin()` and `execute`, without reading rows; (2) in `calls()` compare the path without the query string (`c.path.split('?')[0] === path`). Tried: with both all tests pass.
Impact: only T1 (test files frozen at commit 4e99f34).
User's decision of 2026-12-09: accepted, fix the two tests as proposed.

### D6 · T4 · A frozen layout test contradicts itself   [accepted]
The design says: the tile's grid has 5 slots and goes to 10, 15… (file 22); T4-A4: "more than 5 pawns → 10 slots".
Reality: in `backend/tests/unit/test_layout_slots.py` (frozen at 529fe32) `slot_capacity([0..4]) == 5` but `slot_capacity(list(range(10))) == 15`: with 5 pawns the grid stays at 5, with 10 pawns it should go to 15. No rule satisfies both; the other tests (including `HexBoard.test.tsx`) follow the rule "5 up to 5 pawns, 10 up to 10, then 15".
Proposal: fix that line to `slot_capacity(list(range(11))) == 15` (11 pawns → 15 slots) and add `slot_capacity(list(range(10))) == 10`.
Impact: only T4.
User's decision of 2026-12-09: accepted, fix the test as proposed.

### D7 · T4 · Unused import in three frozen tests   [accepted]
The design says: lint and build (`npm run lint`, `npm run build` with `noUnusedLocals`) must pass.
Reality: `HexBoard.test.tsx`, `Pawn.test.tsx` and `PawnPanel.test.tsx` (frozen at 529fe32) import `bridgeMock` without using it: lint and build fail whatever the code. Reported by Antigravity (attempt 2, outcome DEVIATION), verified by the master.
Proposal: remove `bridgeMock` from the import on line 3 of the three files.
Impact: only T4.
User's decision of 2026-12-09: accepted; keep Antigravity's code and send it back once to fix the lint error in `PawnPanel.tsx`.

### D8 · T5 · Style of the scenario's frozen test   [accepted]
The design says: the backend's `ruff check` must pass (Verification Plan).
Reality: `backend/tests/unit/test_scenario.py` (frozen at c140dda) uses `dt.timezone.utc`, which ruff flags (UP017).
Proposal: replace with `dt.UTC`; behaviour doesn't change.
Impact: only T5.
User's decision of 2026-12-09: accepted.

### D9 · T6 · Format of `helmuth.demo_version_dates`   [accepted]
The design says: the property is a "version number → date map" (file 26, Confluence).
Reality: T6's frozen test (`test_load_demo.py`) and the code write it as a list of dates in version order; the information is the same.
Proposal: keep the list and update the design doc.
Impact: T9 (download of Confluence versions in the replay).
User's decision of 2026-12-09: accepted; design doc updated (file 26).

### D10 · T8 · Two errors in the transitions' frozen test   [accepted]
The design says: in a correction a null `tile_id` means "Other" (`transition_reviewed` row); confirming `superseded` gives the pawn `new_statement` (D19).
Reality: in `backend/tests/integration/replay/test_transitions.py` (frozen at ef070dc) (1) the `_correct` helper sends by default `tile_id: None` to a pawn that sits in "Data model", so every correction moves the pawn to "Other", but `test_T8_A2_correction_saves_labelled_example_of_kind_relation` expects no `tile` example; (2) `test_T8_A3_after_rereading_transition_confirm_succeeds` after confirming the replacement looks for the pawn with `stack.postgres()`, which filters on the old text.
Proposal: (1) in `_correct` use the pawn's current tile as default (`stack.postgres()["tile_id"]`), as the UI does when it prefills the form; (2) in that test read the decision from `stack.board()["decisions"]` and also check that the text became "MongoDB is the primary database".
Impact: only T8.
User's decision of 2026-12-09: accepted, fix the test as proposed.

### D11 · T8 · Extra fields in the `transition_reviewed` fact   [accepted]
The design says: `transition_reviewed` carries `transition_id`, `outcome` and the `corrected_*` fields ("Event store: fact types" table).
Reality: to keep the projection pure the fact also carries `decision_id`, `confirmed_state` and `new_statement` (state and text made final on confirmation, copied from the transition's last fact) and `dismissed_at` (`emerged` decision removed from the board). The master had allowed it in Antigravity's task without recording it; flagged by the compliance reviewer.
Proposal: keep the fields and update the design doc's row.
Impact: T10 (`dismissed_at`), T12, T13. Master's decision of 2026-12-09, in T8's fix round (documentation choice, no behaviour change): design doc updated.

### D12 · T9 · `pr_commit` edge between a PR and its merge commit   [accepted]
The design says: the `link_map` relations are `issue_pr`, `issue_commit`, `issue_page`, `repo_pr` and `person_*` (file 17), and grouping uses `issue_pr`, `issue_commit`, `issue_page` (file 29).
Reality: a merge or squash commit that doesn't cite the issue key stayed out of the PR's change, with its dependency summaries (IMPORTANT finding of T9's review).
Proposal: relation `pr_commit` (from `bitbucket:pr:<id>` to `bitbucket:commit:<hash>`, `source: payload`) from the PR's `merge_commit` field, used by grouping.
Impact: files 17 and 29 of the design, T10 (first contact).
Master's decision of 2026-12-10, with the user's authorization to choose the recommended option overnight: accepted; design doc updated (commit 13674fb, files 17 and 29).



### D13 · T10 · T10's fake judge neutral for the Redis decision   [accepted]
The design says: a new decision is evaluated only if all candidates are `unrelated` and the best cosine is below threshold (file 31, condition 1, and file 22 "Precedence"): candidates are always classified.
Reality: in `backend/tests/integration/newdecisions/conftest.py` (frozen at bb49b9d) the fake judge inherits from T7's the rule ""Won't Do" in the text → `entail` for every candidate". Always classifying the candidates, the Redis issue closed Won't Do comes out `entail` on PostgreSQL (cosine 0), precedence blocks the `confirm_new_decision` question and `test_T10_A2_issue_closed_wont_do_creates_no_new_decisions` fails. Reported by Antigravity, verified by the master.
Proposal: in T10's conftest only, when the extracted decision is "Use Redis as cache", the fake judge answers `neutral` for the candidates (a real judge doesn't tie a Redis cache to PostgreSQL). T7's conftest stays as it is.
Impact: only T10. Master's decision of 2026-12-10, with the user's authorization: accepted; test fix in the next commit.

### D14 · T15 · The FIT of the Rovo tests doesn't carry the site address   [accepted]
The design says: `board_url` is `<site_url>/jira/software/projects/<key>/apps/<app_id>/<environment_id>?decision=<id>`, with the site taken from the FIT (`context.siteUrl`, present in the FIT verified on day 1) and saved in `tenants` ("Link to the board", "Authentication and tenant").
Reality: T15's frozen tests (13bff37) use the default test FIT, which has only `context.cloudId`, without `siteUrl`. Without the site the link can't be built: three tests (`check_against_spec_quotes_decision_section_and_link`, `get_drift_summary_lists_drift_per_tile_and_changes`, `list_pending_transitions_lists_transition_with_link`) find a null `board_url`. The app has no other source for the site (the fake Jira doesn't answer `serverInfo`).
Proposal: in `backend/tests/integration/rovo/conftest.py` only, add a `headers_a` fixture with the FIT that also carries `context.siteUrl` (`https://site.example.net`), like the real FIT. No change to what the tests check. Logic tried: with the site in the FIT the link has the design's shape.
Impact: only T15 (frozen tests). To verify on the site that the Rovo actions' FIT also carries `siteUrl` (part of D4); if it doesn't, the one saved in `tenants` from the board's first opening applies.
User's decision of 2026-12-10: accepted, option (a). Test fixed in 5ba348f; T15's 23 tests pass.

### D15 · T15 · The Forge module for actions is called `action`, not `rovo:action`   [accepted]
The design says: four `rovo:action` modules in the manifest (file 3, DI6); T15's frozen tests read them from `modules["rovo:action"]`.
Reality: `forge lint` rejects `rovo:action` ("invalid value 'rovo:action' in modules") and doesn't recognise the agent's actions. The Forge documentation (Rovo action module) uses the `action` key. With `action` and the same content `forge lint` finds no problems.
Proposal: manifest with `action:`; in T15's frozen tests (`test_rovo_mcp.py`, function `_rovo_actions`) read `modules["action"]` instead of `modules["rovo:action"]`; update the design (file 3, DI6) with the right name. What the tests check doesn't change.
Impact: T15 (4 manifest tests), design file 3.
User's decision of 2026-12-10: accepted, use the keyword of the Forge documentation (`action`). Test fixed in efe2804; design updated (diagram, bonus, "The pieces", file 3, phase 8).

### D16 · T15 · Demo dates relative to the day of loading   [accepted]
The design says: the demo scenario has fixed simulated dates (D17, DI15), between 2 January and 28 February 2026; CUJ 6's question is "what changed since October?".
Reality: on the demo site, on 2026-12-10, Rovo understands "October" as October 2026 and answers 0 changes: with fixed dates the question never works, and for the judges the demo would look a year old.
Proposal: on loading all the scenario's dates shift by the same whole number of days, so the last one falls 3 days before the loading day (`shifted_to` in `helmuth/demo/scenario.py`, used by `load_demo`). Order, distances and time of day stay the same; `scenario.yaml` and the evaluation (`eval/`) keep the fixed dates. In T6's frozen tests only the `scenario` fixture of `tests/integration/demo/conftest.py` changes, which returns the scenario shifted to the test's day; what the tests check doesn't change.
Impact: T6 (fixture), T9 (`test_T9_A4_transition_takes_simulated_date_of_bitbucket_events`: the 7–8 January 2026 window shifts by the same days as the scenario), design (D17, file 27), README for the judges (relative question, e.g. "what changed in the last two months?").
User's decision of 2026-12-10: accepted, option (a). Implemented with the board link in the drift summary (Rovo invented one): new tests `tests/unit/test_scenario_shift.py`, `tests/integration/rovo/test_rovo_board_link.py`. Backend suite: 296 green plus the fixed T9 test (sources 31 green).

### D17 · T15 · Tile assignment low threshold too high   [accepted]
The design says: `TILE_ASSIGN_LOW=0.35`: below that cosine the decision goes to "Other" without asking the judge (file 30); the initial value is tuned with `eval/tune.py` (grid from 0.2).
Reality: on the demo site 26 decisions out of 37 were in "Other". With `text-embedding-3-small` the best cosines between decision and tile are between 0.15 and 0.52 (median 0.27). Asked by hand, the judge put all the 22 decisions tried among those in "Other" into a sensible tile (e.g. "Python 3.12 and FastAPI" in Technology). `tune.py` has never been run with the real models (T11).
Proposal: `TILE_ASSIGN_LOW=0.1` in `config.py`, `.env.example`, `.env` and in the Fly secrets; `tune.py` grid extended to 0.1 and 0.15. Cost: about one more judge call per decision.
Impact: file 30, `.env.example` (file 18), file 41 (grid), T11 (tuning still to run by hand). The existing board isn't reassigned: the effect shows when reloading the demo.
User's decision of 2026-12-10: accepted.

### D18 · T22 · The spec title doesn't reach the board   [accepted]
The design says: the `GET /api/board` response carries `board` with `id`, `status`, `is_demo`, `jira_project_key`, `repository`, `time_zero`, `last_refresh_at`, `budget_exceeded` (Plan, "Backend API"); T22-A1 wants the spec title in the header.
Reality: the title isn't in the response. The real baseline saves it in `spec_documents.title`, demo loading doesn't.
Proposal: `board.spec_title` (title of the spec's first Confluence document, null if missing) in the response; `load_demo` saves the scenario page's title in `spec_documents.title`.
Impact: Plan, "Backend API" (`GET /api/board`), backend files `api/board.py`, `services/board_read.py`, `jobs/load_demo.py`, `openapi.json`, `schema.ts`; T22.
User's decision of 2026-12-11: accepted (before T22's tests).

### D19 · T16 · Deleted tiles leave the board response   [accepted]
The design says: `GET /api/board` returns `tiles[]` "with `q`, `r` and `deleted_at`" (Plan, "Backend API"), i.e. deleted tiles too.
Reality: T16's frozen tests (2338a75, `test_tiles.py`) expect that after `DELETE /api/tiles/{id}` the tile is no longer in the response's `tiles`. The frontend already hides tiles with `deleted_at`, and the timeline shows past ones from the steps' `changed_tiles`.
Proposal: `GET /api/board` returns only live tiles; deleted tiles stay in the timeline steps. Side effect: in the pawn panel, the name of a ruin's origin tile no longer appears if that tile was deleted.
Impact: Plan, "Backend API" (`GET /api/board`); `services/board_read.py`; T16.
User's decision of 2026-12-11: accepted (during T16's implementation). Design doc updated at T16's closure (`GET /api/board` row).

### D20 · T27 · Jira labels are those of the whole site   [accepted]
The design says: search and "Browse" for labels show the "project's labels" (D28; Plan, `GET /api/sources/search`).
Reality: Jira has no per-project label list; `GET /rest/api/3/label` returns the labels of the whole site, and that's what T27's frozen test (b7a7c13) simulates.
Proposal: use the site's labels, read in pages of 1000 up to 10,000.
Impact: Plan, `GET /api/sources/search` row; `services/sources.py`; T27.
User's decision of 2026-12-11: accepted (in T27's fix round). Design doc updated.

### D21 · T19 · A T19 frozen test checks data the second site doesn't have   [accepted]
The design says: uninstallation deletes only the data of the site being uninstalled (Non-Functional Requirements, privacy; file 35, `lifecycle.py`).
Reality: `test_t19_a1_uninstall_does_not_touch_another_sites_data` (524b24c) before calling the backend checks that the second site has rows in `boards`, `tiles`, `events`, `raw_events` and `decisions`. The fixture creates the second site only with the wizard, without "Refresh", so `raw_events` and `decisions` are empty and the test fails on this initial check, even without T19's code. The other 29 tests pass.
Proposal: in the initial check, remove `raw_events` and `decisions` from the list (`boards`, `tiles`, `events` remain). The test's real check, i.e. that the second site's data stays identical after uninstallation, doesn't change.
Impact: only the frozen test `backend/tests/integration/privacy/test_uninstall.py`; T19.
User's decision of 2026-12-12: accepted (first only `raw_events`, then also `decisions`, after seeing that table is empty too). The design doc doesn't change.

### D22 · Free for users, contained spending for the author   [accepted]
The design says: an always-on production container (`min_machines_running = 1`, D10); spending caps of 3 USD a day per site and 50 USD in total (D18); the worker looks for jobs in the database every second (file 25, `POLL_SECONDS = 1.0`).
Reality: with the worker querying the database every second, Neon never pauses: 0.25 CU for 730 hours make about 182 CU-hours a month, against the Free plan's 100 (per project, shared with the development branch). The production database would stop after about 17 days, or cost about 19 USD a month on the Launch plan. Measured model spend: about 0.11 USD per full load of a demo board (`spend` table, 2026-12-10). An always-on 512 MB Fly machine costs about 3.7 USD a month.
Proposal: (1) the worker wakes up when the API creates a job and checks the database only every 5 minutes as a fallback; (2) Fly production with 512 MB without swap, `auto_stop_machines = "suspend"` and `min_machines_running = 0`; (3) caps at 0.50 USD a day per site and 2 USD a day in total, email at half the cap (1 USD); (4) the page explains that the service is free and paid by the author, the two limits, the reset at midnight UTC and the estimated cost of a board.
Impact: D10, D18, files 16, 25 and 31, Non-Functional Requirements (costs, availability), `GET /api/board`; T28, T29, T21. The residual risk is that abuse exhausts the global cap and stops the models for everyone until midnight UTC.
User's decision of 2026-12-12: accepted, with caps of 2 USD a day in total and 0.50 USD a day per site, and transparency toward the user. The design doc (D10, D18) is updated in T28. Update of 2026-12-19: global cap raised to 5 USD in production for the judging period.

### D23 · T13 · T13 tests' fake judge doesn't recognise two identical decisions   [accepted]
The design says: at the baseline, two decisions with the same text in different documents become a single pawn, with the quotes joined (dedupe, files 9 and 30); "Update the spec" is available only for a decision that comes from a Confluence page (DI12).
Reality: in T13's frozen tests (3b48f5c) the board has the Confluence page and, automatically, also the fake repository's README, and both contain the sentence about PostgreSQL. The fake judge `RewriteJudge` (`backend/tests/integration/realign/conftest.py`) answers "not the same decision" even to two identical sentences, because it fills every yes/no field with "no". So two identical pawns are born, one from the README and one from Confluence, and at random the README one gets replaced: in that case "Update the spec" rightly answers "not available" and 6 tests out of 14 fail. When it's the Confluence pawn's turn, all tests pass.
Proposal: one line in the fake judge: to the question "are they the same decision?" answer yes, as a real judge would with two identical sentences. What the tests check doesn't change.
Impact: only the frozen file `backend/tests/integration/realign/conftest.py`; T13.
User's decision of 2026-12-12: accepted, option (a). With the fix 13 T13 tests out of 14 pass reliably; A5 remains (D24).

### D24 · T13 · Test A5 uses an issue from which the fake extracts no decision   [accepted]
The design says: replay extracts the decisions from the change's text and compares them with the board's (files 29–31); T13-A5 wants that, after a second change, "Update the spec" finds the paragraph written the previous time.
Reality: test A5 (3b48f5c) creates the issue "Adopt CockroachDB", but the fake model extracts decisions only from texts containing "PostgreSQL as the primary database" or "MongoDB". No decision comes out of the issue, no transition is born and the test stops before reaching "Update the spec". Trying it, a real code defect also emerged, already fixed: after "Accept" or "Update the spec", if the decision changed again, it stayed marked as accepted and didn't go back into drift.
Proposal: in test A5 add a line that teaches the fake the decision "CockroachDB is the primary database" (`page_stack.models.extractions.append(...)`), with the related import. Tried on a copy of the test: it passes. What the test checks doesn't change.
Impact: only the frozen file `backend/tests/integration/realign/test_update_spec.py`; T13.
User's decision of 2026-12-12: accepted, option (a). With the line added the 30 tests of `tests/integration/realign` pass.

### D25 · T28 · Uptime check every 120 minutes instead of every 5   [accepted]
The design says: an external uptime service checks `GET /health` and `GET /health/budget` every 5 minutes and emails the author (Non-Functional Requirements, availability; D26; phase 11; DI25); production Neon on the Launch plan.
Reality: every check wakes the Fly machine and, with `/health/budget`, the database too. Every 5 minutes neither Fly nor Neon would ever suspend, against D22 and T28 (flagged by T28's compliance reviewer).
Proposal: a single keyword check on `GET /health/budget` every 120 minutes, which covers both the backend being down and spend above half the cap; production Neon on the free plan with autosuspend. Limit: the alert can arrive up to two hours later.
Impact: design (availability NFR, D26, Neon in file 16, phase 11, DI25); T21 (UptimeRobot configuration).
User's decision of 2026-12-12: accepted, one check every 120 minutes to stay safely within the free plan. Design doc updated in T28's fix round.

### D26 · T29 · T29's frozen test doesn't compile with TypeScript   [accepted]
The design says: `npm run build` (which runs `tsc --noEmit` on the tests too) must pass (Verification Plan).
Reality: `forge-app/static/board/src/pending/T29Transparency.test.tsx` (frozen at a5062f2) sets the time zone with `process.env.TZ`; the frontend's types don't include Node (`@types/node` isn't installed), so the build fails with TS2591, even though all tests pass.
Proposal: at the same point of the test assign `TZ` through `globalThis`, without new dependencies. What the test checks doesn't change.
Impact: only T29's frozen test.
User's decision of 2026-12-12: accepted, fix the test's line.

### D27 · T20, T21 · T21 without T17 and T18, T20 before T21   [accepted]
The design says: the Verification Plan's full test covers CUJ 1–9 and the MCP call; T21 depends on the tickets that make it possible.
Reality: T17 (MCP server) and T18 (issue panel) are excluded from the implementation by the user's choice; T20 (full wizard and Teamwork Graph) was excluded but is needed for the real repository path.
Proposal: remove the MCP call and CUJ 9 from T21-A3; put T20 back among the tickets to implement and add it to T21's dependencies.
Impact: T20 (back to implement), T21 (dependencies and A3). T17 and T18 stay excluded.
User's decision of 2026-12-12: accepted. Order: T20, then T21.
