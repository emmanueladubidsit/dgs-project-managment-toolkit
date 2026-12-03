"""Secret check on extracted text: reports the line and the kind only, never the value.
Reuses the project's secret patterns (services/privacy.py) and their labels."""

from app.services.repo_analyzer.review.patterns import SECRET_PATTERNS, secret_kind

MAX_HITS = 50


def find_secrets(text: str) -> list[dict]:
    hits: list[dict] = []
    seen: set[tuple[int, str]] = set()
    for idx, pattern in enumerate(SECRET_PATTERNS):
        label = secret_kind(idx)[0]
        for m in pattern.finditer(text):
            key = (text.count("\n", 0, m.start()) + 1, label)
            if key not in seen:
                seen.add(key)
                hits.append({"line": key[0], "type": key[1]})
            if len(hits) >= MAX_HITS:
                break
    return sorted(hits, key=lambda h: (h["line"], h["type"]))[:MAX_HITS]
