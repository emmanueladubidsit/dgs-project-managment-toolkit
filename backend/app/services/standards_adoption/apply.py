# ruff: noqa: E501  (message text is one sentence per line)
"""Apply and undo (ADR 0020, slice 2): the only code that writes into a project folder.

Containment, in the order it is enforced:
  * the files come from a preview rebuilt on the server; client text is never accepted, and the
    confirmation token must match this source, real folder, folder name and content hash;
  * the destination folder must not exist (checked without regard to case); nothing is overwritten;
  * the project root is the resolved real folder; every created entry is made with O_EXCL and
    O_NOFOLLOW, and only inside a new temporary sibling folder that is renamed into place;
  * root pointer files (CLAUDE.md / AGENTS.md) are created exclusively and only when absent;
  * a failure removes the temporary folder and any pointer file this call created;
  * no git, no subprocess, no commit.
Undo removes only files listed in the manifest whose SHA-256 still matches."""

import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import stat
import threading
import unicodedata
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import AppError, conflict
from app.services.standards_adoption import preview as pv
from app.services.standards_adoption import source as source_svc
from app.services.standards_adoption import templates as TPL

audit = logging.getLogger(
    "app.audit.standards"
)  # no audit table exists; a structured line, never contents
POINTER_NAMES = frozenset(TPL.AGENT_TARGETS.values())
FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
MAX_MANIFEST_BYTES = 1024 * 1024
_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _lock_for(root: Path) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault(str(root), threading.Lock())


def _problem(code: str, message: str, status: int = 409) -> AppError:
    return AppError(status, code, message)


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _entries(root: Path) -> set[str]:
    return {unicodedata.normalize("NFC", e).casefold() for e in os.listdir(root)}


def _taken(root: Path, name: str) -> bool:
    return unicodedata.normalize("NFC", name).casefold() in _entries(root)


def _check_root(root: Path) -> None:
    """The project root must be a real directory whose path contains no link."""
    try:
        st = os.lstat(root)
        real = Path(os.path.realpath(root))
    except OSError as e:
        raise _problem("project_folder_unavailable", "The project folder cannot be read.") from e
    if not stat.S_ISDIR(st.st_mode) or real != root:
        raise _problem("unsafe_project_folder", "The project folder is a link or has changed.", 422)


def _write_file(directory: Path, name: str, data: bytes) -> None:
    """Create `name` exclusively (never overwrites, never follows a link), mode 0644, flushed."""
    fd = os.open(directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    try:
        view = memoryview(data)
        while view:
            view = view[os.write(fd, view) :]
        os.fchmod(fd, 0o644)
        os.fsync(fd)
    finally:
        os.close(fd)


def _fsync_dir(path: Path) -> None:
    try:
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def _verified_preview(snap, body: dict) -> dict:
    """The preview as it would be issued now, accepted only if the token fits it. A ticked pointer
    file that appeared since is tried both ways so it can be skipped rather than refused."""
    last: dict | None = None
    for assume in (True, False):
        prev = pv.build_preview(
            snap, body["selected"], body["folder_name"], body["pointer_files"],
            body["agent_targets"], assume_pointers_absent=assume,
        )  # fmt: skip
        last = prev
        if pv.verify_token(
            body["token"],
            f"{snap.kind}:{snap.source_id}",
            snap.root,
            prev["folder_name"],
            pv.content_hash(prev["files"]),
        ):
            return prev
    assert last is not None
    raise conflict(
        "The confirmation is no longer valid for these files or this project. "
        "Preview the files again and approve that preview.",
        "confirmation_invalid",
    )


def apply(db: Session, body: dict) -> dict:
    """body: source_kind, source_id, selected, folder_name, pointer_files, agent_targets,
    token, confirm. Returns what was written and what was skipped."""
    if body["confirm"] is not True:
        raise AppError(
            422, "validation_error", "Confirm the approval to write the files.",
            [{"field": "confirm", "message": "Confirm the approval to write the files."}],
        )  # fmt: skip
    root, _label, _analysis = source_svc.resolve(db, body["source_kind"], body["source_id"])
    _check_root(root)
    folder = body["folder_name"] if body["folder_name"] is not None else pv.DEFAULT_FOLDER
    with _lock_for(root):
        if isinstance(folder, str) and pv.FOLDER_NAME.match(folder) and _taken(root, folder):
            raise conflict(
                "A file or folder with that name already exists in the project. Nothing was written.",
                "folder_exists",
            )
        snap = source_svc.load(db, body["source_kind"], body["source_id"], refresh=False)
        prev = _verified_preview(snap, {**body, "folder_name": folder})
        result = _write(root, folder, prev, body)
    audit.info(
        "standards_apply %s",
        json.dumps(
            {
                "source": f"{body['source_kind']}:{body['source_id']}",
                "folder": folder,
                "files": len(result["written"]) + 1,
                "at": result["applied_at"],
            }  # fmt: skip
        ),
    )
    return result


def _write(root: Path, folder: str, prev: dict, body: dict) -> dict:
    now = datetime.now(UTC).isoformat(timespec="seconds")
    skipped: list[dict] = []
    folder_files = [f for f in prev["files"] if f["kind"] == "standards"]
    pointer_files = [f for f in prev["files"] if f["kind"] == "pointer"]
    for requested in body["pointer_files"]:
        if requested not in {f["path"] for f in pointer_files}:
            skipped.append({"path": requested, "reason": "already exists in the project"})
    entries = [f for f in folder_files if not f["path"].endswith("/manifest.json")]
    if len(entries) != len(folder_files) - 1:
        raise _problem("preview_inconsistent", "The preview has no manifest.", 500)
    for f in folder_files + pointer_files:  # defence in depth: fixed names only
        parts = f["path"].split("/")
        ok = (len(parts) == 2 and parts[0] == folder and bool(FILE_NAME.match(parts[1]))) or (
            len(parts) == 1 and parts[0] in POINTER_NAMES
        )
        if not ok:
            raise _problem("unsafe_path", "A file path was outside the allowed set.", 500)
    temp = root / f".{folder}.tmp-{secrets.token_hex(6)}"
    created_pointers: list[Path] = []
    written_pointers: list[dict] = []
    try:
        for f in pointer_files:  # created first so the manifest lists exactly what exists
            if _taken(root, f["path"]):
                skipped.append({"path": f["path"], "reason": "already exists in the project"})
                continue
            try:
                _write_file(root, f["path"], f["text"].encode("utf-8"))
            except FileExistsError:
                skipped.append({"path": f["path"], "reason": "appeared since the preview"})
                continue
            created_pointers.append(root / f["path"])
            written_pointers.append(f)
        os.mkdir(temp, 0o755)
        os.chmod(temp, 0o755)
        listed = []
        for f in entries:
            _write_file(temp, f["path"].split("/", 1)[1], f["text"].encode("utf-8"))
            listed.append({"path": f["path"], "sha256": f["sha256"], "size": f["size"]})
        listed += [{"path": f["path"], "sha256": f["sha256"], "size": f["size"]}
                   for f in written_pointers]  # fmt: skip
        manifest = {
            "manifest_version": 1, "kind": "engineering-standards", "folder": folder,
            "applied_at": now, "tool_version": get_settings().app_version,
            "recommendations": [r["id"] for r in prev["recommendations"]], "files": listed,
            "note": "manifest.json is not hashed in itself.",
        }  # fmt: skip
        data = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
        _write_file(temp, "manifest.json", data)  # last
        _fsync_dir(temp)
        if _taken(root, folder):
            raise conflict(
                "The folder name was taken while writing. Nothing was kept.", "folder_exists"
            )
        os.rename(temp, root / folder)
    except BaseException:
        shutil.rmtree(temp, ignore_errors=True)
        for p in created_pointers:
            try:
                os.unlink(p)
            except OSError:
                pass
        raise
    _fsync_dir(root)
    return {
        "folder_name": folder,
        "applied_at": now,
        "written": listed
        + [{"path": f"{folder}/manifest.json", "sha256": _sha_bytes(data), "size": len(data)}],
        "skipped": skipped,
        "handover": prev["handover"],
    }


# ---------------------------------------------------------------------------- undo
def _read_manifest(root: Path, folder: str) -> tuple[Path, list[dict]]:
    if not isinstance(folder, str) or not pv.FOLDER_NAME.match(folder):
        raise AppError(422, "validation_error", "That folder name is not valid.")
    target = root / folder
    try:
        st = os.lstat(target)
    except FileNotFoundError as e:
        raise _problem("folder_missing", "That folder does not exist in the project.", 404) from e
    if not stat.S_ISDIR(st.st_mode):
        raise _problem(
            "unsafe_folder", "That folder is a link or not a folder; nothing was changed.", 422
        )
    try:
        fd = os.open(target / "manifest.json", os.O_RDONLY | os.O_NOFOLLOW)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError("not a file")
            raw = os.read(fd, MAX_MANIFEST_BYTES + 1)
        finally:
            os.close(fd)
        if len(raw) > MAX_MANIFEST_BYTES:
            raise ValueError("too large")
        manifest = json.loads(raw)
        files = manifest["files"]
        if manifest.get("kind") != "engineering-standards" or manifest.get("folder") != folder:
            raise ValueError("wrong manifest")
        if not isinstance(files, list) or not files:
            raise ValueError("no files")
        out = []
        for item in files:
            path, sha = item["path"], item["sha256"]
            if not (
                isinstance(path, str)
                and isinstance(sha, str)
                and re.fullmatch(r"[0-9a-f]{64}", sha)
            ):
                raise ValueError("bad entry")
            parts = path.split("/")
            inside = len(parts) == 2 and parts[0] == folder and FILE_NAME.match(parts[1])
            pointer = len(parts) == 1 and parts[0] in POINTER_NAMES
            if not (inside or pointer) or path.endswith("/manifest.json"):
                raise ValueError("path outside the folder")
            out.append({"path": path, "sha256": sha})
        if len({o["path"] for o in out}) != len(out):
            raise ValueError("duplicate")
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise _problem(
            "manifest_invalid",
            "The manifest is missing or not valid, so nothing was removed.",
            422,
        ) from e
    return target, out


def _matches(path: Path, sha: str) -> bool | None:
    """True/False for a regular file's hash match, None when absent."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return None
    except OSError:
        return False  # a link or unreadable entry is never removed
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return False
        data = os.read(fd, pv.MAX_TOTAL_BYTES + 1)
    finally:
        os.close(fd)
    return len(data) <= pv.MAX_TOTAL_BYTES and _sha_bytes(data) == sha


def undo(db: Session, source_kind: str, source_id: uuid.UUID, folder: str, confirm: bool) -> dict:
    if confirm is not True:
        raise AppError(
            422, "validation_error", "Confirm the removal.",
            [{"field": "confirm", "message": "Confirm the removal."}],
        )  # fmt: skip
    root, _label, _analysis = source_svc.resolve(db, source_kind, source_id)
    _check_root(root)
    with _lock_for(root):
        target, listed = _read_manifest(root, folder)
        removed: list[str] = []
        kept: list[dict] = []
        missing: list[str] = []
        for item in listed:
            path = root / item["path"]
            state = _matches(path, item["sha256"])
            if state is None:
                missing.append(item["path"])
            elif state:
                os.unlink(path)
                removed.append(item["path"])
            else:
                kept.append({"path": item["path"], "reason": "changed since it was added"})
        folder_removed = False
        if not kept:
            try:
                os.unlink(target / "manifest.json")
            except OSError:
                pass
        names = {i["path"].split("/")[-1] for i in listed}
        extra = sorted(e for e in os.listdir(target) if e not in names and e != "manifest.json")
        for e in extra:
            kept.append({"path": f"{folder}/{e}", "reason": "not added by this tool"})
        try:
            os.rmdir(target)  # only succeeds when empty
            folder_removed = True
        except OSError:
            pass
    audit.info(
        "standards_undo %s",
        json.dumps(
            {
                "source": f"{source_kind}:{source_id}",
                "folder": folder,
                "files": len(removed),
                "at": datetime.now(UTC).isoformat(timespec="seconds"),
            }  # fmt: skip
        ),
    )
    return {
        "folder_name": folder,
        "removed": removed,
        "kept": kept,
        "missing": missing,
        "folder_removed": folder_removed,
    }
