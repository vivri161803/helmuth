<!-- gr-workflow:start -->
## Feature workflow

EGM artifact directory: .egm

Flow: `egm-brainstorm` → `egm-draft` → `egm-fastreview` → `to-tickets` → `implement`.
Every feature has a kebab-case slug (e.g. `reorder-alerts`), identical in file names and in the branch.

Permanent files (versioned):
- `docs/designs/<slug>.md`: design doc, the feature's only living document. When `egm-draft` asks where to save, use `docs/designs/` and the slug as the file name.
- `docs/designs/SITEMAP.md`: index of the design docs.
- `docs/tickets/<slug>.md`: tickets and implementation status (written by `to-tickets`, updated by `implement`).
- `.claude/agents/gr-*.md`: agents used by `implement`. `/gr-workflow-init` installs and updates them: don't edit them by hand.
- `.claude/bin/gr-agy`, `.claude/bin/gr-agy-esito.json`, `.agents/agents/gr-implementer/agent.md`: the Antigravity call used by `implement`. `/gr-workflow-init` installs and updates them: don't edit them by hand.

Working files (in `.egm/`, excluded from git, deletable at any time):
- `.egm/concepts_brief.md`, `.egm/design_draft.md`: brainstorm and draft in progress.
- `.egm/<slug>/review_log.md`, `.egm/<slug>/review_digest.md`: report and digest of `egm-fastreview`.
- `.egm/drift/`: reports of `egm-drift-report`.
- `.egm/<slug>/agy/`: Antigravity tasks and answers written by `implement`.

Rules:
- Don't create other markdown files outside these locations. Reports, notes and temporary files go in `.egm/`.
- Exception: `README.md` at the repository root is a product file (installation and development instructions required by the Codegeist rules) and can be created and updated.
- All files in the repository are in English (Codegeist rules).
- One branch per feature: `feat/<slug>`, used by `egm-fastreview` and by `implement`.
- Decisions taken in review go into the design doc; deviations found during implementation go into the tickets file.

Two agents:
- Claude Code is the master: it writes the tests, decides, updates `tickets.md` and the design doc, makes the commits and talks to the user.
- Antigravity (`agy`) writes code only for tickets with `Executor: agy`, launched by `implement` with `.claude/bin/gr-agy`. It doesn't commit and doesn't write the status; the master checks every result.
- Instructions for Antigravity live in the `gr-implementer` agent and in the task file: don't create `AGENTS.md` or `GEMINI.md` for this flow.
- The `Antigravity model:` line is `default` or the slug of a model listed by `agy models`.

Antigravity model: default
<!-- gr-workflow:end -->
