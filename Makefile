# Convenience commands. Run from the repository root.
.PHONY: setup db api web web-prod migrate seed seed-projects voice test e2e check backup doctor help approval rules-reference corpus-metrics hooks guard

setup: db
	cd backend && [ -f .env ] || cp .env.example .env
	cd backend && uv sync
	cd frontend && npm install
	$(MAKE) migrate
	$(MAKE) seed

db:
	docker compose up -d db
	@until docker exec dgs-workspace-db pg_isready -U dgs >/dev/null 2>&1; do sleep 0.5; done
	@docker exec dgs-workspace-db psql -U dgs -d dgs_workspace -tc \
	  "SELECT 1 FROM pg_database WHERE datname='dgs_workspace_test'" | grep -q 1 || \
	  docker exec dgs-workspace-db psql -U dgs -d dgs_workspace -c "CREATE DATABASE dgs_workspace_test"
	@echo "PostgreSQL ready on localhost:5433"

migrate:
	cd backend && uv run alembic upgrade head

seed:
	cd backend && uv run python -m app.seed

seed-projects:  ## load your own projects from backend/data/seed/projects/*.json (git-ignored)
	cd backend && uv run python -m app.seed_projects

voice:  ## optional: local Whisper transcription (~150 MB model downloads on first use)
	cd backend && uv sync --extra voice

api:
	cd backend && uv run uvicorn app.main:app --reload --port 8010

web:
	cd frontend && npm run dev

web-prod:
	cd frontend && npm run build && npm run start

test:
	cd backend && uv run pytest
	cd frontend && npm test

e2e:
	cd frontend && npx playwright test

check:
	cd backend && uv run ruff check app tests && uv run ruff format --check app tests
	cd frontend && npm run lint && npm run typecheck
	python3 scripts/check_workspace.py
	python3 scripts/gen_rules_reference.py --check

backup:
	mkdir -p backups
	docker exec dgs-workspace-db pg_dump -U dgs -Fc dgs_workspace > backups/workspace-$$(date +%F-%H%M).dump
	@echo "Backup written to backups/ (git-ignored)"

doctor:  ## read-only health check of ports, database, AI key presence, containers and backups
	python3 scripts/doctor.py

approval:  ## list reasons the working tree needs owner approval (never approves or blocks)
	python3 scripts/needs_approval.py

rules-reference:  ## regenerate the rule tables in docs/REPO_REVIEW_RULES.md from the rule registry
	python3 scripts/gen_rules_reference.py

corpus-metrics:  ## re-measure rule precision/recall on the fixture corpus, then regenerate the rule tables
	cd backend && UPDATE_CORPUS_METRICS=1 uv run pytest tests/test_review_corpus.py -q
	python3 scripts/gen_rules_reference.py

help:  ## list the commands
	@grep -hE '^[a-z-]+:.*## ' Makefile | sed 's/:.*## /\t/' | sort

hooks:  ## install the commit and push guards (blocks secrets, venvs, main pushes by contributors)
	git config core.hooksPath scripts/git-hooks
	@echo "Git hooks installed (core.hooksPath = scripts/git-hooks)"

guard:  ## check this branch against the contribution rules (what CI checks)
	python3 scripts/contribution_guard.py --base origin/main
