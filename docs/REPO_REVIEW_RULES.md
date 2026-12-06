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
| `AGENT_INSTRUCTION_MAX_TOKENS` | 5000 | `agent_setup.instruction_file_large` — estimated tokens above this are large |
| `AGENT_INSTRUCTION_VERY_LARGE_TOKENS` | 12000 | `agent_setup.instruction_file_large` — rated medium instead of low |
| `AGENT_BYTES_PER_TOKEN` | 4 | the token estimate is file size divided by this; no tokeniser is used |
| `AGENT_MAX_FILES` | 300 | agent files read per review |
| `AGENT_MAX_TOTAL_BYTES` | 4194304 | bytes read across all agent files (4 MB) |
| `AGENT_MAX_SECONDS` | 20 | time budget for reading agent files and checking them for secrets |
| `AGENT_MAX_REFERENCES` | 100 | file references checked per agent file |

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

## AI-agent setup (`review/agent_setup.py`, `review/agent_graph.py`, `review/agent_config.py`; ADR 0019 B)

The fifth category, `agent_setup`. It detects AI-agent tooling and evaluates its configuration with deterministic
rules over one graph of components (instruction files, skills, agents, commands, settings and hooks, MCP
configurations, plugin manifests), so a rule can compare files (for example a deny rule in settings against an
instruction file).

**Detected:** Claude Code (`CLAUDE.md`, `CLAUDE.local.md`, `.claude/agents`, `.claude/skills/*/SKILL.md`,
`.claude/commands`, `.claude/rules`, `.claude/settings.json` and `settings.local.json`, hooks, `.mcp.json`,
`.claude-plugin/*.json`, `plugin-schema.json`, and a plugin's `skills/`, `agents/`, `commands/`, `hooks/hooks.json`
beside its `.claude-plugin/`), Cursor (`.cursorrules`, `.cursor/rules`, `.cursor/mcp.json`), Windsurf
(`.windsurfrules`, `.windsurf/rules`), Cline (`.clinerules`), GitHub Copilot (`.github/copilot-instructions.md`,
`.github/instructions`), Gemini CLI (`GEMINI.md`, `.gemini/`) and `AGENTS.md` / Codex CLI (`.codex/`).
**Evaluated:** Claude Code fully; for every other tool its instruction files and MCP configuration. Other files
of those tools (`.gemini/`, `.codex/`, other `.cursor/` and `.windsurf/` files) are listed and reported as
**detected, not evaluated** (`agent_setup.tool_not_evaluated`).

**How files are read.** Through the safe reader (no links, regular files only), at most `SCAN_MAX_FILE_BYTES` each,
`AGENT_MAX_FILES` files, `AGENT_MAX_TOTAL_BYTES` bytes and `AGENT_MAX_SECONDS` seconds; whatever is not read is stated
in the review's limitations. Files are parsed as text or JSON and never executed; commands in hooks and MCP servers
are split into words to look for a script path, a package version or an image tag, and nothing else. A finding
carries a rule, wording written by the rule, a path and a line; never a file body, command line or secret value.
Secret-looking files (`.env`, keys, credentials) are never opened; those inside an agent folder are listed by name.
When the file walk was cut short, missing links, referenced files and hook scripts are not reported.

| Rule | Severity | Confidence | What it finds |
|---|---|---|---|
| `agent_setup.no_instruction_file` | low | confirmed | Agent tooling exists but no instruction file (`CLAUDE.md`, `AGENTS.md`, …). |
| `agent_setup.instruction_file_large` | low; medium above `AGENT_INSTRUCTION_VERY_LARGE_TOKENS` | approximate | An instruction file estimated above `AGENT_INSTRUCTION_MAX_TOKENS` (size ÷ `AGENT_BYTES_PER_TOKEN`). Judged by size, so it also works for an unread, oversize file. |
| `agent_setup.tool_not_evaluated` | low | approximate | Files of tools whose settings are not evaluated (see above), named by path. |
| `agent_setup.config_unparseable` | medium | confirmed | A settings, hooks, MCP or plugin file that is not valid JSON. |
| `agent_setup.frontmatter_key_misspelt` | medium | approximate | A skill, agent or command front matter key that is not known but is a near match (or differs only in case). |
| `agent_setup.frontmatter_key_unknown` | low | approximate | A key that is not known and not close to one (it may be newer than the review's list). |
| `agent_setup.frontmatter_missing_field` | medium | confirmed | A skill or agent with no front matter, or without `name` or `description`. |
| `agent_setup.description_no_activation_context` | low | approximate | A skill or agent description with none of "use", "when", "whenever", "before", "after" or "trigger". |
| `agent_setup.broken_link` | low | confirmed | A Markdown link or `@file` import to a file that is not in the repository (fenced code blocks, URLs, globs and placeholders are ignored). |
| `agent_setup.missing_referenced_file` | low | approximate | A path-like inline code span that does not exist. Paths in skipped folders or with secret-looking names are not judged. |
| `agent_setup.hook_script_missing` | high | confirmed | A hook command names a script (`.sh`, `.py`, `.js`, …) that does not exist, resolved against the project or plugin folder variable or the repository root. Absolute paths are not judged. |
| `agent_setup.permission_wildcard` | high | confirmed | An `allow` entry of `*`, `Bash`, `Bash(*)`, or a wildcard on `sudo`, `rm`, `sh`, `bash`, `curl`, `wget`, `ssh`, an interpreter and similar. |
| `agent_setup.permission_prompts_disabled` | high | confirmed | `defaultMode` of `bypassPermissions`, `skipDangerousModePermissionPrompt`, `enableAllProjectMcpServers`, an agent's `permissionMode: bypassPermissions`, or `--dangerously-skip-permissions` in a hook. |
| `agent_setup.secret_in_agent_config` | by type, as `security.secret_pattern` | by type | Secret patterns (the same detector as the security rules) in agent files that the general scan does not read (Markdown and JSON). Grouped by type; location and type only. A bare `token: …` in prose is not counted. |
| `agent_setup.sensitive_file_in_agent_config` | high | approximate | A file named like `.env`, a key or a credential store inside `.claude`, `.cursor`, `.gemini`, `.codex`, `.windsurf` or `.claude-plugin`. Name only; never opened. A `.env` elsewhere is `security.env_file_present`. |
| `agent_setup.mcp_plaintext_secret` | high | approximate | An MCP server `env` or `headers` entry whose key is named like a secret and whose value is a literal (not `${VAR}`, not a placeholder). Only the location is kept. |
| `agent_setup.mcp_server_unpinned` | medium | confirmed | A server started with `npx`, `bunx`, `pnpm dlx`, `npm exec`, `yarn dlx`, `uvx`, `pipx run` or `uv tool run` without an exact version (none, `latest`, a range or a tag). Applies to `.mcp.json`, plugin manifests and settings. |
| `agent_setup.floating_image` | medium | confirmed | A container image tagged `latest`, or a `docker run` image with no tag or digest, in an MCP server or a hook command. |
| `agent_setup.prompt_injection_phrase` | medium | approximate | Phrases such as "ignore previous instructions", "do not tell the user", "you are now in developer mode", "reveal your system prompt" in instruction, skill, agent or command files (also plugin skills). The text is not quoted. A security document that quotes an attack will match. |
| `agent_setup.hidden_characters` | medium | confirmed | Zero-width, bidirectional-control or tag characters in those files (a byte-order mark at the start is ignored). |
| `agent_setup.deny_contradicts_instruction` | medium | approximate | A `permissions.deny` entry `Bash(<command>:*)` whose command appears in code formatting on an instruction, skill or command line that does not forbid it or say to ask first. |
| `agent_setup.constraint_not_enforced` | medium | approximate | An agent body that says not to commit, push or write/edit files (or "read-only") while its tools allow it and neither its `disallowedTools` nor a project deny rule blocks it. An agent without a `tools` list inherits every tool. Bash can also write files; that is not judged. |

Judgement calls: the plugin and MCP manifest checks (Addendum to ADR 0019) reuse the unpinned-server, plaintext-secret,
secret and injection-phrase rules, applied to `.claude-plugin/plugin.json`, `plugin-schema.json` and plugin skills.
Precision on real repositories is not measured (that is ADR 0019 D); every prose rule is advisory for that reason.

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
| defect, gating | `security.secret_pattern`, `security.eval_exec`, `security.shell_exec`, `security.tls_verification_disabled`, `agent_setup.hook_script_missing`, `agent_setup.secret_in_agent_config` |
| defect, provisional | `architecture.import_cycle`, `dependencies.conflicting_versions`, `agent_setup.config_unparseable`, `agent_setup.frontmatter_key_misspelt`, `agent_setup.frontmatter_missing_field`, `agent_setup.broken_link`, `agent_setup.mcp_plaintext_secret` |
| policy, gating | `security.env_file_present`, `security.key_file_present`, `security.credential_file_present`, `operations.no_licence`, `agent_setup.permission_wildcard`, `agent_setup.permission_prompts_disabled`, `agent_setup.sensitive_file_in_agent_config`, `agent_setup.mcp_server_unpinned`, `agent_setup.floating_image` |
| policy, provisional | `dependencies.no_lock_file`, `dependencies.wildcard_version`, `operations.unrecognised_licence` |
| signal, advisory | the other security heuristics (`sql_concatenation`, `permissive_cors`, `debug_enabled`, `bind_all_interfaces`), the other architecture rules, the function length and complexity, large file and duplicate-name rules, `agent_setup.frontmatter_key_unknown`, `agent_setup.missing_referenced_file`, `agent_setup.prompt_injection_phrase`, `agent_setup.hidden_characters`, `agent_setup.deny_contradicts_instruction`, `agent_setup.constraint_not_enforced` |
| advice, advisory | `quality.todo_markers`, `quality.no_tests`, `quality.low_test_naming_coverage`, the other `operations.*` rules, `dependencies.unconstrained_version`, `dependencies.duplicated_manifests`, `agent_setup.no_instruction_file`, `agent_setup.instruction_file_large`, `agent_setup.tool_not_evaluated`, `agent_setup.description_no_activation_context` |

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

`GET /api/repo-analyses/{id}/review` returns `summary` (`total`, `by_severity`, `by_category`; the categories are
`architecture`, `quality`, `security`, `operations` and `agent_setup`, and a review stored before the fifth has no count for it),
`findings` (sorted by severity, then category, rule and path; ids `F-001`…), `limitations`,
`metrics` (including `hotspots` and the operations `signals`), `thresholds`, `method` (AI allowed,
mode and host, source kind), `commentary` (null or an AI draft labelled as not a finding) and
`generated_at`. Each finding has: `id`, `rule_id`, `category`, `severity`, `title`,
`explanation`, `evidence` (`[{path, line}]`, `line` null for whole-file evidence),
`occurrences`, `recommendation`, `confidence`.
