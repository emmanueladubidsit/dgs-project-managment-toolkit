"""Defensive parsing of dependency manifests. Only names and version specifiers are kept —
never source code. Every parser tolerates malformed input and returns what it can."""

import json
import re
import tomllib
from pathlib import Path

from app.services.repo_analyzer.safe_read import read_regular

MAX_MANIFEST_BYTES = 512 * 1024
MAX_DEPS = 150
MAX_TEXT = 200  # name, version, main, script and entry-point strings stored in facts
MAX_LIST = 20  # script names / entry points / tools kept per manifest

MANIFEST_NAMES = {
    "package.json": "npm",
    "pyproject.toml": "python",
    "pipfile": "python",
    "go.mod": "go",
    "cargo.toml": "rust",
    "pom.xml": "maven",
    "build.gradle": "gradle",
    "build.gradle.kts": "gradle",
    "composer.json": "php",
    "gemfile": "ruby",
}
_REQ = re.compile(r"^requirements[\w.\-]*\.txt$", re.I)


def manifest_kind(name: str) -> str | None:
    low = name.lower()
    if low in MANIFEST_NAMES:
        return MANIFEST_NAMES[low]
    if _REQ.match(low):
        return "python"
    if low.endswith(".csproj"):
        return "dotnet"
    return None


def _dep(name: str, version: str = "", dev: bool = False) -> dict:
    return {"name": str(name)[:120], "version": str(version)[:60], "dev": dev}


def _license_text(value) -> str | None:
    """A declared licence as short text (SPDX id or name), or None."""
    if isinstance(value, dict):
        value = value.get("text") or value.get("type")
    return str(value).strip()[:80] if isinstance(value, str) and value.strip() else None


def _package_json(text: str) -> dict:
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("not an object")
    deps = []
    for key, dev in (("dependencies", False), ("devDependencies", True)):
        block = data.get(key)
        if isinstance(block, dict):
            deps += [_dep(k, v if isinstance(v, str) else "", dev) for k, v in block.items()]
    scripts = data.get("scripts")
    return {
        "name": data.get("name") if isinstance(data.get("name"), str) else None,
        "version": data.get("version") if isinstance(data.get("version"), str) else None,
        "dependencies": deps,
        "scripts": sorted(scripts)[:20] if isinstance(scripts, dict) else [],
        "entry_points": [data["main"]] if isinstance(data.get("main"), str) else [],
        "license": _license_text(data.get("license")),
    }


_PEP508 = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._\-]*)(?:\[[^\]]*\])?\s*([^;#]*)")


def _pep508(line: str, dev: bool = False) -> dict | None:
    m = _PEP508.match(line)
    return _dep(m.group(1), m.group(2).strip(), dev) if m else None


def _pyproject(text: str) -> dict:
    data = tomllib.loads(text)
    project = data.get("project", {}) if isinstance(data.get("project"), dict) else {}
    deps = [d for x in project.get("dependencies", []) if (d := _pep508(str(x)))]
    optional = project.get("optional-dependencies", {})
    if isinstance(optional, dict):
        for items in optional.values():
            deps += [d for x in items if (d := _pep508(str(x), True))]
    groups = data.get("dependency-groups", {})
    if isinstance(groups, dict):
        for items in groups.values():
            deps += [d for x in items if isinstance(x, str) and (d := _pep508(x, True))]
    poetry = data.get("tool", {}).get("poetry", {}) if isinstance(data.get("tool"), dict) else {}
    if isinstance(poetry.get("dependencies"), dict):
        deps += [
            _dep(k, v if isinstance(v, str) else "")
            for k, v in poetry["dependencies"].items()
            if k.lower() != "python"
        ]
    scripts = project.get("scripts")
    tool = data.get("tool", {}) if isinstance(data.get("tool"), dict) else {}
    return {
        "name": project.get("name") or poetry.get("name"),
        "version": project.get("version") or poetry.get("version"),
        "dependencies": deps,
        "tools": [t for t in ("uv", "poetry", "ruff", "pytest", "mypy", "black") if t in tool],
        "entry_points": sorted(scripts)[:10] if isinstance(scripts, dict) else [],
        "build_backend": (data.get("build-system") or {}).get("build-backend"),
        "license": _license_text(project.get("license") or poetry.get("license")),
    }


def _requirements(text: str) -> dict:
    deps = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith(("-", "git+", "http")):
            continue
        if d := _pep508(line):
            deps.append(d)
    return {"dependencies": deps}


def _pipfile(text: str) -> dict:
    data = tomllib.loads(text)
    deps = []
    for key, dev in (("packages", False), ("dev-packages", True)):
        block = data.get(key)
        if isinstance(block, dict):
            deps += [_dep(k, v if isinstance(v, str) else "", dev) for k, v in block.items()]
    return {"dependencies": deps}


def _go_mod(text: str) -> dict:
    deps, in_block, module = [], False, None
    for raw in text.splitlines():
        line = raw.split("//", 1)[0].strip()
        if line.startswith("module "):
            module = line.split(None, 1)[1]
        elif line.startswith("require ("):
            in_block = True
        elif in_block and line == ")":
            in_block = False
        elif in_block or line.startswith("require "):
            parts = line.removeprefix("require ").split()
            if len(parts) >= 2:
                deps.append(_dep(parts[0], parts[1]))
    return {"name": module, "dependencies": deps}


def _cargo(text: str) -> dict:
    data = tomllib.loads(text)
    deps = []
    for key, dev in (("dependencies", False), ("dev-dependencies", True)):
        block = data.get(key)
        if isinstance(block, dict):
            for k, v in block.items():
                ver = (
                    v
                    if isinstance(v, str)
                    else (v.get("version", "") if isinstance(v, dict) else "")
                )
                deps.append(_dep(k, ver, dev))
    pkg = data.get("package", {}) if isinstance(data.get("package"), dict) else {}
    return {
        "name": pkg.get("name"),
        "version": pkg.get("version"),
        "dependencies": deps,
        "license": _license_text(pkg.get("license")),
    }


def _pom(text: str) -> dict:
    deps = [
        _dep(f"{g}:{a}", v or "")
        for g, a, v in re.findall(
            r"<dependency>\s*<groupId>([^<]+)</groupId>\s*<artifactId>([^<]+)</artifactId>"
            r"(?:\s*<version>([^<]*)</version>)?",
            text,
        )
    ]
    return {"dependencies": deps}


def _gradle(text: str) -> dict:
    deps = [
        _dep(f"{g}:{a}", v, dev="test" in cfg.lower())
        for cfg, g, a, v in re.findall(
            r"\b(\w*[iI]mplementation|api|compileOnly|runtimeOnly|\w*[tT]estImplementation)"
            r"\s*\(?\s*['\"]([\w.\-]+):([\w.\-]+)(?::([\w.\-+]+))?['\"]",
            text,
        )
    ]
    return {"dependencies": deps}


def _composer(text: str) -> dict:
    data = json.loads(text)
    deps = []
    for key, dev in (("require", False), ("require-dev", True)):
        block = data.get(key) if isinstance(data, dict) else None
        if isinstance(block, dict):
            deps += [
                _dep(k, v if isinstance(v, str) else "", dev)
                for k, v in block.items()
                if k != "php"
            ]
    return {
        "name": data.get("name") if isinstance(data, dict) else None,
        "dependencies": deps,
        "license": _license_text(data.get("license")) if isinstance(data, dict) else None,
    }


def _gemfile(text: str) -> dict:
    deps = [
        _dep(n, v or "")
        for n, v in re.findall(
            r"^\s*gem\s+['\"]([\w.\-]+)['\"](?:\s*,\s*['\"]([^'\"]+)['\"])?", text, re.M
        )
    ]
    return {"dependencies": deps}


def _csproj(text: str) -> dict:
    deps = [
        _dep(n, v)
        for n, v in re.findall(
            r'<PackageReference\s+Include="([^"]+)"(?:\s+Version="([^"]*)")?', text
        )
    ]
    return {"dependencies": deps}


_PARSERS = {
    "package.json": _package_json,
    "pyproject.toml": _pyproject,
    "pipfile": _pipfile,
    "go.mod": _go_mod,
    "cargo.toml": _cargo,
    "pom.xml": _pom,
    "build.gradle": _gradle,
    "build.gradle.kts": _gradle,
    "composer.json": _composer,
    "gemfile": _gemfile,
}


def _bounded_text(value) -> str | None:
    return value.strip()[:MAX_TEXT] if isinstance(value, str) and value.strip() else None


def _bound_summary(parsed: dict) -> dict:
    """Length-cap every repo-derived string kept from a manifest (the repository is untrusted),
    and force the expected types."""
    for key in ("name", "version", "build_backend"):
        if key in parsed:
            parsed[key] = _bounded_text(parsed[key])
    for key in ("scripts", "entry_points", "tools"):
        if key in parsed:
            items = parsed[key] if isinstance(parsed[key], list) else []
            parsed[key] = [t for x in items[:MAX_LIST] if (t := _bounded_text(x))]
    return parsed


def parse_manifest(path: Path, rel: str) -> tuple[dict, str | None]:
    """Parse one manifest file. Returns (summary, raw text or None). Never raises."""
    kind = manifest_kind(path.name) or "unknown"
    base = {"path": rel, "type": kind, "name": None, "version": None, "dependencies": []}
    data = read_regular(path, MAX_MANIFEST_BYTES)  # refuses links and non-regular files
    if data is None:
        return {**base, "note": "Could not be read."}, None
    if len(data) > MAX_MANIFEST_BYTES:
        return {**base, "note": "Skipped: larger than 512 KB."}, None
    text = data.decode("utf-8", "replace")
    low = path.name.lower()
    parser = _PARSERS.get(low) or (_requirements if _REQ.match(low) else _csproj)
    try:
        parsed = parser(text)
    except (ValueError, tomllib.TOMLDecodeError, TypeError, AttributeError):
        return {**base, "note": "Could not be parsed."}, text
    deps = parsed.pop("dependencies", [])
    parsed = _bound_summary(parsed)
    out = {**base, **{k: v for k, v in parsed.items() if v}}
    out["dependency_count"] = len(deps)
    out["dependencies"] = deps[:MAX_DEPS]
    if len(deps) > MAX_DEPS:
        out["dependencies_truncated"] = True
    return out, text
