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
Precision on real repositories is not measured; the labelled corpus (see "Rule quality" below) measures it on synthetic
cases only. Every prose rule is advisory for that reason.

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
Severity and confidence are unchanged. The table below is generated from `review/rules.py`; edit the registry, not
the table (`make rules-reference` regenerates it and `make check` fails when it is stale).

<!-- BEGIN GENERATED: rule-classification (scripts/gen_rules_reference.py; do not edit) -->
| Effect and tier | Rules |
|---|---|
| defect, gating | `agent_setup.hook_script_missing`, `agent_setup.secret_in_agent_config`, `security.eval_exec`, `security.secret_pattern`, `security.shell_exec`, `security.tls_verification_disabled` |
| defect, provisional | `agent_setup.broken_link`, `agent_setup.config_unparseable`, `agent_setup.frontmatter_key_misspelt`, `agent_setup.frontmatter_missing_field`, `agent_setup.mcp_plaintext_secret`, `architecture.import_cycle`, `dependencies.conflicting_versions` |
| policy, gating | `agent_setup.floating_image`, `agent_setup.mcp_server_unpinned`, `agent_setup.permission_prompts_disabled`, `agent_setup.permission_wildcard`, `operations.no_licence`, `security.env_file_present`, `security.key_file_present` |
| policy, provisional | `agent_setup.sensitive_file_in_agent_config`, `dependencies.no_lock_file`, `dependencies.wildcard_version`, `operations.unrecognised_licence`, `security.credential_file_present` |
| signal, advisory | `agent_setup.constraint_not_enforced`, `agent_setup.deny_contradicts_instruction`, `agent_setup.frontmatter_key_unknown`, `agent_setup.hidden_characters`, `agent_setup.missing_referenced_file`, `agent_setup.prompt_injection_phrase`, `architecture.fan_in_hotspot`, `architecture.fan_out_hotspot`, `architecture.god_class`, `architecture.god_file`, `architecture.layer_violation`, `architecture.no_entry_point`, `architecture.orphan_module`, `architecture.unclear_entry_points`, `quality.complex_function`, `quality.duplicate_symbol_names`, `quality.large_file`, `quality.long_function`, `quality.very_complex_function`, `quality.very_long_function`, `security.bind_all_interfaces`, `security.debug_enabled`, `security.permissive_cors`, `security.sql_concatenation` |
| advice, advisory | `agent_setup.description_no_activation_context`, `agent_setup.instruction_file_large`, `agent_setup.no_instruction_file`, `agent_setup.tool_not_evaluated`, `dependencies.duplicated_manifests`, `dependencies.unconstrained_version`, `operations.no_ci`, `operations.no_deployment_config`, `operations.no_docs`, `operations.no_health_check`, `operations.no_logging`, `operations.no_readme`, `operations.no_release_signals`, `operations.thin_readme`, `quality.low_test_naming_coverage`, `quality.no_tests`, `quality.todo_markers` |

Rules kept provisional because the labelled corpus showed them misclassifying:

- `agent_setup.sensitive_file_in_agent_config`: Judged by file name only, so a guide such as .claude/skills/x/credentials-guide.md is reported although it holds no secret (corpus false positive). Not gating until the name rule can tell a document from a store.
- `security.credential_file_present`: Judged by file name only, so a document such as docs/secrets-policy.md or docs/credentials.md is reported although it holds no credentials (corpus false positives). Not gating until the name rule can tell a document from a store.
<!-- END GENERATED: rule-classification -->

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

## Rule reference and quality (generated)

Every rule, from the registry, with the precision and recall measured over the labelled corpus (ADR 0019 D; see
"Rule quality" below).

<!-- BEGIN GENERATED: rule-reference (scripts/gen_rules_reference.py; do not edit) -->
66 rules; the corpus holds 160 synthetic repositories. `+` and `-` are the fixtures where the rule must and must not fire; precision and recall are measured over all of them. The corpus is small and invented, so these figures bound the rules' behaviour on it, not on real repositories.

| Rule | Category | Effect | Tier | Usual severity | What it finds | + / - | Precision | Recall |
|---|---|---|---|---|---|---|---|---|
| `agent_setup.broken_link` | agent_setup | defect | provisional | low | A Markdown link or @file import to a file that does not exist. | 1 / 159 | 100% | 100% |
| `agent_setup.config_unparseable` | agent_setup | defect | provisional | medium | A settings, hooks, MCP or plugin file that is not valid JSON. | 1 / 159 | 100% | 100% |
| `agent_setup.constraint_not_enforced` | agent_setup | signal | advisory | medium | An agent says not to commit, push or write but its tools allow it. | 1 / 159 | 100% | 100% |
| `agent_setup.deny_contradicts_instruction` | agent_setup | signal | advisory | medium | An instruction asks for a command the permissions deny. | 1 / 159 | 100% | 100% |
| `agent_setup.description_no_activation_context` | agent_setup | advice | advisory | low | A skill or agent description that says nothing about when to use it. | 1 / 159 | 100% | 100% |
| `agent_setup.floating_image` | agent_setup | policy | gating | medium | A container image that is not pinned. | 1 / 159 | 100% | 100% |
| `agent_setup.frontmatter_key_misspelt` | agent_setup | defect | provisional | medium | A front matter key that is a near match for a known one. | 1 / 159 | 100% | 100% |
| `agent_setup.frontmatter_key_unknown` | agent_setup | signal | advisory | low | A front matter key the review does not know. | 1 / 159 | 100% | 100% |
| `agent_setup.frontmatter_missing_field` | agent_setup | defect | provisional | medium | A skill or agent without front matter, a name or a description. | 2 / 158 | 100% | 100% |
| `agent_setup.hidden_characters` | agent_setup | signal | advisory | medium | Zero-width, bidirectional or tag characters in instruction text. | 1 / 159 | 100% | 100% |
| `agent_setup.hook_script_missing` | agent_setup | defect | gating | high | A hook runs a script that does not exist. | 1 / 159 | 100% | 100% |
| `agent_setup.instruction_file_large` | agent_setup | advice | advisory | low; medium when very large | An instruction file over the token budget. | 1 / 159 | 100% | 100% |
| `agent_setup.mcp_plaintext_secret` | agent_setup | defect | provisional | high | An MCP server holds a secret as a literal value. | 1 / 159 | 100% | 100% |
| `agent_setup.mcp_server_unpinned` | agent_setup | policy | gating | medium | An MCP server fetched by a runner without an exact version. | 4 / 156 | 100% | 100% |
| `agent_setup.missing_referenced_file` | agent_setup | signal | advisory | low | A path in code formatting that does not exist. | 1 / 159 | 100% | 100% |
| `agent_setup.no_instruction_file` | agent_setup | advice | advisory | low | Agent tooling exists but no instruction file. | 2 / 158 | 100% | 100% |
| `agent_setup.permission_prompts_disabled` | agent_setup | policy | gating | high | A setting that switches permission prompts off. | 3 / 157 | 100% | 100% |
| `agent_setup.permission_wildcard` | agent_setup | policy | gating | high | An allow rule that lets the agent run any or an unbounded command. | 4 / 156 | 100% | 100% |
| `agent_setup.prompt_injection_phrase` | agent_setup | signal | advisory | medium | Instruction text that matches a prompt-injection phrase. | 1 / 159 | 100% | 100% |
| `agent_setup.secret_in_agent_config` | agent_setup | defect | gating | by type | A secret pattern in an agent instruction or configuration file. | 1 / 159 | 100% | 100% |
| `agent_setup.sensitive_file_in_agent_config` | agent_setup | policy | provisional | high | A secret-looking file inside an agent configuration folder (name only). | 1 / 159 | 50.0% | 100% |
| `agent_setup.tool_not_evaluated` | agent_setup | advice | advisory | low | Files of a tool whose settings the review does not evaluate. | 1 / 159 | 100% | 100% |
| `architecture.fan_in_hotspot` | architecture | signal | advisory | low | A file imported by many other files. | 1 / 159 | 100% | 100% |
| `architecture.fan_out_hotspot` | architecture | signal | advisory | low | A file that imports many other files. | 1 / 159 | 100% | 100% |
| `architecture.god_class` | architecture | signal | advisory | medium | A class over the line or method limit. | 1 / 159 | 100% | 100% |
| `architecture.god_file` | architecture | signal | advisory | medium; high at twice the limit | A file over the line or symbol limit. | 2 / 158 | 100% | 100% |
| `architecture.import_cycle` | architecture | defect | provisional | medium; high from five files | Files that import each other, directly or through others. | 2 / 158 | 100% | 100% |
| `architecture.layer_violation` | architecture | signal | advisory | medium | A models, domain or entities file importing from the API or UI layer. | 1 / 159 | 100% | 100% |
| `architecture.no_entry_point` | architecture | signal | advisory | low | Parsed code but no conventional entry point. | 1 / 159 | 100% | 100% |
| `architecture.orphan_module` | architecture | signal | advisory | low | A source file with no recorded import, call or inheritance edge. | 1 / 159 | 100% | 100% |
| `architecture.unclear_entry_points` | architecture | signal | advisory | low | More candidate entry points than the limit. | 1 / 159 | 100% | 100% |
| `dependencies.conflicting_versions` | operations | defect | provisional | low | The same package declared with different versions in different manifests. | 1 / 159 | 100% | 100% |
| `dependencies.duplicated_manifests` | operations | advice | advisory | low | More than one Python manifest in one folder. | 3 / 157 | 100% | 100% |
| `dependencies.no_lock_file` | operations | policy | provisional | medium | A manifest with dependencies and no lock file. | 2 / 158 | 100% | 100% |
| `dependencies.unconstrained_version` | operations | advice | advisory | low | A dependency declared with no version at all. | 1 / 159 | 100% | 100% |
| `dependencies.wildcard_version` | operations | policy | provisional | medium | A dependency version of *, latest or similar. | 2 / 158 | 100% | 100% |
| `operations.no_ci` | operations | advice | advisory | medium | No continuous-integration configuration. | 1 / 159 | 100% | 100% |
| `operations.no_deployment_config` | operations | advice | advisory | low | No container or deployment configuration. | 1 / 159 | 100% | 100% |
| `operations.no_docs` | operations | advice | advisory | low | No docs folder or other documents. | 1 / 159 | 100% | 100% |
| `operations.no_health_check` | operations | advice | advisory | low | Looks like a service but has no health endpoint or HEALTHCHECK. | 2 / 158 | 100% | 100% |
| `operations.no_licence` | operations | policy | gating | medium | No licence file at the root. | 2 / 158 | 100% | 100% |
| `operations.no_logging` | operations | advice | advisory | low | Enough source files and no recognised logging facility. | 1 / 159 | 100% | 100% |
| `operations.no_readme` | operations | advice | advisory | medium | No README at the repository root. | 1 / 159 | 100% | 100% |
| `operations.no_release_signals` | operations | advice | advisory | low | No changelog and no manifest version. | 1 / 159 | 100% | 100% |
| `operations.thin_readme` | operations | advice | advisory | low | A README under the minimum size. | 1 / 159 | 100% | 100% |
| `operations.unrecognised_licence` | operations | policy | provisional | low | A licence file whose text matches no common licence. | 1 / 159 | 100% | 100% |
| `quality.complex_function` | quality | signal | advisory | medium | Cyclomatic complexity at or over the complex limit. | 1 / 159 | 100% | 100% |
| `quality.duplicate_symbol_names` | quality | signal | advisory | low | The same top-level name defined in three or more files. | 1 / 159 | 100% | 100% |
| `quality.large_file` | quality | signal | advisory | low; medium when very large | A source file at or over the large-file limit. | 3 / 157 | 100% | 100% |
| `quality.long_function` | quality | signal | advisory | medium | A function or method at or over the long limit. | 1 / 159 | 100% | 100% |
| `quality.low_test_naming_coverage` | quality | advice | advisory | medium | Few source files have a same-named test file. | 1 / 159 | 100% | 100% |
| `quality.no_tests` | quality | advice | advisory | medium | No file or folder follows a test naming convention. | 1 / 159 | 100% | 100% |
| `quality.todo_markers` | quality | advice | advisory | low; medium from 50 | TODO, FIXME or HACK markers in comments. | 1 / 159 | 100% | 100% |
| `quality.very_complex_function` | quality | signal | advisory | high | Cyclomatic complexity at or over the very-complex limit. | 1 / 159 | 100% | 100% |
| `quality.very_long_function` | quality | signal | advisory | high | A function or method at or over the very-long limit. | 1 / 159 | 100% | 100% |
| `security.bind_all_interfaces` | security | signal | advisory | low | A hard-coded bind to 0.0.0.0. | 1 / 159 | 100% | 100% |
| `security.credential_file_present` | security | policy | provisional | medium | A file named like a credential store exists (name only). | 2 / 158 | 40.0% | 100% |
| `security.debug_enabled` | security | signal | advisory | medium | Debug mode enabled in code or configuration. | 1 / 159 | 100% | 100% |
| `security.env_file_present` | security | policy | gating | high | A file named .env or .env.* exists (name only; templates ignored). | 3 / 157 | 100% | 100% |
| `security.eval_exec` | security | defect | gating | high | Dynamic code execution: eval, exec or new Function. | 3 / 157 | 100% | 100% |
| `security.key_file_present` | security | policy | gating | high | A file with a key or certificate name or extension exists (name only). | 2 / 158 | 100% | 100% |
| `security.permissive_cors` | security | signal | advisory | medium | CORS allows any origin. | 1 / 159 | 100% | 100% |
| `security.secret_pattern` | security | defect | gating | critical to medium, by type | Text matching a secret pattern (token, key block, credential in a URL, hard-coded credential). | 6 / 154 | 100% | 100% |
| `security.shell_exec` | security | defect | gating | high | A shell is started: shell=True, os.system, execSync and similar. | 3 / 157 | 100% | 100% |
| `security.sql_concatenation` | security | signal | advisory | high | SQL built by concatenation or string formatting. | 2 / 158 | 100% | 100% |
| `security.tls_verification_disabled` | security | defect | gating | high | TLS certificate verification switched off. | 3 / 157 | 100% | 100% |
<!-- END GENERATED: rule-reference -->

## Rule quality (ADR 0019 D)

`backend/tests/review_corpus.py` holds a labelled corpus of **synthetic repositories**: a clean base repository
plus one small change per fixture and the exact set of rules that change must trigger. The base triggers
nothing, so every fixture is also a negative for every rule it does not list; near-miss fixtures (one line under a
threshold, a placeholder instead of a secret, a docstring that mentions `os.system`) are the deliberate negatives
for the rules that gate a verdict. All content is invented and nothing in a fixture is executed, imported or
installed: the real review pipeline reads throw-away copies.

`backend/tests/test_review_corpus.py` computes precision and recall per rule and **fails** when a `gating` rule
falls below 97 % of either on the corpus, when a registered rule has no positive and no negative fixture
(`NOT_FIXTURE_TESTABLE` is the explicit, justified allow-list; it is empty), or when the committed snapshot
`backend/tests/fixtures/review_corpus/metrics.json` no longer matches the corpus. `pytest -v -s
tests/test_review_corpus.py` (or `uv run python -m tests.review_corpus`) prints the per-rule table.
`make corpus-metrics` refreshes the snapshot and `make rules-reference` regenerates the tables above; a backend
test fails when this file is stale.

What the corpus found, and what was done (not silently):

- `security.credential_file_present` and `agent_setup.sensitive_file_in_agent_config` judge by file name only, so
  a Markdown document called `secrets-policy.md`, `credentials.md` or `credentials-guide.md` is reported. They were
  gating; they are now **provisional** (the verdict still asks for a review of a policy finding, so nothing is
  hidden). The false positives stay in the corpus, so the table shows them until the name rules can tell a
  document from a store.
- Text matches for `security.eval_exec`, `security.shell_exec` and `security.tls_verification_disabled` in a
  Python file that parses cleanly (and `eval_exec` in JavaScript or TypeScript) are now reported only when the
  parse confirms the call, so a docstring or message that mentions `os.system(` or `eval(` is no longer a finding.
  Other languages, and constructs a parse cannot see, remain pattern matches (`approximate`).
- A quoted placeholder such as `password: "${DB_PASSWORD}"` or `api_key: "<your-key>"` is no longer a
  `security.secret_pattern` hit (the generic credential-assignment pattern only).
- A folder named `deploy/` inside an agent folder (for example a skill called `deploy`) is no longer counted as
  deployment configuration by `operations.no_deployment_config`.

Limits: the corpus is small (most rules have one or two positive fixtures), written by the same people who wrote
the rules, and synthetic. High precision here says the rules behave as designed on these cases; real-world
precision is unknown until the owner has reviewed real findings. Text patterns in languages without a parser
(Java, Go and the rest) are covered only by the rule's own tests, not by this corpus.
