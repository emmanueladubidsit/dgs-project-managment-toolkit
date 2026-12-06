"""Pure helpers over parsed agent configuration (ADR 0019 B): permissions, hooks, MCP servers and
container images. They look at parsed JSON and at text only. Nothing here runs a command, and no
value is returned that a finding could carry: they return names, counts and positions."""

import re
import shlex
from pathlib import PurePosixPath

from app.services.repo_analyzer.review.agent_graph import Component

# ------------------------------------------------------------------ permissions
WILDCARD_INNER = {"", "*", ":*", "**", "*:*"}
DANGEROUS_COMMANDS = {
    "sudo", "rm", "sh", "bash", "zsh", "eval", "curl", "wget", "ssh", "chmod", "chown", "dd", "nc",
    "python", "python3", "node", "perl", "ruby", "env", "xargs",
}  # fmt: skip


def permissions(data: object) -> dict:
    block = data.get("permissions") if isinstance(data, dict) else None
    return block if isinstance(block, dict) else {}


def entries(data: object, key: str) -> list[str]:
    value = permissions(data).get(key)
    return [e for e in value if isinstance(e, str)] if isinstance(value, list) else []


def is_broad_allow(entry: str) -> bool:
    """`*`, bare `Bash`, `Bash(*)`, or a wildcard on a command that can run anything."""
    e = entry.strip()
    if e in {"*", "Bash"}:
        return True
    m = re.fullmatch(r"Bash\((.*)\)", e)
    if not m:
        return False
    inner = m.group(1).strip()
    if inner in WILDCARD_INNER:
        return True
    m2 = re.fullmatch(r"(\S+)\s*(?::\*|\s\*)", inner)
    return bool(m2 and m2.group(1) in DANGEROUS_COMMANDS)


def prompt_settings_disabled(data: object) -> list[str]:
    """Names of the settings that switch permission prompts off."""
    if not isinstance(data, dict):
        return []
    mode = permissions(data).get("defaultMode") or data.get("defaultMode")
    out = ["defaultMode"] if mode == "bypassPermissions" else []
    for key in ("skipDangerousModePermissionPrompt", "enableAllProjectMcpServers"):
        if data.get(key) is True:
            out.append(key)
    return out


def denied_commands(data: object) -> list[str]:
    """Command phrases a deny list blocks, e.g. `Bash(git push:*)` gives `git push`."""
    out = []
    for e in entries(data, "deny"):
        m = re.fullmatch(r"Bash\((.+?)(?::\*|\s\*)?\)", e.strip())
        if m and m.group(1).strip() not in WILDCARD_INNER:
            out.append(m.group(1).strip())
    return out


# ------------------------------------------------------------------ hooks
SCRIPT_EXT = {
    ".sh", ".bash", ".zsh", ".py", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl", ".ps1", ".bat",
}  # fmt: skip
PROJECT_VARS = ("${CLAUDE_PROJECT_DIR}", "$CLAUDE_PROJECT_DIR")
PLUGIN_VARS = ("${CLAUDE_PLUGIN_ROOT}", "$CLAUDE_PLUGIN_ROOT")
MAX_JSON_DEPTH = 12


def hook_commands(comp: Component) -> list[str]:
    data = comp.data
    if not isinstance(data, dict):
        return []
    out: list[str] = []

    def walk(node: object, depth: int) -> None:
        if depth > MAX_JSON_DEPTH:
            return
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "command" and isinstance(value, str):
                    out.append(value)
                else:
                    walk(value, depth + 1)
        elif isinstance(node, list):
            for value in node:
                walk(value, depth + 1)

    block = data.get("hooks")
    if block is None and comp.kind == "hooks_config":
        block = data
    walk(block, 0)
    status = data.get("statusLine")
    if (
        comp.kind == "settings"
        and isinstance(status, dict)
        and isinstance(status.get("command"), str)
    ):
        out.append(status["command"])
    return out


def tokens_of(command: str) -> list[str]:
    try:
        return shlex.split(command)
    except ValueError:
        return command.split()


def hook_script_paths(command: str) -> list[tuple[str, str | None]]:
    """(path, variable) for script-looking tokens of a hook command; the variable is 'project' or
    'plugin' when the path starts with that folder variable. Nothing is run or expanded."""
    out = []
    for token in tokens_of(command):
        if token.startswith("-") or "://" in token or re.search(r"\s", token):
            continue
        var = None
        for names, label in ((PROJECT_VARS, "project"), (PLUGIN_VARS, "plugin")):
            for name in names:
                if name in token:
                    token, var = token.replace(name, ""), label
        if not token or "$" in token or token.startswith("~") or re.search(r"[*?{}<>|]", token):
            continue
        if PurePosixPath(token).suffix.lower() not in SCRIPT_EXT:
            continue
        if token.startswith("/") and var is None:
            continue  # an absolute path outside the repository cannot be judged
        out.append((token.lstrip("/") if var else token, var))
    return out


# ------------------------------------------------------------------ MCP servers
SECRET_KEY = re.compile(
    r"(?i)(api[_-]?key|token|secret|passw|credential|auth|bearer|private[_-]?key|\bpat\b|"
    r"_key$|^key$)"
)
PLACEHOLDER = re.compile(
    r"(?i)^(\$|<|\{\{|%|xxx|\*{3}|your[-_ ]|change[-_]?me|placeholder|example|dummy|todo|redacted|"
    r"\.\.\.|null$|none$|true$|false$)"
)
NPM_PINNED = re.compile(r"^v?\d+\.\d+\.\d+([\-+][\w.\-]+)?$")


def _is_server(value: object) -> bool:
    return isinstance(value, dict) and ("command" in value or "url" in value)


def mcp_servers(comp: Component) -> list[tuple[str, dict]]:
    data = comp.data
    if not isinstance(data, dict):
        return []
    for key in ("mcpServers", "servers"):
        block = data.get(key)
        if isinstance(block, dict):
            return [(n, s) for n, s in block.items() if isinstance(s, dict)]
    if comp.kind == "mcp_config":  # a bare map of servers (the plugin `.mcp.json` form)
        return [(n, s) for n, s in data.items() if _is_server(s)]
    return []


def server_command(spec: dict) -> tuple[str, list[str]]:
    command = spec.get("command")
    args = spec.get("args")
    clean = []
    if isinstance(args, list):
        clean = [str(a) for a in args if isinstance(a, str | int | float)]
    return (command if isinstance(command, str) else ""), clean


def _first_package(args: list[str], value_flags: set[str]) -> str | None:
    skip_next = False
    for i, a in enumerate(args):
        if skip_next:
            skip_next = False
            continue
        flag, _, value = a.partition("=")
        if flag in value_flags:
            if value:
                return value
            return args[i + 1] if i + 1 < len(args) else None
        if a.startswith("-"):
            continue
        return a
    return None


def runner_package(command: str, args: list[str]) -> tuple[str, str] | None:
    """(ecosystem, package spec) when the command fetches and runs a package (npx, bunx, pnpm dlx,
    npm exec, yarn dlx, uvx, pipx run, uv tool run); None otherwise."""
    cmd = re.sub(r"\.(cmd|exe|bat)$", "", PurePosixPath(command.replace("\\", "/")).name.lower())
    spec: str | None = None
    ecosystem = "npm"
    if cmd in {"npx", "bunx"}:
        spec = _first_package(args, {"-p", "--package"})
    elif cmd in {"pnpm", "yarn", "npm", "bun"} and args[:1] in (["dlx"], ["exec"], ["x"]):
        spec = _first_package(args[1:], {"-p", "--package"})
    elif cmd == "uvx":
        ecosystem, spec = "pypi", _first_package(args, {"--from", "--with"})
    elif cmd == "pipx" and args[:1] == ["run"]:
        ecosystem, spec = "pypi", _first_package(args[1:], {"--spec"})
    elif cmd == "uv" and args[:2] == ["tool", "run"]:
        ecosystem, spec = "pypi", _first_package(args[2:], {"--from"})
    return (ecosystem, spec) if spec else None


def is_unpinned(ecosystem: str, spec: str) -> bool:
    """No exact version: no version, `latest`/`next`, a range or a tag. Local paths, URLs and git
    references are not judged."""
    if spec.startswith((".", "/", "file:", "git+", "http")) or "://" in spec or "$" in spec:
        return False
    if ecosystem == "npm":
        body = spec[1:] if spec.startswith("@") else spec
        if "@" not in body:
            return True
        return not NPM_PINNED.match(body.rsplit("@", 1)[1])
    m = re.search(r"(?:==|@)\s*(\S+)$", spec)
    return not (m and re.match(r"^v?\d", m.group(1)) and "*" not in m.group(1))


def plaintext_secret_keys(spec: dict) -> list[str]:
    """Names (never values) of env or header entries that look secret and hold a literal value."""
    out = []
    for block in ("env", "headers"):
        values = spec.get(block)
        if not isinstance(values, dict):
            continue
        for key, value in values.items():
            if (
                isinstance(value, str)
                and len(value) >= 8
                and SECRET_KEY.search(str(key))
                and "${" not in value
                and not PLACEHOLDER.match(value.strip())
            ):
                out.append(str(key))
    return out


# ------------------------------------------------------------------ container images
IMAGE_VALUE_FLAGS = {
    "-e", "--env", "-v", "--volume", "-p", "--publish", "--name", "--network", "--net", "-w",
    "--workdir", "-u", "--user", "--mount", "--entrypoint", "--env-file", "-l", "--label",
    "--platform", "--add-host", "--cap-add", "--cap-drop", "-m", "--memory", "--cpus", "--restart",
    "--pull", "--hostname", "-h",
}  # fmt: skip


def floating_images(command: str, args: list[str]) -> int:
    """How many images are not pinned: an explicit `:latest`, or a `docker run` image with no tag
    and no digest (which means latest)."""
    tokens = [command, *args]
    found = {t for t in tokens if t.endswith(":latest") and not t.startswith("-") and " " not in t}
    if PurePosixPath(command.replace("\\", "/")).name.lower() in {"docker", "podman"}:
        found |= _untagged_run_image(args)
    return len(found)


def _untagged_run_image(args: list[str]) -> set[str]:
    if "run" not in args:
        return set()
    skip = False
    for t in args[args.index("run") + 1 :]:
        if skip:
            skip = False
            continue
        if t.startswith("-"):
            skip = "=" not in t and t in IMAGE_VALUE_FLAGS
            continue
        pinned = ":" in t.rsplit("/", 1)[-1] or "@sha256:" in t or "$" in t
        return set() if pinned else {t}
    return set()
