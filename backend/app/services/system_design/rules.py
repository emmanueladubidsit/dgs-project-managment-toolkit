# ruff: noqa: E501  (the reference table below is one rule per line)
"""Rule registry for the system design analysis (ADR 0023). Same vocabulary as the repository review
(ADR 0019 A): effect defect / policy / signal / advice, tier gating / provisional / advisory.

None of these rules is proven on a labelled corpus yet, so no rule is gating. Signal and advice rules
are always advisory; the two policy rules are provisional because they need the owner's decision
(for example "this service is local-only, so no authentication is intended") and can be waived."""

EFFECTS = ("defect", "policy", "signal", "advice")
TIERS = ("gating", "provisional", "advisory")

P, S, A = "policy", "signal", "advice"
V, Y = "provisional", "advisory"

RULES: dict[str, tuple[str, str]] = {
    "design.no_authentication": (P, V),
    "design.no_authorisation": (P, V),
    "design.no_health_check": (A, Y),
    "design.single_instance": (S, Y),
    "design.single_database_instance": (S, Y),
    "design.no_backup_evidence": (A, Y),
    "design.no_migrations": (A, Y),
    "design.in_memory_state": (S, Y),
    "design.replicas_without_balancer": (S, Y),
    "design.no_cache": (A, Y),
    "design.no_api_versioning": (A, Y),
    "design.no_api_description": (A, Y),
    "design.unpaginated_list": (S, Y),
    "design.no_rate_limiting": (A, Y),
    "design.no_input_validation": (A, Y),
    "design.outbound_call_no_timeout": (S, Y),
    "design.no_retry_or_breaker": (A, Y),
    "design.no_metrics_or_tracing": (A, Y),
}

# (usual severity, one-line description) for docs/SYSTEM_DESIGN_RULES.md, which a test keeps in step.
META: dict[str, tuple[str, str]] = {
    "design.no_authentication": ("medium", "The code serves endpoints but no authentication library or marker was found."),
    "design.no_authorisation": ("medium", "Authentication was found but no role, permission or scope check."),
    "design.no_health_check": ("low", "A service with endpoints and no health endpoint, HEALTHCHECK or probe."),
    "design.single_instance": ("low", "Deployment configuration runs one instance of the service, with no replicas or autoscaling."),
    "design.single_database_instance": ("medium", "One database container and no replica, standby or managed-service setting."),
    "design.no_backup_evidence": ("low", "A data store and no backup command or schedule in the repository."),
    "design.no_migrations": ("low", "A relational data store and no migration tool or folder."),
    "design.in_memory_state": ("low", "Module-level mutable state (sessions, caches) that would differ between instances."),
    "design.replicas_without_balancer": ("low", "More than one replica is configured and no balancer, ingress or proxy was found."),
    "design.no_cache": ("low", "A request rate supplied by the owner is high and no cache was found."),
    "design.no_api_versioning": ("low", "Five or more endpoints and no version in any path."),
    "design.no_api_description": ("low", "Three or more endpoints and no OpenAPI, GraphQL or protobuf description."),
    "design.unpaginated_list": ("low", "Files that define routes and mention no limit, page or cursor."),
    "design.no_rate_limiting": ("low", "A service with endpoints and no rate-limiting library or marker."),
    "design.no_input_validation": ("low", "A service with endpoints and no validation library."),
    "design.outbound_call_no_timeout": ("medium", "An HTTP client call on a line with no timeout."),
    "design.no_retry_or_breaker": ("low", "Outbound HTTP calls and no retry, back-off or circuit-breaker library or marker."),
    "design.no_metrics_or_tracing": ("low", "A service and no metrics, tracing or error-tracking library."),
}  # fmt: skip
assert set(META) == set(RULES), "every rule needs reference data"

for _rule, (_effect, _tier) in RULES.items():
    assert _effect in EFFECTS and _tier in TIERS, _rule
    assert _effect == "policy" or _tier == "advisory", (
        _rule
    )  # signals and advice never drive a verdict


def classify(rule_id: str) -> tuple[str, str]:
    try:
        return RULES[rule_id]
    except KeyError:
        raise KeyError(f"Rule {rule_id!r} is not in the design rule registry") from None


def reference_markdown() -> str:
    """The text of docs/SYSTEM_DESIGN_RULES.md."""
    lines = [
        "# System design analysis rules",
        "",
        "Generated from `backend/app/services/system_design/rules.py` (ADR 0023). A test fails if this file drifts.",
        "",
        "| Rule | Effect | Tier | Usual severity | What it reports |",
        "|---|---|---|---|---|",
    ]
    for rule in sorted(RULES):
        effect, tier = RULES[rule]
        severity, text = META[rule]
        lines.append(f"| `{rule}` | {effect} | {tier} | {severity} | {text} |")
    lines += [
        "",
        "Every rule is advisory or provisional until a labelled corpus proves it precise (ADR 0019 D).",
        "",
    ]
    return "\n".join(lines)
