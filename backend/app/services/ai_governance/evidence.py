# ruff: noqa: E501
"""Evidence from the repository review (ADR 0022, slice 3): suggestions, never scores.

Rule-based findings from the AI-agent setup category (ADR 0019 B) are grouped into a few families.
Each family is evidence for one scoring dimension. The wording is written here; a suggestion names
rule ids, counts and file paths only, never file contents or secret values. No number is suggested:
the owner confirms every score."""

from datetime import date, datetime

from app.services.ai_governance.reference import DIMENSION_NAMES

SOURCE = "repository review (rule ids)"
MAX_PATHS = 5
CATEGORY = "agent_setup"

# family id -> (dimension, direction, text, rule ids)
FAMILIES: dict[str, tuple[str, str, str, tuple[str, ...]]] = {
    "permissions_unbounded": (
        "irreversibility", "raises",
        "The review found allow rules that let an agent run any or an unbounded command, so its "
        "actions may not be easy to undo.",
        ("agent_setup.permission_wildcard",),
    ),
    "prompts_disabled": (
        "autonomy_level", "raises",
        "The review found a setting that switches permission prompts off, so the agent can act "
        "without asking.",
        ("agent_setup.permission_prompts_disabled",),
    ),
    "constraint_not_enforced": (
        "autonomy_level", "raises",
        "An instruction tells the agent not to commit, push or write, but its tool permissions "
        "still allow it; the limit is stated, not enforced.",
        ("agent_setup.constraint_not_enforced",),
    ),
    "hooks_missing_script": (
        "integration_dependencies", "informational",
        "A hook refers to a script that does not exist, so a control that relies on it may not run.",
        ("agent_setup.hook_script_missing",),
    ),
    "mcp_unpinned": (
        "integration_dependencies", "raises",
        "Outside tools (MCP servers or container images) are fetched without an exact version, so "
        "what runs can change without notice.",
        ("agent_setup.mcp_server_unpinned", "agent_setup.floating_image"),
    ),
    "secrets_in_config": (
        "data_information", "raises",
        "The review found a secret-looking value, or an MCP server holding one as plain text, in an "
        "agent file. The value is not shown or stored.",
        ("agent_setup.secret_in_agent_config", "agent_setup.mcp_plaintext_secret"),
    ),
    "sensitive_files": (
        "data_information", "raises",
        "A secret-looking file sits inside an agent configuration folder (name only), so the agent "
        "may be able to reach it.",
        ("agent_setup.sensitive_file_in_agent_config",),
    ),
    "instruction_risk": (
        "risk_compliance", "raises",
        "Instruction text matches a prompt-injection phrase or contains hidden characters, which "
        "weakens trust in what the agent is told to do.",
        ("agent_setup.prompt_injection_phrase", "agent_setup.hidden_characters"),
    ),
    "instruction_conflict": (
        "risk_compliance", "informational",
        "An instruction asks for a command that the permissions deny, so the written rules and the "
        "settings disagree.",
        ("agent_setup.deny_contradicts_instruction",),
    ),
    "setup_hygiene": (
        "risk_compliance", "informational",
        "The agent setup has housekeeping gaps (for example no instruction file, unreadable "
        "settings, missing or misspelt front matter, broken links, or tools the review does not "
        "evaluate).",
        (
            "agent_setup.no_instruction_file", "agent_setup.instruction_file_large",
            "agent_setup.config_unparseable", "agent_setup.frontmatter_key_misspelt",
            "agent_setup.frontmatter_missing_field", "agent_setup.frontmatter_key_unknown",
            "agent_setup.broken_link", "agent_setup.missing_referenced_file",
            "agent_setup.tool_not_evaluated", "agent_setup.description_no_activation_context",
        ),
    ),
}  # fmt: skip
RULE_TO_FAMILY = {r: fam for fam, (_, _, _, rules) in FAMILIES.items() for r in rules}
TOOLING_ID = "tooling_detected"

NONE_DETECTED = "No AI-agent tooling was detected in the linked repository review."
NO_SECTION = (
    "The linked review has no agent setup section (it was generated before that category "
    "existed), so no evidence can be suggested. Run the review again."
)


def review_date(row) -> date:
    """The date the review was taken: its own timestamp, else when the analysis was created."""
    stamp = (row.review or {}).get("generated_at")
    if isinstance(stamp, str):
        try:
            return datetime.fromisoformat(stamp).date()
        except ValueError:
            pass
    return (row.finished_at or row.created_at).date()


def _tooling_text(tools: list[dict]) -> str:
    names = ", ".join(sorted({str(t.get("label", t.get("tool", "")))[:40] for t in tools}))
    return (
        f"The repository review detected AI-agent tooling ({names}), which shows an agent can act on "
        "this repository."
    )


def build(row, use, *, taken: date | None = None) -> dict:
    """Suggestions for `use` from the stored review of `row`. Reads only; writes nothing."""
    review = row.review or {}
    taken = taken or review_date(row)
    info = (review.get("metrics") or {}).get("agent_setup")
    base = {
        "ai_use_id": str(use.id),
        "repo_analysis_id": str(row.id),
        "review_taken_at": review.get("generated_at") or taken.isoformat(),
        "review_date": taken,
        "writes_nothing": True,
        "numeric_score_suggested": False,
        "note": "These are suggestions for the evidence text only. No score is suggested or changed.",
    }
    stale = None
    if use.updated_at is not None and use.updated_at.date() > taken:
        stale = (
            f"The review was taken on {taken.isoformat()}, before this AI use was last changed on "
            f"{use.updated_at.date().isoformat()}. Check that it still describes the setup."
        )
    if info is None:
        return {**base, "agent_setup_status": "no_agent_setup_section", "status_text": NO_SECTION,
                "staleness_note": stale, "suggestions": []}  # fmt: skip
    tools = info.get("tools") or []
    if not tools:
        return {**base, "agent_setup_status": "none_detected", "status_text": NONE_DETECTED,
                "staleness_note": stale, "suggestions": []}  # fmt: skip
    suggestions = [
        {
            "id": TOOLING_ID,
            "dimension": "autonomy_level",
            "dimension_name": DIMENSION_NAMES["autonomy_level"],
            "evidence_text": _tooling_text(tools),
            "evidence_label": "verified_fact",
            "source": SOURCE,
            "suggested_direction": "informational",
            "rules": [],
            "tools": [
                {"tool": t.get("tool"), "label": t.get("label"), "files": t.get("files")}
                for t in tools
            ],
        }
    ]
    grouped: dict[str, dict] = {}
    for f in review.get("findings") or []:
        rule = f.get("rule_id")
        fam = RULE_TO_FAMILY.get(rule)
        if fam is None:
            continue
        g = grouped.setdefault(fam, {"rules": {}, "paths": set()})
        r = g["rules"].setdefault(rule, {"rule_id": rule, "findings": 0, "occurrences": 0})
        r["findings"] += 1
        r["occurrences"] += int(f.get("occurrences") or 1)
        for e in f.get("evidence") or []:
            if e.get("path"):
                g["paths"].add(str(e["path"])[:200])
    for fam, (dim, direction, text, _) in FAMILIES.items():
        g = grouped.get(fam)
        if g is None:
            continue
        paths = sorted(g["paths"])
        suggestions.append({
            "id": fam,
            "dimension": dim,
            "dimension_name": DIMENSION_NAMES[dim],
            "evidence_text": text,
            "evidence_label": "verified_fact",
            "source": SOURCE,
            "suggested_direction": direction,
            "rules": sorted(g["rules"].values(), key=lambda r: r["rule_id"]),
            "paths": paths[:MAX_PATHS],
            "paths_total": len(paths),
        })  # fmt: skip
    return {**base, "agent_setup_status": "tooling_detected", "status_text": None,
            "staleness_note": stale, "suggestions": suggestions}  # fmt: skip
