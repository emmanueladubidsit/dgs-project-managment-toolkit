"""AI-agent tooling in a reviewed repository (ADR 0019 B): detection and one graph of components
(instruction files, skills, agents, commands, settings and hooks, MCP configurations, plugin
manifests) so that rules can span files.

Every file is read through `safe_read` (no links, regular files only, the existing size cap) and is
only parsed as text or JSON. Nothing is executed, imported or fetched. The text is kept in memory
for the length of the review; a finding never carries a file body, only a rule, wording written by
the rule, a path and a line."""

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from app.services.files import is_sensitive
from app.services.repo_analyzer import facts as facts_mod
from app.services.repo_analyzer.code_graph.parse import read_source
from app.services.repo_analyzer.review import thresholds as T

TOOLS = {
    "claude_code": ("Claude Code", "full"),
    "codex": ("AGENTS.md / Codex CLI", "instructions"),
    "cursor": ("Cursor", "instructions"),
    "windsurf": ("Windsurf", "instructions"),
    "cline": ("Cline", "instructions"),
    "copilot": ("GitHub Copilot", "instructions"),
    "gemini": ("Gemini CLI", "instructions"),
}
SCOPE_TEXT = {
    "full": "evaluated (instructions, skills, agents, commands, settings, hooks, MCP, plugin)",
    "instructions": "instruction files and MCP configuration evaluated; other settings and "
    "files detected, not evaluated",
}
# Kinds whose files are read. "other" files are counted and named, never read.
READ_KINDS = {
    "instruction", "skill", "agent", "command", "settings", "hooks_config", "mcp_config",
    "plugin_manifest",
}  # fmt: skip
PROSE_KINDS = {"instruction", "skill", "agent", "command"}  # text a model is asked to follow
JSON_KINDS = {"settings", "hooks_config", "mcp_config", "plugin_manifest"}
INSTRUCTION_NAMES = {
    "claude.md": "claude_code", "claude.local.md": "claude_code", "agents.md": "codex",
    "gemini.md": "gemini", ".cursorrules": "cursor", ".windsurfrules": "windsurf",
    ".clinerules": "cline",
}  # fmt: skip
RULE_EXT = {".md", ".mdc", ".txt", ".markdown"}
AGENT_DIRS = {".claude", ".cursor", ".gemini", ".codex", ".windsurf", ".claude-plugin"}
MAX_LINE = 2000


@dataclass
class Component:
    kind: str
    tool: str
    path: str
    size: int
    root: tuple[str, ...] | None = None  # the `.claude` folder or plugin folder it belongs to
    text: str | None = None
    fm: dict | None = None  # parsed front matter (skills, agents, commands)
    fm_lines: dict[str, int] = field(default_factory=dict)
    body_line: int = 1  # first line after the front matter
    data: object = None  # parsed JSON
    parse_failed: bool = False


@dataclass
class AgentGraph:
    components: list[Component] = field(default_factory=list)
    files: set[str] = field(default_factory=set)
    dirs: set[str] = field(default_factory=set)
    notes: list[str] = field(default_factory=list)
    complete: bool = True  # False when the file walk stopped early, so "missing" is unproven

    def of(self, *kinds: str) -> list[Component]:
        return [c for c in self.components if c.kind in kinds]

    def exists(self, rel: str) -> bool:
        return rel in self.files or rel in self.dirs

    def tools(self) -> dict[str, list[Component]]:
        out: dict[str, list[Component]] = {}
        for c in self.components:
            out.setdefault(c.tool, []).append(c)
        return out

    def summary(self) -> dict:
        tools = []
        for tool, comps in sorted(self.tools().items()):
            label, scope = TOOLS[tool]
            tools.append({
                "tool": tool, "label": label, "scope": scope, "scope_text": SCOPE_TEXT[scope],
                "files": len(comps), "not_evaluated": sum(c.kind == "other" for c in comps),
            })  # fmt: skip
        kinds: dict[str, int] = {}
        for c in self.components:
            kinds[c.kind] = kinds.get(c.kind, 0) + 1
        return {"tools": tools, "components": dict(sorted(kinds.items())),
                "files_read": sum(c.text is not None for c in self.components)}  # fmt: skip


# ------------------------------------------------------------------ detection
def _roots(paths: list[str]) -> set[tuple[str, ...]]:
    """Folders that hold Claude components: every `.claude` folder, and the folder that holds a
    `.claude-plugin` folder (a plugin keeps `skills/`, `agents/`, `commands/` beside it)."""
    roots: set[tuple[str, ...]] = set()
    for rel in paths:
        parts = PurePosixPath(rel).parts
        for i, part in enumerate(parts[:-1]):
            if part == ".claude":
                roots.add(parts[: i + 1])
            elif part == ".claude-plugin":
                roots.add(parts[:i])
    return roots


def _under_root(parts: tuple[str, ...], roots: set[tuple[str, ...]]) -> tuple[str, ...] | None:
    """The deepest component folder that is a proper prefix of the path."""
    for i in range(len(parts) - 1, -1, -1):
        if parts[:i] in roots:
            return parts[:i]
    return None


def classify(rel: str, roots: set[tuple[str, ...]]) -> tuple[str, str, tuple | None] | None:
    """(tool, kind, root) for a path that belongs to agent tooling, else None."""
    parts = PurePosixPath(rel).parts
    low = parts[-1].lower()
    parents = parts[:-1]
    if low == "plugin-schema.json":
        return "claude_code", "plugin_manifest", None
    if parents[-1:] == (".claude-plugin",) and low.endswith(".json"):
        return "claude_code", "plugin_manifest", parents[:-1]
    if low == ".mcp.json":
        return "claude_code", "mcp_config", None
    if parents[-1:] == (".cursor",) and low == "mcp.json":
        return "cursor", "mcp_config", None
    root = _under_root(parts, roots)
    if root is not None:
        rest = parts[len(root) :]
        tail = rest[-1].lower()
        in_claude = bool(root) and root[-1] == ".claude"
        if rest[0] == "agents" and len(rest) == 2 and tail.endswith(".md"):
            return "claude_code", "agent", root
        if rest[0] == "skills" and len(rest) == 3 and tail == "skill.md":
            return "claude_code", "skill", root
        if rest[0] == "commands" and tail.endswith(".md"):
            return "claude_code", "command", root
        if in_claude and rest[0] == "rules" and tail.endswith(".md"):
            return "claude_code", "instruction", root
        if rest in {("settings.json",), ("settings.local.json",)} and in_claude:
            return "claude_code", "settings", root
        if rest in {("hooks", "hooks.json"), ("hooks.json",)}:
            return "claude_code", "hooks_config", root
        # anything else under the folder (skill scripts, hook scripts, notes) is not a component;
        # reference and hook checks still see it through the file list
    if low in INSTRUCTION_NAMES:
        return INSTRUCTION_NAMES[low], "instruction", None
    suffix = PurePosixPath(low).suffix
    if len(parents) >= 1 and suffix in RULE_EXT:
        if parents[-2:] == (".cursor", "rules"):
            return "cursor", "instruction", None
        if parents[-1:] == (".clinerules",):
            return "cline", "instruction", None
        if parents[-2:] == (".windsurf", "rules"):
            return "windsurf", "instruction", None
        if parents[-1:] == (".github",) and low == "copilot-instructions.md":
            return "copilot", "instruction", None
        if parents[-2:] == (".github", "instructions"):
            return "copilot", "instruction", None
    for folder, tool in ((".cursor", "cursor"), (".windsurf", "windsurf"), (".gemini", "gemini"),
                         (".codex", "codex")):  # fmt: skip
        if folder in parents:
            return tool, "other", None
    return None


def build(ctx) -> AgentGraph:
    """Detect, then read the agent files within the review's bounds (count, bytes, time)."""
    graph = AgentGraph()
    graph.files = {r for r, _ in ctx.files}
    for r in graph.files:
        parent = PurePosixPath(r).parent
        while str(parent) not in (".", ""):
            graph.dirs.add(str(parent))
            parent = parent.parent
    trunc = ctx.facts.get("truncated") or ctx.graph_truncated.get("walk")
    graph.complete = not trunc
    paths = sorted(graph.files, key=lambda r: (r.count("/"), r))
    roots = _roots(paths)
    sizes = dict(ctx.files)
    for rel in paths:
        found = classify(rel, roots)
        if found:
            tool, kind, root = found
            graph.components.append(Component(kind, tool, rel, sizes.get(rel, 0), root))
    _read_all(ctx, graph)
    return graph


def _read_all(ctx, graph: AgentGraph) -> None:
    cap = T.SCAN_MAX_FILE_BYTES
    started = time.monotonic()
    total = files = oversized = unreadable = 0
    stopped = ""
    for comp in graph.components:
        if comp.kind not in READ_KINDS:
            continue
        if comp.size > cap:
            oversized += 1
            continue
        if files >= T.AGENT_MAX_FILES:
            stopped = stopped or f"the first {T.AGENT_MAX_FILES} agent files were read"
            continue
        if total + comp.size > T.AGENT_MAX_TOTAL_BYTES:
            stopped = stopped or (
                f"reading stopped at {T.AGENT_MAX_TOTAL_BYTES // 1024} KB of agent files"
            )
            continue
        if time.monotonic() - started > T.AGENT_MAX_SECONDS:
            stopped = stopped or "reading stopped at the agent-file time limit"
            continue
        data = read_source(ctx.root / comp.path, cap)
        if data is None:
            unreadable += 1
            continue
        files += 1
        total += len(data)
        comp.text = data.decode("utf-8", "replace")
        if comp.kind in {"skill", "agent", "command"}:
            comp.fm, comp.fm_lines, comp.body_line = parse_frontmatter(comp.text)
        elif comp.kind in JSON_KINDS:
            try:
                comp.data = json.loads(comp.text)
            except (ValueError, RecursionError):
                comp.parse_failed = True
    if stopped:
        graph.notes.append(
            f"Agent setup: {stopped}; later agent files were not evaluated, so the agent setup "
            "result is partial."
        )
    if oversized:
        graph.notes.append(
            f"Agent setup: {oversized} agent file(s) larger than {cap // 1024} KB were not read "
            "(their size is still judged)."
        )
    if unreadable:
        graph.notes.append(
            f"Agent setup: {unreadable} agent file(s) could not be read (binary, a link or "
            "unreadable)."
        )
    if not graph.complete:
        graph.notes.append(
            "Agent setup: the file walk stopped early, so a file may exist beyond the limit; "
            "missing links, referenced files and hook scripts were therefore not reported."
        )


# ------------------------------------------------------------------ text helpers
def parse_frontmatter(text: str) -> tuple[dict | None, dict[str, int], int]:
    """Top-level keys of a leading `---` block (a small YAML subset: scalars, `key: [a, b]`,
    `- item` lists and indented continuation lines). (None, {}, 1) when there is no block."""
    lines = text.replace("\r", "").split("\n")
    if not lines or lines[0].strip() != "---":
        return None, {}, 1
    end = next((i for i in range(1, min(len(lines), 300)) if lines[i].strip() == "---"), None)
    if end is None:
        return None, {}, 1
    fm: dict[str, object] = {}
    where: dict[str, int] = {}
    key = None
    for n in range(1, end):
        line = lines[n]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        top = re.match(r"^([A-Za-z_][\w\-]*)\s*:\s*(.*)$", line)
        if top and line[0] not in " \t":
            key, value = top.group(1), top.group(2).strip()
            fm[key] = "" if value in {"|", ">", "|-", ">-", "|+", ">+"} else _unquote(value)
            where[key] = n + 1
        elif key is not None and stripped.startswith("- "):
            current = fm[key]
            items = current if isinstance(current, list) else ([current] if current else [])
            items.append(_unquote(stripped[2:].strip()))
            fm[key] = items
        elif key is not None and isinstance(fm[key], str):
            fm[key] = f"{fm[key]} {stripped}".strip()
    return fm, where, end + 2


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def split_top(text: str) -> list[str]:
    """Split on commas that are not inside brackets (`Bash(git a, b)` stays whole)."""
    out, depth, current = [], 0, []
    for ch in text:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append("".join(current))
            current = []
        else:
            current.append(ch)
    out.append("".join(current))
    return [_unquote(s.strip()) for s in out if s.strip()]


def as_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value]
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("[") and text.endswith("]"):
            text = text[1:-1]
        return split_top(text)
    return []


def line_of(text: str, *needles: str, start: int = 0) -> int | None:
    """1-based line of the first needle found at or after offset `start`, else None."""
    for needle in needles:
        pos = text.find(needle, start)
        if pos >= 0:
            return text.count("\n", 0, pos) + 1
    return None


def json_line(text: str, value: str, start: int = 0) -> int | None:
    """Line of a JSON string value as written in the file (escaped as JSON would write it)."""
    return line_of(text, json.dumps(value), json.dumps(value, ensure_ascii=False), start=start)


# ------------------------------------------------------------------ references
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
TICKED = re.compile(r"`([^`\n]+)`")
IMPORT = re.compile(r"(?:^|(?<=\s))@([\w./\-]+\.(?:md|txt|json|ya?ml|toml))\b")
REF_EXT = {
    ".md", ".txt", ".json", ".yml", ".yaml", ".toml", ".py", ".sh", ".ts", ".tsx", ".js", ".mjs",
    ".cjs", ".html", ".css", ".sql", ".cfg", ".ini",
}  # fmt: skip
NO_GLOB = re.compile(r"[*?{}<>|\s$\\]")


def references(comp: Component) -> list[tuple[str, str, int]]:
    """(kind, target, line): kind 'link' for a Markdown link or `@file` import, 'inline' for a
    path-like inline code span. Fenced code blocks are skipped. Bounded per file."""
    out: list[tuple[str, str, int]] = []
    if comp.text is None:
        return out
    fenced = False
    for number, raw in enumerate(comp.text.split("\n"), start=1):
        if number < comp.body_line:
            continue
        if raw.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced or len(raw) > MAX_LINE:
            continue
        for target in LINK.findall(raw):
            out.append(("link", target, number))
        bare = TICKED.sub(" ", raw)
        for target in IMPORT.findall(bare):
            out.append(("link", target, number))
        for span in TICKED.findall(raw):
            out.append(("inline", span.strip(), number))
        if len(out) >= T.AGENT_MAX_REFERENCES * 4:
            break
    return out


def resolve_reference(graph: AgentGraph, comp: Component, target: str, kind: str) -> bool | None:
    """True if it exists, False if it is missing, None if it cannot be judged (a URL, a glob, an
    absolute or home path, a placeholder, a folder the walk skips, or a secret-looking name)."""
    target = target.split("#", 1)[0].split("?", 1)[0].strip()
    if not target or re.match(r"^[A-Za-z][A-Za-z0-9+.\-]*:", target) or NO_GLOB.search(target):
        return None
    if target.startswith(("/", "~", "@", "#")):
        return None
    if kind == "inline" and "/" not in target and PurePosixPath(target).suffix not in REF_EXT:
        return None
    if (
        kind == "inline"
        and "/" in target
        and PurePosixPath(target).suffix == ""
        and (not target.endswith("/"))
    ):
        return None  # `docs/ADR` could be a phrase, not a path
    here = str(PurePosixPath(comp.path).parent)
    bases = [here] if here != "." else []
    bases.append("")
    for base in bases:
        joined = (PurePosixPath(base) / target) if base else PurePosixPath(target)
        norm = normalise_path(str(joined))
        if norm is None or not can_judge(norm):
            return None
        if graph.exists(norm.rstrip("/")):
            return True
    return False if graph.complete else None


def can_judge(norm: str) -> bool:
    """False for a path the file walk never lists (skipped folders, secret-looking names)."""
    return not (
        norm.split("/", 1)[0].lower() in facts_mod.SKIP or is_sensitive(norm.split("/")[0])
        or is_sensitive(norm.rsplit("/", 1)[-1])
    )  # fmt: skip


def normalise_path(path: str) -> str | None:
    parts: list[str] = []
    for piece in path.replace("\\", "/").split("/"):
        if piece in ("", "."):
            continue
        if piece == "..":
            if not parts:
                return None  # leaves the repository
            parts.pop()
        else:
            parts.append(piece)
    return "/".join(parts)
