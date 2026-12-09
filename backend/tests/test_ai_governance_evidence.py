"""ADR 0022 slice 3 (backend): evidence from the repository review (suggest, never score) and the
Word and other exports of the AI use register."""

import io
import re
import uuid
from datetime import date, datetime, timedelta

import pytest
from docx import Document

from app.db import SessionLocal
from app.models import AiUse, RepoAnalysis
from app.services.ai_governance import evidence as ev
from app.services.ai_governance import reference as ref
from tests.test_ai_governance import BASE, decide, make_use, scores_for

SECRET = "AKIAFAKEFAKEFAKE1234"  # a secret-looking value planted where it must never surface
BODY = "def hidden_source_body(): return 1"


def finding(rule, paths=("a/x.json",), occurrences=None):
    return {
        "id": "F1", "rule_id": rule, "category": "agent_setup", "severity": "high",
        "title": f"Title {SECRET}", "explanation": f"{SECRET} {BODY}", "recommendation": SECRET,
        "evidence": [{"path": p, "line": 3} for p in paths],
        "occurrences": occurrences if occurrences is not None else len(paths),
    }  # fmt: skip


def review(findings=(), tools=True, section=True, taken=None):
    info = {"tools": [{"tool": "claude", "label": "Claude Code", "files": 3}] if tools else []}
    return {
        "generated_at": (taken or datetime.now().astimezone()).isoformat(timespec="seconds"),
        "findings": list(findings),
        "metrics": {"agent_setup": info} if section else {},
    }


def link(client, use_id, rev, status="ready"):
    with SessionLocal() as db:
        row = RepoAnalysis(url="local:x", owner="local", repo="x", status="done",
                           source_kind="local", review=rev, review_status=status)  # fmt: skip
        db.add(row)
        db.commit()
        rid = str(row.id)
    r = client.patch(f"{BASE}/uses/{use_id}", json={"repo_analysis_id": rid})
    assert r.status_code == 200, r.text
    return rid


def suggestions(client, use_id):
    r = client.get(f"{BASE}/uses/{use_id}/review-evidence")
    assert r.status_code == 200, r.text
    return r.json()


FAMILY_CASES = [
    ("agent_setup.permission_wildcard", "permissions_unbounded", "irreversibility", "raises"),
    ("agent_setup.permission_prompts_disabled", "prompts_disabled", "autonomy_level", "raises"),
    ("agent_setup.constraint_not_enforced", "constraint_not_enforced", "autonomy_level", "raises"),
    ("agent_setup.hook_script_missing", "hooks_missing_script", "integration_dependencies",
     "informational"),
    ("agent_setup.mcp_server_unpinned", "mcp_unpinned", "integration_dependencies", "raises"),
    ("agent_setup.floating_image", "mcp_unpinned", "integration_dependencies", "raises"),
    ("agent_setup.mcp_plaintext_secret", "secrets_in_config", "data_information", "raises"),
    ("agent_setup.secret_in_agent_config", "secrets_in_config", "data_information", "raises"),
    ("agent_setup.sensitive_file_in_agent_config", "sensitive_files", "data_information",
     "raises"),
    ("agent_setup.prompt_injection_phrase", "instruction_risk", "risk_compliance", "raises"),
    ("agent_setup.hidden_characters", "instruction_risk", "risk_compliance", "raises"),
    ("agent_setup.deny_contradicts_instruction", "instruction_conflict", "risk_compliance",
     "informational"),
    ("agent_setup.no_instruction_file", "setup_hygiene", "risk_compliance", "informational"),
    ("agent_setup.broken_link", "setup_hygiene", "risk_compliance", "informational"),
]  # fmt: skip


def test_every_agent_setup_rule_is_mapped_to_a_family():
    from app.services.repo_analyzer.review.rules import RULES

    rules = {r for r in RULES if r.startswith("agent_setup.")} if isinstance(RULES, dict) else set()
    assert rules, "rule registry not found"
    assert rules <= set(ev.RULE_TO_FAMILY), rules - set(ev.RULE_TO_FAMILY)
    for dim, _, _, _ in ev.FAMILIES.values():
        assert dim in ref.DIMENSION_IDS


@pytest.mark.parametrize(("rule", "family", "dimension", "direction"), FAMILY_CASES)
def test_each_finding_family_maps_to_a_dimension(client, rule, family, dimension, direction):
    use = make_use(client, 25)
    link(client, use["id"], review([finding(rule, ("p/a.json", "p/b.json"))]))
    data = suggestions(client, use["id"])
    got = {s["id"]: s for s in data["suggestions"]}
    s = got[family]
    assert s["dimension"] == dimension and s["suggested_direction"] == direction
    assert s["evidence_label"] == "verified_fact" and s["source"] == ev.SOURCE
    assert s["rules"][0]["rule_id"] == rule and s["rules"][0]["findings"] == 1
    assert s["paths"] == ["p/a.json", "p/b.json"] and s["paths_total"] == 2
    assert ev.TOOLING_ID in got  # detected tools are listed as informational evidence
    assert data["agent_setup_status"] == "tooling_detected"


def test_suggestions_hold_no_secret_content_and_no_score(client):
    use = make_use(client, 25)
    link(client, use["id"], review([finding(r) for r, *_ in FAMILY_CASES]))
    r = client.get(f"{BASE}/uses/{use['id']}/review-evidence")
    assert SECRET not in r.text and BODY not in r.text
    data = r.json()
    assert data["numeric_score_suggested"] is False and data["writes_nothing"] is True
    for s in data["suggestions"]:
        assert set(s) & {"score", "suggested_score", "value"} == set()
        assert s["suggested_direction"] in ("raises", "informational")
    assert len(data["suggestions"]) == 1 + len(set(f for _, f, _, _ in FAMILY_CASES))


def test_paths_are_limited_and_counts_are_kept(client):
    use = make_use(client, 25)
    paths = tuple(f"d/f{i}.json" for i in range(9))
    link(client, use["id"], review([finding("agent_setup.permission_wildcard", paths, 40)]))
    s = next(
        x
        for x in suggestions(client, use["id"])["suggestions"]
        if x["id"] == "permissions_unbounded"
    )
    assert len(s["paths"]) == ev.MAX_PATHS and s["paths_total"] == 9
    assert s["rules"][0]["occurrences"] == 40


def test_the_endpoint_writes_nothing(client):
    use = make_use(client, 25)
    link(client, use["id"], review([finding("agent_setup.permission_wildcard")]))
    before = client.get(f"{BASE}/uses/{use['id']}").json()
    suggestions(client, use["id"])
    assert client.get(f"{BASE}/uses/{use['id']}").json() == before


def test_not_linked_and_no_review_responses(client):
    use = make_use(client, 25)
    r = client.get(f"{BASE}/uses/{use['id']}/review-evidence")
    assert r.status_code == 409 and r.json()["error"]["code"] == "no_repository_link"
    link(client, use["id"], {}, status="pending")
    r = client.get(f"{BASE}/uses/{use['id']}/review-evidence")
    assert r.status_code == 409 and r.json()["error"]["code"] == "review_not_ready"
    r = client.post(
        f"{BASE}/uses/{use['id']}/review-evidence/apply", json={"suggestion_ids": ["x"]}
    )
    assert r.status_code == 409
    assert client.get(f"{BASE}/uses/{uuid.uuid4()}/review-evidence").status_code == 404


def test_none_detected_and_no_section_are_told_apart(client):
    a = make_use(client, 25)
    link(client, a["id"], review(tools=False))
    d = suggestions(client, a["id"])
    assert d["agent_setup_status"] == "none_detected" and d["suggestions"] == []
    assert "No AI-agent tooling was detected" in d["status_text"]
    b = make_use(client, 25)
    link(client, b["id"], review(section=False))
    d = suggestions(client, b["id"])
    assert d["agent_setup_status"] == "no_agent_setup_section" and d["suggestions"] == []
    assert "no agent setup section" in d["status_text"]


def test_staleness_note_when_the_review_is_older_than_the_use(client):
    use = make_use(client, 25)
    old = datetime.now().astimezone() - timedelta(days=10)
    link(client, use["id"], review([finding("agent_setup.permission_wildcard")], taken=old))
    d = suggestions(client, use["id"])
    assert d["staleness_note"] and old.date().isoformat() in d["staleness_note"]
    other = make_use(client, 25)
    link(client, other["id"], review([finding("agent_setup.permission_wildcard")]))
    assert suggestions(client, other["id"])["staleness_note"] is None


# ---------------------------------------------------------------- apply
def apply(client, use_id, ids):
    return client.post(f"{BASE}/uses/{use_id}/review-evidence/apply", json={"suggestion_ids": ids})


def test_apply_appends_without_overwriting_and_keeps_scores(client):
    sc = scores_for(25, label="interpretation", reason="My own reason.")
    use = make_use(client, None, scores=sc)
    link(client, use["id"], review([finding("agent_setup.permission_prompts_disabled")]))
    before = client.get(f"{BASE}/uses/{use['id']}").json()
    r = apply(client, use["id"], ["prompts_disabled", ev.TOOLING_ID])
    assert r.status_code == 200, r.text
    body = r.json()
    after = body["use"]
    reason = after["scores"]["autonomy_level"]["reason"]
    assert reason.startswith("My own reason.\n\nFrom repository review, ")
    assert reason.count("From repository review, ") == 2
    assert [a["id"] for a in body["applied"]] == ["prompts_disabled", ev.TOOLING_ID]
    for d in ref.DIMENSION_IDS:
        assert after["scores"][d]["score"] == before["scores"][d]["score"]
    assert after["assessment"]["total"] == before["assessment"]["total"]
    assert after["assessment"]["tier"] == before["assessment"]["tier"]
    assert after["scores"]["autonomy_level"]["label"] == "interpretation"  # label left alone
    assert after["scores"]["risk_compliance"] == before["scores"]["risk_compliance"]
    assert SECRET not in r.text


def test_label_becomes_verified_fact_only_when_unresolved_and_weak_count_updates(client):
    sc = scores_for(25, label="verified_fact", reason="Ok.")
    sc["irreversibility"] = {"score": 3, "label": "unresolved", "reason": ""}
    use = make_use(client, None, scores=sc)
    link(client, use["id"], review([finding("agent_setup.permission_wildcard")]))
    assert client.get(f"{BASE}/uses/{use['id']}").json()["assessment"]["weak_evidence_count"] == 1
    after = apply(client, use["id"], ["permissions_unbounded"]).json()["use"]
    e = after["scores"]["irreversibility"]
    assert e["label"] == "verified_fact" and e["score"] == 3
    assert e["reason"].startswith("From repository review, ")
    assert after["assessment"]["weak_evidence_count"] == 0


def test_apply_truncates_visibly_and_reports_it(client):
    sc = scores_for(25)
    sc["autonomy_level"]["reason"] = "x" * 400
    use = make_use(client, None, scores=sc)
    link(client, use["id"], review([finding("agent_setup.permission_prompts_disabled")]))
    body = apply(client, use["id"], ["prompts_disabled"]).json()
    reason = body["use"]["scores"]["autonomy_level"]["reason"]
    assert len(reason) == 500 and reason.endswith("…") and reason.startswith("x" * 400)
    assert body["applied"][0]["truncated"] is True


def test_apply_skips_unscored_dimensions_and_repeats(client):
    sc = scores_for(25)
    del sc["irreversibility"]
    use = make_use(client, None, scores=sc)
    both = [finding("agent_setup.permission_wildcard"),
            finding("agent_setup.permission_prompts_disabled")]  # fmt: skip
    link(client, use["id"], review(both))
    body = apply(client, use["id"], ["permissions_unbounded", "prompts_disabled"]).json()
    assert body["skipped"] == [{"id": "permissions_unbounded", "reason": "dimension_not_scored"}]
    again = apply(client, use["id"], ["prompts_disabled"]).json()
    assert again["skipped"] == [{"id": "prompts_disabled", "reason": "already_applied"}]
    assert again["use"]["scores"]["autonomy_level"]["reason"].count("From repository review") == 1


def test_apply_unknown_id_is_422_and_changes_nothing(client):
    use = make_use(client, 25)
    link(client, use["id"], review([finding("agent_setup.permission_wildcard")]))
    before = client.get(f"{BASE}/uses/{use['id']}").json()["scores"]
    r = apply(client, use["id"], ["prompts_disabled"])  # no such finding in this review
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    r = apply(client, use["id"], ["permissions_unbounded", "nonsense"])
    assert r.status_code == 422
    assert client.get(f"{BASE}/uses/{use['id']}").json()["scores"] == before
    assert client.post(f"{BASE}/uses/{use['id']}/review-evidence/apply",
                       json={"suggestion_ids": []}).status_code == 422  # fmt: skip


# ---------------------------------------------------------------- exports
def docx_text(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for t in doc.tables:
        parts += [c.text for row in t.rows for c in row.cells]
    return "\n".join(parts)


def test_use_export_has_every_section_and_caveat(client):
    use = make_use(client, 35, name="Claude Code on repo", guardrails={"scoped_access": True})
    later = (date.today() + timedelta(days=90)).isoformat()
    decide(client, use["id"], outcome="approve_with_conditions", reason="Reviewed it.",
           conditions="Keep prompts on.", review_by=later)  # fmt: skip
    r = client.get(f"{BASE}/uses/{use['id']}/export?format=docx")
    assert r.status_code == 200
    text = docx_text(r.content)
    for needle in ("Scope", "Capability class", "Autonomy level", "Human role", "Criticality",
                   "Weak evidence", "Guardrails and override controls", "Scoped access",
                   "Required controls for this tier", "Decision history",
                   "Approve with conditions", "Keep prompts on.", "Reviewed it.", "Caveats",
                   "UK public-sector playbook", "enforces nothing", "No AI wrote it"):  # fmt: skip
        assert needle in text, needle
    for d in ref.DIMENSIONS:
        assert d["name"] in text
    assert "Tier: High" in text and "Total: 35 of 50" in text


def test_use_export_has_no_secrets_prompts_or_file_contents(client):
    use = make_use(client, 25, description="Reads the repo")
    link(client, use["id"], review([finding("agent_setup.permission_wildcard")]))
    apply(client, use["id"], ["permissions_unbounded"])
    for fmt in ("docx", "md", "pdf", "pptx"):
        r = client.get(f"{BASE}/uses/{use['id']}/export?format={fmt}")
        assert r.status_code == 200, fmt
    md = client.get(f"{BASE}/uses/{use['id']}/export?format=md").text
    assert SECRET not in md and BODY not in md
    assert "From repository review" in md  # the evidence the owner chose to keep


def test_secret_typed_into_a_reason_is_redacted_in_the_export(client):
    sc = scores_for(25, reason=f"Key {SECRET} used")
    use = make_use(client, None, scores=sc)
    assert SECRET not in client.get(f"{BASE}/uses/{use['id']}/export?format=md").text


def test_register_export(client):
    a = make_use(client, 25, name="Alpha")
    make_use(client, 45, name="Beta")
    make_use(client, None, name="Gamma")
    decide(client, a["id"], outcome="approve", reason="Fine.",
           decided_on=(date.today() - timedelta(days=60)).isoformat(),
           review_by=(date.today() - timedelta(days=5)).isoformat())  # fmt: skip
    r = client.get(f"{BASE}/export?format=docx")
    assert r.status_code == 200
    text = docx_text(r.content)
    for needle in ("Summary", "By tier", "By latest decision outcome", "All AI uses", "Alpha",
                   "Beta", "Gamma", "Overdue reviews", "No decision", "Moderate", "Very high",
                   "Incomplete", "Caveats", "enforces nothing"):  # fmt: skip
        assert needle in text, needle
    assert "AI uses recorded: 3" in text


def test_export_headers_filenames_and_formats(client):
    use = make_use(client, 25, name='Odd / name: ünï "quotes" ../x')
    expected = {
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pdf": "application/pdf",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "md": "text/markdown; charset=utf-8",
    }
    for url in (f"{BASE}/uses/{use['id']}/export", f"{BASE}/export"):
        for fmt, mime in expected.items():
            r = client.get(f"{url}?format={fmt}")
            assert r.status_code == 200 and r.headers["content-type"] == mime
            assert r.headers["x-content-type-options"] == "nosniff"
            name = re.search(r'attachment; filename="([^"]+)"', r.headers["content-disposition"])
            assert name and re.fullmatch(rf"[a-z0-9\-]+\.{fmt}", name.group(1)), name
        assert client.get(url).headers["content-type"] == expected["docx"]  # default
        assert client.get(f"{url}?format=exe").status_code == 422
    assert client.get(f"{BASE}/uses/{uuid.uuid4()}/export").status_code == 404


# ---------------------------------------------------------------- request guard
def test_request_guard_on_the_new_routes(client):
    use = make_use(client, 25)
    link(client, use["id"], review([finding("agent_setup.permission_wildcard")]))
    bad_host = {"Host": "evil.example"}
    for url in (f"{BASE}/uses/{use['id']}/review-evidence", f"{BASE}/export",
                f"{BASE}/uses/{use['id']}/export"):  # fmt: skip
        assert client.get(url, headers=bad_host).status_code == 403
    url = f"{BASE}/uses/{use['id']}/review-evidence/apply"
    body = {"suggestion_ids": ["permissions_unbounded"]}
    r = client.post(url, json=body, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "origin_not_allowed"
    assert client.post(url, content="x", headers={"Content-Type": "text/plain"}).status_code == 415
    with SessionLocal() as db:
        reason = db.get(AiUse, uuid.UUID(use["id"])).scores["irreversibility"]["reason"]
    assert "From repository review" not in reason
