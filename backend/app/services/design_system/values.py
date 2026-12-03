"""Allow-listed value readers (ADR 0017). Each function returns only numbers, fixed words or
names that passed a strict pattern, never a copy of the input text."""

import re
from dataclasses import dataclass

from app.services.design_system import colour
from app.services.design_system import defaults as d

UNITS = ("px", "rem", "em", "pt")  # the only units accepted
_DIM = re.compile(r"(?<![\w.#])(-?\d{1,6}(?:\.\d{1,4})?)\s*(px|rem|em|pt)?(?![\w%]|\.\d)", re.I)
_SLASH = re.compile(
    r"(\d{1,4}(?:\.\d{1,3})?)\s*(px|rem|em|pt)\s*/\s*(\d{1,4}(?:\.\d{1,3})?)\s*(px|rem|em|pt)?",
    re.I,
)

RANGES = {  # px (or the unit named) allowed per group
    "size": (6, 200), "spacing": (0, 256), "radius": (0, 9999), "border_width": (0, 32),
    "breakpoint": (200, 4000), "content_width": (240, 4000), "height": (16, 120),
    "padding": (0, 128), "modal_width": (200, 2000), "line_height": (0.8, 3.0),
    "letter_spacing": (-0.2, 1.0), "weight": (100, 900),
}  # fmt: skip

WEIGHT_WORDS = {
    "thin": 100, "hairline": 100, "extralight": 200, "ultralight": 200, "light": 300,
    "regular": 400, "normal": 400, "book": 400, "medium": 500, "semibold": 600,
    "demibold": 600, "bold": 700, "extrabold": 800, "ultrabold": 800, "black": 900,
    "heavy": 900,
}  # fmt: skip
_WEIGHT_ORDER = sorted(WEIGHT_WORDS, key=len, reverse=True)
ROUND_WORDS = {"full", "pill", "circle", "round", "rounded", "circular"}

GENERICS = {"sans-serif", "serif", "monospace", "cursive", "fantasy"}
IGNORED_FONT_WORDS = {
    "system-ui", "-apple-system", "ui-sans-serif", "ui-serif", "ui-monospace", "ui-rounded",
    "emoji", "math", "fangsong", "inherit", "initial", "unset", "var",
}  # fmt: skip
_FONT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 \-]{0,39}$")
_FONT_BAD = re.compile(r"url\s*\(|[;{}<>\\@]|javascript|expression", re.I)


@dataclass(frozen=True)
class Dim:
    px: float  # normalised to px (base 16)
    note: str | None
    unit: str | None


def tidy(n: float) -> float | int:
    n = round(n, 3)
    return int(n) if n == int(n) else n


def dims(text: str) -> list[Dim]:
    out = []
    for m in _DIM.finditer(text[:600]):
        num = float(m.group(1))
        unit = (m.group(2) or "").lower() or None
        if unit in ("rem", "em"):
            px, note = num * 16, f"Converted from {m.group(1)}{unit} (base 16 px)."
        elif unit == "pt":
            px, note = num * 4 / 3, f"Converted from {m.group(1)}pt."
        elif unit == "px":
            px, note = num, None
        else:
            px, note = num, "No unit stated; px assumed."
        out.append(Dim(tidy(px), note, unit))
        if len(out) >= 12:
            break
    return out


def in_range(value: float, group: str) -> bool:
    lo, hi = RANGES[group]
    return lo <= value <= hi


def first_dim(text: str, group: str, need_unit: bool = False) -> Dim | None:
    """The first dimension inside the range for ``group`` (None if there is none)."""
    for dm in dims(text):
        if need_unit and dm.unit is None:
            continue
        if in_range(dm.px, group):
            return dm
    return None


def parse_weight(text: str) -> int | None:
    m = re.search(r"(?<![\d.])([1-9]00)(?![\w]|\.\d)", text)
    if m:
        return int(m.group(1))
    if len(text) > 30:
        return None
    compact = re.sub(r"[\s_-]+", "", text.lower())
    for word in _WEIGHT_ORDER:
        if word in compact:
            return WEIGHT_WORDS[word]
    return None


def parse_slash(text: str) -> tuple[float, float, bool] | None:
    """``32px/1.2`` or ``16px / 24px`` -> (size px, line height, line height is px)."""
    m = _SLASH.search(text)
    if not m:
        return None
    size = float(m.group(1)) * (16 if m.group(2).lower() in ("rem", "em") else 1)
    if m.group(2).lower() == "pt":
        size = float(m.group(1)) * 4 / 3
    lh = float(m.group(3))
    unit = (m.group(4) or "").lower()
    if unit in ("rem", "em"):
        return size, lh * 16, True
    if unit == "pt":
        return size, lh * 4 / 3, True
    if unit == "px":
        return size, lh, True
    return size, lh, False


def parse_shadow(text: str) -> tuple[str | None, str | None]:
    """A normalised ``[inset ]x y blur spread #colour`` list, or (None, reason)."""
    if re.fullmatch(r"\s*none\s*", text, re.I):
        return None, "none"
    layers, depth, cur = [], 0, ""
    for ch in text[:400]:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            layers.append(cur)
            cur = ""
        else:
            cur += ch
    layers.append(cur)
    out = []
    for layer in layers[:4]:
        hits = [h for h in colour.scan_colours(layer) if h.value]
        col = hits[0].value if hits else "#0000001a"
        rest = layer
        for h in sorted(colour.scan_colours(layer), key=lambda h: -h.start):
            rest = rest[: h.start] + " " + rest[h.end :]
        nums = [dm.px for dm in dims(rest)]
        if not 2 <= len(nums) <= 4:
            return None, "unreadable"
        x, y = nums[0], nums[1]
        blur = nums[2] if len(nums) > 2 else 0
        spread = nums[3] if len(nums) > 3 else 0
        if not (-200 <= x <= 200 and -200 <= y <= 200 and 0 <= blur <= 400):
            return None, "range"
        if not -200 <= spread <= 200:
            return None, "range"
        inset = "inset " if re.search(r"\binset\b", rest, re.I) else ""
        out.append(f"{inset}{tidy(x)}px {tidy(y)}px {tidy(blur)}px {tidy(spread)}px {col}")
    if not out:
        return None, "unreadable"
    return ", ".join(out), None


def clean_label(text: str, limit: int = 40) -> str:
    """A display label limited to letters, digits, spaces and hyphens."""
    s = re.sub(r"[^A-Za-z0-9 \-]+", " ", text)
    return re.sub(r"\s+", " ", s).strip()[:limit].strip()


def slug(text: str, limit: int = 30) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:limit].strip("-")


def parse_font(raw: str, key: str) -> tuple[dict | None, list[str]]:
    """-> (font token fields {value, stack, generic} or None, rejected names)."""
    text = raw.strip().rstrip(";").strip()
    if _FONT_BAD.search(text) or ";" in text:
        return None, ["(value refused)"]
    text = re.sub(r"\([^)]*\)", " ", text)  # '(Google Fonts)', '(700)'
    names: list[str] = []
    rejected: list[str] = []
    generic = None
    for seg in text.split(",")[:8]:
        seg = re.sub(r"\s+", " ", seg.strip().strip("\"'`").strip())
        if not seg:
            continue
        low = seg.lower()
        if low in GENERICS:
            generic = generic or low
            continue
        if low in IGNORED_FONT_WORDS or seg.startswith("-"):
            continue
        seg = re.sub(r"\s+[1-9]00$", "", seg)  # 'Roboto 400'
        words = seg.split(" ")
        while len(words) > 1 and re.sub(r"[-]", "", words[-1].lower()) in WEIGHT_WORDS:
            words.pop()  # 'Montserrat Bold'
        seg = " ".join(words)
        if _FONT_NAME.match(seg) and len(seg.split(" ")) <= 5:
            if seg not in names:
                names.append(seg)
        else:
            rejected.append("name with unsupported characters or length")
    if not names:
        return None, rejected
    low0 = names[0].lower()
    if generic is None:
        if key == "mono" or re.search(r"mono|code|courier|consolas|menlo", low0):
            generic = "monospace"
        elif low0 in d.SERIF_FONTS:
            generic = "serif"
        else:
            generic = "sans-serif"
    return {"value": names[0], "stack": names[:5], "generic": generic}, rejected
