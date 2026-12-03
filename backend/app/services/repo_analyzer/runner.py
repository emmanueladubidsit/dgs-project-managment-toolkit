"""Creating and running an analysis. GitHub: queued -> cloning -> analysing -> mapping ->
reviewing -> drafting -> done|failed. Local folder (ADR 0015): the same without 'cloning'; the
folder is read in place. One analysis runs at a time. Any failure ends as 'failed' with a safe
message; a review failure only marks the review 'unavailable'."""

import logging
import threading
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.errors import AppError, conflict
from app.models.repo_analysis import RUNNING_STATUSES, RepoAnalysis
from app.services.ai.provider import AIError
from app.services.repo_analyzer import codemap, draft, hints, local, review
from app.services.repo_analyzer import facts as facts_mod
from app.services.repo_analyzer.ai_gate import AI_NOT_ALLOWED, ai_notice
from app.services.repo_analyzer.fetch import Cloner, read_commit_sha, temp_checkout
from app.services.repo_analyzer.review import commentary
from app.services.repo_analyzer.url import RepoAnalyzerError, parse_github_url

log = logging.getLogger("app.repo_analyzer")
UNEXPECTED = "The analysis failed unexpectedly. See the server log for details."
_create_lock = threading.Lock()


def _now() -> datetime:
    return datetime.now().astimezone()


def stale_after() -> timedelta:
    return timedelta(minutes=get_settings().repo_analyzer_stale_minutes)


def fail_stale(db: Session, older_than: timedelta | None = None) -> int:
    """Mark rows left running by a crashed process as failed. Staleness is the time since the
    last status change (`heartbeat_at`), or since creation for a row that never changed."""
    cutoff = _now() - (stale_after() if older_than is None else older_than)
    activity = func.coalesce(RepoAnalysis.heartbeat_at, RepoAnalysis.created_at)
    res = db.execute(
        update(RepoAnalysis)
        .where(RepoAnalysis.status.in_(RUNNING_STATUSES), activity < cutoff)
        .values(
            status="failed",
            error="The analysis was interrupted (the server stopped or it took too long).",
            finished_at=_now(),
        )
    )
    db.commit()
    return res.rowcount or 0


def create_analysis(db: Session, url: str) -> RepoAnalysis:
    if not get_settings().repo_analyzer_enabled:
        raise AppError(
            403,
            "repo_analyzer_disabled",
            "The repository analyzer is turned off (REPO_ANALYZER_ENABLED).",
        )
    try:
        ref = parse_github_url(url)
    except RepoAnalyzerError as e:
        raise AppError(
            422, "validation_error", str(e), [{"field": "url", "message": str(e)}]
        ) from e
    with _create_lock:
        fail_stale(db)
        busy = db.scalar(
            select(RepoAnalysis.id).where(RepoAnalysis.status.in_(RUNNING_STATUSES)).limit(1)
        )
        if busy:
            raise conflict(
                "Another repository analysis is still running. Wait for it to finish.",
                "analysis_running",
            )
        row = RepoAnalysis(url=ref.canonical_url, owner=ref.owner, repo=ref.repo, status="queued")
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def create_local_analysis(db: Session, path: str, allow_ai: bool) -> RepoAnalysis:
    """Validate the folder exactly like a registered document folder (ADR 0005) and queue a
    run. Nothing is copied; the full path is kept for the detail view only."""
    if not get_settings().repo_analyzer_enabled:
        raise AppError(
            403,
            "repo_analyzer_disabled",
            "The repository analyzer is turned off (REPO_ANALYZER_ENABLED).",
        )
    try:
        root = local.validate_folder(path)
    except RepoAnalyzerError as e:
        raise AppError(
            422, "validation_error", str(e), [{"field": "path", "message": str(e)}]
        ) from e
    label = local.folder_label(root)
    with _create_lock:
        fail_stale(db)
        busy = db.scalar(
            select(RepoAnalysis.id).where(RepoAnalysis.status.in_(RUNNING_STATUSES)).limit(1)
        )
        if busy:
            raise conflict(
                "Another repository analysis is still running. Wait for it to finish.",
                "analysis_running",
            )
        row = RepoAnalysis(
            url=f"local:{label}"[:300], owner="local", repo=label, status="queued",
            source_kind="local", source_label=label, local_path=str(root), ai_consent=allow_ai,
        )  # fmt: skip
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def _set(db: Session, row: RepoAnalysis, **values) -> None:
    """Update the row; every change also records a heartbeat (the stale check reads it)."""
    for k, v in {**values, "heartbeat_at": _now()}.items():
        setattr(row, k, v)
    db.commit()


def _record_failure(db: Session, analysis_id: uuid.UUID, row: RepoAnalysis, message: str) -> None:
    """Final handler: must never raise out of the worker thread, even if the row was deleted."""
    try:
        db.rollback()
        _set(db, row, status="failed", error=message[:500], finished_at=_now())
    except Exception:  # noqa: BLE001 — the row may be gone (deleted, or marked failed elsewhere)
        log.warning("Could not record the failure of analysis %s", analysis_id, exc_info=True)
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            log.warning("Rollback failed for analysis %s", analysis_id)


REVIEW_FAILED = "The review could not be completed for this repository."


def _source_info(row: RepoAnalysis, git: dict | None = None) -> dict:
    """Display-only description of the source (never the full local path)."""
    info: dict = {"kind": row.source_kind, "snapshot_date": _now().date().isoformat()}
    if row.source_kind == "local":
        info["label"] = row.source_label
        info["git"] = git
    return info


def _method(db: Session, row: RepoAnalysis) -> dict:
    notice = ai_notice(db, row.ai_consent if row.source_kind == "local" else True)
    return {
        "ai_allowed": notice["allowed"],
        "ai_mode": notice["mode"],
        "ai_host": notice["host"],
        "source_kind": row.source_kind,
    }


def _review(db: Session, row: RepoAnalysis, root, found: dict, built, s) -> None:
    """Rule-based review of the prepared folder. Never fails the analysis."""
    try:
        result = review.run_review(
            root,
            found,
            built.nodes if built else [],
            built.edges if built else [],
            graph_ready=built is not None,
            graph_truncated=built.truncated if built else None,
            source_kind=row.source_kind,
            max_files=s.repo_analyzer_max_files,
            max_bytes=s.repo_analyzer_max_mb * 1024 * 1024,
            method=_method(db, row),
        )
        _set(db, row, review=result, review_status="ready")
    except Exception:  # noqa: BLE001 — the facts report and code map are kept
        log.exception("Review of analysis %s failed", row.id)
        db.rollback()
        _set(db, row, review={"reason": REVIEW_FAILED}, review_status="unavailable")


def _analyse_folder(
    db: Session, row: RepoAnalysis, root, sha: str | None, source: dict
) -> tuple[dict, dict[str, str]]:
    """Facts, code map and review for a prepared folder (a clone or a local folder)."""
    s = get_settings()
    _set(db, row, status="analysing")
    max_bytes = s.repo_analyzer_max_mb * 1024 * 1024
    found, excerpts = facts_mod.analyse(
        root, db, max_files=s.repo_analyzer_max_files, max_bytes=max_bytes, commit_sha=sha
    )
    found["source"] = source
    _set(
        db,
        row,
        commit_sha=sha,
        facts=found,
        integration_hints=hints.integration_hints(found),
        status="mapping",
    )
    # A code-map failure is stored as 'unavailable'; the facts report is kept.
    built = codemap.build_and_store(
        db, row.id, root, max_files=s.repo_analyzer_max_files, max_bytes=max_bytes
    )
    _set(db, row, status="reviewing")
    _review(db, row, root, found, built, s)
    return found, excerpts


def _run_github(db: Session, row: RepoAnalysis, cloner: Cloner | None):
    _set(db, row, status="cloning")
    ref = parse_github_url(row.url)
    with temp_checkout(ref.clone_url, cloner) as (_tmp, repo_dir):
        return _analyse_folder(db, row, repo_dir, read_commit_sha(repo_dir), _source_info(row))


def _run_local(db: Session, row: RepoAnalysis):
    """Read the folder in place. The path is validated again: it may have changed since the
    run was created."""
    root = local.validate_folder(row.local_path or "")
    git = local.git_info(root)
    return _analyse_folder(db, row, root, (git or {}).get("commit"), _source_info(row, git))


def _set_commentary(db: Session, row: RepoAnalysis, value: dict) -> None:
    if row.review_status == "ready":
        _set(db, row, review={**row.review, "commentary": value})


def _draft(db: Session, row: RepoAnalysis, found: dict, excerpts: dict[str, str]) -> None:
    _set(db, row, status="drafting")
    pack = None
    if row.source_kind == "local" and not row.ai_consent:
        # Opt-in per run: no AI call of any kind, every AI slot says why.
        sections = draft.unavailable(AI_NOT_ALLOWED)
        codemap.mark_ai_not_allowed(db, row.id, AI_NOT_ALLOWED)
        _set_commentary(db, row, commentary.unavailable(AI_NOT_ALLOWED))
    else:
        private = row.source_kind == "local"
        sections, pack = draft.draft_sections(db, found, {} if private else excerpts, private)
        codemap.add_ai_explanations(db, row.id)
        if private and row.review_status == "ready":
            _set_commentary(db, row, commentary.draft(db, row.review))
    _set(db, row, sections=sections, prompt_pack=pack, status="done", finished_at=_now())


def run_analysis(
    analysis_id: uuid.UUID,
    cloner: Cloner | None = None,
    session_factory: Callable[[], Session] = SessionLocal,
) -> None:
    """Runs to completion; never raises. Intended for a background thread."""
    try:
        _run(analysis_id, cloner, session_factory)
    except Exception:  # noqa: BLE001 — the worker thread must never raise
        log.exception("Repository analysis %s ended with an unhandled error", analysis_id)


def _run(
    analysis_id: uuid.UUID, cloner: Cloner | None, session_factory: Callable[[], Session]
) -> None:
    with session_factory() as db:
        row = db.get(RepoAnalysis, analysis_id)
        if row is None:
            return
        try:
            if row.source_kind == "local":
                found, excerpts = _run_local(db, row)
            else:
                found, excerpts = _run_github(db, row, cloner)
            _draft(db, row, found, excerpts)
        except RepoAnalyzerError as e:
            _record_failure(db, analysis_id, row, str(e))
        except Exception:  # noqa: BLE001 — must end as failed, never leave a running row
            log.exception("Repository analysis %s failed", analysis_id)
            _record_failure(db, analysis_id, row, UNEXPECTED)


def start_in_background(analysis_id: uuid.UUID) -> None:
    threading.Thread(
        target=run_analysis, args=(analysis_id,), name=f"repo-analysis-{analysis_id}", daemon=True
    ).start()


def paste_answer(db: Session, row: RepoAnalysis, answer: str) -> RepoAnalysis:
    if row.status != "done" or not row.prompt_pack:
        raise conflict("This analysis is not waiting for a pasted answer.", "no_prompt_pending")
    try:
        sections = draft.apply_pasted_answer(db, row, answer)
    except AIError as e:
        raise AppError(422, "ai_format", str(e)) from e
    _set(db, row, sections=sections, prompt_pack=None)
    return row
