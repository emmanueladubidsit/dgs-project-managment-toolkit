# Task router

Find the row that matches the task. Read **only** the documents in its Read column — nothing else
unless you hit a specific gap. Paths are relative to `.claude/` unless they start with `docs/`,
`README.md` or `backend/`/`frontend/`. Always read `README.md` and `docs/IMPLEMENTATION_ROADMAP.md`
first when starting a session (see CLAUDE.md); they are not repeated below.

| Task type | Read (only these) | Skill | Agent | Implement | Verify |
| --- | --- | --- | --- | --- | --- |
| Fix a bug or make a small change in one module | The module's code and tests; `docs/ARCHITECTURE.md`; `processes/playbooks/implement-change.md` | – | `implementer` | `implementer` | `test-runner` (`make test`, `make check`) |
| Build a new feature | `processes/playbooks/development-task.md`; `processes/playbooks/implement-change.md`; `docs/PRODUCT_REQUIREMENTS.md`; the matching module in `vision/product-modules.md` only if the requirement is unclear | – | `implementer` | `implementer` | `test-runner` |
| Change database models or migrations | `processes/playbooks/data-and-migrations.md`; `docs/DATABASE_DESIGN.md` | – | `implementer` | `implementer` (Alembic via `uv run`) | `test-runner` (tests use `dgs_workspace_test` only) |
| Change an API contract | `docs/API_DESIGN.md`; `governance/change-control.md` | – | `implementer` | `implementer` | `test-runner` |
| Change the interface | `processes/playbooks/ui-change.md`; `docs/DESIGN_SYSTEM.md` | – | `implementer` | `implementer` | `test-runner` (`make e2e` for journeys) |
| Write or run tests; judge a quality gate | `governance/testing.md`; `docs/TESTING_STRATEGY.md` | – | `test-runner` | – | `test-runner` |
| Security or privacy review | `governance/security.md`; `docs/SECURITY_AND_PRIVACY.md` | `security-review` | `security-reviewer` | – | `security-reviewer` returns findings; `implementer` fixes only after approval |
| Assess a module or the codebase | `processes/discovery.md`; `docs/ARCHITECTURE.md` | `assess-project` | `code-assessor` | – | Findings cite files and lines |
| Architecture or technology decision, new ADR | `governance/engineering-standards.md`; `governance/change-control.md`; the latest file in `docs/DECISIONS/` | – | – (needs owner approval) | Write the ADR in `docs/DECISIONS/` | Owner approval |
| Update documentation | `governance/documentation.md`; the doc being changed | – | `docs-updater` | `docs-updater` | Links resolve; claims match code |
| End a working session / update the roadmap log | `processes/playbooks/session-report.md`; `governance/records.md` | `session-end-report` | `docs-updater` | `docs-updater` | Test results quoted are ones actually run |
| Weekly or monthly review | `processes/planning.md`; `governance/records.md` | `periodic-review` | `docs-updater` | `docs-updater` | Planned vs actual compared from the roadmap |
| Status update for the owner | `docs/IMPLEMENTATION_ROADMAP.md` | `status-update` | – | – | Every claim traceable to the roadmap or a test run |
| Release readiness | `governance/definition-of-done.md`; `governance/source-control.md` | `release-readiness` | `security-reviewer`, `test-runner` | – | Owner acceptance |
| Commit, branch or PR | `governance/source-control.md` | – | – | Only when the owner asks | `make check` |
| Push, pull, merge, protect main; review a contributor's change; handle a feature request from someone who is not an owner | `governance/collaboration.md`; `.claude/OWNERS` | – | – | Suggestion and prototype only for contributors | `make guard` |
| Set up this way of working in another repository | `.claude/guides/standard-setup.md` | – | `implementer` | `implementer` | The guide's section 8 checks |
| Deployment or environment change | `processes/playbooks/deploy.md`; `docs/DEVELOPMENT_SETUP.md` | – | `implementer` | `implementer` | Run the documented steps; label unverified ones |
| Plan against a deadline | `processes/planning.md` | – | – | – | – |
| Explain how something works | The relevant code | `explain-capability` | – | – | References are real paths |
| Product intent or scope question | `vision/product-purpose.md`; one module in `vision/product-modules.md` | – | – | – | – |
| Design-system, architecture or data-model intent | `vision/target-architecture.md` (only the section needed) | – | – | – | – |
| Release scope or acceptance criteria | `vision/delivery-strategy.md` | – | – | – | – |
| Introduce the standard to a new or inherited project | `processes/initial-execution.md`; `processes/discovery.md` | `assess-project` | `code-assessor` | – | – |

Agents are defined in `agents/`; skills in `skills/`. Material that is done lives in
`history/archive/` and should be read only when original wording is needed.
