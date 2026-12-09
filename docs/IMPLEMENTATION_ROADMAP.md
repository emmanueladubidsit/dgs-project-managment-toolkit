# Implementation roadmap

Last updated: **8 December 2026**. Update this file at the end of every working session.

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

### 9 December 2026 — ADR 0023 slice 3 and ADR 0020 slice 3, detector gap, browser check

- **Built:** migration 0016 (`design_analyses`, `design_finding_waivers`; applied to the real database after `make backup`), saved analyses with accepted findings, comparison and Word/PDF/PowerPoint/Markdown export; `POST /api/standards/progress` with a Progress section on `/standards`; the client-object detection gap fixed (2 new tests).
- **Verified:** full backend suite exit 0; frontend 399 passed, 15 skipped, eslint and tsc clean; `e2e/system-design.spec.ts` 2 passed in headless Chromium against the rebuilt web container and the restarted API; the e2e project and folder were removed afterwards.
- **Not done / owner:** GitHub branch protection, secret scanning, LICENSE and `make hooks` remain owner actions; ClamAV still not installed (nothing external fetched); exports not opened in Office or a PDF viewer; `make e2e` as a whole (other specs) not run; detection accuracy is unmeasured beyond synthetic repositories.

### 9 December 2026 — ADR 0023 slice 2 (system design report page, diagram, trade-offs)

- **Built:** `tradeoffs.py`, `diagram.py`, `POST /api/system-design/analyse`, the `/system-design` page, a lazy React Flow diagram with a text list alternative, owner constraint fields and a navigation entry. 30 backend and 15 frontend tests for slices 1 and 2; frontend suite 392 passed, 15 skipped; lint, type check and production build clean.
- **Not done:** nothing checked in a browser; ClamAV still not installed (no external code fetched); persistence, waivers, comparison and exports are slice 3. The detector misses calls made through a client object.

### 9 December 2026 — ADR 0023 slice 1 (system design model and checklist)

- **Accepted; slice 1 built:** the owner answered yes to all four questions. New `backend/app/services/system_design/` (rules, detection, checklist, availability arithmetic, `analyse`), `docs/SYSTEM_DESIGN_RULES.md` (generated), `backend/tests/test_system_design.py` (25 tests on synthetic repositories). Run on this repository as a check: it found a single Postgres container, in-memory state, unversioned endpoints and no metrics, but missed outbound calls through a client object. Two false positives found and fixed. No endpoint, page or migration yet (slices 2 and 3).
- **Not done:** ClamAV install was refused by the permission classifier, so the external-fetch scan gate is not usable yet; nothing external was cloned. Nothing verified in a browser.

### 9 December 2026 — ADR 0023 proposed (system design analysis)

- **Proposed, nothing built:** the owner asked for design analysis from a repository or local app, drawing on a video and seven public resources. Only web page text was read (the video could not be watched; nothing was cloned). `docs/DECISIONS/0023-system-design-analysis.md` (Status: Proposed) records a critique of what to add and what to leave out, a rule-based architecture model with Stated/Inferred/Unknown labels, a checklist from the video chapters, findings with verdicts and waivers, three slices, and a security gate (isolated fetch, malware scan before opening, never execute). No malware scanner is installed; installing ClamAV awaits owner approval. Four questions are open.

### 9 December 2026 — ADR 0022 slice 3, frontend (review evidence panel and downloads)

- **Built (front end only; backend, migration and dependencies unchanged):** `frontend/src/components/ai-register-evidence.tsx` (the Repository review evidence panel and a shared download control), types, hooks and filename helpers in `lib/ai-governance-register.ts`, the panel and a Download assessment section on `ai-register-use.tsx`, and a Download register summary section on `ai-register.tsx`. Downloads reuse the existing `saveBlob` helper from `lib/design-word.ts`.
- **Tests:** 13 new tests in `ai-register.test.tsx` (mocked requests). Full frontend suite: 25 files, 377 passed, 15 skipped (the known ai-governance content tests), 0 failed. `npm run lint`, `npm run typecheck` and `make check` clean. Backend tests not run this session.
- **Judgement calls:** linking is offered from the existing repository analyses list (finished reviews only) and saves immediately by PATCH, so it is disabled while there are unsaved changes; the apply request has no automatic retry; the download uses plain `fetch` because the response is a file; the filename comes from Content-Disposition with a fallback.
- **Not done / unverified:** not viewed in a browser (no visual, keyboard or screen-reader check; high-contrast theme and comfortable density not inspected); the downloads and the evidence panel were not tried against the live API; opening the downloaded files in Word, PDF or PowerPoint viewers was not checked; not committed.

### 9 December 2026 — ADR 0022 slice 3, backend (review evidence and exports)

- **Built (backend only; no migration, no dependency, no frontend):** `services/ai_governance/evidence.py` (rule-id families mapped to dimensions, suggestions only), `services/ai_governance/documents.py` (Markdown for one assessment and for the register, rendered by the existing export service), and four routes in `api/ai_governance.py`: `GET /uses/{id}/review-evidence`, `POST /uses/{id}/review-evidence/apply`, `GET /uses/{id}/export` and `GET /export` (`format` docx default, pdf, pptx, md). Evidence appends to a reason ("From repository review, <date>"), never overwrites, sets the label to `verified_fact` only from `unresolved`, never changes a score, and recomputes the tier.
- **Tests:** `tests/test_ai_governance_evidence.py`, 32 new tests (96 passed together with `test_ai_governance.py`). A full backend session re-run by the lead on 9 December 2026 exited 0 with 3,468 progress dots counted from the output, no F, E or skip characters (the project's pytest settings print no summary line). `ruff check`, `ruff format` and `make check` clean.
- **Judgement calls:** a suggestion is one per family (eleven) rather than per finding; apply skips (and reports) a suggestion whose dimension is not yet scored instead of failing the batch; "the use's last assessment" for staleness is the use's last change; PDF and PowerPoint come free from the same render call, so they are offered too; the 'no review' response is `409 review_not_ready` and 'not linked' is `409 no_repository_link`.
- **Not done / unverified:** no frontend; exports read back with python-docx only, not opened in Word or PowerPoint; no end-to-end test; owner acceptance outstanding.

### 8 December 2026 — ADR 0022 slice 2, frontend (AI use register)

- **Built (front end only; backend, migration and dependencies unchanged):** `frontend/src/lib/ai-governance-register.ts` (API types, query keys, TanStack Query hooks, live scoring preview and draft helpers), `components/ai-register.tsx` (list, summary strip, new use, workspace templates with Keep and Discard), `components/ai-register-use.tsx` (assessment, decisions, delete), routes `/ai-governance/register` and `/ai-governance/register/[id]`, and section navigation (Library, Register, Credits with `aria-current`) in `components/ai-governance.tsx`. The assessment page covers name, description, kind, linked project, capability class, six autonomy levels with named human roles and the scale note, ten dimensions with score guide, evidence label and reason, live "N of 10" counter, the tier readout ("Incomplete: N to score" until all ten are scored), drivers, required controls, weak-evidence list, guardrail and override checklists, explicit save with an unsaved-changes warning and server errors beside fields. Decisions are append-only (no edit or delete controls), with a clear message for 409 `use_incomplete`.
- **Tests:** `ai-register.test.tsx`, 23 new tests. Full frontend suite: 25 files, 348 passed, 15 skipped, 0 failed. `npm run lint`, `npm run typecheck` and `make check` clean. Backend not run this session.
- **Judgement calls:** native selects, radios and checkboxes are used for scoring controls (keyboard operable and testable); the live tier is a client preview of the server's rules, labelled as a preview when there are unsaved changes, and the saved tier is shown beside it; a template's Keep saves name, description, kind and capability class only (the suggested autonomy level is shown, not applied); the unsaved-changes warning uses the browser's `beforeunload`, so in-app navigation is not intercepted.
- **Not done / unverified:** not viewed in a real browser (no visual check, no keyboard walk-through, high-contrast theme not inspected on these pages); library links rely on the browser opening the matching collapsed entry from the `#` anchor; decision date fields use the browser's date input; no end-to-end test; slice 3 not started.

### 8 December 2026 — ADR 0022 slice 2, backend (AI use register)

- **Built (backend only; the front end of slice 2 is not started):** migration 0015 (`f1c3e5a7b924`, additive: `ai_uses`, `ai_use_decisions`), models `app/models/ai_governance.py`, service `app/services/ai_governance/` (`reference.py`, `scoring.py`, `starters.py`) and API `app/api/ai_governance.py` under `/api/ai-governance` (reference, uses CRUD with confirm-to-delete, append-only decisions, summary, starters). Ten dimensions with a guide per score, bands Low 10 to 20 (the playbook states 12 to 20; 10 is the true minimum), Moderate 21 to 30, High 31 to 40, Very high 41 to 50, an `incomplete` tier when any dimension is unscored, weak-evidence counting, a workspace-own six-level autonomy scale with seven guardrails and four override controls (labelled as not copied from the playbook).
- **Tests:** `test_ai_governance.py`, 64 tests (listed in `TESTING_STRATEGY.md`), all passing. `ruff check` and `ruff format` clean, `make check` clean. One full backend session: 3,417 passed in 234.74 s. Migration 0015 tested up, down, up with `alembic check`, against `dgs_workspace_test` only; the real database was not touched and `make migrate` was not run.
- **Judgement calls:** the tier and total are stored on the use and recomputed on every create and patch; status is `assessed` only when all ten are scored and the capability class and autonomy level are set; starters carry a `suggested_autonomy_level` but leave the real `autonomy_level` empty, so the owner sets it; the summary counts each use once by its latest decision, and an overdue review means the latest decision's review date has passed.
- **Not done / unverified:** no front end; the register is advisory and enforces nothing in the AI features it describes; no concurrency testing; the guide, level, guardrail and control wording is new and has not been reviewed by the owner; slice 3 (repository-review link, export) not started.

### 8 December 2026 — ADR 0022 slice 1 (AI governance reference library, Credits, section options)

- **Built (front end only; no backend, migration or dependency):** `frontend/src/content/ai-governance/` (`types.ts`, `entries.ts`, `library.ts`, `options.ts`), `frontend/src/components/ai-governance.tsx`, pages `/ai-governance` and `/ai-governance/credits` with a layout and a scoped stylesheet (`app/ai-governance/ai-governance.css`), and an "AI governance" entry in the Knowledge navigation group. Fifteen entries (14 playbook chapters and a directory of related public projects), each a summary in our own words with attribution, source, licence, version and date read; search, group and level filters, contents list, "N of M entries" counter, expand and collapse; Theme (default or high contrast) and Density (standard or comfortable) options for this section only, remembered in `localStorage`; stronger 3px focus ring and reduced-motion handling inside the section.
- **Tests:** 41 new frontend tests (`content.test.ts`, `ai-governance.test.tsx`). Full frontend suite at the time: 340 tests counted in 24 files, of which 15 were skipped (the copied-text check skips when its source extracts are absent), so 325 passed (corrected on 8 December 2026). `npm run lint` and `npm run typecheck` clean; `make check` clean (ruff, lint, typecheck, workspace check, rules reference). Backend not touched and not run.
- **Judgement calls:** two playbook chapters (oversight controls, verifying AI-assisted work) came through the text extract nearly empty, so their entries describe only what was available and say so; the high-contrast theme is always light (it sets `color-scheme: light` inside the section); the directory entry lists projects and links to the launchpad only, with no licences stated.
- **Not done / unverified:** not viewed in a browser (no visual or screen-reader check, no `next build`); contrast is computed from the tokens, not measured on the rendered page; Figtree is not downloaded (pending asset step); the no-verbatim test needs `/tmp/study_text` and is skipped otherwise; slices 2 and 3 not started; not committed.

### 8 December 2026 — ADR 0022 accepted (AI governance register and reference library)

- **Accepted; slice 1 started:** the owner asked to learn from two public playbooks (AI Capability Governance, Public Good Works) and adopt their design, methodology and knowledge. Both were read on the web and in throw-away clones that were deleted; nothing was copied. Licences checked (code MIT, text CC BY 4.0). `docs/DECISIONS/0022-ai-governance-register-and-reference-library.md` (Status: Proposed) proposes an AI use register with criticality scoring and decision records, a curated attributed reference library, and a scoped design adoption (high-contrast theme, density, focus ring, progress counters), in three slices. Awaiting owner approval and three answers.
- Slice 2 of ADR 0020 (standards adoption): backend and frontend implemented on main; awaiting owner acceptance.

### 7 December 2026 — ADR 0021 collaboration rules and protected main

- **Built:** `scripts/contribution_guard.py` (never-commit and owner-only path rules, new-module detection, owners read from `.claude/OWNERS`), git hooks (`scripts/git-hooks/`, `make hooks`, `make guard`), Claude Code `.claude/settings.json` (deny and ask rules) with a fail-closed `.claude/hooks/guard.py`, `.github/` (CODEOWNERS, pull request template, feature-suggestion issue form, *Contribution guard* workflow), `.gitignore` additions (virtualenvs, keys, personal Claude state), `CONTRIBUTING.md`, `SECURITY.md`, `.editorconfig`, `.claude/governance/collaboration.md`, and a portable copy-paste guide `.claude/guides/standard-setup.md`. Router rows added.
- **Tests:** `backend/tests/test_contribution_guard.py` passes (40 tests). The guard hook blocked one of my own commands during the work, which showed it is live; I fixed it so it only looks at real git commands, not quoted text or here-documents. After the final change: `make check` clean and one full backend session exited 0 with every progress character a dot (3,196 tests counted from the progress output). `ask` rules for git commit and push were removed so the owner is not prompted on every commit; the hook still stops contributors.
- **Not done / owner actions:** GitHub branch protection (settings listed in `collaboration.md` section 6), secret scanning and push protection, and a `LICENSE` choice are not applied; the CI workflow has not run on GitHub; Claude's `ask`/`deny` rule syntax has not been tried in a fresh session. `.claude/` and internal documents remain committed for the owner; contributors cannot change them.

### 8 December 2026 — ADR 0020 slice 2 frontend (apply and undo on /standards)

- **Built:** the previously disabled Apply area is now an Apply panel (`frontend/src/components/standards.tsx`): it states the exact new folder, file count, pointer files added only if absent, no existing file changed, git untouched and undo available; needs a ticked confirmation; sends the preview token, `confirm: true` and exactly the previewed options; a double click sends one request. A changed choice keeps the preview visible but marks it stale and disables Apply; `confirmation_invalid` does the same. Every documented error has its own plain message and takes focus. The success panel lists written and skipped files, the handover sentence with Copy, and a not-committed reminder. A new "Undo a standards folder" section has its own confirmation and shows removed, kept, missing and folder removed or kept. `frontend/src/lib/standards.ts` gained the types, error tables and `useApply` / `useUndo` (no retry). `/standards` page text updated. Docs: `USER_GUIDE.md` 14c, `README.md`, `TESTING_STRATEGY.md`, ADR 0020 Implementation line.
- **Tests:** frontend `npm test` 364 passed, 15 skipped (the known ai-governance content tests), 0 failed; `standards.test.tsx` 30 of those; `npm run lint` and `npm run typecheck` clean; `make check` 0 errors, 0 warnings. All with mocked requests.
- **Judgement calls:** a stale preview stays on screen (marked) instead of vanishing, so the reason Apply is disabled is visible; changing the source or agent targets still removes it. Undo uses the folder name typed in the page and is offered whenever a review is open.
- **Not done / unverified:** not viewed in a browser (no visual or screen-reader check); apply and undo never tried against a real project or the live API; the web container was not rebuilt; slice 3 not started; not committed.

### 8 December 2026 — ADR 0020 slice 2 backend (apply, manifest, undo)

- **Built:** `backend/app/services/standards_adoption/apply.py` (the first and only write path into a project), `POST /api/standards/apply` and `/undo` in `backend/app/api/standards.py`, and one small option on slice 1's `build_preview` (`assume_pointers_absent`, used only so a pointer file that appeared after the preview is skipped rather than invalidating the token). Apply rebuilds the preview on the server, verifies the confirmation token, writes into a temporary sibling folder with exclusive no-follow creation, then renames it into place; pointer files only if ticked and absent; manifest written last; per-project lock; a structured audit log line (no contents; there is no audit table). Undo removes only files whose hash still matches a validated manifest. Docs: `API_DESIGN.md`, `SECURITY_AND_PRIVACY.md`, `TESTING_STRATEGY.md`, ADR 0020 Implementation line.
- **Tests:** `test_standards_apply.py` (56 tests, listed in `TESTING_STRATEGY.md`). `ruff check` and `ruff format` clean; one full backend session exited 0 with every progress character a dot (3,278 tests counted from the progress output). Frontend not touched and not run.
- **Not done:** the `/standards` page does not yet call apply or undo (slice 2 frontend); slice 3. Not verified: behaviour on a case-sensitive filesystem or on Windows; a real project (tests use synthetic folders only); the rename-race window noted in `SECURITY_AND_PRIVACY.md`. A project connected through a symbolic link is written at its resolved real path, not refused.

### 7 December 2026 — ADR 0020 slice 1 (standards adoption: review, recommend, preview; read-only)

- **Built:** `backend/app/services/standards_adoption/` (stack detection, deterministic recommendations, safe text handling, templates for the standards folder, preview with a confirmation token, source validation like local analyses), `backend/app/api/standards.py` (`/api/standards/recommend` and `/api/standards/preview`), and the `/standards` page (`components/standards.tsx`, `lib/standards.ts`, navigation entry). The page states that applying is not available yet. **Nothing is written to a project**: a search of the new service and API finds no write, directory-creation, rename, delete or subprocess call, and tests compare the project folder before and after.
- **Tests:** `test_standards_adoption.py` (50 test functions) and `test_standards_api.py` (20); frontend `standards.test.tsx`. The implementing agent ended on an API timeout before its final checks and before writing the documentation, so the lead verified afterwards (7 December 2026): `ruff check` and `ruff format` clean; frontend 299 tests passed (22 files), lint and typecheck clean; one full backend session exited 0 with every progress character a dot (3,156 tests counted from the progress output). `make e2e` and a browser check were not run; the running web container does not yet include this page.
- **Not done:** slice 2 (apply, manifest, undo) and slice 3 (re-review and progress); the recommendation rules have only synthetic test coverage, not real projects.

### 7 December 2026 — ADR 0020 accepted (project standards adoption)

- **Accepted 7 December 2026; slice 1 started:** the owner asked for a feature that reviews a connected project, recommends changes, and after approval creates a purposely named folder holding agent instructions and standards so Claude or another agent can clean up the code tree. `docs/DECISIONS/0020-project-standards-adoption.md` (Status: Proposed) records the design: one new folder only, preview and explicit approval, hash manifest and undo, no git changes, the agent (not the app) performs the restructuring. It amends ADR 0005 with a narrow write exception, so it awaits owner approval; three open questions are listed in the ADR.

### 7 December 2026 — ADR 0019 increment D (rule quality: labelled corpus and generated rules reference)

- **Built:** a corpus of 160 synthetic repositories (`backend/tests/review_corpus.py`, generated into temporary folders, no third-party code) with positive and negative fixtures for the 66 registered rules; `backend/tests/test_review_corpus.py` measures precision and recall per rule and fails when a gating rule is below 97 %, or a rule has no fixture; `scripts/gen_rules_reference.py` writes the rule tables in `docs/REPO_REVIEW_RULES.md` from the registry (`rules.py` now also holds `META` and `TIER_NOTES`); `make rules-reference`, `make corpus-metrics`, and `--check` inside `make check`.
- **What the corpus found:** two gating rules reported documents as credential stores because they judge by file name only (`security.credential_file_present`, `agent_setup.sensitive_file_in_agent_config`). Both were demoted to provisional, with the reason recorded in `TIER_NOTES` and shown in the reference. In addition, a skill named "deploy" under `.claude/` was being counted as deployment configuration by `operations.no_deployment_config`; `operations.py` now excludes agent folders.
- **Tests:** the implementing agent ended on an API timeout before reporting, so the lead ran everything afterwards (7 December 2026): `ruff check` and `ruff format` clean, `gen_rules_reference.py --check` up to date, the four review test files passed (199 tests), then one full backend session exited 0 with every progress character a dot (3,009 tests counted from the progress output; no summary line was printed). `make e2e` was not run.
- **Limits:** the corpus is synthetic and small, so its precision figures bound the rules on invented cases only; real-world precision is still unknown until the owner reviews real findings.

### 5 December 2026 — ADR 0019 increment B (AI-agent setup review, a fifth review category)

- **Built:** category `agent_setup` (backend `CATEGORIES`, review summary, Word/PowerPoint/Markdown documents, frontend label, count and filter); detection of Claude Code (CLAUDE.md, `.claude/` agents, skills, commands, rules, settings, hooks; `.claude-plugin/`, `plugin-schema.json`, `.mcp.json`), Cursor, Windsurf, Cline, Copilot, Gemini CLI and `AGENTS.md`/Codex (`review/agent_graph.py`, one component graph); 22 deterministic rules in `review/agent_setup.py` and `review/agent_config.py`, all registered in `review/rules.py` with effect and tier (by effect and tier: 2 gating defects, 5 provisional defects, 5 gating policy items, 6 signals and 4 advice items; the list is in `docs/REPO_REVIEW_RULES.md`); a tooling panel in the Review tab; seven new thresholds (`AGENT_*`) stored with each review.
- **Decisions to check:** (1) Claude Code is evaluated fully; for Cursor, Windsurf, Cline, Copilot, Gemini and `AGENTS.md` only instruction files (and `.cursor/mcp.json`) are evaluated and their other files are reported as "detected, not evaluated" — the owner may want more tools covered; (2) a committed `.env` is reported by the existing `security.env_file_present`; the new rule `agent_setup.sensitive_file_in_agent_config` covers secret-looking files inside agent folders, because `.env` files are never opened (ADR 0005, 0015); (3) rules that read prose are signals (advisory), so "constraint stated but not enforced" and "deny contradicts instruction" never drive the verdict; (4) a hook script that does not exist is a gating defect (decidable), but nothing is reported missing when the file walk was cut short; (5) the token budget is size divided by four, not a tokeniser; (6) no migration and no new dependency.
- **Tests:** `backend/tests/test_agent_setup.py` and additions to `repo-review.test.tsx`, `repo-review.test.ts`, `test_review_docs.py` and the registry regex in `test_review_semantics.py`. The implementing agent could not run commands, so the lead ran them afterwards (6 December 2026): `ruff check --fix` corrected import ordering in 2 files and `ruff format` reformatted 4 files; then the full backend suite exited 0 with every test passing (2,998 tests counted from the progress output, a summary line was not printed), the frontend suite passed (285 tests, 21 files) and `make check` was clean. `make e2e` and a browser check were not run.
- **Not done (by scope):** D (rule quality, fixture corpus precision and recall, generated rules reference); the live app was not restarted; no real repository was reviewed, so the precision of the new rules is unknown.

### 5 December 2026 — ADR 0019 increment A (review semantics: effect, tier, verdict, waivers, re-review comparison)

- **Built:** a central rule registry (`review/rules.py`; `finding()` refuses an unregistered rule) giving every rule an effect and a tier; the stable finding key and the verdict (`review/verdict.py`); `repo_finding_waivers` and migration 0014 (revision `e8b0d2f4a379`, down_revision `d7a9c1e3f268`); waive and un-waive endpoints (`PUT`/`DELETE /api/repo-analyses/{id}/review/findings/{key}/waiver`); `verdict` and `comparison` in the review and the analysis detail; Word, PowerPoint and Markdown documents show the verdict, waived findings and a "Changes since the previous review" section; the Review tab shows the verdict, effect and tier chips, a waive dialog and a "Since the previous review" summary.
- **Decisions to check:** (1) a gating defect whose confidence is `approximate` gives REVIEW_REQUIRED, not FAIL, because defects cannot be waived and a text-pattern false positive would otherwise fail forever; (2) the key uses the first sorted evidence path, so it can change when that file is fixed (documented limit); (3) waivers are keyed by repository identity (GitHub URL, or a hash of the local path) and applied when the review is read, so reviews stored before this change are classified without migration; the verdict stored in the review JSON is as generated, and the API recomputes it with waivers.
- **Tests:** `backend/tests/test_review_semantics.py`, 20 tests (registry completeness, key, verdict, comparison, waiver API, documents, migration up/down/up and `alembic check` on `dgs_workspace_test`); frontend tests added to `repo-review.test.tsx`. Full backend suite: 2,896 passed in 161 s. Frontend: 280 passed (21 files). `make check` clean (ruff, eslint, tsc, workspace check 0 errors, 0 warnings). `make e2e` and a manual browser check were not run; the running API and web container were not restarted, so the live app does not have this change until they are.
- **Not done (by scope):** B (agent setup review) and D (rule quality and corpus).

### 5 December 2026 — ADR 0019 increment C (workspace self-check, `make doctor`, approval classifier)

- **Built:** `scripts/check_workspace.py` (links, router rows, agent and skill front matter, 8 KB always-loaded budget, prose-versus-enforced constraints, ADR/migration/roadmap drift; errors fail, drift is a warning with the real value) now runs in `make check`; `scripts/doctor.py` (`make doctor`, read-only: ports 3010/8010/5433, migrations at head, AI key *presence*, containers, backup age); `scripts/needs_approval.py` (`make approval`: reasons from the git diff, never blocks or approves); `make help`.
- **Agents:** `disallowedTools` added to `docs-updater` (`Bash`), `implementer` (`Bash(git commit:*)`, `Bash(git push:*)`) and `test-runner` (`Edit`, `Write`, `NotebookEdit`). Limit: `test-runner` keeps Bash, which can still write files through the shell; that cannot be enforced by a tool list. `session-end-report` description now starts "Use when …". These are owner-visible changes to `.claude/agents/*.md`, made under ADR 0019 C3, which the owner accepted.
- **Tests:** `backend/tests/test_workspace_check.py`, 18 tests (clean workspace, each error and warning kind, real workspace has no errors, approval triggers and quiet cases). Ran the new file only; the full suite was last run before these scripts (2,832 passed).
- **Result on this repository:** `check_workspace.py` 0 errors; the one warning (roadmap did not mention ADR 0019) is cleared by this entry. `make doctor`: all checks ok.
- **Not done:** ADR 0019 A, B and D; the Python script is not yet wired into CI (none exists).

### 5 December 2026 — slice 2c (frontend: pictures, Word, AI draft and revise) (ADR 0017)

- **Built (frontend only; no new dependency; no backend file changed):**
  - `lib/design-images.ts`, `lib/design-word.ts`, `lib/design-ai.ts` (API helpers, client checks, plain-language error
    messages, pin parsing, "where will this be sent" wording); `useAICall` gained an optional `onError` so a caller can show
    a refused AI reply in place (default behaviour unchanged).
  - `prototype-image.tsx`: the `image-ref` property (choose or drop, thumbnail from `/raw`, size details, Replace, Remove
    that only detaches, an explicit "Delete the picture file" with the 409 `image_in_use` explanation, alt guidance) and the
    start-page **Tidy unused pictures** action. Save errors for unknown or oversized pictures appear at the component or at
    the top. Document settings show page size, orientation and margins with a Word-only note.
  - `prototype-word.tsx`: options (editable or picture charts, export notes), download (GET for a kept, unchanged
    prototype; POST otherwise), the substitution and warning counts from the response headers, and the "See what changes
    in Word" dialog. `prototype-preview.tsx` now hosts it and a Feedback-mode hint; the iframe sandbox is unchanged.
  - `prototype-ai.tsx`: **Draft layout with AI** (start page and editor), **Revise with AI** with pin import, the
    "AI draft — awaiting review" banner, "assumed" outline markers and property notes, ten-item problem list with Try again,
    use/discard and one-step undo. Copy and paste mode uses the shared dialog.
- **Tests:** `npx vitest run` 270 passed in 21 files (new: `prototype-images.test.tsx` 18, `prototype-word.test.tsx` 8,
  `prototype-ai.test.tsx` 22; `prototypes.test.tsx` updated). `npx tsc --noEmit` and `npx eslint src` clean.
- **Live check** (throwaway Playwright script against `next dev` on port 3010 and the running API): created a prototype
  from a starter, uploaded a generated PNG into an image component and saw it in the sandboxed preview, downloaded Word
  for an unsaved and a kept prototype (valid zip, `.docx` name, docx content type, substitution header), opened the report
  dialog, ran a real AI draft through Groq (it returned a valid proposal this time), then deleted the document and its
  picture and confirmed nothing of mine remained. The only console error was the expected 415 from deliberately uploading
  a fake PNG. The web container `dgs-workspace-web` was stopped for this check and restarted afterwards; **it still holds the
  old build and must be rebuilt to show these changes.**
- **Not verified:** copy-and-paste mode against a real chat tool (mocks only); a live revise call; the live draft was only
  checked once and a stricter model may still return invalid layouts (that path is shown correctly in tests); opening any
  Word file in Microsoft Word; keyboard and screen-reader behaviour beyond labels and roles; `make e2e` was not run.
- **ADR 0017 is not marked complete.**

### 5 December 2026 — slice 2c (backend B: Word output, AI draft and revise) (ADR 0017)

- **Built (backend only; no frontend change, no new dependency, no migration):**
  - **Word renderer** (`services/design_render/docx.py`, `docx_xml.py`, `docx_check.py`): `render_docx(db, spec, theme)`
    returns the file and a report of substitutions and warnings. python-docx plus hand-built XML; theme-derived styles; one
    section per screen; header and footer with page numbers; all 31 component types mapped; text sanitised; a structure
    check (`check_docx`) runs on every export.
  - **Native charts** (`docx_chart.py`, `chart_image.py`): bar, line, pie and donut as editable Word charts (chart XML
    from python-pptx's writer, workbook from XlsxWriter, package parts built by hand). Option `charts=pictures`, and an
    automatic per-chart fallback to a Pillow picture with a data table and a warning.
  - **Routes** (`api/design_ai.py`, minimal edit in `api/design_documents.py`): `GET .../{id}/render?format=docx`,
    `POST /api/design-documents/render-docx`, `docx-report` routes, `GET /api/design-ai/status`,
    `POST /api/design-documents/draft` and `/revise`.
  - **AI draft and revise** (`services/design_document/ai_prompts.py`, `ai_draft.py`): compact registry-generated prompt
    (about 2,700 estimated tokens for a draft, inside Groq's free 8,000 per minute), untrusted-data delimiters, strict
    validation (422 `ai_invalid_spec` with paths), images refused, manual mode, locality and `service_label`, a `changes`
    diff on revise, audit through the existing `complete()` only.
- **AI follow-up (after live probing of Groq models, which returned structurally invalid specs and, on one model, a
  1,000 output-tokens-a-minute limit):** generated STRUCTURE RULES and one registry-checked example in the system prompt
  (about 2,000 tokens; a longest draft stays under 3,500); one automatic repair round when a JSON reply fails validation
  (`repaired`, `attempts` in the response; the spec is never edited by the server); a retry with a smaller reply limit on
  "Request too large" refusals, or a clear 503 when the limit is too small; connection test `max_tokens` 20 to 300 so
  reasoning models answer. Tests: 13 new in `test_design_ai.py`; the three touched test files (136 tests after the diagnosis fixes) pass.
  Live diagnosis on `openai/gpt-oss-120b` (a few hand calls): the model was not running out of tokens (finish reason
  `stop`, 560 to 830 completion tokens of which 30 to 46 hidden reasoning, prompt about 2,700); it sometimes wrote JSON
  with a stray bracket or put `assumptions` inside the spec. Fixes: the repair round now also covers unparseable JSON,
  `reasoning_effort: "low"` for `openai/gpt-oss*`, accurate "cut off" wording only when `finish_reason` is `length`, and a
  failed repair request is explained. JSON mode (`response_format`) is now requested for draft, revise and repair calls, with one retry without it on a 400, and the rules ask for the simplest page. Live results are recorded in the hand-off report, not as a guarantee: a real model
  can still fail some prompts.
- **Tests:** `tests/test_design_word.py` (59 tests) and `tests/test_design_ai.py` (about 45 tests, fake transport only) pass; the whole backend suite passed on 5 December 2026 (2,832 tests, 0 failed).
- **Not verified:** that Microsoft Word opens the files (the structure check, Quick Look and `textutil` read them; Word and
  LibreOffice were not available); a real LLM (the tests use a fake transport); a live Groq probe was not made.
- **Incident:** a pytest run of mine overlapped agent A's full run on `dgs_workspace_test`; both stalled on database locks.
  I stopped mine; A's run (process 78223) remained deadlocked and could not be cleared by me (termination was refused).
  A's suite results therefore need re-running once it is cleared.

### 5 December 2026 — slice 2c (backend A: images, spec changes, feedback pins) (ADR 0017)

- **Built (backend only; no frontend change):**
  - **Images:** model `DesignImage` and migration 0013 (`design_images`, nullable FK to `design_documents` with
    `ON DELETE CASCADE`, `mime` limited to PNG or JPEG); `services/design_document/images.py` (upload processing on top of
    ADR 0016's `image_safety`, then downscale to 1,600 px and our own PNG/JPEG re-encode, at most 2 MB; limits of 20
    pictures and 8 MB per document; attach on create/patch; copy on duplicate; `purge_orphan_images`; and the interface
    for the Word renderer, `get_image(db, id)` / `data_uri(record)`); API `api/design_images.py` (`POST /api/design-images`
    multipart, `GET .../{id}`, `GET .../{id}/raw`, `DELETE`, `POST .../purge`); purge also at start-up. The request guard
    accepts multipart on that one route only (tests added, the app-wide guard tests list it).
  - **Spec and registry:** `image` component is now an image (`image_id` of new kind `image-ref`, `alt` required unless
    `decorative`, `fit`, `width`, `caption`, placeholder when no picture is chosen); document settings `page_size`
    (A4/Letter), `orientation`, `margins` (narrow/normal/wide) with defaults; `GET /api/design-components` lists them.
  - **HTML renderer:** pictures embedded as data URIs (CSP unchanged), `<figure>`/`<img>` with alt or `alt=""` and
    `role="presentation"`, wireframe hides the picture, a missing picture renders the placeholder plus a warning;
    `render_html(spec, theme, images=None)` takes the loaded pictures; every component now carries `data-node` and
    `data-node-type`.
  - **Feedback pins** in the fixed runtime (controls-bar **Feedback** toggle, pins at the click position, comment box of
    up to 500 characters, list with edit/delete, **Copy feedback** with a text-box fallback and **Download feedback**
    as `feedback.json`, `sessionStorage` only, keyboard and aria-live support). The runtime grew from about 28 KB to
    about 44 KB (the ADR said "a few KB"; the whole set is still one dependency-free file, one hash).
- **Decisions made inside the brief (flag if you disagree):** pictures are flattened onto white (ADR 0016's reader does
  this, so transparency is lost; PNG logos keep sharp edges but not transparency); a picture can belong to one
  document only, so duplicating a document copies its pictures and saving a spec that uses another document's picture is
  refused; `DELETE` of a picture a document still uses is `409`; the purge removes any picture older than 24 hours that no
  spec refers to, including one removed from its document (slightly wider than "no document_id"); `preview` and `render`
  show a placeholder and a warning for a missing picture instead of failing, while saving refuses it; the existing
  `test_ai.py::test_disabled_by_default_explains_how_to_enable` fails only when `backend/.env` sets `AI_API_KEY` (it
  passes with `AI_API_KEY=` and is unrelated to this change).
- **Verified:** backend `pytest` over the whole suite: 2,640 passed and 1 failed
  (`test_ai.py::test_disabled_by_default_explains_how_to_enable`, which depends on `AI_API_KEY` in the local
  `backend/.env`, not on this change) while the Word and AI work of the parallel agent was still in progress; 45 new test
  functions belong to this slice (`test_design_images.py` 30, `test_design_document.py` 5, `test_design_render.py` 10; the
  guard tests gain parametrised cases for the new route). A later full re-run was blocked by a hung test session on `dgs_workspace_test`; after that session was stopped (with the owner's approval) the whole backend suite was run again: **2,832 passed, 0 failed** (5 December 2026). Three tests were corrected in that pass: the AI system prompt wording, an over-large revise test input, and the render-format test that still expected Word to be refused. The tests now ignore the AI settings in `backend/.env`. Migration 0013 up, down, up and `alembic check` on `dgs_workspace_test` only. Headless Chromium
  over `file://` (104 checks, 41 of them new for images and pins): the picture loads under the CSP, wireframe hides it,
  pins by mouse and by keyboard, button actions suppressed while pinning, editor focus trap and Esc, edit, delete and
  renumbering, the 500-character limit, `sessionStorage` across a reload, no toggle without the controls bar, Copy and
  Download export with the exact JSON shape, and inside a sandboxed `srcdoc` iframe (storage refused, clipboard
  unavailable, text-box fallback holds the JSON).
- **Not verified:** migration 0013 on the real `dgs_workspace` database (not run; the owner applies it with
  `make migrate` after `make backup`); Firefox, Safari, touch and screen readers for the pins; whether the clipboard
  works in the real sandboxed preview in the owner's browser (the fallback path is what was tested there); pins on
  content inside a scrolling container; the editor UI for pictures and pins (frontend, not built); uploading very large
  files through the web container; Word and AI draft work (agent B, separate entries).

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
