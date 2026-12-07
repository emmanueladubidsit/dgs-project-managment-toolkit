# Contributing

Thank you for helping. The short version: **suggest first, branch, small pull request, tests green.**

## Get it running

```bash
git clone <repository-url> && cd <repository>
make setup      # database, dependencies, migrations, seed data
make hooks      # install the commit and push guards (once)
make api        # backend on http://localhost:8010
make web        # frontend on http://localhost:3010
```

Details and a no-Docker route: [docs/DEVELOPMENT_SETUP.md](docs/DEVELOPMENT_SETUP.md).

## How a change gets in

1. **New feature or behaviour change?** Open a *Feature suggestion* issue first (problem, proposed behaviour, what it
   touches, and a prototype). The owner reviews the prototype and labels the issue `approved`. Please do not open a
   code pull request for a feature before that label exists.
2. **Bug fix, test, or documentation correction?** No suggestion needed.
3. Branch from an up-to-date `main`: `feature/<issue>-<slug>`, `fix/<issue>-<slug>`, `chore/<slug>`, `docs/<slug>`.
4. Keep it small and focused. Commit messages: `type(scope): summary` (`feat`, `fix`, `docs`, `test`, `refactor`, `chore`).
5. Run `make check` and `make test`. Rebase on `main` before opening the pull request.
6. Open a pull request into `main`, link the approved issue ("Implements #123") and fill in the template.
   `main` is protected: it needs a green CI and the owner's review. Maintainers squash-merge.

## What needs the owner's approval first

New modules, packages, routes or pages; new or updated dependencies; new styling or UI libraries; changes to build,
CI, lint or framework configuration; database migrations; anything touching authentication, security or privacy.
Propose these as a suggestion. CI flags them (`make guard` shows the same result locally).

## Never commit

`.env` files (use `.env.example`), virtual environments, `node_modules/`, keys, database dumps, personal `.claude/`
state, or internal notes that are not part of the application's documentation. The hooks and CI block these.

## Working with an AI coding agent

The repository's rules for agents are in `.claude/CLAUDE.md` and `.claude/governance/collaboration.md`. An agent
working for a contributor writes suggestions and prototypes, not new features, and cannot push to `main`.

## Security

Report vulnerabilities privately, see [SECURITY.md](SECURITY.md). Never put real credentials or personal data in an
issue, a test or a log.
