"""Deterministic, rule-based facts about a checked-out repository (no AI, no cost).

The walk never follows symlinks, skips .git and dependency/build folders, never reads
secret-looking files, and bounds the number of files and bytes. Only manifests and a few known
documents are read; source code is never read or stored."""

import json
import os
import re
from collections import Counter
from pathlib import Path

from sqlalchemy.orm import Session

from app.services import privacy
from app.services.files import SKIP_DIRS, is_sensitive
from app.services.repo_analyzer.manifests import manifest_kind, parse_manifest
from app.services.repo_analyzer.safe_read import read_regular

EXTRA_SKIP_DIRS = {
    "vendor", "site-packages", "bower_components", "pods", "out", "obj", "bin", ".gradle",
    ".terraform", ".tox", ".nox", "env", ".eggs", ".dart_tool",
}  # fmt: skip
SKIP = {d.lower() for d in SKIP_DIRS} | EXTRA_SKIP_DIRS
TREE_DEPTH = 2
README_LIMIT = 2000
EXCERPT_LIMIT = 3000
MAX_MANIFESTS = 30
MAX_FACTS_BYTES = 400_000  # the stored facts object is trimmed to this serialised size

LANGUAGES = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript",
    ".cjs": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript", ".go": "Go",
    ".rs": "Rust", ".java": "Java", ".kt": "Kotlin", ".kts": "Kotlin", ".cs": "C#",
    ".rb": "Ruby", ".php": "PHP", ".swift": "Swift", ".c": "C", ".h": "C",
    ".cpp": "C++", ".cc": "C++", ".hpp": "C++", ".scala": "Scala", ".dart": "Dart",
    ".sh": "Shell", ".sql": "SQL", ".html": "HTML", ".css": "CSS", ".scss": "CSS",
    ".vue": "Vue", ".svelte": "Svelte", ".tf": "Terraform", ".lua": "Lua", ".r": "R",
    ".ex": "Elixir", ".exs": "Elixir", ".ipynb": "Jupyter Notebook",
}  # fmt: skip

# dependency name (lower case) -> framework or tool label
DEPENDENCY_LABELS = {
    "next": "Next.js", "react": "React", "vue": "Vue", "svelte": "Svelte", "nuxt": "Nuxt",
    "@angular/core": "Angular", "express": "Express", "@nestjs/core": "NestJS",
    "fastify": "Fastify", "tailwindcss": "Tailwind CSS", "vite": "Vite", "jest": "Jest",
    "vitest": "Vitest", "playwright": "Playwright", "@playwright/test": "Playwright",
    "cypress": "Cypress", "typescript": "TypeScript", "prisma": "Prisma",
    "@tanstack/react-query": "TanStack Query", "electron": "Electron",
    "fastapi": "FastAPI", "django": "Django", "flask": "Flask", "sqlalchemy": "SQLAlchemy",
    "alembic": "Alembic", "pydantic": "Pydantic", "pytest": "pytest", "celery": "Celery",
    "uvicorn": "Uvicorn", "gunicorn": "Gunicorn", "numpy": "NumPy", "pandas": "pandas",
    "torch": "PyTorch", "tensorflow": "TensorFlow", "scikit-learn": "scikit-learn",
    "langchain": "LangChain", "streamlit": "Streamlit", "httpx": "HTTPX",
    "gin-gonic/gin": "Gin", "laravel/framework": "Laravel", "rails": "Ruby on Rails",
    "actix-web": "Actix Web", "tokio": "Tokio", "axum": "Axum", "rocket": "Rocket",
    "org.springframework.boot:spring-boot-starter-web": "Spring Boot",
    "psycopg": "PostgreSQL driver", "psycopg2": "PostgreSQL driver", "redis": "Redis client",
}  # fmt: skip

TOOL_FILES = {
    "makefile": "Make", "uv.lock": "uv", "poetry.lock": "Poetry", "package-lock.json": "npm",
    "pnpm-lock.yaml": "pnpm", "yarn.lock": "Yarn", "bun.lockb": "Bun",
    ".pre-commit-config.yaml": "pre-commit", "tox.ini": "tox", "justfile": "just",
    "dockerfile": "Docker", ".editorconfig": "EditorConfig", "tsconfig.json": "TypeScript",
    "next.config.js": "Next.js", "next.config.mjs": "Next.js", "next.config.ts": "Next.js",
    "vite.config.ts": "Vite", "vite.config.js": "Vite", "tailwind.config.js": "Tailwind CSS",
}  # fmt: skip

ENTRY_NAMES = {
    "main.py", "app.py", "manage.py", "__main__.py", "wsgi.py", "asgi.py", "server.py",
    "index.js", "index.ts", "server.js", "server.ts", "main.js", "main.ts", "app.js",
    "main.go", "main.rs", "program.cs", "main.java", "application.java", "index.php",
}  # fmt: skip
CI_PATTERNS = (
    (re.compile(r"^\.github/workflows/[^/]+\.ya?ml$"), "GitHub Actions"),
    (re.compile(r"^\.gitlab-ci\.yml$"), "GitLab CI"),
    (re.compile(r"^\.circleci/config\.yml$"), "CircleCI"),
    (re.compile(r"^azure-pipelines\.ya?ml$"), "Azure Pipelines"),
    (re.compile(r"^jenkinsfile$", re.I), "Jenkins"),
    (re.compile(r"^\.travis\.yml$"), "Travis CI"),
    (re.compile(r"^bitbucket-pipelines\.yml$"), "Bitbucket Pipelines"),
)
TEST_DIR_NAMES = {"test", "tests", "__tests__", "spec", "specs", "e2e", "cypress"}
TEST_FILE = re.compile(
    r"(^test_.*\.py$|_test\.(py|go)$|\.(test|spec)\.[jt]sx?$|Tests?\.(java|cs)$)"
)
OPENAPI = re.compile(r"(^|/)(openapi|swagger)[\w.\-]*\.(ya?ml|json)$", re.I)
COMPOSE = re.compile(r"(^|/)(docker-)?compose[\w.\-]*\.ya?ml$", re.I)
DOCKERFILE = re.compile(r"(^|/)(Dockerfile[\w.\-]*|[\w.\-]+\.Dockerfile)$")
LICENCE = re.compile(r"^(licen[cs]e|copying)(\.\w+)?$", re.I)
README = re.compile(r"^readme(\.\w+)?$", re.I)
LICENCE_TYPES = (
    ("MIT", "mit license"), ("Apache-2.0", "apache license"),
    ("GPL", "gnu general public license"), ("LGPL", "gnu lesser general public"),
    ("AGPL", "gnu affero"), ("BSD", "redistribution and use in source and binary forms"),
    ("MPL-2.0", "mozilla public license"), ("Unlicense", "this is free and unencumbered"),
)  # fmt: skip


def _read_head(path: Path, limit: int) -> str:
    """The first `limit` characters of a regular, non-link file ('' for anything else)."""
    data = read_regular(path, limit * 4)  # UTF-8 is at most 4 bytes a character
    return "" if data is None else data.decode("utf-8", "replace")[:limit]


def walk(root: Path, max_files: int, max_bytes: int) -> dict:
    """List files (relative path, size) without following symlinks."""
    files: list[tuple[str, int]] = []
    skipped_secret = 0
    skipped_links = 0
    truncated = None
    total_bytes = 0
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        here = Path(dirpath)
        keep = []
        for d in sorted(dirnames):
            if d.lower() in SKIP or d == ".git" or is_sensitive(d):
                continue
            if (here / d).is_symlink():
                skipped_links += 1
                continue
            keep.append(d)
        dirnames[:] = keep
        for name in sorted(filenames):
            full = here / name
            if is_sensitive(name):
                skipped_secret += 1
                continue
            try:
                st = full.lstat()
            except OSError:
                continue
            if full.is_symlink() or not full.is_file():
                skipped_links += 1
                continue
            if len(files) >= max_files:
                truncated = "files"
                break
            if total_bytes + st.st_size > max_bytes:
                truncated = "size"
                break
            total_bytes += st.st_size
            files.append((str(full.relative_to(root)), st.st_size))
        if truncated:
            break
    return {
        "files": files,
        "total_bytes": total_bytes,
        "truncated": truncated,
        "secret_like_files_skipped": skipped_secret,
        "symlinks_skipped": skipped_links,
    }


def tree_summary(files: list[tuple[str, int]]) -> dict:
    """Depth-limited folder summary with recursive file counts."""
    nodes: dict[tuple[str, ...], int] = Counter()
    root_files = []
    for rel, _size in files:
        parts = Path(rel).parts
        if len(parts) == 1:
            root_files.append(parts[0])
        for depth in range(1, min(len(parts), TREE_DEPTH + 1)):
            nodes[parts[:depth]] += 1

    def children(prefix: tuple[str, ...]) -> list[dict]:
        out = []
        for key in sorted(
            k for k in nodes if len(k) == len(prefix) + 1 and k[: len(prefix)] == prefix
        ):
            node = {"path": "/".join(key), "files": nodes[key]}
            if len(key) < TREE_DEPTH:
                kids = children(key)
                if kids:
                    node["children"] = kids
            out.append(node)
        return out

    return {"folders": children(()), "root_files": sorted(root_files)[:60]}


def language_breakdown(files: list[tuple[str, int]]) -> list[dict]:
    count: Counter = Counter()
    size: Counter = Counter()
    for rel, sz in files:
        lang = LANGUAGES.get(Path(rel).suffix.lower())
        if lang:
            count[lang] += 1
            size[lang] += sz
    total = sum(size.values()) or 1
    return [
        {"language": lang, "files": count[lang], "bytes": size[lang],
         "share_percent": round(size[lang] * 100 / total, 1)}
        for lang, _ in sorted(size.items(), key=lambda kv: -kv[1])
    ]  # fmt: skip


def _detect_frameworks(manifests: list[dict]) -> list[str]:
    found = set()
    for m in manifests:
        for dep in m.get("dependencies", []):
            label = DEPENDENCY_LABELS.get(dep["name"].lower())
            if label:
                found.add(label)
        for t in m.get("tools", []):
            found.add(t)
    return sorted(found)


def _enforce_size(facts: dict) -> dict:
    """Trim the largest, least important parts until the serialised facts fit the cap. The
    repository is untrusted, so its size must not decide how large a stored row becomes."""

    def size() -> int:
        return len(json.dumps(facts, default=str))

    if size() <= MAX_FACTS_BYTES:
        return facts
    steps = (
        lambda: [m.update(dependencies=m["dependencies"][:20]) for m in facts["manifests"]],
        lambda: [m.update(dependencies=[]) for m in facts["manifests"]],
        lambda: facts.update(tree={"folders": facts["tree"]["folders"][:20], "root_files": []}),
        lambda: facts.update(manifests=facts["manifests"][:5], readme_excerpt=None),
    )
    for step in steps:
        step()
        facts["trimmed"] = True
        if size() <= MAX_FACTS_BYTES:
            break
    return facts


def analyse(
    root: Path, db: Session, *, max_files: int, max_bytes: int, commit_sha: str | None = None
) -> tuple[dict, dict[str, str]]:
    """Returns (facts, excerpts). Facts are stored; excerpts (redacted manifest text) are only
    used to build the AI prompt."""
    w = walk(root, max_files, max_bytes)
    files: list[tuple[str, int]] = w["files"]
    rels = [r for r, _ in files]

    manifests, excerpts = [], {}
    candidates = sorted(
        (r for r in rels if manifest_kind(Path(r).name)), key=lambda r: r.count("/")
    )
    for rel in candidates[:MAX_MANIFESTS]:
        summary, text = parse_manifest(root / rel, rel)
        manifests.append(summary)
        if text is not None and len(excerpts) < 3:
            excerpts[rel] = privacy.clean(db, text, EXCERPT_LIMIT) or ""

    tools = {TOOL_FILES[Path(r).name.lower()] for r in rels if Path(r).name.lower() in TOOL_FILES}
    ci = sorted({label for r in rels for pat, label in CI_PATTERNS if pat.search(r)})
    dockerfiles = [r for r in rels if DOCKERFILE.search(r)]
    compose = [r for r in rels if COMPOSE.search(r)]
    test_dirs = sorted({p for r in rels for p in Path(r).parts[:-1] if p.lower() in TEST_DIR_NAMES})
    test_files = [r for r in rels if TEST_FILE.search(Path(r).name)]
    entry = [r for r in rels if Path(r).name.lower() in ENTRY_NAMES and r.count("/") <= 3]
    for m in manifests:
        base = str(Path(m["path"]).parent)
        for ep in m.get("entry_points", []):
            entry.append(ep if base == "." else f"{base}/{ep}")
    docs = [
        r
        for r in rels
        if r.lower().endswith((".md", ".rst", ".adoc")) and not README.match(Path(r).name)
    ]

    readme_path = next((r for r in rels if "/" not in r and README.match(r)), None)
    readme_excerpt = None
    if readme_path:
        readme_excerpt = privacy.clean(
            db, _read_head(root / readme_path, README_LIMIT * 2), README_LIMIT
        )
    licence_path = next((r for r in rels if "/" not in r and LICENCE.match(r)), None)
    licence_type = "unknown"
    if licence_path:
        head = _read_head(root / licence_path, 4000).lower()
        licence_type = next((n for n, needle in LICENCE_TYPES if needle in head), "unknown")

    facts = {
        "commit_sha": commit_sha,
        "totals": {"files": len(files), "bytes": w["total_bytes"]},
        "truncated": (
            {
                "reason": w["truncated"],
                "note": "The repository exceeded the analysis limit, so only part was examined.",
            }
            if w["truncated"]
            else None
        ),
        "secret_like_files_skipped": w["secret_like_files_skipped"],
        "symlinks_skipped": w["symlinks_skipped"],
        "tree": tree_summary(files),
        "languages": language_breakdown(files),
        "manifests": manifests,
        "frameworks": _detect_frameworks(manifests),
        "tools": sorted(tools),
        "ci": ci,
        "containers": {"dockerfiles": dockerfiles[:20], "compose_files": compose[:20]},
        "tests": {"folders": test_dirs[:20], "test_file_count": len(test_files)},
        "docs": {
            "readme": readme_path,
            "other_documents": docs[:40],
            "document_count": len(docs),
        },
        "licence": {"file": licence_path, "type": licence_type} if licence_path else None,
        "entry_points": sorted(set(entry))[:20],
        "api_descriptions": [r for r in rels if OPENAPI.search(r)][:10],
        "readme_excerpt": readme_excerpt,
    }
    return _enforce_size(facts), excerpts
