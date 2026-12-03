"""Local OCR with RapidOCR + ONNX Runtime (ADR 0016). The models ship inside the wheel; this
module only ever uses those files and refuses to start if one is missing, so nothing is
downloaded and no network is used. The engine loads on first use and is then reused."""

import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from app.services.image_prompt.errors import ImagePromptError

LOW_CONFIDENCE = 0.6
OCR_TIMEOUT_SECONDS = 60
BUNDLED_MODELS = (
    "PP-OCRv6_det_small.onnx",
    "PP-OCRv6_rec_small.onnx",
    "ch_ppocr_mobile_v2.0_cls_mobile.onnx",
)

_engine = None
_lock = threading.Lock()


@dataclass
class OcrLine:
    text: str
    confidence: float


def _models_dir() -> Path | None:
    try:
        import rapidocr
    except ImportError:
        return None
    return Path(rapidocr.__file__).resolve().parent / "models"


def models_present() -> bool:
    folder = _models_dir()
    return folder is not None and all((folder / n).is_file() for n in BUNDLED_MODELS)


def is_available() -> bool:
    return models_present()


def _get_engine():
    global _engine
    with _lock:
        if _engine is None:
            if not models_present():
                raise ImagePromptError(
                    "The text-reading models bundled with the OCR package are missing. "
                    "Reinstall the backend (uv sync); the app never downloads them.",
                    code="ocr_unavailable",
                    status=503,
                )
            from rapidocr import RapidOCR

            _engine = RapidOCR(params={"Global.log_level": "warning"})
        return _engine


def _run(image: Image.Image, out: dict) -> None:
    try:
        result = _get_engine()(np.asarray(image.convert("RGB")))
        texts = list(result.txts or ())
        scores = list(result.scores or ())
        out["lines"] = [OcrLine(str(t), float(s)) for t, s in zip(texts, scores, strict=False)]
    except ImagePromptError as e:
        out["error"] = e
    except Exception as e:  # noqa: BLE001 — any engine failure becomes one plain message
        out["error"] = ImagePromptError(
            "The text could not be read from this image.", code="ocr_failed", status=422
        )
        out["error"].__cause__ = e


def read_text(image: Image.Image, timeout: float = OCR_TIMEOUT_SECONDS) -> list[OcrLine]:
    """Run OCR in a worker thread with a time limit. A run that overshoots is abandoned (the
    thread is a daemon and ends with the process) and the caller gets a clear message."""
    out: dict = {}
    worker = threading.Thread(target=_run, args=(image, out), daemon=True)
    worker.start()
    worker.join(timeout)
    if worker.is_alive():
        raise ImagePromptError(
            "Reading the image took too long and was stopped. Try a smaller or clearer picture.",
            code="ocr_timeout",
            status=422,
        )
    if "error" in out:
        raise out["error"]
    return out.get("lines", [])
