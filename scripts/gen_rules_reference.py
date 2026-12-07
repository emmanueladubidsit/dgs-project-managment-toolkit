"""Generate the rule tables of docs/REPO_REVIEW_RULES.md from the rule registry (ADR 0019 D).

Standard library only. Reads backend/app/services/repo_analyzer/review/rules.py (the registry, with its
effect, tier, severity and description) and backend/tests/fixtures/review_corpus/metrics.json (the
per-rule precision and recall measured over the labelled corpus, refreshed by `make corpus-metrics`).
It rewrites only the regions between the GENERATED markers; the prose around them is hand-written and
is never touched.

    python3 scripts/gen_rules_reference.py          # rewrite the generated regions
    python3 scripts/gen_rules_reference.py --check  # exit 1 when the committed file is stale
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES_FILE = ROOT / "backend/app/services/repo_analyzer/review/rules.py"
METRICS_FILE = ROOT / "backend/tests/fixtures/review_corpus/metrics.json"
DOC = ROOT / "docs/REPO_REVIEW_RULES.md"
REGIONS = ("rule-classification", "rule-reference")
CATEGORY_OF = {"dependencies": "operations"}  # dependency findings use the operations category
GROUPS = (
    ("defect", "gating"), ("defect", "provisional"), ("policy", "gating"),
    ("policy", "provisional"), ("signal", "advisory"), ("advice", "advisory"),
)  # fmt: skip


def load_registry():
    spec = importlib.util.spec_from_file_location("review_rules_registry", RULES_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # rules.py has no imports and no side effects
    return module


def category(rule_id: str) -> str:
    prefix = rule_id.split(".", 1)[0]
    return CATEGORY_OF.get(prefix, prefix)


def pct(value: float) -> str:
    return f"{value * 100:.0f}%" if value in (0, 1) else f"{value * 100:.1f}%"


def classification(reg) -> str:
    lines = ["| Effect and tier | Rules |", "|---|---|"]
    for effect, tier in GROUPS:
        ids = sorted(r for r, (e, t) in reg.RULES.items() if (e, t) == (effect, tier))
        lines.append(f"| {effect}, {tier} | " + ", ".join(f"`{r}`" for r in ids) + " |")
    if reg.TIER_NOTES:
        lines += ["", "Rules kept provisional because the labelled corpus showed them misclassifying:", ""]
        lines += [f"- `{r}`: {note}" for r, note in sorted(reg.TIER_NOTES.items())]
    return "\n".join(lines)


def reference(reg, metrics: dict) -> str:
    rules = metrics["rules"]
    lines = [
        f"{len(reg.RULES)} rules; the corpus holds {metrics['fixtures']} synthetic repositories. "
        "`+` and `-` are the fixtures where the rule must and must not fire; precision and recall are "
        "measured over all of them. The corpus is small and invented, so these figures bound the rules' "
        "behaviour on it, not on real repositories.",
        "",
        "| Rule | Category | Effect | Tier | Usual severity | What it finds | + / - | Precision | Recall |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for rule_id in sorted(reg.RULES, key=lambda r: (category(r), r)):
        effect, tier = reg.RULES[rule_id]
        severity, text = reg.META[rule_id]
        m = rules[rule_id]
        lines.append(
            f"| `{rule_id}` | {category(rule_id)} | {effect} | {tier} | {severity} | {text} | "
            f"{m['positives']} / {m['negatives']} | {pct(m['precision'])} | {pct(m['recall'])} |"
        )
    return "\n".join(lines)


def region(name: str, body: str) -> str:
    return (
        f"<!-- BEGIN GENERATED: {name} (scripts/gen_rules_reference.py; do not edit) -->\n"
        f"{body}\n<!-- END GENERATED: {name} -->"
    )


def render(text: str, reg, metrics: dict) -> str:
    bodies = {"rule-classification": classification(reg), "rule-reference": reference(reg, metrics)}
    for name in REGIONS:
        pattern = re.compile(
            rf"<!-- BEGIN GENERATED: {name} .*?-->\n.*?<!-- END GENERATED: {name} -->", re.DOTALL
        )
        if len(pattern.findall(text)) != 1:
            raise SystemExit(f"{DOC.name}: expected exactly one generated region '{name}'")
        text = pattern.sub(lambda _m, n=name: region(n, bodies[n]), text)
    return text


def main(argv: list[str]) -> int:
    check = "--check" in argv
    reg = load_registry()
    metrics = json.loads(METRICS_FILE.read_text(encoding="utf-8"))
    missing = set(reg.RULES) ^ set(metrics["rules"])
    if missing:
        print(f"{METRICS_FILE.name} is out of date for: {sorted(missing)} (run `make corpus-metrics`)")
        return 1
    current = DOC.read_text(encoding="utf-8")
    wanted = render(current, reg, metrics)
    if check:
        if wanted != current:
            print("docs/REPO_REVIEW_RULES.md is stale; run `make rules-reference` and commit it.")
            return 1
        print("docs/REPO_REVIEW_RULES.md is up to date.")
        return 0
    if wanted != current:
        DOC.write_text(wanted, encoding="utf-8")
        print("docs/REPO_REVIEW_RULES.md regenerated.")
    else:
        print("docs/REPO_REVIEW_RULES.md already up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
