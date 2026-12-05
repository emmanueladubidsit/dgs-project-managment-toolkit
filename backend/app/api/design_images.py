"""Images for design documents (ADR 0017, slice 2c). The upload is the only multipart route here;
the stored picture is always our own metadata-free PNG or JPEG re-encode and is served with a fixed
content type, ``nosniff`` and a sandboxing CSP."""

import uuid

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError, not_found
from app.models import DesignDocument, DesignImage
from app.services.design_document import images
from app.services.image_prompt.errors import ImagePromptError
from app.services.image_prompt.image_safety import MAX_BYTES

router = APIRouter(tags=["design-images"])


def _meta(row: DesignImage) -> dict:
    return {
        "id": str(row.id),
        "name": row.name,
        "mime": row.mime,
        "width": row.width,
        "height": row.height,
        "bytes": row.size_bytes,
    }


def _get(db: Session, image_id: uuid.UUID) -> DesignImage:
    row = db.get(DesignImage, image_id)
    if row is None:
        raise not_found("Image")
    return row


@router.post("/design-images", status_code=201)
def upload(
    file: UploadFile = File(...),
    name: str | None = Form(default=None, max_length=200),
    db: Session = Depends(get_db),
):
    try:
        data = file.file.read(MAX_BYTES + 1)
        processed = images.process_upload(data)
        del data
    except ImagePromptError as e:
        raise AppError(e.status, e.code, e.message) from e
    finally:
        file.file.close()
    row = images.store_image(db, processed, name or file.filename or "image")
    return _meta(row)


@router.post("/design-images/purge")
def purge(db: Session = Depends(get_db)):
    """Delete images nobody uses that are older than 24 hours (also runs at start-up)."""
    return images.purge_orphan_images(db)


@router.get("/design-images/{image_id}")
def get_meta(image_id: uuid.UUID, db: Session = Depends(get_db)):
    return _meta(_get(db, image_id))


@router.get("/design-images/{image_id}/raw")
def raw(image_id: uuid.UUID, db: Session = Depends(get_db)):
    row = _get(db, image_id)
    return Response(
        content=bytes(row.data),
        media_type=row.mime,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": 'inline; filename="image.'
            + ("png" if row.mime == "image/png" else "jpg")
            + '"',
            "Cache-Control": "private, max-age=3600",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


@router.delete("/design-images/{image_id}", status_code=204)
def delete(image_id: uuid.UUID, db: Session = Depends(get_db)):
    row = _get(db, image_id)
    if row.document_id is not None:
        doc = db.get(DesignDocument, row.document_id)
        if doc is not None and str(row.id) in images.referenced_ids(doc.spec):
            raise AppError(
                409,
                "image_in_use",
                "This image is used in a document. Remove it from the document first.",
            )
    db.delete(row)
    db.commit()
    return Response(status_code=204)
