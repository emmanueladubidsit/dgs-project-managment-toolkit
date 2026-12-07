"""Rule quality (ADR 0019 D): precision and recall of every review rule over a labelled corpus of
synthetic repositories (tests/review_corpus.py). The real review pipeline runs on throw-away copies;
nothing in a fixture is executed. No database is used.

Run with `-s` (or `uv run python -m tests.review_corpus`) to see the per-rule table. The committed
snapshot (tests/fixtures/review_corpus/metrics.json) feeds docs/REPO_REVIEW_RULES.md; refresh it
with `make corpus-metrics` after a rule or fixture changes."""

import importlib.util
import json
import os
from pathlib import Path

import pytest

from app.services.repo_analyzer.review import rules
from tests import review_corpus as rc


@pytest.fixture(scope="module")
def metrics() -> dict[str, dict]:
    return rc.measure()


def test_fixture_names_are_unique_and_expected_rules_are_registered():
    names = [f.name for f in rc.FIXTURES]
    assert len(names) == len(set(names))
    for f in rc.FIXTURES:
        assert f.expect <= set(rules.RULES), f"{f.name}: expects an unregistered rule"
        assert set(f.remove) <= {p for p in rc.BASE} | {r for r in f.remove if r.endswith("/")}


def test_the_allow_list_is_small_justified_and_registered():
    assert set(rc.NOT_FIXTURE_TESTABLE) <= set(rules.RULES)
    assert all(len(reason) > 20 for reason in rc.NOT_FIXTURE_TESTABLE.values())
    assert len(rc.NOT_FIXTURE_TESTABLE) <= 5, "the allow-list must stay small"


def test_every_registered_rule_has_a_positive_and_a_negative_fixture(metrics):
    missing = {
        rule_id: (m["positives"], m["negatives"])
        for rule_id, m in metrics.items()
        if rule_id not in rc.NOT_FIXTURE_TESTABLE and (m["positives"] < 1 or m["negatives"] < 1)
    }
    assert not missing, f"rules without a positive and a negative fixture: {missing}"


def test_every_gating_rule_keeps_precision_and_recall_on_the_corpus(metrics, capsys, request):
    table = rc.format_table(metrics)
    if request.config.getoption("verbose") > 0:
        with capsys.disabled():
            print("\n" + table)  # the per-rule table, in verbose runs; also in a failure message
    low = {
        rule_id: (m["precision"], m["recall"])
        for rule_id, m in metrics.items()
        if m["tier"] == "gating"
        and (m["precision"] < rc.GATING_MINIMUM or m["recall"] < rc.GATING_MINIMUM)
    }
    assert not low, f"gating rules below {rc.GATING_MINIMUM:.0%} on the corpus: {low}\n{table}"


def test_a_tier_note_exists_for_each_provisional_rule_the_corpus_demoted():
    assert set(rules.TIER_NOTES) <= {r for r, (_e, t) in rules.RULES.items() if t == "provisional"}


def test_the_fixture_files_were_only_read_never_executed():
    rc.corpus_results()
    assert not rc.MARKER.exists(), "a fixture module was executed"
    assert not list(rc.CORPUS_TMP.glob("*")), "throw-away copies were left behind"


def test_the_committed_metrics_snapshot_matches_the_corpus(metrics):
    text = rc.snapshot_text(metrics)
    if os.environ.get("UPDATE_CORPUS_METRICS") == "1":
        rc.SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
        rc.SNAPSHOT.write_text(text, encoding="utf-8")
    committed = rc.SNAPSHOT.read_text(encoding="utf-8") if rc.SNAPSHOT.exists() else ""
    assert committed == text, (
        "tests/fixtures/review_corpus/metrics.json is stale; run `make corpus-metrics`"
    )
    assert json.loads(committed)["fixtures"] == len(rc.FIXTURES)


GENERATOR = Path(__file__).resolve().parents[2] / "scripts" / "gen_rules_reference.py"


def _generator():
    spec = importlib.util.spec_from_file_location("gen_rules_reference", GENERATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_committed_rules_reference_is_not_stale(capsys):
    assert _generator().main(["--check"]) == 0, capsys.readouterr().out


def test_every_rule_has_reference_data_and_the_generated_regions_exist():
    gen = _generator()
    assert set(rules.META) == set(rules.RULES)
    assert all(sev and text.endswith(".") for sev, text in rules.META.values())
    text = gen.DOC.read_text(encoding="utf-8")
    for region in gen.REGIONS:
        assert text.count(f"<!-- BEGIN GENERATED: {region} ") == 1
        assert text.count(f"<!-- END GENERATED: {region} -->") == 1
    for rule_id in rules.RULES:
        assert f"`{rule_id}`" in text


def test_the_generator_detects_a_stale_file(tmp_path, monkeypatch, capsys):
    gen = _generator()
    stale = tmp_path / "REPO_REVIEW_RULES.md"
    stale.write_text(
        gen.DOC.read_text(encoding="utf-8").replace("| defect, gating |", "| defect, x |")
    )
    monkeypatch.setattr(gen, "DOC", stale)
    assert gen.main(["--check"]) == 1
    assert "stale" in capsys.readouterr().out
    assert gen.main([]) == 0 and gen.main(["--check"]) == 0  # regenerating repairs it
