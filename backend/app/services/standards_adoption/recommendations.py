# ruff: noqa: E501  (template wording and rule text are one sentence per line)
"""Deterministic recommendation rules (ADR 0020, section 2 step 3). No AI. A recommendation is
made only for a gap actually found, from the review findings and the project's facts. Text is
fixed wording plus counts; commands come from the stack tables, never from project text.

Each recommendation: id (stable), title, reason, finding_rule_ids (rules of the review that
support it), effort (S/M/L), risk (low/medium/high), plan_step (what to do, how to verify,
suggested commit message), default_selected, advice_only (an owner action: the agent is told not
to do it), phase (the order of the plan) and category."""

from app.services.repo_analyzer.review.rules import RULES
from app.services.standards_adoption import stack as stack_mod

PHASES = ("owner", "baseline", "tooling", "structure")
PHASE_LABEL = {
    "owner": "Owner actions (the agent must not do these)",
    "baseline": "Protect behaviour first",
    "tooling": "Tooling, documents and hygiene",
    "structure": "Restructure in small steps",
}
EFFORTS = ("S", "M", "L")
RISKS = ("low", "medium", "high")
PLAN_ORDER = (
    "std.remove_committed_secret_files", "std.rotate_exposed_secrets", "std.add_licence",
    "std.tests_baseline", "std.test_naming", "std.lint_format", "std.editorconfig", "std.gitignore",
    "std.pin_dependencies", "std.ci", "std.readme", "std.contributing", "std.fix_agent_setup",
    "std.break_import_cycles", "std.split_long_functions", "std.split_large_files",
    "std.standard_layout",
)  # fmt: skip


class _Gaps:
    """What the review found, by rule id."""

    def __init__(self, findings: list[dict]):
        self.by_rule: dict[str, list[dict]] = {}
        for f in findings:
            self.by_rule.setdefault(f["rule_id"], []).append(f)

    def has(self, *rules: str) -> bool:
        return any(r in self.by_rule for r in rules)

    def present(self, *rules: str) -> list[str]:
        return [r for r in rules if r in self.by_rule]

    def count(self, *rules: str) -> int:
        return sum(
            max(f.get("occurrences") or 0, len(f.get("evidence") or []), 1)
            for r in rules
            for f in self.by_rule.get(r, [])
        )

    def agent_problems(self) -> list[str]:
        return sorted(
            {
                f["rule_id"]
                for fs in self.by_rule.values()
                for f in fs
                if f["category"] == "agent_setup" and f.get("effect") in ("defect", "policy")
            }
        )


def _rec(
    rec_id: str, title: str, reason: str, rules: list[str], effort: str, risk: str, *,
    default: bool, category: str, phase: str, action: str, verify: str, commit: str,
    advice_only: bool = False,
) -> dict:  # fmt: skip
    assert effort in EFFORTS and risk in RISKS and phase in PHASES
    assert all(r in RULES for r in rules), "a recommendation may cite only rules in the registry"
    return {
        "id": rec_id,
        "title": title,
        "reason": reason,
        "finding_rule_ids": rules,
        "effort": effort,
        "risk": risk,
        "default_selected": default,
        "advice_only": advice_only,
        "category": category,
        "phase": phase,
        "plan_step": {"action": action, "verify": verify, "commit_message": commit},
    }


def _has_code(facts: dict) -> bool:
    return stack_mod.primary_language(facts) is not None


def _root_has(files: list[str], *names: str) -> bool:
    wanted = {n.lower() for n in names}
    return any("/" not in f and f.lower() in wanted for f in files)


def _tests(g: _Gaps, facts: dict, st: dict) -> list[dict]:
    tests = facts.get("tests") or {}
    out = []
    if _has_code(facts) and not tests.get("test_file_count") and not tests.get("folders"):
        runner = st["test_runner"] or "the standard runner for this stack"
        out.append(_rec(
            "std.tests_baseline", "Add a test baseline",
            "No test files or test folders were found, so changes cannot be checked.",
            g.present("quality.no_tests"), "M", "low", default=True, category="tests", phase="baseline",
            action=f"Add {runner} if absent and write a small set of tests that pin the current behaviour of the main paths (characterisation tests). Do not change production code in this step.",
            verify=f"Run `{st['commands']['test']}`; the new tests pass.",
            commit="test: add a baseline that pins current behaviour",
        ))  # fmt: skip
    elif g.has("quality.low_test_naming_coverage"):
        out.append(_rec(
            "std.test_naming", "Add tests for source files without one",
            "Few source files have a same-named test file (a naming measure, not execution coverage).",
            ["quality.low_test_naming_coverage"], "M", "low", default=False, category="tests",
            phase="baseline",
            action="Add a test file beside each important module that has none, starting with the files other files import most. Do not change production code in this step.",
            verify=f"Run `{st['commands']['test']}`; the new tests pass.",
            commit="test: cover modules that had no tests",
        ))  # fmt: skip
    return out


def _tooling(g: _Gaps, facts: dict, files: list[str], st: dict) -> list[dict]:
    out = []
    code = _has_code(facts)
    if code and st["supported"] and not (st["lint_tools"] and st["format_tools"]):
        missing = " and ".join(
            m
            for m, have in (("a linter", st["lint_tools"]), ("a formatter", st["format_tools"]))
            if not have
        )
        out.append(_rec(
            "std.lint_format", f"Add {missing} with one command each",
            f"No {missing} was detected for this stack.", [], "S", "low", default=True,
            category="tooling", phase="tooling",
            action=f"Add {missing} using the stack's usual tool, with configuration in the project root, and record the commands in the README: lint `{st['commands']['lint']}`, format `{st['commands']['format']}`. Run the formatter once in its own commit so later diffs stay small.",
            verify=f"Run `{st['commands']['lint']}` and the test command; both succeed.",
            commit="chore: add lint and format commands",
        ))  # fmt: skip
    if code and not _root_has(files, ".editorconfig"):
        out.append(_rec(
            "std.editorconfig", "Add an .editorconfig",
            "There is no .editorconfig, so editors may disagree on indentation and line endings.",
            [], "S", "low", default=True, category="tooling", phase="tooling",
            action="Add a minimal .editorconfig (UTF-8, LF line endings, final newline, indentation that matches the existing code).",
            verify="Open a file in an editor that reads EditorConfig; the settings apply. The tests still pass.",
            commit="chore: add .editorconfig",
        ))  # fmt: skip
    if code and not _root_has(files, ".gitignore"):
        out.append(_rec(
            "std.gitignore", "Add a .gitignore", "There is no .gitignore at the project root.", [],
            "S", "low", default=True, category="tooling", phase="tooling",
            action="Add a .gitignore for this stack (dependency folders, build output, virtual environments, editor files, .env files).",
            verify="Run `git status`; no generated or dependency files are listed as untracked.",
            commit="chore: add .gitignore",
        ))  # fmt: skip
    if code and (g.has("operations.no_ci") or not facts.get("ci")):
        out.append(_rec(
            "std.ci", "Add continuous integration",
            "No CI configuration was found, so tests and checks run only when someone remembers.",
            g.present("operations.no_ci"), "M", "low", default=True, category="tooling",
            phase="tooling",
            action=f"Add a CI workflow for the project's host that installs dependencies from the lock file and runs the lint command `{st['commands']['lint']}` and the test command `{st['commands']['test']}` on every push and pull request.",
            verify="The workflow passes on a pull request.",
            commit="ci: run lint and tests on every push",
        ))  # fmt: skip
    return out


def _documents(g: _Gaps, facts: dict, files: list[str]) -> list[dict]:
    out = []
    if g.has("operations.no_readme", "operations.thin_readme"):
        out.append(_rec(
            "std.readme", "Write or extend the README",
            "The README is missing or very short.",
            g.present("operations.no_readme", "operations.thin_readme"), "S", "low", default=True,
            category="docs", phase="tooling",
            action="Describe what the project is, how to install and run it, how to run the tests and lint, and where the documents are. State only what you have checked.",
            verify="Follow the README from a clean checkout; every command works.",
            commit="docs: write the README",
        ))  # fmt: skip
    has_guide = any(
        f.lower().startswith("contributing") or f.lower().endswith("/contributing.md")
        for f in files
    )
    if _has_code(facts) and not has_guide:
        out.append(_rec(
            "std.contributing", "Add a contribution guide",
            "There is no CONTRIBUTING file for people who join or review changes.", [], "S", "low",
            default=True, category="docs", phase="tooling",
            action="Add CONTRIBUTING.md that points to engineering-standards/collaboration.md and states the project's own branch, commit and review rules.",
            verify="The file exists and its links resolve.", commit="docs: add contribution guide",
        ))  # fmt: skip
    return out


def _security_and_dependencies(g: _Gaps) -> list[dict]:
    out = []
    env = g.present(
        "security.env_file_present", "security.key_file_present", "security.credential_file_present"
    )
    if env:
        n = g.count(*env)
        out.append(_rec(
            "std.remove_committed_secret_files", "Take secret-looking files out of the project",
            f"{n} file name(s) look like environment, key or credential files. Their contents were never opened.",
            env, "S", "medium", default=True, category="security", phase="owner", advice_only=True,
            action="Owner action. Check whether each file is committed (`git ls-files`). If it is, move the values to a secret store or untracked local file, add the name to .gitignore and decide whether the history must be cleaned. An agent must not delete or rewrite these files.",
            verify="`git ls-files` no longer lists them and the application still starts from its documented configuration.",
            commit="chore: stop tracking local secret files",
        ))  # fmt: skip
    leaked = g.present(
        "security.secret_pattern",
        "agent_setup.secret_in_agent_config",
        "agent_setup.mcp_plaintext_secret",
    )
    if leaked:
        out.append(_rec(
            "std.rotate_exposed_secrets", "Rotate secrets that look exposed",
            f"{g.count(*leaked)} place(s) match a secret pattern. Only locations were recorded, never values.",
            leaked, "M", "high", default=True, category="security", phase="owner", advice_only=True,
            action="Owner action. Treat each matched value as exposed: rotate it with its provider, then replace it in the code with a reference to configuration. An agent must not print, copy or commit secret values.",
            verify="The old credential no longer works and the review no longer reports the pattern.",
            commit="fix: replace hard-coded credentials with configuration",
        ))  # fmt: skip
    pinning = g.present(
        "dependencies.no_lock_file", "dependencies.wildcard_version",
        "dependencies.unconstrained_version", "dependencies.conflicting_versions",
        "dependencies.duplicated_manifests",
    )  # fmt: skip
    if pinning:
        out.append(_rec(
            "std.pin_dependencies", "Pin dependencies",
            f"{g.count(*pinning)} dependency issue(s): missing lock file, wildcard or unconstrained versions, or conflicting manifests.",
            pinning, "M", "medium", default=True, category="dependencies", phase="tooling",
            action="Commit a lock file, replace wildcard or missing versions with the versions currently in use (read them from the lock file, do not upgrade) and keep one manifest per folder.",
            verify="A clean install from the lock file succeeds and the tests pass with the same versions as before.",
            commit="chore: pin dependency versions",
        ))  # fmt: skip
    if g.has("operations.no_licence"):
        out.append(_rec(
            "std.add_licence", "Choose a licence", "There is no licence file at the project root.",
            ["operations.no_licence"], "S", "low", default=False, category="docs", phase="owner",
            advice_only=True,
            action="Owner action. Choose the licence that matches how the project may be used and add its text as LICENSE. An agent must not choose a licence.",
            verify="LICENSE exists at the root.", commit="docs: add licence",
        ))  # fmt: skip
    problems = g.agent_problems()
    if problems:
        out.append(_rec(
            "std.fix_agent_setup", "Fix the AI-agent setup problems",
            f"{len(problems)} kind(s) of agent-setup defect or risky permission were found in instruction or configuration files.",
            problems, "S", "low", default=True, category="agent", phase="tooling",
            action="Open each finding in the review and repair the file it names (broken links, missing hook scripts, unparseable settings). Tighten permissions only where the owner agrees.",
            verify="Re-run the review; the agent-setup findings listed here are gone.",
            commit="chore: repair agent configuration",
        ))  # fmt: skip
    return out


def _structure(g: _Gaps, facts: dict, files: list[str], st: dict) -> list[dict]:
    out = []
    test = f"`{st['commands']['test']}`"
    if g.has("architecture.import_cycle"):
        out.append(_rec(
            "std.break_import_cycles", "Break import cycles",
            f"{g.count('architecture.import_cycle')} import cycle(s) tie files together.",
            ["architecture.import_cycle"], "M", "medium", default=False, category="structure",
            phase="structure",
            action="For each cycle, move the shared definitions to a new module both files import, or pass the value in as an argument. One cycle per step. Behaviour must not change.",
            verify=f"Run {test} after each step; the review no longer reports that cycle.",
            commit="refactor: break an import cycle",
        ))  # fmt: skip
    long = g.present("quality.very_long_function", "quality.very_complex_function")
    if long:
        out.append(_rec(
            "std.split_long_functions", "Split very long or very complex functions",
            f"{g.count(*long)} function(s) are far over the length or complexity limits.", long, "L",
            "medium", default=False, category="structure", phase="structure",
            action="Start with the function that has tests. Extract named helper functions without changing behaviour, one function per step. If a function has no tests, add characterisation tests first.",
            verify=f"Run {test} after each step.", commit="refactor: split a long function",
        ))  # fmt: skip
    large = g.present("architecture.god_file", "architecture.god_class", "quality.large_file")
    if large:
        out.append(_rec(
            "std.split_large_files", "Split very large files and classes",
            f"{g.count(*large)} file(s) or class(es) are over the size limits.", large, "L", "medium",
            default=False, category="structure", phase="structure",
            action="Move cohesive groups of functions into new modules, one module per step, updating imports each time. Do not rename public names.",
            verify=f"Run {test} after each step; no new import cycle appears.",
            commit="refactor: move a group of functions into its own module",
        ))  # fmt: skip
    layout = _layout_gap(facts, files, st)
    if layout:
        out.append(_rec(
            "std.standard_layout", "Move to the standard layout for this stack", layout, [], "L",
            "high", default=False, category="structure", phase="structure",
            action="Follow target-structure.md. Move one folder at a time with `git mv`, update imports and documents in the same commit, and keep any convention the owner chose to keep.",
            verify=f"Run {test} and the lint command after each move.",
            commit="refactor: move files to the target layout",
        ))  # fmt: skip
    return out


def _layout_gap(facts: dict, files: list[str], st: dict) -> str | None:
    lang = st["language"]
    top = {f.split("/", 1)[0].lower() for f in files if "/" in f}
    if lang == "Python" and stack_mod.root_python_files(files) >= 3 and not top & {"src", "app"}:
        return "Several Python modules sit at the project root with no src or app package folder."
    if lang in ("TypeScript", "JavaScript") and "src" not in top and stack_mod.root_source_files(
        files, (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")
    ) >= 5:  # fmt: skip
        return "Several source files sit at the project root and there is no src folder."
    if lang == "Java" and sum(f.endswith(".java") for f in files) >= 3 and not any(
        f.startswith("src/main/") for f in files
    ):  # fmt: skip
        return "Java files are not under src/main/java as Maven and Gradle expect."
    return None


def recommend(facts: dict, findings: list[dict], files: list[str], st: dict) -> list[dict]:
    """The recommendations for the gaps found, in plan order."""
    g = _Gaps(findings)
    recs = [
        *_tests(g, facts, st),
        *_tooling(g, facts, files, st),
        *_documents(g, facts, files),
        *_security_and_dependencies(g),
        *_structure(g, facts, files, st),
    ]
    rank = {rid: n for n, rid in enumerate(PLAN_ORDER)}
    ordered = sorted(recs, key=lambda r: rank[r["id"]])
    assert len({r["id"] for r in ordered}) == len(ordered)
    return ordered


ALL_IDS = frozenset(PLAN_ORDER)
