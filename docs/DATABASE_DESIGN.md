# Database design

PostgreSQL 17 (Docker, port 5433). Schema managed by Alembic in `backend/migrations/`.
All primary keys are UUIDs; all tables carry `created_at`/`updated_at` (activity is append-only).
Enumerations are stored as strings with CHECK constraints rather than native PG enums so new
values need only a simple migration.

## Entities (implemented)

```
project_stages ─┐
                ▼
            projects ──┬──< workstreams
                       ├──< milestones >── (optional) workstream
                       ├──< tasks ──┬── workstream (SET NULL on delete)
                       │            ├── milestone  (SET NULL on delete)
                       │            ├── parent task (CASCADE) — subtasks
                       │            ├──< task_dependencies >── task   (task waits for depends_on)
                       │            ├──< task_comments
                       │            └──< task_activity (append-only history, JSONB diff)
                       ├──< work_logs (SET NULL on project/task delete)
                       └──< reports   (SET NULL)
plan_notes (period = day | week | month, period_start) — objectives, notes, available hours
```

| Table | Notes |
| --- | --- |
| `project_stages` | Configurable lifecycle stages, seeded with Discovery → Maintenance. `is_active` hides a stage without deleting history. |
| `projects` | Full project context (problem, objectives, users, scope/out of scope, outcomes, stakeholders, dependencies, risks, stack, repository and docs locations, notes), dates, status, priority, stage, `archived_at`. |
| `workstreams` | Per-project, ordered by `position`. Deleting one keeps its tasks. |
| `milestones` | Due date, deliverables, status, `achieved_at` (set only by an explicit status change). |
| `tasks` | Status, priority, start/due/**scheduled** dates, estimate/actual hours, `progress` 0–100, optional `weight` 1–100, acceptance criteria, deliverables, assignee, `labels text[]`, float `position` for ordering, `completed_at`, `archived_at`. |
| `task_dependencies` | Unique `(task_id, depends_on_id)`; CHECK no self-dependency; cycles rejected in the service layer. |
| `task_comments` | Updates and comments on a task. |
| `task_activity` | `action` + `changes` JSONB (`{field: [old, new]}`), indexed by time. |
| `plan_notes` | Unique per `(period, period_start)`; weeks start Monday, months on the 1st. |
| `work_logs` | Dated entries of kind progress / decision / blocker / research / unplanned / note, optional hours, project and task. |
| `reports` | Saved, editable report Markdown with its kind, period and generation time. |

### Library (migration 0002)

| Table | Notes |
| --- | --- |
| `knowledge_items` | Category, title, summary, Markdown content, JSONB `fields` (validated per category template), verification, tags, sources, limitations, reuse notes, version, optional source work log, `archived_at`. |
| `knowledge_versions` | Snapshot of the previous state per version (`item_id`, `version` unique). |
| `knowledge_project_links` | Item ↔ project with role origin / reused / related (unique pair). |
| `knowledge_task_links` | Item ↔ task. |
| `knowledge_relations` | Directed item → item: evidence_for / supersedes / related (no self links). |
| `methodologies` | Slug (unique), kind (methodology / playbook / starter kit), status (draft / published / deprecated), purpose, when to use, prerequisites, tools, dependencies, risks, completion criteria, limitations, version, origin project. |
| `methodology_stages`, `methodology_activities` | Ordered stages and activities (instructions, expected output). |
| `deliverable_definitions` | Name, classification (mandatory / recommended / optional / not applicable), optional stage and template (knowledge item). |
| `methodology_versions` | Full JSON snapshot per version. |
| `project_methodologies` | A project's adoption: methodology, version adopted, stage ids adopted, notes. |
| `project_deliverables` | Per-adoption deliverable tracking: classification override, status, linked document and milestone. |
| `document_roots` | Registered folders (resolved real path, unique), optional project, last scan time. |
| `project_documents` | Title, category, status, description, project, root + relative path **or** URL **or** in-app content, tags, size and modified time from disk; unique (root, path). |
| `document_task_links` | Document ↔ task. |
| `voice_notes` | Recording or text: transcript (raw and edited), provider, duration, audio path only while retained, audio deletion time. |
| `suggestions` | Kind (task / task_update / blocker / decision / progress / milestone), status (pending / approved / rejected / deferred), source, project, generator (`rules`, `git`, `progress-file`, `tracker`, `ai:…`), payload, evidence sentence, possible duplicate task, created task or work log. |
| `tracker_entries` (migration 0006) | One item read from a project tracker (ADR 0010): project, stable key (unique per project), kind (done / status / plan / milestone / day), title, last proposed status, working-day date, the suggestion that proposed it and the task or milestone it became. A refresh proposes only new items or a changed status. `project_connections` gains `tracker_file`, `tracker_read_at` and `tracker_warnings`. |
| `repo_analyses` (migration 0007) | One GitHub repository analysis (ADR 0013): URL, owner, repo, commit SHA, status (`queued` / `cloning` / `analysing` / `mapping` / `reviewing` / `drafting` / `done` / `failed`), safe error text, `facts` (JSONB, rule-based), `sections` (JSONB: problem statement, high- and technical-level architecture, adoption and integration, each with text and source), `integration_hints` (JSONB, rules), `prompt_pack` (JSONB, copy-and-paste mode only), created and finished times. Additive; never holds source code or author names. **Migration 0009 (ADR 0015)** adds, all with defaults so existing rows read as GitHub analyses with no review: `source_kind` (`github` default \| `local`, indexed), `source_label` (a local folder's display name, listed), `local_path` (the full local path — returned by the single-record detail endpoint only, never by lists, reviews or exports), `ai_consent` (boolean, default false: AI is opt-in per local run), `review` (JSONB: findings, counts by severity and category, limitations, metrics, thresholds, method, optional commentary — never source code, comments or secret values) and `review_status` (`pending` default \| `ready` \| `unavailable`). Downgrade drops the columns; no existing column or data is changed. **Migration 0010** adds one nullable column, `heartbeat_at` (time of the last status change of a run; the stale check uses it, falling back to `created_at` while it is null); downgrade drops it. |
| `repo_code_graphs` (migration 0008) | Code map of one analysis (ADR 0014), one row per analysis (`analysis_id` FK, `ON DELETE CASCADE`, unique): `status` (`ready` / `unavailable`) and safe `reason`, `graph` (JSONB `{nodes, edges}`), `stats`, `truncated` (limit flags), `quests`, `quiz` (with answers; never returned by the API before answering), `ai` (AI explanation drafts with source, and the prompt pack in copy-and-paste mode), `created_at`. Holds names, kinds, line ranges, parameter lists, one-line docs and neighbour names only — never bodies, whole files, extra comments or author names. Function nodes also carry `branches` (decision-point count, added by ADR 0015 for cyclomatic complexity; a number only). Additive. |
| `repo_explorer_progress` (migration 0008) | Explorer progress of one analysis (`analysis_id` FK, `ON DELETE CASCADE`, unique): `visited` node ids, `quest_steps`, `quiz_results`, `xp`, `level` (both computed by the server), `updated_at`. Additive. |
| `design_systems` (migration 0011) | A pasted design system (ADR 0017, slice 2a): `id` (UUID), `name` (varchar 120), `source_markdown` (text, the owner's Markdown kept verbatim, at most 200 KB enforced by the API), `theme` (JSONB, the parsed allow-listed tokens; shape in `API_DESIGN.md`), `report` (JSONB: coverage, warnings, contrast table), `created_at`, `updated_at` (time zone, default `now()`). Additive: one new table, no foreign keys and nothing else changed. A later `design_documents` table will store its own frozen copy of the theme (`services.design_system.frozen_copy`) rather than reference this row, so deleting a design system never alters a document. Downgrade drops the table and the design systems in it. |
| `design_documents` (migration 0012) | A page spec rendered into an HTML prototype (ADR 0017, slice 2b): `id` (UUID), `name` (varchar 120), `design_system_id` (UUID, **nullable** FK to `design_systems.id`, `ON DELETE SET NULL`), `theme_snapshot` (JSONB, a frozen copy of the theme made with `services.design_system.frozen_copy`; refreshed on every save while attached), `snapshot_name` (varchar 120, nullable: the name of the design system the snapshot came from; a document with a null `design_system_id` and a `snapshot_name` is **detached**, one with neither uses the built-in defaults), `spec` (JSONB, the validated page spec, at most 1 MB, 2,000 components, depth 8; shape in `API_DESIGN.md`), `created_at`, `updated_at`. Additive: one new table; nothing existing changes. Deleting a design system detaches its documents instead of removing them. Downgrade drops the table and the documents in it. |
| `design_images` (migration 0013) | Pictures uploaded for design documents (ADR 0017, slice 2c): `id` (UUID), `document_id` (UUID, **nullable** FK to `design_documents.id`, `ON DELETE CASCADE`, indexed; null until a saved document refers to the picture), `name` (varchar 120, a safe display name), `mime` (varchar 20, check constraint: `image/png` or `image/jpeg` only, because the stored bytes are always our own re-encode), `data` (bytea, metadata-free, long side at most 1,600 px, at most 2 MB), `sha256` (hex of `data`), `width`, `height`, `bytes` (integers; the model attribute is `size_bytes`), `created_at` (time zone, default `now()`). Additive: one new table; nothing existing changes. A document refers to a picture by `image_id` inside its JSON spec (no join table); at most 20 distinct pictures and 8 MB per document. Pictures older than 24 hours that no document's spec refers to are deleted (`POST /api/design-images/purge` and at API start-up). Deleting a document deletes its pictures; duplicating a document copies them. Downgrade drops the table and the pictures in it. |
| `repo_finding_waivers` (migration 0014) | A waived review finding (ADR 0019 A): `id` (UUID), `source_kind` (`github` \| `local`, check constraint), `repo_identity` (varchar 300, indexed: the lower-cased canonical GitHub URL, or `local:` plus the first 40 hex characters of a SHA-256 of the folder path — a path is never stored here), `finding_key` (varchar 40: the stable key, a 24-character hash of rule id and normalised first evidence path, with `-2`, `-3` for further findings of one rule on one path), `rule_id`, `reason` (text, at least 10 characters, enforced by the API), `owner` (varchar 100), `waived_on` (date), `created_at`. Unique on (`source_kind`, `repo_identity`, `finding_key`). Keyed by repository, not by analysis, so a waiver survives a re-review and deleting an analysis. Additive: one new table, no existing data changes; existing reviews gain `effect`, `tier`, `key` and `verdict` when read (classified from the rule registry), nothing is migrated. Downgrade drops the table and the waivers in it. |
| `ai_uses` (migration 0015) | One AI use in the register (ADR 0022, slice 2): `id`, `name` (varchar 120), `description` (text), `kind` (check: `workspace_feature`, `agent_on_project`, `external_tool`, `other`), `project_id` (FK `projects`, `ON DELETE SET NULL`, indexed, nullable), `repo_analysis_id` (FK `repo_analyses`, `ON DELETE SET NULL`, nullable), `capability_class` (check: `generative`, `agentic`, `declarative`; nullable), `autonomy_level` (check 1 to 6; nullable), `scores` (JSONB `{dimension id: {score 1..5, label, reason}}`; an unscored dimension is absent; range and labels are enforced by the API), `criticality_total` (nullable until all ten are scored), `tier` (`low`, `moderate`, `high`, `very_high`, `incomplete`), `guardrails` and `override_controls` (JSONB maps id to boolean), `status` (check: `draft`, `assessed`), `created_at`, `updated_at`. Holds the owner's judgements only; never prompts, code or secrets. |
| `ai_use_decisions` (migration 0015) | Append-only decision history: `id`, `ai_use_id` (FK `ai_uses`, `ON DELETE CASCADE`, indexed), `outcome` (check: six values), `conditions` (text), `reason` (text), `decided_by` (varchar 100), `decided_on` (date), `review_by` (date, nullable), `snapshot` (JSONB: scores, total, tier, autonomy, class, guardrails and override controls at that time), `created_at`. No update or delete route; rows go only when their AI use is deleted with an explicit confirm. Additive: two new tables, no existing data changes. Downgrade drops both tables and their data. |
| `design_analyses` (migration 0016) | One saved system design analysis (ADR 0023, slice 3): `id`, `source_kind`, `source_label`, `identity` (`local:` + hash of the folder path; the path is never stored; indexed), `constraints` (JSON), `report` (JSON), `created_at`. The newest 20 per identity are kept |
| `design_finding_waivers` (migration 0016) | An accepted design finding: `id`, `identity`, `finding_key` (varchar 60), `rule_id`, `reason`, `owner`, `waived_on`, `created_at`; unique on (`identity`, `finding_key`) |

## Constraints and indexes

- CHECKs: progress range, weight range, task is not its own parent, dependency is not self.
- Indexes on every foreign key, `tasks(project_id, status)`, `tasks.due_date`,
  `tasks.scheduled_date`, `milestones.due_date`, `work_logs.entry_date`, `task_activity.created_at`.
- Deterministic constraint names via a naming convention (`db.py`).

## Deliberately deferred

The brief's ResearchRecord, DecisionRecord, Template and EvidenceReference are represented by
`knowledge_items` categories and `knowledge_relations` (ADR 0004); Playbook and StarterKit are
methodology kinds; Artefact is a `project_documents` record; Transcript lives on `voice_notes`.
Still deferred: `ClaudeSession` (Phase 9, after researching supported Claude Code mechanisms) and
`SystemSetting`, `AuditEvent` (Phase 10).

## Migrations

```bash
cd backend
uv run alembic revision --autogenerate -m "describe change"   # review the file before applying
uv run alembic upgrade head
```

Review autogenerated migrations before applying, and never write a destructive migration
(dropping columns or tables holding data) without a backup and an explicit decision record.
