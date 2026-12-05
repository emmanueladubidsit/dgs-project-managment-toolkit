"""Images for design documents (ADR 0017 section 6, slice 2c).

An upload is untrusted. It goes through ADR 0016's ``load_safe_image`` (type from the file signature,
size and pixel limits, metadata removed, first frame only), is downscaled to 1,600 px on its long side
and re-encoded by us as PNG (JPEG for photographs and as the fall-back when a PNG is too large). The
stored bytes are that re-encode, never the upload. At most 2 MB after processing.

An image is *attached* to a document when that document's saved spec refers to it. Images nobody
refers to are purged after 24 hours (``purge_orphan_images``).

Interface for the Word renderer: ``get_image(db, image_id)`` and ``data_uri(record)``."""

import base64
import hashlib
import io
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from PIL import Image
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import DesignDocument, DesignImage
from app.services.design_document import registry as R
from app.services.image_prompt.errors import ImagePromptError
from app.services.image_prompt.image_safety import load_safe_image

MAX_SIDE = 1600
MAX_IMAGE_BYTES = 2 * 1024 * 1024
MAX_DOCUMENT_IMAGE_BYTES = 8 * 1024 * 1024
MAX_DOCUMENT_IMAGES = 20
ORPHAN_AGE = timedelta(hours=24)
JPEG_QUALITY = 85
_ID = re.compile(R.IMAGE_ID_PATTERN)


@dataclass(frozen=True)
class ImageRecord:
    id: str
    mime: str
    data: bytes
    width: int
    height: int
    name: str


@dataclass(frozen=True)
class Processed:
    mime: str
    data: bytes
    width: int
    height: int
    sha256: str


# ---------------------------------------------------------------- the interface other code uses
def get_image(db: Session, image_id: str) -> ImageRecord | None:
    """The stored image, or None when the id is not a UUID or no such image exists."""
    if not isinstance(image_id, str) or not _ID.match(image_id):
        return None
    row = db.get(DesignImage, uuid.UUID(image_id))
    return _record(row) if row else None


def data_uri(record: ImageRecord) -> str:
    return f"data:{record.mime};base64,{base64.b64encode(record.data).decode('ascii')}"


def _record(row: DesignImage) -> ImageRecord:
    return ImageRecord(str(row.id), row.mime, bytes(row.data), row.width, row.height, row.name)


# ---------------------------------------------------------------- processing an upload
def safe_name(name: str | None) -> str:
    """A short display name: no path, no markup characters, no control characters."""
    base = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    base = re.sub(r"[^\w .()\-]", "_", base, flags=re.UNICODE).strip(" .")
    return base[:80] or "image"


def process_upload(data: bytes) -> Processed:
    """Validate and re-encode. Raises ``ImagePromptError`` (carries the HTTP status and code)."""
    safe = load_safe_image(data)
    img = safe.image  # RGB, metadata-free (transparency is flattened onto white)
    if max(img.size) > MAX_SIDE:
        img = img.copy()
        img.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    photo = safe.format == "JPEG"
    encoded, mime = _encode(img, photo)
    if len(encoded) > MAX_IMAGE_BYTES and not photo:
        encoded, mime = _encode(img, True)
    if len(encoded) > MAX_IMAGE_BYTES:
        raise ImagePromptError(
            f"The image is still over {MAX_IMAGE_BYTES // (1024 * 1024)} MB after it was resized "
            "and compressed. Use a smaller or simpler picture.",
            code="image_too_large",
            status=413,
        )
    return Processed(mime, encoded, img.width, img.height, hashlib.sha256(encoded).hexdigest())


def _encode(img: Image.Image, jpeg: bool) -> tuple[bytes, str]:
    buf = io.BytesIO()
    if jpeg:
        img.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        return buf.getvalue(), "image/jpeg"
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue(), "image/png"


def store_image(db: Session, processed: Processed, name: str) -> DesignImage:
    row = DesignImage(
        name=safe_name(name),
        mime=processed.mime,
        data=processed.data,
        sha256=processed.sha256,
        width=processed.width,
        height=processed.height,
        size_bytes=len(processed.data),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


# ---------------------------------------------------------------- references in a page spec
def iter_image_refs(spec) -> list[tuple[str, str]]:
    """``(path, image_id)`` for every image component that names an image. Tolerant of any shape."""
    out: list[tuple[str, str]] = []
    screens = spec.get("screens") if isinstance(spec, dict) else None
    if not isinstance(screens, list):
        return out

    def walk(node, path: str, depth: int) -> None:
        if not isinstance(node, dict) or depth > 12:
            return
        props = node.get("props")
        if node.get("type") == "image" and isinstance(props, dict):
            value = props.get("image_id")
            if isinstance(value, str) and _ID.match(value):
                out.append((f"{path}.props.image_id", value))
        kids = node.get("children")
        if isinstance(kids, list):
            for i, kid in enumerate(kids):
                walk(kid, f"{path}.children[{i}]", depth + 1)

    for i, scr in enumerate(screens):
        if isinstance(scr, dict):
            walk(scr.get("root"), f"screens[{i}].root", 1)
    return out


def referenced_ids(spec) -> set[str]:
    return {i for _p, i in iter_image_refs(spec)}


def remap_image_ids(spec: dict, mapping: dict[str, str]) -> None:
    """Rewrite image ids in place (used when a document is duplicated)."""
    screens = spec.get("screens", [])
    stack = [s["root"] for s in screens if isinstance(s, dict) and isinstance(s.get("root"), dict)]
    while stack:
        node = stack.pop()
        props = node.get("props")
        if (
            node.get("type") == "image"
            and isinstance(props, dict)
            and props.get("image_id") in mapping
        ):
            props["image_id"] = mapping[props["image_id"]]
        stack.extend(k for k in node.get("children", []) if isinstance(k, dict))


def load_images(db: Session, spec: dict) -> dict[str, ImageRecord]:
    """The stored images a spec refers to, keyed by id (missing ids are simply absent)."""
    ids = [uuid.UUID(i) for i in referenced_ids(spec)]
    if not ids:
        return {}
    rows = db.scalars(select(DesignImage).where(DesignImage.id.in_(ids))).all()
    return {str(r.id): _record(r) for r in rows}


# ---------------------------------------------------------------- saving a document
def check_spec_images(db: Session, spec: dict, document_id: uuid.UUID | None) -> list[DesignImage]:
    """Check the images a spec refers to before it is saved; returns their rows (to attach).

    422 if more than 20 distinct images, an unknown id or an image that belongs to another document;
    413 if the referenced images total more than 8 MB."""
    refs = iter_image_refs(spec)
    ids = {i for _p, i in refs}
    if not ids:
        return []
    if len(ids) > MAX_DOCUMENT_IMAGES:
        raise AppError(
            422,
            "too_many_images",
            f"A document can use at most {MAX_DOCUMENT_IMAGES} images (this one uses {len(ids)}).",
        )
    rows = {
        str(r.id): r
        for r in db.scalars(
            select(DesignImage).where(DesignImage.id.in_([uuid.UUID(i) for i in ids]))
        )
    }
    missing = [(p, i) for p, i in refs if i not in rows]
    if missing:
        issues = [{"path": p, "message": f"No uploaded image with id '{i}'."} for p, i in missing]
        raise AppError(
            422,
            "unknown_image",
            f"{len(issues)} image(s) in the page spec do not exist; first: "
            f"{issues[0]['path']}: {issues[0]['message']} Upload the image again.",
            issues,
        )
    foreign = [
        (p, i)
        for p, i in refs
        if rows[i].document_id is not None and rows[i].document_id != document_id
    ]
    if foreign:
        issues = [
            {"path": p, "message": "This image belongs to another document; upload it again."}
            for p, _i in foreign
        ]
        raise AppError(
            422, "image_in_other_document", f"{issues[0]['path']}: {issues[0]['message']}", issues
        )
    total = sum(r.size_bytes for r in rows.values())
    if total > MAX_DOCUMENT_IMAGE_BYTES:
        raise AppError(
            413,
            "document_images_too_large",
            f"The images in this document total {total / 1048576:.1f} MB; the limit is "
            f"{MAX_DOCUMENT_IMAGE_BYTES // 1048576} MB. Remove or shrink some images.",
        )
    return list(rows.values())


def attach_images(rows: list[DesignImage], document_id: uuid.UUID) -> None:
    for row in rows:
        row.document_id = document_id


def copy_images_for_duplicate(
    db: Session, spec: dict, new_document_id: uuid.UUID
) -> dict[str, str]:
    """Copy every stored image a spec refers to for a duplicated document; -> old id -> new id."""
    mapping: dict[str, str] = {}
    for old_id, rec in load_images(db, spec).items():
        src = db.get(DesignImage, uuid.UUID(old_id))
        copy = DesignImage(
            document_id=new_document_id,
            name=rec.name,
            mime=rec.mime,
            data=rec.data,
            sha256=src.sha256,
            width=rec.width,
            height=rec.height,
            size_bytes=src.size_bytes,
        )
        db.add(copy)
        db.flush()
        mapping[old_id] = str(copy.id)
    return mapping


# ---------------------------------------------------------------- orphans
def purge_orphan_images(db: Session, now: datetime | None = None) -> dict:
    """Delete images older than 24 hours that no document's spec refers to.

    Returns ``{"purged": n, "freed_bytes": b}``. Recent uploads are kept so the owner can still use
    them in a document they have not saved yet."""
    cutoff = (now or datetime.now(UTC)) - ORPHAN_AGE
    old = db.execute(
        select(DesignImage.id, DesignImage.size_bytes).where(DesignImage.created_at < cutoff)
    ).all()
    if not old:
        return {"purged": 0, "freed_bytes": 0}
    used: set[str] = set()
    for (spec,) in db.execute(select(DesignDocument.spec)):
        used |= referenced_ids(spec)
    doomed = [(i, b) for i, b in old if str(i) not in used]
    if doomed:
        db.execute(delete(DesignImage).where(DesignImage.id.in_([i for i, _b in doomed])))
        db.commit()
    return {"purged": len(doomed), "freed_bytes": sum(b for _i, b in doomed)}
