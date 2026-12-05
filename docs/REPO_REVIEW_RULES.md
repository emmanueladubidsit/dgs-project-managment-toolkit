# Repository review rules (ADR 0015)

The review layer turns the facts (ADR 0013) and the code map (ADR 0014) of an analysis into
**findings**. It is rule-based only: AI never creates a finding. There is **no overall score or
grade**; a review reports counts by severity and by category so a critical issue cannot be
averaged away.

Code: `backend/app/services/repo_analyzer/review/`. Thresholds: `review/thresholds.py` (named
constants, stored with every review under `thresholds`, and checked against this file by
`backend/tests/test_repo_review.py`).

## Ground rules

- **Nothing is executed.** No tests, linters, builds, installs or repository scripts. The only
  subprocesses in a local analysis are `git rev-parse HEAD` and `git status --porcelain`
  (hooks and file-system monitors off; the status check is skipped if the repository's own git
  config defines filters, diff drivers or includes).
- **No network, no vulnerability lookup.** The report states "Vulnerability lookup not performed".
- **Secret values are never stored, printed or exported** — not even masked. A secret hit is a
  path, a line number and a type. Files with secret-looking names (`.env`, keys, credentials) are
  listed by name and are never opened.
- Source and configuration files are read in bounded fashion (at most `SCAN_MAX_FILE_BYTES` each,
  `SCAN_MAX_FILES` files, `SCAN_MAX_SECONDS` seconds) and only line numbers and rule ids are kept.
- Test files (by naming convention) are not judged for size, complexity or risky constructs.
- **Confidence:** `confirmed` — the rule's condition was observed directly (a resolved import
  cycle, a construct confirmed by the tree-sitter parse, a missing file); `approximate` — a text
  pattern, a name-matched edge or a heuristic that a person should verify.
- **Severity:** `critical` (immediate security, data-integrity or reliability concern), `high`
  (significant functional, architectural, security or operational risk), `medium` (material
  maintainability, quality or performance concern), `low` (minor improvement or technical debt).

## Thresholds

| Constant | Value | Used by |
|---|---|---|
| `GOD_FILE_LINES` | 1000 | `architecture.god_file` — lines in one file |
| `GOD_FILE_SYMBOLS` | 60 | `architecture.god_file` — symbols defined in one file |
| `GOD_CLASS_LINES` | 500 | `architecture.god_class` — lines spanned by a class |
| `GOD_CLASS_METHODS` | 40 | `architecture.god_class` — methods in a class |
| `FAN_IN_HOTSPOT` | 15 | `architecture.fan_in_hotspot` — distinct files importing one file |
| `FAN_OUT_HOTSPOT` | 20 | `architecture.fan_out_hotspot` — distinct files one file imports |
| `CYCLE_HIGH_SIZE` | 5 | `architecture.import_cycle` — a cycle of this many files or more is high |
| `MAX_CYCLES_REPORTED` | 20 | `architecture.import_cycle` — cycles reported |
| `ENTRY_POINTS_UNCLEAR` | 10 | `architecture.unclear_entry_points` |
| `LONG_FUNCTION_LINES` | 60 | `quality.long_function` |
| `VERY_LONG_FUNCTION_LINES` | 150 | `quality.very_long_function` |
| `COMPLEX_FUNCTION` | 15 | `quality.complex_function` — cyclomatic complexity |
| `VERY_COMPLEX_FUNCTION` | 30 | `quality.very_complex_function` |
| `LARGE_FILE_LINES` | 800 | `quality.large_file` |
| `VERY_LARGE_FILE_LINES` | 2000 | `quality.large_file` — rated medium instead of low |
| `TODO_MEDIUM_COUNT` | 50 | `quality.todo_markers` — medium instead of low |
| `TEST_NAME_RATIO_LOW` | 0.3 | `quality.low_test_naming_coverage` |
| `DUPLICATE_SYMBOL_MIN_FILES` | 3 | `quality.duplicate_symbol_names` |
| `README_MIN_BYTES` | 500 | `operations.thin_readme` |
| `LOGGING_MIN_SOURCE_FILES` | 5 | `operations.no_logging`, `operations.no_health_check` need at least this many source files |
| `MAX_EVIDENCE` | 25 | evidence rows kept per finding (the full count is kept as `occurrences`) |
| `SCAN_MAX_FILES` | 3000 | files scanned for patterns |
| `SCAN_MAX_FILE_BYTES` | 524288 | bytes read per file (512 KB, the same cap as the code map) |
| `SCAN_MAX_SECONDS` | 90 | time budget for the scan |
| `SCAN_MAX_SECRET_HITS` | 500 | secret-like matches recorded per file (the rest are not reported) |
| `SCAN_MAX_SECRET_SECONDS` | 2 | per-file time budget for the secret patterns, checked between patterns |
| `MAX_SENSITIVE_NAMES` | 200 | secret-looking file names listed |

Boundaries are inclusive: a function of exactly 60 lines is `long`; one of 150 is `very long`
(and is then listed only under the higher rule). Cyclomatic complexity is `1 + decision points`
(if/elif, loops, `except`/`catch`, `case`, ternary, and/or/&&/||/??); nested functions are not
counted in the outer function. Only the count is stored, never the body.

## Architecture (`review/architecture.py`)

| Rule | Severity | Confidence | What it finds |
|---|---|---|---|
| `architecture.import_cycle` | medium; high at `CYCLE_HIGH_SIZE` files | confirmed | Files that import each other directly or transitively (strongly connected components of the resolved file-to-file import graph; test files excluded). |
| `architecture.god_file` | medium; high above twice `GOD_FILE_LINES` | confirmed | Files over `GOD_FILE_LINES` lines or defining over `GOD_FILE_SYMBOLS` symbols. |
| `architecture.god_class` | medium | confirmed | Classes spanning over `GOD_CLASS_LINES` lines or with over `GOD_CLASS_METHODS` methods. |
| `architecture.fan_in_hotspot` | low | confirmed | Files imported by `FAN_IN_HOTSPOT` or more distinct files. |
| `architecture.fan_out_hotspot` | low | confirmed | Files importing `FAN_OUT_HOTSPOT` or more distinct files. |
| `architecture.orphan_module` | low | approximate | Parsed source files with symbols but no resolved import, call or inheritance edge in or out, that are not entry points, tests, `__init__`/`conftest`/`setup`. May be loaded dynamically. |
| `architecture.no_entry_point` | low | approximate | Parsed code but no conventional entry file or manifest entry (normal for a library). |
| `architecture.unclear_entry_points` | low | approximate | More than `ENTRY_POINTS_UNCLEAR` candidate entry points. |
| `architecture.layer_violation` | medium | confirmed | Only where the layout is unambiguous: a file under `models/`, `domain/` or `entities/` importing from `api/`, `routers/`, `routes/`, `controllers/`, `views/` or `handlers/`. Not judged when the importer's own path contains an upper-layer folder (for example `api/models/`), nor when either layer folder does not exist. |

## Quality (`review/quality.py`)

| Rule | Severity | Confidence | What it finds |
|---|---|---|---|
| `quality.long_function` / `quality.very_long_function` | medium / high | confirmed | Functions and methods of at least `LONG_FUNCTION_LINES` / `VERY_LONG_FUNCTION_LINES` lines (from the parse). |
| `quality.complex_function` / `quality.very_complex_function` | medium / high | confirmed | Cyclomatic complexity at least `COMPLEX_FUNCTION` / `VERY_COMPLEX_FUNCTION`. |
| `quality.large_file` | low; medium at `VERY_LARGE_FILE_LINES` | confirmed | Source files of at least `LARGE_FILE_LINES` lines. |
| `quality.todo_markers` | low; medium at `TODO_MEDIUM_COUNT` | confirmed | TODO / FIXME / HACK markers in comments. Location and count only; the comment text is never recorded. |
| `quality.no_tests` | medium | confirmed | No file or folder follows a test naming convention. It says nothing about results; no test was run. |
| `quality.low_test_naming_coverage` | medium | approximate | Fewer than `TEST_NAME_RATIO_LOW` of source files (with symbols) have a same-named test file (`tests_for` edges). **Presence by naming only — not execution coverage.** |
| `quality.duplicate_symbol_names` | low | approximate | A top-level class or function name (not generic, dunder or 3 characters or fewer) defined in `DUPLICATE_SYMBOL_MIN_FILES` or more files. |

## Security (`review/security.py`, `review/patterns.py`, `review/inventory.py`)

| Rule | Severity | Confidence | What it finds |
|---|---|---|---|
| `security.secret_pattern` | critical (private key block), high (known token formats: `sk-`, AWS `AKIA`/`ASIA`, GitHub, Slack, Google, Stripe live keys, GitLab, npm, credentials in a URL, cloud storage keys), medium (JSON Web Token), medium (bearer token, quoted credential assignment) | confirmed for token formats and key blocks; approximate for bearer tokens and assignments | Matches of the redaction patterns in `services/privacy.py`, grouped by type (patterns are linear-time; at most `SCAN_MAX_SECRET_HITS` matches are recorded per file). Evidence is path and line only. A group found only in test files is lowered one level and marked approximate. A generic `password = ...` match counts only when the value is a quoted literal. |
| `security.env_file_present` | high | approximate | A file named `.env` or `.env.*` (templates such as `.env.example` are ignored). Name only; contents never read. For a local folder it may be git-ignored. |
| `security.key_file_present` | high | approximate | `.pem`, `.key`, `.p12`, `.pfx`, `.jks`, `.keystore`, `.kdbx`, `id_rsa`-style names (`.pub` ignored). Name only. |
| `security.credential_file_present` | medium | approximate | Other secret-looking names (`.netrc`, `.npmrc`, `.pypirc`, `credentials*`, `secrets*`). Name only. |
| `security.eval_exec` | high | confirmed if the parse sees the call (Python, JS/TS), else approximate | `eval(`, `exec(`, `new Function(`. |
| `security.shell_exec` | high | as above | `shell=True`, `os.system`, `os.popen`, `execSync`, `child_process…exec(`, `Runtime.getRuntime().exec(`, `exec.Command("sh"…)`. |
| `security.sql_concatenation` | high | approximate | SQL statements built with `+`, `%`, `.format()`, f-strings or template literals. |
| `security.tls_verification_disabled` | high | confirmed if the parse sees it (`verify=False`, `rejectUnauthorized: false`), else approximate | Also `NODE_TLS_REJECT_UNAUTHORIZED=0`, `InsecureSkipVerify: true`, `_create_unverified_context`, `CERT_NONE`. |
| `security.permissive_cors` | medium | approximate | `allow_origins=["*"]`, `Access-Control-Allow-Origin: *`, `origin: "*"`, `CORS_ALLOW_ALL_ORIGINS = True`. Also in configuration files. |
| `security.debug_enabled` | medium | approximate | `DEBUG = True`, `debug=True`, `FLASK_DEBUG=1`, `debug: true` in configuration. |
| `security.bind_all_interfaces` | low | approximate | A hard-coded `0.0.0.0` bind. |

Pattern matching skips comment lines, definition lines (`def`, `function`, `class`), lines longer
than 2000 characters (minified or generated) and test files.

## Operations (`review/operations.py`) and dependencies (`review/dependencies.py`)

Dependency findings use the **operations** category.

| Rule | Severity | Confidence | What it finds |
|---|---|---|---|
| `operations.no_ci` | medium | approximate | No CI workflow in the repository (a CI service configured elsewhere is not visible). |
| `operations.no_deployment_config` | low | approximate | No Dockerfile, compose file, Kubernetes/Helm folder, Terraform or platform descriptor. |
| `operations.no_readme` | medium | confirmed | No README at the root. |
| `operations.thin_readme` | low | confirmed | README under `README_MIN_BYTES`. |
| `operations.no_docs` | low | approximate | No `docs/` folder and no other Markdown/reStructuredText documents. |
| `operations.no_licence` | medium | confirmed | No LICENSE/COPYING file at the root. |
| `operations.unrecognised_licence` | low | approximate | A licence file whose text matches no common licence. |
| `operations.no_logging` | low | approximate | At least `LOGGING_MIN_SOURCE_FILES` source files and no recognised logging facility. |
| `operations.no_health_check` | low | approximate | Looks like a service (deployment files or web routes) but has no health endpoint or `HEALTHCHECK`. |
| `operations.no_release_signals` | low | approximate | No changelog file and no version in any manifest (git tags are not examined). |
| `dependencies.no_lock_file` | medium | confirmed | A manifest with dependencies and no lock file beside it or at the root (uv, poetry, pdm, Pipfile, npm, pnpm, yarn, bun, Cargo, Go, Composer, Bundler). A `requirements.txt` with every entry pinned with `==` counts as its own lock. |
| `dependencies.wildcard_version` | medium | confirmed | A version of `*`, `latest`, `x`, `^*`, `~*` or `>=0`. |
| `dependencies.unconstrained_version` | low | confirmed | No version at all, for Python, Ruby and PHP manifests. |
| `dependencies.duplicated_manifests` | low | confirmed | More than one Python manifest (pyproject, requirements, Pipfile) in the same folder. |
| `dependencies.conflicting_versions` | low | approximate | The same package declared with different constraints in different manifests. |

Declared licences are read from `package.json`, `pyproject.toml`, `Cargo.toml` and
`composer.json` and shown in the dependency inventory of the report. **Vulnerability lookup not
performed**: an opt-in OSV.dev lookup is deferred (ADR 0015).

## Roadmap grouping (`review/roadmap.py`)

A proposal for the human reviewer, derived by rule — not a decision.

| Group | Contains |
|---|---|
| Essential for release | critical findings; high-severity security findings |
| Important for release | other high findings; medium security findings |
| Desirable | other medium findings |
| Post-release improvement | low findings |

## Effect, tier, verdict and waivers (ADR 0019 A, `review/rules.py`, `review/verdict.py`)

Every rule is listed once in `review/rules.py` with an **effect** (`defect`, `policy`, `signal`, `advice`) and a
**tier** (`gating`, `provisional`, `advisory`); signal and advice are always advisory, and a rule that is not in
the registry cannot emit a finding (a test also compares the registry with the rule ids in the source).
Severity and confidence are unchanged.

| Effect and tier | Rules |
|---|---|
| defect, gating | `security.secret_pattern`, `security.eval_exec`, `security.shell_exec`, `security.tls_verification_disabled` |
| defect, provisional | `architecture.import_cycle`, `dependencies.conflicting_versions` |
| policy, gating | `security.env_file_present`, `security.key_file_present`, `security.credential_file_present`, `operations.no_licence` |
| policy, provisional | `dependencies.no_lock_file`, `dependencies.wildcard_version`, `operations.unrecognised_licence` |
| signal, advisory | the other security heuristics (`sql_concatenation`, `permissive_cors`, `debug_enabled`, `bind_all_interfaces`), the other architecture rules, the function length and complexity, large file and duplicate-name rules |
| advice, advisory | `quality.todo_markers`, `quality.no_tests`, `quality.low_test_naming_coverage`, the other `operations.*` rules, `dependencies.unconstrained_version`, `dependencies.duplicated_manifests` |

**Verdict:** FAIL if any open gating defect has confidence `confirmed`; REVIEW_REQUIRED if any open policy finding
or provisional defect remains (an `approximate` gating defect, being an unconfirmed pattern match, counts here
instead of failing); otherwise PASS. Advisory findings never drive it, waived findings are excluded, and the
reasons list the rules that drove it. No score.
**Stable key:** SHA-256 (first 24 hex characters) of the rule id and the first evidence path, sorted, lower-cased,
with `\` turned into `/` and a leading `./` removed. Line numbers and wording are not used, so a waiver
survives edits inside a file. Limit: when the file that comes first changes (for example the first of several
files with a long function is fixed), the key changes and the item appears once as fixed and once as new.
Several findings of one rule on one path get `-2`, `-3`.

## Review JSON

`GET /api/repo-analyses/{id}/review` returns `summary` (`total`, `by_severity`, `by_category`),
`findings` (sorted by severity, then category, rule and path; ids `F-001`…), `limitations`,
`metrics` (including `hotspots` and the operations `signals`), `thresholds`, `method` (AI allowed,
mode and host, source kind), `commentary` (null or an AI draft labelled as not a finding) and
`generated_at`. Each finding has: `id`, `rule_id`, `category`, `severity`, `title`,
`explanation`, `evidence` (`[{path, line}]`, `line` null for whole-file evidence),
`occurrences`, `recommendation`, `confidence`.
