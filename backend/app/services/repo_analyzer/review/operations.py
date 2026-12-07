"""Operations and delivery-readiness rules: CI, container/deployment configuration, README and
documentation, licence, logging and health-check indicators, release and versioning signals."""

import re
from pathlib import PurePosixPath

from app.services.repo_analyzer.review import thresholds as T
from app.services.repo_analyzer.review.agent_graph import AGENT_DIRS
from app.services.repo_analyzer.review.model import Context, finding, is_test_path

CATEGORY = "operations"
DEPLOY_NAMES = {
    "procfile", "serverless.yml", "serverless.yaml", "fly.toml", "vercel.json", "netlify.toml",
    "app.yaml", "render.yaml", "railway.json", "skaffold.yaml", "chart.yaml", "kustomization.yaml",
}  # fmt: skip
DEPLOY_DIRS = {"k8s", "kubernetes", "helm", "charts", "deploy", "deployment"}
RELEASE_FILE = re.compile(r"^(changelog|changes|history|releases?|news)(\.\w+)?$", re.I)


def deployment_files(ctx: Context) -> list[str]:
    out = list(ctx.facts.get("containers", {}).get("dockerfiles", []))
    out += ctx.facts.get("containers", {}).get("compose_files", [])
    for rel, _size in ctx.files:
        p = PurePosixPath(rel)
        if p.name.lower() in DEPLOY_NAMES or p.suffix == ".tf":
            out.append(rel)
        elif any(part.lower() in DEPLOY_DIRS for part in p.parts[:-1]) and not (
            set(p.parts[:-1]) & AGENT_DIRS
        ):  # a skill named "deploy" under .claude/ is agent setup, not deployment configuration
            out.append(rel)
    return sorted(set(out))


def release_signals(ctx: Context) -> dict:
    root_files = [r for r, _ in ctx.files if "/" not in r]
    return {
        "changelog": next((r for r in root_files if RELEASE_FILE.match(r)), None),
        "manifest_version": any(m.get("version") for m in ctx.facts.get("manifests", [])),
    }


def signals(ctx: Context) -> dict:
    sizes = dict(ctx.files)
    readme = ctx.facts.get("docs", {}).get("readme")
    sources = [p for p in ctx.scans if not is_test_path(p) and p in ctx.file_nodes()]
    return {
        "ci": ctx.facts.get("ci", []),
        "deployment_files": deployment_files(ctx)[:20],
        "readme": readme,
        "readme_bytes": sizes.get(readme) if readme else None,
        "document_count": ctx.facts.get("docs", {}).get("document_count", 0),
        "licence": ctx.facts.get("licence"),
        "logging_files": sum(1 for p in sources if ctx.scans[p].logging),
        "health_indicator_files": sum(1 for sc in ctx.scans.values() if sc.health),
        "release": release_signals(ctx),
        "source_files_scanned": len(sources),
    }


def run(ctx: Context) -> list[dict]:
    f = ctx.facts
    sig = signals(ctx)
    ctx.metrics["signals"] = sig
    out: list[dict] = []
    if not f.get("ci"):
        out.append(
            finding(
                "operations.no_ci",
                CATEGORY,
                "medium",
                "No continuous-integration configuration",
                "No CI workflow (GitHub Actions, GitLab CI, CircleCI, Azure Pipelines, Jenkins…) "
                "was found, so nothing runs the checks automatically on each change. A CI "
                "service configured outside the repository would not be seen.",
                "Add a pipeline that runs the tests and linters on every change.",
                [],
                confidence="approximate",
            )
        )
    if not sig["deployment_files"]:
        out.append(
            finding(
                "operations.no_deployment_config",
                CATEGORY,
                "low",
                "No container or deployment configuration",
                "No Dockerfile, compose file, Kubernetes/Helm, Terraform or platform "
                "descriptor was found, so how the software is deployed is not described.",
                "Describe or script the deployment (a Dockerfile or the platform's descriptor).",
                [],
                confidence="approximate",
            )
        )
    readme = sig["readme"]
    if not readme:
        out.append(
            finding(
                "operations.no_readme",
                CATEGORY,
                "medium",
                "No README at the repository root",
                "A README is the first thing a new reader or operator looks for.",
                "Add a README: purpose, setup, how to run and test, and where the docs are.",
                [],
            )
        )
    elif (sig["readme_bytes"] or 0) < T.README_MIN_BYTES:
        out.append(
            finding(
                "operations.thin_readme",
                CATEGORY,
                "low",
                f"README is very short ({sig['readme_bytes'] or 0} bytes)",
                f"A README under {T.README_MIN_BYTES} bytes rarely covers setup, running and "
                "testing.",
                "Extend it with setup, run and test instructions.",
                [(readme, None)],
            )
        )
    if not sig["document_count"] and not any(p.lower().startswith("docs/") for p, _ in ctx.files):
        out.append(
            finding(
                "operations.no_docs",
                CATEGORY,
                "low",
                "No documentation beyond the README",
                "No docs folder or other Markdown/reStructuredText documents were found.",
                "Document the architecture, configuration and operations as the project grows.",
                [],
                confidence="approximate",
            )
        )
    if not f.get("licence"):
        out.append(
            finding(
                "operations.no_licence",
                CATEGORY,
                "medium",
                "No licence file",
                "Without a licence the terms of use and redistribution are undefined.",
                "Add a LICENSE file that states the intended terms (or mark the repository "
                "as proprietary).",
                [],
            )
        )
    elif f["licence"].get("type") == "unknown":
        out.append(
            finding(
                "operations.unrecognised_licence",
                CATEGORY,
                "low",
                "Licence text not recognised",
                "A licence file exists but its text did not match a common licence.",
                "Confirm the intended licence and state its SPDX identifier.",
                [(f["licence"]["file"], None)],
                confidence="approximate",
            )
        )
    enough = sig["source_files_scanned"] >= T.LOGGING_MIN_SOURCE_FILES
    if enough and not sig["logging_files"]:
        out.append(
            finding(
                "operations.no_logging",
                CATEGORY,
                "low",
                "No logging indicators found",
                "None of the source files uses a recognised logging facility, so diagnosing "
                "problems in operation may be hard.",
                "Add structured logging at service boundaries and failures.",
                [],
                confidence="approximate",
            )
        )
    service = bool(sig["deployment_files"]) or any(
        n.get("route") for n in ctx.nodes if n["kind"] in {"function", "method"}
    )
    if enough and service and not sig["health_indicator_files"]:
        out.append(
            finding(
                "operations.no_health_check",
                CATEGORY,
                "low",
                "No health-check indicator",
                "The repository looks like a service, but no health or readiness endpoint, "
                "or container HEALTHCHECK, was found.",
                "Expose a health endpoint and use it in the deployment configuration.",
                [],
                confidence="approximate",
            )
        )
    rel = sig["release"]
    if not rel["changelog"] and not rel["manifest_version"]:
        out.append(
            finding(
                "operations.no_release_signals",
                CATEGORY,
                "low",
                "No release or versioning signals",
                "No changelog file and no version in any manifest were found, so releases "
                "cannot be told apart. Git tags are not examined.",
                "Version the software and keep a changelog.",
                [],
                confidence="approximate",
            )
        )
    return out
