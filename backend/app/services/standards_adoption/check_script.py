"""The text of `check_standards.py` that the kit carries (ADR 0020). It is a fixed template: no
project text is placed in it. The script it produces uses only the Python standard library, reads
files and writes nothing."""

CHECK_STANDARDS_PY = '''#!/usr/bin/env python3
"""Read-only check of this standards folder. Standard library only; it writes nothing and runs no
other program. Usage: python3 check_standards.py [--json]

It checks that the kit's files exist, that every Markdown link inside the folder resolves, that
manifest.json is readable, and reports which files have changed since they were added (changes
are normal once the work starts; they are information, not failures)."""

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
REQUIRED = (
    "README.md", "AGENT_INSTRUCTIONS.md", "adoption-plan.md", "target-structure.md",
    "code-hygiene.md", "collaboration.md", "review-baseline.json", "manifest.json",
)
LINK = re.compile(r"\\[[^\\]]*\\]\\(([^)\\s]+)\\)")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check() -> dict:
    problems: list[str] = []
    info: list[str] = []
    for name in REQUIRED:
        if not (HERE / name).is_file():
            problems.append(f"Missing file: {name}")
    for md in sorted(HERE.glob("*.md")):
        for target in LINK.findall(md.read_text(encoding="utf-8", errors="replace")):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            path = (md.parent / target.split("#", 1)[0]).resolve()
            if not path.is_relative_to(PROJECT) or not path.exists():
                problems.append(f"Broken link in {md.name}: {target}")
    manifest = HERE / "manifest.json"
    changed = []
    if manifest.is_file():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            for entry in data.get("files", []):
                target = (PROJECT / entry["path"]).resolve()
                if not target.is_relative_to(PROJECT):
                    problems.append("manifest.json names a path outside the project")
                elif not target.is_file():
                    info.append(f"Removed since it was added: {entry['path']}")
                elif sha256(target) != entry["sha256"]:
                    changed.append(entry["path"])
        except (OSError, ValueError, KeyError, TypeError):
            problems.append("manifest.json cannot be read")
    info += [f"Changed since it was added: {p}" for p in changed]
    return {"ok": not problems, "problems": problems, "info": info}


def main() -> int:
    result = check()
    if "--json" in sys.argv[1:]:
        print(json.dumps(result, indent=2))
    else:
        for line in result["problems"]:
            print("PROBLEM:", line)
        for line in result["info"]:
            print("note:", line)
        print("OK" if result["ok"] else "Not OK")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
'''
