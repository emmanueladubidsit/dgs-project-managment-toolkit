# Product requirements

The full product brief is split under [`.claude/vision/`](../.claude/vision/README.md) (the original is archived at `.claude/history/archive/prompt.md.pre-split`). This document summarises the vision, the
MVP scope and the **verified** status of each acceptance criterion.

## Vision

A personal, local-first workspace that takes projects from ideation to maintenance and makes each
project easier than the last: *every discussion can become knowledge, every piece of knowledge an
artefact, every artefact can inform a task, every task contributes to a milestone, every
milestone to a project outcome.*

Principles: real working software over mock-ups; deterministic core that needs no AI; AI only as
reviewable suggestions; never invent progress, hours, commitments or facts; British English.

## Users

A single user (the owner) managing several engineering and research projects day to day.
Multi-user support is a future consideration, not an MVP requirement.

## MVP acceptance criteria — status

✅ verified by automated tests (and manual checks where noted) · ⏳ not yet built

### Project management
- ✅ Create a project · ✅ edit and archive · ✅ data persists after restarting the application
  (API and database restarted, record intact) · ✅ view status and progress.

### Task management
- ✅ Create tasks and subtasks · ✅ associate with projects, workstreams and milestones · ✅ set
  priority, status, dates and estimates · ✅ update progress · ✅ move through the Kanban board ·
  ✅ filter and search · ✅ record task updates (comments) · ✅ identify blocked and overdue tasks ·
  ✅ view task history · ✅ changes persist.

### Planning
- ✅ Plan tasks for a day and week · ✅ view upcoming deadlines · ✅ reschedule unfinished tasks
  (individually or carry-forward) · ✅ track milestones · ✅ see progress against objectives.

### Reporting
- ✅ Generate a daily report · ✅ generate a weekly report · ✅ reports reflect stored data only ·
  ✅ edit and copy reports (also download and save).

### Knowledge
- ✅ Create research and knowledge records · ✅ categorise them · ✅ associate with projects ·
  ✅ search previously captured knowledge (list search and global search) · ✅ create a reusable
  guide or template (and methodologies/playbooks, including from a past project).

### General usability
- ✅ Application starts · ✅ persistent database · ✅ frontend communicates with backend ·
  ✅ errors handled with clear messages · ✅ useful empty states · ✅ navigation works ·
  ✅ usable without an AI key · ✅ tested.

## Repository analyzer (post-MVP addition)

Decisions: [ADR 0013](DECISIONS/0013-github-repository-analyzer.md),
[0014](DECISIONS/0014-repository-code-map-and-explorer.md),
[0015](DECISIONS/0015-local-repository-review-and-review-documents.md). Nothing below is Accepted.
"Tests" means the automated suite on 3 December 2026 (backend 2,108, frontend 148); "Smoke" means the
one-off live smoke test that day (AI off, throwaway database); "Browser" means a headless
Chromium check against the real API the same day. Migrations 0007–0010 are applied to the owner's
database.

| Capability | Verification |
| --- | --- |
| Public github.com links only; hardened shallow clone | Verified by tests; real clone of octocat/Hello-World verified by live smoke test |
| Rule-based facts and findings (architecture, quality, security, operations; offline dependency hygiene; no overall score; code never executed) | Verified by tests; verified by live smoke test (local review of this repository) |
| Code map with tree-sitter (Python, JS/TS, Go, Java), quests, quiz, server-side XP | Verified by tests; verified by live smoke test (graph, quests, quiz; XP cannot be forged) |
| Word, PowerPoint, PDF and Markdown review documents, Confidential for local sources | Verified by tests; verified by live smoke test (files reopened with python-docx/python-pptx) |
| Host/Origin/content-type guards, now on the whole API (owner decision; documented exemptions for extension, voice and Claude event routes) | Verified by tests; forged Host/text/plain/foreign Origin rejected on the running API; real hook run and real extension not verified |
| AI narrative (Off / connected / copy-and-paste), opt-in per run | Verified by tests with fakes; not verified against a real model |
| Explorer UI (React Flow) in a browser | Verified in a real browser (headless) — Browser check; screen reader, dark theme/contrast not verified; two open visual issues (minimap overlap and no re-fit after expanding; detail panel omits edges lifted onto collapsed folders) |
| Documents opened in Word or PowerPoint | Not verified (Word file validity checked in the Browser check only, not in Office) |
| Dockerised web container | Verified up and serving /repo-analyzer (200) with API proxy working; Dockerised API container not used |
| `make e2e`, large-repository performance | Not verified |

Known gap: there is still no authentication; same-machine programs and browser extensions with host
permission can call the API.

## Assumptions made

- Weeks start on Monday (UK convention).
- “Progress against objectives” is shown as weighted project and milestone progress next to the
  written objectives; objectives are free text until a structured objectives model is needed.
- Decisions and research are captured as typed work logs until the knowledge module exists.
- Default ports 3010/8010/5433 avoid clashes with other local projects.
