# ruff: noqa: E501  (template wording and rule text are one sentence per line)
"""Stack detection and the conventions a project already has (ADR 0020, section 5). Pure functions
over the review's facts and the list of relative file paths; nothing is read from disk. Labels
and commands come from fixed tables, never from project text, so they are safe to put in
documents. Languages without a table get generic guidance and the result says so."""

import re
from collections import Counter
from pathlib import PurePosixPath

NON_CODE = {"HTML", "CSS", "Shell", "SQL", "Jupyter Notebook", "Terraform", "R", "Lua"}
FRAMEWORK_PRIORITY = (
    "Next.js", "NestJS", "Angular", "Nuxt", "Vue", "Svelte", "React", "Express", "Fastify",
    "FastAPI", "Django", "Flask", "Spring Boot", "Laravel", "Ruby on Rails", "Axum", "Actix Web",
    "Rocket", "Gin", "Streamlit",
)  # fmt: skip
# language -> fixed guidance; a language missing here is "generic"
COMMANDS = {
    "Python": {"test": "python -m pytest", "lint": "ruff check .", "format": "ruff format ."},
    "TypeScript": {"test": "npm test", "lint": "npx eslint .", "format": "npx prettier --write ."},
    "JavaScript": {"test": "npm test", "lint": "npx eslint .", "format": "npx prettier --write ."},
    "Go": {"test": "go test ./...", "lint": "go vet ./...", "format": "gofmt -l ."},
    "Rust": {"test": "cargo test", "lint": "cargo clippy", "format": "cargo fmt --check"},
    "Java": {"test": "mvn test", "lint": "mvn verify", "format": "mvn spotless:check"},
}  # fmt: skip
GENERIC_COMMANDS = {
    "test": "the project's own test command",
    "lint": "the project's own lint command",
    "format": "the project's own format command",
}
STANDARD_FOLDERS = {
    "Python": ("src", "app", "tests", "docs", "scripts"),
    "TypeScript": ("src", "tests", "docs", "scripts", "public"),
    "JavaScript": ("src", "tests", "docs", "scripts", "public"),
    "Go": ("cmd", "internal", "pkg", "docs", "scripts"),
    "Rust": ("src", "tests", "benches", "examples", "docs"),
    "Java": ("src", "docs", "scripts"),
}  # fmt: skip
LINT_FILES = (
    (re.compile(r"^(ruff|\.ruff)\.toml$"), "lint", "ruff"),
    (re.compile(r"^\.flake8$"), "lint", "flake8"),
    (re.compile(r"^\.pylintrc$"), "lint", "pylint"),
    (re.compile(r"^eslint\.config\.\w+$|^\.eslintrc(\.\w+)?$"), "lint", "ESLint"),
    (re.compile(r"^biome\.jsonc?$"), "both", "Biome"),
    (re.compile(r"^\.golangci\.ya?ml$"), "lint", "golangci-lint"),
    (re.compile(r"^clippy\.toml$|^\.clippy\.toml$"), "lint", "Clippy"),
    (re.compile(r"^checkstyle\.xml$"), "lint", "Checkstyle"),
    (re.compile(r"^\.prettierrc(\.\w+)?$|^prettier\.config\.\w+$"), "format", "Prettier"),
    (re.compile(r"^\.?rustfmt\.toml$"), "format", "rustfmt"),
    (re.compile(r"^\.style\.yapf$"), "format", "yapf"),
)  # fmt: skip
LINT_DEPENDENCIES = {
    "eslint": ("lint", "ESLint"), "prettier": ("format", "Prettier"), "@biomejs/biome": ("both", "Biome"),
    "ruff": ("both", "ruff"), "black": ("format", "Black"), "flake8": ("lint", "flake8"),
    "pylint": ("lint", "pylint"), "isort": ("format", "isort"), "mypy": ("lint", "mypy"),
}  # fmt: skip
# End-to-end tools (Playwright, Cypress) are not listed: they do not replace a unit-test runner.
TEST_DEPENDENCIES = (
    ("vitest", "Vitest"), ("jest", "Jest"), ("mocha", "Mocha"), ("pytest", "pytest"),
)  # fmt: skip
AGENT_FILES = ("claude.md", "agents.md", ".cursorrules", "gemini.md")


def _names(files: list[str]) -> set[str]:
    return {PurePosixPath(f).name.lower() for f in files}


def _root_names(files: list[str]) -> set[str]:
    return {f.lower() for f in files if "/" not in f}


def _dependency_names(facts: dict) -> set[str]:
    return {
        d.get("name", "").lower()
        for m in facts.get("manifests") or []
        for d in m.get("dependencies") or []
    }


def _manifest_tools(facts: dict) -> set[str]:
    return {t.lower() for m in facts.get("manifests") or [] for t in m.get("tools") or []}


def primary_language(facts: dict) -> str | None:
    langs = [x for x in facts.get("languages") or [] if x.get("language") not in NON_CODE]
    return langs[0]["language"] if langs else None


def _package_manager(language: str | None, facts: dict, names: set[str]) -> str | None:
    tools = _manifest_tools(facts)
    if language == "Python":
        if "uv.lock" in names or "uv" in tools:
            return "uv"
        if "poetry.lock" in names or "poetry" in tools:
            return "Poetry"
        if "pipfile" in names:
            return "Pipenv"
        if any(re.match(r"requirements[\w.\-]*\.txt$", n) for n in names):
            return "pip"
        return "pip" if "pyproject.toml" in names else None
    if language in ("TypeScript", "JavaScript"):
        for lock, label in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "Yarn"), ("bun.lockb", "Bun"),
                            ("package-lock.json", "npm")):  # fmt: skip
            if lock in names:
                return label
        return "npm" if "package.json" in names else None
    return {
        "Go": "Go modules" if "go.mod" in names else None,
        "Rust": "Cargo" if "cargo.toml" in names else None,
        "Java": "Maven" if "pom.xml" in names else "Gradle" if names & {"build.gradle", "build.gradle.kts"} else None,
    }.get(language or "")  # fmt: skip


def _test_runner(language: str | None, facts: dict, names: set[str]) -> str | None:
    deps = _dependency_names(facts) | _manifest_tools(facts)
    for needle, label in TEST_DEPENDENCIES:
        if needle in deps:
            return label
    if any(d.startswith("junit") for d in deps):
        return "JUnit"
    if language == "Python" and ({"conftest.py", "pytest.ini"} & names):
        return "pytest"
    has_tests = bool((facts.get("tests") or {}).get("test_file_count"))
    if language == "Python" and has_tests:
        return "unittest"
    if language == "Go" and has_tests:
        return "go test"
    if language == "Rust" and "cargo.toml" in names:
        return "cargo test"
    return None


def _lint_and_format(files: list[str], facts: dict) -> tuple[list[str], list[str]]:
    lint: set[str] = set()
    fmt: set[str] = set()
    for name in _names(files):
        for pattern, role, label in LINT_FILES:
            if pattern.match(name):
                (lint if role in ("lint", "both") else fmt).add(label)
                if role == "both":
                    fmt.add(label)
    for dep in _dependency_names(facts) | _manifest_tools(facts):
        if dep in LINT_DEPENDENCIES:
            role, label = LINT_DEPENDENCIES[dep]
            if role in ("lint", "both"):
                lint.add(label)
            if role in ("format", "both"):
                fmt.add(label)
    return sorted(lint), sorted(fmt)


def detect_stack(facts: dict, files: list[str]) -> dict:
    """Language, framework, test runner, package manager and the lint/format tools found."""
    language = primary_language(facts)
    names = _names(files)
    found_frameworks = set(facts.get("frameworks") or [])
    frameworks = [f for f in FRAMEWORK_PRIORITY if f in found_frameworks]
    lint, fmt = _lint_and_format(files, facts)
    supported = language in COMMANDS
    commands = dict(COMMANDS.get(language or "", GENERIC_COMMANDS))
    pm = _package_manager(language, facts, names)
    if language == "Python" and pm == "uv":
        commands["test"] = "uv run pytest"
        commands["lint"] = "uv run ruff check ."
        commands["format"] = "uv run ruff format ."
    elif language in ("TypeScript", "JavaScript") and pm in ("pnpm", "Yarn", "Bun"):
        commands["test"] = f"{pm.lower()} test"
    if language == "Java" and pm == "Gradle":
        commands.update(
            test="./gradlew test", lint="./gradlew check", format="./gradlew spotlessCheck"
        )
    languages = [
        x["language"] for x in (facts.get("languages") or []) if x["language"] not in NON_CODE
    ][:3]
    return {
        "language": language,
        "languages": languages,
        "frameworks": frameworks[:3],
        "test_runner": _test_runner(language, facts, names),
        "package_manager": pm,
        "lint_tools": lint,
        "format_tools": fmt,
        "commands": commands,
        "supported": supported,
        "note": None if supported or language is None else (
            "This language has no tailored guidance yet; generic guidance is used."
        ),
    }  # fmt: skip


def detect_conventions(facts: dict, files: list[str]) -> list[dict]:
    """What the project already has. Each item is {id, label, detail}; all are preserved."""
    root = _root_names(files)
    names = _names(files)
    lowered = [f.lower() for f in files]
    items: list[dict] = []

    def add(item_id: str, label: str, detail: str) -> None:
        items.append({"id": item_id, "label": label, "detail": detail})

    docs = facts.get("docs") or {}
    if docs.get("readme"):
        add("readme", "README", docs["readme"])
    if any(
        n.startswith("contributing")
        for n in root | {n for n in names if n.startswith("contributing")}
    ):
        add("contributing", "Contribution guide", "CONTRIBUTING")
    if facts.get("licence"):
        add("licence", "Licence", (facts["licence"] or {}).get("file") or "licence file")
    if ".editorconfig" in root:
        add("editorconfig", "EditorConfig", ".editorconfig")
    if ".gitignore" in root:
        add("gitignore", ".gitignore", ".gitignore")
    if facts.get("ci"):
        add("ci", "Continuous integration", ", ".join(facts["ci"]))
    tests = facts.get("tests") or {}
    if tests.get("test_file_count") or tests.get("folders"):
        add("tests", "Tests", f"{tests.get('test_file_count', 0)} test file(s)")
    stack = detect_stack(facts, files)
    for tool in stack["lint_tools"]:
        add("lint:" + tool, "Linting", tool)
    for tool in stack["format_tools"]:
        if tool not in stack["lint_tools"]:
            add("format:" + tool, "Formatting", tool)
    for label in facts.get("tools") or []:
        if label in ("Make", "just", "pre-commit", "Docker", "tox"):
            add("tool:" + label, "Task or tooling file", label)
    present_agent = sorted(f for f in files if "/" not in f and f.lower() in AGENT_FILES)
    if any(f.startswith(".claude/") for f in lowered):
        present_agent.append(".claude/")
    if any(f.startswith(".github/copilot-instructions") for f in lowered):
        present_agent.append(".github/copilot-instructions.md")
    if present_agent:
        add("agent_files", "Agent instruction files", ", ".join(present_agent))
    if docs.get("document_count"):
        add("docs", "Documents", f"{docs['document_count']} document(s)")
    if stack["package_manager"]:
        add("package_manager", "Package manager", stack["package_manager"])
    return items


def root_python_files(files: list[str]) -> int:
    skip = {"setup.py", "conftest.py", "manage.py", "noxfile.py", "fabfile.py"}
    return sum(1 for f in files if "/" not in f and f.endswith(".py") and f not in skip)


def root_source_files(files: list[str], suffixes: tuple[str, ...]) -> int:
    return sum(1 for f in files if "/" not in f and f.endswith(suffixes) and ".config." not in f)


def file_counts(files: list[str]) -> Counter:
    return Counter(f.split("/", 1)[0] for f in files if "/" in f)
