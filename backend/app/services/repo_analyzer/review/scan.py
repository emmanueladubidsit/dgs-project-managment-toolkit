"""One bounded read of each source/config file: line count, TODO locations, secret-pattern
locations, risky-construct locations, logging and health-check indicators. Nothing read is
stored except line numbers and rule identifiers. Files are only read, never executed."""

import bisect
import re
import time
from pathlib import Path

from app.services.repo_analyzer import facts as facts_mod
from app.services.repo_analyzer.code_graph import _ast as A
from app.services.repo_analyzer.code_graph.languages import grammar_for, is_code_file
from app.services.repo_analyzer.code_graph.parse import parse_source, read_source
from app.services.repo_analyzer.review import patterns as P
from app.services.repo_analyzer.review import thresholds as T
from app.services.repo_analyzer.review.model import Context, FileScan, is_test_path

CONFIG_EXT = {".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".properties", ".gradle", ".tf"}
SKIP_NAMES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "uv.lock", "poetry.lock", "cargo.lock",
    "composer.lock", "gemfile.lock", "go.sum", "pipfile.lock",
}  # fmt: skip
CONFIRM_EXT = {".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"}
# Where a clean parse decides (ADR 0019 D): every pattern of the rule is also a construct the parse
# can see, so a text match the parse does not confirm (a docstring or a message string) is not
# reported. Other languages, and constructs the parse cannot see, stay pattern matches.
PARSE_DECIDES = {
    ".py": {"eval_exec", "shell", "tls"},
    **dict.fromkeys((".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"), {"eval_exec"}),
}


def wanted(rel: str) -> bool:
    p = Path(rel)
    name = p.name.lower()
    if name in SKIP_NAMES or ".min." in name or name.endswith(".map"):
        return False
    ext = p.suffix.lower()
    return (
        is_code_file(ext)
        or ext in CONFIG_EXT
        or bool(facts_mod.DOCKERFILE.search(rel))
        or bool(facts_mod.COMPOSE.search(rel))
    )


# ------------------------------------------------------------------ parse confirmation
def _confirmed_python(root) -> dict[str, set[int]]:
    out: dict[str, set[int]] = {"eval_exec": set(), "shell": set(), "tls": set()}
    for n in A.iter_nodes(root):
        line = n.start_point[0] + 1
        if n.type == "call":
            fn = A.text(n.child_by_field_name("function"))
            if fn in {"eval", "exec"}:
                out["eval_exec"].add(line)
            elif fn in {"os.system", "os.popen"}:
                out["shell"].add(line)
        elif n.type == "keyword_argument":
            name = A.text(n.child_by_field_name("name"))
            value = A.text(n.child_by_field_name("value"))
            if name == "shell" and value == "True":
                out["shell"].add(line)
            elif name == "verify" and value == "False":
                out["tls"].add(line)
        elif n.type == "attribute":
            dotted = A.text(n)
            if dotted == "ssl._create_unverified_context" or dotted.endswith(".CERT_NONE"):
                out["tls"].add(line)
    return out


def _confirmed_js(root) -> dict[str, set[int]]:
    out: dict[str, set[int]] = {"eval_exec": set(), "shell": set(), "tls": set()}
    for n in A.iter_nodes(root):
        line = n.start_point[0] + 1
        if n.type == "call_expression" and A.text(n.child_by_field_name("function")) == "eval":
            out["eval_exec"].add(line)
        elif (
            n.type == "new_expression"
            and A.text(n.child_by_field_name("constructor")) == "Function"
        ):
            out["eval_exec"].add(line)
        elif n.type == "pair":
            key = A.text(n.child_by_field_name("key")).strip("\"'")
            if key == "rejectUnauthorized" and A.text(n.child_by_field_name("value")) == "false":
                out["tls"].add(line)
    return out


def confirmed_lines(ext: str, data: bytes) -> dict[str, set[int]]:
    """Lines where a parse (not just a pattern) confirms eval/exec, shell=True or disabled TLS."""
    grammar = grammar_for(ext)
    if grammar is None or ext not in CONFIRM_EXT:
        return {}
    tree = parse_source(grammar[1], data)
    if tree is None or tree.root_node.has_error:
        return {}  # an unparseable file keeps its pattern matches as approximate
    try:
        if grammar[0] == "python":
            return _confirmed_python(tree.root_node)
        return _confirmed_js(tree.root_node)
    except Exception:  # noqa: BLE001 — a failed confirmation only leaves matches approximate
        return {}


# ------------------------------------------------------------------ scanning one file
def _line_starts(text: str) -> list[int]:
    """Offsets at which each line starts (one pass; used with bisect for match line numbers)."""
    starts = [0]
    pos = text.find("\n")
    while pos != -1:
        starts.append(pos + 1)
        pos = text.find("\n", pos + 1)
    return starts


PLACEHOLDER_STARTS = ("${", "$(", "{{", "<", "%(", "{%")


def _placeholder(match: str) -> bool:
    """`password: "${DB_PASSWORD}"` and `api_key: "<your-key>"` name where a value goes; they are
    not a value."""
    value = re.split(r"[=:]", match, maxsplit=1)[-1].strip().lstrip("\"'").strip()
    return value.startswith(PLACEHOLDER_STARTS)


def _secret_hits(text: str) -> list[tuple[int, str, str, str]]:
    """(line, label, severity, confidence) per secret-like match. Bounded: at most
    T.SCAN_MAX_SECRET_HITS matches per file and a per-file time budget checked between
    patterns. Every pattern is linear-time (see privacy.SECRET_PATTERNS), so one pattern cannot
    run away; a regular expression cannot be interrupted part-way."""
    starts = _line_starts(text)
    deadline = time.monotonic() + T.SCAN_MAX_SECRET_SECONDS
    per_line: dict[int, list[tuple[int, str, str, str]]] = {}
    seen = 0
    for idx, pat in enumerate(P.SECRET_PATTERNS):
        if seen >= T.SCAN_MAX_SECRET_HITS or time.monotonic() > deadline:
            break
        for m in pat.finditer(text):
            if idx == P.GENERIC_ASSIGNMENT and (
                not any(q in m.group(0) for q in "\"'") or _placeholder(m.group(0))
            ):
                continue  # `token = settings.token` is not a literal value; nor is a placeholder
            line = bisect.bisect_right(starts, m.start())
            label, severity, confidence = P.secret_kind(idx)
            per_line.setdefault(line, []).append((idx, label, severity, confidence))
            seen += 1
            if seen >= T.SCAN_MAX_SECRET_HITS:
                break
    out = []
    for line, hits in sorted(per_line.items()):
        specific = [h for h in hits if h[0] != P.GENERIC_ASSIGNMENT]
        for _idx, label, severity, confidence in dict.fromkeys(specific or hits):
            out.append((line, label, severity, confidence))
    return out


def secret_hits(text: str) -> list[tuple[int, str, str, str]]:
    """(line, type label, severity, confidence) per secret-like match; never the matched text.
    The same detector the security rules use (also used for agent configuration files)."""
    return _secret_hits(text)


def scan_text(rel: str, ext: str, data: bytes) -> FileScan:
    text = data.decode("utf-8", "replace")
    scan = FileScan(lines=text.count("\n") + (0 if text.endswith("\n") or not text else 1))
    scan.secrets = _secret_hits(text)
    skip_risky = is_test_path(rel)
    code = is_code_file(ext)
    pending: dict[str, list[int]] = {}
    for number, raw in enumerate(text.splitlines(), start=1):
        if len(raw) > P.MAX_LINE_CHARS:
            continue
        stripped = raw.lstrip()
        if P.TODO_RE.search(raw):
            scan.todo.append(number)
        if code and P.LOGGING_RE.search(raw):
            scan.logging = True
        if P.HEALTH_RE.search(raw):
            scan.health = True
        if skip_risky or stripped.startswith(P.COMMENT_STARTS):
            continue
        if stripped.startswith(P.DEFINITION_STARTS):
            continue
        for rule in P.RISKY_RULES:
            if rule.code_only and not code:
                continue
            if any(p.search(raw) for p in rule.patterns):
                pending.setdefault(rule.rule_id, []).append(number)
    confirmed: dict[str, set[int]] = {}
    if any(r.confirm_key and r.rule_id in pending for r in P.RISKY_RULES):
        confirmed = confirmed_lines(ext, data)
    for rule in P.RISKY_RULES:
        decided = bool(confirmed) and rule.confirm_key in PARSE_DECIDES.get(ext, ())
        for number in pending.get(rule.rule_id, []):
            sure = bool(rule.confirm_key) and number in confirmed.get(rule.confirm_key, set())
            if decided and not sure:
                continue
            scan.risky.setdefault(rule.rule_id, []).append(
                (number, "confirmed" if sure else "approximate")
            )
    return scan


def scan_files(ctx: Context) -> None:
    """Fill ctx.scans for the walked files (bounded by count, size and time)."""
    started = time.monotonic()
    candidates = sorted((r for r, _ in ctx.files if wanted(r)), key=lambda r: (r.count("/"), r))
    if len(candidates) > T.SCAN_MAX_FILES:
        ctx.scan_notes.append(
            f"Only the first {T.SCAN_MAX_FILES} source and configuration files were scanned."
        )
        candidates = candidates[: T.SCAN_MAX_FILES]
    skipped = 0
    for rel in candidates:
        if time.monotonic() - started > T.SCAN_MAX_SECONDS:
            ctx.scan_notes.append("The scan stopped early after reaching its time limit.")
            break
        data = read_source(ctx.root / rel, T.SCAN_MAX_FILE_BYTES)
        if data is None:
            skipped += 1
            continue
        ctx.scans[rel] = scan_text(rel, Path(rel).suffix.lower(), data)
    if skipped:
        ctx.scan_notes.append(
            f"{skipped} file(s) were not scanned (larger than 512 KB, binary or unreadable)."
        )
