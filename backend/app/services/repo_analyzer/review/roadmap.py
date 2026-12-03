"""Prioritised roadmap, derived deterministically from severity and category. It is a proposal
for the human reviewer, not a decision."""

BUCKETS = (
    ("essential", "Essential for release"),
    ("important", "Important for release"),
    ("desirable", "Desirable"),
    ("post_release", "Post-release improvement"),
)
LABELS = dict(BUCKETS)
# severity -> bucket, with security findings promoted one step where the table says so
_BY_SEVERITY = {"critical": "essential", "high": "important", "medium": "desirable",
                "low": "post_release"}  # fmt: skip
_SECURITY_PROMOTION = {"high": "essential", "medium": "important"}


def bucket_for(finding: dict) -> str:
    if finding["category"] == "security" and finding["severity"] in _SECURITY_PROMOTION:
        return _SECURITY_PROMOTION[finding["severity"]]
    return _BY_SEVERITY[finding["severity"]]


def group(findings: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {key: [] for key, _ in BUCKETS}
    for f in findings:
        out[bucket_for(f)].append(f)
    return out


NOTE = (
    "A proposal for the human reviewer, worked out from severity and category by fixed rules. "
    "It is not a decision and not an acceptance."
)


def proposal(findings: list[dict]) -> dict:
    """The roadmap as the API returns it: the same grouping the Word and PowerPoint documents use
    (`group`), with just what a client needs to list each finding."""
    grouped = group(findings)
    return {
        "note": NOTE,
        "groups": [
            {
                "key": key,
                "label": label,
                "items": [
                    {
                        "id": f["id"],
                        "title": f["title"],
                        "severity": f["severity"],
                        "category": f["category"],
                    }  # fmt: skip
                    for f in grouped[key]
                ],
            }
            for key, label in BUCKETS
        ],
    }
