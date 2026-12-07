# ADR 0021 — Collaboration rules and protected main

- **Status:** Accepted · 7 December 2026 · owner requested the rules; defaults chosen by the assistant on the owner's instruction to follow best practice
- **Implementation:** Implemented, awaiting owner acceptance. **GitHub branch protection and a licence are not set up** (owner actions, below)
- **Builds on:** ADR 0012 (Claude layers), ADR 0019 (workspace self-check)

## Decision

1. **Two tiers, one rule set** (`scripts/contribution_guard.py`, used by git hooks, Claude's hook and CI):
   *never-commit* (secrets, virtualenvs, dumps, keys, personal `.claude/` state; blocked for everyone) and
   *owner-only* (tooling, dependencies, styling, migrations, new modules, `.claude/`, `.github/`, `scripts/`, ADRs and
   internal documents; blocked for contributors, allowed for owners named in `.claude/OWNERS`).
2. **Owners** may commit and push to `main` and any branch. **Contributors** use branches and pull requests only.
3. **Features come from suggestions:** suggestion issue, then prototype, then the owner labels `approved`, then an
   implementation pull request. CI refuses a contributor pull request without an approved issue.
4. **Enforcement is layered:** `.gitignore`, git hooks (`make hooks`), Claude Code `settings.json` and a fail-closed
   PreToolUse hook, and, as the only real enforcement, GitHub branch protection plus CI and code-owner review.
5. Rules for Claude live in `.claude/governance/collaboration.md`; people read `CONTRIBUTING.md`.

## Limits and owner actions

- Client-side hooks can be bypassed (`--no-verify`, editing hooks). Real enforcement needs the GitHub settings in
  `collaboration.md` section 6, which only the repository admin can apply; they are **not yet applied**.
- Personal repositories cannot restrict pushes by user or use bypass lists (organisation-only); the chosen pattern is
  required pull request and code-owner review with admin bypass left on. Not verified against a live repository.
- `.claude/` and internal documents stay committed for the owner (they are the project's governance); contributors may
  not change them. If the owner prefers them untracked, that is a separate decision.
- No `LICENSE` file exists. Choosing a licence is the owner's decision and is required before others may legally reuse
  the code.
- The CI workflow and Claude's `ask`/`deny` rule syntax have not been run on GitHub or in a fresh Claude session.
