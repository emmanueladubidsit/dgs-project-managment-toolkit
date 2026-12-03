"""Prompt templates (rule-based, no AI). Each gives the 'wanted output' wording."""

TEMPLATES: dict[str, dict[str, str]] = {
    "summarise": {
        "name": "Summarise",
        "description": "A short summary of the main points.",
        "context": "You are helping me understand some text that I copied from an image.",
        "wanted": "Summarise the text above in a few clear points. Keep it faithful to the text.",
    },
    "explain": {
        "name": "Explain",
        "description": "Explain it in plain language.",
        "context": "You are helping me understand some text that I copied from an image.",
        "wanted": "Explain the text above in plain language, defining any technical terms.",
    },
    "rewrite": {
        "name": "Rewrite",
        "description": "Rewrite it more clearly.",
        "context": "You are helping me improve some text that I copied from an image.",
        "wanted": "Rewrite the text above so it is clear and well organised, keeping the meaning.",
    },
    "extract": {
        "name": "Extract structured data",
        "description": "Pull out the facts as a table or list.",
        "context": "You are helping me extract data from text that I copied from an image.",
        "wanted": (
            "Extract the key facts from the text above as a structured list or table. "
            "Do not invent anything; mark unclear items as unclear."
        ),
    },
    "review": {
        "name": "Review code or config",
        "description": "Check code or configuration for problems.",
        "context": "You are reviewing code or configuration that I copied from an image.",
        "wanted": (
            "Review the code or configuration above. List mistakes, risks and improvements, "
            "and note that the text came from an image so characters may be misread."
        ),
    },
    "translate": {
        "name": "Translate",
        "description": "Translate it into another language.",
        "context": "You are helping me translate text that I copied from an image.",
        "wanted": (
            "Translate the text above into the language I name below (English if I name none), "
            "keeping its meaning and layout."
        ),
    },
    "custom": {
        "name": "Custom",
        "description": "Only your own instructions around the text.",
        "context": "I copied some text from an image and have a request about it.",
        "wanted": "",
    },
}


def list_templates() -> list[dict]:
    return [
        {"id": k, "name": v["name"], "description": v["description"]} for k, v in TEMPLATES.items()
    ]
