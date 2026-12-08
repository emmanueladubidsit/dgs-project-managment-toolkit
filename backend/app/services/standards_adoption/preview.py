# ruff: noqa: E501  (template wording and rule text are one sentence per line)
"""Recommendations and the preview (ADR 0020, slice 1). Nothing here writes to a project folder:
the preview is text in memory. Slice 2 will write exactly these files after verifying the
confirmation token returned here.

The token is an HMAC (server-side secret, random for each server process) over the project
source, the real folder, the folder name, the content hash and an expiry. A token cannot be used
for other content, another folder name or another project, and it expires after TOKEN_SECONDS."""

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

from app.errors import AppError
from app.services.files import is_sensitive
from app.services.repo_analyzer import facts as facts_mod
from app.services.standards_adoption import recommendations as R
from app.services.standards_adoption import stack as stack_mod
from app.services.standards_adoption import templates as TPL
from app.services.standards_adoption.source import Snapshot

DEFAULT_FOLDER = "engineering-standards"
FOLDER_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
RESERVED_NAMES = {"con", "prn", "aux", "nul", "com1", "lpt1", "src", "node_modules"}
MAX_TOTAL_BYTES = 200 * 1024
TOKEN_SECONDS = 15 * 60
_SECRET = secrets.token_bytes(32)  # per process: a restart invalidates open previews on purpose


def _invalid(field: str, message: str) -> AppError:
    return AppError(422, "validation_error", message, [{"field": field, "message": message}])


def _root_entries(root: Path) -> set[str]:
    try:
        return {unicodedata.normalize("NFC", e).casefold() for e in os.listdir(root)}
    except OSError:
        return set()


def folder_name_problem(root: Path, name: str) -> str | None:
    """Why `name` cannot be the standards folder, or None. One safe path segment that does not
    exist in the project (compared without regard to letter case, as macOS does)."""
    if not isinstance(name, str) or not FOLDER_NAME.match(name) or name.endswith("."):
        return "Use 1 to 64 letters, digits, dots, hyphens or underscores, starting with a letter or digit."
    low = name.lower()
    if ".." in name or low in RESERVED_NAMES or low in facts_mod.SKIP or is_sensitive(name):
        return "That folder name is not allowed. Choose a plain descriptive name such as engineering-standards."
    if unicodedata.normalize("NFC", name).casefold() in _root_entries(root):
        return "A file or folder with that name already exists in the project. Choose another name."
    return None


def pointer_status(root: Path) -> dict[str, bool]:
    """file -> already exists in the project root (a link or a case variant counts)."""
    entries = _root_entries(root)
    return {name: name.casefold() in entries for name in TPL.AGENT_TARGETS.values()}


def recommend_view(snap: Snapshot, targets: list[str]) -> dict:
    st = stack_mod.detect_stack(snap.facts, snap.files)
    conventions = stack_mod.detect_conventions(snap.facts, snap.files)
    findings = snap.review.get("findings") or []
    recs = R.recommend(snap.facts, findings, snap.files, st)
    exists = pointer_status(snap.root)
    default_problem = folder_name_problem(snap.root, DEFAULT_FOLDER)
    return {
        "source": {"kind": snap.kind, "id": snap.source_id, "label": snap.label},
        "review": {
            "generated_at": snap.review.get("generated_at"),
            "summary": snap.review.get("summary"),
            "limitations": snap.review.get("limitations") or [],
            "reused_analysis": snap.reused,
            "code_map_available": snap.graph_ready,
        },
        "stack": st,
        "existing_conventions": conventions,
        "recommendations": recs,
        "folder": {
            "default_name": DEFAULT_FOLDER,
            "available": default_problem is None,
            "problem": default_problem,
        },
        "pointer_files": [
            {"file": TPL.AGENT_TARGETS[t], "target": t, "exists": exists[TPL.AGENT_TARGETS[t]]}
            for t in targets
        ],
        "handover": TPL.HANDOVER.format(folder=DEFAULT_FOLDER),
    }


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def content_hash(files: list[dict]) -> str:
    body = "".join(f"{f['path']}\0{f['sha256']}\n" for f in sorted(files, key=lambda f: f["path"]))
    return _sha(body)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: bytes) -> str:
    return _b64(hmac.new(_SECRET, payload, hashlib.sha256).digest())


def make_token(
    source_key: str, root: Path, folder: str, chash: str, now: float | None = None
) -> dict:
    expires = int((time.time() if now is None else now) + TOKEN_SECONDS)
    claims = {"s": source_key, "r": _sha(str(root)), "f": folder, "h": chash, "x": expires}
    payload = _b64(json.dumps(claims, sort_keys=True, separators=(",", ":")).encode())
    return {
        "token": f"{payload}.{_sign(payload.encode())}",
        "expires_at": datetime.fromtimestamp(expires, UTC).isoformat(timespec="seconds"),
        "content_hash": chash,
    }


def verify_token(
    token: str, source_key: str, root: Path, folder: str, chash: str, now: float | None = None
) -> bool:
    """True only for an unexpired token issued by this server for exactly this source, real
    folder, folder name and content. Slice 2 calls this before writing."""
    try:
        payload, signature = token.split(".", 1)
        if not hmac.compare_digest(_sign(payload.encode()), signature):
            return False
        claims = json.loads(_unb64(payload))
    except (ValueError, TypeError):
        return False
    expected = {"s": source_key, "r": _sha(str(root)), "f": folder, "h": chash}
    if any(claims.get(k) != v for k, v in expected.items()):
        return False
    return isinstance(claims.get("x"), int) and (time.time() if now is None else now) < claims["x"]


def _file(path: str, text: str, kind: str) -> dict:
    data = text.encode("utf-8")
    return {"path": path, "kind": kind, "text": text, "sha256": _sha(text), "size": len(data)}


def build_preview(
    snap: Snapshot, selected: list[str], folder_name: str | None, pointers: list[str],
    targets: list[str], *, assume_pointers_absent: bool = False,
) -> dict:  # fmt: skip
    """The exact files that slice 2 would write. Raises a 422 for an unknown recommendation id,
    an unusable folder name or a pointer file that is not offered. `assume_pointers_absent` is
    for apply only: it rebuilds the preview as it was issued when a ticked pointer file has
    appeared since, so the token can be checked before that file is skipped."""
    folder = folder_name if folder_name is not None else DEFAULT_FOLDER
    problem = folder_name_problem(snap.root, folder)
    if problem:
        raise _invalid("folder_name", problem)
    view = recommend_view(snap, targets)
    offered = {r["id"]: r for r in view["recommendations"]}
    unknown = [i for i in selected if i not in offered]
    if unknown:
        raise _invalid(
            "selected",
            "Some chosen recommendations do not apply to this project. Run the review again.",
        )
    offered_files = {p["file"]: p for p in view["pointer_files"]}
    bad = [p for p in pointers if p not in offered_files]
    if bad:
        raise _invalid(
            "pointer_files",
            "A pointer file was ticked that is not offered for the chosen agent targets.",
        )
    warnings: list[str] = []
    chosen_ids = set(selected)
    chosen = [r for r in view["recommendations"] if r["id"] in chosen_ids]
    if not chosen:
        warnings.append(
            "No recommendations are selected; the plan will contain only the check steps."
        )
    for r in chosen:
        if r["risk"] == "high":
            warnings.append(f"{r['title']} is rated high risk: do it only with tests in place.")
    if not snap.graph_ready:
        warnings.append("The code map was not available, so structural rules did not run.")
    ctx = {
        "label": snap.label, "folder": folder, "stack": view["stack"],
        "conventions": view["existing_conventions"], "chosen": chosen, "files": snap.files,
        "findings": snap.review.get("findings") or [], "review": snap.review,
    }  # fmt: skip
    docs = {
        "README.md": TPL.readme(ctx),
        "AGENT_INSTRUCTIONS.md": TPL.agent_instructions(ctx),
        "adoption-plan.md": TPL.adoption_plan(ctx),
        "target-structure.md": TPL.target_structure(ctx),
        "code-hygiene.md": TPL.code_hygiene(ctx),
        "collaboration.md": TPL.collaboration(ctx),
        "review-baseline.json": TPL.baseline(ctx),
        "check_standards.py": TPL.check_script(),
    }
    out = [_file(f"{folder}/{name}", text, "standards") for name, text in docs.items()]
    for name in pointers:
        if offered_files[name]["exists"] and not assume_pointers_absent:
            warnings.append(f"{name} already exists in the project and will be left unchanged.")
        else:
            out.append(_file(name, TPL.pointer(folder), "pointer"))
    manifest = {
        "manifest_version": 1,
        "kind": "engineering-standards",
        "folder": folder,
        "approved_at": None,
        "status": "preview: nothing has been written",
        "review_generated_at": snap.review.get("generated_at"),
        "recommendations": [r["id"] for r in chosen],
        "files": [{"path": f["path"], "sha256": f["sha256"], "bytes": f["size"]} for f in out],
        "note": "manifest.json is not hashed in itself.",
    }
    out.append(_file(f"{folder}/manifest.json", json.dumps(manifest, indent=2) + "\n", "standards"))
    total = sum(f["size"] for f in out)
    if total > MAX_TOTAL_BYTES:
        raise AppError(
            422, "preview_too_large",
            "The generated files are larger than the 200 KB limit. Choose fewer recommendations.",
        )  # fmt: skip
    chash = content_hash(out)
    return {
        "source": view["source"],
        "folder_name": folder,
        "files": out,
        "total_bytes": total,
        "max_bytes": MAX_TOTAL_BYTES,
        "recommendations": chosen,
        "warnings": warnings,
        "handover": TPL.HANDOVER.format(folder=folder),
        "writes_nothing": True,
        "confirmation": make_token(f"{snap.kind}:{snap.source_id}", snap.root, folder, chash),
    }
