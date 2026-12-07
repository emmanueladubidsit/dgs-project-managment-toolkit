# ruff: noqa: E501  (template wording and rule text are one sentence per line)
"""Where the folder to review comes from, and the review of it (ADR 0020, slice 1).

Three sources, all ending in a real folder path that passes the analyzer's own rules
(`repo_analyzer.local.validate_folder`: resolved real path, symlinks never followed, system and
sensitive areas refused):
  project  - the codebase folder connected to a project
  folder   - a registered document folder
  analysis - a finished local repository analysis (its stored review and facts are reused)

Reading only. A fresh review uses the existing rule-based review (nothing executed, no network,
no AI) and stores nothing; the result is kept in memory for a few minutes so that the preview that
follows the recommendations does not repeat it."""

import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import AppError, conflict, not_found
from app.models import DocumentRoot, ProjectConnection
from app.models.repo_analysis import RepoAnalysis
from app.services.repo_analyzer import facts as facts_mod
from app.services.repo_analyzer import local, review
from app.services.repo_analyzer.code_graph import build_bundle
from app.services.repo_analyzer.url import RepoAnalyzerError

SOURCE_KINDS = ("project", "folder", "analysis")
CACHE_SECONDS = 600
CACHE_MAX = 4
NO_AI = {"ai_allowed": False, "ai_mode": "off", "ai_host": None, "source_kind": "local"}


@dataclass
class Snapshot:
    kind: str
    source_id: str
    label: str
    root: Path
    facts: dict
    review: dict
    files: list[str]  # relative paths from the same read-only walk as the review
    reused: bool = False  # True when a stored analysis review was used
    graph_ready: bool = True
    loaded_at: float = field(default_factory=time.monotonic)


_cache: dict[str, Snapshot] = {}
_lock = threading.Lock()


def _folder(path: str) -> Path:
    try:
        return local.validate_folder(path)
    except RepoAnalyzerError as e:
        raise AppError(
            422, "validation_error", str(e), [{"field": "source", "message": str(e)}]
        ) from e


def resolve(db: Session, kind: str, source_id: uuid.UUID) -> tuple[Path, str, RepoAnalysis | None]:
    """(real folder, display label, analysis row or None). The label is a name, never a path."""
    if kind == "project":
        conn = db.query(ProjectConnection).filter_by(project_id=source_id).first()
        if conn is None:
            raise not_found("Connected project folder")
        root = _folder(conn.path)
        return root, conn.project.name if conn.project else local.folder_label(root), None
    if kind == "folder":
        reg = db.get(DocumentRoot, source_id)
        if reg is None:
            raise not_found("Folder")
        return _folder(reg.path), reg.name, None
    if kind == "analysis":
        row = db.get(RepoAnalysis, source_id)
        if row is None:
            raise not_found("Repository analysis")
        if row.source_kind != "local" or not row.local_path:
            raise AppError(
                422, "validation_error", "Choose an analysis of a local folder.",
                [{"field": "source", "message": "Choose an analysis of a local folder."}],
            )  # fmt: skip
        if row.status != "done" or row.review_status != "ready":
            raise conflict("The review of that analysis is not ready.", "review_not_ready")
        return (
            _folder(row.local_path),
            row.source_label or local.folder_label(Path(row.local_path)),
            row,
        )
    raise AppError(422, "validation_error", "Unknown source kind.")


def _fresh(db: Session, root: Path) -> tuple[dict, dict, bool]:
    s = get_settings()
    if not s.repo_analyzer_enabled:
        raise AppError(
            403,
            "repo_analyzer_disabled",
            "The repository analyzer is turned off (REPO_ANALYZER_ENABLED).",
        )
    max_bytes = s.repo_analyzer_max_mb * 1024 * 1024
    found, _ = facts_mod.analyse(root, db, max_files=s.repo_analyzer_max_files, max_bytes=max_bytes)
    nodes: list[dict] = []
    edges: list[dict] = []
    truncated = None
    ready = True
    try:
        built, _quests, _quiz = build_bundle(
            root, db, max_files=s.repo_analyzer_max_files, max_bytes=max_bytes
        )
        nodes, edges, truncated = built.nodes, built.edges, built.truncated
    except Exception:  # noqa: BLE001 — the review still runs without the code map
        ready = False
    result = review.run_review(
        root, found, nodes, edges, graph_ready=ready, graph_truncated=truncated,
        source_kind="local", max_files=s.repo_analyzer_max_files, max_bytes=max_bytes, method=NO_AI,
    )  # fmt: skip
    return found, result, ready


def load(db: Session, kind: str, source_id: uuid.UUID, *, refresh: bool) -> Snapshot:
    """The review snapshot of a source. `refresh=True` always reads the folder again; otherwise a
    snapshot younger than CACHE_SECONDS is reused."""
    root, label, analysis = resolve(db, kind, source_id)
    key = f"{kind}:{source_id}:{root}"
    with _lock:
        hit = _cache.get(key)
        if hit and not refresh and time.monotonic() - hit.loaded_at < CACHE_SECONDS:
            return hit
    s = get_settings()
    max_bytes = s.repo_analyzer_max_mb * 1024 * 1024
    walked = facts_mod.walk(root, s.repo_analyzer_max_files, max_bytes)
    files = [rel for rel, _size in walked["files"]]
    if analysis is not None:
        snap = Snapshot(
            kind, str(source_id), label, root, analysis.facts or {}, analysis.review or {}, files,
            reused=True,
        )  # fmt: skip
    else:
        found, result, ready = _fresh(db, root)
        snap = Snapshot(kind, str(source_id), label, root, found, result, files, graph_ready=ready)
    with _lock:
        _cache[key] = snap
        while len(_cache) > CACHE_MAX:
            oldest = min(_cache, key=lambda k: _cache[k].loaded_at)
            del _cache[oldest]
    return snap
