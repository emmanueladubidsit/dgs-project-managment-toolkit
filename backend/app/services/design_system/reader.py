"""Reads a design-system Markdown text into raw ``Entry`` records (ADR 0017).

It understands headings, Markdown tables, bullet lists and plain ``name: value`` lines, and
fenced code (CSS custom properties, JSON-like and YAML-like token blocks). It does not decide
what a name means; ``parser.py`` does. Input is untrusted: line count, line length and entry
count are capped, and nothing here is ever executed or evaluated."""

import re
from dataclasses import dataclass

from app.services.design_system import colour

MAX_LINES = 6000
MAX_LINE_CHARS = 600
MAX_ENTRIES = 4000

_MD_LINK = re.compile(r"\[([^\]]{0,200})\]\([^)]{0,300}\)")
_TAG = re.compile(r"<[^>]{0,200}>")
_BULLET = re.compile(r"^\s*(?:[-*+•]|\d{1,3}[.)])\s+")
_HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*([\w+-]*)")
_SEP = re.compile(r"\s*(?::|=|—|–|→|->|\s-\s)\s*")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_NOT_COLOUR_WORDS = set(colour.NAMED) | {"slate", "charcoal", "ink", "midnight", "zinc", "neutral"}
_SKIP_NAMES = {
    "usage", "use", "used for", "notes", "note", "description", "when to use", "example",
    "examples", "purpose", "contrast", "accessibility", "rationale", "avoid", "do", "dont",
}  # fmt: skip
VALUE_LABELS = {
    "hex", "value", "colour", "color", "rgb", "hsl", "default", "swatch", "css", "token",
}  # fmt: skip
PROPERTY_WORDS = {
    "size", "weight", "height", "width", "padding", "radius", "border", "line", "letter",
    "spacing", "font", "family", "typeface", "tracking", "leading", "striped", "striping",
    "zebra", "min", "max", "x", "y", "horizontal", "vertical", "shadow", "rows",
}  # fmt: skip


@dataclass
class Entry:
    name: str
    value: str
    line: int
    mode: str  # "light" | "dark"
    ctx: str  # lower-case heading + block path, for group detection
    heading: str = ""
    field: str | None = None  # table column kind: size, weight, lineheight, letter, family
    hint: str = ""  # a role/usage cell next to the name
    origin: str = "text"  # text | table | code


@dataclass
class ReadResult:
    entries: list[Entry]
    truncated: bool
    line_count: int


def plain(s: str) -> str:
    s = _MD_LINK.sub(r"\1", s)
    s = _TAG.sub(" ", s)
    s = s.replace("**", "").replace("__", "").replace("`", "").replace("*", "")
    return re.sub(r"\s+", " ", s).strip()


def is_marker(text: str, word: str) -> bool:
    """``dark`` / ``light`` as a mode marker, not part of a colour name such as 'dark blue'."""
    for m in re.finditer(rf"\b{word}\b(?:[\s-]+(\w+))?", text.lower()):
        if m.group(1) not in _NOT_COLOUR_WORDS:
            return True
    return False


def mode_in(text: str) -> str | None:
    dk, lt = is_marker(text, "dark"), is_marker(text, "light")
    if dk and not lt:
        return "dark"
    if lt and not dk:
        return "light"
    return None


def _split_cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")][:20]


def _col_kind(h: str) -> str | None:
    h = h.lower()
    if is_marker(h, "dark"):
        return "dark"
    if is_marker(h, "light") and "line" not in h:
        return "light"
    if "line" in h and "height" in h or "leading" in h:
        return "lineheight"
    if re.search(r"letter|tracking|kerning", h):
        return "letter"
    if "weight" in h:
        return "weight"
    if "size" in h:
        return "size"
    if re.search(r"font|family|typeface", h):
        return "family"
    if "role" in h:
        return "role"
    if re.search(r"name|token|variable|element|style|level|property|item|label|component", h):
        return "name"
    if re.search(r"hex|rgb|hsl|value|colou?r|code|default|css", h):
        return "value"
    if re.search(r"usage|use|purpose|description|notes?|when|where", h):
        return "usage"
    return None


def _name_mode(name: str, mode: str) -> tuple[str, str]:
    """A leading 'dark' or 'light' word in a name sets the mode (``dark-bg``, ``Dark: text``)."""
    parts = re.split(r"[\s_.\-]+", name.strip())
    if (
        len(parts) > 1
        and parts[0].lower() in ("dark", "light")
        and is_marker(parts[0], parts[0].lower())
    ):
        return " ".join(parts[1:]), parts[0].lower()
    return name, mode


_PAIR = re.compile(
    r"""["']?(-{0,2}[A-Za-z_$][\w\-. $@/]{0,60}?)["']?\s*:\s*"""
    r"""("[^"]{0,200}"|'[^']{0,200}'|[^,;}]{1,200})"""
)
_KV = re.compile(r"""^["']?(-{0,2}[A-Za-z_$][\w\-. $@/]{0,60}?)["']?\s*:\s*(.*)$""")
_KEYLIKE = re.compile(r"""^["']?([A-Za-z_$][\w\- ]{0,40})["']?\s*[:=]\s*$""")
_JSVAR = re.compile(r"^(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*$")


@dataclass
class _Frame:
    kind: str  # "b" brace, "y" yaml indent
    label: str | None
    mode: str
    indent: int = 0


class _Fence:
    def __init__(self, base_mode: str):
        self.base = base_mode
        self.frames: list[_Frame] = []

    def mode(self) -> str:
        return self.frames[-1].mode if self.frames else self.base

    def path(self) -> list[str]:
        return [f.label for f in self.frames if f.label]

    def _mode_for(self, text: str) -> str:
        return mode_in(text) or self.mode()

    def feed(self, raw: str) -> list[tuple[str, str, str, list[str]]]:
        """-> [(key, value, mode, path)]"""
        s = re.sub(r"/\*.*?\*/", " ", raw)
        s = re.sub(r"(^|\s)//.*$", " ", s)
        if s.lstrip().startswith("#") and not s.lstrip().startswith("#{"):
            return []  # a YAML comment
        if not s.strip():
            return []
        indent = len(s) - len(s.lstrip(" "))
        s = s.strip()
        out: list[tuple[str, str, str, list[str]]] = []
        while s[:1] in ("}", "]"):
            for i in range(len(self.frames) - 1, -1, -1):
                if self.frames[i].kind == "b":
                    del self.frames[i:]
                    break
            s = s[1:].lstrip(" ,;")
        if not s:
            return out
        while self.frames and self.frames[-1].kind == "y" and self.frames[-1].indent >= indent:
            self.frames.pop()
        if "{" in s and "}" in s and s.index("{") < s.rindex("}"):
            sel = s[: s.index("{")]
            body = s[s.index("{") + 1 : s.rindex("}")]
            mode = self._mode_for(sel)
            key = self._key_of(sel)
            path = self.path() + ([key] if key else [])
            for k, v in _PAIR.findall(body):
                out.append((k, v.strip().strip("\"'"), mode, path))
            return out
        if s.endswith("{") or s.endswith("["):
            sel = s[:-1].strip()
            key = self._key_of(sel)
            self.frames.append(_Frame("b", key, self._mode_for(sel), indent))
            return out
        m = _KV.match(s)
        if m:
            key, val = m.group(1), m.group(2).strip().rstrip(",;").strip()
            val = val.strip("\"'")
            if val == "":
                self.frames.append(_Frame("y", key, self._mode_for(key), indent))
            else:
                out.append((key, val, self.mode(), self.path()))
        return out

    @staticmethod
    def _key_of(sel: str) -> str | None:
        m = _KEYLIKE.match(sel.strip()) or _JSVAR.match(sel.strip())
        return m.group(1).strip() if m else None


def read_entries(markdown: str) -> ReadResult:
    text = markdown.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    lines = text.split("\n")
    truncated = len(lines) > MAX_LINES
    lines = lines[:MAX_LINES]
    entries: list[Entry] = []
    stack: list[tuple[int, str]] = []
    label_mode: str | None = None
    fence: _Fence | None = None
    fence_marker = ""
    headers: list[str] | None = None

    def ctx_of(extra: list[str] | None = None) -> str:
        last = stack[-1][1] if stack else ""
        return (last + " " + " ".join(extra or [])).lower()

    def base_mode() -> str:
        return label_mode or mode_in(" ".join(t for _, t in stack[::-1][:3])) or "light"

    def heading_mode() -> str | None:
        for _, t in reversed(stack):
            m = mode_in(t)
            if m:
                return m
        return None

    def add(name, value, line, mode, ctx, field=None, hint="", origin="text") -> None:
        name, value = plain(name), plain(value)
        if not name or not value or len(entries) >= MAX_ENTRIES:
            return
        name, mode = _name_mode(name, mode)
        entries.append(
            Entry(name, value, line, mode, ctx, stack[-1][1] if stack else "", field, hint, origin)
        )

    def cur_mode() -> str:
        return label_mode or heading_mode() or "light"

    i = 0
    while i < len(lines):
        raw = lines[i][:MAX_LINE_CHARS]
        lineno = i + 1
        i += 1
        if fence is not None:
            if raw.strip().startswith(fence_marker):
                fence = None
                continue
            for key, val, mode, path in fence.feed(raw):
                name = ".".join([p for p in path if not mode_in(p)] + [key])
                add(name, val, lineno, mode, ctx_of(path), origin="code")
            continue
        fm = _FENCE.match(raw)
        if fm:
            fence_marker = fm.group(1)[0] * len(fm.group(1))
            fence = _Fence(cur_mode())
            headers = None
            continue
        hm = _HEADING.match(raw)
        if hm:
            level, title = len(hm.group(1)), plain(hm.group(2))
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
            label_mode = None
            headers = None
            _text_line(title, lineno, add, ctx_of(), cur_mode(), "")
            continue
        if "|" in raw and raw.count("|") >= 2:
            if _TABLE_SEP.match(raw):
                continue
            nxt = lines[i][:MAX_LINE_CHARS] if i < len(lines) else ""
            if headers is None and _TABLE_SEP.match(nxt):
                headers = [_col_kind(plain(c)) or "" for c in _split_cells(raw)]
                continue
            _table_row(_split_cells(raw), headers, lineno, add, ctx_of(), cur_mode())
            continue
        headers = None
        text = plain(_BULLET.sub("", raw.lstrip("> ")))
        if text:
            lm = _label_mode(text)
            if lm:
                label_mode = lm
            else:
                _text_line(text, lineno, add, ctx_of(), cur_mode(), stack[-1][1] if stack else "")
    return ReadResult(entries, truncated, len(lines))


def _label_mode(text: str) -> str | None:
    """A short line that only announces a mode ('Dark mode', 'Light theme:')."""
    t = text.rstrip(":").strip()
    if len(t.split()) <= 4 and not colour.scan_colours(t) and ":" not in t and "=" not in t:
        return mode_in(t)
    return None


def _split_pair(text: str) -> tuple[str, str] | None:
    m = _SEP.search(text)
    if m:
        name, value = text[: m.start()].strip(), text[m.end() :].strip()
        if name and value and len(name) <= 60 and len(name.split()) <= 8:
            name_hits = colour.scan_colours(name)
            if name_hits and not colour.scan_colours(value):
                if name_hits[0].start == 0:
                    return value, name  # '#123456 — Primary'
                prefix = name[: name_hits[0].start].strip(" ([:-—–=")
                if prefix:  # 'Primary Blue (#0066CC): used for buttons'
                    return prefix, name[name_hits[0].start :]
            return name, value
    hits = colour.scan_colours(text)
    if hits:
        prefix = text[: hits[0].start].strip(" ([:-—–=")
        if prefix and len(prefix) <= 50 and len(prefix.split()) <= 6:
            return prefix, text[hits[0].start :]
    return None


_BARE_PAIR = re.compile(r"^([A-Za-z][A-Za-z \-]{1,30}?)\s+(-?\d.*)$")
_SENTENCE = re.compile(r"(?<=[a-z0-9%])\.\s+(?=[A-Z])")


def _text_line(text, lineno, add, ctx, mode, last_heading="") -> None:
    low = text.lower()
    if re.search(r"\btables?\b", low) and re.search(r"\b(strip\w*|zebra|alternat\w*)\b", low):
        neg = re.search(r"\b(no|not|without|never)\b", low)
        add("table striped", "no" if neg else "yes", lineno, mode, ctx)
        return
    segments = [text]
    if ";" in text and not re.search(r"[{}<>]", text):
        segments = [x.strip() for x in text.split(";") if x.strip()][:8]
    for i, seg in enumerate(segments):
        parts = _SENTENCE.split(seg)[:6] if seg.count(":") >= 2 else [seg]
        for part in parts:
            _one(part, lineno, add, ctx, mode, last_heading, bare=i > 0)


def _one(text, lineno, add, ctx, mode, last_heading, bare=False) -> None:
    pair = _split_pair(text)
    if not pair and bare:
        m = _BARE_PAIR.match(text)
        pair = (m.group(1), m.group(2)) if m else None
    if not pair:
        return
    name, value = pair
    if name.lower().strip(" :") in _SKIP_NAMES:
        return
    toks = {t for t in re.split(r"[^a-z0-9]+", name.lower()) if t}
    if last_heading and toks and (toks <= VALUE_LABELS):
        name = last_heading  # '- Hex: #123' under '### Primary'
    elif last_heading and toks and toks <= PROPERTY_WORDS:
        name = f"{last_heading} {name}"  # '- Height: 40px' under '### Buttons'
    add(name, value, lineno, mode, ctx)


def _table_row(cells, headers, lineno, add, ctx, mode) -> None:
    if not cells or not any(cells):
        return
    kinds = list(headers) if headers else []
    kinds += [""] * (len(cells) - len(kinds))
    name_i = next((i for i, k in enumerate(kinds[: len(cells)]) if k == "name"), None)
    if name_i is None:
        name_i = next((i for i, k in enumerate(kinds[: len(cells)]) if k == "role"), None)
    if name_i is None:
        name_i = 0
    name = plain(cells[name_i])
    hint = ""
    for i, k in enumerate(kinds[: len(cells)]):
        if i != name_i and k in ("role", "usage"):
            c = plain(cells[i])
            if k == "role" or len(c.split()) <= 3:
                hint = hint or c
    row_has_colour = any(
        h.value for i, c in enumerate(cells) if i != name_i for h in colour.scan_colours(c)
    )
    for i, cell in enumerate(cells):
        if i == name_i:
            continue
        k = kinds[i]
        if k in ("role", "usage", "name"):
            continue
        if row_has_colour and k in ("value", "") and not colour.scan_colours(cell):
            continue  # a colour-name or contrast cell next to the hex cell
        m = mode
        if k == "dark":
            m = "dark"
        elif k == "light":
            m = "light"
        field = k if k in ("size", "weight", "lineheight", "letter", "family") else None
        add(name, cell, lineno, m, ctx, field=field, hint=hint, origin="table")
