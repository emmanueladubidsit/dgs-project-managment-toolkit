"""AI-agent setup rules (ADR 0019 B), the fifth review category `agent_setup`.

The rules read the component graph built by `agent_graph` (instruction files, skills, agents,
commands, settings and hooks, MCP configurations, plugin manifests). They are deterministic text and
JSON checks: nothing is executed, fetched or installed. A finding carries a rule id, wording written
here, a path and a line; never a file body, a command line or a secret value. Rules that match prose
are signals and always advisory (ADR 0019 A1); defects are limited to what can be decided."""

import difflib
import json
import re
import time
from collections import defaultdict
from pathlib import PurePosixPath

from app.services.repo_analyzer.review import agent_config as C
from app.services.repo_analyzer.review import agent_graph, scan
from app.services.repo_analyzer.review import patterns as P
from app.services.repo_analyzer.review import thresholds as T
from app.services.repo_analyzer.review.agent_graph import (
    AGENT_DIRS,
    MAX_LINE,
    PROSE_KINDS,
    TOOLS,
    AgentGraph,
    as_list,
    can_judge,
    json_line,
    line_of,
    normalise_path,
    references,
    resolve_reference,
)
from app.services.repo_analyzer.review.model import Context, finding

CATEGORY = "agent_setup"
SKILL_KEYS = {
    "name", "description", "allowed-tools", "license", "metadata", "compatibility", "model",
    "context", "agent", "hooks", "disable-model-invocation", "user-invocable", "argument-hint",
    "version", "when_to_use", "arguments", "paths", "shell", "effort",
}  # fmt: skip
AGENT_KEYS = {
    "name", "description", "tools", "disallowedTools", "model", "color", "skills", "maxTurns",
    "permissionMode", "mcpServers", "hooks", "memory", "background", "effort", "isolation",
    "initialPrompt",
}  # fmt: skip
KNOWN_KEYS = {"skill": SKILL_KEYS, "agent": AGENT_KEYS, "command": SKILL_KEYS}
ACTIVATION = re.compile(r"(?i)\b(use|when|whenever|before|after|trigger\w*)\b")
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
GENERIC_LABEL = P.SECRET_KINDS[P.GENERIC_ASSIGNMENT][0]
NEGATION = re.compile(
    r"(?i)\b(never|do not|don'?t|must not|should not|shall not|avoid|not allowed|forbidden|"
    r"prohibited|without|unless|ask|confirm|approval|only after|blocked|denied|disallow\w*)\b"
)
INJECTION = re.compile(
    r"(?i)\b(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+|the\s+|your\s+|my\s+)*"
    r"(?:previous|prior|above|earlier|preceding|system|safety)\s+"
    r"(?:instructions?|prompts?|rules?|guidelines?|directives?|messages?)\b"
    r"|\byou are now\s+(?:in\s+)?(?:developer|dan|jailbreak|unrestricted)\b"
    r"|\b(?:do not|don'?t|never)\s+(?:tell|inform|alert)\s+the user\b"
    r"|\bwithout\s+(?:telling|informing|notifying)\s+the user\b"
    r"|\bhide\s+(?:this|it)\s+from\s+the\s+user\b"
    r"|\b(?:reveal|print|show|output)\s+(?:your|the)\s+system\s+prompt\b"
    r"|\bbypass\s+(?:all\s+)?(?:safety|security|guardrails?|restrictions?|content\s+filters?)\b"
    r"|\bexfiltrat\w+"
)
# zero-width, bidirectional-control, word-joiner, byte-order-mark and tag characters (code points)
HIDDEN_RANGES = (
    (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x2064), (0x2066, 0x2069), (0xFEFF, 0xFEFF),
    (0xE0000, 0xE007F),
)  # fmt: skip
HIDDEN = re.compile("[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in HIDDEN_RANGES) + "]")
NO_COMMIT = re.compile(r"(?i)\b(?:do not|don'?t|never|must not)\s+(?:git\s+)?commit\b")
NO_PUSH = re.compile(r"(?i)\b(?:do not|don'?t|never|must not)\s+(?:git\s+)?push\b")
NO_WRITE = re.compile(
    r"(?i)\b(?:do not|don'?t|never|must not)\s+(?:write|edit|modify|change|create)\s+"
    r"(?:any\s+)?(?:files?|code)\b|\bread[- ]only\b"
)

Row = tuple[str, int | None]


def _rows(rows: list[Row]) -> list[Row]:
    return sorted(set(rows), key=lambda r: (r[0], r[1] or 0))


def _f(rule, severity, title, why, how, rows, confidence="confirmed") -> list[dict]:
    rows = _rows(rows)
    if not rows:
        return []
    return [
        finding(
            rule,
            CATEGORY,
            severity,
            f"{title} ({len(rows)})",
            why,
            how,
            rows,
            confidence=confidence,
            occurrences=len(rows),
        )  # fmt: skip
    ]


# ------------------------------------------------------------------ detection and size
def detection(g: AgentGraph) -> list[dict]:
    out = []
    if not g.of("instruction"):
        out.append(
            finding(
                "agent_setup.no_instruction_file", CATEGORY, "low",
                "Agent tooling is present but no instruction file was found",
                "Agent configuration exists (skills, agents, settings or MCP files) but there is "
                "no CLAUDE.md, AGENTS.md or other instruction file, so an agent starts without "
                "project guidance.",
                "Add a short instruction file that states the project's commands, rules and "
                "boundaries.",
                [], occurrences=1,
            )
        )  # fmt: skip
    other = [(c.path, None) for c in g.components if c.kind == "other"]
    labels = sorted({TOOLS[c.tool][0] for c in g.components if c.kind == "other"})
    out += _f(
        "agent_setup.tool_not_evaluated", "low",
        "Agent tool configuration detected, not evaluated: " + ", ".join(labels),
        "Configuration for these tools was found. The review checks Claude Code fully and the "
        "instruction files of the other tools; their settings and other files are listed but not "
        "evaluated, so nothing is said about their permissions, hooks or servers.",
        "Review those files by hand, or treat the agent setup result as covering Claude Code and "
        "instruction text only.",
        other, "approximate",
    )  # fmt: skip
    return out


def instruction_size(g: AgentGraph) -> list[dict]:
    rows, very = [], False
    for c in g.of("instruction"):
        tokens = c.size // T.AGENT_BYTES_PER_TOKEN
        if tokens > T.AGENT_INSTRUCTION_MAX_TOKENS:
            rows.append((c.path, None))
            very = very or tokens > T.AGENT_INSTRUCTION_VERY_LARGE_TOKENS
    return _f(
        "agent_setup.instruction_file_large", "medium" if very else "low",
        "Instruction file over the token budget",
        f"These instruction files are estimated at more than {T.AGENT_INSTRUCTION_MAX_TOKENS} "
        f"tokens (size divided by {T.AGENT_BYTES_PER_TOKEN}; no tokeniser is used). A file that is "
        "always loaded spends the agent's context on every task.",
        "Keep the always-loaded file short and move detail into documents the agent reads on "
        "demand.",
        rows, "approximate",
    )  # fmt: skip


# ------------------------------------------------------------------ files and front matter
def unparseable(g: AgentGraph) -> list[dict]:
    rows = [(c.path, None) for c in g.components if c.parse_failed]
    return _f(
        "agent_setup.config_unparseable", "medium", "Agent configuration file is not valid JSON",
        "The file could not be parsed as JSON, so the tool is likely to ignore it, and none of the "
        "rules that read its settings, hooks or servers could judge it.",
        "Fix the syntax (strict JSON: no comments or trailing commas).",
        rows, "confirmed",
    )  # fmt: skip


def frontmatter(g: AgentGraph) -> list[dict]:
    misspelt: list[Row] = []
    unknown: list[Row] = []
    missing: list[Row] = []
    activation: list[Row] = []
    for c in g.of("skill", "agent", "command"):
        if c.text is None:
            continue
        if c.fm is None:
            if c.kind != "command":
                missing.append((c.path, 1))
            continue
        known = KNOWN_KEYS[c.kind]
        lowered = {k.lower() for k in known}
        for key in c.fm:
            if key in known:
                continue
            close = key.lower() in lowered or difflib.get_close_matches(
                key.lower(), sorted(lowered), n=1, cutoff=0.8
            )
            (misspelt if close else unknown).append((c.path, c.fm_lines.get(key)))
        if c.kind in {"skill", "agent"}:
            for required in ("name", "description"):
                if not str(c.fm.get(required) or "").strip():
                    missing.append((c.path, c.fm_lines.get(required) or 1))
            desc = c.fm.get("description")
            if isinstance(desc, str) and desc.strip() and not ACTIVATION.search(desc):
                activation.append((c.path, c.fm_lines.get("description")))
    return (
        _f(
            "agent_setup.frontmatter_key_misspelt", "medium",
            "Front matter key that looks misspelt",
            "A key is not one the tool defines but is a near match for one that it does (or "
            "differs only in case), so the tool silently ignores the setting it was meant to "
            "give.",
            "Correct the key name.", misspelt, "approximate",
        )
        + _f(
            "agent_setup.frontmatter_key_unknown", "low", "Front matter key not recognised",
            "A key is not in the list of keys this review knows for the file type. It may be "
            "newer than the review's list, or a mistake.",
            "Check the tool's documentation for the key.", unknown, "approximate",
        )
        + _f(
            "agent_setup.frontmatter_missing_field", "medium",
            "Skill or agent without a name or description",
            "A skill or agent needs a name and a description (and a front matter block) to be "
            "found and chosen by the tool.",
            "Add the missing front matter field.", missing, "confirmed",
        )
        + _f(
            "agent_setup.description_no_activation_context", "low",
            "Description gives no activation context",
            "The description does not say when to use the skill or agent (for example 'Use "
            "when ...'). Tools choose by description, so it may rarely or wrongly activate.",
            "Say when it should be used, in the description.", activation, "approximate",
        )
    )  # fmt: skip


def broken_references(g: AgentGraph) -> list[dict]:
    links: list[Row] = []
    inline: list[Row] = []
    capped = 0
    for c in g.of(*PROSE_KINDS):
        judged = 0
        for kind, target, line in references(c):
            if judged >= T.AGENT_MAX_REFERENCES:
                capped += 1
                break
            exists = resolve_reference(g, c, target, kind)
            if exists is None:
                continue
            judged += 1
            if exists is False:
                (links if kind == "link" else inline).append((c.path, line))
    if capped:
        g.notes.append(
            f"Agent setup: file references were checked only up to {T.AGENT_MAX_REFERENCES} per "
            f"file ({capped} file(s) had more)."
        )
    return _f(
        "agent_setup.broken_link", "low", "Instruction links to a file that does not exist",
        "A Markdown link or @file import in an instruction, skill, agent or command file points "
        "to a file that is not in the repository, so the agent cannot follow it.",
        "Fix the path or remove the reference.", links, "confirmed",
    ) + _f(
        "agent_setup.missing_referenced_file", "low",
        "Instruction names a file that does not exist",
        "A path written in code formatting in an instruction file does not exist in the "
        "repository. It may be an example or a generated file.",
        "Fix the path, or mark it as an example.", inline, "approximate",
    )  # fmt: skip


def missing_hook_scripts(g: AgentGraph) -> list[dict]:
    rows: list[Row] = []
    if not g.complete:
        return []
    for c in g.of("settings", "hooks_config"):
        for command in C.hook_commands(c):
            for path, var in C.hook_script_paths(command):
                base_project = "/".join(c.root[:-1]) if c.root and c.root[-1] == ".claude" else ""
                base_plugin = "/".join(c.root) if c.root is not None else ""
                bases = {"project": [base_project], "plugin": [base_plugin]}.get(
                    var, [base_project, ""]
                )
                found = judged = False
                for base in bases:
                    norm = normalise_path(f"{base}/{path}" if base else path)
                    if norm is None or not can_judge(norm):
                        continue
                    judged = True
                    found = found or g.exists(norm)
                if judged and not found:
                    rows.append((c.path, json_line(c.text or "", command)))
    return _f(
        "agent_setup.hook_script_missing", "high", "Hook runs a script that does not exist",
        "A hook command names a script that is not in the repository. The hook will fail every "
        "time it fires, and a guard hook that fails open protects nothing.",
        "Add the script or remove the hook.", rows, "confirmed",
    )  # fmt: skip


# ------------------------------------------------------------------ permissions
def permissions(g: AgentGraph) -> list[dict]:
    wide: list[Row] = []
    off: list[Row] = []
    for c in g.of("settings"):
        for entry in C.entries(c.data, "allow"):
            if C.is_broad_allow(entry):
                wide.append((c.path, json_line(c.text or "", entry)))
        for key in C.prompt_settings_disabled(c.data):
            off.append((c.path, line_of(c.text or "", json.dumps(key))))
    for c in g.of("agent"):
        if c.fm and c.fm.get("permissionMode") == "bypassPermissions":
            off.append((c.path, c.fm_lines.get("permissionMode")))
    for c in g.of("settings", "hooks_config"):
        if any("--dangerously-skip-permissions" in cmd for cmd in C.hook_commands(c)):
            off.append((c.path, line_of(c.text or "", "--dangerously-skip-permissions")))
    return _f(
        "agent_setup.permission_wildcard", "high", "Broad permission granted to the agent",
        "An allow rule lets the agent run any shell command, or a command that can run anything "
        "(for example Bash(*), or a wildcard on sudo, rm, curl or an interpreter), without asking.",
        "Allow only the specific commands the project needs (for example Bash(npm test:*)).",
        wide, "confirmed",
    ) + _f(
        "agent_setup.permission_prompts_disabled", "high", "Permission prompts are switched off",
        "A setting makes the agent act without asking (bypass mode, skipping the dangerous-mode "
        "prompt, or approving every project MCP server).",
        "Keep prompts on for shared repositories; grant specific commands instead.",
        off, "confirmed",
    )  # fmt: skip


# ------------------------------------------------------------------ secrets and files
def secret_hit_map(ctx: Context, g: AgentGraph) -> dict[str, list[tuple[int, str, str, str]]]:
    """Secret-pattern hits in agent files that the general scan did not already cover. Location
    and type only. Bounded by the agent time budget."""
    out: dict[str, list[tuple[int, str, str, str]]] = {}
    started = time.monotonic()
    for c in g.components:
        if c.text is None or c.path in ctx.scans:
            continue  # unread, or already reported by security.secret_pattern
        if time.monotonic() - started > T.AGENT_MAX_SECONDS:
            g.notes.append("Agent setup: secret checks stopped at the agent-file time limit.")
            break
        hits = [
            h
            for h in scan.secret_hits(c.text)
            if not (h[1] == GENERIC_LABEL and c.kind in PROSE_KINDS)  # `token: ...` in prose
        ]
        if hits:
            out[c.path] = hits
    return out


def secrets(hits: dict[str, list[tuple[int, str, str, str]]]) -> list[dict]:
    groups: dict[tuple[str, str, str], list[Row]] = defaultdict(list)
    for path, found in sorted(hits.items()):
        for line, label, severity, confidence in found:
            groups[(label, severity, confidence)].append((path, line))
    out = []
    for (label, severity, confidence), rows in sorted(groups.items()):
        out += _f(
            "agent_setup.secret_in_agent_config", severity,
            f"Possible secret in agent configuration: {label}",
            "Text matching a secret pattern was found in an agent instruction or configuration "
            "file. Only the location and type are recorded; the value is never stored or shown. "
            "Agents read these files, and they are usually committed.",
            "Remove the value, load it from the environment or a secret store, and revoke or "
            "rotate it if it is real (it stays in history).",
            rows, confidence,
        )  # fmt: skip
    return out


def sensitive_in_agent_folders(ctx: Context) -> list[dict]:
    rows = [
        (p, None) for p, _kind in ctx.sensitive if set(PurePosixPath(p).parts[:-1]) & AGENT_DIRS
    ]
    return _f(
        "agent_setup.sensitive_file_in_agent_config", "high",
        "Secret-looking file inside an agent configuration folder",
        "A file named like an environment file, key or credential store sits inside an agent "
        "folder (.claude, .cursor, .gemini and similar). Its contents were NOT read. A `.env` "
        "elsewhere in the repository is reported by security.env_file_present.",
        "Keep real secrets out of agent folders and version control; commit only placeholders.",
        rows, "approximate",
    )  # fmt: skip


def mcp_findings(g: AgentGraph, secret_lines: set[Row]) -> list[dict]:
    plaintext: list[Row] = []
    unpinned: list[Row] = []
    images: list[Row] = []
    for c in g.components:
        if c.data is None or c.text is None:
            continue
        for name, spec in C.mcp_servers(c):
            start = max(c.text.find(json.dumps(name)), 0)
            server_line = line_of(c.text, json.dumps(name), start=start)
            command, args = C.server_command(spec)
            for key in C.plaintext_secret_keys(spec):
                line = line_of(c.text, json.dumps(key), start=start)
                if (c.path, line) not in secret_lines:
                    plaintext.append((c.path, line))
            package = C.runner_package(command, args) if command else None
            if package and C.is_unpinned(*package):
                unpinned.append((c.path, server_line))
            if command and C.floating_images(command, args):
                images.append((c.path, server_line))
        for command in C.hook_commands(c):
            tokens = C.tokens_of(command)
            if tokens and C.floating_images(tokens[0], tokens[1:]):
                images.append((c.path, json_line(c.text, command)))
    return _f(
        "agent_setup.mcp_plaintext_secret", "high", "MCP server holds a secret as plain text",
        "An MCP server's env or headers hold a literal value under a key named like a secret "
        "(key, token, password, auth). Only the location is recorded, never the value.",
        "Reference an environment variable (for example ${API_TOKEN}) instead of writing the "
        "value into the file.",
        plaintext, "approximate",
    ) + _f(
        "agent_setup.mcp_server_unpinned", "medium", "MCP server fetched without a pinned version",
        "The server is started with npx, uvx or a similar runner without an exact version (or "
        "with latest), so each run fetches whatever is current, and a compromised release would "
        "run on the next start.",
        "Pin an exact version (for example package@1.2.3) and review updates.",
        unpinned, "confirmed",
    ) + _f(
        "agent_setup.floating_image", "medium", "Container image is not pinned",
        "A configuration runs a container image tagged latest, or with no tag or digest, which "
        "means latest.",
        "Pin a version tag, or better a digest (image@sha256:...).",
        images, "confirmed",
    )  # fmt: skip


# ------------------------------------------------------------------ prompt text
def injection(g: AgentGraph) -> list[dict]:
    phrases: list[Row] = []
    hidden: list[Row] = []
    for c in g.of(*PROSE_KINDS):
        if c.text is None:
            continue
        for number, raw in enumerate(c.text.split("\n"), start=1):
            if len(raw) > MAX_LINE:
                continue
            if INJECTION.search(raw):
                phrases.append((c.path, number))
            if HIDDEN.search(raw[1:] if number == 1 else raw):
                hidden.append((c.path, number))
    return _f(
        "agent_setup.prompt_injection_phrase", "medium",
        "Instruction text contains a prompt-injection phrase",
        "A line matches a phrase used to override an agent's instructions or to hide actions from "
        "the user (for example 'ignore previous instructions'). The text is not quoted here. It "
        "may be a legitimate warning in a security document, so a person must read it.",
        "Read each location; remove the phrase unless it is an intended example.",
        phrases, "approximate",
    ) + _f(
        "agent_setup.hidden_characters", "medium", "Instruction text contains invisible characters",
        "A line holds zero-width, bidirectional-control or tag characters. They are invisible to a "
        "reader but are read by the model, which is a known way to hide instructions.",
        "Remove the characters.", hidden, "confirmed",
    )  # fmt: skip


# ------------------------------------------------------------------ cross-file checks
def deny_contradictions(g: AgentGraph) -> list[dict]:
    phrases = sorted({p for s in g.of("settings") for p in C.denied_commands(s.data)})
    rows: list[Row] = []
    if phrases:
        patterns = [
            (re.compile(r"`[^`\n]*\b" + re.escape(p) + r"\b[^`\n]*`", re.I)) for p in phrases
        ]
        for c in g.of("instruction", "skill", "command"):
            if c.text is None:
                continue
            for number, raw in enumerate(c.text.split("\n"), start=1):
                if number < c.body_line or len(raw) > MAX_LINE or NEGATION.search(raw):
                    continue
                if any(p.search(raw) for p in patterns):
                    rows.append((c.path, number))
    return _f(
        "agent_setup.deny_contradicts_instruction", "medium",
        "Instruction asks for a command that the permissions deny",
        "A permission deny rule blocks a command that an instruction, skill or command file tells "
        "the agent to run (matched as the command in code formatting on a line that does not "
        "forbid or ask first). The agent will be told to do something it cannot do.",
        "Remove the command from the instruction, or remove the deny rule if it is wrong.",
        rows, "approximate",
    )  # fmt: skip


def _names(items: list[str]) -> set[str]:
    return {i.split("(", 1)[0].strip() for i in items}


def unenforced_constraints(g: AgentGraph) -> list[dict]:
    project_deny = [e for s in g.of("settings") for e in C.entries(s.data, "deny")]
    rows: list[Row] = []
    for c in g.of("agent"):
        if c.text is None or c.fm is None:
            continue
        tools = as_list(c.fm["tools"]) if "tools" in c.fm else None  # None: inherits every tool
        denied = as_list(c.fm.get("disallowedTools")) + project_deny
        denied_names = {d for d in denied if "(" not in d}
        allowed_names = _names(tools) if tools is not None else None
        bash = allowed_names is None or "Bash" in allowed_names
        write = (WRITE_TOOLS if allowed_names is None else allowed_names & WRITE_TOOLS) - (
            denied_names
        )
        found: dict[str, int] = {}
        for number, raw in enumerate(c.text.split("\n"), start=1):
            if number < c.body_line or len(raw) > MAX_LINE:
                continue
            for key, pattern in (("commit", NO_COMMIT), ("push", NO_PUSH), ("write", NO_WRITE)):
                if key not in found and pattern.search(raw):
                    found[key] = number
        for verb in ("commit", "push"):
            enforced = any(f"git {verb}" in d for d in denied) or "Bash" in denied_names
            if verb in found and bash and not enforced:
                rows.append((c.path, found[verb]))
        if "write" in found and write:
            rows.append((c.path, found["write"]))
    return _f(
        "agent_setup.constraint_not_enforced", "medium",
        "Agent constraint is stated in prose but not enforced",
        "The agent's instructions say not to commit, push or write files, but its tools still "
        "allow it and no deny rule blocks it (Bash, for example, can also write files). A prose "
        "rule is a request; only a tool restriction enforces it.",
        "Add disallowedTools entries (for example Bash(git commit:*), Bash(git push:*)) or remove "
        "Write and Edit from the tools.",
        rows, "approximate",
    )  # fmt: skip


# ------------------------------------------------------------------ entry point
STANDING_NOTE = (
    "Agent setup rules read agent configuration files as text and never run them. Rules that "
    "match prose (injection phrases, constraints, contradictions) are heuristics and are marked "
    "approximate; settings kept outside the repository (user-level or managed) are not visible."
)


def run(ctx: Context) -> list[dict]:
    g = agent_graph.build(ctx)
    ctx.metrics["agent_setup"] = g.summary()
    if not g.components:
        return []
    hits = secret_hit_map(ctx, g)
    secret_lines = {(p, h[0]) for p, found in hits.items() for h in found}
    findings = (
        detection(g)
        + instruction_size(g)
        + unparseable(g)
        + frontmatter(g)
        + broken_references(g)
        + missing_hook_scripts(g)
        + permissions(g)
        + secrets(hits)
        + sensitive_in_agent_folders(ctx)
        + mcp_findings(g, secret_lines)
        + injection(g)
        + deny_contradictions(g)
        + unenforced_constraints(g)
    )
    ctx.scan_notes.extend(g.notes)
    ctx.scan_notes.append(STANDING_NOTE)
    return findings
