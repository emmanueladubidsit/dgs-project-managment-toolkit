"""Review semantics (ADR 0019 A): rule registry, verdict, waivers, re-review comparison and the
review documents. Uses dgs_workspace_test only; nothing touches the network."""

# ruff: noqa: F811  (fixtures imported from test_repo_analyzer are used as arguments)

import io
import re
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from docx import Document
from sqlalchemy import text

from app.db import SessionLocal, engine
from app.models.repo_analysis import RepoAnalysis, RepoFindingWaiver
from app.services.repo_analyzer import review as review_pkg
from app.services.repo_analyzer import waivers
from app.services.repo_analyzer.review import rules
from app.services.repo_analyzer.review import verdict as V
from app.services.repo_analyzer.review.model import finding, finding_key
from tests import review_fixtures as rf
from tests.test_local_source import run_local
from tests.test_repo_analyzer import (  # noqa: F401
    _run,
    local_cloner,
    source_repo,
    workdir,
)  # fmt: skip

REVIEW_DIR = Path(review_pkg.__file__).parent
RULE_ID = re.compile(
    r"""["']((?:architecture|quality|security|operations|dependencies|agent_setup)\.[a-z_]+)["']"""
)


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def analysed(db):
    root = rf.build()
    yield run_local(db, root), root
    rf.remove(root)


def f(rule_id="quality.todo_markers", path="a.py", **kw):
    base = finding(rule_id, "quality", "low", "t", "e", "r", [(path, 3)], **kw)
    base["id"] = "F-001"
    return V.annotate([base])[0]


# ------------------------------------------------------------------ registry
def source_rule_ids() -> set[str]:
    found: set[str] = set()
    for path in REVIEW_DIR.glob("*.py"):
        if path.name != "rules.py":
            found |= set(RULE_ID.findall(path.read_text()))
    return found


def test_every_rule_id_in_the_source_is_registered_and_none_is_stale():
    emitted = source_rule_ids()
    assert emitted, "the scan found no rule ids"
    assert emitted - set(rules.RULES) == set(), "rule emitted but missing from the registry"
    assert set(rules.RULES) - emitted == set(), "registry lists a rule nothing emits"


def test_registry_invariants():
    for rule_id, (effect, tier) in rules.RULES.items():
        assert effect in rules.EFFECTS and tier in rules.TIERS
        if effect in ("signal", "advice"):
            assert tier == "advisory", rule_id
    for rule_id in ("security.secret_pattern", "security.eval_exec", "security.shell_exec",
                    "security.tls_verification_disabled"):  # fmt: skip
        assert rules.RULES[rule_id] == ("defect", "gating")


def test_finding_refuses_an_unregistered_rule():
    with pytest.raises(KeyError):
        finding("quality.invented", "quality", "low", "t", "e", "r")


def test_review_findings_carry_effect_tier_key_and_unchanged_severity(db, analysed):
    row, _ = analysed
    findings = row.review["findings"]
    assert findings and all(
        x["effect"] in rules.EFFECTS and x["tier"] in rules.TIERS and x["key"] for x in findings
    )
    assert len({x["key"] for x in findings}) == len(findings)
    assert {x["rule_id"] for x in findings} <= set(rules.RULES)
    assert row.review["verdict"]["verdict"] in V.VERDICTS


# ------------------------------------------------------------------ keys
def test_key_ignores_line_count_and_wording_but_not_rule_or_path():
    a = finding_key("security.eval_exec", ["App/Risky.py"])
    assert a == finding_key("security.eval_exec", ["app\\risky.py"])
    assert a == finding_key("security.eval_exec", ["./app/risky.py", "z.py"])
    assert a != finding_key("security.shell_exec", ["app/risky.py"])
    assert a != finding_key("security.eval_exec", ["app/other.py"])
    assert finding_key("x.y", [".github/w.yml"]) != finding_key("x.y", ["github/w.yml"])


def test_keys_of_one_rule_on_one_path_stay_unique_and_stable():
    one, two = f(path="a.py"), f(path="a.py")
    second = V.annotate([one, two])
    assert second[0]["key"] != second[1]["key"]
    assert second[1]["key"].startswith(second[0]["key"])


# ------------------------------------------------------------------ verdict
def test_verdict_fail_review_required_pass():
    assert V.verdict([f("security.eval_exec", confidence="confirmed")])["verdict"] == "FAIL"
    assert V.verdict([f("operations.no_licence")])["verdict"] == "REVIEW_REQUIRED"
    assert V.verdict([f("architecture.import_cycle")])["verdict"] == "REVIEW_REQUIRED"
    assert V.verdict([f("quality.todo_markers"), f("security.debug_enabled")])["verdict"] == "PASS"
    assert V.verdict([])["verdict"] == "PASS"


def test_unconfirmed_gating_defect_asks_for_review_instead_of_failing():
    got = V.verdict([f("security.secret_pattern", confidence="approximate")])
    assert got["verdict"] == "REVIEW_REQUIRED"


def test_waived_findings_are_excluded_and_reasons_name_the_rules():
    policy, defect = f("operations.no_licence", path=""), f("security.eval_exec")
    defect["confidence"] = "confirmed"
    assert V.verdict([policy])["reasons"][0]["rule_id"] == "operations.no_licence"
    assert V.verdict([policy], {policy["key"]})["verdict"] == "PASS"
    both = V.verdict([policy, defect], {policy["key"]})
    assert both["verdict"] == "FAIL" and both["reasons"][0]["rule_id"] == "security.eval_exec"
    assert both["waived"] == 1


def test_compare_buckets():
    a, b, c, d = (f(path=p) for p in ("a.py", "b.py", "c.py", "d.py"))
    out = V.compare([b, c, d], [a, b, c], {d["key"]})
    assert [x["key"] for x in out["fixed"]] == [a["key"]]
    assert [x["key"] for x in out["still_open"]] == [b["key"], c["key"]]
    assert out["new"] == [] and [x["key"] for x in out["waived"]] == [d["key"]]
    assert [x["key"] for x in V.compare([a, d], [a], set())["new"]] == [d["key"]]


# ------------------------------------------------------------------ API
def review(client, row):
    return client.get(f"/api/repo-analyses/{row.id}/review").json()


def pick(body, **match):
    return next(x for x in body["findings"] if all(x[k] == v for k, v in match.items()))


def waiver_url(row, key):
    return f"/api/repo-analyses/{row.id}/review/findings/{key}/waiver"


def test_review_and_detail_return_verdict_and_state(client, analysed):
    row, _ = analysed
    body = review(client, row)
    assert body["verdict"]["verdict"] == "FAIL" and body["verdict"]["reasons"]
    assert all(x["waiver"] is None and x["effect"] and x["tier"] for x in body["findings"])
    assert body["comparison"] is None
    detail = client.get(f"/api/repo-analyses/{row.id}").json()
    assert detail["verdict"]["verdict"] == "FAIL" and detail["comparison"] is None


def test_a_defect_cannot_be_waived(client, analysed):
    row, _ = analysed
    defect = pick(review(client, row), rule_id="security.eval_exec")
    r = client.put(waiver_url(row, defect["key"]), json={"reason": "We accept this risk."})
    assert r.status_code == 409 and r.json()["error"]["code"] == "defect_not_waivable"
    assert review(client, row)["verdict"]["verdict"] == "FAIL"


def test_waive_validates_and_defaults_the_owner(client, analysed):
    row, _ = analysed
    item = pick(review(client, row), rule_id="operations.no_licence")
    url = waiver_url(row, item["key"])
    assert client.put(url, json={"reason": "short"}).status_code == 422
    assert client.put(url, json={}).status_code == 422
    assert (
        client.put(waiver_url(row, "0" * 24), json={"reason": "A valid reason."}).status_code == 404
    )
    assert (
        client.put(waiver_url(row, "not-a-key"), json={"reason": "A valid reason."}).status_code
        == 422
    )
    r = client.put(url, json={"reason": "Internal tool; licence not needed."})
    assert r.status_code == 200
    got = pick(review(client, row), key=item["key"])
    assert got["waiver"]["owner"] == "owner" and "Internal tool" in got["waiver"]["reason"]
    assert got["waiver"]["waived_on"]


def test_waive_then_unwaive_changes_the_verdict(client, db):
    root = rf.build(extra={"app/risky.py": "x = 1\n", "certs/id_rsa": "k\n"})
    try:
        row = run_local(db, root)
        body = review(client, row)
        drivers = [x for x in body["findings"] if x["effect"] == "policy"]
        assert body["verdict"]["verdict"] in ("FAIL", "REVIEW_REQUIRED")
        for d in drivers:
            r = client.put(
                waiver_url(row, d["key"]), json={"reason": "Reviewed and accepted.", "owner": "Ada"}
            )
            assert r.status_code == 200
        after = review(client, row)
        assert after["verdict"]["waived"] == len(drivers)
        assert all(pick(after, key=d["key"])["waiver"]["owner"] == "Ada" for d in drivers)
        assert client.delete(waiver_url(row, drivers[0]["key"])).status_code == 200
        assert pick(review(client, row), key=drivers[0]["key"])["waiver"] is None
        assert client.delete(waiver_url(row, drivers[0]["key"])).status_code == 404
    finally:
        rf.remove(root)


def test_a_waiver_survives_a_re_review_and_a_comparison_appears(client, db, analysed):
    row, root = analysed
    item = pick(review(client, row), rule_id="operations.no_licence")
    client.put(waiver_url(row, item["key"]), json={"reason": "Internal tool; not needed."})
    (root / "app" / "risky.py").unlink()
    second = run_local(db, root)
    body = review(client, second)
    assert pick(body, key=item["key"])["waiver"] is not None  # survived
    cmp = body["comparison"]
    assert cmp["previous_id"] == str(row.id)
    keys = {k: {x["key"] for x in cmp[k]} for k in ("new", "fixed", "still_open", "waived")}
    assert item["key"] in keys["waived"]
    assert any(x["rule_id"] == "security.eval_exec" for x in cmp["fixed"])
    assert keys["still_open"] and not keys["new"] & keys["still_open"]
    assert client.get(f"/api/repo-analyses/{second.id}").json()["comparison"]["fixed"]
    assert (
        client.get(f"/api/repo-analyses/{row.id}").json()["comparison"] is None
    )  # the earlier one


def test_a_different_folder_is_not_compared_and_gets_no_waivers(client, db, analysed):
    row, _ = analysed
    item = pick(review(client, row), rule_id="operations.no_licence")
    client.put(waiver_url(row, item["key"]), json={"reason": "Internal tool; not needed."})
    other = rf.build()
    try:
        second = run_local(db, other)
        body = review(client, second)
        assert body["comparison"] is None
        assert all(x["waiver"] is None for x in body["findings"])
    finally:
        rf.remove(other)


def test_waiver_identity_never_holds_a_path(db, analysed):
    row, root = analysed
    ident = waivers.identity(row)
    assert ident.startswith("local:") and str(root) not in ident and root.name not in ident


def test_waiver_endpoints_need_a_ready_review_and_keep_the_guard(client, db, analysed):
    row, _ = analysed
    row.review_status = "pending"
    db.commit()
    url = waiver_url(row, "0" * 24)
    assert client.put(url, json={"reason": "A valid reason."}).status_code == 409
    bad = client.put(
        url, json={"reason": "A valid reason."}, headers={"Origin": "http://evil.example"}
    )
    assert bad.status_code == 403
    bad = client.delete(url, headers={"Origin": "http://evil.example"})
    assert bad.status_code == 403
    form = client.put(url, content="reason=x", headers={"Content-Type": "text/plain"})
    assert form.status_code == 415


# ------------------------------------------------------------------ documents
def docx_text(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    parts += [c.text for t in doc.tables for r in t.rows for c in r.cells]
    return "\n".join(parts)


def test_documents_show_verdict_waivers_and_changes(client, db, analysed):
    row, root = analysed
    first = client.get(f"/api/repo-analyses/{row.id}/review/export", params={"format": "md"})
    assert "Verdict: FAIL" in first.text and "Changes since the previous review" not in first.text
    item = pick(review(client, row), rule_id="operations.no_licence")
    (root / "app" / "risky.py").unlink()
    second = run_local(db, root)
    client.put(waiver_url(second, item["key"]), json={"reason": "Internal tool; not needed."})
    md = client.get(f"/api/repo-analyses/{second.id}/review/export", params={"format": "md"}).text
    assert "## Changes since the previous review" in md and "waived by owner" in md
    docx = client.get(f"/api/repo-analyses/{second.id}/review/export", params={"format": "docx"})
    assert "Changes since the previous review" in docx_text(docx.content)
    pptx = client.get(f"/api/repo-analyses/{second.id}/review/export", params={"format": "pptx"})
    assert pptx.status_code == 200 and b"Changes since the previous review" in _pptx_titles(
        pptx.content
    )


def _pptx_titles(data: bytes) -> bytes:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    return "\n".join(s.shapes.title.text for s in prs.slides if s.shapes.title).encode()


# ------------------------------------------------------------------ migration
def test_migration_0014_is_additive_reversible_and_alembic_check_is_clean(db):
    cfg = Config("alembic.ini")
    db.add(RepoFindingWaiver(
        source_kind="github", repo_identity="https://github.com/o/r", finding_key="a" * 24,
        rule_id="operations.no_licence", reason="Reasoned.", owner="owner",
        waived_on=__import__("datetime").date.today(),
    ))  # fmt: skip
    db.add(RepoAnalysis(url="https://github.com/o/r", owner="o", repo="r", status="done"))
    db.commit()
    db.close()
    command.check(cfg)
    try:
        command.downgrade(cfg, "d7a9c1e3f268")
        with engine.connect() as conn:
            names = conn.execute(
                text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
            )
            tables = {r[0] for r in names}
            assert "repo_finding_waivers" not in tables
            assert conn.execute(text("SELECT count(*) FROM repo_analyses")).scalar() == 1
    finally:
        command.upgrade(cfg, "head")
    command.check(cfg)
    with SessionLocal() as s2:
        assert s2.query(RepoAnalysis).count() == 1
        assert s2.query(RepoFindingWaiver).count() == 0  # downgrade dropped the waivers
