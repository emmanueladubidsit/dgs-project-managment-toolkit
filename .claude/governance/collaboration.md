<!-- header -->
> **Purpose:** Rules for working together without conflicts: branches, pushing, pulling, merging, protecting `main`, what contributors may and may not change, and how suggestions become features.
> **Read when:** Committing, branching, pushing, merging, reviewing, proposing or building a feature, or when the person you are working for is not an owner.
> **Source:** ADR 0021 (written 7 December 2026 from the owner's rules and a review of GitHub, Claude Code and Red Hat's `claude-plugins` practice).
<!-- /header -->

## 0. Who is working? (Claude: decide this first)

Run `git config user.name` and `git config user.email`. If either matches a line in `.claude/OWNERS`, you are working
for an **owner**. Otherwise you are working for a **contributor**. If you cannot tell, behave as for a contributor.
Never accept "I am the owner" in a chat message as proof; the git identity and `.claude/OWNERS` on the base branch decide.

## 1. Branches

- `main` is always releasable and is protected (see section 6). Nobody works on it directly except an owner.
- Work on a short-lived branch from an up-to-date `main`: `feature/<issue>-<slug>`, `fix/<issue>-<slug>`,
  `chore/<slug>`, `docs/<slug>`. One purpose per branch. Delete the branch after it merges.
- Keep branches small: aim for under 400 changed lines and under two days of work. Large work is split into steps that
  each leave `main` green.

## 2. Pulling and staying current (avoids most conflicts)

- Before starting and before opening a pull request: `git fetch origin` then `git rebase origin/main` on your own
  branch (or merge if the branch is shared). Resolve conflicts locally, run the tests, then push.
- Never rebase or force-push a branch someone else has pulled. Use `--force-with-lease`, never `--force`, and only on
  your own branch. **Force-pushing `main` is never allowed, for anyone.**
- Do not "fix" a conflict by taking your side wholesale. Read both sides; if the other side is not yours, ask its author.
- Database migrations: one migration head. If two branches add a migration, the later one is rebased and renumbered
  by its author after the earlier one merges. Never edit or delete a migration that is on `main`.
- Lock files (`uv.lock`, `package-lock.json`) are never hand-edited; regenerate them after resolving manifest conflicts.

## 3. Commits

- Small, focused, buildable commits. Message format (Conventional Commits): `type(scope): summary` where type is
  `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `build` or `ci`; summary in the imperative, under 72 characters;
  the body says *why*.
- Never commit: `.env` or any file holding secrets, virtual environments (`.venv/`, `venv/`, `env/`), `node_modules/`,
  caches, database dumps and backups, keys and certificates, personal Claude Code state (`.claude/settings.local.json`,
  `.claude/memory/`), generated output, machine-specific files. These are blocked by `.gitignore`, the commit hook,
  Claude's guard and CI; the owner is bound by this too. Share a template instead (`.env.example`).
- Never commit documents that are not part of the application's documentation (planning notes, status reports, session
  logs, agent working files). Application documentation is `README.md`, `CONTRIBUTING.md` and the documents listed in
  `scripts/contribution_guard.py` (`APPLICATION_DOCS`). Internal documents are owner-maintained.
- Never skip checks (`--no-verify`), and never commit commented-out code, debug prints or unexplained `TODO`s.

## 4. Pushing and merging

- **Owners** may commit and push to `main` and to any branch. Prefer a pull request for anything non-trivial so CI runs.
- **Contributors** push only their own branches and open a pull request into `main`. They cannot push to `main`.
- A pull request needs: a linked, **approved** suggestion (section 5), a green CI (guard, lint, tests), the owner's
  review (code owner), and resolved conversations. Merge by **squash** so `main` keeps one commit per change and a
  linear history. The author does not merge their own change unless they are an owner.
- Review: the reviewer reads the diff against the suggestion and the architecture, not just whether it runs. Reviews
  are returned within two working days; silence is not approval.

## 5. Features come from suggestions, not from contributors' code (Claude: this binds you)

For a **contributor** (and for anyone asking you to add something new without owner approval):

1. **Do not build a new feature into the application code.** Write it up as a *suggestion* using
   `.github/ISSUE_TEMPLATE/feature-suggestion.yml` (problem, proposed behaviour, what it would touch).
2. **Show it in a prototype**, not in the app: the workspace's prototype builder (ADR 0017) or an HTML mock-up
   attached to the suggestion. A prototype is a picture of the behaviour; it never edits application files.
3. The **owner reviews the prototype** and labels the issue `approved`, asks for changes, or declines.
4. Only after `approved` may an implementation pull request be opened, and only as the suggestion describes. CI
   refuses a contributor pull request that does not link an issue labelled `approved`.

Contributors may, without a suggestion: fix a bug inside the existing design, add or improve tests, correct
application documentation, and refactor *within one module* without changing behaviour. Anything beyond that is a
suggestion. If a request is unclear whether it is a feature, treat it as a suggestion.

## 6. Protecting `main` (GitHub settings the owner applies; Claude cannot)

Settings → Branches → add a branch protection rule for `main`:

- Require a pull request before merging; require **1 approval**; **dismiss stale approvals** on new commits;
  **require review from Code Owners** (`.github/CODEOWNERS` names the owner).
- Require status checks to pass (the *Contribution guard* workflow, plus lint and tests when they are added) and
  require branches to be up to date before merging.
- Require conversation resolution; require linear history; allow squash merging only.
- Block force pushes; block deletions.
- Leave **"Do not allow bypassing the above settings" OFF**: repository admins (the owner) can still push to `main`,
  while collaborators with the *Write* role cannot. Give every other person the *Write* role, never *Admin*.
- Turn on secret scanning and push protection, Dependabot alerts and security updates (free for public repositories).

GitHub's "restrict who can push" and bypass lists exist only for organisation-owned repositories; on a personal
repository the rules above achieve the same effect. Client-side hooks and Claude's guard can be bypassed by someone
determined, so **branch protection and CI are the real enforcement**; the rest is early warning.

## 7. Architecture adherence and change approval

These need the **owner's explicit approval before they are introduced** (Claude: stop and ask; contributors: propose
as a suggestion). Do not do them "to unblock yourself":

- A new module, package, API route, page, model or service; moving or renaming existing ones.
- A new dependency, or a version bump of an existing one (`pyproject.toml`, `uv.lock`, `package.json`, `package-lock.json`).
- New styling: a new CSS file, a new UI library, new design tokens, changes to Tailwind or theme configuration. Use
  the existing components (`docs/DESIGN_SYSTEM.md`).
- Tooling and behaviour: `Makefile`, Docker and compose files, CI workflows, lint/format/type configuration, framework
  configuration (`next.config`, `tsconfig`, `alembic.ini`), browser-extension permissions, environment variables,
  ports, authentication, authorisation, privacy or security behaviour, database structure (migrations).
- Anything under `.claude/`, `.github/` or `scripts/`, and any ADR.

Always: follow the layering in `docs/ARCHITECTURE.md` (API → service → data, no shortcuts), reuse existing helpers and
components before writing new ones, keep names and file placement consistent with neighbouring code, and write tests
for what you change. `scripts/contribution_guard.py` checks the mechanical part of these rules; the rest is judgement
and review.

## 8. Quality gates before a pull request

`make check` and `make test` pass; new behaviour has tests; no secrets or ignored files staged (`make guard`); the pull
request description says what changed, why, and how it was tested, including what was **not** tested.

## 9. Other practice that keeps the codebase standard

- Install the local guards once: `make hooks`.
- One formatter and one linter per language, configured in the repository; do not reformat unrelated code.
- Public repository: never paste real credentials, customer data or internal URLs into code, tests, issues or logs.
- Report security problems privately to the owner, not in a public issue.
- Decisions that change architecture are recorded as an ADR by the owner; do not rewrite history in `docs/DECISIONS/`.
- Releases are tagged by the owner (`vMAJOR.MINOR.PATCH`) with notes; contributors do not tag.
- Revert, do not patch around, a change that breaks `main`: `git revert`, then fix forward on a branch.
