# Development setup

## Prerequisites

| Tool | Version used | Purpose |
| --- | --- | --- |
| Docker Desktop | 29.x | Runs PostgreSQL 17 (optional — see below) |
| uv | 0.13+ | Python 3.13 environment for the backend (`backend/.venv`) |
| Node.js | 20+ (tested on 26) | Frontend |

You never need to activate the Python virtual environment: run backend commands through
`uv run …` (or `make …`). Activating `backend/.venv/bin/activate` also works if you prefer.

## First run

```bash
make setup       # starts the database, creates backend/.env, installs dependencies, migrates
make api         # http://localhost:8010  (OpenAPI docs at /docs)
make web         # http://localhost:3010
```

### Ports

| Service | Port | Change it with |
| --- | --- | --- |
| Web app | 3010 | `frontend/package.json` scripts |
| API | 8010 | `make api` / `uvicorn --port`, plus `API_ORIGIN` for the frontend and `CORS_ORIGINS` for the backend |
| PostgreSQL | 5433 | `POSTGRES_PORT` in `.env` and `DATABASE_URL` in `backend/.env` |

These deliberately avoid the common 3000/8000/5432, which other local projects often use.

### Optional: local voice transcription

```bash
make voice        # installs faster-whisper into backend/.venv
```

The first transcription downloads the Whisper “base” model (~150 MB) from Hugging Face; after that it
runs offline. Settings in `backend/.env`: `TRANSCRIPTION_PROVIDER` (`auto` / `none`),
`WHISPER_MODEL` (`tiny`, `base`, `small`…; larger is more accurate and slower), `VOICE_RETENTION`
(`delete` — default — or `keep`).

### Optional: AI assistant (no new cost)

Choose a mode in **Administration → AI assistant**:

- **Free local model (recommended):** install [Ollama](https://ollama.com), then
  `ollama pull llama3.1:8b` (≈ 5 GB; larger models such as `qwen3:14b` answer better and fit in
  48 GB RAM). Pick the *Ollama* preset, **Save**, then **Test connection**. Private and offline.
- **Organisation AI service:** pick *Organisation AI gateway / Azure OpenAI*, enter its
  OpenAI-compatible address and model, and put the key in `backend/.env` as `AI_API_KEY=…`
  (restart the API). Use only services your organisation approves for this data.
- **Copy and paste:** works with any chat you already use, including a free ChatGPT account (which
  has no API). The app shows the prompt; you paste the answer back.

### Optional: Claude Code sync

Connect each project's folder on its Codebase tab — that is all. Sync reads git and the progress
files Claude Code keeps in the folder (PROGRESS.md, `.claude/issues`, worklogs, backlogs) locally;
no Claude Code configuration is changed (ADR 0009). Direct Claude tools (MCP command and hooks) are
optional under **Administration → Claude Code**; use them only if your organisation allows it. `SYNC_INTERVAL_SECONDS` (default 180, `0` to disable) controls background git sync.

### Seeding your own projects

`make seed-projects` loads project specs from `backend/data/seed/projects/*.json` — milestones,
tasks (completed work keeps its real completion date), decisions, knowledge and read-only document
indexes. The folder is git-ignored because it describes your own work. Re-running is safe: projects
that already exist are skipped. The format is documented at the top of `backend/app/seed_projects.py`.

## Configuration

- `backend/.env` (from `backend/.env.example`): `DATABASE_URL`, `TEST_DATABASE_URL`,
  `CORS_ORIGINS` (default `http://localhost:3010,http://127.0.0.1:3010`: open the web app at either), `LOG_LEVEL`, `PROJECTS_ROOT` (the recommended projects folder, default
  `~/Projects`; changeable in Administration → Projects folder), `REPO_ANALYZER_STALE_MINUTES`
  (minutes without a status change before a running analysis counts as interrupted, default 20)
  and `ALLOWED_HOSTS` (Host names the **whole API** accepts, any port; defaults `localhost`, `127.0.0.1`,
  `[::1]`, `host.docker.internal`; add a container-internal name only if a container reaches the API
  under it). Both feed the app-wide request guard: see SECURITY_AND_PRIVACY.md.
- `frontend/.env.local` (optional, from `frontend/.env.example`): `API_ORIGIN`.
- Root `.env` (optional, from `.env.example`): Docker Compose database credentials and port.

The defaults are local-only development credentials. Never commit `.env` files (they are git-ignored).

## Running without Docker

Use any PostgreSQL 14+ you already have:

```sql
CREATE USER dgs WITH PASSWORD 'choose-a-password';
CREATE DATABASE dgs_workspace OWNER dgs;
CREATE DATABASE dgs_workspace_test OWNER dgs;
```

Then set `DATABASE_URL` and `TEST_DATABASE_URL` in `backend/.env` to point at it (for example
`postgresql+psycopg://dgs:choose-a-password@localhost:5432/dgs_workspace`) and run `make migrate`.

## Viewing the data in pgAdmin

The workspace database is PostgreSQL 17 in Docker (`dgs-workspace-db`), stored on the persistent
volume `project-managment-toolkit_dgs_pgdata`, so history survives restarts of the app, Docker and
the computer. To browse it in pgAdmin 4:

1. Start the database (`make db`; Docker Desktop must be running).
2. In pgAdmin: **Tools → Import/Export Servers → Import**, choose `docs/pgadmin-servers.json`, or
   register a server by hand: host `localhost`, port **5433**, maintenance database `dgs_workspace`,
   user `dgs`, password `dgs_local_dev` (local development only; see `docker-compose.yml`).
3. Open **DGS Workspace → Databases → dgs_workspace → Schemas → public → Tables**. History is in
   `task_activity` (every task change), `work_logs`, `reports`, `suggestions` and `code_events`.

Browse and query freely, but make changes through the app: editing rows by hand bypasses its rules
and history. `dgs_workspace_test` is the test database and is emptied by every test run. Keep using
`make backup` for backups.

## Backups and restore

```bash
make backup                                    # writes backups/workspace-YYYY-MM-DD-HHMM.dump
docker exec -i dgs-workspace-db pg_restore -U dgs -d dgs_workspace --clean --if-exists < backups/<file>.dump
```

Restoring with `--clean` **replaces** current data — take a fresh backup first. The database
lives in the Docker volume `dgs_pgdata`; `docker compose down` keeps it, `docker compose down -v`
**deletes it permanently**.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| App shows “Server unavailable” | The API is not running. Start it with `make api`, then check `http://localhost:8010/api/health`. |
| `address already in use` | Another program holds the port. `lsof -nP -iTCP:<port> -sTCP:LISTEN` shows which; stop it or change the port (see Ports). |
| `next dev`: “Another next dev server is already running” | A previous dev server for this folder is still running. Stop it (it prints the PID), or use `make web-prod`. |
| Docker: `mkdir /host_mnt/...: operation not permitted` | macOS blocks Docker from folders on the Desktop. The Compose file deliberately uses no bind mounts; do not add any here. |
| Dev overlay: “Could not validate `instant`” on every page | Expected only if `experimental.instantInsights` was removed from `next.config.ts`. Pages render in the browser only, so implicit instant validation is set to `manual-warning`. Restart `make web` after changing the config. |
| Database connection refused | `make db`, then `docker ps` should list `dgs-workspace-db`. |
| Recording says the microphone is blocked | Allow microphone access for `localhost:3010` in the browser's site settings. |
| “Transcription unavailable” | Run `make voice`, restart the API, or type/paste text instead. |
| Folder registration refused | Use a full path to a specific project folder; system folders and your whole home folder are not allowed. On macOS the terminal running the API may need Files & Folders permission. |
| Tests refuse to run | The suite only runs against a database whose name contains `test`. Check `TEST_DATABASE_URL`. |

## Working with Claude Code in this repository

Start each session by reading `README.md`, `docs/IMPLEMENTATION_ROADMAP.md` and the docs for
the module you are changing. A graphify knowledge graph of the code lives in `graphify-out/`
(git-ignored); query it with `/graphify query "…"` instead of re-reading files, and refresh it
with `/graphify . --update` after a change.

## Docker for the database and web app; API on the Mac

`docker compose up -d --build` starts PostgreSQL and the web app (`restart: unless-stopped`, so
they return when Docker Desktop launches; enable Docker Desktop → Settings → General → "Start
Docker Desktop when you sign in"). The **API runs on the Mac** (`make api`, port 8010) so it can
read your project folders, which a container cannot do without macOS granting Docker access to
the Desktop folder. The web container reaches it at `http://host.docker.internal:8010`
(baked in at build time via `API_ORIGIN`).

- Web http://localhost:3010 · API http://localhost:8010/docs (both bound to localhost).
- The API starts at login through the launch agent `~/Library/LaunchAgents/com.dgs.workspace-api.plist`
  (restarts if it stops; log: `~/Library/Logs/dgs-workspace-api.log`). Stop it with
  `launchctl bootout gui/$(id -u)/com.dgs.workspace-api` (needed before running `make api`);
  start it again with `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.dgs.workspace-api.plist`.
  It runs `uv run uvicorn` from `backend/`, so it uses the code on disk; restart it after backend
  changes with `launchctl kickstart -k gui/$(id -u)/com.dgs.workspace-api`.
- Rebuild the web image after frontend changes: `docker compose up -d --build web`.
- Optional containerised API: `docker compose --profile container-api -f docker-compose.yml -f
  docker-compose.projects.yml up -d api` (needs the macOS permission above; stop `make api` first).
