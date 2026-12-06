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
    "security.credential_file_present": (P, G),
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
    "agent_setup.sensitive_file_in_agent_config": (P, G),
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

for _rule, (_effect, _tier) in RULES.items():
    assert _effect in EFFECTS and _tier in TIERS, _rule
    assert _effect in ("defect", "policy") or _tier == "advisory", _rule  # ADR 0019 A1


def classify(rule_id: str) -> tuple[str, str]:
    """(effect, tier) of a rule; an unlisted rule is a programming error, not a default."""
    try:
        return RULES[rule_id]
    except KeyError:
        raise KeyError(f"Rule {rule_id!r} is not in the rule registry (review/rules.py)") from None
