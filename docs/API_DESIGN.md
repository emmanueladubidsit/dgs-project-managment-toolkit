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
| `GET` | `/api/repo-analyses/{id}/review` | Rule-based review (ADR 0015; rules and thresholds in [REPO_REVIEW_RULES.md](REPO_REVIEW_RULES.md)): `summary` `{total, by_severity, by_category}` — **no overall score or grade** —, `findings` (`{id, rule_id, category: architecture \| quality \| security \| operations \| agent_setup (the fifth category, ADR 0019 B; a review stored before it has no `agent_setup` count, so clients treat a missing count as 0), severity: critical \| high \| medium \| low, title, explanation, evidence: [{path, line}], occurrences, recommendation, confidence: confirmed \| approximate}`; secret hits carry path, line and type only), `limitations`, `metrics` (including `metrics.agent_setup`: `{tools: [{tool, label, scope: full \| instructions, scope_text, files, not_evaluated}], components: {kind: count}, files_read}` — the agent tooling detected and how far each tool was evaluated; file names and counts only, never a file body or value), `thresholds`, `method` (AI allowed / mode / host, source kind), `commentary` (null, or an AI draft labelled as not a finding), `roadmap` (`{note, groups: [{key: essential \| important \| desirable \| post_release, label, items: [{id, title, severity, category}]}]}` — the prioritised roadmap, computed per request by the backend rule in `review/roadmap.py` from severity and category, in a fixed group order including empty groups; the Word and PowerPoint roadmaps use the same function; a proposal for the human reviewer, not a decision, and not stored with the review; clients render it and do not recompute it), `verdict` (`{verdict: FAIL \| REVIEW_REQUIRED \| PASS, reasons: [{rule_id, id, key, drives, effect, tier, title}], open_driving, waived}`, computed per request from the open findings with waivers applied — **no score**), `comparison` (null for a first review, else `{previous_id, previous_reviewed_at, new, fixed, still_open, waived}` — lists of `{key, id, rule_id, severity, title, effect, tier}` — against the previous finished review of the same repository: same GitHub URL, or same local path), `source_kind`, `source_label`, `analysis_status`. `404`; `409` `review_not_ready` while the run is in progress, `review_unavailable` if the review failed (the rest of the analysis is kept); `422` malformed id |
| `PUT` | `/api/repo-analyses/{id}/review/findings/{key}/waiver` | Accept or waive one finding (ADR 0019 A). Body `{reason (10–1000 characters, required), owner (optional free text, up to 100; default `owner`)}`; the date is the server's today. Idempotent: waiving again updates the reason, owner and date. The waiver belongs to the repository identity and the finding `key`, so it survives a re-review. Returns `{verdict, comparison}`. `404` unknown finding key; `409` `defect_not_waivable` (a finding whose effect is `defect` can never be waived), `review_not_ready` / `review_unavailable`; `422` reason too short or missing, or a malformed key |
| `DELETE` | `/api/repo-analyses/{id}/review/findings/{key}/waiver` | Remove a waiver (no body). Returns `{verdict, comparison}`. `404` no such waiver |
| `GET` | `/api/repo-analyses/{id}/review/export?format=docx\|pptx\|md\|pdf` | The review as a document, generated on demand and not stored (default `docx`). Word: cover and scope, executive summary (with the verdict and the rules that drove it), method and limitations, repository breakdown, architecture, code map highlights, findings by severity (tables with `file:line` evidence; waived findings are marked with owner, date and reason), a **Changes since the previous review** section when a previous review of the same repository exists (also a PowerPoint slide), prioritised roadmap, adoption and integration, appendix. An **AI-agent setup** subsection lists the tooling found and how far each tool was evaluated. PowerPoint: title, scope and method, summary, one slide per theme (including AI-agent setup), top findings, roadmap, limitations (bullets capped per slide, tables split across slides). Local sources are marked *Confidential — describes a private repository*. Filenames use the folder's display name only (`<name>-repository-review.<ext>`), never the path. Text passes the privacy filter. `409` `review_not_ready` (also until the analysis is `done`), `404`, `422` for another format |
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

## Design systems (ADR 0017, slice 2a)

Paste a design system as Markdown; a deterministic reader (no AI) returns a **theme** (allow-listed
tokens) and a **report**. `POST /preview` stores nothing (the owner's Discard); `POST /` is Keep. Errors use
the standard shape. The request guard applies (JSON bodies only).

| Method | Path | Body | Returns |
| --- | --- | --- | --- |
| `POST` | `/api/design-systems/preview` | `{ name?, markdown }` | `200 { theme, report }`; nothing stored |
| `POST` | `/api/design-systems` | `{ name, markdown }` | `201` full record |
| `GET` | `/api/design-systems` | | `200 [summary]`, most recently updated first |
| `GET` | `/api/design-systems/{id}` | | full record |
| `GET` | `/api/design-systems/{id}/theme` | | the theme object itself |
| `GET` | `/api/design-systems/{id}/report` | | the report object itself |
| `PATCH` | `/api/design-systems/{id}` | `{ name?, markdown? }` | full record; the theme and report are re-parsed only when `markdown` changes |
| `DELETE` | `/api/design-systems/{id}` | | `204`; allowed at any time, no `confirm` parameter (the interface confirms) |

Limits and errors: `markdown` must be non-blank, at most **200 KB of UTF-8** (`413 markdown_too_large`,
message names the limit), without NUL characters or unencodable text (`422 invalid_markdown`); `name` 1 to
120 characters after trimming (`422 validation_error`); unknown id `404 not_found`; malformed id `422`.

**Full record** (create, get, patch): `{ id, name, source_markdown, theme, report, created_at, updated_at }`.
**Summary** (list; no Markdown, theme or report bodies): `{ id, name, created_at, updated_at, counts: {
stated, default, warnings, extra_colours, has_dark } }`.

### Token

Every leaf of the theme is a token: `{ value, source, line, note? }`.

- `source` is `"stated"` (read from the Markdown; `line` is the 1-based source line) or `"default"` (a neutral
  built-in value; `line` is `null`). A default is never presented as stated.
- `note` (optional, plain text) explains a conversion or an assumption, for example `Converted from 2.5rem
  (base 16 px).`, `No unit stated; px assumed.`, `An alternative shade was used for this role.`
- Font tokens also carry `stack` (up to 5 family names) and `generic` (`sans-serif`, `serif` or `monospace`).
- Units after normalising: lengths in **px** (rem and em x 16, pt x 4/3, a bare number is taken as px and
  says so in `note`), `line_heights` unitless ratios, `letter_spacing` in **em**, `weights` integers 100 to 900.
- Every string value is allow-listed: colours `#rrggbb` or `#rrggbbaa` (lower case); font names letters, digits,
  spaces and hyphens; shadows `[inset ]Xpx Ypx Blurpx Spreadpx #colour` joined by `, `. No quote, semicolon,
  brace, angle bracket, `url()` or free text from the Markdown is stored in a value.

### Theme

```json
{
  "version": 1,
  "colors": {
    "light": { "<role>": Token },
    "dark": null,
    "extra": [ { "name": "Teal 500", "value": "#00897b", "mode": "light", "source": "stated", "line": 19, "note?": "..." } ]
  },
  "typography": {
    "fonts":          { "heading": Token, "body": Token, "mono": Token },
    "sizes":          { "<style>": Token },
    "weights":        { "<style>": Token },
    "weight_scale":   { "regular": Token, "medium": Token, "semibold": Token, "bold": Token },
    "line_heights":   { "<style>": Token },
    "letter_spacing": { "<style>": Token }
  },
  "spacing":       { "<name>": Token },
  "radii":         { "<name>": Token },
  "border_widths": { "<name>": Token },
  "shadows":       { "<name>": Token },
  "breakpoints":   { "<name>": Token },
  "content_width": Token,
  "components": {
    "button": { "height": Token, "padding_x": Token, "padding_y": Token, "radius": Token },
    "input":  { "border_color": Token, "border_width": Token, "height": Token, "radius": Token },
    "table":  { "striped": Token },
    "modal":  { "width": Token, "radius": Token }
  }
}
```

- `<role>` is always all twelve: `primary`, `secondary`, `accent`, `background`, `surface`, `text`,
  `muted_text`, `border`, `success`, `warning`, `danger`, `info`.
- `colors.dark` is `null` unless the text states a dark set (a heading, label, `Dark` table column, CSS
  selector or key path containing "dark"). When present it also has all twelve roles; roles the text did not
  state are neutral dark defaults (`source: "default"`, with a note).
- `colors.extra` holds named colours with no role, and alternatives that lost to a better match for a role
  (`mode` is `light` or `dark`; at most 40; `name` is limited to letters, digits, spaces and hyphens).
- `<style>` is always all ten: `display`, `h1` to `h6`, `body`, `small`, `caption`. `weight_scale` values are
  numbers, `fonts.*.value` a family name, `components.table.striped.value` a boolean.
- `spacing`, `radii`, `border_widths`, `shadows` and `breakpoints` are **free-named**: if the Markdown states
  any entry of a group, only the stated entries are returned for it (keys are lower-case slugs such as `md`,
  `4`, `step-1`, `default`); if it states none, the built-in defaults are returned, all marked `default`.
  A radius of `9999` means fully rounded. Default keys: spacing `xs sm md lg xl 2xl` (4 to 48), radii
  `sm md lg full`, border widths `thin medium thick`, shadows `sm md lg`, breakpoints `sm md lg xl`
  (640 768 1024 1280); content width 1200. Fonts default to Arial (headings, body) and Courier New (mono).
- `components.input.border_color` defaults to the theme's border colour (source `default`).
- `value` ranges (out-of-range values are dropped with a `value_out_of_range` warning): sizes 6 to 200 px,
  spacing 0 to 256, radius 0 to 9999, border width 0 to 32, breakpoint 200 to 4000, content width 240 to 4000,
  button/input height 16 to 120, padding 0 to 128, modal width 200 to 2000, line height 0.8 to 3, letter
  spacing -0.2 to 1 em.

### Report

```json
{
  "coverage": {
    "stated": 39, "default": 47, "total": 86, "percent_stated": 45,
    "groups": { "colors": {"stated": 12, "default": 0, "total": 12}, "...": {} }
  },
  "warnings": [ { "code": "contrast_below_aa", "severity": "warning", "message": "...", "line": 13 } ],
  "contrast": [
    { "foreground": "text", "background": "background", "foreground_value": "#202124",
      "background_value": "#ffffff", "mode": "light", "ratio": 16.1, "passes_aa": true, "passes_aaa": true }
  ],
  "stats": { "lines": 51, "entries": 39, "unmapped": 0 }
}
```

- `coverage.groups` keys (only non-empty groups appear): `colors`, `colors_dark` (only with a dark set), `fonts`,
  `sizes`, `weights` (per-style weights and the weight scale), `line_heights`, `letter_spacing`, `spacing`,
  `radii`, `border_widths`, `shadows`, `breakpoints`, `content_width`, `components`. Extra colours are not
  counted. `stated + default = total`.
- `warnings[].severity` is `info` or `warning` (`error` is reserved and not currently emitted); `line` is the 1-based source
  line or `null`. Messages are plain British English and may be shown directly (escape them as text).
  Codes: `nothing_read`, `role_missing` (a role was not stated; `warning` for primary, background and text,
  otherwise `info`), `contrast_below_aa`, `font_web_font` (not a common system font: add a link or expect a
  fallback), `font_rejected` (a font name was dropped: letters, digits, spaces and hyphens only), `colour_no_role`
  (kept as an extra colour), `value_unreadable` (a named token had a value that could not be read),
  `value_out_of_range`, `extra_colours_truncated`, `input_truncated` (only the first 6,000 lines are read),
  `unmapped_values` (count of value-like lines matched to no token).
- `contrast` rows are text on background, text on surface, primary on background and muted text on
  background, for `light` and (if present) `dark`: 4 or 8 rows. `ratio` is the WCAG 2.x ratio rounded to two
  decimals; `passes_aa` is `ratio >= 4.5` and `passes_aaa` `ratio >= 7` on the unrounded value. A translucent
  background is shown over white, a translucent foreground over the background. `contrast_below_aa` is a
  `warning` for the first three pairs and `info` for muted text; its message says if a default was involved.
  Primary on background uses the 4.5 threshold because primary is also used for links and text.
- `stats.unmapped` counts value-like lines the reader could not place.

## Design components, starters and documents (ADR 0017, slices 2b and 2c)

A **document** is a *page spec* (JSON) that is rendered with a design system's theme into one self-contained,
interactive HTML prototype. The page spec is untrusted input: it is validated strictly (unknown types, properties
and actions are rejected, never repaired) before it is stored or rendered. Errors use the standard shape; the
request guard applies (JSON bodies only, except the one image upload route below). Word (`format=docx`) is added by the Word renderer of slice 2c (documented in its own entry).

| Method | Path | Body | Returns |
| --- | --- | --- | --- |
| `GET` | `/api/design-components` | | the component and action registry (below); the editor is generated from it |
| `GET` | `/api/design-starters` | | `200 [{ id, name, description, screens, components: [type] }]` |
| `GET` | `/api/design-starters/{id}` | | `{ id, name, description, spec }`; unknown id `404` |
| `POST` | `/api/design-documents/validate` | `{ spec }` | `200 { ok, errors: [{ path, message }] }` (at most 50 errors); stores nothing |
| `POST` | `/api/design-documents/preview` | `{ spec, design_system_id? }` | `200 { html, warnings: [text] }`; no id = built-in defaults; **stores nothing** (backs Discard) |
| `POST` | `/api/design-documents` | `{ name, spec, design_system_id? }` | `201` full document (Keep) |
| `GET` | `/api/design-documents` | | `200 [summary]`, most recently updated first |
| `GET` | `/api/design-documents/{id}` | | full document |
| `PATCH` | `/api/design-documents/{id}` | `{ name?, spec?, design_system_id? }` | full document |
| `DELETE` | `/api/design-documents/{id}` | | `204`; allowed at any time |
| `POST` | `/api/design-documents/{id}/duplicate` | | `201` full document named `<name> (copy)` |
| `GET` | `/api/design-documents/{id}/render?format=html` | | the HTML as an attachment (`text/html; charset=utf-8`, `Content-Disposition: attachment; filename="<slug>.html"`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`); `format=docx` (with `charts` and `notes`) returns the Word file, see "Word export" below; any other format `422 invalid_format` |

**Errors.** `422 invalid_spec` on create, patch and preview, with `details: [{ path, message }]` and a `message`
naming the count and the first problem; `413 spec_too_large` over 1 MB; `404` for an unknown document, design
system or starter; `422 validation_error` for a blank name (1 to 120 characters).

**Summary:** `{ id, name, design_system_id, design_system_name, detached, uses_defaults, title, screens, components,
created_at, updated_at }`. **Full document:** the summary plus `spec` (settings defaults filled in). The stored
theme snapshot is not returned.

**Design system link.** `design_system_id` is `null` when the document uses the built-in defaults
(`uses_defaults: true`) or when its design system was deleted (`detached: true`, `design_system_name` is then the
name it had). While attached, rendering uses the **live** theme and every save (`PATCH`, any field) refreshes the
stored snapshot; once detached, rendering uses the frozen snapshot. `PATCH` with a new `design_system_id`
re-attaches (and refreshes); an explicit `"design_system_id": null` detaches while keeping the snapshot.
Preview HTML is JSON text meant for a **sandboxed `srcdoc` iframe with `sandbox="allow-scripts"` only**.

### Page spec (version 1)

```json
{
  "version": 1,
  "title": "Plain text, at most 120 characters",
  "settings": { "viewport": "desktop|tablet|phone", "wireframe_default": false, "show_controls": true, "web_fonts": false,
                "page_size": "A4|Letter", "orientation": "portrait|landscape", "margins": "narrow|normal|wide" },
  "screens": [ { "id": "home", "name": "Home", "root": Node } ]
}
```

`Node = { "id", "type", "props"?: {}, "children"?: [Node], "actions"?: [Action] }`. `Action = { "on", "type", ...params }`.
`settings` is optional and may be partial; unknown keys are rejected. Defaults: `viewport` `desktop`, `wireframe_default` `false`, `show_controls` `true`, `web_fonts` `false`, `page_size` `A4`, `orientation` `portrait`, `margins` `normal` (the last three are the Word page setup; the HTML renderer ignores them). Limits: spec at most 1 MB of JSON, 2,000
components in total, nesting depth 8 (the root is depth 1), 40 screens, 6 actions per component. Screen and
component ids are unique (screens and components have separate namespaces) and match `^[a-z0-9_-]{1,40}$`. A
screen's `root` is one of `stack`, `row`, `columns`, `grid`, `section`, `card`.

Rules that apply everywhere: all text is **plain text** (tag-like text such as `<b>` or `</script>`, `javascript:`,
`url(`, `&#` and control characters are refused; text props that say `inline` accept `**bold**`, `*italic*` and
`[label](link)` only); colours are **role names** (`primary`, `muted_text`, ...), never literals; spacing, radius,
shadow and width are theme-scale names or small enums (no px values); links are `#screen:<id>` (a screen of this
document) or `https://` URLs only; `style`, `class`, `html`, `src` and event properties do not exist, so they are
rejected as unknown. An `image` shows an uploaded picture by `image_id` (see below) or, until one is chosen, a labelled placeholder.

**Error paths** use `screens[0].root.children[2].props.variant`, `...props.items[1].label`, `...actions[0].screen`,
`...props.rows[3]` and `$` for the whole document; for example `{ "path": "screens[0].root.children[2].props.variant",
"message": "Must be one of: primary, secondary, ghost, danger." }`.

### `GET /api/design-components`

```json
{
  "spec_version": 1,
  "limits": { "max_spec_bytes": 1048576, "max_nodes": 2000, "max_depth": 8, "max_screens": 40, "max_actions_per_node": 6, "max_title_length": 120 },
  "id_pattern": "^[a-z0-9_-]{1,40}$", "state_key_pattern": "^[a-z][a-z0-9_]{0,29}$",
  "image_id_pattern": "^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
  "kinds": ["text","enum","bool","number","list","table-data","chart-data","color-role","space","screen-ref","link","node-ref","image-ref"],
  "settings": [ { "name": "viewport", "kind": "enum", "options": ["desktop","tablet","phone"], "default": "desktop" },
                { "name": "wireframe_default", "kind": "bool", "default": false }, { "name": "show_controls", "kind": "bool", "default": true },
                { "name": "web_fonts", "kind": "bool", "default": false },
                { "name": "page_size", "kind": "enum", "options": ["A4","Letter"], "default": "A4" },
                { "name": "orientation", "kind": "enum", "options": ["portrait","landscape"], "default": "portrait" },
                { "name": "margins", "kind": "enum", "options": ["narrow","normal","wide"], "default": "normal" } ],
  "vocabularies": { "colour_roles": [12 roles], "space": [...], "radius": [...], "shadow": [...], "width": [...], "tones": [...], "events": ["click","change","submit","load"], "image_fit": ["cover","contain"] },
  "categories": ["layout","content","navigation","inputs","surfaces","data"],
  "root_types": ["stack","row","columns","grid","section","card"],
  "components": [ Component ],
  "actions": [ { "type", "label", "description", "params": [Prop] } ]
}
```

`Component = { type, label, category, description, props: [Prop], allowed_children: [type] (empty = none),
min_children, max_children, allowed_parents: [type] | null, actions: { <event>: [action type] } }`. Every component
also has the common prop `show_if`.

`Prop = { name, label, kind, options: [..] | null, default, required, maxLength, help? }` plus, by kind:

| Kind | Value in the spec | Extra Prop fields |
| --- | --- | --- |
| `text` | plain string up to `maxLength` | `pattern` (regex the whole text must match, or null), `inline`, `multiline` |
| `enum` | one of `options` | |
| `bool` | `true` / `false` | |
| `number` | finite number | `min`, `max`, `integer` |
| `list` | array; of objects described by `item_fields` (a list of Props), or of plain strings (`item_fields` null, each at most `item_max_length`) | `max_items`, `item_fields`, `item_max_length` |
| `table-data` | array of rows, each an array of at most 12 text cells (at most 120 characters); each row has one cell per column | `max_items` |
| `chart-data` | `{ categories: [text, 1..24, each <= 30], series: [{ name, values: [number] }] (1..6, one value per category) }` | |
| `color-role` | one of the 12 role names (`options`) | |
| `space` | one of `none xs sm md lg xl 2xl` (`options`) | |
| `screen-ref` | the id of a screen of this document | |
| `link` | `#screen:<id>` or an `https://` URL | |
| `node-ref` | the id of a component of this document, of one of `ref_types` (or any if null) | `ref_types` |
| `image-ref` | the id (lower-case UUID) of an image uploaded with `POST /api/design-images`; optional until one is chosen. Only the shape is checked by `/validate`; existence is checked when the document is saved | |

The 31 components by category: **layout** `stack`, `row`, `columns` (`ratios`: `1-1 1-2 2-1 1-3 3-1 1-1-1 1-2-1 2-1-1
1-1-1-1`), `grid` (`columns` 1 to 6), `section`, `card`, all with the flow-based layout props `align`, `justify`, `gap`,
`padding`, `width` (`auto full narrow medium wide`), `background` (colour role), `radius`, `shadow` (no x/y
positions); **content** `heading`, `text`, `list`, `divider`, `spacer`, `badge`, `avatar`, `alert`, `image` (below);
**navigation** `navbar`, `side_menu`, `tabs` (children are `tab`s, which are valid only there), `tab`, `breadcrumb`,
`pagination`, `footer`; **inputs** `button` (variants `primary secondary ghost danger`, sizes `sm md lg`), `input`
(`input_type`: `text password email number select checkbox radio switch textarea`; `name` is its state key; `pattern`
is a preset: `none digits letters alphanumeric email phone https_url`, never free regular expressions; `match` is a
`node-ref` to another input), `form`; **surfaces** `modal` (shown with `open_modal`), `collapsible`, `accordion`
(children are collapsibles), `toast_trigger`; **data** `table` (`columns`, `rows`, `striped` `auto|yes|no`, `sortable`,
`filterable`, `paginated`, `page_size`, `empty_text`) and `chart` (`chart_type`: `bar line pie donut`, `data`, axis
labels, `show_legend`, `height`). The registry is the source of truth; the list above is a summary of it.

**`image` props:** `image_id` (`image-ref`, optional), `alt` (text, at most 160; **required unless `decorative` is true** - the
registry marks `alt` as not required and says so in its `help`, the validator enforces the rule and reports it at
`...props.alt`), `decorative` (bool, default false), `fit` (`cover|contain`, default `cover`), `aspect` (`1-1 4-3 16-9 3-1`,
default `16-9`), `width` (`auto full narrow medium wide`, default `full`), `caption` (text, at most 160), `radius`.
Without `image_id` the component is the labelled placeholder (box with the alt text); with one it is a `<figure>` with
the picture, `alt` (or `alt=""` and `role="presentation"` when decorative) and the caption. Wireframe mode hides the
picture and shows the placeholder. A document may use at most 20 distinct images totalling at most 8 MB.

**Actions** are declarative (no scripts, no code strings). Each component lists the events it supports and the action
types allowed on each: `click` (button, card, badge, avatar: every action except `submit_form`), `change` (input:
`set_value toggle_state show_toast simulate_loading`), `submit` (form: `submit_form navigate show_toast close_modal
set_value toggle_state`), `load` (layout containers and card: `simulate_loading show_toast set_value toggle_state`).
Action types and params: `navigate {screen}`, `back`, `open_modal {target: modal}`, `close_modal {target?: modal}`,
`toggle {target: collapsible}`, `switch_tab {target: tabs, tab: tab of those tabs}`, `toggle_menu {target: side_menu|navbar}`,
`show_toast {text, kind}`, `set_value {key, value}`, `toggle_state {key}`, `add_row {target: table, cells: [text]}`,
`remove_row {target: table}`, `simulate_loading {ms 100..10000, target?}` and `submit_form {outcome: success|error,
message}`. `show_if` (a state key, `!key` to negate) shows a component only while the key is set; keys come from
`input.name`, `set_value` and `toggle_state`. All targets are checked to exist and to be of the right type.

### Generated HTML

One file: tokens as CSS custom properties on `:root` (with `data-theme` and, when a dark set exists, a
`prefers-color-scheme` block), a fixed stylesheet that only uses `var(--...)`, semantic markup, the fixed runtime in
**one** `<script>`, and a `Content-Security-Policy` meta tag: `default-src 'none'; style-src 'unsafe-inline'; img-src
data:; script-src 'sha256-<hash of that script>'; base-uri 'none'; form-action 'none'` (with `web_fonts` on:
`style-src` also allows `https://fonts.googleapis.com` and `font-src https://fonts.gstatic.com`). The runtime
implements the actions, the hash router (`#screen`, with optional `?modal=..&tab.<id>=..&s.<key>=..&theme=..&scenario=..`
state), dialogs with focus trap and Esc, keyboard tabs and accordion, table sort/filter/paginate, form validation,
toasts, simulated loading and the controls bar. The only storage use is the owner's controls preference in
`localStorage`, wrapped in `try/catch`. Every component is written with a stable `data-node="<id>"` and
`data-node-type="<type>"` (a dialog's wrapper carries them too); the feedback pins use them.

**Images in the HTML.** Pictures are embedded as `data:` URIs (the CSP's `img-src data:` is unchanged). A picture that is
referenced but missing renders the placeholder and adds a warning (`The image for component '<id>' was not found; a
placeholder is shown.`) to the `warnings` of `preview`; saving such a document is refused (below).

**Feedback pins.** When the controls bar is shown it has a **Feedback** toggle button (`aria-pressed`). While on,
clicking a component, or focusing it and pressing Enter, opens a comment box (plain text, at most 500 characters; Ctrl or
Command + Enter saves, Esc cancels) and adds a numbered marker at that spot; clicks do not run the component's
action meanwhile. A panel lists the pins (edit, delete; the rest are renumbered), with **Copy feedback** (clipboard, or
a text box to copy from when the clipboard is unavailable, as in the sandboxed preview) and **Download feedback**
(`feedback.json`). Pins live in memory and in `sessionStorage` of the tab (both guarded by `try/catch`) and are never
sent anywhere. Export format:

```json
{ "version": 1, "document_title": "Plain title", "created_at": "2026-12-05T09:00:00.000Z",
  "pins": [ { "n": 1, "screen": "home", "node_id": "hero-title", "node_type": "heading", "text": "Make this larger",
              "viewport": { "w": 1100, "h": 800 }, "theme": "light|dark", "state_hash": "#home?s.plan=team" } ] }
```

`screen` is the screen id (for a dialog, the screen it belongs to), `node_id` the component id, `state_hash` the share-link
hash that reproduces the screen, dialog, tabs and state at the time of the pin.

### Design images (ADR 0017, section 6, slice 2c)

Pictures are uploaded separately and referenced from a page spec by `image_id`. The standard error shape applies.

| Method | Path | Body | Returns |
| --- | --- | --- | --- |
| `POST` | `/api/design-images` | `multipart/form-data`: `file` (required), `name` (optional display name) | `201 { id, name, mime, width, height, bytes }` |
| `GET` | `/api/design-images/{id}` | | the same metadata object |
| `GET` | `/api/design-images/{id}/raw` | | the stored picture: `Content-Type: image/png` or `image/jpeg` (fixed, from our re-encode), `X-Content-Type-Options: nosniff`, `Content-Disposition: inline; filename="image.png|jpg"`, `Cache-Control: private, max-age=3600`, `Content-Security-Policy: default-src 'none'; sandbox` |
| `DELETE` | `/api/design-images/{id}` | | `204`; `409 image_in_use` while the document it is attached to still uses it |
| `POST` | `/api/design-images/purge` | | `200 { purged, freed_bytes }`: deletes images older than 24 hours that no document refers to (also run at API start-up) |

**Upload** is the only multipart route besides the voice and image-to-prompt uploads; the request guard accepts
`multipart/form-data` on exactly `POST /api/design-images` (and still checks Host and Origin), and refuses a body over
11 MB with `413 image_too_large` before it is read. The file is checked with ADR 0016's rules: the type comes from the
file signature (PNG, JPEG, WebP, GIF first frame, BMP; never the name or declared type), at most 10 MB and 40
megapixels, metadata (EXIF, ICC, text chunks) removed, transparency flattened onto white. It is then reduced to at most
1,600 px on the long side and **re-encoded by us**: PNG (JPEG for photographs, and as the fall-back when the PNG is over
2 MB). The result must be at most 2 MB. `name` is reduced to a safe display name (no path or markup characters, at most 80
characters). Errors: `415 unsupported_image_type`, `413 image_too_large` (over 10 MB, over 40 megapixels or still over 2 MB
after processing), `400 unreadable_image`, `400 invalid_image` (empty file).

**Attaching.** An uploaded picture is *unattached* until a saved document refers to it. `POST /api/design-documents` and
`PATCH .../{id}` (when `spec` is sent) check every `image_id` in the spec and attach the pictures to that document:
`422 unknown_image` (with `details: [{path, message}]`) for an id that does not exist, `422 image_in_other_document` for
a picture attached to a different document, `422 too_many_images` over 20 distinct pictures, `413
document_images_too_large` when the referenced pictures total more than 8 MB. `preview` and `render` do not refuse a
missing picture; they show the placeholder and a warning. Duplicating a document copies its pictures (a picture belongs
to one document); deleting a document deletes its pictures. **Orphans:** an image older than 24 hours that no document's
spec refers to (never used, or removed from its document) is deleted by `purge` and at start-up.

### Word export (ADR 0017, section 4, slice 2c)

The Word renderer maps the validated spec and the document's theme onto native Word structures (real heading,
body and caption styles built from the theme's fonts, colours and type scale; real bulleted and numbered lists, with
each numbered list restarting at 1; real tables, the data table repeating its header row; shaded and bordered one-cell
tables for buttons, inputs, alerts, cards and dialogs; tables for columns, rows, grids and navigation; bookmarks and
in-document hyperlinks between screens; a header (title and screen name) and footer (page X of Y); one Word *section*, so one
new page, per screen; page size A4/Letter, orientation and margins from the spec's `settings`). It never reads files or
the network; stored pictures are read by id only. **Opening the result in Microsoft Word has not been verified**:
the tests open it with python-docx, check the package structure and the chart parts, and an independent reader
(macOS Quick Look and `textutil`) has displayed it.

| Method | Path | Body or query | Returns |
| --- | --- | --- | --- |
| `GET` | `/api/design-documents/{id}/render?format=docx` | optional `charts=native` (default) or `pictures`; `notes=true` | the `.docx` as an attachment |
| `POST` | `/api/design-documents/render-docx` | `{ spec, design_system_id?, charts?: "native"\|"pictures", notes?: bool }` | the same file for a spec that has **not** been kept; nothing is stored. No id = built-in default theme |
| `GET` | `/api/design-documents/{id}/docx-report` | same query | `200 { filename, size_bytes, charts, report }`; no file |
| `POST` | `/api/design-documents/docx-report` | same body as `render-docx` | `200 { filename, size_bytes, charts, report }`; no file, nothing stored |

**The file.** `Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document`,
`Content-Disposition: attachment; filename="<slug>.docx"` (the slug is lower-case letters, digits and hyphens only; the
saved document's name, or the spec title for an unsaved spec), `X-Content-Type-Options: nosniff`,
`Cache-Control: no-store`, `X-Export-Substitutions: <n>` and `X-Export-Warnings: <n>` (counts of the report below).

**Report** `{ substitutions: [{ node_id, type, message }], warnings: [text] }`. A *substitution* is something Word cannot
do and how it was shown instead: hover and click actions (run only in HTML), `show_if` (shown always), tabs (the
strip, then every panel), collapsibles and accordions (expanded), dialogs (shown open where defined, labelled
"Dialog (shown open)", and linked from the buttons that open them), table sorting, filtering and paging (every row in
stored order), form and input validation (not run), select drop-downs (closed, options listed), toasts (a note under
the button), and charts when exported as pictures. Buttons whose first click action is `navigate`, `open_modal` or
`switch_tab` become in-document links. *Warnings* cover a missing stored picture (a placeholder box is drawn, not an
error), a chart that fell back to a picture, a note that Word has no rounded corners or shadows (squared, with a
heavier bottom/right edge), and any problem the renderer's own structure check found. With `notes=true` the same list
is appended to the file as a final **Export notes** section (a further Word section; the section count is then the
number of screens plus one).

**Charts.** `native` (default) builds an editable Word chart per chart component: the chart XML is written with
python-pptx's chart writer and styled from the theme (series colours from primary, accent, info, success, warning,
danger), the embedded workbook with XlsxWriter, both attached to the package as `/word/charts/chartN.xml` and
`/word/embeddings/Microsoft_Excel_SheetN.xlsx` and drawn with an inline drawing carrying alt text. `pictures` draws each
chart with Pillow (deterministic, 2x scale) and adds the data in a table beneath. If a native chart cannot be built the
renderer uses a picture for that chart and adds a warning; the file is still returned.

**Errors.** `422 invalid_spec` (with `details: [{ path, message }]`) and `413 spec_too_large`, as for create; `422
invalid_option` for `charts` other than `native` or `pictures` on the GET routes (the POST routes refuse it with `422
validation_error`); `422 invalid_format` for a `format` other than `html` or `docx`; `404` for an unknown document or
design system.

### AI layout draft and revision (ADR 0017, section 5, slice 2c)

Both routes go through the shared AI provider layer (Off, Connected service or Copy and paste), return a *draft for
review* and **store nothing**; the owner's Keep or Discard in the editor is the only thing that saves. The prompt is small
by design (about 2,000 tokens of fixed rules, registry, structure rules, one example and theme summary, plus the owner's text; the whole draft prompt
is at most 3,500 estimated tokens at 4 characters per token, because the owner's current service, Groq's free tier,
allows 8,000 tokens a minute for request and reply together). Reply limit 3,500 tokens.

| Method | Path | Body | Returns |
| --- | --- | --- | --- |
| `GET` | `/api/design-ai/status` | | `{ available, mode: off\|connected\|manual, reason, service_label, locality: none\|loopback\|remote\|manual }`; name the service **before** anything is sent |
| `POST` | `/api/design-documents/draft` | `{ instructions (1-4000 chars), design_system_id?, viewport?: desktop\|tablet\|phone, include_full_markdown?: false, manual_response? }` | the result below, or `{ needs_manual: true, prompt, label, service_label, locality }` |
| `POST` | `/api/design-documents/revise` | `{ spec, feedback?: [{ node_id?, screen?, text (1-500) }] (up to 100), pins?: <the exported pins object, or its list>, instructions? (up to 4000), design_system_id?, manual_response? }` | the result below plus `changes`, or `{ needs_manual, ... }` |

`pins` accepts the whole export of the prototype's feedback pins (`{ version, document_title, created_at, pins: [{ n,
screen, node_id, node_type, text, viewport, theme, state_hash }] }`; only `n`, `screen`, `node_id`, `node_type` and `text` are
read, pins with no text are ignored) or just its `pins` list. Typed `feedback` and pins together are at most 100 items.
At least one item with text, or `instructions`, is required.

**Result** (`200`):

```json
{ "spec": { "...": "a valid, normalised page spec" },
  "assumptions": [ { "node_id": "intro", "note": "The wording is invented." } ],
  "warnings": [ "The AI listed no assumptions. Check all copy ... yourself: nothing here is confirmed." ],
  "label": "AI draft — awaiting review",
  "service_label": "llama-3.3-70b-versatile at api.groq.com (Groq (free tier available))",
  "locality": "remote",
  "repaired": false, "attempts": 1 }
```

`repaired` and `attempts` say whether the checker refused the first reply and the one automatic correction round ran
(`repaired: true`, `attempts: 2`, and the warning "The first reply had N problems; the AI corrected them.").

`revise` adds `changes: { added, removed, changed, descriptions: [text] (the first 20), truncated }`, computed by
comparing component ids, types, properties, actions and positions of the current and the revised spec (screens added,
removed or renamed count too). `assumptions` are the model's own list of what it had to invent (copy, data, behaviour),
kept only where well formed and naming a component of the returned spec; the editor shows them as "assumed". `locality`
is `loopback` (a service on this computer), `remote`, or `manual` (Copy and paste). This feature sends text only, so
there is no confirmation flag beyond the existing AI behaviour; the interface names the service first.

**Validation is strict and final.** The reply is parsed for the first JSON object that has `spec` (or is itself a spec),
tolerating a code fence, `<think>` text and prose around it, then checked with the same validator as any spec, plus one
rule only for AI replies: it may not contain `image_id` (the owner adds uploaded pictures). Anything else is refused:
`422 ai_invalid_spec` with `details: [{ path, message }]` (path `$` when there was no usable JSON, for example a reply cut
off by the reply limit). The server never edits the spec itself and stores nothing. **One repair round (connected mode
only):** when the first reply is JSON that fails validation, the model is asked once more with the checker's problems
(at most 25, path and message) and its previous JSON, and the second reply is validated strictly again. If that fails, the
`422` describes the **second** reply and its message ends "(after 2 attempts)"; `details` stays the list of
`{ path, message }`. The repair is skipped (the first `422` stands) when its prompt would exceed 5,500 estimated tokens,
when the reply was not JSON, in Copy and paste mode, or when the second request itself fails. The system prompt also
carries generated STRUCTURE RULES (leaf components, which components take children and actions, a root on every screen,
`screen` or `href` in list items, never both) and one small example spec that a test proves valid.
**Unparseable replies** (for example one stray bracket in a long JSON reply, seen live from `openai/gpt-oss-120b`) also
get the one repair round, with the exact JSON error position; a reply the service says stopped at the reply limit
(`finish_reason: length`) is reported as "cut off at the reply limit" and is not repaired. If the repair request itself
fails (for example the per-minute token limit), the first refusal stands and its message says why. For models whose id
starts `openai/gpt-oss` the request carries `reasoning_effort: "low"` so hidden reasoning does not use the reply allowance
(`complete()` gained optional `reasoning_effort`, `meta` and `json_mode` arguments; existing callers are unchanged). Draft, revise and repair calls use **JSON mode** (`response_format: json_object`) on connected services; if the service answers 400 saying that is unsupported the call is repeated once without it, and manual mode never sends it. The structure rules also ask for the simplest page that satisfies the instruction (shallow nesting).
**Reply limits:** a provider refusal "Request too large ... tokens per minute (TPM or OTPM): Limit N, Requested M" is
retried once with the reply limit lowered by the excess plus 50 tokens; if that leaves under 550 tokens the response is
`503 ai_unavailable` saying the chosen model's free-tier limit (N tokens per minute) is too small for page layouts.

**Manual mode** is the same as every AI feature: the first call returns `{ needs_manual: true, prompt }`; the owner runs
the prompt in any chat tool and calls the same route again with the answer in `manual_response`. **Other errors:**
`503 ai_unavailable` (AI off, no address or model, connection or service error; the message never contains the owner's
text), `413 ai_prompt_too_large` for a `revise` whose current page and feedback exceed 6,000 estimated tokens (connected
service only; Copy and paste has no such limit), `422 invalid_spec` when the current spec sent to `revise` is invalid,
`404` for an unknown design system, `422 validation_error` for input limits. The audit row (`GET /api/ai/usage`) records
the feature (`design_draft` or `design_revise`), provider, model, sizes and duration, never any text.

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

## Project standards adoption (ADR 0020, slices 1 and 2)

Both endpoints are `POST` because they take a body and run a read-only review, but they return `200` and change nothing: the
project folder is only read, nothing is stored, and the review is kept in memory for ten minutes. `/apply` and `/undo` (slice 2, below) are the only routes that write. The folder rules are those of registered folders and local analyses (`repo_analyzer.local.validate_folder`:
resolved real path, symlinks never followed, system and sensitive areas refused with one generic message, secret-looking files
never opened).

| Method | Path | Summary |
| --- | --- | --- |
| `POST` | `/api/standards/recommend` | Runs the review of the source and returns stack, existing conventions and recommendations |
| `POST` | `/api/standards/preview` | Returns the exact files (path, full text, SHA-256), the chosen recommendations, warnings and a confirmation token |

Request fields, both endpoints: `source` `{ kind: "project" | "folder" | "analysis", id: uuid }` (`project`: the project's
connected codebase folder; `folder`: a registered document folder; `analysis`: a finished local repository analysis, whose
stored review is reused) and `agent_targets` (a non-empty list of `claude_code`, `generic`; default both). `/preview` adds
`selected` (recommendation ids, each from the last `/recommend` result), `folder_name` (default `engineering-standards`; one
safe path segment of 1 to 64 letters, digits, dots, hyphens or underscores, starting with a letter or digit, not existing in
the project in any letter case) and `pointer_files` (`CLAUDE.md`, `AGENTS.md`; each only if offered for the chosen targets
and absent from the project root; one that exists is left out with a warning).

`/recommend` returns `{ source: {kind, id, label}, review: {generated_at, summary, limitations, reused_analysis,
code_map_available}, stack: {language, languages, frameworks, test_runner, package_manager, lint_tools, format_tools, commands,
supported, note}, existing_conventions: [{id, label, detail}], recommendations: [...], folder: {default_name, available,
problem}, pointer_files: [{file, target, exists}], handover }`. Each recommendation: `id` (stable, `std.*`), `title`, `reason`,
`finding_rule_ids`, `effort` (`S`/`M`/`L`), `risk` (`low`/`medium`/`high`), `default_selected`, `advice_only` (an owner action
the agent is told not to do), `category`, `phase` (`owner`, `baseline`, `tooling`, `structure`) and `plan_step`
`{action, verify, commit_message}`.

`/preview` returns `{ source, folder_name, files: [{path, kind: "standards" | "pointer", text, sha256, size}], total_bytes,
max_bytes (204800), recommendations, warnings, handover, writes_nothing: true, confirmation: {token, expires_at,
content_hash} }`. The token is an HMAC over the source, real folder, folder name, content hash and an expiry (15 minutes), signed
with a secret generated for each server process; `/apply` verifies it before writing, so a restart invalidates open previews.

Errors: `404 not_found` (unknown source), `409 review_not_ready` (an analysis that has not finished), `403
repo_analyzer_disabled`, `422 validation_error` (body fields; a folder that cannot be used; an unusable folder name, with
`details[0].field = "folder_name"`; an unknown recommendation or an unoffered pointer file) and `422 preview_too_large` (over
200 KB; not truncated).

### Apply and undo (slice 2, the only write path)

| Method | Path | Summary |
| --- | --- | --- |
| `POST` | `/api/standards/apply` | Writes the previewed files as one new folder at the project root; `201` |
| `POST` | `/api/standards/undo` | Removes the files the manifest lists whose SHA-256 still matches; `200` |
| `POST` | `/api/standards/progress` | Re-reviews the project against `review-baseline.json` in the adopted folder; returns `comparison` (new, fixed, still open) and plan steps. Writes nothing; `422 baseline_invalid` for an unreadable baseline |

`/apply` takes the `/preview` fields (`source`, `agent_targets`, `selected`, `folder_name`, `pointer_files`) plus
`confirmation_token` (from `/preview`) and `confirm: true`. The server rebuilds the preview itself and ignores any file text in
the request; the token must match this source, real folder, folder name and content hash and be unexpired. It writes into a
temporary sibling folder, flushes, then renames it into place; ticked pointer files (`CLAUDE.md`, `AGENTS.md`) are created
exclusively and only if absent (one that has appeared since the preview is skipped and reported). `manifest.json` is written
last. Returns `{ folder_name, applied_at, written: [{path, sha256, size}], skipped: [{path, reason}], handover }`; `written`
includes the manifest (its own hash is not in its list). Errors: `409 folder_exists` (a file or folder of that name exists, in
any letter case, a link included; nothing is written), `409 confirmation_invalid` (tampered, expired, other project or folder,
or the options differ from the previewed ones), `422` (`confirm` not true; unusable folder name; unsafe project folder), and the
slice 1 errors. A second apply with the same token fails with `folder_exists`. An unexpected failure returns `500` and leaves
no folder, temporary folder or new pointer file.

`/undo` takes `source`, `folder_name` and its own `confirm: true`. It reads `<folder>/manifest.json` (a regular file, at most
1 MB, no links) and refuses with `422 manifest_invalid` if it is missing, malformed, names another folder, or lists a path other
than `<folder>/<plain name>` or a root pointer name. Returns `{ folder_name, removed, kept: [{path, reason}], missing,
folder_removed }`. Files edited since, files not listed and links are kept and reported; the manifest is removed only when every
listed file is gone, and the folder only when it is then empty. `404 folder_missing` if the folder does not exist; `422
unsafe_folder` if it is a link.

## AI use register (ADR 0022, slice 2)

The owner's own judgements about each AI use. The owner confirms every score; nothing is scored automatically. Free text is
passed through the privacy filter (secrets redacted, names masked) and size-limited; prompts, code and secrets are never
stored. All routes sit behind the request guard. The autonomy scale, guardrails and override controls are labelled in the API
as "workspace scale, inspired by the AI Capability Governance playbook (CC BY 4.0); not copied".

| Method | Path | Summary |
| --- | --- | --- |
| `GET` | `/api/ai-governance/reference` | Dimensions with a guide per score 1 to 5, bands, tier controls, six autonomy levels with the named human role, 7 guardrails, 4 override controls, evidence labels, outcomes, decision rules |
| `GET` | `/api/ai-governance/uses` | List: id, name, kind, tier, total, scored count, weak-evidence count, latest outcome and review date |
| `POST` | `/api/ai-governance/uses` | Create (201); returns the full use |
| `GET` / `PATCH` | `/api/ai-governance/uses/{id}` | Read; partial update (the tier is recomputed; `scores`, `guardrails` and `override_controls` replace the whole map) |
| `DELETE` | `/api/ai-governance/uses/{id}?confirm=true` | Deletes the use and its decision history (204); without `confirm=true`, `400 confirmation_required` |
| `POST` | `/api/ai-governance/uses/{id}/decisions` | Append a decision (201). There is no update or delete route for a decision |
| `GET` | `/api/ai-governance/uses/{id}/decisions` | History, newest first |
| `GET` | `/api/ai-governance/summary` | Counts by tier and by latest outcome, overdue reviews, uses without a decision, weak-evidence counts |
| `GET` | `/api/ai-governance/uses/{id}/review-evidence` | Evidence suggestions from the linked repository review (slice 3). Suggests, never scores; writes nothing. `409 no_repository_link` if the use has no `repo_analysis_id`, `409 review_not_ready` if the analysis has no stored review, `404` for an unknown use |
| `POST` | `/api/ai-governance/uses/{id}/review-evidence/apply` | Body `{suggestion_ids: [..]}` (1 to 20). Appends the chosen evidence to each dimension's reason; unknown id gives `422` and nothing changes |
| `GET` | `/api/ai-governance/uses/{id}/export?format=docx` | One assessment as a document (`docx` default, `pdf`, `pptx`, `md`); other values give `422` |
| `GET` | `/api/ai-governance/export?format=docx` | The register summary as a document (same formats) |
| `POST` | `/api/ai-governance/uses/starters` | Returns (does not save) five unscored draft templates for this workspace's own AI features |

**Review evidence (slice 3).** The response has `agent_setup_status` (`tooling_detected`, `none_detected` with the text "No
AI-agent tooling was detected...", or `no_agent_setup_section` for a review generated before that category), `review_taken_at`,
`review_date`, `staleness_note` (set when the review is older than the use's last change), `numeric_score_suggested: false`,
and `suggestions`. Each suggestion has `id` (a family: `tooling_detected`, `permissions_unbounded`, `prompts_disabled`,
`constraint_not_enforced`, `hooks_missing_script`, `mcp_unpinned`, `secrets_in_config`, `sensitive_files`, `instruction_risk`,
`instruction_conflict`, `setup_hygiene`), `dimension`, `evidence_text` (this workspace's wording), `evidence_label`
(`verified_fact`), `source` (`repository review (rule ids)`), `suggested_direction` (`raises` or `informational`), `rules`
(rule id, findings, occurrences) and up to 5 `paths` with `paths_total`. No score is suggested. Apply returns
`{applied: [{id, dimension, truncated}], skipped: [{id, reason}], use}`: the text is added after the existing reason as
"From repository review, <date>: ...", never replacing it; the label becomes `verified_fact` only if it was `unresolved`; scores
are never changed; the tier is recomputed. A reason is cut at 500 characters with a visible "…" (`truncated: true`). A
dimension that is not yet scored is `skipped` (`dimension_not_scored`), as is text already applied (`already_applied`) or a
reason with no room (`no_room_in_reason`). Exports are rule-generated (no AI), pass the privacy filter, and download as
attachments with `X-Content-Type-Options: nosniff`, `Cache-Control: no-store` and an ASCII filename.

A use: `name` (1 to 120), `description` (2,000), `kind` (`workspace_feature`, `agent_on_project`, `external_tool`, `other`),
`project_id` and `repo_analysis_id` (optional; must exist; set to null if that row is later deleted), `capability_class`
(`generative`, `agentic`, `declarative`, or null), `autonomy_level` (1 to 6 or null), `scores`, `guardrails` and
`override_controls` (maps of id to true or false; unknown ids are refused). `scores` is keyed by the ten dimension ids
(`usage_adoption`, `audience_reach`, `business_impact`, `decision_impact`, `data_information`, `autonomy_level`,
`irreversibility`, `integration_dependencies`, `risk_compliance`, `public_consequence`); each value is `{score 1..5, label,
reason (500)}`, `label` one of `verified_fact`, `organisation_reported`, `supplier_claim`, `interpretation`, `recommendation`,
`unresolved` (default). A dimension left out is unscored.

The full use also returns `assessment`: `total` (10 to 50, or null), `partial_total`, `tier` (`low` 10 to 20, `moderate` 21 to
30, `high` 31 to 40, `very_high` 41 to 50, or `incomplete`), `missing`, `weak_evidence_count` and `weak_evidence` (a score
labelled `unresolved`, or with no reason, is counted and shown, never hidden), `explanation` (`contributions` per dimension with
the guide text for the chosen score, `drivers` highest first, `summary`) and `required_controls` (text per tier). A tier is only
given when all ten dimensions are scored; otherwise it is `incomplete` and no tier is guessed. Low starts at 10 (the arithmetic
minimum); the playbook states 12 to 20 because 12 was its lowest practical score. `status` is `assessed` only when all ten are
scored and the capability class and autonomy level are set, otherwise `draft`.

Decision body: `outcome` (`approve`, `approve_with_conditions`, `pilot`, `restrict`, `extend`, `stop`), `reason` (required,
2,000), `conditions` (required for `approve_with_conditions` and `restrict`), `decided_by` (default `owner`), `decided_on`
(default today), `review_by` (optional, must be after `decided_on`). The server takes the `snapshot` (scores, total, tier,
autonomy, capability class, guardrails, override controls, weak-evidence count) from the use's current state; any snapshot
in the request is ignored. A use that is not fully scored accepts only `pilot` or `stop` (`409 use_incomplete`).

Errors: `404 not_found`; `400 confirmation_required`; `409 use_incomplete`; `422 validation_error` with `details[0].field`
(for example `scores.irreversibility.label`, `conditions`, `review_by`).

`/summary` returns `{ total_uses, by_tier (including incomplete), by_outcome (each use counted once, by its latest decision),
overdue_reviews [{id, name, outcome, review_by, days_overdue}] (latest decision only), uses_without_decision [{id, name}],
weak_evidence {uses_affected, scores_affected}, as_of }`.

## Uploads

`POST /api/voice/notes` takes `multipart/form-data` (`audio`, `title`, optional `project_id`).
Accepted types: WebM, Ogg, MP4/M4A, MP3, WAV, AIFF; maximum size `MAX_UPLOAD_MB` (default 50).
Returns 503 `transcription_unavailable` when no provider is configured — nothing is stored.

`POST /api/image-prompt/extract` takes `multipart/form-data` (see above); PNG, JPEG, WebP, GIF (first
frame) and BMP by signature, at most 10 MB (the guard refuses a declared body over 11 MB with 413).

To regenerate this table: `curl -s localhost:8010/openapi.json` and list `paths`.

## System design analysis (ADR 0023, slices 2 and 3)

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/system-design/analyse` | Analyses a connected project, registered folder or stored local analysis, saves the report (never the path) and returns it with `id`, `analysed_at` and `comparison` |
| `GET` | `/api/system-design/analyses` | Lists saved analyses (newest first; 20 kept per folder) |
| `GET` | `/api/system-design/analyses/{id}` | One saved analysis with current waivers applied |
| `PUT` | `/api/system-design/analyses/{id}/findings/{key}/waiver` | Accepts a policy finding: `reason` (10+ characters), `owner`. `409 defect_not_waivable` for defects; `404` for an unknown key |
| `DELETE` | `/api/system-design/analyses/{id}/findings/{key}/waiver` | Removes the acceptance |
| `GET` | `/api/system-design/analyses/{id}/export?format=docx\|pdf\|pptx\|md` | Downloads the report; `nosniff`, `no-store` |

Body: `{ source: { kind: "project" | "folder" | "analysis", id }, constraints?: { users?, requests_per_second?, availability_target_percent?, data_gb? } }`.
Every constraint is optional and positive; `availability_target_percent` must be below 100. Response: `{ source, version, generated_at,
model, checklist[13], findings[], trade_offs[], diagram: { nodes, edges, note }, verdict, summary, constraints, availability, limitations }`.
Status values are `present`, `partial`, `missing`, `not_determinable`; basis values are `stated`, `inferred`, `unknown`. Refusals use the
standard error shape (`422` for invalid input or an unreadable folder, `404` for an unknown source). The server never returns a folder path.
