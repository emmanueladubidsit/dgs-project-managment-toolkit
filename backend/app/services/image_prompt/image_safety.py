"""Uploaded images are untrusted files (ADR 0016 §4).

The type comes from the file signature, never the name or declared type. Limits: 10 MB of bytes,
40 megapixels (checked from the header before the pixels are decoded, plus Pillow's own
decompression-bomb guard). The returned image is a fresh copy with no EXIF or other metadata,
flattened to RGB, first frame only, long side reduced to 4,000 px. Bytes are never executed or
rendered by the server."""

import io
import warnings
from dataclasses import dataclass

from PIL import Image, ImageFile, UnidentifiedImageError

from app.services.image_prompt.errors import ImagePromptError

MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 40_000_000
MAX_SIDE = 4000
ALLOWED_FORMATS = ("PNG", "JPEG", "WEBP", "GIF", "BMP")

_NOT_AN_IMAGE = "This file is not a supported image. Use a PNG, JPEG, WebP, GIF or BMP picture."


@dataclass
class SafeImage:
    image: Image.Image  # RGB, metadata-free, long side <= MAX_SIDE
    format: str
    width: int  # of the original upload
    height: int
    warnings: list[str]


def sniff_format(data: bytes) -> str | None:
    """The image type from its first bytes, or None (SVG, HTML, text and the rest)."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "GIF"
    if data[:2] == b"BM" and len(data) > 26:
        return "BMP"
    return None


def load_safe_image(data: bytes) -> SafeImage:
    if not data:
        raise ImagePromptError("The file is empty.")
    if len(data) > MAX_BYTES:
        raise ImagePromptError(
            f"The image is larger than {MAX_BYTES // (1024 * 1024)} MB. Use a smaller picture.",
            code="image_too_large",
            status=413,
        )
    fmt = sniff_format(data)
    if fmt is None:
        raise ImagePromptError(_NOT_AN_IMAGE, code="unsupported_image_type", status=415)
    warns: list[str] = []
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            ImageFile.LOAD_TRUNCATED_IMAGES = False
            with Image.open(io.BytesIO(data), formats=[fmt]) as img:
                width, height = img.size
                if width < 1 or height < 1 or width * height > MAX_PIXELS:
                    raise ImagePromptError(
                        f"The image is too large ({width} x {height} pixels). "
                        f"The limit is {MAX_PIXELS // 1_000_000} megapixels.",
                        code="image_too_large",
                        status=413,
                    )
                if fmt == "GIF":
                    img.seek(0)  # first frame only
                    if getattr(img, "n_frames", 1) > 1:
                        warns.append("Only the first frame of the animated GIF was used.")
                img.load()  # decode here, inside the guard
                rgba = img.convert("RGBA")
    except ImagePromptError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as e:
        raise ImagePromptError(
            "The image has too many pixels to open safely.", "image_too_large", 413
        ) from e
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError, MemoryError) as e:
        raise ImagePromptError(
            "The image is damaged or could not be read.", "unreadable_image"
        ) from e
    # Flatten transparency onto white (OCR reads dark text on a light ground) in a new image,
    # which carries none of the original's EXIF, ICC profile, comments or text chunks.
    flat = Image.new("RGB", rgba.size, (255, 255, 255))
    flat.paste(rgba, mask=rgba.getchannel("A"))
    if max(flat.size) > MAX_SIDE:
        flat.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
        warns.append(
            f"The image was reduced to {flat.width} x {flat.height} pixels before reading."
        )
    return SafeImage(flat, fmt, width, height, warns)


def to_data_uri(image: Image.Image, max_bytes: int = 8 * 1024 * 1024) -> str:
    """A metadata-free PNG (JPEG if the PNG is too big) as a data URI for AI vision."""
    import base64

    buf = io.BytesIO()
    image.save(buf, format="PNG")
    mime = "image/png"
    if buf.tell() > max_bytes:
        buf = io.BytesIO()
        image.save(buf, format="JPEG", quality=88)
        mime = "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(buf.getvalue()).decode('ascii')}"
