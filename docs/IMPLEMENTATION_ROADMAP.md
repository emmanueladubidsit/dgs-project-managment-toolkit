# Implementation roadmap

Last updated: **3 December 2026**. Update this file at the end of every working session.

| Phase | Scope | Status |
| --- | --- | --- |
| 0 | Inspection, foundation, core documentation | ✅ Done |
| 1 | Design system and application shell | ✅ Done |
| 2 | Project management | ✅ Done |
| 3 | Tasks, milestones, workstreams, Kanban, list | ✅ Done |
| 4 | Daily, weekly, monthly planning | ✅ Done (auto-distribution pending) |
| 5 | Activity, work logs and reporting | ✅ Done |
| 6 | Knowledge and research | ✅ Done |
| 7 | Methodologies, playbooks, artefacts, documents | ✅ Done |
| 8 | AI-assisted productivity (provider-independent, suggestions only) | ✅ Done (+ stakeholder exports) |
| 9 | Voice and Claude Code integration | ✅ Done (MCP + hooks, read-only codebase sync) |
| 10 | Administration, polish, release | Partly done (health, diagnostics, backup guidance) |
| Post-MVP | Repository analyzer, code map and local review (ADRs 0013–0015) | Implemented — awaiting owner acceptance (uncommitted; migrations 0007–0010 applied to the real database on 3 December 2026; checked in a headless browser, not yet accepted) |

## Session log

### 3 December 2026 (night) — design documents, slice 2b backend (ADR 0017)

- **Built (backend only; no frontend change):** page spec v1 and strict validator
  (`services/design_document/spec.py`, errors as `{path, message}`); the component and action registry
  (`registry.py`, 31 components, 14 actions) exposed by `GET /api/design-components`; five starters
  (`starters.py`); the HTML renderer (`services/design_render/html.py`, `tokens.py`, `css.py`, `charts.py`) and the
  fixed runtime (`runtime.js`, about 28 KB, no dependencies); model `DesignDocument`, migration 0012
  (`design_documents`, nullable FK to `design_systems` with `ON DELETE SET NULL`) and the API
  (`api/design_documents.py`: components, starters, validate, preview, CRUD, duplicate, render). `format=docx`
  returns 422 "arrives in slice 2c".
- **Decisions made inside the brief (flag if you disagree):** one extra column `design_documents.snapshot_name` so
  "detached" can be told apart from "uses the built-in defaults"; the CSP also carries `base-uri 'none'; form-action
  'none'`; input patterns are presets (`digits`, `email`, ...), not free regular expressions; the runtime is about
  28 KB (over the "about 25 KB" target) because it includes the whole action set, validation and the controls bar;
  tag-like text (`<` followed by a letter, `/`, `!` or `?`) is refused even when harmless (for example `a<b`).
- **Verified:** backend `pytest`: 2,558 passed, 0 failed, 0 skipped (98 of them new: `test_design_document.py`,
  `test_design_render.py`); `ruff check app tests` and `ruff format --check app tests` clean. Migration 0012 up and
  down and `alembic check` on `dgs_workspace_test`. A headless Chromium run over `file://` of the five starters
  plus a dark-theme file (63 checks, driven by `backend/tests/browser/check_runtime.mjs` through
  `frontend/node_modules/playwright-core`): navigation, dialog focus trap and focus return, Esc, tab and accordion
  keyboard, table sort/filter/paginate/add/remove, scenarios and retry, form validation messages and
  disabled-until-valid, toast, simulated loading, controls bar (theme, wireframe, density, hide, hash state), no
  console errors, no horizontal overflow at 390 px on any screen. The CSP hash equals the embedded script, there is
  exactly one `<script>`, no inline handlers and no literal colour outside the token block (all tested).
- **Not verified:** migration 0012 on the real `dgs_workspace` database (not run; the owner applies it with
  `make migrate` after `make backup`); Firefox, Safari, touch input and screen readers; generated HTML inside the
  app's sandboxed `srcdoc` iframe (the editor does not exist yet; the runtime degrades without `localStorage`
  there by design but this was not run in a sandboxed frame); web fonts from Google (the link and CSP are asserted,
  nothing was fetched); how the prototypes look to a person (only structure and behaviour were checked); a very
  large document in a browser; a live API call against the running dev server (tests used the test client).
- **Frontend (slice 2b, added the same night):** `/prototypes` page (nav item "Prototype builder" in Knowledge,
  `LayoutTemplate`). Start view (starters from `GET /design-starters`, blank, design-system choice, saved list with
  Open, Duplicate, Delete with confirmation, Detached and Uses-defaults badges). Editor: spec in client state until
  **Keep** (`POST /design-documents`), **Save changes** (`PATCH`) and a dirty marker for kept documents, **Discard**
  stores nothing, `beforeunload` plus a capture-phase click guard for in-app links while dirty; re-attach of a
  detached document (`PATCH {design_system_id}`). Screens panel (add with id check, rename, reorder, duplicate,
  delete); ARIA tree outline (roving tabindex, arrows, Home/End, Right/Left, Delete, Alt+arrows) with add inside /
  after limited to what the registry allows (allowed_children, allowed_parents, max_children, depth and node limits),
  move, indent, outdent, duplicate, delete (confirmation only for a node with children); required children are added
  for new components (for example the first tab). Properties and actions forms generated from
  `GET /design-components` (every prop kind, including list item fields, table rows that follow the columns and
  chart data), server errors from `POST /design-documents/validate` (debounced) and from a refused save shown at
  the prop, the outline and a problems list; document settings; read-only JSON with copy; import checked by the
  server before it can replace anything. Preview via `POST /design-documents/preview` (debounced, nothing stored) in
  `<iframe srcdoc sandbox="allow-scripts">` only, width presets, notes, last-good preview kept on an invalid spec,
  Download HTML (server render for a kept unchanged document, otherwise the preview HTML as a client-side file with
  a safe name), Word button disabled. Files: `lib/design-document.ts`, `components/prototypes.tsx`,
  `prototype-editor.tsx`, `prototype-outline.tsx`, `prototype-inspector.tsx`, `prototype-fields.tsx`,
  `prototype-preview.tsx`, `app/prototypes/page.tsx`, `app-shell.tsx`, tests `lib/design-document.test.ts`,
  `components/prototypes.test.tsx`, fixtures `test/prototype-fixtures.ts`. No new dependency.
- **Frontend verified:** `npx vitest run` 222 passed (40 new: 14 in `design-document.test.ts`, 26 in
  `prototypes.test.tsx`, API mocked); `npx eslint src`, `npx tsc --noEmit` and `npx next build` clean. A throwaway
  Playwright run against the live API (dev server on 3010, throwaway script, records created and deleted, none
  left): dashboard starter, edit a heading, the iframe showed the edit, a button action inside the iframe ran,
  Keep, reload, found in the list, Download HTML (server render, filename from the name), Open, Delete; landing
  starter: modal opened and a `navigate` action switched screen inside the iframe; Discard; no console errors, no
  failed requests; sandbox attribute exactly `allow-scripts`; no horizontal overflow at 1100 px or 600 px. All 30
  components addable to a blank stack produced no validation problems.
- **Defect found and fixed (runtime):** inside the in-app `srcdoc` iframe, plain `<a href="#screen">` links
  navigated the frame to the parent page's URL, because a fragment link in a `srcdoc` document resolves against the
  parent's address. The owner chose the runtime fix: the runtime now handles clicks on `a[href^="#"]` itself
  (`preventDefault` and set `location.hash`); the CSP hash regenerates. Added a headless-Chromium check that loads
  a starter in a sandboxed `srcdoc` iframe, clicks a navigation link and asserts the frame stays `about:srcdoc` and
  the target screen shows. Also fixed a fragile test: a base64 CSP hash may contain `//`, which a "no external URL"
  test mistook for a URL. Verified live in the rebuilt app: a navigation link inside the preview switches screen,
  the builder page stays intact, no console errors.
- **Not verified (frontend):** Firefox, Safari, touch, screen readers, drag-free keyboard use beyond the tested keys;
  the preview of a detached document uses the built-in defaults (the API cannot preview
  with a frozen theme), the saved file uses the frozen theme; a kept document cannot be switched back to the
  built-in defaults (the API only detaches); the editor does not move the preview to the screen being edited;
  `make e2e` was not run; no undo.
- **Open:** slice 2c (Word, images, AI drafts, feedback pins). `ruff check` over the whole `backend/` folder
  reports pre-existing warnings in old migrations; `make check` scope (`app tests`) is clean.

### 3 December 2026 (late night) — design systems, slice 2a verified live (ADR 0017)

- **Applied:** migration 0011 (`design_systems`) to the real database after `make backup`
  (`backups/workspace-2026-12-03-1840.dump`); existing data unchanged (4 projects, 161 tasks). API restarted
  and `web` rebuilt.
- **Verified live in a real browser:** pasting a sample design system read 14 stated and 71 default values
  (16%); nothing was stored after the preview; Keep stored exactly one record; no console or network
  errors. The test record was deleted afterwards through the API.
- **Not verified:** the parser on the owner's own design systems; the saved-list rename, edit and delete
  controls in a browser; screen readers; `make e2e`.

### 3 December 2026 (late night) — design systems, slice 2a backend (ADR 0017)

- **Implemented (backend only; no frontend, page spec, components, renderers or documents yet):**
  additive migration 0011 (`design_systems`: id, name, `source_markdown`, `theme` JSONB, `report` JSONB,
  timestamps; revision `b5e7a9c1d046`, after `a4d6f8b2c035`) and model; deterministic parser in
  `backend/app/services/design_system/` (`reader.py` headings, tables, bullets, `name: value` lines and fenced
  CSS/JSON/YAML blocks; `parser.py` role synonyms, type styles, spacing, radii, shadows, breakpoints, content
  width and component rules; `colour.py`, `values.py` allow-listed readers; `contrast.py` WCAG; `defaults.py`;
  `theme.py`; `report.py`); API `/api/design-systems` (`preview`, create, list, get, `/theme`, `/report`,
  patch with re-parse, delete) registered in `main.py`. Exact response shapes are in `docs/API_DESIGN.md`.
  No new dependency.
- **Verified:** `uv run pytest` 2370 passed (121 in `test_design_system.py`) against `dgs_workspace_test`;
  `ruff check` and `ruff format --check` clean; frontend `npm test` (162), `npm run lint` and
  `npm run typecheck` still pass (no frontend file was changed). Tests cover role mapping, stated vs
  default marking, line numbers, unit normalisation, WCAG values, eight Markdown styles, hostile and fuzzed
  input (every stored string is checked against the allow-list), the API including preview-stores-nothing
  and the 200 KB limit, and migration 0011 up and down (`alembic check` clean).
- **Not verified:** the parser on the owner's real design systems (it is rule-based and will misread some
  phrasing; the report says what it could not read); the migration against the real `dgs_workspace`
  database (the owner applies it with `make migrate`); the contrast ratios against a second tool beyond
  known WCAG examples; the frontend, `make e2e`, and anything in slices 2b and 2c.
- **Frontend (slice 2a, added later the same day):** `/design-systems` page (nav item in Knowledge, Palette
  icon): paste area with a live 200 KB check, **Read design system** (`POST /preview`, stores nothing), token
  preview (coverage text and bars, colour swatches with stated/default badges and source lines, font
  samples, type scale, spacing, radii, shadows, breakpoints, component rules, AA/AAA contrast table,
  warnings), **Keep** (`POST`) and **Discard**, a `beforeunload` warning for an unkept paste, and a saved
  list with open, rename, edit-Markdown-with-preview (`PATCH`) and delete with confirmation. Files:
  `lib/design-system.ts`, `components/design-systems.tsx`, `components/design-system-preview.tsx`,
  `app/design-systems/page.tsx`, `app-shell.tsx`. Font families and colours reach `style` only through
  allow-list helpers; all text is rendered as React text. No new dependency.
- **Frontend verified:** `npx vitest run` 182 passed (20 new in `design-systems.test.tsx`, all using a mocked
  API), `npx eslint src` and `npx tsc --noEmit` clean. **Not verified:** the page against the live API
  (migration 0011 not yet applied), a real browser or `make e2e`, screen-reader behaviour, and that the
  `beforeunload` prompt does not cover in-app navigation links.
- **Open:** ADR 0017 is "In progress (slice 2a)". The token preview page is built (see Frontend above); the
  owner's review point comes after it. `DELETE` takes no `confirm` parameter (the interface is to confirm,
  stating what goes with the design system) which differs from some older delete routes.

### 3 December 2026 (night) — image to prompt, backend (ADR 0016)

- **Implemented (backend only; the interface is a separate piece of work):** `/api/image-prompt`
  `status`, `templates`, `extract`, `build`, `refine` per the ADR contract; services under
  `backend/app/services/image_prompt/` (image safety, local OCR, AI vision, templates, builder, secret
  check, refine); `services/ai/provider.py` `complete()` gained an optional `image_data_uri` (OpenAI
  image part; refuses in copy-and-paste mode). The request guard allows multipart only on
  `POST /api/image-prompt/extract` and refuses a declared body over 11 MB. No table, migration or file
  on disk. New dependencies: `rapidocr` 3.10.0, `opencv-python-headless` 4.13.0.92 (pinned), `pillow`
  (now explicit), plus `shapely`, `pyclipper`, `omegaconf`, `requests`, `urllib3`, `colorlog`, `six`
  transitively; all permissive (see `SECURITY_AND_PRIVACY.md`).
- **Verified:** backend `uv run pytest` 2189 passed; `ruff check` and `ruff format --check` clean.
  Local OCR genuinely ran on a Pillow-generated image (read "Hello World 2026") with socket
  connections blocked, using the bundled models. Type spoofing, size, pixel, metadata and downscale
  limits, builder output for every template, secret hits without the value, AI vision gating and the
  request guard for multipart are covered by tests.
- **Not verified:** AI vision and Refine against any real model or remote service (a fake
  OpenAI-compatible transport only); OCR quality on real screenshots, photos, handwriting or
  non-English text; behaviour of a timed-out OCR run under load; the frontend; `make e2e`; the
  Docker image build with the new native wheels (Linux wheels were not checked here).
- **Open:** ADR 0016 stays "In progress" until the interface is built and accepted.

### 3 December 2026 (night) — image to prompt, frontend and live check (ADR 0016)

- **Frontend added:** `/image-prompt` page (drop, pick or paste an image; engine choice with remote
  confirmation; editable extracted text with confidence and secret warnings; template and thoughts;
  editable prompt with Copy and optional Refine with AI), nav item, and `api()` now passes `FormData`
  through untouched. 13 new tests.
- **Fixed after live check:** secret warnings were listed twice (extraction and build reported the same
  place); they are now de-duplicated by line and type.
- **Verified live:** API restarted and `web` rebuilt; a generated image was read by local OCR (about 99.7%
  confidence), the secret warning appeared without echoing values, and the built prompt was copied to the
  clipboard in a real browser; no console or network errors.
- **Not verified:** AI vision and Refine against a real model; OCR on real screenshots, photos or
  handwriting; drag-and-drop and real image paste; the Docker/Linux build with the new native wheels.

### 3 December 2026 (evening) — code map visual fixes

- **Fixed:** the map now re-fits after a folder is expanded or collapsed (not on selection or XP
  changes, and not when jumping to a node); the overview sits top-right with a strip kept free so it no
  longer covers nodes; the map area grows to `min(44rem, 75vh)`.
- **Fixed:** the detail panel for a folder or file now lists the connections that cross its boundary
  (the same edges drawn lifted onto the collapsed group) instead of "None recorded". Folders list one
  link per neighbouring node.
- **Verified:** frontend 149 tests (one new for folder detail), `make check` clean; browser check on the
  rebuilt `web` container showed the viewport re-fitting after each expansion and the `src` folder panel
  listing its callers. Not checked: very large maps, dark theme, touch devices.

### 3 December 2026 (later) — migration applied, app-wide request guard, browser check

- **Housekeeping done:** root `CLAUDE.md`, `prompt.md` and `standard_prompt.md` were deleted after
  confirming the `.claude/history/archive/*.pre-split` copies are byte-identical.
  `.claude/CLAUDE.md` (8,041 bytes) is now the only always-loaded project instruction file.
- **Migration applied:** `make migrate` was run on the owner's real database after `make backup`
  (`backups/workspace-2026-12-03-1625.dump`): revision `d2856bc6441f` → `a4d6f8b2c035`. Tables
  `repo_analyses`, `repo_code_graphs` and `repo_explorer_progress` exist; existing data unchanged
  (4 projects, 161 tasks).
- **Owner decision: request protections apply to the whole API.** Implemented as
  `RequestGuardMiddleware` (`backend/app/api/request_guard.py`): Host allow-list on every request
  (no exemptions); Origin check on POST/PUT/PATCH/DELETE; JSON content type required on bodies.
  Documented exemptions only: extension routes (`/api/clips`, project file preview/write) accept
  `chrome-extension`/`moz-extension` origins only with `X-Workspace-Token`; `POST /api/voice/notes`
  accepts multipart; `POST /api/claude/events` accepts any content type but needs a token. Default
  CORS origins now include `http://127.0.0.1:3010` as well as `http://localhost:3010`.
  Still true: no authentication exists; same-machine programs and browser extensions with host
  permission can call the API.
- **Verified (3 December 2026):** `make test` — backend 2,108 passed, frontend 148 passed;
  `make check` clean. `make e2e` was **not** run.
- **Deployment (local):** the API runs under launchd agent `com.dgs.workspace-api` (restart:
  `launchctl kickstart -k gui/$(id -u)/com.dgs.workspace-api`); restarted and serving the new code.
  After restart: forged Host → 403, text/plain POST → 415, foreign Origin POST → 403 on
  non-analyzer routes too. Docker: only the web image was rebuilt (`docker compose build web`,
  `docker compose up -d --no-deps web`); `dgs-workspace-web` is up on 127.0.0.1:3010,
  `/repo-analyzer` returns 200 and the container's `/api` proxy to the Mac API works through the new
  Host check. The db container and other projects' containers were untouched.
- **Browser check (headless Chromium via the frontend's Playwright, against http://localhost:3010
  and the real API):** list page; GitHub link analysis (octocat/Hello-World); local-folder review of
  this repository (AI consent box unticked by default); report; Code map (React Flow rendered;
  selecting a node marked it Explored, +5 XP for a folder, saved and persisted across reload);
  Outline view in sync; 4 quests; quiz answer scored +25 XP; Review tab (21 findings: 0 critical,
  6 high, 8 medium, 7 low; no overall score; "Approximate — verify" labels; roadmap groups;
  limitations block); Word download produced a valid file (17 tables, Confidential marking present,
  local path absent). No console errors and no failed network requests were captured. The two test
  analyses were deleted afterwards (database has 0 analyses). This is a headless check, not owner
  acceptance.
- **Open items (found from screenshots, not fixed):** (1) the minimap overlaps expanded nodes at the
  bottom-right and the view does not re-fit after expanding a folder, so children can sit
  off-screen; the map area is short (about 540 px). (2) The detail panel shows "Uses: None
  recorded" for a folder whose collapsed group is drawn with an `imports` edge to External
  packages — edges lifted onto collapsed folders are not listed in the panel (likely a display
  inconsistency, unconfirmed).
- **Still not verified:** AI modes against a real Ollama or remote service; Word/PowerPoint opened
  in Microsoft Office; PowerPoint/PDF opened in a viewer; large repositories; `make e2e`;
  screen-reader use; dark theme and contrast of the dimmed "unexplored" state; the real extension
  and Claude Code hooks through the new guard; the Dockerised API container (not used).
- **Owner actions remaining:** review the feature and decide on acceptance. The earlier "owner
  must run `make migrate`", "delete root files" and "decide on app-wide checks" items are done.

### 3 December 2026 — repository analyzer, code map and local review (ADRs 0013–0015)

- **Built (uncommitted):** a GitHub repository analyzer (ADR 0013) — public `github.com` links
  only, hardened shallow clone, rule-based facts, AI narrative through the existing provider (Off /
  connected / copy-and-paste). A code map (ADR 0014) using tree-sitter for Python, JS/TS, Go and
  Java, with quests, a quiz and server-side XP, and an explorer UI on React Flow
  (`@xyflow/react` 12.12.1). A local-folder deep-dive review for cloned private repositories
  (ADR 0015): rule-based findings (architecture, quality, security, operations; offline dependency
  hygiene), no overall score, code is never executed, AI opt-in per run, and Word, PowerPoint, PDF
  and Markdown review documents marked Confidential for local sources.
- **Migrations 0007–0010** (additive). At the time of this entry the real database was still at
  `d2856bc6441f`; it was migrated later the same day (see the "later" entry above).
- **Dependencies added:** backend tree-sitter 0.26.1, tree-sitter-python 0.25.0, -javascript 0.25.0,
  -typescript 0.23.2, -go 0.25.0, -java 0.23.5 (all MIT, vetted against PyPI on 3 December 2026);
  frontend `@xyflow/react` 12.12.1 (MIT, vetted against npm). `npm audit --omit=dev` reports 5
  pre-existing findings (cross-spawn, minimatch via shadcn and ts-morph), not in these packages.
- **Security review** by the read-only security-reviewer agent: 0 Critical, 1 High, 5 Medium, 7 Low.
  All were fixed with regression tests except two documented-only items: the personal path default
  in `docker-compose.projects.yml`, and the Dockerfile binding 0.0.0.0 while compose maps
  127.0.0.1. **Residual risk at that time:** the rest of the API was exposed to localhost CSRF and
  DNS-rebinding; the owner later decided to apply the checks app-wide (see the "later" entry).
- **Verified at that point (`make test`, `make check`, 3 December 2026):** backend 496 passed;
  frontend 148 passed in 14 files; ruff, ruff format, eslint and tsc clean. `make e2e` was **not**
  run. (Superseded counts: backend 2,108 in the "later" entry.)
- **Live smoke test (3 December 2026)** on a throwaway database `dgs_smoke` on port 8011, since
  removed; the owner's database and port 8010 were untouched. All migrations applied from empty to
  head; a real `git clone` of github.com/octocat/Hello-World completed (commit 7fd1a60, work folder
  emptied); a local-folder review of this repository completed (358 files; 2,468 graph nodes, 4,513
  edges; 21 findings: 0 critical, 6 high, 8 medium, 7 low; 4 quests, 20 quiz questions); forged Host
  returned 403, text/plain POST 415, foreign Origin 403; XP could not be forged; Word (17 tables),
  PowerPoint (15 slides), PDF and Markdown exports were generated; the Confidential marking and
  "vulnerability lookup not performed" were present; the project's database password and the local
  path did not appear in any output. Run with AI off only; AI modes were tested with fakes, not a
  real model.
- **Not verified at that point (browser and web container since checked; see the "later" entry for
  the current list):** the UI in a browser; containers and compose; `make e2e`; Word and PowerPoint
  files were reopened with python-docx and python-pptx but not opened in Office; AI modes against
  a real Ollama or remote service; performance on large repositories.
- **Owner actions at that point:** run `make migrate`, delete the root files, check the feature in
  a browser, decide on app-wide request checks — the first, second and fourth are now done.
- ADRs 0013–0015 are Accepted as decisions; the running feature is not yet accepted.

### 2 December 2026 — Claude configuration split into layers (ADR 0012)

- `CLAUDE.md` (49,908 B, loaded every session) becomes `.claude/CLAUDE.md` (about 8 KB). The Master
  Standard and the product brief were moved verbatim, by line range, into `.claude/governance/`,
  `processes/`, `skills/` and `vision/`; `ROUTER.md` maps each task type to the only documents,
  skill and agent it needs. Five agents (sonnet/haiku) and seven skills were added. Brief phases
  0–9 are archived. Byte-identical pre-split copies are in `.claude/history/archive/`.
- Root `CLAUDE.md`, `prompt.md` and the duplicate `standard_prompt.md` were to be removed from the
  root (done on 3 December 2026); README and `docs/PRODUCT_REQUIREMENTS.md` links updated. No application code changed.
- Verified by script: every original non-blank line appears exactly once; links resolve; no
  `@imports`. Loading behaviour in a fresh session is not yet observed. Left uncommitted.

### 25 November 2026 (later) — browser extension for AI tools, cleaner reports

- Embedding ChatGPT/Claude/Gemini/Copilot in the app was checked and is blocked by the sites
  (`X-Frame-Options` / `frame-ancestors`); consumer chat history has no API. Built instead the
  **Keep to DGS** extension (`extension/`, ADR 0011): Keep tick boxes, Keep selection, Keep code
  and **Add to file** (preview → write). New token-protected `/api/clips` and file preview/write
  endpoints; writes are off by default, confined to the connected folder, refuse secrets, `.git`,
  dependency folders, symlink escapes and files changed since the preview, and are atomic.
  Administration gains a Browser extension section.
- Reports rewritten for readability: At a glance summary, one heading per project, plain lines,
  status changes collapsed (first → last), new tasks counted (listed in technical format),
  milestones only when they moved or are due, weekend work dated Monday, empty sections replaced by
  one closing line. The composer opens a formatted Preview (new `MarkdownView`) with an Edit tab;
  Word/PDF/slides use the same structure.
- Verified: the real extension loaded in Chromium against a stand-in ChatGPT page (Keep → note;
  Add to file → preview → file written; existing file shows the diff). Not yet tried on the live
  sites while signed in — selectors may need adjusting there.
- Tests: 142 backend, 27 frontend, 11 end-to-end — all passing.

### 25 November 2026 — project tracker import, projects folder and discovery

- New **Tracker** tab: reads the newest `docs/project-management/PROGRESS-AND-PLAN-*.md` and proposes
  work done per working day, milestone status (Verified/In progress/Not started), milestones M2–Mk
  and planned to-do tasks. Weekend work counts on the following Monday. Every item can be edited
  (title, status, progress, milestone, workstream, dates) before approval; approve per item, per
  day/section or all (new `approve-batch`). Nothing changes without approval (ADR 0002). ADR 0010.
- Matching is conservative after testing on the real AI Risk tracker: ID or near-identical title
  only; "ISSUE-x logged" never closes ISSUE-x; loose overlaps are flagged "possibly the same as…";
  planned work on an open task proposes its day or a reschedule.
- Projects folder (`PROJECTS_ROOT`, Administration) set to `MY RESEARCH & WORK/Projects` and created;
  **Discover projects** and **Start a new project** (writes only a new folder with a tracker and
  CLAUDE.md, never overwriting). Migration 0006 (`tracker_entries`, tracker fields, milestone
  suggestions). Dev-server overlay fix from 23 November is in `next.config.ts`.
- Real data: AI Risk tracker read with no warnings (6 milestones, 56 tasks, 2 scheduling updates,
  6 daily work logs proposed). The other two projects have no tracker yet.
- Tests: 120 backend, 24 frontend, 10 end-to-end — all passing.

### 23 November 2026 — dev overlay fix

- Fixed: every page showed a dev-only “Could not validate `instant`” overlay. Pages deliberately
  render in the browser only (`BrowserOnly` in `app-shell.tsx`), which Next 16's implicit
  instant-navigation check cannot prerender. `next.config.ts` now sets
  `experimental.instantInsights.validationLevel: "manual-warning"`, so only segments that export
  `instant` are validated. Production builds were never affected.
- Verified: all ten main routes load in `next dev` with no errors; type-check passes.

### 21 November 2026 (fifth session) — policy-safe local Claude sync

- Claude Code progress now comes from progress files already in each connected folder, read
  locally and read-only (ADR 0009). No Claude Code configuration is touched and nothing is sent
  anywhere; the MCP/hooks route is optional, behind a policy warning, with task sharing off.
- Git sync scoped to the connected subfolder (it previously showed the whole repository).
- Fixed: “not started” read as progress; README prose changing a status; duplicate-event error
  when re-reading files.
- Real folders: 38 progress files (AI Risk Assessment Toolkit), 86 (Agent Evaluation Harness).
- Tests: 102 backend, 21 frontend, 9 end-to-end — all passing.

### 21 November 2026 (fourth session) — seeded projects, privacy and Claude Code sync

- Seeded three real projects from their own records (git-ignored specs, `make seed-projects`);
  individuals' names masked as roles, with your later edits preserved.
- Claude Code integration researched against the official docs (ADR 0008): MCP server and hooks,
  no transcript parsing; read-only connected folders with git sync and auto-sync.
- Privacy rules (names → roles) applied to Claude reports, commits, AI prompts and exports.
- Tests: 99 backend, 21 frontend, 9 end-to-end; MCP server verified over stdio; hook command
  verified with a Stop payload.

### 21 November 2026 (third session) — Phase 8 AI assistant and stakeholder exports

- AI provider layer with three no-new-cost modes (off / OpenAI-compatible service / copy-and-paste)
  and presets for Ollama, LM Studio, organisation/Azure, Gemini, Groq and OpenRouter (ADR 0007).
- Assistant page (Ask, Write, Notes → tasks, New project from an idea, Research draft) and AI in
  context: subtask suggestions, voice-note AI outputs and suggestions, report executive summaries.
- Exports to Word, PDF and PowerPoint for reports, project status updates, briefs, full project
  reports and knowledge items (visually checked).
- Tests: 90 backend (AI against a fake OpenAI-compatible server), 21 frontend, 8 end-to-end.
- Fixed along the way: 4:3 slide layout on 16:9 decks; assistant suggestions not disappearing
  after approval; a render-time mutation flagged by the React lint rules.

### 21 November 2026 (second session) — Phases 6, 7 and voice (9)

Delivered:
- 17 new tables (migration 0002) and 35 new endpoint paths (87 in total).
- **Knowledge & Research**: one table with category templates (ADR 0004), verification status,
  versions and restore, origin/reuse/related project links, task links, evidence/supersedes
  relations, promotion from work logs, global search across all record types (⌘K).
- **Methodologies & Playbooks**: stages/activities/deliverables with classifications, versions,
  publish/deprecate/duplicate/archive, adoption (whole or selected stages) that creates milestones
  and tasks without duplicates, per-project deliverable tracking, create-from-project, and 13
  seeded starter methodologies (`make seed`).
- **Documents & Artefacts**: registered folders, read-only scanning and indexing, text previews,
  links and notes, task links; strict path confinement and secret filtering (ADR 0005).
- **Voice & Writing**: in-browser recorder, optional local Whisper (verified with real speech),
  delete-after-transcription retention, deterministic writing tools, rule-based suggestions with
  duplicate detection and approve/reject/defer review; AI-only outputs refused, not faked (ADR 0006).
- Task panel shows linked knowledge and documents; project workspace gains Methodology and
  Library tabs; “Save to knowledge” on recorded decisions and research.
- Tests: 75 backend, 21 frontend component, 5 end-to-end — all passing.
- Fixed along the way: speech sentence splitting for lower-case transcripts; PyAV/faster-whisper
  incompatibility (pinned `av<16`); a Next.js page-export mistake caught before the build.

### 21 November 2026 — Phases 0–5

Environment found: empty folder containing only the brief (`prompt.md`). Node 26, uv with
Python 3.12–3.15, Docker 29, a password-protected local PostgreSQL 18 on 5432, and other local
projects occupying ports 3000 and 8000.

Delivered:
- Monorepo structure, Docker Compose PostgreSQL 17 (port 5433, persistent volume, localhost-only).
- Backend: FastAPI + SQLAlchemy 2 + Alembic; 11 tables; 52 endpoints; weighted, explained
  progress; task rules (status/progress independence, no auto-completion, cycle-safe hierarchy
  and dependencies, history); planner; plan checks; work logs; deterministic reports; dashboard;
  health and admin.
- Frontend: Next.js 16 (Cache Components) + Tailwind 4 + shadcn/ui (Radix) + TanStack Query;
  design tokens; app shell; dashboard; projects; project workspace (overview, board, backlog,
  milestones, workstreams, plan check, decisions and updates, activity, reports); My Tasks
  (list/board); planner (day/week/month with drag-and-drop scheduling); milestones; reports;
  administration; honest placeholders for later modules.
- Tests: 41 backend, 15 frontend component, 2 Playwright end-to-end — all passing.
- Security hardening: all services bound to localhost after finding the web server and database
  exposed on the LAN by default.

## Next steps

**Set up a model** — install Ollama and pull a model (or configure the organisation service),
then use *Test connection* in Administration.

**Claude Code progress** — nothing to set up: keep working with Claude in a connected folder and
review the suggestions. Direct Claude tools stay optional, subject to organisational policy.

## Backlog and known limitations

- Delivery planning: automatic distribution of tasks across a project's target period (manual
  scheduling and checks work today).
- Configurable task statuses (fixed six today; stages are already configurable).
- Workstream reordering in the UI (positions exist in the API).
- Task dependencies across projects are allowed by the API but only same-project tasks are
  offered in the UI.
- Recurring tasks, time tracking per session, calendar/timeline (Gantt) view.
- Automated accessibility (axe) and responsive-layout tests; CI pipeline; dependency scanning.
- Knowledge: Markdown rendering (content is shown as plain text today); attachments.
- Documents: automatic re-scan; full-text search inside indexed files.
- Voice: speaker labels; more British-spelling rules; streaming transcription.
- AI: streaming answers; saving Assistant conversations; AI-assisted delivery planning (distribute
  tasks over the target period); semantic search over knowledge (embeddings).
- Exports: branded templates (logo, organisation colours); charts in status decks.

## Session log: 27 Nov 2026 (reports, Docker, project sync)

Implemented and tested (backend 148 tests, lint clean; no end-to-end run):
- Docker: web app and database in Compose; the API runs on the Mac under a launch agent
  (`com.dgs.workspace-api`) so it can read project folders. See `DEVELOPMENT_SETUP.md`.
- Reports: daily and weekly "Built and changed" section, at most two lines per project per day,
  from `day_notes.py` (the project's daily reports, then `PROJECT_CHANGELOG.md`/`CHANGELOG.md`
  dated headings, then `.claude/history/worklog` titles) falling back to commits and edited files.
- Refresh tracker now syncs the folder first (commits and uncommitted edits since the last sync).
- Tracker reader also understands a "Phase | Status | Evidence" table and a work table under a
  dated heading such as "Daily activity (2026-11-27)". Suggestions still need your review.
- Known: repositories with no commits fail to sync; folders that are not git repositories only
  record edits made after they were connected; the monthly report is unchanged.
