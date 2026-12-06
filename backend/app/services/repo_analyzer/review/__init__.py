"""Rule-based repository review (ADR 0015). Pure functions over the facts, the code graph and a
bounded read of source/configuration files. It never executes anything (no tests, linters,
builds, installs or repository scripts), uses no network and makes no AI call. There is no
overall score: only counts by severity and by category."""

from datetime import datetime
from pathlib import Path

from app.services.repo_analyzer import facts as facts_mod
from app.services.repo_analyzer.review import (
    agent_setup,
    architecture,
    dependencies,
    inventory,
    operations,
    quality,
    scan,
    security,
    verdict,
)
from app.services.repo_analyzer.review import thresholds as T
from app.services.repo_analyzer.review.model import CATEGORIES, SEVERITIES, Context

REVIEW_VERSION = 1
LIMITATIONS = (
    "Static review only: nothing was executed. No tests, linters, builds, installs or "
    "repository scripts were run, so the review reports what exists, not what passes.",
    "Vulnerability lookup not performed. No advisory or CVE data was consulted and nothing "
    "was sent over the network; dependency checks are offline hygiene only.",
    "Call and inheritance edges are matched by name and are approximate. Findings marked "
    "'approximate' are pattern matches or heuristics that a person should verify.",
    "Test coverage is measured by file naming only (presence of a same-named test file). It is "
    "not execution coverage.",
    "Secret checks record the location and type of a match, never its value. Files with "
    "secret-looking names (.env, keys, credentials) are listed by name and were never opened.",
    "Only source and configuration files up to 512 KB are parsed or scanned; larger and binary "
    "files are skipped. Languages without a parser are examined at file level only.",
    "No overall score or grade is given: the counts by severity and category are the result.",
)


def _order(findings: list[dict]) -> list[dict]:
    ranked = sorted(
        findings,
        key=lambda f: (
            SEVERITIES.index(f["severity"]),
            CATEGORIES.index(f["category"]),
            f["rule_id"],
            f["evidence"][0]["path"] if f["evidence"] else "",
            f["title"],
        ),
    )
    for n, f in enumerate(ranked, start=1):
        f["id"] = f"F-{n:03d}"
    return ranked


def summarise(findings: list[dict]) -> dict:
    return {
        "total": len(findings),
        "by_severity": {s: sum(1 for f in findings if f["severity"] == s) for s in SEVERITIES},
        "by_category": {c: sum(1 for f in findings if f["category"] == c) for c in CATEGORIES},
    }


def run_review(
    root: Path,
    facts: dict,
    nodes: list[dict],
    edges: list[dict],
    *,
    graph_ready: bool,
    graph_truncated: dict | None,
    source_kind: str,
    max_files: int,
    max_bytes: int,
    method: dict,
) -> dict:
    """The review of an already-prepared folder. `method` records how AI was (not) used."""
    walked = facts_mod.walk(root, max_files, max_bytes)
    ctx = Context(
        root=root, source_kind=source_kind, facts=facts, files=walked["files"], nodes=nodes,
        edges=edges, graph_ready=graph_ready, graph_truncated=graph_truncated or {},
    )  # fmt: skip
    ctx.sensitive = inventory.find_sensitive(root)
    scan.scan_files(ctx)
    findings = (
        architecture.run(ctx)
        + quality.run(ctx)
        + security.run(ctx)
        + operations.run(ctx)
        + dependencies.run(ctx)
        + agent_setup.run(ctx)
    )
    findings = verdict.annotate(_order(findings))
    limitations = list(LIMITATIONS) + ctx.scan_notes
    if not graph_ready:
        limitations.append(
            "The code map was not available, so structural rules (cycles, hotspots, function "
            "length and complexity, test naming) were not run."
        )
    trunc = graph_truncated or {}
    if any(trunc.get(k) for k in ("files", "symbols", "edges", "time", "walk")):
        limitations.append(
            "The repository exceeded an analysis limit, so only part of it was examined."
        )
    return {
        "version": REVIEW_VERSION,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "summary": summarise(findings),
        "findings": findings,
        # As generated, before any waiver; the API recomputes it with the owner's waivers.
        "verdict": verdict.verdict(findings),
        "limitations": limitations,
        "metrics": {
            "files_walked": len(ctx.files),
            "files_scanned": len(ctx.scans),
            "sensitive_file_names": len(ctx.sensitive),
            **ctx.metrics,
        },
        "thresholds": T.as_dict(),
        "method": method,
        "commentary": None,
    }
