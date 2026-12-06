"""Review documents (ADR 0015): Word, PowerPoint, Markdown and PDF built from a stored review.
They contain no source code and no secret values, and AI-drafted text is labelled."""

# ruff: noqa: F811  (fixtures imported from test_repo_analyzer are used as arguments)

import io
import json
import re
from datetime import datetime

import pytest
from docx import Document
from pptx import Presentation

from app.db import SessionLocal
from app.models.repo_analysis import RepoAnalysis
from app.services import exports, privacy
from app.services.repo_analyzer import review_docs
from app.services.repo_analyzer.review import thresholds as T
from tests import review_fixtures as rf
from tests.test_local_source import connect_ai, run_local
from tests.test_repo_analyzer import (  # noqa: F401
    _run,
    local_cloner,
    source_repo,
    workdir,
)  # fmt: skip

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
SECTIONS = {
    "problem_statement": "A demo service for widgets.",
    "architecture_high_level": "A web API over a database.",
    "architecture_technical": "FastAPI with PostgreSQL.",
    "adoption_integration": "Could run beside the workspace.",
}
AI_REPLY = json.dumps({**SECTIONS, "commentary": "Look at the security items first."})


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def analysed(db):
    root = rf.build()
    yield run_local(db, root), root
    rf.remove(root)


def docx_text(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for t in doc.tables:
        parts += [c.text for row in t.rows for c in row.cells]
    for s in doc.sections:
        parts += [p.text for p in s.footer.paragraphs]
    return "\n".join(parts)


def pptx_slides(data: bytes) -> list[dict]:
    out = []
    for slide in Presentation(io.BytesIO(data)).slides:
        entry = {"title": slide.shapes.title.text if slide.shapes.title else "", "texts": [],
                 "paragraphs": 0, "table_rows": 0}  # fmt: skip
        for shape in slide.shapes:
            if shape.has_table:
                entry["table_rows"] = len(shape.table.rows)
                entry["texts"] += [c.text for r in shape.table.rows for c in r.cells]
            elif shape.has_text_frame and shape != slide.shapes.title:
                paras = [p.text for p in shape.text_frame.paragraphs if p.text]
                entry["paragraphs"] += len(paras)
                entry["texts"] += paras
        out.append(entry)
    return out


def export(client, row, fmt):
    return client.get(f"/api/repo-analyses/{row.id}/review/export", params={"format": fmt})


def assert_clean(text: str) -> None:
    for marker in rf.ALL_MARKERS:
        assert marker not in text, marker
    assert "FAKEFAKE" not in text
    for line in ("def big(", "eval(cmd)", "subprocess.run(cmd", "os.system(cmd)", "db.execute(",
                 "example.invalid", "class God:", "return total"):  # fmt: skip
        assert line not in text, line


# ------------------------------------------------------------------ Word
def test_docx_opens_and_has_every_required_section(client, analysed):
    row, _ = analysed
    r = export(client, row, "docx")
    assert r.status_code == 200 and r.headers["content-type"] == DOCX
    doc = Document(io.BytesIO(r.content))
    headings = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading")]
    for expected in (
        "1. Cover and scope", "2. Executive summary", "3. Method and limitations",
        "4. Repository breakdown", "5. Architecture", "6. Code map highlights",
        "7. Findings by severity", "8. Recommendations — prioritised roadmap",
        "9. Adoption and integration proposals", "Appendix",
    ):  # fmt: skip
        assert expected in headings, expected
    for sub in ("Top risks", "What was checked", "What was not checked", "Limitations",
                "Structure", "Dependency inventory", "High level", "Technical",
                "Essential for release (", "Important for release (", "Desirable (",
                "Post-release improvement (", "B. Thresholds used by the rules",
                "C. Rating definitions"):  # fmt: skip
        assert any(h.startswith(sub) for h in headings), sub


def test_docx_cover_scope_and_confidential_marking_for_local(client, analysed):
    row, root = analysed
    text = docx_text(export(client, row, "docx").content)
    assert "Confidential — describes a private repository" in text
    assert "Local folder, read in place" in text
    assert f"Commit {row.commit_sha[:12]}" in text
    assert "no uncommitted changes" in text
    assert row.created_at.strftime("%d %B %Y") in text
    assert root.name in text  # the display name is fine; the full path is not
    assert str(root.parent) not in text and str(root) not in text


def test_docx_method_and_limitations(client, analysed):
    row, _ = analysed
    text = docx_text(export(client, row, "docx").content)
    assert "Vulnerability lookup not performed" in text
    assert "Nothing was executed" in text
    assert "AI was not used" in text
    assert "approximate" in text.lower() and "not execution coverage" in text
    assert "No overall score or grade" in text or "no overall score" in text.lower()


def test_docx_findings_tables_carry_file_line_evidence(client, analysed):
    row, _ = analysed
    doc = Document(io.BytesIO(export(client, row, "docx").content))
    findings_tables = [t for t in doc.tables if t.rows[0].cells[0].text == "ID"]
    assert findings_tables, "one findings table per severity is expected"
    cells = [c.text for t in findings_tables for r in t.rows for c in r.cells]
    assert "app/risky.py:14" in " ".join(cells)  # the eval finding's evidence row
    assert "app/risky.py:6" in " ".join(cells)  # the secret location, no value
    header = [c.text for c in findings_tables[0].rows[0].cells]
    assert header == ["ID", "Category", "Finding", "Evidence (file:line)", "Confidence"]
    # a real table: header row repeats and is shaded
    assert "w:tblHeader" in findings_tables[0].rows[0]._tr.xml
    assert 'w:fill="2B4FBF"' in findings_tables[0].rows[0].cells[0]._tc.xml


def test_documents_contain_no_source_and_no_secret_values(client, db, analysed):
    row, _ = analysed
    for fmt in ("docx", "md", "pdf", "pptx"):
        data = export(client, row, fmt).content
        if fmt == "docx":
            assert_clean(docx_text(data))
        elif fmt == "pptx":
            assert_clean("\n".join(t for s in pptx_slides(data) for t in s["texts"]))
        else:
            assert_clean(data.decode("latin-1"))
    assert_clean(json.dumps(row.review))


def test_roadmap_groups_and_is_labelled_a_proposal(client, analysed):
    row, _ = analysed
    text = docx_text(export(client, row, "docx").content)
    assert "A proposal for the human reviewer" in text
    md = export(client, row, "md").text
    essential = md.split("### Essential for release", 1)[1].split("### Important", 1)[0]
    assert "security.secret_pattern" not in essential  # ids are shown, not rule names
    assert "F-" in essential
    assert "Post-release improvement" in md


def test_ai_text_is_labelled_and_commentary_is_not_a_finding(client, db, monkeypatch):
    connect_ai(client, monkeypatch, reply=AI_REPLY)
    root = rf.build()
    try:
        row = run_local(db, root, allow_ai=True)
    finally:
        rf.remove(root)
    assert row.sections["architecture_high_level"]["source"] == "ai_draft"
    text = docx_text(export(client, row, "docx").content)
    assert text.count("AI draft") >= 4  # purpose, architecture x2, adoption, commentary
    assert "A web API over a database." in text and "FastAPI with PostgreSQL." in text
    assert "Reviewer's commentary" in text and "Look at the security items first." in text
    assert "Not a finding" in text
    assert "AI was used via a runtime on this computer" in text
    slides = pptx_slides(export(client, row, "pptx").content)
    assert any("AI draft" in t for s in slides for t in s["texts"])
    assert "AI was not used" not in text


def test_remote_ai_host_is_named_in_the_method_section(client, db, monkeypatch):
    connect_ai(client, monkeypatch, base_url="https://api.example-llm.invalid/v1", reply=AI_REPLY)
    root = rf.build()
    try:
        row = run_local(db, root, allow_ai=True)
    finally:
        rf.remove(root)
    text = docx_text(export(client, row, "docx").content)
    assert "the remote service at api.example-llm.invalid" in text


def test_rule_based_architecture_text_is_used_when_ai_is_off(client, analysed):
    row, _ = analysed
    text = docx_text(export(client, row, "docx").content)
    assert "AI draft" not in text.replace("AI-drafted text", "")
    assert "The repository holds" in text and "Languages by size" in text


# ------------------------------------------------------------------ PowerPoint
def test_pptx_has_the_agreed_slides(client, analysed):
    row, _ = analysed
    r = export(client, row, "pptx")
    assert r.status_code == 200 and r.headers["content-type"] == PPTX
    slides = pptx_slides(r.content)
    titles = [s["title"] for s in slides]
    assert titles[0].endswith("repository review")
    for expected in ("Scope and method", "Executive summary", "Structure", "Stack",
                     "Architecture", "Quality", "Security hygiene",
                     "Operations and delivery readiness", "AI-agent setup", "Top findings",
                     "Roadmap (proposal for the reviewer)", "Limitations",
                     "Confidential"):  # fmt: skip
        assert any(t.startswith(expected) for t in titles), expected
    text = "\n".join(t for s in slides for t in s["texts"])
    assert "Confidential — describes a private repository" in text
    assert (
        "vulnerability lookup performed" in text.lower()
        or "Vulnerability lookup not performed" in text
    )


def test_pptx_bullets_and_table_rows_are_capped(client, analysed):
    row, _ = analysed
    for s in pptx_slides(export(client, row, "pptx").content)[1:]:
        assert s["paragraphs"] <= review_docs.MAX_SLIDE_BULLETS, s["title"]
        assert s["table_rows"] <= review_docs.TABLE_ROWS_PER_SLIDE + 1, s["title"]
        for t in s["texts"]:
            assert len(t) <= review_docs.BULLET_CHARS + 1 or s["table_rows"], t


def test_long_tables_and_bullet_lists_split_across_slides():
    findings = [
        {"id": f"F-{i:03d}", "rule_id": "quality.todo_markers", "category": "quality",
         "severity": "low", "title": f"Finding number {i}", "explanation": "e",
         "evidence": [{"path": f"a/{i}.py", "line": i}], "occurrences": 1,
         "recommendation": "r", "confidence": "confirmed"}
        for i in range(1, 40)
    ]  # fmt: skip
    review = {
        "summary": {"total": 39, "by_severity": {"critical": 0, "high": 0, "medium": 0, "low": 39},
                    "by_category": {"architecture": 0, "quality": 39, "security": 0,
                                    "operations": 0}},
        "findings": findings, "limitations": [f"Limitation {i}" for i in range(15)],
        "metrics": {}, "thresholds": T.as_dict(), "method": {"ai_mode": "off"},
        "commentary": None,
    }  # fmt: skip
    row = RepoAnalysis(url="local:x", owner="local", repo="x", status="done", source_kind="local",
                       source_label="x", facts={}, sections={}, integration_hints=[], review=review,
                       created_at=datetime.now().astimezone(), ai_consent=False)  # fmt: skip
    doc = review_docs.build(row)
    slides = pptx_slides(review_docs.render("pptx", doc))
    top = [s for s in slides if s["title"].startswith("Top findings")]
    assert len(top) == 2 and all(
        s["table_rows"] <= review_docs.TABLE_ROWS_PER_SLIDE + 1 for s in top
    )
    lim = [s for s in slides if s["title"].startswith("Limitations")]
    assert len(lim) == 3 and "continued" in lim[1]["title"]  # 15 bullets / 6 per slide
    assert all(s["paragraphs"] <= review_docs.MAX_SLIDE_BULLETS for s in slides[1:])
    assert docx_text(review_docs.render("docx", doc))  # the same data renders to Word too


# ------------------------------------------------------------------ Markdown, PDF, endpoint
def test_markdown_and_pdf_exports(client, analysed):
    row, root = analysed
    md = export(client, row, "md")
    assert md.status_code == 200 and md.headers["content-type"].startswith("text/markdown")
    assert md.text.startswith(f"# {root.name} — repository review")
    assert "| ID | Category | Finding | Evidence (file:line) | Confidence |" in md.text
    pdf = export(client, row, "pdf")
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")


def test_filenames_never_contain_the_local_path(client, analysed):
    row, root = analysed
    for fmt in ("docx", "pptx", "md", "pdf"):
        disposition = export(client, row, fmt).headers["content-disposition"]
        name = re.search(r'filename="([^"]+)"', disposition).group(1)
        assert name.endswith(f".{fmt}") and "/" not in name and ".." not in name
        assert str(root.parent.name) not in name and "Users" not in name
        assert re.fullmatch(r"[a-z0-9\-]+\.[a-z]+", name)


def test_export_errors(client, db, analysed):
    import uuid

    row, _ = analysed
    assert client.get(f"/api/repo-analyses/{uuid.uuid4()}/review/export").status_code == 404
    assert export(client, row, "xlsx").status_code == 422
    queued = RepoAnalysis(url="local:q", owner="local", repo="q", status="queued",
                          source_kind="local", source_label="q")  # fmt: skip
    db.add(queued)
    db.commit()
    r = export(client, queued, "docx")
    assert r.status_code == 409 and r.json()["error"]["code"] == "review_not_ready"
    running = db.get(RepoAnalysis, row.id)
    running.status = "drafting"
    db.commit()
    assert export(client, running, "docx").status_code == 409  # wait until it is done


def test_export_default_format_is_word(client, analysed):
    row, _ = analysed
    r = client.get(f"/api/repo-analyses/{row.id}/review/export")
    assert r.headers["content-type"] == DOCX


def test_privacy_filter_is_applied_to_documents(client, db, analysed):
    row, _ = analysed
    privacy.save_name_rules(db, [{"name": "lonely", "replacement": "a colleague"}])
    md = export(client, row, "md").text
    assert "lonely" not in md and "a colleague" in md


def test_github_review_document_has_no_confidential_marking(
    db,
    client,
    source_repo,
    workdir,
):
    row = _run(db, cloner=local_cloner(source_repo))
    assert row.status == "done", row.error
    text = docx_text(export(client, row, "docx").content)
    assert "Confidential" not in text
    assert "Public GitHub repository" in text
    slides = pptx_slides(export(client, row, "pptx").content)
    assert not any(s["title"] == "Confidential" for s in slides)
    assert_clean_github("\n".join(t for s in slides for t in s["texts"]) + text)


def assert_clean_github(text: str) -> None:
    assert "sk-FAKEFAKEFAKEFAKEFAKE123456" not in text


# ------------------------------------------------------------------ exporter table support
TABLE_MD = (
    "# Doc\n\n## Section\n\nIntro text.\n\n"
    "| Name | Value |\n|---|---|\n| **bold** | `code` |\n| pipe \\| inside | 2 |\n\nAfter.\n"
)


def test_markdown_tables_parse_with_escaped_pipes():
    blocks = exports.parse(TABLE_MD)
    table = next(b for b in blocks if b.kind == "table")
    assert table.rows == [["Name", "Value"], ["**bold**", "`code`"], ["pipe | inside", "2"]]
    assert [b.kind for b in blocks][-1] == "p"  # the paragraph after the table is kept


def test_tables_render_in_docx_pdf_and_pptx():
    doc = Document(io.BytesIO(exports.to_docx("Doc", TABLE_MD)))
    assert len(doc.tables) == 1
    t = doc.tables[0]
    assert [c.text for c in t.rows[0].cells] == ["Name", "Value"]
    assert t.rows[1].cells[0].paragraphs[0].runs[0].bold is True
    assert t.rows[2].cells[0].text == "pipe | inside"
    assert exports.to_pdf("Doc", TABLE_MD).startswith(b"%PDF")
    slides = pptx_slides(exports.to_pptx("Doc", TABLE_MD))
    assert any("pipe | inside" in t_ for s in slides for t_ in s["texts"])


def test_existing_markdown_without_tables_is_unchanged():
    md = "# T\n\n## A\n\n- one\n- two\n\nPlain | text with a pipe in the middle\n"
    kinds = [b.kind for b in exports.parse(md)]
    assert kinds == ["h1", "h2", "bullet", "bullet", "p"]
