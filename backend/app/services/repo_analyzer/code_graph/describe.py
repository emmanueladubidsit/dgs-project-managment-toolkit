"""Deterministic roles and explanations (no AI): docstring line, route, naming/path role, and
who uses / is used by the node. Names only."""

import re
from pathlib import PurePosixPath

NEIGHBOUR_LIMIT = 8

# (label, pattern over lower-cased path); first match wins.
ROLE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (label, re.compile(pattern))
    for label, pattern in (
        ("tests", r"(^|/)(tests?|__tests__|specs?|e2e)(/|$)|(^|/)test_[^/]*$|_test\.[a-z]+$|"
                  r"\.(test|spec)\.[jt]sx?$|tests?\.java$"),
        ("database migrations", r"(^|/)(migrations?|alembic|versions)(/|$)"),
        ("data models", r"(^|/)(models?|entities|schemas?|orm)(/|\.|$)"),
        ("web API / routes",
         r"(^|/)(api|routes?|routers?|controllers?|handlers?|endpoints?|views)(/|\.|$)"),
        ("services / business logic", r"(^|/)(services?|usecases?|domain|core)(/|\.|$)"),
        ("configuration", r"(^|/)(config|settings|conf)(/|\.|$)"),
        ("user interface", r"(^|/)(components?|pages?|app|ui|frontend|web|templates?)(/|$)"),
        ("scripts and tooling", r"(^|/)(scripts?|tools?|bin|cmd)(/|$)"),
        ("shared utilities", r"(^|/)(utils?|helpers?|lib|common|shared)(/|\.|$)"),
    )
)  # fmt: skip
ENTRY_FILE = re.compile(
    r"^(main|app|__main__|manage|wsgi|asgi|server|index|program|application)\.[a-z]+$", re.I
)


def role_for(path: str, is_test: bool = False) -> str | None:
    low = path.lower()
    if is_test:
        return "tests"
    for label, pattern in ROLE_RULES:
        if pattern.search(low):
            return label
    if ENTRY_FILE.match(PurePosixPath(path).name):
        return "entry point"
    return None


def _list(names: list[str], total: int) -> str:
    shown = ", ".join(names[:NEIGHBOUR_LIMIT])
    return shown + (f" and {total - NEIGHBOUR_LIMIT} more" if total > NEIGHBOUR_LIMIT else "")


def explain(node: dict, defines: dict[str, int]) -> str:
    """One short deterministic paragraph for a node."""
    parts: list[str] = []
    kind = node["kind"]
    if node.get("external"):
        parts.append(f"External package '{node['name']}', not part of this repository.")
        if node.get("data_layer"):
            parts.append("It looks like a database or storage library.")
    else:
        if node.get("doc"):
            parts.append(node["doc"].rstrip(".") + ".")
        if node.get("route"):
            parts.append(f"Handles the web route {node['route']}.")
        if node.get("role"):
            parts.append(f"By its name and location it is part of: {node['role']}.")
        if kind in {"file", "folder"} and defines:
            plural = {
                "class": "classes",
                "function": "functions",
                "method": "methods",
                "file": "files",
            }
            bits = [
                f"{n} {label if n == 1 else plural.get(label, label + 's')}"
                for label, n in defines.items()
                if n
            ]
            if bits:
                parts.append(
                    ("Contains " if kind == "folder" else "Defines ") + ", ".join(bits) + "."
                )
        if node.get("bases"):
            parts.append("Extends " + ", ".join(node["bases"][:4]) + ".")
    if node.get("uses"):
        parts.append("Uses: " + _list(node["uses"], node["uses_count"]) + ".")
    if node.get("used_by"):
        parts.append("Used by: " + _list(node["used_by"], node["used_by_count"]) + ".")
    if not parts:
        parts.append("No description is stated in the repository.")
    return " ".join(parts)
