"""AI use register (ADR 0022, slice 2): scoring, tiers, validation, append-only decisions, summary,
starters, the request guard, and migration 0015."""

from datetime import date, timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db import SessionLocal, engine
from app.models import AiUse, AiUseDecision
from app.services.ai_governance import reference as ref
from app.services.ai_governance.scoring import assess, tier_for

BASE = "/api/ai-governance"
DIMS = list(ref.DIMENSION_IDS)


def scores_for(total: int, *, label="verified_fact", reason="Checked.") -> dict:
    """Ten scores, each 1..5, adding to `total` (10..50)."""
    assert 10 <= total <= 50
    values, rest = [1] * 10, total - 10
    for i in range(10):
        add = min(4, rest)
        values[i] += add
        rest -= add
    return {
        d: {"score": v, "label": label, "reason": reason} for d, v in zip(DIMS, values, strict=True)
    }


def make_use(client, total=25, **extra):
    body = {"name": "Test use", "capability_class": "generative", "autonomy_level": 2, **extra}
    if total is not None and "scores" not in extra:
        body["scores"] = scores_for(total)
    r = client.post(f"{BASE}/uses", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def decide(client, use_id, **fields):
    body = {"outcome": "approve", "reason": "Reviewed.", **fields}
    return client.post(f"{BASE}/uses/{use_id}/decisions", json=body)


# ---------------------------------------------------------------- scoring maths
@pytest.mark.parametrize(
    ("total", "tier"),
    [
        (10, "low"), (20, "low"), (21, "moderate"), (30, "moderate"),
        (31, "high"), (40, "high"), (41, "very_high"), (50, "very_high"),
    ],
)  # fmt: skip
def test_band_boundaries(total, tier):
    assert tier_for(total) == tier
    assert assess(scores_for(total))["tier"] == tier


@pytest.mark.parametrize("total", [9, 51, 0])
def test_total_outside_range_is_an_error(total):
    with pytest.raises(ValueError):
        tier_for(total)


def test_ten_dimensions_with_guides_for_every_score():
    assert len(ref.DIMENSIONS) == 10
    assert set(ref.DIMENSION_IDS) == {
        "usage_adoption", "audience_reach", "business_impact", "decision_impact",
        "data_information", "autonomy_level", "irreversibility",
        "integration_dependencies", "risk_compliance", "public_consequence",
    }  # fmt: skip
    for d in ref.DIMENSIONS:
        assert sorted(d["guide"]) == [1, 2, 3, 4, 5]
        assert all(d["guide"].values())


def test_incomplete_never_guesses_a_tier():
    partial = {k: v for k, v in scores_for(50).items() if k != "public_consequence"}
    result = assess(partial)
    assert result["tier"] == "incomplete"
    assert result["total"] is None
    assert result["complete"] is False
    assert result["missing"] == ["public_consequence"]
    assert result["scored_count"] == 9
    assert assess({})["tier"] == "incomplete"


def test_explanation_lists_contributions_and_drivers_highest_first():
    s = scores_for(10)
    s["data_information"]["score"] = 5
    s["irreversibility"]["score"] = 4
    s["audience_reach"]["score"] = 4
    result = assess(s)
    drivers = result["explanation"]["drivers"]
    assert [d["id"] for d in drivers] == ["data_information", "audience_reach", "irreversibility"]
    assert len(result["explanation"]["contributions"]) == 10
    assert result["explanation"]["contributions"][0]["guide"]
    assert "Total 20 of 50" in result["explanation"]["summary"]
    assert result["required_controls"]


def test_drivers_fall_back_to_top_three_when_nothing_scores_four():
    result = assess(scores_for(10))
    assert len(result["explanation"]["drivers"]) == 3


def test_weak_evidence_is_counted_and_listed():
    s = scores_for(20)
    s["usage_adoption"]["label"] = "unresolved"
    s["audience_reach"]["reason"] = "   "
    result = assess(s)
    assert result["weak_evidence_count"] == 2
    assert set(result["weak_evidence"]) == {"usage_adoption", "audience_reach"}
    rows = {r["id"]: r for r in result["explanation"]["contributions"]}
    assert rows["usage_adoption"]["weak_evidence"] is True
    assert rows["business_impact"]["weak_evidence"] is False


def test_reference_endpoint(client):
    r = client.get(f"{BASE}/reference")
    assert r.status_code == 200
    data = r.json()
    assert len(data["dimensions"]) == 10
    assert data["dimensions"][0]["guide"]["1"]
    assert [(b["min"], b["max"]) for b in data["bands"]] == [(10, 20), (21, 30), (31, 40), (41, 50)]
    assert "12" in data["bands_note"] and "10" in data["bands_note"]
    assert [lv["level"] for lv in data["autonomy_levels"]] == [1, 2, 3, 4, 5, 6]
    assert all(lv["human_role"] for lv in data["autonomy_levels"])
    assert len(data["guardrails"]) == 7 and len(data["override_controls"]) == 4
    assert "not copied" in data["scale_note"]
    assert len(data["evidence_labels"]) == 6 and len(data["outcomes"]) == 6
    assert set(data["tier_controls"]) == {"incomplete", "low", "moderate", "high", "very_high"}


# ---------------------------------------------------------------- uses API
def test_create_scores_tier_and_status(client):
    use = make_use(client, 35)
    assert use["assessment"]["tier"] == "high"
    assert use["assessment"]["total"] == 35
    assert use["status"] == "assessed"
    assert use["decision_count"] == 0 and use["latest_decision"] is None
    assert use["guardrails_total"] == 7 and use["overrides_total"] == 4


def test_draft_when_unscored_or_missing_class(client):
    unscored = make_use(client, None)
    assert unscored["status"] == "draft" and unscored["assessment"]["tier"] == "incomplete"
    no_class = make_use(client, 25, capability_class=None)
    assert no_class["status"] == "draft" and no_class["assessment"]["tier"] == "moderate"


def test_patch_recomputes_tier_and_replaces_scores(client):
    use = make_use(client, 15)
    assert use["assessment"]["tier"] == "low"
    r = client.patch(f"{BASE}/uses/{use['id']}", json={"scores": scores_for(45)})
    assert r.status_code == 200
    assert r.json()["assessment"]["tier"] == "very_high"
    assert r.json()["name"] == "Test use"  # untouched fields stay
    r = client.patch(f"{BASE}/uses/{use['id']}", json={"scores": {}})
    assert r.json()["assessment"]["tier"] == "incomplete"
    assert r.json()["status"] == "draft"


def test_patch_other_fields_and_guardrails(client):
    use = make_use(client, 15)
    r = client.patch(
        f"{BASE}/uses/{use['id']}",
        json={"guardrails": {"scoped_access": True, "no_secrets": False}, "autonomy_level": 4},
    )
    body = r.json()
    assert body["guardrails_in_place"] == 1
    assert body["autonomy_level"] == 4


def test_list_and_get(client):
    use = make_use(client, 15)
    rows = client.get(f"{BASE}/uses").json()
    assert [r["id"] for r in rows] == [use["id"]]
    assert rows[0]["tier"] == "low" and rows[0]["latest_outcome"] is None
    assert client.get(f"{BASE}/uses/{use['id']}").json()["id"] == use["id"]
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.get(f"{BASE}/uses/{missing}").status_code == 404
    assert client.patch(f"{BASE}/uses/{missing}", json={}).status_code == 404


def test_link_to_project(client, project):
    use = make_use(client, 15, project_id=project["id"])
    assert use["project_id"] == project["id"]
    bad = client.post(
        f"{BASE}/uses", json={"name": "x", "project_id": "00000000-0000-0000-0000-000000000000"}
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["details"][0]["field"] == "project_id"
    bad = client.post(
        f"{BASE}/uses",
        json={"name": "x", "repo_analysis_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert bad.status_code == 422


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"name": "  "}, "name"),
        ({"name": "x" * 121}, None),
        ({"name": "x", "description": "d" * 2001}, None),
        ({"name": "x", "kind": "robot"}, "kind"),
        ({"name": "x", "capability_class": "magic"}, "capability_class"),
        ({"name": "x", "autonomy_level": 0}, None),
        ({"name": "x", "autonomy_level": 7}, None),
        ({"name": "x", "scores": {"usage_adoption": {"score": 0}}}, None),
        ({"name": "x", "scores": {"usage_adoption": {"score": 6}}}, None),
        ({"name": "x", "scores": {"nonsense": {"score": 3}}}, "scores.nonsense"),
        (
            {"name": "x", "scores": {"usage_adoption": {"score": 3, "label": "guess"}}},
            "scores.usage_adoption.label",
        ),
        (
            {"name": "x", "scores": {"usage_adoption": {"score": 3, "reason": "r" * 501}}},
            None,
        ),
        ({"name": "x", "guardrails": {"made_up": True}}, "guardrails.made_up"),
        ({"name": "x", "override_controls": {"made_up": True}}, "override_controls.made_up"),
    ],
)
def test_validation_errors(client, body, field):
    r = client.post(f"{BASE}/uses", json=body)
    assert r.status_code == 422, r.text
    assert r.json()["error"]["code"] == "validation_error"
    if field:
        assert r.json()["error"]["details"][0]["field"] == field


def test_free_text_is_cleaned_of_secrets(client):
    secret = "sk-ant-abcdefghijklmnopqrstuvwxyz0123456789"
    use = make_use(
        client,
        None,
        name=f"Use {secret}",
        description=f"key is {secret}",
        scores={"usage_adoption": {"score": 2, "label": "interpretation", "reason": secret}},
    )
    dump = str(use)
    assert secret not in dump
    r = decide(client, use["id"], outcome="stop", reason=f"because {secret}", conditions=secret)
    assert secret not in r.text


def test_delete_needs_confirm_and_cascades_history(client):
    use = make_use(client, 25)
    decide(client, use["id"])
    decide(client, use["id"], outcome="extend", review_by=str(date.today() + timedelta(days=30)))
    r = client.delete(f"{BASE}/uses/{use['id']}")
    assert r.status_code == 400 and r.json()["error"]["code"] == "confirmation_required"
    assert client.get(f"{BASE}/uses/{use['id']}").status_code == 200
    r = client.delete(f"{BASE}/uses/{use['id']}?confirm=true")
    assert r.status_code == 204
    assert client.get(f"{BASE}/uses/{use['id']}").status_code == 404
    with SessionLocal() as s:
        assert s.query(AiUseDecision).count() == 0
    assert client.delete(f"{BASE}/uses/{use['id']}?confirm=true").status_code == 404


# ---------------------------------------------------------------- decisions
def test_decision_snapshot_is_taken_server_side_and_frozen(client):
    use = make_use(client, 35, guardrails={"scoped_access": True})
    r = decide(client, use["id"], decided_by="Owner Person", snapshot={"tier": "low"})
    assert r.status_code == 201, r.text
    d = r.json()
    snap = d["snapshot"]
    assert snap["tier"] == "high" and snap["total"] == 35
    assert snap["autonomy_level"] == 2 and snap["capability_class"] == "generative"
    assert snap["guardrails"] == {"scoped_access": True}
    assert set(snap["scores"]) == set(DIMS)
    assert d["decided_on"] == str(date.today()) and d["decided_by"] == "Owner Person"
    assert d["outcome_name"] == "Approve"
    # Changing the use later does not alter the history.
    client.patch(f"{BASE}/uses/{use['id']}", json={"scores": scores_for(12)})
    history = client.get(f"{BASE}/uses/{use['id']}/decisions").json()
    assert history[0]["snapshot"]["tier"] == "high"
    assert client.get(f"{BASE}/uses/{use['id']}").json()["assessment"]["tier"] == "low"


def test_default_decider_is_owner(client):
    use = make_use(client, 25)
    assert decide(client, use["id"]).json()["decided_by"] == "owner"


def test_history_is_newest_first(client):
    use = make_use(client, 25)
    decide(client, use["id"], outcome="pilot", reason="first")
    decide(client, use["id"], outcome="approve", reason="second")
    history = client.get(f"{BASE}/uses/{use['id']}/decisions").json()
    assert [h["reason"] for h in history] == ["second", "first"]
    full = client.get(f"{BASE}/uses/{use['id']}").json()
    assert full["decision_count"] == 2 and full["latest_decision"]["reason"] == "second"


def test_no_update_or_delete_route_for_decisions(client):
    use = make_use(client, 25)
    d = decide(client, use["id"]).json()
    for url in (
        f"{BASE}/uses/{use['id']}/decisions/{d['id']}",
        f"{BASE}/decisions/{d['id']}",
        f"{BASE}/uses/{use['id']}/decisions",
    ):
        for method in ("patch", "put", "delete"):
            r = client.request(method.upper(), url, json={})
            assert r.status_code in (404, 405), (method, url)
    with SessionLocal() as s:
        assert s.query(AiUseDecision).count() == 1
    from app.main import app

    for route in app.routes:
        path = getattr(route, "path", "")
        if "decisions" in path:
            assert getattr(route, "methods", set()) <= {"GET", "POST"}


def test_unknown_use_and_unknown_outcome(client):
    missing = "00000000-0000-0000-0000-000000000000"
    assert decide(client, missing).status_code == 404
    use = make_use(client, 25)
    r = decide(client, use["id"], outcome="maybe")
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "outcome"


@pytest.mark.parametrize("outcome", ["approve_with_conditions", "restrict"])
def test_conditions_required_for_some_outcomes(client, outcome):
    use = make_use(client, 25)
    r = decide(client, use["id"], outcome=outcome)
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "conditions"
    r = decide(client, use["id"], outcome=outcome, conditions="  ")
    assert r.status_code == 422
    r = decide(client, use["id"], outcome=outcome, conditions="Review every output.")
    assert r.status_code == 201 and r.json()["conditions"] == "Review every output."


@pytest.mark.parametrize("outcome", ["approve", "pilot", "extend", "stop"])
def test_conditions_optional_otherwise(client, outcome):
    use = make_use(client, 25)
    assert decide(client, use["id"], outcome=outcome).status_code == 201


def test_reason_required(client):
    use = make_use(client, 25)
    for reason in ("", "   "):
        r = decide(client, use["id"], reason=reason)
        assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "reason"
    r = client.post(f"{BASE}/uses/{use['id']}/decisions", json={"outcome": "approve"})
    assert r.status_code == 422
    assert decide(client, use["id"], reason="r" * 2001).status_code == 422


def test_review_date_must_be_after_decision_date(client):
    use = make_use(client, 25)
    today = date.today()
    assert decide(client, use["id"], review_by=str(today)).status_code == 422
    assert decide(client, use["id"], review_by=str(today - timedelta(days=1))).status_code == 422
    r = decide(client, use["id"], decided_on="2026-01-10", review_by="2026-01-10")
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "review_by"
    ok = decide(client, use["id"], decided_on="2026-01-10", review_by="2026-01-11")
    assert ok.status_code == 201 and ok.json()["review_by"] == "2026-01-11"
    assert decide(client, use["id"], review_by=str(today + timedelta(days=1))).status_code == 201
    assert decide(client, use["id"]).json()["review_by"] is None


@pytest.mark.parametrize(
    ("outcome", "status"),
    [("approve", 409), ("approve_with_conditions", 409), ("restrict", 409), ("extend", 409),
     ("pilot", 201), ("stop", 201)],
)  # fmt: skip
def test_incomplete_use_only_allows_pilot_or_stop(client, outcome, status):
    partial = {k: v for k, v in scores_for(30).items() if k != "irreversibility"}
    use = make_use(client, None, scores=partial)
    r = decide(client, use["id"], outcome=outcome, conditions="Some condition.")
    assert r.status_code == status, r.text
    if status == 409:
        assert r.json()["error"]["code"] == "use_incomplete"
    else:
        assert r.json()["snapshot"]["tier"] == "incomplete"
        assert r.json()["snapshot"]["total"] is None


# ---------------------------------------------------------------- summary and starters
def test_summary_empty(client):
    s = client.get(f"{BASE}/summary").json()
    assert s["total_uses"] == 0
    assert s["by_tier"] == {"low": 0, "moderate": 0, "high": 0, "very_high": 0, "incomplete": 0}
    assert s["overdue_reviews"] == [] and s["uses_without_decision"] == []
    assert s["weak_evidence"] == {"uses_affected": 0, "scores_affected": 0}


def test_summary_figures(client):
    today = date.today()
    low = make_use(client, 15, name="Low use")
    high = make_use(client, 35, name="High use")
    weak_scores = scores_for(45, label="unresolved", reason="")
    very = make_use(client, None, name="Very high use", scores=weak_scores)
    make_use(client, None, name="Unscored")
    # Low: overdue review (past decision date and past review date).
    decide(
        client, low["id"], outcome="approve",
        decided_on=str(today - timedelta(days=40)), review_by=str(today - timedelta(days=10)),
    )  # fmt: skip
    # High: an old overdue decision superseded by a later one with a future review.
    decide(
        client, high["id"], outcome="pilot",
        decided_on=str(today - timedelta(days=60)), review_by=str(today - timedelta(days=30)),
    )  # fmt: skip
    decide(client, high["id"], outcome="extend", review_by=str(today + timedelta(days=90)))
    decide(client, very["id"], outcome="stop")
    s = client.get(f"{BASE}/summary").json()
    assert s["total_uses"] == 4
    assert s["by_tier"] == {"low": 1, "moderate": 0, "high": 1, "very_high": 1, "incomplete": 1}
    assert s["by_outcome"]["approve"] == 1 and s["by_outcome"]["extend"] == 1
    assert s["by_outcome"]["pilot"] == 0 and s["by_outcome"]["stop"] == 1
    assert [o["name"] for o in s["overdue_reviews"]] == ["Low use"]
    assert s["overdue_reviews"][0]["days_overdue"] == 10
    assert [u["name"] for u in s["uses_without_decision"]] == ["Unscored"]
    assert s["weak_evidence"] == {"uses_affected": 1, "scores_affected": 10}


def test_starters_are_returned_not_saved(client):
    r = client.post(f"{BASE}/uses/starters", json={})
    assert r.status_code == 200
    body = r.json()
    names = [s["name"] for s in body["starters"]]
    assert len(names) == 5
    assert any("Claude Code" in n for n in names) and any("AI assistant" in n for n in names)
    for s in body["starters"]:
        assert s["scores"] == {} and s["status"] == "draft" and s["saved"] is False
        assert s["autonomy_level"] is None
        assert s["kind"] in ref.KINDS and s["capability_class"] in ref.CAPABILITY_CLASSES
    assert body["saves_nothing"] is True
    assert client.get(f"{BASE}/uses").json() == []
    with SessionLocal() as s:
        assert s.query(AiUse).count() == 0


def test_starter_can_be_saved_by_posting_it(client):
    s = client.post(f"{BASE}/uses/starters").json()["starters"][0]
    r = client.post(
        f"{BASE}/uses",
        json={k: s[k] for k in ("name", "description", "kind", "capability_class")},
    )
    assert r.status_code == 201 and r.json()["assessment"]["tier"] == "incomplete"


# ---------------------------------------------------------------- request guard
def test_request_guard_applies(client):
    use = make_use(client, 25)
    bad_host = {"Host": "evil.example"}
    assert client.get(f"{BASE}/reference", headers=bad_host).status_code == 403
    assert client.get(f"{BASE}/summary", headers=bad_host).status_code == 403
    evil = {"Origin": "https://evil.example"}
    for method, url in (
        ("post", f"{BASE}/uses"),
        ("post", f"{BASE}/uses/{use['id']}/decisions"),
        ("patch", f"{BASE}/uses/{use['id']}"),
        ("delete", f"{BASE}/uses/{use['id']}?confirm=true"),
    ):
        r = client.request(method.upper(), url, json={"name": "x"}, headers=evil)
        assert r.status_code == 403, (method, url)
        assert r.json()["error"]["code"] == "origin_not_allowed"
    r = client.post(f"{BASE}/uses", content='{"name": "x"}', headers={"Content-Type": "text/plain"})
    assert r.status_code == 415
    r = client.post(
        f"{BASE}/uses/{use['id']}/decisions",
        content="reason=x&outcome=approve",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert r.status_code == 415
    assert client.get(f"{BASE}/uses/{use['id']}").json()["name"] == "Test use"
    assert client.get(f"{BASE}/uses/{use['id']}/decisions").json() == []


# ---------------------------------------------------------------- migration
def test_migration_0015_up_down_up():
    cfg = Config("alembic.ini")
    command.check(cfg)  # models match the migrations
    try:
        command.downgrade(cfg, "e8b0d2f4a379")
        with engine.connect() as conn:
            tables = {
                r[0]
                for r in conn.execute(
                    text(
                        "SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema='public'"
                    )
                )
            }
        assert "ai_uses" not in tables and "ai_use_decisions" not in tables
        assert "repo_finding_waivers" in tables
    finally:
        command.upgrade(cfg, "head")
    command.check(cfg)
    with engine.connect() as conn:
        cols = {
            r[0]: r[1]
            for r in conn.execute(
                text(
                    "SELECT column_name, data_type FROM information_schema.columns "
                    "WHERE table_name='ai_use_decisions'"
                )
            )
        }
    assert cols == {
        "id": "uuid", "ai_use_id": "uuid", "outcome": "character varying",
        "conditions": "text", "reason": "text", "decided_by": "character varying",
        "decided_on": "date", "review_by": "date", "snapshot": "jsonb",
        "created_at": "timestamp with time zone",
    }  # fmt: skip
    with SessionLocal() as s:
        assert s.query(AiUse).count() == 0
