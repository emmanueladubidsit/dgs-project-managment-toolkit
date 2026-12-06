"""Finding shape and the review context shared by the rule modules. A finding never carries a
secret value, a code body or a comment: only rule, text written by the rules, path and line."""

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from app.services.repo_analyzer import facts as facts_mod
from app.services.repo_analyzer.review import thresholds as T
from app.services.repo_analyzer.review.rules import classify

SEVERITIES = ("critical", "high", "medium", "low")
CATEGORIES = ("architecture", "quality", "security", "operations", "agent_setup")
CONFIDENCES = ("confirmed", "approximate")


def normalise_path(path: str) -> str:
    text = path.replace("\\", "/").strip()
    while text.startswith("./"):
        text = text[2:]
    return text.strip("/").lower()


def finding_key(rule_id: str, paths: list[str]) -> str:
    """Stable key (ADR 0019 A4): rule id plus the first evidence path in sorted order, normalised.
    Line numbers, counts and wording are left out so the key survives edits elsewhere in the
    file. Several findings of one rule on one path are told apart in `review.run_review`."""
    first = min((normalise_path(p) for p in paths), default="")
    return hashlib.sha256(f"{rule_id}\x1f{first}".encode()).hexdigest()[:24]


def finding(
    rule_id: str,
    category: str,
    severity: str,
    title: str,
    explanation: str,
    recommendation: str,
    evidence: list[tuple[str, int | None]] | None = None,
    confidence: str = "confirmed",
    occurrences: int | None = None,
) -> dict:
    rows = [{"path": p, "line": ln} for p, ln in (evidence or [])]
    effect, tier = classify(rule_id)  # raises for a rule missing from the registry
    return {
        "id": "",  # assigned once all findings are sorted
        "rule_id": rule_id,
        "effect": effect,
        "tier": tier,
        "key": finding_key(rule_id, [r["path"] for r in rows]),
        "category": category,
        "severity": severity,
        "title": title,
        "explanation": explanation,
        "evidence": rows[: T.MAX_EVIDENCE],
        "occurrences": occurrences if occurrences is not None else len(rows),
        "recommendation": recommendation,
        "confidence": confidence,
    }


def is_test_path(rel: str) -> bool:
    parts = rel.split("/")
    return bool(facts_mod.TEST_FILE.search(parts[-1])) or any(
        p.lower() in facts_mod.TEST_DIR_NAMES for p in parts[:-1]
    )


@dataclass
class FileScan:
    """What one bounded read of a file found. Locations and kinds only — never text."""

    lines: int = 0
    todo: list[int] = field(default_factory=list)
    secrets: list[tuple[int, str, str, str]] = field(default_factory=list)  # line, type, sev, conf
    risky: dict[str, list[tuple[int, str]]] = field(default_factory=dict)  # rule -> (line, conf)
    logging: bool = False
    health: bool = False


@dataclass
class Context:
    root: Path
    source_kind: str
    facts: dict
    files: list[tuple[str, int]]  # relative path, size (the same walk as the facts)
    nodes: list[dict]
    edges: list[dict]
    graph_ready: bool
    graph_truncated: dict
    scans: dict[str, FileScan] = field(default_factory=dict)
    sensitive: list[tuple[str, str]] = field(default_factory=list)  # (relative path, kind)
    scan_notes: list[str] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)

    # ------------------------------------------------------------------ derived views
    def file_nodes(self) -> dict[str, dict]:
        cache = self.__dict__.get("_files")
        if cache is None:
            cache = {n["path"]: n for n in self.nodes if n["kind"] == "file"}
            self.__dict__["_files"] = cache
        return cache

    def symbols(self) -> list[dict]:
        cache = self.__dict__.get("_symbols")
        if cache is None:
            cache = [n for n in self.nodes if n["kind"] in {"class", "function", "method"}]
            self.__dict__["_symbols"] = cache
        return cache

    def node_path(self, node_id: str) -> str | None:
        return self._paths().get(node_id)

    def _paths(self) -> dict[str, str]:
        cache = self.__dict__.get("_path_cache")
        if cache is None:
            cache = {n["id"]: n["path"] for n in self.nodes if n.get("path")}
            self.__dict__["_path_cache"] = cache
        return cache

    def file_imports(self) -> dict[str, set[str]]:
        """file -> files it imports (resolved, both ends are parsed source files)."""
        cached = self.__dict__.get("_imports")
        if cached is not None:
            return cached
        out: dict[str, set[str]] = {}
        for e in self.edges:
            if e["kind"] != "imports" or not e["target"].startswith("f:"):
                continue
            src, dst = e["source"][2:], e["target"][2:]
            if e["source"].startswith("f:") and src != dst:
                out.setdefault(src, set()).add(dst)
        self.__dict__["_imports"] = out
        return out
