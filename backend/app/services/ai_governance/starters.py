# ruff: noqa: E501
"""Draft templates for this workspace's own AI features. Returned, never saved; always unscored,
so the owner scores every dimension and no tier is pre-judged. The autonomy level is only
suggested (`suggested_autonomy_level`); the owner sets the real one."""

STARTERS: tuple[dict, ...] = (
    {"name": "Optional AI assistant",
     "description": "The workspace assistant that answers questions and drafts text from workspace data when a key is set.",
     "kind": "workspace_feature", "capability_class": "generative", "suggested_autonomy_level": 2},
    {"name": "AI drafts in the prototype builder",
     "description": "Layout and wording drafts for design documents, shown as drafts awaiting review.",
     "kind": "workspace_feature", "capability_class": "generative", "suggested_autonomy_level": 2},
    {"name": "Image to prompt with AI vision",
     "description": "An uploaded image is sent to an outside vision service to describe it as a prompt.",
     "kind": "workspace_feature", "capability_class": "generative", "suggested_autonomy_level": 1},
    {"name": "Repository review commentary drafts",
     "description": "Plain-language commentary on rule-based review findings, drafted by AI for a person to review.",
     "kind": "workspace_feature", "capability_class": "generative", "suggested_autonomy_level": 2},
    {"name": "Claude Code on a connected project",
     "description": "A coding agent that reads and edits files and runs commands in a connected project folder.",
     "kind": "agent_on_project", "capability_class": "agentic", "suggested_autonomy_level": 3},
)  # fmt: skip


def starters() -> list[dict]:
    return [
        {**s, "autonomy_level": None, "project_id": None, "repo_analysis_id": None, "scores": {}, "guardrails": {},
         "override_controls": {}, "status": "draft", "saved": False}
        for s in STARTERS
    ]  # fmt: skip
