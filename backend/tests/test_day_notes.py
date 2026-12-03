"""Per-day headlines from a project's own daily reports feed the weekly report."""

from datetime import date, timedelta

from app.services import day_notes

REPORT = """# Daily report

## 1. Starting position
- Not this section.

## 2. Work completed today
- **Questionnaire correctness (ADR-0012).** Long explanation that should not appear.
  - nested detail
- Deployment gate green. The rest of this sentence is dropped.
- A third item that must not appear.

## 3. Verification
- Also not this.
"""


def test_headlines_take_bold_lead_or_first_sentence_max_two():
    assert day_notes.headlines(REPORT) == [
        "Questionnaire correctness (ADR-0012)",
        "Deployment gate green",
    ]
    assert day_notes.headlines("# x\n\n## Notes\n- nothing here\n") == []


def test_weekly_report_shows_one_or_two_lines_per_day(client, project, tmp_path):
    from app.db import SessionLocal
    from app.models import ProjectConnection

    monday = date.today() - timedelta(days=date.today().weekday())
    folder = tmp_path / day_notes.REPORT_DIR
    folder.mkdir(parents=True)
    (folder / f"{monday}.md").write_text(REPORT)
    (folder / f"{monday + timedelta(days=1)}.md").write_text(
        "## Work completed\n- **Built the login form.**\n"
    )
    with SessionLocal() as db:
        conn = ProjectConnection(
            project_id=__import__("uuid").UUID(project["id"]), path=str(tmp_path)
        )
        db.add(conn)
        db.flush()
        assert day_notes.sync_day_notes(db, conn) == 2
        db.commit()
        # Idempotent, and a shortened report removes the stale line.
        (folder / f"{monday}.md").write_text("## Work completed\n- **Only one now.**\n")
        day_notes.sync_day_notes(db, conn)
        db.commit()
    md = client.post("/api/reports/generate", json={"kind": "weekly", "date": str(monday)}).json()[
        "content"
    ]
    assert "Only one now" in md and "Questionnaire correctness" not in md
    assert "Built the login form" in md
    assert "Third item" not in md


PSAI_TRACKER = """# Project: Progress and Plan

## B. Phase tracker

| Phase | Status | Evidence |
|---|---|---|
| 1 Discovery | **Completed** | `docs/discovery` |
| 2 Testing | **In progress** | partial |
| 3 Deployment | **Not started** | deferred |

## C. Daily activity (2026-11-26)

| Stage | Work completed | Evidence | Outstanding afterwards |
|---|---|---|---|
| Docker | Dockerfile, compose and nginx config; verified | `Dockerfile` | Pages |
| Book view | Built the book and 15 tests | `book/` | Manual QA |
"""


def test_tracker_reads_phase_table_and_dated_daily_table():
    from app.services import tracker

    tr = tracker.parse_tracker(PSAI_TRACKER, date(2026, 11, 27))
    phases = {i.title: i.status for i in tr.items if i.kind == "status"}
    assert phases == {"Discovery": "completed", "Testing": "in_progress", "Deployment": "todo"}
    assert [m.status for m in tr.milestones] == ["in_progress"]
    done = {i.title: i.item_date for i in tr.items if i.kind == "done"}
    assert done == {"Docker": date(2026, 11, 26), "Book view": date(2026, 11, 26)}
    assert not tr.warnings


def test_changelog_headings_become_day_lines(tmp_path):
    (tmp_path / "PROJECT_CHANGELOG.md").write_text(
        "# Changelog\n\n## 2026-11-27 (evening): Book view and notebooks\n\ntext\n\n"
        "## 2026-11-27: Discovery proposal\n\n## 2026-11-26 (late): Docker\n"
    )
    lines = day_notes._day_lines(tmp_path)
    assert lines["2026-11-27"] == ["Book view and notebooks", "Discovery proposal"]
    assert lines["2026-11-26"] == ["Docker"]
