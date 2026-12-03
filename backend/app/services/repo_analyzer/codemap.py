"""Storing and serving the code map, quiz answers and explorer progress (ADR 0014)."""

import logging
import uuid
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import AppError, conflict, not_found
from app.models.repo_analysis import RepoAnalysis, RepoCodeGraph, RepoExplorerProgress
from app.services.ai.provider import AIError
from app.services.repo_analyzer import code_graph
from app.services.repo_analyzer.code_graph import explain, progress

log = logging.getLogger("app.repo_analyzer")
UNAVAILABLE_REASON = "The code map could not be built for this repository."


def _now() -> datetime:
    return datetime.now().astimezone()


def build_and_store(
    db: Session, analysis_id: uuid.UUID, root: Path, *, max_files: int, max_bytes: int
) -> code_graph.GraphResult | None:
    """Build the map for a prepared folder and return it (None when it could not be built).
    A failure is stored as 'unavailable' with a safe reason and never fails the analysis."""
    db.execute(RepoCodeGraph.__table__.delete().where(RepoCodeGraph.analysis_id == analysis_id))
    try:
        result, quests, quiz = code_graph.build_bundle(
            root, db, max_files=max_files, max_bytes=max_bytes
        )
        row = RepoCodeGraph(
            analysis_id=analysis_id,
            status="ready",
            graph={"nodes": result.nodes, "edges": result.edges},
            stats=result.stats,
            truncated=result.truncated,
            quests=quests,
            quiz=quiz,
            ai={"status": "pending", "items": {}, "prompt_pack": None},
        )
        built = result
    except Exception:  # noqa: BLE001 — the facts report must survive a graph failure
        log.exception("Code map for analysis %s could not be built", analysis_id)
        built = None
        row = RepoCodeGraph(
            analysis_id=analysis_id, status="unavailable", reason=UNAVAILABLE_REASON,
            graph={"nodes": [], "edges": []}, ai={},
        )  # fmt: skip
    db.add(row)
    db.commit()
    return built


def mark_ai_not_allowed(db: Session, analysis_id: uuid.UUID, reason: str) -> None:
    """Local analysis without AI consent: no AI call is made; every explanation slot says so."""
    row = db.scalar(select(RepoCodeGraph).where(RepoCodeGraph.analysis_id == analysis_id))
    if row is None or row.status != "ready":
        return
    row.ai = explain.not_allowed(row.graph["nodes"], reason)
    db.commit()


def add_ai_explanations(db: Session, analysis_id: uuid.UUID) -> None:
    """Draft AI explanations for a ready map. Never raises."""
    try:
        row = db.scalar(select(RepoCodeGraph).where(RepoCodeGraph.analysis_id == analysis_id))
        if row is None or row.status != "ready":
            return
        row.ai = explain.draft_explanations(db, row.graph["nodes"])
        db.commit()
    except Exception:  # noqa: BLE001 — a bad AI answer must not fail the analysis
        log.exception("AI explanations for analysis %s failed", analysis_id)
        db.rollback()


def _analysis(db: Session, analysis_id: uuid.UUID) -> RepoAnalysis:
    row = db.get(RepoAnalysis, analysis_id)
    if not row:
        raise not_found("Repository analysis")
    return row


def _graph_row(db: Session, analysis_id: uuid.UUID) -> RepoCodeGraph:
    _analysis(db, analysis_id)
    row = db.scalar(select(RepoCodeGraph).where(RepoCodeGraph.analysis_id == analysis_id))
    if row is None:
        raise not_found("Code map")
    return row


def _ready(row: RepoCodeGraph) -> RepoCodeGraph:
    if row.status != "ready":
        raise conflict(row.reason or UNAVAILABLE_REASON, "code_map_unavailable")
    return row


def public_graph(db: Session, analysis_id: uuid.UUID) -> dict:
    row = _graph_row(db, analysis_id)
    return {
        "status": row.status,
        "reason": row.reason,
        "nodes": row.graph.get("nodes", []),
        "edges": row.graph.get("edges", []),
        "stats": row.stats,
        "truncated": row.truncated,
        "quests": row.quests,
        # answers and explanations stay on the server until the question is answered
        "quiz": [
            {k: q[k] for k in ("id", "kind", "prompt", "choices", "node_ids")} for q in row.quiz
        ],
        "ai": row.ai,
    }


def answer_quiz(db: Session, analysis_id: uuid.UUID, qid: str, choice: int) -> dict:
    graph = _ready(_graph_row(db, analysis_id))
    question = next((q for q in graph.quiz if q["id"] == qid), None)
    if question is None:
        raise not_found("Quiz question")
    if not 0 <= choice < len(question["choices"]):
        raise AppError(
            422, "validation_error", "That choice is not one of the answers.",
            [{"field": "choice", "message": "Choose one of the listed answers."}],
        )  # fmt: skip
    prog = _progress_row(db, analysis_id)
    already = qid in prog.quiz_results
    correct = choice == question["answer"]
    if not already:  # only the first answer scores, so XP cannot be farmed by retrying
        prog.quiz_results = {**prog.quiz_results, qid: {"choice": choice, "correct": correct}}
        _recompute(prog, graph)
    db.commit()
    return {
        "correct": correct,
        "explanation": question["explanation"],
        "already_answered": already,
        "scored": prog.quiz_results[qid]["correct"],
    }


def _progress_row(db: Session, analysis_id: uuid.UUID) -> RepoExplorerProgress:
    row = db.scalar(
        select(RepoExplorerProgress).where(RepoExplorerProgress.analysis_id == analysis_id)
    )
    if row is None:
        row = RepoExplorerProgress(
            analysis_id=analysis_id, visited=[], quest_steps={}, quiz_results={}, xp=0, level=1
        )
        db.add(row)
        db.flush()
    return row


def _recompute(prog: RepoExplorerProgress, graph: RepoCodeGraph) -> dict:
    nodes = {n["id"]: n for n in graph.graph["nodes"]}
    visited = {i for i in prog.visited if i in nodes}
    result = progress.compute(nodes, graph.quests, visited, prog.quiz_results)
    prog.quest_steps, prog.xp, prog.level = result["quest_steps"], result["xp"], result["level"]
    prog.updated_at = _now()
    return result


def _progress_view(prog: RepoExplorerProgress, computed: dict) -> dict:
    return {
        "visited": prog.visited,
        "quest_steps": prog.quest_steps,
        "quiz_results": prog.quiz_results,
        "xp": prog.xp,
        "level": prog.level,
        "next_level_xp": computed["next_level_xp"],
        "quests_completed": computed["quests_completed"],
        "breakdown": computed["breakdown"],
    }


def get_progress(db: Session, analysis_id: uuid.UUID) -> dict:
    graph = _ready(_graph_row(db, analysis_id))
    prog = _progress_row(db, analysis_id)
    computed = _recompute(prog, graph)
    db.commit()
    return _progress_view(prog, computed)


def save_progress(db: Session, analysis_id: uuid.UUID, visited: list[str]) -> dict:
    graph = _ready(_graph_row(db, analysis_id))
    known = {n["id"] for n in graph.graph["nodes"]}
    unknown = [v for v in dict.fromkeys(visited) if v not in known]
    if unknown:
        raise AppError(
            422, "validation_error", "Some visited nodes are not part of this code map.",
            [{"field": "visited", "message": f"Unknown node: {u[:120]}"} for u in unknown[:20]],
        )  # fmt: skip
    prog = _progress_row(db, analysis_id)
    prog.visited = list(dict.fromkeys(visited))
    computed = _recompute(prog, graph)
    db.commit()
    return _progress_view(prog, computed)


def paste_explanations(db: Session, analysis_id: uuid.UUID, answer: str) -> dict:
    graph = _ready(_graph_row(db, analysis_id))
    if not (graph.ai or {}).get("prompt_pack"):
        raise conflict("This code map is not waiting for a pasted answer.", "no_prompt_pending")
    try:
        ai = explain.apply_pasted_answer(db, graph.ai, graph.graph["nodes"], answer)
    except AIError as e:
        raise AppError(422, "ai_format", str(e)) from e
    graph.ai = ai
    db.commit()
    return {"ai": ai}
