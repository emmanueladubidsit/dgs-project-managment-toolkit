"""Per-day headlines read from a project's own daily reports.

A connected folder may keep `docs/project-management/daily-reports/YYYY-MM-DD.md` (one file per
working day). Each file's "Work completed" section is reduced to at most two short headlines, so a
week reads as one or two lines per day. Read only; the folder is never modified. Nothing is
invented: a day without a report or without a recognisable section gets no headline here, and the
reports fall back to commits and edited files for that day."""

import re
from datetime import date, datetime, time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CodeEvent, ProjectConnection
from app.services import privacy

REPORT_DIR = "docs/project-management/daily-reports"
WORKLOG_DIR = ".claude/history/worklog"
CHANGELOGS = ("PROJECT_CHANGELOG.md", "CHANGELOG.md", "docs/CHANGELOG.md")
CHANGELOG_RE = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\b[^:\n]*?(?::\s*(.+?))?\s*$")
FILE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.md$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
SECTION_RE = re.compile(
    r"(work completed|work done|completed today|done today|achieved|delivered)", re.IGNORECASE
)
BULLET_RE = re.compile(r"^(?:[-*]|\d+[.)])\s+(.*\S)\s*$")
BOLD_LEAD_RE = re.compile(r"^\*\*(.+?)\*\*")
MAX_PER_DAY = 2
MAX_LEN = 110
MAX_FILES = 31
KIND = "day_summary"


def _plain(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)  # links keep their text
    return " ".join(re.sub(r"[`*_]", "", text).split())


def _headline(bullet: str) -> str:
    """The bold lead-in if there is one, otherwise the first sentence, kept short."""
    lead = BOLD_LEAD_RE.match(bullet)
    text = _plain(lead.group(1) if lead else re.split(r"(?<=[.!?])\s", bullet, maxsplit=1)[0])
    text = text.rstrip(".:;, ")
    return text if len(text) <= MAX_LEN else text[: MAX_LEN - 1].rstrip() + "…"


def headlines(markdown: str) -> list[str]:
    """Up to two headlines from the first "Work completed"-style section."""
    out: list[str] = []
    in_section = False
    for line in markdown.splitlines():
        h = HEADING_RE.match(line)
        if h:
            if in_section:
                break
            in_section = bool(SECTION_RE.search(h.group(2)))
            continue
        if in_section:
            b = BULLET_RE.match(line)  # top-level bullets only: nested ones are indented
            if b and (headline := _headline(b.group(1))):
                out.append(headline)
                if len(out) == MAX_PER_DAY:
                    break
    return out


def _worklog_titles(folder: Path) -> dict[str, list[str]]:
    """Fallback for days without a daily report: the title of each dated worklog file."""
    out: dict[str, list[str]] = {}
    if not folder.is_dir():
        return out
    for path in sorted(folder.glob("????-??-??-*.md"), reverse=True)[:MAX_FILES]:
        try:
            first = next(
                (
                    m.group(2)
                    for ln in path.read_text(encoding="utf-8").splitlines()[:15]
                    if (m := HEADING_RE.match(ln)) and len(m.group(1)) == 1
                ),
                None,
            )
        except OSError:
            continue
        title = _plain(first or path.stem[11:].replace("-", " ").capitalize())
        title = re.sub(r"^(work ?log|worklog)\s*[:\-–—]\s*", "", title, flags=re.IGNORECASE)
        title = re.sub(r"^\d{4}-\d{2}-\d{2}\s*[:\-–—]?\s*", "", title).rstrip(".:;, ")
        if title:
            out.setdefault(path.name[:10], []).append(_headline(title))
    return out


def _changelog_titles(root: Path) -> dict[str, list[str]]:
    """Dated headings such as `## 2026-11-27 (evening): Book view and notebooks`, newest first."""
    out: dict[str, list[str]] = {}
    for name in CHANGELOGS:
        path = root / name
        if not path.is_file():
            continue
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            m = CHANGELOG_RE.match(line)
            if m and m.group(2) and (title := _headline(m.group(2))):
                out.setdefault(m.group(1), []).append(title)
        break
    return out


def _day_lines(root: Path) -> dict[str, list[str]]:
    days: dict[str, list[str]] = {}
    folder = root / REPORT_DIR
    if folder.is_dir():
        found = sorted((p for p in folder.iterdir() if FILE_RE.match(p.name)), reverse=True)
        for path in found[:MAX_FILES]:
            try:
                days[path.stem] = headlines(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
    for source in (_changelog_titles(root), _worklog_titles(root / WORKLOG_DIR)):
        for day, titles in source.items():
            if not days.get(day):  # the day's own report wins, then the changelog
                days[day] = titles[:MAX_PER_DAY]
    return days


def sync_day_notes(db: Session, conn: ProjectConnection) -> int:
    """Create, update or remove one event per headline. Returns the number of days with notes."""
    tz = datetime.now().astimezone().tzinfo
    days = 0
    for stem, raw in _day_lines(Path(conn.path)).items():
        try:
            day = date.fromisoformat(stem)
        except ValueError:
            continue
        lines = [privacy.clean(db, ln, 300) or ln for ln in raw]
        wanted = {f"{stem}#{i}": ln for i, ln in enumerate(lines)}
        stmt = select(CodeEvent).where(
            CodeEvent.connection_id == conn.id,
            CodeEvent.kind == KIND,
            CodeEvent.ref.like(f"{stem}#%"),
        )
        for ev in db.scalars(stmt):
            if ev.ref in wanted:
                ev.title = wanted.pop(ev.ref)
            else:
                db.delete(ev)  # the report no longer has this line
        when = datetime.combine(day, time(12, 0), tzinfo=tz)
        for ref, title in wanted.items():
            db.add(
                CodeEvent(
                    connection_id=conn.id,
                    project_id=conn.project_id,
                    kind=KIND,
                    ref=ref,
                    title=title,
                    detail={"source": "project daily report or worklog"},
                    occurred_at=when,
                )
            )
        days += 1 if lines else 0
    return days
