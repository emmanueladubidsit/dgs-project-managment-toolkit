"""Architecture rules over the code graph: import cycles, god files and classes, fan-in /
fan-out hotspots, orphan modules, entry points and unambiguous layer violations."""

from collections import Counter

from app.services.repo_analyzer import facts as facts_mod
from app.services.repo_analyzer.review import thresholds as T
from app.services.repo_analyzer.review.model import Context, finding, is_test_path

CATEGORY = "architecture"
# (lower layer folder, upper layer folders it must not import). Used only when both layers exist
# as folders; anything less clear-cut is not judged.
LAYER_RULES = (
    ("models", ("api", "routers", "routes", "controllers", "views", "handlers")),
    ("domain", ("api", "routers", "routes", "controllers", "views", "handlers")),
    ("entities", ("api", "routers", "routes", "controllers", "views", "handlers")),
)
NOT_ORPHAN_NAMES = {"__init__.py", "conftest.py", "setup.py", "__main__.py", "manage.py"}


def strongly_connected(graph: dict[str, set[str]]) -> list[list[str]]:
    """Tarjan's algorithm without recursion. Returns components with more than one node."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    out: list[list[str]] = []
    counter = 0
    nodes = sorted(set(graph) | {t for ts in graph.values() for t in ts})
    for start in nodes:
        if start in index:
            continue
        work = [(start, iter(sorted(graph.get(start, ()))))]
        index[start] = low[start] = counter
        counter += 1
        stack.append(start)
        on_stack.add(start)
        while work:
            node, it = work[-1]
            advanced = False
            for nxt in it:
                if nxt not in index:
                    index[nxt] = low[nxt] = counter
                    counter += 1
                    stack.append(nxt)
                    on_stack.add(nxt)
                    work.append((nxt, iter(sorted(graph.get(nxt, ())))))
                    advanced = True
                    break
                if nxt in on_stack:
                    low[node] = min(low[node], index[nxt])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                comp = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    comp.append(w)
                    if w == node:
                        break
                if len(comp) > 1:
                    out.append(sorted(comp))
    return sorted(out, key=lambda c: (-len(c), c))


def _source_graph(ctx: Context) -> dict[str, set[str]]:
    return {
        src: {d for d in dsts if not is_test_path(d)}
        for src, dsts in ctx.file_imports().items()
        if not is_test_path(src)
    }


def import_cycles(ctx: Context) -> list[dict]:
    comps = strongly_connected(_source_graph(ctx))
    out = []
    for comp in comps[: T.MAX_CYCLES_REPORTED]:
        big = len(comp) >= T.CYCLE_HIGH_SIZE
        out.append(
            finding(
                "architecture.import_cycle",
                CATEGORY,
                "high" if big else "medium",
                f"Import cycle across {len(comp)} files",
                "These files import each other, directly or through one another, so none can be "
                "understood, tested or changed without the others.",
                "Break the cycle by moving shared code to a lower-level module or inverting one "
                "dependency (for example through an interface or a callback).",
                [(p, None) for p in comp],
            )
        )
    return out


def god_files_and_classes(ctx: Context) -> list[dict]:
    all_syms: Counter = Counter(s["path"] for s in ctx.symbols())
    big, out = [], []
    for path, scan in ctx.scans.items():
        if is_test_path(path) or path not in ctx.file_nodes():
            continue
        if scan.lines > T.GOD_FILE_LINES or all_syms[path] > T.GOD_FILE_SYMBOLS:
            big.append((path, scan.lines, all_syms[path]))
    if big:
        big.sort(key=lambda b: (-b[1], b[0]))
        worst = max(b[1] for b in big)
        out.append(
            finding(
                "architecture.god_file",
                CATEGORY,
                "high" if worst > 2 * T.GOD_FILE_LINES else "medium",
                f"{len(big)} oversized file(s) holding too many responsibilities",
                f"Each file is longer than {T.GOD_FILE_LINES} lines or defines more than "
                f"{T.GOD_FILE_SYMBOLS} symbols (largest: {worst} lines).",
                "Split by responsibility into cohesive modules behind the same public interface.",
                [(p, None) for p, _l, _s in big],
            )
        )
    methods: Counter = Counter()
    for s in ctx.symbols():
        if s["kind"] == "method" and s.get("parent"):
            methods[s["parent"]] += 1
    classes = []
    for s in ctx.symbols():
        if s["kind"] != "class" or is_test_path(s["path"]):
            continue
        span = s.get("line_end", 0) - s.get("line_start", 0) + 1
        if span > T.GOD_CLASS_LINES or methods[s["id"]] > T.GOD_CLASS_METHODS:
            classes.append((s["path"], s.get("line_start"), span))
    if classes:
        classes.sort(key=lambda c: (-c[2], c[0]))
        out.append(
            finding(
                "architecture.god_class",
                CATEGORY,
                "medium",
                f"{len(classes)} class(es) that are very large",
                f"Each class spans more than {T.GOD_CLASS_LINES} lines or has more than "
                f"{T.GOD_CLASS_METHODS} methods (largest: {classes[0][2]} lines).",
                "Extract cohesive groups of methods into collaborating classes.",
                [(p, ln) for p, ln, _s in classes],
            )
        )
    return out


def hotspots(ctx: Context) -> tuple[list[dict], dict]:
    imports = _source_graph(ctx)
    fan_out = {p: len(ds) for p, ds in imports.items()}
    inbound: Counter = Counter()
    for dsts in imports.values():
        inbound.update(dsts)

    def top(counts: dict | Counter) -> list[dict]:
        ranked = sorted(counts.items(), key=lambda x: (-x[1], x[0]))[:10]
        return [{"path": p, "count": c} for p, c in ranked]

    summary = {"fan_in": top(inbound), "fan_out": top(fan_out)}
    out = []
    high_in = sorted(((p, c) for p, c in inbound.items() if c >= T.FAN_IN_HOTSPOT),
                     key=lambda x: (-x[1], x[0]))  # fmt: skip
    if high_in:
        out.append(
            finding(
                "architecture.fan_in_hotspot",
                CATEGORY,
                "low",
                f"{len(high_in)} file(s) imported by {T.FAN_IN_HOTSPOT}+ other files",
                "Heavily depended-on files make every change to them risky (largest: "
                f"{high_in[0][1]} importing files).",
                "Keep such files small and stable, with tests; split them if they mix concerns.",
                [(p, None) for p, _c in high_in],
            )
        )
    high_out = sorted(((p, c) for p, c in fan_out.items() if c >= T.FAN_OUT_HOTSPOT),
                      key=lambda x: (-x[1], x[0]))  # fmt: skip
    if high_out:
        out.append(
            finding(
                "architecture.fan_out_hotspot",
                CATEGORY,
                "low",
                f"{len(high_out)} file(s) importing {T.FAN_OUT_HOTSPOT}+ other files",
                "Files that depend on many others tend to do too much and break when any of "
                f"them changes (largest: {high_out[0][1]} imports).",
                "Reduce what the file coordinates, or introduce a facade for related imports.",
                [(p, None) for p, _c in high_out],
            )
        )
    return out, summary


def _entry_names(ctx: Context) -> set[str]:
    eps = set(ctx.facts.get("entry_points", []))
    return eps | {e.rsplit("/", 1)[-1] for e in eps}


def orphan_modules(ctx: Context) -> list[dict]:
    if not ctx.graph_ready:
        return []
    inbound: Counter = Counter()
    outbound: Counter = Counter()
    for e in ctx.edges:
        if e["kind"] == "tests_for":
            continue
        s, t = ctx.node_path(e["source"]), ctx.node_path(e["target"])
        if e["target"].startswith("x:"):
            if s:
                outbound[s] += 1
            continue
        if s and t and s != t:
            outbound[s] += 1
            inbound[t] += 1
    with_symbols = {s["path"] for s in ctx.symbols()}
    entries = _entry_names(ctx)
    orphans = []
    for path, node in sorted(ctx.file_nodes().items()):
        name = path.rsplit("/", 1)[-1]
        if node.get("is_test") or not node.get("parsed") or path not in with_symbols:
            continue
        if name in NOT_ORPHAN_NAMES or name.lower() in facts_mod.ENTRY_NAMES:
            continue
        if path in entries or name in entries:
            continue
        if not inbound[path] and not outbound[path]:
            orphans.append(path)
    if not orphans:
        return []
    return [
        finding(
            "architecture.orphan_module",
            CATEGORY,
            "low",
            f"{len(orphans)} module(s) with no recorded imports or uses",
            "These source files neither import nor are imported by anything the map could "
            "resolve, and are not entry points or tests. They may be dead code, or reached "
            "dynamically (plugins, reflection, scripts run by hand).",
            "Confirm each is still needed; remove dead code or document how it is loaded.",
            [(p, None) for p in orphans],
            confidence="approximate",
        )
    ]


def entry_points(ctx: Context) -> list[dict]:
    parsed = [n for n in ctx.file_nodes().values() if n.get("parsed") and not n.get("is_test")]
    eps = ctx.facts.get("entry_points", [])
    if not parsed:
        return []
    if not eps:
        return [
            finding(
                "architecture.no_entry_point",
                CATEGORY,
                "low",
                "No entry point could be identified",
                "No conventional entry file (main, app, server, manage.py, index…) or manifest "
                "entry was found. This is normal for a library, but makes the starting point "
                "of an application unclear.",
                "Document how the software is started, or add a conventional entry file.",
                [],
                confidence="approximate",
            )
        ]
    if len(eps) > T.ENTRY_POINTS_UNCLEAR:
        return [
            finding(
                "architecture.unclear_entry_points",
                CATEGORY,
                "low",
                f"{len(eps)} possible entry points",
                f"More than {T.ENTRY_POINTS_UNCLEAR} candidate entry points were found, so the "
                "main one is unclear.",
                "State the primary entry point in the README.",
                [(p, None) for p in eps],
                confidence="approximate",
            )
        ]
    return []


def layer_violations(ctx: Context) -> list[dict]:
    folders = {part.lower() for p in ctx.file_nodes() for part in p.split("/")[:-1]}
    rows: list[tuple[str, int | None]] = []
    for lower, uppers in LAYER_RULES:
        present = [u for u in uppers if u in folders]
        if lower not in folders or not present:
            continue
        for src, dsts in ctx.file_imports().items():
            sparts = {p.lower() for p in src.split("/")[:-1]}
            if lower not in sparts or sparts & set(uppers) or is_test_path(src):
                continue  # ambiguous layout (for example api/models/): not judged
            for dst in sorted(dsts):
                if {p.lower() for p in dst.split("/")[:-1]} & set(present):
                    rows.append((src, None))
                    break
    if not rows:
        return []
    return [
        finding(
            "architecture.layer_violation",
            CATEGORY,
            "medium",
            f"{len(rows)} file(s) in a lower layer import from the API/UI layer",
            "Files under models/, domain/ or entities/ import from api/, routes/, controllers/ "
            "or views/, which reverses the usual dependency direction and ties the data layer "
            "to the web layer.",
            "Move the shared code down into the lower layer, or pass what is needed in "
            "as arguments.",
            rows,
        )
    ]


def run(ctx: Context) -> list[dict]:
    if not ctx.graph_ready:
        return []
    found: list[dict] = []
    cycles = import_cycles(ctx)
    found += cycles
    found += god_files_and_classes(ctx)
    spots, summary = hotspots(ctx)
    found += spots
    ctx.metrics["hotspots"] = summary
    ctx.metrics["import_cycles"] = len(cycles)
    found += orphan_modules(ctx)
    found += entry_points(ctx)
    found += layer_violations(ctx)
    return found
