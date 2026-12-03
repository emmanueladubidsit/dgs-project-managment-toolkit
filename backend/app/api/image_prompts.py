"""Image to prompt (ADR 0016). Images and text are processed in memory and returned; nothing is
stored. The only record is the standard AI audit row when AI vision or Refine is used."""

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.services.image_prompt import ocr, refine, vision
from app.services.image_prompt.builder import build_prompt
from app.services.image_prompt.errors import ImagePromptError
from app.services.image_prompt.image_safety import MAX_BYTES, load_safe_image
from app.services.image_prompt.secrets import find_secrets
from app.services.image_prompt.templates import list_templates

router = APIRouter(prefix="/image-prompt", tags=["image-prompt"])


class BuildIn(BaseModel):
    template_id: str = Field(max_length=40)
    extracted_text: str = Field(max_length=200_000)
    thoughts: str = Field(default="", max_length=20_000)
    description: str | None = Field(default=None, max_length=5_000)
    attach_reminder: bool = False


class RefineIn(BaseModel):
    prompt: str = Field(min_length=1, max_length=250_000)
    manual_response: str | None = Field(default=None, max_length=200_000)


def _app_error(e: ImagePromptError) -> AppError:
    return AppError(e.status, e.code, e.message)


@router.get("/status")
def get_status(db: Session = Depends(get_db)):
    return {"local_ocr": ocr.is_available(), "ai_vision": vision.status(db)}


@router.get("/templates")
def get_templates():
    return list_templates()


@router.post("/extract")
def extract(
    file: UploadFile = File(...),
    engine: Literal["local", "ai_vision"] = Form("local"),
    confirm_remote: bool = Form(False),
    describe: bool = Form(False),
    db: Session = Depends(get_db),
):
    try:
        data = file.file.read(MAX_BYTES + 1)
        safe = load_safe_image(data)
        del data
        warnings = list(safe.warnings)
        description = None
        if engine == "local":
            lines = ocr.read_text(safe.image)
            out_lines = [{"text": ln.text, "confidence": round(ln.confidence, 3)} for ln in lines]
            text = "\n".join(ln.text for ln in lines)
            low = sum(1 for ln in lines if ln.confidence < ocr.LOW_CONFIDENCE)
            if low:
                warnings.append(f"{low} line(s) were read with low confidence; check them.")
            if describe:
                warnings.append("A description needs AI vision; local OCR only reads text.")
        else:
            text, description = vision.read_with_vision(db, safe.image, describe, confirm_remote)
            out_lines = [{"text": ln, "confidence": None} for ln in text.splitlines() if ln.strip()]
        if not text.strip():
            warnings.append("No text was found in this image.")
        return {
            "engine": engine,
            "text": text,
            "lines": out_lines,
            "description": description,
            "width": safe.width,
            "height": safe.height,
            "warnings": warnings,
            "secret_hits": find_secrets(text),
        }
    except ImagePromptError as e:
        raise _app_error(e) from e
    finally:
        file.file.close()


@router.post("/build")
def build(body: BuildIn):
    try:
        prompt = build_prompt(
            body.template_id,
            body.extracted_text,
            body.thoughts,
            body.description,
            body.attach_reminder,
        )
    except ImagePromptError as e:
        raise _app_error(e) from e
    # Lines refer to the extracted text the owner sees, not to the assembled prompt.
    return {"prompt": prompt, "secret_hits": find_secrets(body.extracted_text)}


@router.post("/refine")
def refine_endpoint(body: RefineIn, db: Session = Depends(get_db)):
    try:
        return refine.refine_prompt(db, body.prompt, body.manual_response)
    except ImagePromptError as e:
        raise _app_error(e) from e
