"""Secret-looking files, by NAME only. These files are never opened (ADR 0005, ADR 0015): the
review can say that `.env` exists, never what is in it."""

import os
import re
from pathlib import Path

from app.services.files import is_sensitive
from app.services.repo_analyzer import facts as facts_mod
from app.services.repo_analyzer.review import thresholds as T

TEMPLATE = re.compile(r"\.(example|sample|template|dist|tpl|defaults?)$", re.I)
ENV_FILE = re.compile(r"^\.env($|\.)", re.I)
KEY_FILE = re.compile(
    r"(\.(pem|key|p12|pfx|kdbx|jks|keystore)$|^id_(rsa|dsa|ecdsa|ed25519)$)", re.I
)
MAX_ENTRIES = 50_000


def classify(name: str) -> str | None:
    """'env' | 'key' | 'credential' for a secret-looking, non-template name; else None."""
    if not is_sensitive(name) or TEMPLATE.search(name) or name.lower().endswith(".pub"):
        return None
    if ENV_FILE.match(name):
        return "env"
    if KEY_FILE.search(name):
        return "key"
    return "credential"


def find_sensitive(root: Path) -> list[tuple[str, str]]:
    """(relative path, kind) for secret-looking files, skipping the same folders as the facts
    walk and never following links. Only directory listings are read."""
    found: list[tuple[str, str]] = []
    seen = 0
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        here = Path(dirpath)
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d.lower() not in facts_mod.SKIP
            and not is_sensitive(d)
            and not (here / d).is_symlink()
        )
        for name in sorted(filenames):
            seen += 1
            if seen > MAX_ENTRIES or len(found) >= T.MAX_SENSITIVE_NAMES:
                return found
            kind = classify(name)
            if kind and not (here / name).is_symlink():
                found.append((str((here / name).relative_to(root)), kind))
    return found
