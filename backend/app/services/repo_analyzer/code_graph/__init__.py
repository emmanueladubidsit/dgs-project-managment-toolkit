"""Repository code map (ADR 0014): tree-sitter parse -> graph -> deterministic explanations,
quests and quiz -> optional AI explanations. See each module for its single responsibility:
languages/parse (grammars, bounded parsing), extract_* (per language), resolve (imports),
graph (assembly and bounds), describe, quests, quiz, progress (server-side XP), explain (AI)."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from app.services import privacy
from app.services.repo_analyzer.code_graph.graph import GraphResult, Limits, build_graph
from app.services.repo_analyzer.code_graph.quests import generate_quests
from app.services.repo_analyzer.code_graph.quiz import generate_quiz

__all__ = ["GraphResult", "Limits", "build_graph", "build_bundle", "make_cleaner"]


def make_cleaner(db: Session) -> Callable[[str | None, int | None], str | None]:
    """privacy.clean with the name rules loaded once (clean() reads them on every call)."""
    rules = privacy.name_rules(db)

    def clean(text: str | None, limit: int | None = None) -> str | None:
        if text is None:
            return None
        out = privacy.mask_names(privacy.redact_secrets(text), rules)
        if limit and len(out) > limit:
            out = out[: limit - 1] + "…"
        return out

    return clean


def build_bundle(root, db: Session, *, max_files: int, max_bytes: int, limits: Limits = Limits()):
    """Graph plus quests and quiz for a prepared folder. Raises on unexpected failure; the
    caller records the map as unavailable."""
    result = build_graph(
        root, make_cleaner(db), max_files=max_files, max_bytes=max_bytes, limits=limits
    )
    quests = generate_quests(result.nodes, result.edges)
    quiz = generate_quiz(result.nodes, result.edges)
    result.stats.update(quests=len(quests), quiz_questions=len(quiz))
    return result, quests, quiz
