# ruff: noqa: E501
"""Reference data for the AI use register, in this workspace's own wording.

The ten dimensions, the capability classes and the idea of tiered oversight follow the structure of the
AI Capability Governance playbook by cyberdudeuk (CC BY 4.0). The score guides, the six-level autonomy scale,
the guardrails and the override controls below are this workspace's own text and are not copied from it.
"""

SCALE_NOTE = (
    "Workspace scale, inspired by the AI Capability Governance playbook (CC BY 4.0); not copied. "
    "The level names, guardrails and override controls are this workspace's own and are not the playbook's."
)

KINDS = ("workspace_feature", "agent_on_project", "external_tool", "other")
CAPABILITY_CLASSES = ("generative", "agentic", "declarative")
CAPABILITY_CLASS_HELP = {
    "generative": "Produces text, images or code for a person to read and use.",
    "agentic": "Takes steps or runs tools on its own, so it can change things.",
    "declarative": "Follows fixed rules or a stated specification; the same input gives the same output.",
}
STATUSES = ("draft", "assessed")

EVIDENCE_LABELS = {
    "verified_fact": "Verified fact",
    "organisation_reported": "Organisation-reported",
    "supplier_claim": "Supplier claim",
    "interpretation": "Interpretation",
    "recommendation": "Recommendation",
    "unresolved": "Unresolved",
}

OUTCOMES = {
    "approve": "Approve",
    "approve_with_conditions": "Approve with conditions",
    "pilot": "Pilot",
    "restrict": "Restrict",
    "extend": "Extend",
    "stop": "Stop",
}
CONDITION_OUTCOMES = ("approve_with_conditions", "restrict")
INCOMPLETE_OK_OUTCOMES = ("pilot", "stop")

MIN_SCORE, MAX_SCORE = 1, 5

# id, name, question, guide (score 1..5)
DIMENSIONS: tuple[dict, ...] = (
    {
        "id": "usage_adoption",
        "name": "Usage and adoption",
        "question": "How often is it used, and by how many people?",
        "guide": {
            1: "Rarely or one-off; tried by one person.",
            2: "Occasional use by one or two people.",
            3: "Regular use by a small team.",
            4: "Daily use across a team or several projects.",
            5: "Embedded in daily work for everyone, or hard to do without.",
        },
    },
    {
        "id": "audience_reach",
        "name": "Audience and reach",
        "question": "Who sees or receives what it produces?",
        "guide": {
            1: "Only the owner, privately.",
            2: "The owner and a few close colleagues.",
            3: "A whole team or one client.",
            4: "Several clients, partners or an organisation.",
            5: "The public or a very wide audience.",
        },
    },
    {
        "id": "business_impact",
        "name": "Business impact",
        "question": "How much does the work depend on it?",
        "guide": {
            1: "Nice to have; work carries on unchanged without it.",
            2: "Saves some time; easy to replace.",
            3: "Important to a delivery; replacing it would cost days.",
            4: "Delivery or revenue noticeably depends on it.",
            5: "The service or business could not run without it.",
        },
    },
    {
        "id": "decision_impact",
        "name": "Decision impact",
        "question": "How far do its outputs shape decisions?",
        "guide": {
            1: "Never used to decide anything.",
            2: "Background information a person weighs lightly.",
            3: "One input among several to routine decisions.",
            4: "Strongly steers significant decisions.",
            5: "Effectively decides, or decisions affect people's rights, money or safety.",
        },
    },
    {
        "id": "data_information",
        "name": "Data and information",
        "question": "What information can it see or handle?",
        "guide": {
            1: "Public or invented material only.",
            2: "Internal, low-sensitivity working material.",
            3: "Project material that is confidential to a client or the owner.",
            4: "Personal data or commercially sensitive material.",
            5: "Special-category, security or credential-bearing material.",
        },
    },
    {
        "id": "autonomy_level",
        "name": "Autonomy level",
        "question": "How much can it do without a person checking each step?",
        "guide": {
            1: "Only informs or answers when asked.",
            2: "Recommends; a person always does the work.",
            3: "Acts only after a person approves each action.",
            4: "Acts within set limits and reports afterwards.",
            5: "Runs on its own or directs other agents.",
        },
    },
    {
        "id": "irreversibility",
        "name": "Irreversibility",
        "question": "If it gets something wrong, how hard is it to undo?",
        "guide": {
            1: "Nothing is changed; output is discarded if wrong.",
            2: "Easy to undo within minutes (a draft, a local edit).",
            3: "Undoable with effort (reverting a commit, restoring a file).",
            4: "Hard to undo; some harm may remain.",
            5: "Cannot be undone, or harm reaches other people.",
        },
    },
    {
        "id": "integration_dependencies",
        "name": "Integration and dependencies",
        "question": "How much does it connect to other systems, or rely on a supplier?",
        "guide": {
            1: "Stands alone; nothing depends on it.",
            2: "Reads from one local source.",
            3: "Connected to a few tools; one outside supplier.",
            4: "Connected to many systems or holds credentials for them.",
            5: "Central to a chain of systems, or depends on a supplier that cannot be replaced.",
        },
    },
    {
        "id": "risk_compliance",
        "name": "Risk and compliance",
        "question": "What rules, contracts or duties apply?",
        "guide": {
            1: "No specific rules apply.",
            2: "General good practice only.",
            3: "A contract term or policy applies.",
            4: "A legal or regulatory duty applies (for example data protection).",
            5: "A strict regulatory regime applies, or a breach would be reportable.",
        },
    },
    {
        "id": "public_consequence",
        "name": "Public consequence",
        "question": "What happens publicly if it fails or misleads?",
        "guide": {
            1: "No outside party would notice.",
            2: "A small private embarrassment.",
            3: "A client would notice and complain.",
            4: "Reputational damage or a formal complaint.",
            5: "Public harm, press interest or loss of trust at scale.",
        },
    },
)
DIMENSION_IDS = tuple(d["id"] for d in DIMENSIONS)
DIMENSION_NAMES = {d["id"]: d["name"] for d in DIMENSIONS}

# Ten dimensions scored 1..5 give a true minimum of 10 and a maximum of 50. The playbook states 12-20 for Low
# because 12 was its lowest practical score; this workspace uses 10, the arithmetic minimum, so no total is
# left without a band.
BANDS: tuple[dict, ...] = (
    {"tier": "low", "name": "Low", "min": 10, "max": 20},
    {"tier": "moderate", "name": "Moderate", "min": 21, "max": 30},
    {"tier": "high", "name": "High", "min": 31, "max": 40},
    {"tier": "very_high", "name": "Very high", "min": 41, "max": 50},
)
BANDS_NOTE = (
    "Total of ten scores from 1 to 5, so 10 is the lowest possible total. The playbook states 12 to 20 for Low "
    "because 12 was its lowest practical score; this workspace starts Low at 10. The bands are a starting point, "
    "not a standard for your organisation."
)

TIER_CONTROLS = {
    "incomplete": {
        "name": "Incomplete",
        "controls": "Score all ten dimensions before relying on a tier. No tier is guessed from partial scores.",
    },
    "low": {
        "name": "Low",
        "controls": "Owner review once a year or when the use changes. Keep the basic guardrails on. "
        "A short note of what it is used for is enough.",
    },
    "moderate": {
        "name": "Moderate",
        "controls": "A recorded decision with a review date within twelve months. Check outputs against the source "
        "before they leave the workspace. Name who can switch it off.",
    },
    "high": {
        "name": "High",
        "controls": "A recorded decision with conditions and a review within six months. A named person checks "
        "outputs before use, and the override controls are tested. Look again at data and autonomy before any extension.",
    },
    "very_high": {
        "name": "Very high",
        "controls": "Do not extend without a fresh, documented decision. Review within three months. Independent "
        "second check of the scores, tested override controls, and a written plan for stopping and recovering.",
    },
}

AUTONOMY_LEVELS: tuple[dict, ...] = (
    {"level": 1, "name": "Inform", "description": "Answers or shows information when asked; takes no action.",
     "human_role": "Reader who decides what to do with the answer"},
    {"level": 2, "name": "Recommend", "description": "Proposes options or drafts; a person carries out the work.",
     "human_role": "Author who reviews and does the work"},
    {"level": 3, "name": "Act after approval", "description": "Prepares an action and waits for approval of each one.",
     "human_role": "Approver of every action"},
    {"level": 4, "name": "Act within limits and report", "description": "Acts alone inside set limits and reports afterwards.",
     "human_role": "Supervisor who sets the limits and reads the reports"},
    {"level": 5, "name": "Act autonomously with monitoring", "description": "Runs on its own; people watch results and can step in.",
     "human_role": "Monitor with authority to stop it"},
    {"level": 6, "name": "Delegate to other agents", "description": "Directs other agents, which in turn act.",
     "human_role": "Accountable owner of the whole chain"},
)  # fmt: skip

GUARDRAILS: tuple[dict, ...] = (
    {"id": "scoped_access", "name": "Scoped access",
     "description": "It can reach only the files, data and tools its job needs."},
    {"id": "no_secrets", "name": "No secrets or credentials in reach",
     "description": "Keys, tokens and passwords are kept out of what it can read."},
    {"id": "human_review", "name": "Human review of outputs",
     "description": "A named person reads what it produces before it is used or sent."},
    {"id": "labelled_output", "name": "Output labelled as AI-made",
     "description": "Drafts say they came from AI and are awaiting review."},
    {"id": "action_logging", "name": "Actions logged",
     "description": "What it did and when can be seen afterwards."},
    {"id": "limits_set", "name": "Limits set",
     "description": "Size, time, cost or action limits are in place."},
    {"id": "tested_before_use", "name": "Tested before relying on it",
     "description": "Its behaviour was checked on realistic examples first."},
)  # fmt: skip

OVERRIDE_CONTROLS: tuple[dict, ...] = (
    {"id": "switch_off", "name": "Can be switched off",
     "description": "One step turns it off, with no one else's help."},
    {"id": "pause_and_resume", "name": "Can be paused",
     "description": "Work can be held part-way and resumed or abandoned."},
    {"id": "undo_path", "name": "Changes can be undone",
     "description": "A known way restores the previous state."},
    {"id": "named_owner", "name": "Named person can overrule it",
     "description": "A person with authority can reject any output or action."},
)  # fmt: skip
GUARDRAIL_IDS = tuple(g["id"] for g in GUARDRAILS)
OVERRIDE_IDS = tuple(o["id"] for o in OVERRIDE_CONTROLS)


def reference() -> dict:
    return {
        "scale_note": SCALE_NOTE,
        "kinds": list(KINDS),
        "capability_classes": [
            {"id": c, "help": CAPABILITY_CLASS_HELP[c]} for c in CAPABILITY_CLASSES
        ],
        "dimensions": [
            {**d, "guide": {str(k): v for k, v in d["guide"].items()}} for d in DIMENSIONS
        ],
        "score_range": {"min": MIN_SCORE, "max": MAX_SCORE},
        "bands": list(BANDS),
        "bands_note": BANDS_NOTE,
        "tier_controls": TIER_CONTROLS,
        "autonomy_levels": list(AUTONOMY_LEVELS),
        "guardrails": list(GUARDRAILS),
        "override_controls": list(OVERRIDE_CONTROLS),
        "evidence_labels": [{"id": k, "name": v} for k, v in EVIDENCE_LABELS.items()],
        "outcomes": [{"id": k, "name": v} for k, v in OUTCOMES.items()],
        "decision_rules": {
            "conditions_required_for": list(CONDITION_OUTCOMES),
            "allowed_when_incomplete": list(INCOMPLETE_OK_OUTCOMES),
        },
    }
