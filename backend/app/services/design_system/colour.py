"""Colour reading (ADR 0017). Finds hex, rgb()/rgba(), hsl()/hsla() and a small set of colour
names in text and normalises each to ``#rrggbb`` or ``#rrggbbaa`` (lower case). Nothing else
ever leaves this module, so a stored colour cannot carry CSS or HTML."""

import colorsys
import re
from dataclasses import dataclass

NAMED = {
    "black": "#000000", "white": "#ffffff", "red": "#ff0000", "green": "#008000",
    "blue": "#0000ff", "yellow": "#ffff00", "orange": "#ffa500", "purple": "#800080",
    "pink": "#ffc0cb", "grey": "#808080", "gray": "#808080", "teal": "#008080",
    "navy": "#000080", "maroon": "#800000", "cyan": "#00ffff", "magenta": "#ff00ff",
    "brown": "#a52a2a", "silver": "#c0c0c0", "gold": "#ffd700", "lime": "#00ff00",
    "indigo": "#4b0082", "violet": "#ee82ee", "crimson": "#dc143c", "coral": "#ff7f50",
    "olive": "#808000",
}  # fmt: skip

_HEX = re.compile(r"#([0-9A-Fa-f]{1,8})(?![0-9A-Za-z])")
_FUNC = re.compile(r"\b(rgba?|hsla?)\(\s*([^()]{1,80}?)\s*\)", re.IGNORECASE)
_SPLIT = re.compile(r"[,\s/]+")


@dataclass(frozen=True)
class ColourHit:
    value: str | None  # normalised colour, or None when it looked like a colour but is invalid
    start: int
    end: int


def _hex2(n: float) -> str:
    return f"{max(0, min(255, round(n))):02x}"


def _alpha_suffix(alpha: float) -> str:
    return "" if alpha >= 0.9995 else _hex2(alpha * 255)


def _num(token: str, *, percent_scale: float | None = None) -> float | None:
    """A number, or a percentage scaled to ``percent_scale``; None if it is neither."""
    try:
        if token.endswith("%"):
            if percent_scale is None:
                return None
            return float(token[:-1]) / 100 * percent_scale
        return float(token)
    except ValueError:
        return None


def normalise_hex(digits: str) -> str | None:
    if len(digits) in (3, 4):
        digits = "".join(c * 2 for c in digits)
    if len(digits) not in (6, 8):
        return None
    digits = digits.lower()
    if len(digits) == 8 and digits.endswith("ff"):
        digits = digits[:6]
    return "#" + digits


def _parse_func(kind: str, args: str) -> str | None:
    parts = [p for p in _SPLIT.split(args.strip()) if p]
    if len(parts) not in (3, 4):
        return None
    alpha = 1.0
    if len(parts) == 4:
        a = _num(parts[3], percent_scale=1.0)
        if a is None or not 0 <= a <= 1:
            return None
        alpha = a
    if kind.startswith("rgb"):
        vals = [_num(p, percent_scale=255) for p in parts[:3]]
        if any(v is None or not 0 <= v <= 255 for v in vals):
            return None
        return "#" + "".join(_hex2(v) for v in vals) + _alpha_suffix(alpha)  # type: ignore[arg-type]
    h_raw = parts[0].lower().removesuffix("deg")
    h = _num(h_raw)
    s = _num(parts[1], percent_scale=1.0) if parts[1].endswith("%") else None
    li = _num(parts[2], percent_scale=1.0) if parts[2].endswith("%") else None
    if h is None or s is None or li is None or not (0 <= s <= 1 and 0 <= li <= 1):
        return None
    if not -3600 <= h <= 3600:
        return None
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, li, s)
    return "#" + _hex2(r * 255) + _hex2(g * 255) + _hex2(b * 255) + _alpha_suffix(alpha)


def scan_colours(text: str) -> list[ColourHit]:
    """Every colour-looking literal in ``text`` in order; invalid ones carry ``value=None``."""
    hits: list[ColourHit] = []
    for m in _HEX.finditer(text):
        digits = m.group(1)
        value = normalise_hex(digits) if len(digits) in (3, 4, 6, 8) else None
        hits.append(ColourHit(value, m.start(), m.end()))
    for m in _FUNC.finditer(text):
        hits.append(ColourHit(_parse_func(m.group(1).lower(), m.group(2)), m.start(), m.end()))
    hits.sort(key=lambda h: h.start)
    return hits


def named_colour(text: str) -> str | None:
    """A colour name, only when the whole value is that one word (never picked out of prose)."""
    word = re.sub(r"^[\s\"'`*_]+|[\s\"'`*_.;,]+$", "", text).lower()
    return NAMED.get(word)


def to_rgba(value: str) -> tuple[int, int, int, float]:
    r, g, b = (int(value[i : i + 2], 16) for i in (1, 3, 5))
    a = int(value[7:9], 16) / 255 if len(value) == 9 else 1.0
    return r, g, b, a
