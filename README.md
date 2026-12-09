# DGS Project & Engineering Intelligence Workspace

A local-first workspace for managing projects from idea to maintenance: projects, workstreams,
milestones, tasks and subtasks; daily, weekly and monthly planning; work logs; and reports
generated only from what you have actually recorded.

It works fully **without any AI service or API key**. An optional, built-in AI assistant can use a
free local model, your organisation's AI service, or copy-and-paste with any AI chat you already
have — so it adds no new cost ([ADR 0007](docs/DECISIONS/0007-ai-assistant-without-new-costs.md)).

## Quick start

Prerequisites: Docker (for PostgreSQL), [uv](https://docs.astral.sh/uv/) and Node.js 20+.
No Docker? See [DEVELOPMENT_SETUP.md](docs/DEVELOPMENT_SETUP.md#running-without-docker).

```bash
make setup     # first time only: start the database, install dependencies, apply migrations
make api       # terminal 1 — API on http://localhost:8010 (docs at /docs)
make web       # terminal 2 — app on http://localhost:3010
```

Then open **http://localhost:3010**.

| Command | What it does |
| --- | --- |
| `make db` | Start PostgreSQL (Docker, port 5433, persistent volume) |
| `make migrate` | Apply database migrations |
| `make seed` | Load the 13 starter methodologies (safe to re-run; never overwrites) |
| `make voice` | Optional: install local Whisper transcription |
| `make test` | Backend + frontend unit/component tests |
| `make e2e` | Browser end-to-end journey (needs `make api` and `make web-prod` running) |
| `make check` | Lint, type-check, and the workspace self-check (`scripts/check_workspace.py`) |
| `make hooks` / `make guard` | Install the commit and push guards / check this branch against the contribution rules (see [CONTRIBUTING.md](CONTRIBUTING.md)) |
| `make doctor` | Read-only health check: ports, migrations, AI key presence, containers, backups |
| `make approval` | List reasons the current changes need owner approval (reports only) |
| `make rules-reference` | Regenerate the rule tables in `docs/REPO_REVIEW_RULES.md` from the rule registry (`make check` fails if they are stale) |
| `make corpus-metrics` | Re-measure rule precision and recall on the synthetic fixture corpus, then regenerate the tables |
| `make help` | List the commands |
| `make backup` | Write a database backup to `backups/` |

## What works today

- **Projects** — create, edit, archive/restore, delete (type-the-name confirmation), lifecycle
  stages, full project context (problem, objectives, users, scope, risks…), search and filter.
- **Workstreams, milestones, tasks, subtasks** — priorities, statuses, separate progress %,
  estimates, actual effort, weights, acceptance criteria, deliverables, labels, dependencies
  (cycle-safe), comments, full change history, archive and safe delete.
- **Views on the same records** — Kanban board (drag and drop or keyboard menu), task list with
  filters, sorting and bulk update, daily/weekly/monthly planner, dashboard.
- **Transparent progress** — weighted by explicit weight, else estimate, else equal; every
  progress bar explains its calculation. Nothing is ever auto-completed.
- **Planning** — schedule and reschedule tasks, carry-over, capacity against working hours *you*
  enter (never assumed), plan notes and objectives, and a deterministic **plan check**
  (missing acceptance criteria, estimates or deliverables, dependency clashes, bottlenecks, late
  work, over-capacity days).
- **Work logs and reports** — progress updates, decisions, blockers, research and unplanned work;
  daily, weekly and project reports (stakeholder or technical) that you can edit, copy, download
  and save.
- **Knowledge & Research** — research, troubleshooting guides, runbooks, decisions, lessons learned,
  templates and more, with structured templates, explicit verification status, version history and
  restore, provenance (origin project) and reuse links, task links, evidence/supersedes
  relationships, and one-click promotion of a recorded decision or research update.
- **Methodologies & Playbooks** — a library of 13 starter methodologies (stages, activities,
  expected outputs, deliverables classed mandatory/recommended/optional/not applicable), with
  versions, publish/deprecate, duplicate-to-adapt, **create a playbook from a past project**, and
  adoption into a project (whole or selected stages) that creates milestones and tasks without
  duplicates and tracks deliverables.
- **Documents & Artefacts** — register project folders (read-only), scan and index files where they
  live, previews of text files, links and short notes, categories, project and task links. Paths
  are confined to registered folders and secret files are never listed or read.
- **Voice & Writing** — record/pause/resume/stop/play back in the browser; local Whisper
  transcription with audio deleted after transcription by default; editable transcripts;
  rule-based cleaning, structuring, meeting/research notes, daily updates and task breakdowns;
  suggested tasks, blockers and decisions that you approve, reject or defer, with duplicate checks.
- **AI assistant (optional)** — ask questions about one project or the whole portfolio; draft emails,
  updates, requirements and summaries with project context; turn notes into reviewed tasks; break
  tasks into subtasks; turn an idea into a project brief; draft research; add an executive summary
  to reports. Answers show the workspace records used; everything is a draft or suggestion you
  approve.
- **Stakeholder exports** — Word, PDF and PowerPoint for reports, project status updates, project
  briefs, full project reports and knowledge items.
- **Project tracker** — each project's `docs/project-management/PROGRESS-AND-PLAN-YYYY-MM-DD.md`
  (kept by Claude Code) is read on the **Tracker** tab: work done per working day (Mon–Fri; weekend
  work counts on Monday), milestone status and the plan become edit-then-approve suggestions,
  with **Approve all** ([ADR 0010](docs/DECISIONS/0010-tracker-import-and-project-discovery.md)).
- **Projects folder and discovery** — one recommended folder for technical projects; **Discover
  projects** adds new folders found there, and **Start a new project** creates one with a tracker
  and CLAUDE.md.
- **Keep AI answers (browser extension)** — use ChatGPT, Claude, Gemini or Copilot as usual; tick
  the answers worth keeping and file them to a project (or a new one), and add code to project files
  after a preview. No AI keys; nothing else is stored ([ADR 0011](docs/DECISIONS/0011-ai-tools-via-browser-extension.md)).
- **Connected codebases and Claude Code sync** — connect each project's folder (read-only):
  commits, changed files and uncommitted changes appear on the project's Codebase tab; commits
  that mention a task suggest marking it done. Claude Code can list a project's open tasks and
  report progress through the workspace MCP server, and optional hooks record session summaries.
  Every status change waits for your approval ([ADR 0008](docs/DECISIONS/0008-claude-code-sync-via-mcp-and-hooks.md)). Claude progress is read
  locally from progress files in the folder — no Claude Code configuration changes
  ([ADR 0009](docs/DECISIONS/0009-local-progress-file-sync.md)).
- **Repository analyzer** *(implemented, awaiting owner acceptance)* — analyse a public
  `github.com` repository, or review a locally cloned private one: rule-based facts and findings
  (architecture, quality, security, operations, AI-agent setup), a code map for Python, JS/TS, Go and Java with
  quests, a quiz and an explorer, and Word/PowerPoint/PDF/Markdown review documents. Code is never
  executed and there is no overall score; AI is optional. Needs migrations 0007–0010 (`make migrate`;
  applied to the owner's database on 3 December 2026; checked in a headless browser, not accepted) ([ADR 0013](docs/DECISIONS/0013-github-repository-analyzer.md),
  [0014](docs/DECISIONS/0014-repository-code-map-and-explorer.md),
  [0015](docs/DECISIONS/0015-local-repository-review-and-review-documents.md)).
- **Project standards** *(slices 1, 2 and 3 implemented — review, recommendations, preview, apply, undo and re-review against the baseline with plan progress; awaiting owner acceptance)* — reviews a connected project, recommends changes only for gaps found (tests, lint and format, CI, README,
  `.editorconfig`, pinned dependencies, splitting large files, standard layout and owner-only security advice), and previews the
  `engineering-standards` folder a coding agent would follow. Apply writes one new folder (and ticked pointer files if absent) only after an explicit confirmation, and Undo removes only unedited files
  ([ADR 0020](docs/DECISIONS/0020-project-standards-adoption.md)). No migration.
- **System design analysis** *(slices 1, 2 and 3 implemented — model, checklist, report page, diagram, trade-offs, saved analyses, accepted findings, comparison and Word, PDF, PowerPoint and Markdown downloads; awaiting owner acceptance)* — reads a connected project or folder and describes the system design it appears to have: a 13-item checklist
  (instances, scaling, load balancing, health checks, databases, caching, API design and protocols, authentication,
  authorisation, security, resilience, observability), findings with recommendations, an inferred architecture diagram with a text
  alternative, trade-off notes only for choices it detected, and availability arithmetic on figures you supply. Every claim is
  labelled stated, inferred or not determinable; there is no overall score. Stores the report (never the folder path); one migration, no new dependency
  ([ADR 0023](docs/DECISIONS/0023-system-design-analysis.md), [rules](docs/SYSTEM_DESIGN_RULES.md)).
- **AI governance reference library and AI use register** *(slices 1, 2 and 3 implemented; awaiting owner acceptance)* — fifteen
  short summaries, in our own words and with attribution (CC BY 4.0), of chapters of a public AI governance playbook, each with a
  "Use it here" note; search, group and level filters, a contents list with an "N of M entries" counter, a Credits page, and
  section-only Theme (default or high contrast) and Density options. Read-only, no network, no migration, no new dependency
  ([ADR 0022](docs/DECISIONS/0022-ai-governance-register-and-reference-library.md)). Figtree self-hosting is pending.
  The **AI use register** (`/ai-governance/register`) records each AI use, scores ten criticality dimensions (1 to 5, with
  evidence labels and reasons), shows a tier only when all ten are scored, tracks guardrails and override controls, and keeps an
  append-only history of decisions. It is advisory and enforces nothing; the tier bands come from a UK public-sector playbook.
  An AI use linked to a repository analysis can show **suggested evidence from the review** (rule-based, never scored automatically; you tick what to add to a reason), and an assessment or the whole register can be downloaded as Word, Markdown, PDF or PowerPoint (rule-generated, no AI).
- **Image to prompt** *(backend implemented; interface in progress, awaiting owner acceptance)* — drop
  or paste an image, read its text locally (bundled OCR, no network) or with your AI service's vision
  (opt-in, confirmed if remote), add your thoughts and build a prompt from a template. Nothing is
  stored ([ADR 0016](docs/DECISIONS/0016-image-to-prompt.md)).
- **Design systems** *(slice 2a of ADR 0017: backend and the token-preview page; documents are later slices; page not yet checked against the live API)* —
  paste a design system as Markdown and a local, rule-based reader (no AI, no network) returns a theme
  (colours by role with an optional dark set, fonts, type scale, spacing, radii, shadows, breakpoints,
  component rules) with the source line of every value, a note of what was defaulted, and a report of
  WCAG contrast, unlikely-to-be-installed fonts and values it could not read. Preview stores nothing; Keep
  saves; delete at any time. Needs migration 0011 (`make migrate`, owner applies)
  ([ADR 0017](docs/DECISIONS/0017-design-system-document-builder.md)).
- **Design documents / Prototype builder** *(slice 2b of ADR 0017: backend and the `/prototypes` editor; needs migration 0012, owner applies; the web container must be rebuilt to see the page)* —
  a page spec (screens of layout containers and 31 components, with declarative actions) is validated
  strictly and rendered with a design system's theme into one self-contained, interactive HTML prototype
  (fixed hashed runtime, controls bar for theme, density, data scenario, wireframe and share link, inline SVG
  charts, no external requests by default). Five starter layouts; `GET /api/design-components` describes
  every component for the editor. Preview stores nothing; Keep saves; documents keep a frozen theme copy
  when their design system is deleted. The **Prototype builder** page (Knowledge group) starts from a starter
  or a blank page, edits in an outline with forms generated from the registry, previews in a sandboxed
  iframe and downloads one HTML file; Keep or Discard, delete at any time. **Slice 2c (backend, needs migration 0013,
  owner applies):** images are uploaded (`POST /api/design-images`, checked and re-encoded, at most 2 MB each, 20 and 8 MB
  per document) and used by the `image` component with alt text or a decorative flag; documents get Word page setup
  (`page_size`, `orientation`, `margins`); the HTML prototype has **feedback pins** (comment on any component, export as
  JSON, kept only in the browser tab). **Slice 2c (backend B):** a document downloads as an
  editable **Word** file (`GET /api/design-documents/{id}/render?format=docx`, or `POST .../render-docx` for an unsaved
  spec; one section per screen, native editable charts with an automatic picture fallback, substitutions and warnings
  reported; opening in Microsoft Word is not yet verified), and an AI can **draft or revise** a spec
  (`POST /api/design-documents/draft` and `/revise`; strict validation, manual mode, labelled "AI draft — awaiting
  review"). **Slice 2c (frontend):** the Prototype builder now offers picture upload (drop or choose, thumbnail, alt text, replace,
  remove), Word page setup, **Download Word** (editable or picture charts, export notes, a "what changes in Word" list), **Draft
  layout with AI** and **Revise with AI** (service named before sending, copy-and-paste mode, assumptions marked, nothing saved
  until Keep, feedback-pin import, undo) and **Tidy unused pictures**. ([ADR 0017](docs/DECISIONS/0017-design-system-document-builder.md), [API](docs/API_DESIGN.md)).
- **Privacy** — named individuals are masked as roles and secrets redacted in Claude reports,
  commit messages, AI prompts and exports.
- **Global search** (⌘K / Ctrl+K) across projects, tasks, knowledge, methodologies, documents,
  updates and notes.
- **Administration** — health, database and record diagnostics, backup guidance.

## Documentation

| Document | Purpose |
| --- | --- |
| [PRODUCT_REQUIREMENTS](docs/PRODUCT_REQUIREMENTS.md) | Vision, MVP scope, acceptance criteria status |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | System design and key rules |
| [DATABASE_DESIGN](docs/DATABASE_DESIGN.md) | Schema and relationships |
| [API_DESIGN](docs/API_DESIGN.md) | REST conventions and endpoint list |
| [DESIGN_SYSTEM](docs/DESIGN_SYSTEM.md) | Tokens, components, accessibility |
| [IMPLEMENTATION_ROADMAP](docs/IMPLEMENTATION_ROADMAP.md) | Phase status and next steps |
| [DEVELOPMENT_SETUP](docs/DEVELOPMENT_SETUP.md) | Setup, running, backups, troubleshooting |
| [USER_GUIDE](docs/USER_GUIDE.md) | How to use the workspace day to day |
| [TESTING_STRATEGY](docs/TESTING_STRATEGY.md) | What is tested and how |
| [SECURITY_AND_PRIVACY](docs/SECURITY_AND_PRIVACY.md) | Safeguards and known gaps |
| [DECISIONS/](docs/DECISIONS/) | Architecture decision records |

## Repository layout

```
backend/    FastAPI + SQLAlchemy + Alembic (Python 3.13, managed by uv)
frontend/   Next.js 16 + TypeScript + Tailwind + shadcn/ui + TanStack Query
extension/  "Keep to DGS" browser extension (load unpacked in Chrome/Edge)
docs/       Product and technical documentation (the project's source of truth)
docker-compose.yml   PostgreSQL 17 for local development
.claude/    Claude configuration: CLAUDE.md, ROUTER.md, vision/ (the original brief, split), agents, skills
```
