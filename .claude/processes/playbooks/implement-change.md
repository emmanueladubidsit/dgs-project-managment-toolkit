# Playbook — implement a change

**Purpose:** the project's step order for any code change. Written from the rules in `CLAUDE.md` and `.claude/governance/`; adds no new requirements.
**Read when:** implementing a fix, feature, migration or UI change.

1. Confirm the requirement and acceptance criteria. If scope, architecture, data, security or integrations are affected, stop for owner approval (`governance/change-control.md`).
2. Read only the module's code and tests plus the doc named in `ROUTER.md`. Prefer `graphify-out/` for code questions.
3. Implement in small steps. Validate untrusted input at boundaries; keep business rules on the backend.
4. Add or update tests. Tests use `dgs_workspace_test` only.
5. Verify: `make test`, `make check`; `make e2e` for user journeys (needs API on 8010 and `make web-prod`). Record actual results.
6. Update affected docs and add an entry to the session log in `docs/IMPLEMENTATION_ROADMAP.md` (`processes/playbooks/session-report.md`).
7. Refresh the graph with `/graphify . --update`. Leave changes uncommitted unless the owner asks.
