# Standard setup guide: Claude, collaboration and a protected main branch

Copy-and-paste guide for putting this project's way of working into any repository. The files named below are the
working versions in this repository; copy them, change the owner names, and you have the same setup.

## 1. Folder layout (what lives where, and why)

| Path | Purpose | Who edits |
| --- | --- | --- |
| `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `LICENSE` | Front door for people; GitHub shows these | Owner |
| `.claude/CLAUDE.md` | Small, always-loaded agent instructions (under 8 KB) | Owner |
| `.claude/ROUTER.md` | Task-type table: which documents to read for which job | Owner |
| `.claude/governance/` | Rules the agent follows (source control, security, testing, collaboration) | Owner |
| `.claude/processes/`, `.claude/skills/`, `.claude/agents/` | Playbooks, repeatable procedures, narrow sub-agents | Owner |
| `.claude/OWNERS` | Names allowed to push to `main` and change tooling | Owner |
| `.claude/settings.json`, `.claude/hooks/guard.py` | Shared permissions and the commit/push guard | Owner |
| `.github/` | `CODEOWNERS`, PR template, issue form, CI guard workflow | Owner |
| `scripts/contribution_guard.py`, `scripts/git-hooks/` | One rule set for hooks, Claude and CI | Owner |
| `docs/` | Application documentation only (user guide, API, setup). Internal notes stay out | Owner / contributors for app docs |

Keep always-loaded instructions small; put detail in files read on demand (the router says which).

## 2. `.gitignore` additions (copy)

```gitignore
.env
.env.*
!.env.example
*.pem
*.key
venv/
env/
.venv/
node_modules/
__pycache__/
*.dump
backups/
.claude/settings.local.json
.claude/memory/
.claude/projects/
```

## 3. Owners (copy, then edit)

`.claude/OWNERS` (one git name, email or GitHub login per line; CI reads it from the base branch):

```text
your-git-user-name
your-github-login
```

## 4. Minimal `.claude/CLAUDE.md` (copy and adapt)

```markdown
# <Project> agent instructions
Read first: README.md, then the row in .claude/ROUTER.md that matches the task. Read nothing else unless needed.
Stack and commands: <list the make targets>. British English. Never invent progress or results.
Who you work for: run `git config user.name`; if it is not in .claude/OWNERS you work for a contributor and follow
.claude/governance/collaboration.md section 5: suggestions and prototypes, never new features in application code.
Ask the owner before: new modules, dependencies, styling, tooling, migrations, security or behaviour changes.
Every change: implement, test, update application docs.
```

## 5. Install the guards (copy)

```bash
git config core.hooksPath scripts/git-hooks     # or: make hooks
python3 scripts/contribution_guard.py --base origin/main   # what CI runs
```

Claude Code picks up `.claude/settings.json` automatically: it denies reading or writing `.env`, asks before editing
tooling files, and runs `.claude/hooks/guard.py` before every Bash, Edit and Write call. The hook exits with code 2
to block. It fails closed if its input cannot be read.

## 6. GitHub settings (the real enforcement; do this in the web UI)

Settings → Branches → rule for `main`:

- Require a pull request, **1 approval**, dismiss stale approvals, **require review from Code Owners**
- Require status check **Contribution guard**, require branch up to date, require conversation resolution
- Require linear history; allow squash merging only; block force pushes; block deletions
- Leave **"Do not allow bypassing the above settings" OFF** so you (admin) can still push to `main`
- Give collaborators the **Write** role, never Admin
- Settings → Code security: enable secret scanning, push protection, Dependabot alerts

Personal repositories cannot use "restrict who can push" or bypass lists (organisation-only); the setup above gives
the same result. Client-side hooks can be bypassed by someone determined; branch protection and CI cannot.

## 7. The feature flow

Contributor idea → *Feature suggestion* issue with a prototype → owner reviews and labels `approved` → implementation
pull request linking the issue → CI guard + owner review → squash merge. CI refuses a contributor pull request
without an approved issue.

## 8. Verify it works (do not skip)

1. `python3 scripts/contribution_guard.py --check-path .env` exits 1; `--check-path README.md` exits 0.
2. As a non-owner git identity, `git push origin main` is refused by the hook and, if the hook is bypassed, by GitHub.
3. Open a throw-away pull request from a non-owner touching `Makefile`: the guard job fails.
4. In Claude Code run `/status` and confirm *Project settings* loaded, then ask it to `git add .env`: it must refuse.
