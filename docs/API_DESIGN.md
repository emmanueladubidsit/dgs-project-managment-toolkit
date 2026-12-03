# API design

REST over JSON, served by FastAPI at `http://localhost:8010/api`. Interactive OpenAPI docs:
**http://localhost:8010/docs** (always the authoritative, up-to-date reference).

## Conventions

- Resource paths, plural nouns; UUID identifiers.
- `POST` creates (201), `PATCH` partially updates (only supplied fields change; explicit `null`
  clears a field), `DELETE` returns 204.
- Actions that are not plain CRUD are sub-resources: `/projects/{id}/archive`, `/tasks/bulk`,
  `/planner/carry-forward`, `/reports/generate`.
- Dates are `YYYY-MM-DD`; timestamps are ISO 8601 with time zone.
- List filters are query parameters; repeated parameters mean "any of"
  (`/tasks?status=todo&status=blocked`).

## Errors

Every error has one shape:

```json
{ "error": { "code": "validation_error", "message": "Due date cannot be before the start date.", "details": [...] } }
```

| Status | `code` examples | When |
| --- | --- | --- |
| 400 | `invalid_request`, `confirmation_required` | Business rule broken, or a destructive action was not confirmed |
| 404 | `not_found` | Unknown record |
| 409 | `conflict`, `integrity_error` | Duplicate dependency, constraint clash |
| 422 | `validation_error` | Field validation; `details` lists `{field, message}` |
| 403 | `host_not_allowed`, `origin_not_allowed` | **Every route** (request guard): the `Host` header is not `localhost`, `127.0.0.1`, `[::1]` or an `ALLOWED_HOSTS` name; or, on `POST`/`PUT`/`PATCH`/`DELETE`, an `Origin` header is present and not in `CORS_ORIGINS` (the extension routes also accept `chrome-extension://` / `moz-extension://` origins with an `X-Workspace-Token`) |
| 415 | `unsupported_media_type` | **Every route**: a `POST`/`PUT`/`PATCH`/`DELETE` with a body that is not `application/json`. Exceptions: `POST /api/voice/notes` (multipart) and `POST /api/claude/events` (any type, token required) |
| 500 | `internal_error` | Unexpected; details are logged server-side only |

Clients: send JSON bodies with `Content-Type: application/json`; non-browser clients (curl, MCP, hooks) send no `Origin`. The full rules and exemption table are in [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md).

Messages are written in plain British English so the frontend can show them directly.

## Destructive operations

- `DELETE /api/tasks/{id}?confirm=true` — permanently deletes a task and its subtasks.
- `DELETE /api/projects/{id}?confirm=<exact project name>` — permanently deletes a project.
- `DELETE /api/knowledge/{id}?confirm=true`, `DELETE /api/methodologies/{id}?confirm=true` (refused while adopted), `DELETE /api/document-roots/{id}?confirm=true` (index records only — files are never touched).
- Archive endpoints are the reversible alternative.

## Endpoints

| Method | Path | Summary |
| --- | --- | --- |
| `GET` | `/api/stages` | List Stages |
| `POST` | `/api/stages` | Create Stage |
| `PATCH` | `/api/stages/{stage_id}` | Update Stage |
| `GET` | `/api/projects` | List Projects |
| `POST` | `/api/projects` | Create Project |
| `GET` | `/api/projects/{project_id}` | Get Project |
| `PATCH` | `/api/projects/{project_id}` | Update Project |
| `DELETE` | `/api/projects/{project_id}` | Delete Project |
| `POST` | `/api/projects/{project_id}/archive` | Archive Project |
| `POST` | `/api/projects/{project_id}/restore` | Restore Project |
| `GET` | `/api/projects/{project_id}/workstreams` | List Workstreams |
| `POST` | `/api/projects/{project_id}/workstreams` | Create Workstream |
| `PATCH` | `/api/workstreams/{workstream_id}` | Update Workstream |
| `DELETE` | `/api/workstreams/{workstream_id}` | Delete Workstream |
| `GET` | `/api/milestones` | List All Milestones |
| `POST` | `/api/projects/{project_id}/milestones` | Create Milestone |
| `GET` | `/api/milestones/{milestone_id}` | Get Milestone |
| `PATCH` | `/api/milestones/{milestone_id}` | Update Milestone |
| `DELETE` | `/api/milestones/{milestone_id}` | Delete Milestone |
| `GET` | `/api/tasks` | List Tasks |
| `POST` | `/api/tasks` | Create Task |
| `GET` | `/api/tasks/{task_id}` | Read Task |
| `PATCH` | `/api/tasks/{task_id}` | Patch Task |
| `DELETE` | `/api/tasks/{task_id}` | Delete Task |
| `POST` | `/api/tasks/bulk` | Bulk Update |
| `POST` | `/api/tasks/{task_id}/archive` | Archive Task |
| `POST` | `/api/tasks/{task_id}/restore` | Restore Task |
| `POST` | `/api/tasks/{task_id}/dependencies` | Create Dependency |
| `DELETE` | `/api/tasks/{task_id}/dependencies/{depends_on_id}` | Remove Dependency |
| `GET` | `/api/tasks/{task_id}/comments` | List Comments |
| `POST` | `/api/tasks/{task_id}/comments` | Add Comment |
| `GET` | `/api/tasks/{task_id}/activity` | Task Activity |
| `GET` | `/api/activity` | Recent Activity |
| `GET` | `/api/planner/day` | Day Plan |
| `GET` | `/api/planner/week` | Week Plan |
| `GET` | `/api/planner/month` | Month Plan |
| `PUT` | `/api/planner/notes` | Upsert Note |
| `POST` | `/api/planner/carry-forward` | Carry Forward |
| `GET` | `/api/projects/{project_id}/plan-check` | Plan Check |
| `GET` | `/api/work-logs` | List Work Logs |
| `POST` | `/api/work-logs` | Create Work Log |
| `PATCH` | `/api/work-logs/{log_id}` | Update Work Log |
| `DELETE` | `/api/work-logs/{log_id}` | Delete Work Log |
| `POST` | `/api/reports/generate` | Generate Report |
| `GET` | `/api/reports` | List Reports |
| `POST` | `/api/reports` | Save Report |
| `GET` | `/api/reports/{report_id}` | Get Report |
| `PATCH` | `/api/reports/{report_id}` | Update Report |
| `DELETE` | `/api/reports/{report_id}` | Delete Report |
| `GET` | `/api/dashboard` | Dashboard |
| `GET` | `/api/health` | Health |
| `GET` | `/api/admin/system` | System Info |
| `GET` | `/api/knowledge/templates` | Templates |
| `GET` | `/api/knowledge` | List Knowledge |
| `POST` | `/api/knowledge` | Create Knowledge |
| `GET` | `/api/knowledge/{item_id}` | Get Knowledge |
| `PATCH` | `/api/knowledge/{item_id}` | Update Knowledge |
| `DELETE` | `/api/knowledge/{item_id}` | Delete Knowledge |
| `GET` | `/api/knowledge/{item_id}/versions` | List Versions |
| `POST` | `/api/knowledge/{item_id}/restore-version/{version}` | Restore Version |
| `POST` | `/api/knowledge/{item_id}/archive` | Archive Knowledge |
| `POST` | `/api/knowledge/{item_id}/restore` | Unarchive Knowledge |
| `POST` | `/api/knowledge/{item_id}/projects` | Link Project |
| `DELETE` | `/api/knowledge/{item_id}/projects/{project_id}` | Unlink Project |
| `POST` | `/api/knowledge/{item_id}/tasks` | Link Task |
| `DELETE` | `/api/knowledge/{item_id}/tasks/{task_id}` | Unlink Task |
| `POST` | `/api/knowledge/{item_id}/relations` | Add Relation |
| `DELETE` | `/api/knowledge/relations/{relation_id}` | Delete Relation |
| `POST` | `/api/knowledge/from-work-log/{log_id}` | Promote Work Log |
| `GET` | `/api/search` | Search |
| `GET` | `/api/methodologies` | List Methodologies |
| `POST` | `/api/methodologies` | Create Methodology |
| `GET` | `/api/methodologies/{mid}` | Get Methodology |
| `PATCH` | `/api/methodologies/{mid}` | Update Methodology |
| `DELETE` | `/api/methodologies/{mid}` | Delete Methodology |
| `PUT` | `/api/methodologies/{mid}/structure` | Replace Structure |
| `POST` | `/api/methodologies/{mid}/publish` | Publish |
| `POST` | `/api/methodologies/{mid}/deprecate` | Deprecate |
| `GET` | `/api/methodologies/{mid}/versions` | Versions |
| `POST` | `/api/methodologies/{mid}/duplicate` | Duplicate |
| `POST` | `/api/methodologies/from-project/{project_id}` | From Project |
| `POST` | `/api/methodologies/{mid}/archive` | Archive |
| `POST` | `/api/methodologies/{mid}/restore` | Restore |
| `GET` | `/api/projects/{project_id}/methodologies` | List Adoptions |
| `POST` | `/api/projects/{project_id}/methodologies` | Adopt |
| `PATCH` | `/api/project-deliverables/{did}` | Update Project Deliverable |
| `DELETE` | `/api/project-methodologies/{aid}` | Remove Adoption |
| `GET` | `/api/document-roots` | List Roots |
| `POST` | `/api/document-roots` | Register Root |
| `DELETE` | `/api/document-roots/{rid}` | Unregister Root |
| `POST` | `/api/document-roots/{rid}/scan` | Scan Root |
| `POST` | `/api/document-roots/{rid}/register` | Register Files |
| `GET` | `/api/documents` | List Documents |
| `POST` | `/api/documents` | Create Document |
| `GET` | `/api/documents/{did}` | Get Document |
| `PATCH` | `/api/documents/{did}` | Update Document |
| `DELETE` | `/api/documents/{did}` | Delete Document |
| `GET` | `/api/documents/{did}/preview` | Preview |
| `POST` | `/api/documents/{did}/archive` | Archive Document |
| `POST` | `/api/documents/{did}/restore` | Restore Document |
| `POST` | `/api/documents/{did}/tasks` | Link Task |
| `DELETE` | `/api/documents/{did}/tasks/{task_id}` | Unlink Task |
| `GET` | `/api/voice/status` | Voice Status |
| `GET` | `/api/voice/notes` | List Notes |
| `POST` | `/api/voice/notes` | Upload Recording |
| `POST` | `/api/voice/notes/text` | Create Text Note |
| `GET` | `/api/voice/notes/{nid}` | Get Note |
| `PATCH` | `/api/voice/notes/{nid}` | Update Note |
| `DELETE` | `/api/voice/notes/{nid}` | Delete Note |
| `GET` | `/api/voice/notes/{nid}/audio` | Get Audio |
| `DELETE` | `/api/voice/notes/{nid}/audio` | Delete Audio |
| `POST` | `/api/voice/notes/{nid}/transform` | Transform |
| `POST` | `/api/voice/notes/{nid}/save-as-update` | Save As Update |
| `POST` | `/api/voice/notes/{nid}/suggestions` | Suggest |
| `GET` | `/api/suggestions` | List Suggestions |
| `PATCH` | `/api/suggestions/{sid}` | Edit Suggestion |
| `POST` | `/api/suggestions/{sid}/approve` | Approve, with optional edits (title, status, progress, milestone, workstream, dates) |
| `POST` | `/api/suggestions/approve-batch` | Approve several (milestones first); per-item results |
| `POST` | `/api/suggestions/{sid}/reject` | Reject |
| `POST` | `/api/suggestions/{sid}/defer` | Defer |
| `GET` | `/api/ai/status` | Status |
| `PUT` | `/api/ai/settings` | Update Settings |
| `POST` | `/api/ai/test` | Test Connection |
| `GET` | `/api/ai/models` | Models |
| `GET` | `/api/ai/usage` | Usage |
| `POST` | `/api/ai/write` | Write |
| `POST` | `/api/ai/ask` | Ask |
| `POST` | `/api/ai/suggest` | Suggest |
| `POST` | `/api/ai/breakdown/{task_id}` | Breakdown |
| `POST` | `/api/ai/structure-project` | Structure Project |
| `POST` | `/api/ai/research-draft` | Research Draft |
| `POST` | `/api/ai/report-summary` | Report Summary |
| `POST` | `/api/export` | Export Markdown |
| `GET` | `/api/export/report/{report_id}` | Export Report |
| `GET` | `/api/export/project/{project_id}/{kind}` | Export Project |
| `GET` | `/api/export/knowledge/{item_id}` | Export Knowledge |
| `GET` | `/api/connections` | List Connections |
| `GET` | `/api/projects/{project_id}/connection` | Get Connection |
| `PUT` | `/api/projects/{project_id}/connection` | Connect |
| `DELETE` | `/api/projects/{project_id}/connection` | Disconnect |
| `POST` | `/api/projects/{project_id}/sync` | Sync Now (also refreshes the tracker) |
| `GET` | `/api/clips/projects` | Projects for the browser extension (token) |
| `POST` | `/api/clips` | Keep chosen AI answers as a note or progress update (token; ADR 0011) |
| `POST` | `/api/projects/{project_id}/files/preview` | Preview writing a file in the connected folder (token) |
| `POST` | `/api/projects/{project_id}/files/write` | Write it after the preview; off unless allowed in Administration (token) |
| `POST` | `/api/projects/{project_id}/tracker/refresh` | Read the newest tracker and propose changes (ADR 0010) |
| `GET` | `/api/tracker/instructions` | CLAUDE.md text describing the tracker format |
| `POST` | `/api/repo-analyses` | Start an analysis from **either** `{url}` (public GitHub repository; only `https://github.com/<owner>/<repo>`) **or** `{source: "local", path, allow_ai: false}` (a folder on this computer, read **in place**: ADR 0015). The local path is validated exactly like a registered document folder (ADR 0005): resolved real path, `/`, the home folder itself and system areas refused, must be an existing readable directory. Returns **202** at once with the record; the run continues in the background (`queued → cloning → analysing → mapping → reviewing → drafting → done \| failed`; `cloning` is GitHub only; `mapping` builds the code map; `reviewing` runs the rule-based review — clients must treat unknown statuses gracefully). `AI` is off by default for local folders: with `allow_ai: true` the response carries `ai_notice` `{allowed, mode: off \| disabled \| manual \| local \| remote, host, remote, sends, message}` naming the host that would receive names, signatures and docstring first-lines (never code bodies). `422` invalid link or path (`details[0].field` is `url` or `path`), or both/neither sent; `409` (`analysis_running`) while another analysis runs; `403` (`repo_analyzer_disabled`) when `REPO_ANALYZER_ENABLED=false` (ADR 0013, 0015). **Request guard** (app-wide, see Errors above; these routes additionally check `Origin` on every method, including `GET`). A local path that is missing, unreadable, a file, a system area, a sensitive home folder (`.ssh`, `.aws`, `Library`, …), another user's folder or `/Volumes` gets the **same** `422` message (`That folder cannot be used…`) |
| `GET` | `/api/repo-analyses` | Analyses, newest first, summary fields only (no facts or sections): `source_kind` (`github` \| `local`), `source_label` (a local folder's display name only — **the full path never appears in lists**), `review_status` (`pending` \| `ready` \| `unavailable`), `ai_consent` |
| `GET` | `/api/repo-analyses/{id}` | Full record (the **only** place the full `local_path` appears) plus `ai_notice` for local runs: `facts` (including `source`: kind, snapshot date and, for local git folders, `git: {commit, uncommitted_changes}`), `sections` (each `{text, source: ai_draft \| prompt_only \| unavailable}`), rule-based `integration_hints`, `prompt_pack` (copy-and-paste mode) |
| `GET` | `/api/repo-analyses/{id}/review` | Rule-based review (ADR 0015; rules and thresholds in [REPO_REVIEW_RULES.md](REPO_REVIEW_RULES.md)): `summary` `{total, by_severity, by_category}` — **no overall score or grade** —, `findings` (`{id, rule_id, category: architecture \| quality \| security \| operations, severity: critical \| high \| medium \| low, title, explanation, evidence: [{path, line}], occurrences, recommendation, confidence: confirmed \| approximate}`; secret hits carry path, line and type only), `limitations`, `metrics`, `thresholds`, `method` (AI allowed / mode / host, source kind), `commentary` (null, or an AI draft labelled as not a finding), `roadmap` (`{note, groups: [{key: essential \| important \| desirable \| post_release, label, items: [{id, title, severity, category}]}]}` — the prioritised roadmap, computed per request by the backend rule in `review/roadmap.py` from severity and category, in a fixed group order including empty groups; the Word and PowerPoint roadmaps use the same function; a proposal for the human reviewer, not a decision, and not stored with the review; clients render it and do not recompute it), `source_kind`, `source_label`, `analysis_status`. `404`; `409` `review_not_ready` while the run is in progress, `review_unavailable` if the review failed (the rest of the analysis is kept); `422` malformed id |
| `GET` | `/api/repo-analyses/{id}/review/export?format=docx\|pptx\|md\|pdf` | The review as a document, generated on demand and not stored (default `docx`). Word: cover and scope, executive summary, method and limitations, repository breakdown, architecture, code map highlights, findings by severity (tables with `file:line` evidence), prioritised roadmap, adoption and integration, appendix. PowerPoint: title, scope and method, summary, one slide per theme, top findings, roadmap, limitations (bullets capped per slide, tables split across slides). Local sources are marked *Confidential — describes a private repository*. Filenames use the folder's display name only (`<name>-repository-review.<ext>`), never the path. Text passes the privacy filter. `409` `review_not_ready` (also until the analysis is `done`), `404`, `422` for another format |
| `POST` | `/api/repo-analyses/{id}/paste` | Copy-and-paste mode: `{manual_response}` — the pasted JSON answer becomes the drafted sections (`409` if no prompt is waiting, `422` `ai_format` if malformed) |
| `GET` | `/api/repo-analyses/{id}/graph` | Code map (ADR 0014): `status` (`ready` \| `unavailable` + safe `reason`), `nodes` (folder / file / class / function / method / external, each with `id`, `qname`, `path`, `parent`, `line_start`/`line_end`, `signature`, `decorators`, `route`, `bases`, one-line `doc`, `role`, `degree`, deterministic `explanation`, `uses` / `used_by` names), `edges` (`imports` \| `inherits` \| `calls` \| `tests_for`, `approximate` true for calls and name-matched inheritance), `stats`, `truncated` (`files`, `symbols`, `edges`, `time` flags and the limits), `quests` (ordered steps `{node_id, instruction}`), `quiz` (`{id, kind, prompt, choices, node_ids}` — **no answers**) and `ai` (`status`, per-node `items` `{text, source: ai_draft \| prompt_only \| unavailable}`, `prompt_pack` in copy-and-paste mode). `404` when the analysis, or a code map for it, does not exist |
| `POST` | `/api/repo-analyses/{id}/quiz/{qid}/answer` | `{choice}` (0–3) → `{correct, explanation, already_answered, scored}`. Only the first answer to a question scores; `404` unknown question, `422` choice out of range, `409` (`code_map_unavailable`) |
| `GET` / `PUT` | `/api/repo-analyses/{id}/progress` | Explorer progress. `PUT {visited: [node ids]}` replaces the visited list (at most 20,000 ids of at most 600 characters each; ids must exist in the graph, else `422`); any other field (`xp`, `level`, `quiz_results`, `quest_steps`) is ignored. Returns `{visited, quest_steps, quiz_results, xp, level, next_level_xp, quests_completed, breakdown}`, with XP, level and quest steps **computed on the server** (formula below). `409` when the code map is unavailable |
| `POST` | `/api/repo-analyses/{id}/explanations/paste` | Copy-and-paste mode for explanations: `{manual_response}` (JSON object mapping node id → text) → `{ai}`; `409` (`no_prompt_pending`), `422` (`ai_format`) |
| `DELETE` | `/api/repo-analyses/{id}` | Delete a record (`409` while it is still running) |

**Explorer XP formula (ADR 0014, deterministic, server-side):** +5 per distinct visited folder, file
or external-package node; +10 per visited class, function or method; +20 per quest step whose node
has been visited; +50 per fully completed quest; +25 per quiz question answered correctly on the
first attempt. Level = 1 + floor(sqrt(XP / 50)); level *n*+1 begins at 50 × *n*² XP.
| `GET` | `/api/settings/projects` | Projects folder (`root`, `exists`, `source`) |
| `PUT` | `/api/settings/projects` | Set the projects folder (`create: true` creates it) |
| `GET` | `/api/project-discovery` | Project folders in the projects folder that are not connected yet |
| `POST` | `/api/project-discovery/add` | Create and connect a project for a discovered folder |
| `POST` | `/api/project-discovery/start` | Create a new project folder with a tracker and CLAUDE.md, then the project |
| `GET` | `/api/projects/{project_id}/code-events` | Code Events |
| `POST` | `/api/code-events/{event_id}/save-as-update` | Save Event As Update |
| `GET` | `/api/claude/setup` | Setup |
| `POST` | `/api/claude/events` | Claude Event |
| `GET` | `/api/claude/settings` | Claude Settings (task sharing, off by default) |
| `PUT` | `/api/claude/settings` | Save Claude Settings |
| `GET` | `/api/claude/context` | Mcp Context (403 unless sharing is allowed) |
| `POST` | `/api/claude/report` | Mcp Report |
| `POST` | `/api/claude/update` | Mcp Update |
| `GET` | `/api/privacy/names` | Get Names |
| `PUT` | `/api/privacy/names` | Put Names |

## Image to prompt (ADR 0016)

Nothing is stored; images and text are processed in memory. Errors use the standard shape.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/image-prompt/status` | `{ local_ocr, ai_vision: { available, reason, service_label, locality: loopback/remote/none } }` |
| `GET` | `/api/image-prompt/templates` | `[{ id, name, description }]` (summarise, explain, rewrite, extract, review, translate, custom) |
| `POST` | `/api/image-prompt/extract` | multipart `file`, `engine` (`local`/`ai_vision`), `confirm_remote`, `describe`; returns `{ engine, text, lines: [{text, confidence}], description, width, height, warnings, secret_hits: [{line, type}] }` |
| `POST` | `/api/image-prompt/build` | JSON `{ template_id, extracted_text, thoughts, description?, attach_reminder }`; returns `{ prompt, secret_hits }` (lines refer to the extracted text) |
| `POST` | `/api/image-prompt/refine` | JSON `{ prompt, manual_response? }`; returns `{ prompt, label: "AI draft — awaiting review" }` or `{ needs_manual, prompt }` in copy-and-paste mode |

Error codes on `extract`: `unsupported_image_type` (415), `image_too_large` (413, over 10 MB or 40
megapixels), `unreadable_image` (400), `ocr_unavailable` / `ocr_timeout` / `ocr_failed`,
`ai_vision_unavailable` (409), `remote_confirmation_required` (409), `ai_unavailable` (503).
For `ai_vision` lines have `confidence: null` (the service gives none). `width` and `height` are the
original upload's size; a longer side is reduced to 4,000 px before reading and a warning says so.

## Uploads

`POST /api/voice/notes` takes `multipart/form-data` (`audio`, `title`, optional `project_id`).
Accepted types: WebM, Ogg, MP4/M4A, MP3, WAV, AIFF; maximum size `MAX_UPLOAD_MB` (default 50).
Returns 503 `transcription_unavailable` when no provider is configured — nothing is stored.

`POST /api/image-prompt/extract` takes `multipart/form-data` (see above); PNG, JPEG, WebP, GIF (first
frame) and BMP by signature, at most 10 MB (the guard refuses a declared body over 11 MB with 413).

To regenerate this table: `curl -s localhost:8010/openapi.json` and list `paths`.
