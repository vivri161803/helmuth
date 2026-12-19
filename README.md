<p align="center">
  <img src="forge-app/assets/helmuth-icon.png" alt="Helmuth icon" width="128" height="128">
</p>

<h1 align="center">Helmuth</h1>

<p align="center"><strong>No spec survives first contact with the code.</strong><br>
Helmuth turns your specification into a board of decisions and shows, pawn by pawn, where the work in Jira, Confluence and Bitbucket has drifted from it.</p>

<p align="center">
  <a href="https://developer.atlassian.com/console/install/5c0757b0-719c-4ec6-a5cb-ce59e4f7b53b?signature=AYABeDG1mOrhNmY2Uxo%2Fm0PauLwAAAADAAdhd3Mta21zAEthcm46YXdzOmttczp1cy13ZXN0LTI6NzA5NTg3ODM1MjQzOmtleS83MDVlZDY3MC1mNTdjLTQxYjUtOWY5Yi1lM2YyZGNjMTQ2ZTcAuAECAQB4CxqLTo9l4lqXuFjNim1xJM%2Bp%2F3TVP9xHS2BrU5DRRucBZbclyig8AqczoPEuNkgJpwAAAH4wfAYJKoZIhvcNAQcGoG8wbQIBADBoBgkqhkiG9w0BBwEwHgYJYIZIAWUDBAEuMBEEDD6xbk1QBMkGNTBXkwIBEIA7nSo%2FCRpTn9sm6Q9xi9%2FiJlCBvtVMkYwfB0i3W0QlLNBcdQM4GKl5RiNSdlV7GHl7xtk7wvUOyFsVFjkAB2F3cy1rbXMAS2Fybjphd3M6a21zOmV1LXdlc3QtMTo3MDk1ODc4MzUyNDM6a2V5LzQ2MzBjZTZiLTAwYzMtNGRlMi04NzdiLTYyN2UyMDYwZTVjYwC4AQICAHi9bVMAkme4qVQX1fQHo6ePw3H40A7cGfz7yrmSfBWMXgE9rdR6ScCVrvhNSnEP9iwBAAAAfjB8BgkqhkiG9w0BBwagbzBtAgEAMGgGCSqGSIb3DQEHATAeBglghkgBZQMEAS4wEQQMLCQ%2F0pLDEiq8Pa%2BhAgEQgDu8%2F5pTG9nmmAsNHS%2BPlv%2FNapPkBR3N0edjv%2Flx9LrnHuPnBUltN%2FD4Mi8UnGifdL7VzLleoG9yY8vNdgAHYXdzLWttcwBLYXJuOmF3czprbXM6dXMtZWFzdC0xOjcwOTU4NzgzNTI0MzprZXkvNmMxMjBiYTAtNGNkNS00OTg1LWI4MmUtNDBhMDQ5NTJjYzU3ALgBAgIAeDYASx0XCjkny4iLV6vz%2BKtEGSGT6kdt0QRpkn6D%2FlVEAUVytbHjSHMwkvbFhBm4Df0AAAB%2BMHwGCSqGSIb3DQEHBqBvMG0CAQAwaAYJKoZIhvcNAQcBMB4GCWCGSAFlAwQBLjARBAwTfW5PGOwHhiT0sv0CARCAO1jWOnVi8WV%2BplKcFsNv171TCf8tL%2F5JjZfTN4x07hHqUFPATIP77KLkn4ARpRhJoLoGEgthOVol6EC7AgAAAAAMAAAQAAAAAAAAAAAAAAAAANX2e9ni%2FZLtfnuTsQicQmL%2F%2F%2F%2F%2FAAAAAQAAAAAAAAAAAAAAAQAAADKDDC7sdOpjELYEjzjPh8%2Fmbv9zPSBjAC8vv8gKIIMuiLrluB06r4E8%2FtiOkJeOCu44zVl2gXxcW2wZruTkCrYiefM%3D&product=confluence&product=jira"><img src="https://img.shields.io/badge/Install_Helmuth-Jira_%26_Confluence-0052CC?style=for-the-badge" alt="Install Helmuth on Jira and Confluence"></a>
</p>

---

## Contents

- [What it does](#what-it-does)
- [Judges: try it with the demo project](#judges-try-it-with-the-demo-project)
- [Rovo agent](#rovo-agent)
- [Connect a real repository](#connect-a-real-repository)
- [Delete the board or uninstall](#delete-the-board-or-uninstall)
- [Costs and limits](#costs-and-limits)
- [Data and privacy](#data-and-privacy)
- [Known limits](#known-limits)
- [How it is built](#how-it-is-built)
- [Operations](#operations)
- [Development](#development)

## What it does

Helmuth reads the specification (Confluence pages and repository files) and extracts each decision with the quote it comes from. Every decision becomes a **pawn** on a hexagon **board**, where each tile is an area of the project (architecture, APIs, data model and so on).

Then it follows the work. When an issue, a page edit or a pull request contradicts, replaces or abandons a decision, the pawn changes state and asks a person to confirm:

| State | What it means |
| --- | --- |
| Confirmed | The work still matches the spec. |
| Under discussion | Someone proposed something different, nothing is final yet. |
| Superseded | The team adopted a different solution. The pawn takes the new text; if it moved to another tile, a grey ruin marks its old place. |
| Abandoned | The decision was dropped. The pawn becomes a ruin. |
| New | The team made a decision the spec never mentioned. |

From a confirmed change you choose how to realign: **update the spec page**, **open a Jira ticket**, or **accept the change** with a reason. Every write shows a preview first and runs only after you confirm. A **timeline** under the board replays the whole history from the baseline to today.

Helmuth is a Forge app for Jira and Confluence with a remote backend.

## Judges: try it with the demo project

You need a Jira project and a Confluence space on the site. Nothing else: no backend to run, no credentials to create, no repository to connect.

1. **Install** Helmuth with the button above. The link installs the app in Jira and in Confluence; accept the permissions when the site asks for them.
2. **Open the board.** In the Jira project choose **Helmuth** in the project navigation (under **Apps** or **More** if it is not visible).
3. **Load the demo.** Choose **Load demo project** and pick the Confluence space where the demo pages will be created. Helmuth creates the specification page, the issues with their comments and the Bitbucket history of the demo project "Ledgerly", then extracts the baseline. Progress bars say what is happening; the whole load takes less than 15 minutes.
4. **Confirm the baseline.** Review the decisions extracted from the specification: keep, discard or move them to another tile, then choose **Confirm baseline**.
5. **See the drift.** Confirming starts the first replay of the project's history. When it ends, the pawns that drifted change state and carry a "To confirm" mark. Click a pawn to see the specification text, the current text and the evidence, then confirm or correct the transition.
6. **Realign.** From a confirmed transition choose how to realign: update the specification page, open a Jira ticket, or accept the change with a reason.
7. **Replay.** Use the timeline under the board to replay the history from the baseline to today.
8. **Watch it work live.** Create a new issue in the project that touches a decision (for example "Migrate invoices to MongoDB"), then choose **Refresh**: the new issue is processed and the board updates.

The demo project can be loaded once a day per site.

## Rovo agent

Helmuth adds a Rovo agent called "Helmuth" that answers questions about drift and checks a sentence against the specification:

- "We want to move to MongoDB, does it conflict with the spec?" → the decision it contradicts, with the quote and a link to the pawn.
- "What changed in the last two months?" → drift per tile and the main changes.
- "What is waiting for review on the board?" → the transitions to confirm.

The agent only reads: confirming and realigning happen on the board. Rovo lists two agents named "Helmuth", one from the Jira installation and one from the Confluence installation: both work and give the same answers.

Rovo is not available on free development sites. To try the agent, use a Forge demo site (`forge site provision`, then `forge install --demo-site`).

## Connect a real repository

Instead of the demo project you can connect your own Bitbucket Cloud repository:

1. In Bitbucket, open the repository and go to **Repository settings › Security › Access tokens**. Choose **Create Repository Access Token**, give it a name such as "Helmuth" and tick only **Repositories: Read** and **Pull requests: Read**. Copy the token: Bitbucket shows it only once.
2. In Helmuth choose **Link a Bitbucket repository**, paste the repository URL (`https://bitbucket.org/<workspace>/<repository>`) and the token, and choose **Verify**.
3. Keep, remove or add tiles, then choose the specification documents: Helmuth proposes the Confluence pages linked from the project's epics (or recent issues) in the Teamwork Graph, and you can add pages by URL and repository files by path.
4. Create the board, review and confirm the baseline, and use **Refresh** whenever you want the board to catch up with the work.

The wizard explains each step in "How to fill this step". The repository token is stored encrypted, is only used to read the repository, and is deleted with the board.

## Delete the board or uninstall

- **Delete board** (at the bottom of the board) removes the board and all its history from Helmuth. Issues and pages in Jira and Confluence stay as they are. Only a project administrator or a Jira administrator can delete the board.
- When you uninstall the app, the backend deletes all the data of the site: boards, events, documents and tokens.

## Costs and limits

Helmuth is free to use: the author pays for the models and the servers. To keep that sustainable, model spending has two daily caps, which reset at midnight UTC:

| Cap | Value |
| --- | --- |
| Per site | 0.50 USD a day |
| All sites together | 5 USD a day during judging |

A full demo load costs about 0.11 USD. When a cap is reached the board says which one, when it resets, and that the work already done is kept; new jobs wait until the next day. **Costs and limits** on the board shows the site's spend of the day.

## Data and privacy

The app sends to its backend the text of the specification documents and of the project's issues, comments, page versions and pull requests, normalized and without raw diffs. The backend sends that text to the language model and embedding providers to extract and compare decisions, through a router configured to exclude providers that retain data. Atlassian account ids are reported to Atlassian's personal data API and anonymized when an account is closed.

Reads use the app's own access, so anyone who can open the Helmuth project page sees the evidence in its scope. Writes (spec updates and tickets) use the confirming user's permissions.

## Known limits

- One board per site, designed for up to about 500 decisions and 10,000 events.
- Teamwork Graph queries read a single page of at most 25 rows per call, without pagination. On large projects some links found through the Teamwork Graph (for example issue → person) are missing; links written in the texts (issue keys in commits, pull requests and page links) are always read.
- Only Bitbucket Cloud repositories are supported.
- After the baseline, human edits to the specification pages are not treated as drift; Helmuth's own "update the spec" edits are.

## How it is built

```text
 Jira · Confluence · Bitbucket · Teamwork Graph
          ▲ writes (after preview)     │ reads (replay)
          │                            ▼
 ┌──────────────────────┐  Forge Remote  ┌──────────────────────────────┐
 │ Forge app            │ ─────────────▶ │ Backend (Python, FastAPI)     │
 │ Custom UI board      │  FIT + tokens  │ event store, pipelines,       │
 │ Rovo agent + actions │                │ jobs, spending caps           │
 └──────────────────────┘                └──────────────┬───────────────┘
                                                        │
                                  LLM judge + embeddings ◀┴▶ Postgres + pgvector
```

- **Forge app** (`forge-app/`): a Jira project page with the board (Custom UI in React), a Confluence space page, the Rovo agent with four read-only actions, and `preUninstall` to delete a site's data. It holds no domain logic: every call goes to the backend through Forge Remote.
- **Backend** (`backend/`): FastAPI with a background worker. Pipeline A extracts decisions from the spec and keeps only those whose quote is found word for word in the source. Pipeline B replays Jira, Confluence and Bitbucket events, groups linked events into one change, retrieves the closest decisions with embeddings and asks an LLM judge whether the change confirms, contradicts, supersedes or abandons each one.
- **Event store**: every pawn state comes from an append-only log of facts, which is what lets the timeline replay the board at any step.
- **Evaluation** (`eval/`): the demo scenario has planted drifts with known answers, split into a tuning part and a test part.

The full design is in [`docs/designs/helmuth.md`](docs/designs/helmuth.md); tickets and implementation history are in [`docs/tickets/helmuth.md`](docs/tickets/helmuth.md).

## Operations

- **Hosting:** Python container on Fly.io (`helmuth-prod` for production, `helmuth-dev` for development), Postgres with pgvector on Neon. The production machine suspends when idle and wakes up on the next request in a few seconds.
- **Monitoring:** UptimeRobot (free plan) runs one keyword check on `GET /health/budget` every 120 minutes and emails the author when the backend does not answer or when the answer is not `{"status":"ok"}`. The endpoint answers `{"status":"warning"}` when the global spending of the day is above half of the cap. A more frequent check would keep the machine and the database awake.
- **Deploy freeze:** production deploys are frozen from 22 December to the end of judging, except for fixes of outages.

## Development

### Requirements

- Python 3.12 with [uv](https://docs.astral.sh/uv/), Node.js 22 with npm, Docker (integration tests), the [Forge CLI](https://developer.atlassian.com/platform/forge/getting-started/) and the [Fly CLI](https://fly.io/docs/flyctl/).
- A Postgres database with pgvector (Neon works) and an OpenAI-compatible endpoint for the judge model and for embeddings.

### Backend

```sh
cd backend
uv sync
cp .env.example .env
uv run alembic upgrade head
uv run uvicorn helmuth.main:app --reload --port 8080
```

`.env.example` lists every setting. The required ones are `DATABASE_URL`, `FORGE_APP_ID`, the judge and embedding settings (`JUDGE_*`, `EMBED_*`) and `TOKEN_ENCRYPTION_KEY` (a Fernet key). The three `TWG_*_QUERY` settings hold the keys of the persisted Teamwork Graph queries; without them those links are skipped.

Deploy with `fly deploy` (development, `fly.toml`) or `fly deploy -c fly.prod.toml` (production). Migrations run before each release.

### Forge app

```sh
cd forge-app
npm install
npm run deploy
forge install
```

`npm run deploy` builds the board and deploys to the development environment, whose remote is `https://helmuth-dev.fly.dev`. `npm run deploy:production` deploys to the production environment with the remote set to `https://helmuth-prod.fly.dev` (the manifest reads it from `HELMUTH_BACKEND_URL`). Always deploy through these two scripts: a bare `forge deploy -e production` would publish an app that calls the development backend.

### Checks

| Check | Commands |
| --- | --- |
| Build | `cd forge-app && npm run build`, `cd backend && docker build .`, `cd forge-app && forge lint` |
| Unit tests | `cd backend && uv run pytest tests/unit`, `cd forge-app && npm test` |
| Integration tests (Docker running) | `cd backend && uv run pytest tests/integration` |
| Static analysis | `cd backend && uv run ruff check . && uv run mypy helmuth`, `cd forge-app && npm run lint`, `cd forge-app/static/board && npm run check:api`, `cd backend && uv run python -m helmuth.export_openapi && git diff --exit-code openapi.json` |
| Evaluation | `cd backend && uv run python ../eval/tune.py`, then `uv run python ../eval/run_eval.py --split test` |

### Development site with a real repository

`demo/seed.py` fills a development site with the demo scenario on a real Bitbucket repository, so that the Teamwork Graph has real data:

```sh
cd backend
SEED_SITE_URL=https://<site>.atlassian.net SEED_EMAIL=<email> SEED_ATLASSIAN_TOKEN=<api token> \
SEED_BITBUCKET_WORKSPACE=<workspace> SEED_BITBUCKET_TOKEN=<api token with Bitbucket scopes> \
uv run python ../demo/seed.py
```

Optional: `SEED_PROJECT_KEY`, `SEED_PROJECT_NAME`, `SEED_SPACE_KEY`, `SEED_SPACE_NAME`, `SEED_BITBUCKET_REPO`. On the development board keep only the specification page among the documents: the other demo pages carry real creation dates and would move the start of the history. `demo/twg_queries.py` registers the persisted Teamwork Graph queries and prints the `TWG_*_QUERY` keys; if registration is refused, save the three queries in the Teamwork Graph query builder and copy the keys.
