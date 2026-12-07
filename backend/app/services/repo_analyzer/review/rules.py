# ruff: noqa: E501  (the reference table below is one rule per line)
"""Central rule registry (ADR 0019 A): every rule id the review can emit, with its effect and tier.

effect: defect (something is broken), policy (a fact needing a trust decision), signal (a heuristic
match), advice (quality only).
tier:   gating (decidable), provisional (not yet proven precise), advisory (never drives a verdict).
Signal and advice rules are always advisory. `finding()` refuses a rule id that is not listed here,
so a new rule cannot ship unclassified."""

EFFECTS = ("defect", "policy", "signal", "advice")
TIERS = ("gating", "provisional", "advisory")

D, P, S, A = "defect", "policy", "signal", "advice"
G, V, Y = "gating", "provisional", "advisory"

RULES: dict[str, tuple[str, str]] = {
    # security: decidable defects
    "security.secret_pattern": (D, G),
    "security.eval_exec": (D, G),
    "security.shell_exec": (D, G),
    "security.tls_verification_disabled": (D, G),
    # security: files whose contents were never read need a trust decision
    "security.env_file_present": (P, G),
    "security.key_file_present": (P, G),
    "security.credential_file_present": (P, V),  # see TIER_NOTES
    # security: heuristics
    "security.sql_concatenation": (S, Y),
    "security.permissive_cors": (S, Y),
    "security.debug_enabled": (S, Y),
    "security.bind_all_interfaces": (S, Y),
    # dependencies
    "dependencies.no_lock_file": (P, V),
    "dependencies.wildcard_version": (P, V),
    "dependencies.unconstrained_version": (A, Y),
    "dependencies.duplicated_manifests": (A, Y),
    "dependencies.conflicting_versions": (D, V),
    # architecture
    "architecture.import_cycle": (D, V),
    "architecture.god_file": (S, Y),
    "architecture.god_class": (S, Y),
    "architecture.fan_in_hotspot": (S, Y),
    "architecture.fan_out_hotspot": (S, Y),
    "architecture.orphan_module": (S, Y),
    "architecture.no_entry_point": (S, Y),
    "architecture.unclear_entry_points": (S, Y),
    "architecture.layer_violation": (S, Y),
    # quality
    "quality.very_long_function": (S, Y),
    "quality.long_function": (S, Y),
    "quality.very_complex_function": (S, Y),
    "quality.complex_function": (S, Y),
    "quality.large_file": (S, Y),
    "quality.todo_markers": (A, Y),
    "quality.no_tests": (A, Y),
    "quality.low_test_naming_coverage": (A, Y),
    "quality.duplicate_symbol_names": (S, Y),
    # operations
    "operations.no_ci": (A, Y),
    "operations.no_deployment_config": (A, Y),
    "operations.no_readme": (A, Y),
    "operations.thin_readme": (A, Y),
    "operations.no_docs": (A, Y),
    "operations.no_licence": (P, G),
    "operations.unrecognised_licence": (P, V),
    "operations.no_logging": (A, Y),
    "operations.no_health_check": (A, Y),
    "operations.no_release_signals": (A, Y),
    # agent setup (ADR 0019 B): defects only where decidable; prose heuristics are signals
    "agent_setup.hook_script_missing": (D, G),
    "agent_setup.secret_in_agent_config": (D, G),
    "agent_setup.permission_wildcard": (P, G),
    "agent_setup.permission_prompts_disabled": (P, G),
    "agent_setup.sensitive_file_in_agent_config": (P, V),  # see TIER_NOTES
    "agent_setup.mcp_server_unpinned": (P, G),
    "agent_setup.floating_image": (P, G),
    "agent_setup.config_unparseable": (D, V),
    "agent_setup.frontmatter_key_misspelt": (D, V),
    "agent_setup.frontmatter_missing_field": (D, V),
    "agent_setup.broken_link": (D, V),
    "agent_setup.mcp_plaintext_secret": (D, V),
    "agent_setup.frontmatter_key_unknown": (S, Y),
    "agent_setup.missing_referenced_file": (S, Y),
    "agent_setup.prompt_injection_phrase": (S, Y),
    "agent_setup.hidden_characters": (S, Y),
    "agent_setup.deny_contradicts_instruction": (S, Y),
    "agent_setup.constraint_not_enforced": (S, Y),
    "agent_setup.no_instruction_file": (A, Y),
    "agent_setup.instruction_file_large": (A, Y),
    "agent_setup.tool_not_evaluated": (A, Y),
    "agent_setup.description_no_activation_context": (A, Y),
}

# Why a rule is provisional rather than gating, where the labelled corpus (ADR 0019 D) showed it. A rule
# listed here must be provisional; the note is shown in docs/REPO_REVIEW_RULES.md.
TIER_NOTES: dict[str, str] = {
    "security.credential_file_present": (
        "Judged by file name only, so a document such as docs/secrets-policy.md or docs/credentials.md "
        "is reported although it holds no credentials (corpus false positives). Not gating until the "
        "name rule can tell a document from a store."
    ),
    "agent_setup.sensitive_file_in_agent_config": (
        "Judged by file name only, so a guide such as .claude/skills/x/credentials-guide.md is "
        "reported although it holds no secret (corpus false positive). Not gating until the name "
        "rule can tell a document from a store."
    ),
}

# Reference data for docs/REPO_REVIEW_RULES.md, which scripts/gen_rules_reference.py generates from this
# file: (usual severity, one-line description). The severity is the rule's usual rating; the wording is
# the review's, not a quotation of a finding. A test checks that every rule has an entry.
META: dict[str, tuple[str, str]] = {
    "security.secret_pattern": ("critical to medium, by type", "Text matching a secret pattern (token, key block, credential in a URL, hard-coded credential)."),
    "security.eval_exec": ("high", "Dynamic code execution: eval, exec or new Function."),
    "security.shell_exec": ("high", "A shell is started: shell=True, os.system, execSync and similar."),
    "security.tls_verification_disabled": ("high", "TLS certificate verification switched off."),
    "security.env_file_present": ("high", "A file named .env or .env.* exists (name only; templates ignored)."),
    "security.key_file_present": ("high", "A file with a key or certificate name or extension exists (name only)."),
    "security.credential_file_present": ("medium", "A file named like a credential store exists (name only)."),
    "security.sql_concatenation": ("high", "SQL built by concatenation or string formatting."),
    "security.permissive_cors": ("medium", "CORS allows any origin."),
    "security.debug_enabled": ("medium", "Debug mode enabled in code or configuration."),
    "security.bind_all_interfaces": ("low", "A hard-coded bind to 0.0.0.0."),
    "dependencies.no_lock_file": ("medium", "A manifest with dependencies and no lock file."),
    "dependencies.wildcard_version": ("medium", "A dependency version of *, latest or similar."),
    "dependencies.unconstrained_version": ("low", "A dependency declared with no version at all."),
    "dependencies.duplicated_manifests": ("low", "More than one Python manifest in one folder."),
    "dependencies.conflicting_versions": ("low", "The same package declared with different versions in different manifests."),
    "architecture.import_cycle": ("medium; high from five files", "Files that import each other, directly or through others."),
    "architecture.god_file": ("medium; high at twice the limit", "A file over the line or symbol limit."),
    "architecture.god_class": ("medium", "A class over the line or method limit."),
    "architecture.fan_in_hotspot": ("low", "A file imported by many other files."),
    "architecture.fan_out_hotspot": ("low", "A file that imports many other files."),
    "architecture.orphan_module": ("low", "A source file with no recorded import, call or inheritance edge."),
    "architecture.no_entry_point": ("low", "Parsed code but no conventional entry point."),
    "architecture.unclear_entry_points": ("low", "More candidate entry points than the limit."),
    "architecture.layer_violation": ("medium", "A models, domain or entities file importing from the API or UI layer."),
    "quality.very_long_function": ("high", "A function or method at or over the very-long limit."),
    "quality.long_function": ("medium", "A function or method at or over the long limit."),
    "quality.very_complex_function": ("high", "Cyclomatic complexity at or over the very-complex limit."),
    "quality.complex_function": ("medium", "Cyclomatic complexity at or over the complex limit."),
    "quality.large_file": ("low; medium when very large", "A source file at or over the large-file limit."),
    "quality.todo_markers": ("low; medium from 50", "TODO, FIXME or HACK markers in comments."),
    "quality.no_tests": ("medium", "No file or folder follows a test naming convention."),
    "quality.low_test_naming_coverage": ("medium", "Few source files have a same-named test file."),
    "quality.duplicate_symbol_names": ("low", "The same top-level name defined in three or more files."),
    "operations.no_ci": ("medium", "No continuous-integration configuration."),
    "operations.no_deployment_config": ("low", "No container or deployment configuration."),
    "operations.no_readme": ("medium", "No README at the repository root."),
    "operations.thin_readme": ("low", "A README under the minimum size."),
    "operations.no_docs": ("low", "No docs folder or other documents."),
    "operations.no_licence": ("medium", "No licence file at the root."),
    "operations.unrecognised_licence": ("low", "A licence file whose text matches no common licence."),
    "operations.no_logging": ("low", "Enough source files and no recognised logging facility."),
    "operations.no_health_check": ("low", "Looks like a service but has no health endpoint or HEALTHCHECK."),
    "operations.no_release_signals": ("low", "No changelog and no manifest version."),
    "agent_setup.hook_script_missing": ("high", "A hook runs a script that does not exist."),
    "agent_setup.secret_in_agent_config": ("by type", "A secret pattern in an agent instruction or configuration file."),
    "agent_setup.permission_wildcard": ("high", "An allow rule that lets the agent run any or an unbounded command."),
    "agent_setup.permission_prompts_disabled": ("high", "A setting that switches permission prompts off."),
    "agent_setup.sensitive_file_in_agent_config": ("high", "A secret-looking file inside an agent configuration folder (name only)."),
    "agent_setup.mcp_server_unpinned": ("medium", "An MCP server fetched by a runner without an exact version."),
    "agent_setup.floating_image": ("medium", "A container image that is not pinned."),
    "agent_setup.config_unparseable": ("medium", "A settings, hooks, MCP or plugin file that is not valid JSON."),
    "agent_setup.frontmatter_key_misspelt": ("medium", "A front matter key that is a near match for a known one."),
    "agent_setup.frontmatter_missing_field": ("medium", "A skill or agent without front matter, a name or a description."),
    "agent_setup.broken_link": ("low", "A Markdown link or @file import to a file that does not exist."),
    "agent_setup.mcp_plaintext_secret": ("high", "An MCP server holds a secret as a literal value."),
    "agent_setup.frontmatter_key_unknown": ("low", "A front matter key the review does not know."),
    "agent_setup.missing_referenced_file": ("low", "A path in code formatting that does not exist."),
    "agent_setup.prompt_injection_phrase": ("medium", "Instruction text that matches a prompt-injection phrase."),
    "agent_setup.hidden_characters": ("medium", "Zero-width, bidirectional or tag characters in instruction text."),
    "agent_setup.deny_contradicts_instruction": ("medium", "An instruction asks for a command the permissions deny."),
    "agent_setup.constraint_not_enforced": ("medium", "An agent says not to commit, push or write but its tools allow it."),
    "agent_setup.no_instruction_file": ("low", "Agent tooling exists but no instruction file."),
    "agent_setup.instruction_file_large": ("low; medium when very large", "An instruction file over the token budget."),
    "agent_setup.tool_not_evaluated": ("low", "Files of a tool whose settings the review does not evaluate."),
    "agent_setup.description_no_activation_context": ("low", "A skill or agent description that says nothing about when to use it."),
}  # fmt: skip
assert set(META) == set(RULES), "every rule needs reference data"


for _rule, (_effect, _tier) in RULES.items():
    assert _effect in EFFECTS and _tier in TIERS, _rule
    assert _effect in ("defect", "policy") or _tier == "advisory", _rule  # ADR 0019 A1
assert all(RULES[_r][1] == "provisional" for _r in TIER_NOTES), "a tier note explains a demotion"


def classify(rule_id: str) -> tuple[str, str]:
    """(effect, tier) of a rule; an unlisted rule is a programming error, not a default."""
    try:
        return RULES[rule_id]
    except KeyError:
        raise KeyError(f"Rule {rule_id!r} is not in the rule registry (review/rules.py)") from None
