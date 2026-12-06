"""Review documents (ADR 0015): Markdown built from a stored analysis and its review, then
rendered to Word, PDF and PowerPoint by the existing exporter (`services.exports`), or to a
slide deck by the builder below. Generated on demand; nothing is written to disk.

No source code and no secret values appear in a document: findings carry rule text, paths and
line numbers only. AI-written text is always labelled."""

import io
import re
from dataclasses import dataclass, field
from datetime import datetime

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

from app.models.repo_analysis import RepoAnalysis, RepoCodeGraph
from app.services import exports
from app.services.repo_analyzer.review import roadmap
from app.services.repo_analyzer.review import verdict as verdicts
from app.services.repo_analyzer.review.model import CATEGORIES, SEVERITIES

CONFIDENTIAL = "Confidential — describes a private repository"
AI_LABEL = "AI draft — written from names and signatures only; check before relying on it."
MAX_SLIDE_BULLETS = 6
TABLE_ROWS_PER_SLIDE = 6
BULLET_CHARS = 190
EVIDENCE_IN_TABLE = 3
TOP_FINDINGS = 10
SECTION_TITLES = {
    "problem_statement": "Purpose",
    "architecture_high_level": "Architecture — high level",
    "architecture_technical": "Architecture — technical",
    "adoption_integration": "Adoption and integration",
}
SEVERITY_DEFINITIONS = {
    "critical": "Immediate security, data-integrity or reliability concern; fix before release.",
    "high": "Significant functional, architectural, security or operational risk.",
    "medium": "Material maintainability, quality or performance concern.",
    "low": "Minor improvement or technical debt.",
}
CONFIDENCE_DEFINITIONS = {
    "confirmed": "The rule's condition was observed directly (for example a resolved import "
    "cycle or a parse-confirmed construct).",
    "approximate": "A pattern match or heuristic (name-matched edges, text patterns, file names). "
    "A person should verify it.",
}
CATEGORY_LABELS = {c: c.replace("_", " ").capitalize() for c in CATEGORIES}
CATEGORY_LABELS["agent_setup"] = "AI-agent setup"


# ------------------------------------------------------------------ text helpers
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")  # also invalid in Word / PowerPoint XML
_SCHEME = re.compile(r"(?i)\b(https?|ftp|file|javascript|data|mailto):")
_CONTROL_KEEP_LAYOUT = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u2028\u2029]")
_LEADING_MARKDOWN = re.compile(r"^(?:#{1,6}(?=\s|$)|[-+](?=\s|$)|=+$|~{3,}|\d+[.)](?=\s|$))")
ZERO_WIDTH = "\u200b"


def strip_controls(text: str, keep_layout: bool = False) -> str:
    """Replace control characters with a space (tab and newline kept when `keep_layout`)."""
    return (_CONTROL_KEEP_LAYOUT if keep_layout else _CONTROL).sub(" ", text)


def _t(value: object, limit: int | None = None) -> str:
    """Safe inline text for a repository-derived string: no control characters or line breaks,
    no table pipes or emphasis characters, and nothing Markdown could turn into live HTML, a
    link or a heading (`<`, `>`, `[`, `]` and a leading marker are neutralised, and a URL scheme
    is broken so it is not auto-linked). The exporter has no escape syntax, so look-alike
    characters are used instead of backslashes."""
    text = re.sub(r"\s+", " ", strip_controls(str(value if value is not None else ""))).strip()
    text = text.replace("|", "/").replace("`", "'").replace("*", "·")
    text = text.replace("<", "\u2039").replace(">", "\u203a")
    text = text.replace("[", "(").replace("]", ")")
    text = _SCHEME.sub(lambda m: m.group(1) + ZERO_WIDTH + ":", text)
    if _LEADING_MARKDOWN.match(text):
        text = ZERO_WIDTH + text
    return text if not limit or len(text) <= limit else text[: limit - 1] + "…"


def _loc(path: str, line: int | None) -> str:
    return f"{_t(path)}:{line}" if line else _t(path)


def _evidence_cell(f: dict) -> str:
    rows = [f"`{_loc(e['path'], e['line'])}`" for e in f["evidence"][:EVIDENCE_IN_TABLE]]
    more = f.get("occurrences", len(f["evidence"])) - len(rows)
    if more > 0:
        rows.append(f"+{more} more")
    return "; ".join(rows) if rows else "—"


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    if not rows:
        return []
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return lines + [""]


# ------------------------------------------------------------------ the document model
@dataclass
class Slide:
    title: str
    bullets: list[str] = field(default_factory=list)
    table: tuple[list[str], list[list[str]]] | None = None


@dataclass
class ReviewDocument:
    title: str
    subtitle: str
    markdown: str
    slides: list[Slide]
    base_name: str


@dataclass
class _View:
    """Everything a document needs, read from the stored records."""

    row: RepoAnalysis
    review: dict
    graph: RepoCodeGraph | None
    state: dict  # findings (with effect, tier, key, waiver), verdict, comparison (ADR 0019 A)

    @property
    def label(self) -> str:
        return _t(self.row.source_label or self.row.repo, 100)

    @property
    def local(self) -> bool:
        return self.row.source_kind == "local"

    @property
    def facts(self) -> dict:
        return self.row.facts or {}

    @property
    def findings(self) -> list[dict]:
        return self.state["findings"]

    @property
    def verdict(self) -> dict:
        return self.state["verdict"]

    @property
    def comparison(self) -> dict | None:
        return self.state.get("comparison")

    def ai_text(self, key: str) -> str | None:
        section = (self.row.sections or {}).get(key) or {}
        return section.get("text") if section.get("source") == "ai_draft" else None


def _version_line(v: _View) -> str:
    row, git = v.row, (v.facts.get("source") or {}).get("git")
    snapshot = (v.facts.get("source") or {}).get("snapshot_date") or f"{row.created_at:%Y-%m-%d}"
    if row.commit_sha:
        text = f"Commit `{row.commit_sha[:12]}`"
        if v.local and git:
            state = git.get("uncommitted_changes")
            text += {
                True: " — the working tree had uncommitted changes when read",
                False: " — no uncommitted changes when read",
                None: " — uncommitted changes were not checked",
            }[state]
        return text
    return f"No commit available; snapshot taken on {snapshot}"


def _ai_statement(v: _View) -> list[str]:
    method = v.review.get("method", {})
    sources = {k: (s or {}).get("source") for k, s in (v.row.sections or {}).items()}
    used = [SECTION_TITLES.get(k, k) for k, src in sources.items() if src == "ai_draft"]
    commentary = (v.review.get("commentary") or {}).get("source") == "ai_draft"
    if v.local and not v.row.ai_consent:
        return ["AI was **not used** for this run (not allowed). All text is rule-based."]
    mode = {
        "local": "a runtime on this computer",
        "remote": f"the remote service at {_t(method.get('ai_host') or 'an unknown host')}",
        "manual": "copy-and-paste (prompts were shown to the user)",
        "disabled": "no service (the AI assistant was turned off)",
    }.get(method.get("ai_mode", ""), "an unrecorded service")
    if not used and not commentary:
        return [f"AI was allowed ({mode}) but produced no text. All text is rule-based."]
    parts = ", ".join(used + (["reviewer's commentary"] if commentary else []))
    return [f"AI was used via {mode}. AI-drafted text ({parts}) is labelled in this document."]


# ------------------------------------------------------------------ Markdown sections
def _cover(v: _View) -> list[str]:
    row = v.row
    out = [f"# {v.label} — repository review", ""]
    if v.local:
        out += [f"**{CONFIDENTIAL}**", ""]
    out += ["## 1. Cover and scope", ""]
    out += [
        f"- **Repository:** {v.label}",
        "- **Source:** "
        + (
            "Local folder, read in place" if v.local else f"Public GitHub repository, {_t(row.url)}"
        ),
        f"- **Version reviewed:** {_version_line(v)}",
        f"- **Analysis date:** {row.created_at:%d %B %Y}",
        f"- **Review generated:** {datetime.now():%d %B %Y at %H:%M}",
        "- **Nature of this document:** rule-based static review material for a human reviewer. "
        "It is not an acceptance decision.",
        "",
    ]
    purpose = v.ai_text("problem_statement")
    if purpose:
        out += [f"**Purpose** _({AI_LABEL})_", "", _t(purpose, 1500), ""]
    return out


VERDICT_TEXT = {
    "FAIL": "FAIL — an open, non-waivable defect was found",
    "REVIEW_REQUIRED": "REVIEW REQUIRED — a person must decide on the listed items",
    "PASS": "PASS — no open defect or policy finding",
}


def _verdict_line(v: _View) -> str:
    waived = v.verdict["waived"]
    note = f" ({waived} finding(s) waived and excluded)" if waived else ""
    text = VERDICT_TEXT[v.verdict["verdict"]]
    return f"**Verdict: {text}**{note}. It is computed from the rules, not a score."


def _executive(v: _View) -> list[str]:
    s = v.review["summary"]
    out = ["## 2. Executive summary", ""]
    out += [
        f"The review produced **{s['total']} finding(s)**. No overall score or grade is given: "
        "a critical issue must not be averaged away, so the counts below are the result.",
        "",
    ]
    out += [_verdict_line(v), ""]
    out += [f"- Driven by {_t(r['rule_id'])} ({r['id']})" for r in v.verdict["reasons"][:5]]
    out += [""] if v.verdict["reasons"] else []
    out += _table(
        ["Severity", "Findings"],
        [[sev.capitalize(), str(s["by_severity"][sev])] for sev in SEVERITIES],
    )
    out += _table(
        ["Category", "Findings"],
        [[CATEGORY_LABELS[c], str(s["by_category"].get(c, 0))] for c in CATEGORIES],
    )
    top = [f for f in v.findings if f["severity"] in {"critical", "high"}][:5] or v.findings[:5]
    out += ["### Top risks", ""]
    out += [
        f"- **{f['id']} ({f['severity']})** {_t(f['title'])} — `{_loc(*_first(f))}`"
        if f["evidence"]
        else f"- **{f['id']} ({f['severity']})** {_t(f['title'])}"
        for f in top
    ] or ["- No findings."]
    return out + [""]


def _first(f: dict) -> tuple[str, int | None]:
    e = f["evidence"][0]
    return e["path"], e["line"]


def _method(v: _View) -> list[str]:
    out = ["## 3. Method and limitations", "", "### What was checked", ""]
    out += [
        "- Architecture: import cycles, oversized files and classes, fan-in/fan-out hotspots, "
        "orphan modules, entry points, unambiguous layer violations.",
        "- Quality: function length and cyclomatic complexity, file size, TODO/FIXME/HACK "
        "markers, test-to-source coverage by file naming, duplicated symbol names.",
        "- Security hygiene: secret-pattern locations (type and location only), "
        "secret-looking files by name, risky constructs (eval/exec, shell execution, SQL built "
        "by concatenation, disabled TLS verification, permissive CORS, debug mode, 0.0.0.0 binds).",
        "- Operations: CI, container and deployment configuration, README and documents, "
        "licence, logging and health-check indicators, release signals.",
        "- Dependencies (offline): lock files, wildcard and unconstrained versions, "
        "duplicated manifests, declared licences.",
        "",
        "### What was not checked",
        "",
        "- Nothing was executed: no tests, linters, builds, installs or repository scripts.",
        "- Vulnerability lookup not performed: no CVE or advisory data was consulted and "
        "no network request was made.",
        "- Runtime behaviour, test results and execution coverage.",
        "",
        "### AI use",
        "",
    ]
    out += [f"- {line}" for line in _ai_statement(v)]
    out += ["", "### Limitations", ""]
    out += [f"- {_t(x)}" for x in v.review.get("limitations", [])]
    return out + [""]


def _structure_lines(v: _View) -> list[str]:
    folders = v.facts.get("tree", {}).get("folders", [])
    return _table(
        ["Folder", "Files"], [[f"`{_t(f['path'])}`", str(f["files"])] for f in folders[:25]]
    )


def _stack_lines(v: _View) -> list[str]:
    f = v.facts
    out = _table(
        ["Language", "Files", "Share"],
        [
            [_t(x["language"]), str(x["files"]), f"{x['share_percent']}%"]
            for x in f.get("languages", [])[:10]
        ],
    )
    frameworks = ", ".join(map(_t, f.get("frameworks", []))) or "none detected"
    tools = ", ".join(map(_t, f.get("tools", []))) or "none detected"
    ci = ", ".join(map(_t, f.get("ci", []))) or "none found"
    out += [
        f"- **Frameworks and libraries:** {frameworks}",
        f"- **Tools:** {tools}",
        f"- **Continuous integration:** {ci}",
        f"- **Tests:** {f.get('tests', {}).get('test_file_count', 0)} test file(s)",
        "",
    ]
    return out


def _inventory(v: _View) -> list[str]:
    rows = [
        [
            f"`{_t(m['path'])}`", _t(m["type"]), str(m.get("dependency_count", 0)),
            _t(m.get("license") or "not declared"),
        ]
        for m in v.facts.get("manifests", [])
    ]  # fmt: skip
    return _table(["Manifest", "Ecosystem", "Dependencies", "Declared licence"], rows) or [
        "No dependency manifest was found.",
        "",
    ]


def _breakdown(v: _View) -> list[str]:
    out = ["## 4. Repository breakdown", "", "### Structure", ""]
    out += _structure_lines(v) or ["No folders recorded.", ""]
    out += ["### Stack", ""] + _stack_lines(v)
    out += ["### Dependency inventory", ""] + _inventory(v)
    out += [
        "Dependency checks are offline hygiene only; vulnerability lookup not performed.",
        "",
    ]
    return out


def _technical_text(v: _View) -> str:
    f = v.facts
    langs = ", ".join(
        f"{x['language']} ({x['share_percent']}%)" for x in f.get("languages", [])[:5]
    )
    parts = [f"Languages by size: {langs or 'none recognised'}."]
    if f.get("frameworks"):
        parts.append("Frameworks and libraries: " + ", ".join(f["frameworks"][:12]) + ".")
    if v.graph is not None and v.graph.status == "ready":
        st = v.graph.stats
        parts.append(
            f"The code map holds {st.get('nodes', 0)} nodes and {st.get('edges', 0)} edges "
            f"({st.get('approximate_edges', 0)} approximate, name-matched)."
        )
    cont = f.get("containers", {})
    if cont.get("dockerfiles") or cont.get("compose_files"):
        parts.append("Container configuration exists (Dockerfile or compose file).")
    return " ".join(parts)


def _high_level_text(v: _View) -> str:
    f = v.facts
    top = [x["path"] for x in f.get("tree", {}).get("folders", [])[:6]]
    primary = (f.get("languages") or [{}])[0].get("language")
    parts = [f"The repository holds {f.get('totals', {}).get('files', 0)} files"]
    parts[0] += f", mainly {primary}." if primary else "."
    if top:
        parts.append("Top-level folders: " + ", ".join(top) + ".")
    eps = f.get("entry_points", [])
    parts.append(
        "Entry points: " + ", ".join(eps[:5]) + "." if eps else "No entry point was identified."
    )
    return " ".join(parts)


def _architecture(v: _View) -> list[str]:
    out = ["## 5. Architecture", ""]
    for heading, key, fallback in (
        ("High level", "architecture_high_level", _high_level_text(v)),
        ("Technical", "architecture_technical", _technical_text(v)),
    ):
        ai = v.ai_text(key)
        out += [f"### {heading}", ""]
        if ai:
            out += [f"_{AI_LABEL}_", "", _t(ai, 3000), ""]
        out += [
            ("Rule-based summary: " if ai else "") + _t(fallback, 1500),
            "",
        ]
    return out


def _highlights(v: _View) -> list[str]:
    out = ["## 6. Code map highlights", ""]
    metrics = v.review.get("metrics", {})
    spots = metrics.get("hotspots")
    if not spots:
        return out + ["The code map was not available, so no highlights were computed.", ""]
    out += ["### Hotspots (files other files depend on most)", ""]
    out += _table(
        ["File", "Importing files"],
        [[f"`{_t(h['path'])}`", str(h["count"])] for h in spots["fan_in"][:8]],
    ) or ["No file is imported by another resolved file.", ""]
    out += ["### Files that import the most", ""]
    out += _table(
        ["File", "Imports"],
        [[f"`{_t(h['path'])}`", str(h["count"])] for h in spots["fan_out"][:8]],
    )
    out += [f"- **Import cycles found:** {metrics.get('import_cycles', 0)}"]
    eps = v.facts.get("entry_points", [])
    out += [
        "- **Entry points:** " + (", ".join(f"`{_t(e)}`" for e in eps[:8]) or "none identified")
    ]
    return out + [""]


def _findings(v: _View) -> list[str]:
    out = ["## 7. Findings by severity", ""]
    if not v.findings:
        return out + ["No findings were produced by the rules.", ""]
    out += [
        "Evidence lists up to three locations per finding; the full count is shown. "
        "'Approximate' findings are pattern matches or heuristics to verify.",
        "",
    ]
    for sev in SEVERITIES:
        group = [f for f in v.findings if f["severity"] == sev]
        if not group:
            continue
        out += [f"### {sev.capitalize()} ({len(group)})", ""]
        out += _table(
            ["ID", "Category", "Finding", "Evidence (file:line)", "Confidence"],
            [
                [f["id"], CATEGORY_LABELS[f["category"]], _t(f["title"], 140) + _waived_tag(f),
                 _evidence_cell(f), f["confidence"]]
                for f in group
            ],
        )  # fmt: skip
    detail = [f for f in v.findings if f["severity"] in {"critical", "high"}]
    if detail:
        out += ["### Details of critical and high findings", ""]
        for f in detail:
            out += [
                f"- **{f['id']} — {_t(f['title'])}.** {_t(f['explanation'], 600)} "
                f"_Recommendation:_ {_t(f['recommendation'], 400)}"
            ]
        out += [""]
    return out


def _agent_setup(v: _View) -> list[str]:
    """Which agent tooling was found and how far it was evaluated (ADR 0019 B)."""
    out = ["### AI-agent setup", ""]
    info = (v.review.get("metrics") or {}).get("agent_setup")
    if info is None:
        return out + ["This review was generated before the AI-agent setup category existed.", ""]
    if not info.get("tools"):
        return out + ["No AI-agent tooling was detected in the repository.", ""]
    count = sum(1 for f in v.findings if f["category"] == "agent_setup")
    out += [
        f"{count} finding(s) in this category appear in the tables above. Configuration files were "
        "read as text and never executed; no secret value or file body is stored. A tool shown as "
        "'detected, not evaluated' has files that were listed but not judged.",
        "",
    ]
    out += _table(
        ["Tool", "Files", "Evaluation"],
        [[_t(x["label"]), str(x["files"]), _t(x["scope_text"])] for x in info["tools"]],
    )
    return out


def _waived_tag(f: dict) -> str:
    w = f.get("waiver")
    return (
        f" [waived by {_t(w['owner'], 40)} on {w['waived_on']}: {_t(w['reason'], 120)}]"
        if w
        else ""
    )


def _changes(v: _View) -> list[str]:
    c = v.comparison
    if not c:
        return []
    out = [
        "## Changes since the previous review",
        "",
        f"Compared with the review of {_t(c['previous_reviewed_at'][:10])} of the same repository, "
        "matched by rule and file (not by line).",
        "",
    ]
    out += _table(
        ["New", "Fixed", "Still open", "Waived"],
        [[str(len(c[k])) for k in ("new", "fixed", "still_open", "waived")]],
    )
    for key, label in (("new", "New"), ("fixed", "Fixed"), ("waived", "Waived")):
        out += [f"### {label} ({len(c[key])})", ""]
        out += [f"- {_t(f['rule_id'])}: {_t(f['title'], 140)}" for f in c[key][:20]] or ["- None."]
        if len(c[key]) > 20:
            out += [f"- … and {len(c[key]) - 20} more."]
        out += [""]
    return out


def _roadmap(v: _View) -> list[str]:
    out = [
        "## 8. Recommendations — prioritised roadmap",
        "",
        "A proposal for the human reviewer. The grouping is derived by rule from severity and "
        "category (critical findings and high or medium security findings rank higher); "
        "it is not a decision.",
        "",
    ]
    grouped = roadmap.group(v.findings)
    for key, label in roadmap.BUCKETS:
        items = grouped[key]
        out += [f"### {label} ({len(items)})", ""]
        out += [
            f"- **{f['id']}** {_t(f['title'], 140)} — {_t(f['recommendation'], 260)}"
            for f in items[:30]
        ] or ["- Nothing proposed."]
        if len(items) > 30:
            out += [f"- … and {len(items) - 30} more (see the findings tables)."]
        out += [""]
    return out


def _adoption(v: _View) -> list[str]:
    out = ["## 9. Adoption and integration proposals", ""]
    hints = v.row.integration_hints or []
    out += [
        f"- _Rule-based:_ {_t(h['hint'], 300)} (evidence: {_t(h['evidence'], 100)})" for h in hints
    ]
    ai = v.ai_text("adoption_integration")
    if ai:
        out += ["", f"_{AI_LABEL}_", "", _t(ai, 2500)]
    commentary = v.review.get("commentary") or {}
    if commentary.get("source") == "ai_draft":
        out += ["", f"**Reviewer's commentary** _({AI_LABEL} Not a finding.)_", ""]
        out += [_t(commentary["text"], 3000)]
    return out + (["- No rule-based hints apply.", ""] if not hints else [""])


def _appendix(v: _View) -> list[str]:
    m = v.review.get("metrics", {})
    out = ["## Appendix", "", "### A. Metrics", ""]
    rows = [
        ["Files walked", str(m.get("files_walked", 0))],
        ["Files scanned for patterns", str(m.get("files_scanned", 0))],
        ["Secret-looking file names (not opened)", str(m.get("sensitive_file_names", 0))],
        ["Functions measured", str(m.get("functions_measured", "n/a"))],
        ["Longest function (lines)", str(m.get("max_function_lines", "n/a"))],
        ["Highest cyclomatic complexity", str(m.get("max_complexity", "n/a"))],
        ["TODO / FIXME / HACK markers", str(m.get("todo_markers", 0))],
        ["Test files", str(m.get("test_files", "n/a"))],
        ["Source files with a same-named test", f"{m['test_name_ratio']:.0%}"
         if "test_name_ratio" in m else "n/a"],
        ["Import cycles", str(m.get("import_cycles", "n/a"))],
    ]  # fmt: skip
    out += _table(["Metric", "Value"], rows)
    out += ["### B. Thresholds used by the rules", ""]
    out += _table(
        ["Constant", "Value"],
        [[f"`{k}`", str(val)] for k, val in sorted(v.review.get("thresholds", {}).items())],
    )
    out += ["### C. Rating definitions", ""]
    out += _table(
        ["Severity", "Meaning"], [[s.capitalize(), d] for s, d in SEVERITY_DEFINITIONS.items()]
    )
    out += _table(
        ["Confidence", "Meaning"], [[c.capitalize(), d] for c, d in CONFIDENCE_DEFINITIONS.items()]
    )
    out += _table(["Roadmap group", "Meaning"], [
        ["Essential for release", "Critical findings and high-severity security findings."],
        ["Important for release", "Other high findings and medium security findings."],
        ["Desirable", "Other medium findings."],
        ["Post-release improvement", "Low findings."],
    ])  # fmt: skip
    out += ["### D. Dependencies by manifest", ""]
    for man in v.facts.get("manifests", [])[:10]:
        deps = man.get("dependencies", [])[:60]
        if not deps:
            continue
        out += [f"**{_t(man['path'])}** ({man.get('dependency_count', len(deps))} declared)", ""]
        out += _table(
            ["Dependency", "Version constraint", "Dev"],
            [
                [_t(d["name"]), _t(d["version"] or "none"), "yes" if d.get("dev") else "no"]
                for d in deps
            ],
        )
    return out


# ------------------------------------------------------------------ slides
def _theme(v: _View, category: str, extra: list[str]) -> Slide:
    items = [f for f in v.findings if f["category"] == category]
    counts = {s: sum(1 for f in items if f["severity"] == s) for s in SEVERITIES}
    bullets = list(extra)
    bullets.append(
        f"{len(items)} finding(s): " + ", ".join(f"{n} {s}" for s, n in counts.items() if n)
        if items
        else "No findings in this category."
    )
    bullets += [f"{f['id']} ({f['severity']}): {_t(f['title'], 130)}" for f in items[:4]]
    return Slide(f"{CATEGORY_LABELS[category]}", bullets)


def _slides(v: _View) -> list[Slide]:
    f, s = v.facts, v.review["summary"]
    method = [
        f"Source: {'local folder (read in place)' if v.local else 'public GitHub repository'}",
        f"Version: {_version_line(v).replace('`', '')}",
        "Rule-based static review; nothing was executed; no vulnerability lookup performed",
        *_ai_statement(v),
    ]
    langs = ", ".join(f"{x['language']} {x['share_percent']}%" for x in f.get("languages", [])[:4])
    folders = f.get("tree", {}).get("folders", [])
    frameworks = ", ".join(map(_t, f.get("frameworks", [])[:8]))
    slides = [
        Slide("Scope and method", [_t(b, BULLET_CHARS).replace("**", "") for b in method]),
        Slide(
            "Executive summary",
            [
                f"Verdict: {VERDICT_TEXT[v.verdict['verdict']]}",
                f"{s['total']} finding(s); no overall score or grade",
                "By severity: " + ", ".join(f"{s['by_severity'][x]} {x}" for x in SEVERITIES),
                "By category: "
                + ", ".join(
                    f"{s['by_category'].get(c, 0)} {CATEGORY_LABELS[c].lower()}" for c in CATEGORIES
                ),
                *[
                    f"{x['id']} ({x['severity']}): {_t(x['title'], 120)}"
                    for x in v.findings
                    if x["severity"] in {"critical", "high"}
                ][:3],
            ],
        ),
        Slide(
            "Structure",
            [f"{_t(x['path'])}: {x['files']} files" for x in folders[:8]]
            or ["No folders recorded."],
        ),
        Slide(
            "Stack",
            [
                f"Languages: {langs or 'none recognised'}",
                "Frameworks: " + (frameworks or "none detected"),
                "CI: " + (", ".join(f.get("ci", [])) or "none found"),
                f"Manifests: {len(f.get('manifests', []))}; tests: "
                f"{f.get('tests', {}).get('test_file_count', 0)} file(s)",
            ],
        ),
        Slide(
            "Architecture",
            [_t(_high_level_text(v), BULLET_CHARS), _t(_technical_text(v), BULLET_CHARS)]
            + (["High-level text is an AI draft (see the Word document)."]
               if v.ai_text("architecture_high_level") else []),
        ),
        _theme(v, "quality", []),
        _theme(v, "security", ["Secret checks record location and type only"]),
        _theme(v, "operations", []),
        _theme(v, "agent_setup", ["Configuration read as text, never executed"]),
    ]  # fmt: skip
    slides[5].title, slides[6].title, slides[7].title, slides[8].title = (
        "Quality", "Security hygiene", "Operations and delivery readiness", "AI-agent setup"
    )  # fmt: skip
    top = v.findings[:TOP_FINDINGS]
    if top:
        rows = [
            [
                x["id"],
                x["severity"],
                _t(x["title"], 80),
                _t(_loc(*_first(x)), 50) if x["evidence"] else "—",
            ]
            for x in top
        ]
        slides.append(
            Slide("Top findings", table=(["ID", "Severity", "Finding", "Evidence"], rows))
        )
    grouped = roadmap.group(v.findings)
    if v.comparison:
        c = v.comparison
        slides.append(
            Slide(
                "Changes since the previous review",
                [f"{len(c[k])} {label}" for k, label in (
                    ("new", "new"), ("fixed", "fixed"), ("still_open", "still open"),
                    ("waived", "waived"),
                )]
                + [f"New: {_t(f['title'], 110)}" for f in c["new"][:3]],
            )
        )  # fmt: skip
    slides.append(
        Slide(
            "Roadmap (proposal for the reviewer)",
            [
                f"{label}: {len(grouped[key])} finding(s)"
                + (f" — e.g. {_t(grouped[key][0]['title'], 90)}" if grouped[key] else "")
                for key, label in roadmap.BUCKETS
            ],
        )
    )
    slides.append(
        Slide("Limitations", [_t(x, BULLET_CHARS) for x in v.review.get("limitations", [])])
    )
    return slides


# ------------------------------------------------------------------ public API
def build(
    row: RepoAnalysis, graph: RepoCodeGraph | None = None, state: dict | None = None
) -> ReviewDocument:
    """The review document for a finished analysis whose review is ready. `state` is
    `waivers.state(...)` (waivers, verdict, comparison); without it the document shows the
    findings as generated, with no waivers and no comparison."""
    if state is None:
        findings = verdicts.annotate([dict(f) for f in row.review.get("findings", [])])
        for f in findings:
            f["waiver"] = None
        state = {"findings": findings, "verdict": verdicts.verdict(findings), "comparison": None}
    v = _View(row, row.review, graph, state)
    title = f"{v.label} — repository review"
    subtitle = f"Rule-based review · {row.created_at:%d %B %Y}"
    if v.local:
        subtitle += f" · {CONFIDENTIAL}"
    lines = (
        _cover(v) + _executive(v) + _method(v) + _breakdown(v) + _architecture(v)
        + _highlights(v) + _findings(v) + _agent_setup(v) + _changes(v) + _roadmap(v)
        + _adoption(v) + _appendix(v)
    )  # fmt: skip
    slides = _slides(v)
    if v.local:
        slides.append(
            Slide("Confidential", [CONFIDENTIAL, "Share only with people entitled to see it."])
        )
    return ReviewDocument(title, subtitle, "\n".join(lines), slides, f"{v.label}-review")


# ------------------------------------------------------------------ PowerPoint deck
def _deck(doc: ReviewDocument) -> bytes:
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    brand, muted = RGBColor(*exports.BRAND), RGBColor(*exports.MUTED)
    width = prs.slide_width - Inches(1.4)

    def frame(slide, heading: str):
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.12))
        bar.fill.solid()
        bar.fill.fore_color.rgb = brand
        bar.line.fill.background()
        slide.shapes.title.text = heading
        t = slide.shapes.title
        t.left, t.top, t.width, t.height = Inches(0.7), Inches(0.4), width, Inches(1.0)
        for r in t.text_frame.paragraphs[0].runs:
            r.font.name, r.font.size, r.font.bold, r.font.color.rgb = (
                exports.FONT,
                Pt(30),
                True,
                brand,
            )
        t.text_frame.paragraphs[0].alignment = 1

    s0 = prs.slides.add_slide(prs.slide_layouts[0])
    frame(s0, doc.title)
    s0.shapes.title.top, s0.shapes.title.height = Inches(2.3), Inches(1.6)
    s0.placeholders[1].text = doc.subtitle
    ph = s0.placeholders[1]
    ph.left, ph.top, ph.width, ph.height = Inches(0.7), Inches(4.0), width, Inches(1.2)
    for r in ph.text_frame.paragraphs[0].runs:
        r.font.name, r.font.size, r.font.color.rgb = exports.FONT, Pt(18), muted

    def bullets_slide(heading: str, bullets: list[str]) -> None:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        frame(slide, heading)
        body = slide.placeholders[1]
        body.left, body.top, body.width, body.height = Inches(0.7), Inches(1.6), width, Inches(5.4)
        tf = body.text_frame
        tf.clear()
        for i, text in enumerate(bullets):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            r = p.add_run()
            r.text = _t(text, BULLET_CHARS)
            r.font.size, r.font.name = Pt(20), exports.FONT

    def table_slide(heading: str, header: list[str], rows: list[list[str]]) -> None:
        slide = prs.slides.add_slide(prs.slide_layouts[5])
        frame(slide, heading)
        shape = slide.shapes.add_table(
            len(rows) + 1,
            len(header),
            Inches(0.7),
            Inches(1.6),
            width,
            Inches(0.5) * (len(rows) + 1),
        )
        for j, h in enumerate(header):
            shape.table.cell(0, j).text = h
        for i, row in enumerate(rows, start=1):
            for j, cell in enumerate(row):
                shape.table.cell(i, j).text = cell
        for r_ in shape.table.rows:
            for c in r_.cells:
                for p in c.text_frame.paragraphs:
                    for run in p.runs:
                        run.font.size, run.font.name = Pt(13), exports.FONT

    for sl in doc.slides:
        if sl.table:
            header, rows = sl.table
            chunks = [
                rows[i : i + TABLE_ROWS_PER_SLIDE]
                for i in range(0, len(rows), TABLE_ROWS_PER_SLIDE)
            ]
            for n, chunk in enumerate(chunks):
                table_slide(
                    sl.title + (f" ({n + 1}/{len(chunks)})" if len(chunks) > 1 else ""),
                    header,
                    chunk,
                )
            continue
        items = sl.bullets or ["None recorded."]
        chunks = [items[i : i + MAX_SLIDE_BULLETS] for i in range(0, len(items), MAX_SLIDE_BULLETS)]
        for n, chunk in enumerate(chunks):
            bullets_slide(sl.title + (f" (continued {n + 1}/{len(chunks)})" if n else ""), chunk)
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


FORMATS = ("docx", "pptx", "md", "pdf")
MIME = {**exports.MIME, "md": "text/markdown; charset=utf-8"}


def render(fmt: str, doc: ReviewDocument, privacy_filter=lambda text: text) -> bytes:
    """`privacy_filter` is the privacy filter applied to every piece of text (names masked, secrets
    redacted) before it reaches a file."""

    def clean(text: str) -> str:  # every string also loses control characters
        return strip_controls(privacy_filter(text), keep_layout=True)

    md = clean(doc.markdown)
    if fmt == "md":
        return (
            f"# {clean(doc.title)}\n\n_{clean(doc.subtitle)}_\n\n" + md.split("\n", 1)[1]
        ).encode()
    if fmt == "pptx":
        cleaned = ReviewDocument(
            clean(doc.title), clean(doc.subtitle), md,
            [
                Slide(
                    clean(s.title), [clean(b) for b in s.bullets],
                    (s.table[0], [[clean(c) for c in r] for r in s.table[1]]) if s.table else None,
                )
                for s in doc.slides
            ],
            doc.base_name,
        )  # fmt: skip
        return _deck(cleaned)
    return exports.render(fmt, clean(doc.title), md, clean(doc.subtitle))
