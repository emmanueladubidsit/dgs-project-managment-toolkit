"""Quality rules: function length and cyclomatic complexity (from the parse), file size,
TODO/FIXME/HACK load, test-to-source coverage by file naming, duplicated symbol names.
Test files are not judged for size or complexity."""

from collections import defaultdict

from app.services.repo_analyzer.code_graph.graph import GENERIC_NAMES
from app.services.repo_analyzer.review import thresholds as T
from app.services.repo_analyzer.review.model import Context, finding, is_test_path

CATEGORY = "quality"


def _functions(ctx: Context) -> list[dict]:
    return [
        s
        for s in ctx.symbols()
        if s["kind"] in {"function", "method"} and not is_test_path(s["path"]) and s.get("line_end")
    ]


def _length(s: dict) -> int:
    return s["line_end"] - s["line_start"] + 1


def functions(ctx: Context) -> list[dict]:
    fns = _functions(ctx)
    out = []
    ctx.metrics["functions_measured"] = len(fns)
    ctx.metrics["max_function_lines"] = max((_length(s) for s in fns), default=0)
    ctx.metrics["max_complexity"] = max((1 + s.get("branches", 0) for s in fns), default=0)
    tiers = (
        ("quality.very_long_function", "high", "very long", T.VERY_LONG_FUNCTION_LINES, None),
        ("quality.long_function", "medium", "long", T.LONG_FUNCTION_LINES,
         T.VERY_LONG_FUNCTION_LINES),
    )  # fmt: skip
    for rule, severity, word, low, high in tiers:
        hits = sorted(
            (s for s in fns if _length(s) >= low and (high is None or _length(s) < high)),
            key=lambda s: (-_length(s), s["path"], s["line_start"]),
        )
        if hits:
            out.append(
                finding(
                    rule,
                    CATEGORY,
                    severity,
                    f"{len(hits)} {word} function(s) (at least {low} lines)",
                    f"Functions of {low}+ lines are hard to read, test and change safely "
                    f"(longest here: {_length(hits[0])} lines).",
                    "Split into smaller functions with one purpose each.",
                    [(s["path"], s["line_start"]) for s in hits],
                    occurrences=len(hits),
                )
            )
    ctypes = (
        ("quality.very_complex_function", "high", "very complex", T.VERY_COMPLEX_FUNCTION, None),
        ("quality.complex_function", "medium", "complex", T.COMPLEX_FUNCTION,
         T.VERY_COMPLEX_FUNCTION),
    )  # fmt: skip
    for rule, severity, word, low, high in ctypes:
        hits = sorted(
            (
                s
                for s in fns
                if 1 + s.get("branches", 0) >= low
                and (high is None or 1 + s.get("branches", 0) < high)
            ),
            key=lambda s: (-s.get("branches", 0), s["path"], s["line_start"]),
        )
        if hits:
            out.append(
                finding(
                    rule,
                    CATEGORY,
                    severity,
                    f"{len(hits)} {word} function(s) (cyclomatic complexity {low}+)",
                    "Cyclomatic complexity counts the independent paths through a function "
                    "(1 + branches, loops, exception handlers, and/or). Highest here: "
                    f"{1 + hits[0].get('branches', 0)}.",
                    "Simplify branching: early returns, lookup tables, smaller helper functions.",
                    [(s["path"], s["line_start"]) for s in hits],
                )
            )
    return out


def large_files(ctx: Context) -> list[dict]:
    sized = [
        (p, sc.lines)
        for p, sc in ctx.scans.items()
        if sc.lines >= T.LARGE_FILE_LINES and not is_test_path(p) and p in ctx.file_nodes()
    ]
    if not sized:
        return []
    sized.sort(key=lambda x: (-x[1], x[0]))
    very = sized[0][1] >= T.VERY_LARGE_FILE_LINES
    return [
        finding(
            "quality.large_file",
            CATEGORY,
            "medium" if very else "low",
            f"{len(sized)} large source file(s) (at least {T.LARGE_FILE_LINES} lines)",
            f"Large files are harder to navigate and review (largest: {sized[0][1]} lines).",
            "Split by responsibility.",
            [(p, None) for p, _n in sized],
        )
    ]


def todo_markers(ctx: Context) -> list[dict]:
    rows = [(p, n) for p, sc in sorted(ctx.scans.items()) for n in sc.todo]
    ctx.metrics["todo_markers"] = len(rows)
    if not rows:
        return []
    return [
        finding(
            "quality.todo_markers",
            CATEGORY,
            "medium" if len(rows) >= T.TODO_MEDIUM_COUNT else "low",
            f"{len(rows)} TODO / FIXME / HACK marker(s)",
            "Unfinished-work markers (locations only; the comment text is not recorded).",
            "Turn each into a tracked task or resolve it.",
            rows,
            occurrences=len(rows),
        )
    ]


def test_coverage_by_name(ctx: Context) -> list[dict]:
    """Presence of a same-named test file per source file. NOT execution coverage."""
    files = ctx.file_nodes()
    with_symbols = {s["path"] for s in ctx.symbols()}
    sources = sorted(p for p, n in files.items() if not n.get("is_test") and p in with_symbols)
    tested = {e["target"][2:] for e in ctx.edges if e["kind"] == "tests_for"}
    test_files = ctx.facts.get("tests", {}).get("test_file_count", 0) or sum(
        1 for n in files.values() if n.get("is_test")
    )
    ctx.metrics["test_files"] = test_files
    if not sources:
        return []
    ratio = sum(1 for p in sources if p in tested) / len(sources)
    ctx.metrics["test_name_ratio"] = round(ratio, 3)
    ctx.metrics["source_files_with_symbols"] = len(sources)
    if test_files == 0:
        return [
            finding(
                "quality.no_tests",
                CATEGORY,
                "medium",
                "No test files were found",
                "No file or folder following a test naming convention exists. This says "
                "nothing about test results: no tests were run.",
                "Add automated tests for the critical paths first.",
                [],
            )
        ]
    if ratio < T.TEST_NAME_RATIO_LOW:
        missing = [(p, None) for p in sources if p not in tested]
        return [
            finding(
                "quality.low_test_naming_coverage",
                CATEGORY,
                "medium",
                f"Only {round(ratio * 100)}% of source files have a same-named test file",
                "Measured by file naming only (a test file whose name matches the source file). "
                "This is the presence of tests, not execution coverage, and tests with other "
                "names are not counted.",
                "Check the untested modules and add tests where the logic matters.",
                missing,
                confidence="approximate",
            )
        ]
    return []


def duplicate_symbols(ctx: Context) -> list[dict]:
    by_name: dict[str, list[dict]] = defaultdict(list)
    for s in ctx.symbols():
        if s["kind"] not in {"class", "function"} or is_test_path(s["path"]):
            continue
        if not str(s.get("parent", "")).startswith("f:"):
            continue
        name = s["name"]
        if (
            name in GENERIC_NAMES
            or (name.startswith("__") and name.endswith("__"))
            or len(name) <= 3
        ):
            continue
        by_name[name].append(s)
    dups = {
        n: ss
        for n, ss in by_name.items()
        if len({s["path"] for s in ss}) >= T.DUPLICATE_SYMBOL_MIN_FILES
    }
    if not dups:
        return []
    rows = [
        (s["path"], s["line_start"])
        for _n, ss in sorted(dups.items())
        for s in sorted(ss, key=lambda x: x["path"])
    ]
    return [
        finding(
            "quality.duplicate_symbol_names",
            CATEGORY,
            "low",
            f"{len(dups)} top-level name(s) defined in {T.DUPLICATE_SYMBOL_MIN_FILES}+ files",
            "The same class or function name appears in several modules, which can mean "
            "copy-and-paste duplication or confusing naming (names: "
            + ", ".join(sorted(dups)[:8])
            + ").",
            "Check whether the definitions can be shared; otherwise give them distinct names.",
            rows,
            confidence="approximate",
        )
    ]


def run(ctx: Context) -> list[dict]:
    found = large_files(ctx) + todo_markers(ctx)
    if ctx.graph_ready:
        found += functions(ctx) + test_coverage_by_name(ctx) + duplicate_symbols(ctx)
    return found
