"""Rule-based design-token parser (ADR 0017). Deterministic, no AI, no network.

``parse(markdown)`` reads the text into entries (``reader.py``), decides what each name means
(role synonyms, type styles, spacing, radii, components...) and returns the stated tokens plus
warnings. Every stored value comes from an allow-listed reader (``colour.py``, ``values.py``);
no part of the input text is copied into a token."""

import re

from app.services.design_system import colour, values
from app.services.design_system import defaults as d
from app.services.design_system.reader import MAX_LINES, Entry, read_entries
from app.services.design_system.theme import token

NOISE = {
    "color",
    "colors",
    "colour",
    "colours",
    "palette",
    "theme",
    "the",
    "a",
    "an",
    "of",
    "is",
    "are",
    "for",
    "our",
    "use",
    "used",
    "token",
    "tokens",
    "var",
    "semantic",
}
COMPONENT_WORDS = {
    "button",
    "buttons",
    "btn",
    "input",
    "inputs",
    "field",
    "fields",
    "nav",
    "navbar",
    "navigation",
    "header",
    "footer",
    "sidebar",
    "modal",
    "dialog",
    "table",
    "tab",
    "tabs",
    "link",
    "links",
    "hover",
    "focus",
    "active",
    "pressed",
    "disabled",
    "chart",
    "gradient",
    "code",
    "tooltip",
    "menu",
    "badge",
    "tag",
    "chip",
    "toast",
    "icon",
    "avatar",
    "form",
    "select",
    "selected",
    "overlay",
    "scrim",
}
TEXTISH = {"text", "foreground", "fg", "ink", "copy"}
MUTEDISH = {
    "muted",
    "secondary",
    "subtle",
    "tertiary",
    "dim",
    "soft",
    "placeholder",
    "weak",
    "faint",
    "quiet",
}
BORDERISH = {"border", "outline", "divider", "stroke", "separator", "hairline"}
SURFACEISH = {"surface", "card", "panel", "elevated", "paper", "layer"}
BGISH = {"background", "bg", "canvas", "page"}
STATUS = {
    "success": "success",
    "positive": "success",
    "warning": "warning",
    "caution": "warning",
    "danger": "danger",
    "error": "danger",
    "destructive": "danger",
    "negative": "danger",
    "critical": "danger",
    "info": "info",
    "information": "info",
    "notice": "info",
}
SHADE_WORDS = {"light", "lighter", "dark", "darker", "alt", "variant", "soft", "strong", "deep"}
COMPONENTS = {
    "button": {"button", "buttons", "btn"},
    "input": {"input", "inputs", "field", "fields", "textbox", "textfield"},
    "table": {"table", "tables"},
    "modal": {"modal", "modals", "dialog", "dialogs", "popup"},
}
ALLOWED_PROPS = {
    "button": {"height", "padding_x", "padding_y", "radius"},
    "input": {"height", "border_width", "border_color", "radius"},
    "table": {"striped"},
    "modal": {"width", "radius"},
}
RADIUS_WORDS = {"radius", "radii", "rounded", "corner", "corners"}
CTX_COLOUR = re.compile(r"colou?r|palette|theme|brand|swatch|scheme", re.I)
CTX_TYPE = re.compile(r"typo|font|type scale|text style|heading|type\b", re.I)
_SHADOW_SHAPE = re.compile(
    r"^\s*(?:inset\s+)?-?\d[\d.]*(?:px|rem|em)?\s+-?\d[\d.]*(?:px|rem|em)?\s+\S", re.I
)
MAX_EXTRAS = 40


def tokens_of(name: str) -> list[str]:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", name)
    return [t for t in re.split(r"[^a-z0-9]+", s.lower()) if t and t not in NOISE]


def detect_role(toks: list[str]) -> tuple[str | None, int]:
    """-> (role or None, shade rank). Rank 0 = base value, higher = alternative shade."""
    t = set(toks)
    if t & COMPONENT_WORDS:
        return None, 0
    if "on" in t:
        i = toks.index("on")
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        if nxt not in ("background", "surface", "bg"):
            return None, 0
        role = "text"
        return role, 0
    role: str | None = None
    if t & TEXTISH:
        role = "muted_text" if t & MUTEDISH else "text"
    elif "muted" in t:
        role = "muted_text"
    elif t & BORDERISH:
        role = "border"
    elif t & SURFACEISH:
        role = "surface"
    elif t & BGISH:
        role = "background"
    else:
        for w, r in STATUS.items():
            if w in t:
                role = r
                break
        else:
            if t & {"primary", "brand"}:
                role = "primary"
            elif "secondary" in t:
                role = "secondary"
            elif t & {"accent", "highlight", "tertiary"}:
                role = "accent"
    if role is None:
        return None, 0
    digits = [int(x) for x in toks if x.isdigit()]
    rank = 0
    if digits:
        rank = 1 if digits[0] == 500 else 2
    elif t & SHADE_WORDS:
        rank = 2
    return role, rank


def style_keys(toks: list[str]) -> list[str]:
    s = " ".join(toks)
    m = re.search(r"\bh([1-6])\b", s)
    if m:
        return [f"h{m.group(1)}"]
    m = re.search(r"\b(?:heading|headline|title)\s+([1-6])\b", s)
    if m:
        return [f"h{m.group(1)}"]
    if re.search(r"\bdisplay\b", s):
        return ["display"]
    if re.search(r"\b(?:body|paragraph)\b", s) or (
        re.search(r"\bbase\b", s) and not re.search(r"\b(?:unit|spacing|space|grid)\b", s)
    ):
        return ["body"]
    if re.search(r"\bsmall\b", s):
        return ["small"]
    if re.search(r"\bcaption\b", s):
        return ["caption"]
    return []


def type_prop(toks: list[str]) -> str | None:
    t = set(toks)
    if "weight" in t:
        return "weight"
    if ("line" in t and "height" in t) or "leading" in t:
        return "lineheight"
    if ("letter" in t and "spacing" in t) or t & {"tracking", "kerning"}:
        return "letter"
    if "size" in t:
        return "size"
    return None


def family_key(toks: list[str]) -> str | None:
    t = set(toks)
    if t & {"mono", "monospace", "code", "fixed"}:
        return "mono"
    if t & {"heading", "headings", "headline", "display", "title"}:
        return "heading"
    if t & {"body", "text", "paragraph", "base", "copy", "sans", "default", "ui"}:
        return "body"
    return None


class Collector:
    def __init__(self) -> None:
        self.cands: dict[tuple[str, str], list] = {}
        self.extras: list[dict] = []
        self.fonts: dict[str, dict] = {}
        self.sizes: dict[str, dict] = {}
        self.weights: dict[str, dict] = {}
        self.weight_scale: dict[str, dict] = {}
        self.pending_lh: dict[str, tuple] = {}
        self.pending_ls: dict[str, tuple] = {}
        self.spacing: dict[str, dict] = {}
        self.radii: dict[str, dict] = {}
        self.border_widths: dict[str, dict] = {}
        self.shadows: dict[str, dict] = {}
        self.breakpoints: dict[str, dict] = {}
        self.content_width: dict | None = None
        self.components: dict[str, dict[str, dict]] = {}
        self.warnings: list[dict] = []
        self.unmapped = 0
        self.order = 0
        self._seen_warn: set = set()

    # -- helpers -----------------------------------------------------------------------
    def warn(self, code: str, severity: str, message: str, line: int | None) -> None:
        key = (code, message, line)
        if key in self._seen_warn or len(self.warnings) >= 200:
            return
        self._seen_warn.add(key)
        self.warnings.append({"code": code, "severity": severity, "message": message, "line": line})

    def _put(self, bucket: dict, key: str, tok: dict) -> None:
        if key and key not in bucket and len(bucket) < 60:
            bucket[key] = tok

    def _range_warn(self, label: str, dm_text: str, group: str, line: int) -> None:
        lo, hi = values.RANGES[group]
        self.warn(
            "value_out_of_range",
            "warning",
            f"{label}: a value is outside the accepted range ({lo} to {hi}) and was dropped.",
            line,
        )

    # -- entry point ---------------------------------------------------------------------
    def classify(self, e: Entry) -> None:
        toks = tokens_of(e.name)
        if not toks and not e.name:
            return
        label = values.clean_label(e.name) or "value"
        for fn in (
            self._component,
            self._shadow,
            self._colour,
            self._typography,
            self._family,
            self._weight_scale,
            self._dimension_groups,
        ):
            if fn(e, toks, label):
                return
        role, _ = detect_role(toks)
        if (
            role
            and len(e.value) <= 60
            and (
                CTX_COLOUR.search(e.ctx + " " + e.name)
                or re.search(r"[#;{}()<>]", e.value)
                or len(e.value.split()) <= 2
            )
        ):
            self.warn(
                "value_unreadable",
                "warning",
                f'Could not read a colour for "{label}".',
                e.line,
            )
            return
        self.unmapped += 1

    # -- components ------------------------------------------------------------------------
    def _component(self, e: Entry, toks: list[str], label: str) -> bool:
        tset = set(toks)
        comp, from_name = None, False
        for c, words in COMPONENTS.items():
            if tset & words:
                comp, from_name = c, True
        if comp is None:
            htoks = set(tokens_of(e.heading))
            for c, words in COMPONENTS.items():
                if htoks & words:
                    comp = c
        if comp is None:
            return False
        rset = {t for t in toks if not any(t in w for w in COMPONENTS.values())}
        hits = [h for h in colour.scan_colours(e.value) if h.value]
        prop = None
        if rset & {"striped", "striping", "stripe", "stripes", "zebra", "alternating"}:
            prop = "striped"
        elif "height" in rset:
            prop = "height"
        elif rset & RADIUS_WORDS:
            prop = "radius"
        elif "padding" in rset:
            prop = "padding"
        elif "border" in rset:
            prop = "border"
        elif "width" in rset:
            prop = "width"
        elif comp == "table" and re.search(r"strip|zebra|alternat", e.value, re.I):
            prop = "striped"
        allowed = {
            "striped": comp == "table",
            "height": comp in ("button", "input"),
            "radius": True,
            "padding": comp == "button",
            "border": comp == "input",
            "width": comp == "modal",
        }
        if prop is None or not allowed[prop]:
            return False
        if hits and not (comp == "input" and prop == "border"):
            return False
        if prop == "striped":
            return self._striped(e, label, from_name)
        bucket = self.components.setdefault(comp, {})
        if prop == "radius":
            return self._radius_value(e, bucket, "radius", label)
        if not values.dims(e.value) and not hits:
            if from_name:
                self.warn(
                    "value_unreadable", "warning", f'Could not read a size for "{label}".', e.line
                )
                return True
            return False
        if prop == "border":
            if hits:
                self._put(bucket, "border_color", token(hits[0].value, "stated", e.line))
            dm = values.first_dim(e.value, "border_width", need_unit=True)
            if dm:
                self._put(bucket, "border_width", token(dm.px, "stated", e.line, dm.note))
            return True
        if prop == "padding":
            pads = [dm for dm in values.dims(e.value) if values.in_range(dm.px, "padding")]
            if not pads:
                self._range_warn(label, e.value, "padding", e.line)
                return True
            y, x = (pads[0], pads[1]) if len(pads) > 1 else (pads[0], pads[0])
            if rset & {"x", "horizontal", "inline"}:
                y, x = None, pads[0]
            elif rset & {"y", "vertical", "block"}:
                y, x = pads[0], None
            if x:
                self._put(bucket, "padding_x", token(x.px, "stated", e.line, x.note))
            if y:
                self._put(bucket, "padding_y", token(y.px, "stated", e.line, y.note))
            return True
        group = "height" if prop == "height" else "modal_width"
        dm = values.first_dim(e.value, group)
        if not dm:
            self._range_warn(label, e.value, group, e.line)
            return True
        self._put(bucket, prop, token(dm.px, "stated", e.line, dm.note))
        return True

    def _striped(self, e: Entry, label: str, from_name: bool) -> bool:
        low = e.value.lower()
        if re.search(r"\b(no|false|off|none|disabled|plain|not|never|without)\b", low):
            val, note = False, None
        elif re.search(r"\b(yes|true|on|enabled|striped|zebra|alternat\w*)\b", low):
            val, note = True, None
        elif from_name:
            val, note = True, "Assumed from the description."
        else:
            return False
        self._put(
            self.components.setdefault("table", {}), "striped", token(val, "stated", e.line, note)
        )
        return True

    def _radius_value(self, e: Entry, bucket: dict, key: str, label: str) -> bool:
        word = re.sub(r"[^a-z%0-9 ]", "", e.value.lower()).strip()
        if word in values.ROUND_WORDS or word == "50%":
            self._put(bucket, key, token(9999, "stated", e.line, "Fully rounded."))
            return True
        dm = values.first_dim(e.value, "radius")
        if not dm:
            self._range_warn(label, e.value, "radius", e.line)
            return True
        self._put(bucket, key, token(dm.px, "stated", e.line, dm.note))
        return True

    # -- shadows ---------------------------------------------------------------------------
    def _shadow(self, e: Entry, toks: list[str], label: str) -> bool:
        words = {"shadow", "shadows", "elevation"}
        shaped = bool(_SHADOW_SHAPE.match(e.value))
        named = bool(set(toks) & words or re.search(r"shadow|elevation", e.ctx))
        if not (named or shaped) or not re.search(r"\d", e.value):
            return False
        val, why = values.parse_shadow(e.value)
        if val is None:
            if why != "none":
                self.warn(
                    "value_unreadable", "warning", f'Could not read a shadow for "{label}".', e.line
                )
            return True
        key = values.slug("-".join(t for t in toks if t not in words)) or "default"
        self._put(self.shadows, key, token(val, "stated", e.line))
        return True

    # -- colours ---------------------------------------------------------------------------
    def _colour(self, e: Entry, toks: list[str], label: str) -> bool:
        hits = colour.scan_colours(e.value)
        valid = [h for h in hits if h.value]
        named = None if hits else colour.named_colour(e.value)
        role, rank = detect_role(toks)
        if role is None and e.hint and len(e.hint.split()) <= 6:
            role, rank = detect_role(tokens_of(e.hint))
        colourish = role is not None or bool(CTX_COLOUR.search(e.ctx + " " + e.name))
        if hits and not valid:
            if colourish:
                self.warn(
                    "value_unreadable",
                    "warning",
                    f'Could not read the colour for "{label}".',
                    e.line,
                )
                return True
            return False
        value = valid[0].value if valid else named
        if value is None:
            return False
        if set(toks) & {"shadow", "shadows"}:
            return False
        note = None
        # Colour values inside a type/spacing context are still colours; keep them.
        heading_comp = set(tokens_of(e.heading)) & COMPONENT_WORDS
        if heading_comp and not (set(toks) & COMPONENT_WORDS):
            role = None
            label = values.clean_label(f"{e.heading} {e.name}")
        if role == "border":
            dm = values.first_dim(e.value, "border_width", need_unit=True)
            if dm and e.mode == "light":
                self._put(self.border_widths, "default", token(dm.px, "stated", e.line, dm.note))
        self.order += 1
        if role:
            self.cands.setdefault((e.mode, role), []).append(
                (rank, self.order, value, e.line, note, label)
            )
        else:
            self._extra(label, value, e.mode, e.line, None)
            self.warn(
                "colour_no_role",
                "info",
                f'The colour "{label}" ({value}) has no role; kept as an extra colour.',
                e.line,
            )
        return True

    def _extra(self, name: str, value: str, mode: str, line: int, note: str | None) -> None:
        if not name:
            name = "unnamed"
        for x in self.extras:
            if x["name"] == name and x["value"] == value and x["mode"] == mode:
                return
        if len(self.extras) >= MAX_EXTRAS:
            self.warn(
                "extra_colours_truncated",
                "info",
                f"Only the first {MAX_EXTRAS} extra colours are kept.",
                None,
            )
            return
        x = {"name": name, "value": value, "mode": mode, "source": "stated", "line": line}
        if note:
            x["note"] = note
        self.extras.append(x)

    # -- typography ------------------------------------------------------------------------
    def _typography(self, e: Entry, toks: list[str], label: str) -> bool:
        prop = e.field if e.field in ("size", "weight", "lineheight", "letter") else None
        prop = prop or type_prop(toks)
        keys = style_keys(toks)
        if prop is None and e.field == "family":
            return False
        if prop is None:
            # A style row such as 'H1: 32px / 1.2, bold'.
            has_unit = any(dm.unit for dm in values.dims(e.value))
            if keys and has_unit and not any(h.value for h in colour.scan_colours(e.value)):
                return self._combined(e, keys, label)
            return False
        if not keys:
            t = set(toks)
            if t & {"heading", "headings", "headline"}:
                keys = ["display", "h1", "h2", "h3", "h4", "h5", "h6"]
            elif prop in ("lineheight", "letter") and not e.field:
                keys = ["body"]
            elif prop in ("lineheight", "letter") and e.field:
                self.unmapped += 1
                return True
        if prop == "weight" and not keys:
            return False  # weight words handled by _weight_scale
        if not keys:
            self.unmapped += 1
            return True
        if prop == "size":
            dm = values.first_dim(e.value, "size")
            if not dm:
                self._range_warn(label, e.value, "size", e.line)
                return True
            for k in keys:
                self._put(self.sizes, k, token(dm.px, "stated", e.line, dm.note))
        elif prop == "weight":
            w = values.parse_weight(e.value)
            if w is None:
                self.warn(
                    "value_unreadable",
                    "warning",
                    f'Could not read a font weight for "{label}".',
                    e.line,
                )
                return True
            for k in keys:
                self._put(self.weights, k, token(w, "stated", e.line))
        elif prop == "lineheight":
            self._line_height(e, keys, label)
        else:
            self._letter_spacing(e, keys, label)
        return True

    def _combined(self, e: Entry, keys: list[str], label: str) -> bool:
        k = keys[0]
        sl = values.parse_slash(e.value)
        text = e.value
        if sl:
            size_px, lh, lh_px = sl
            if values.in_range(size_px, "size"):
                self._put(self.sizes, k, token(values.tidy(size_px), "stated", e.line))
            if lh_px:
                self.pending_lh.setdefault(k, (lh, "px", e.line))
            elif lh:
                self.pending_lh.setdefault(k, (lh, "ratio", e.line))
        else:
            dm = values.first_dim(text, "size", need_unit=True)
            if not dm:
                self._range_warn(label, e.value, "size", e.line)
                return True
            self._put(self.sizes, k, token(dm.px, "stated", e.line, dm.note))
        w = values.parse_weight(re.sub(r"\d+(?:\.\d+)?\s*(?:px|rem|em|pt)", " ", text, flags=re.I))
        if w:
            self._put(self.weights, k, token(w, "stated", e.line))
        m = re.search(r"(?:line[- ]?height|lh)\s*[:=]?\s*(-?[\d.]+)\s*(px|rem|em|pt)?", text, re.I)
        if m:
            self._lh_from(k, m.group(1), (m.group(2) or "").lower(), e.line)
        m = re.search(
            r"(?:letter[- ]?spacing|tracking)\s*[:=]?\s*(-?[\d.]+)\s*(em|px|rem)?", text, re.I
        )
        if m:
            self._ls_from(k, m.group(1), (m.group(2) or "em").lower(), e.line)
        return True

    def _lh_from(self, key: str, num: str, unit: str, line: int) -> None:
        try:
            n = float(num)
        except ValueError:
            return
        if unit in ("px", "rem", "em", "pt") and not (unit == "em"):
            px = n * (16 if unit == "rem" else 4 / 3 if unit == "pt" else 1)
            self.pending_lh.setdefault(key, (px, "px", line))
        else:
            self.pending_lh.setdefault(key, (n, "ratio", line))

    def _ls_from(self, key: str, num: str, unit: str, line: int) -> None:
        try:
            n = float(num)
        except ValueError:
            return
        if unit == "em":
            self.pending_ls.setdefault(key, (n, "em", line))
        else:
            px = n * (16 if unit == "rem" else 1)
            self.pending_ls.setdefault(key, (px, "px", line))

    def _line_height(self, e: Entry, keys: list[str], label: str) -> None:
        m = re.search(r"(-?\d+(?:\.\d+)?)\s*(px|rem|em|pt|%)?", e.value)
        if not m:
            self.warn(
                "value_unreadable",
                "warning",
                f'Could not read a line height for "{label}".',
                e.line,
            )
            return
        unit = (m.group(2) or "").lower()
        n = float(m.group(1))
        if unit == "%":
            n, unit = n / 100, ""
        for k in keys:
            self._lh_from(k, str(n), unit, e.line)

    def _letter_spacing(self, e: Entry, keys: list[str], label: str) -> None:
        m = re.search(r"(-?\d+(?:\.\d+)?)\s*(px|rem|em|pt|%)?", e.value)
        if not m:
            self.warn(
                "value_unreadable",
                "warning",
                f'Could not read letter spacing for "{label}".',
                e.line,
            )
            return
        unit = (m.group(2) or "em").lower()
        n = float(m.group(1))
        if unit == "%":
            n, unit = n / 100, "em"
        if unit == "pt":
            n, unit = n * 4 / 3, "px"
        for k in keys:
            self._ls_from(k, str(n), unit, e.line)

    def _family(self, e: Entry, toks: list[str], label: str) -> bool:
        t = set(toks)
        fontish = bool(t & {"font", "fonts", "typeface", "typefaces", "family", "fontfamily"})
        key = family_key(toks)
        typo_ctx = bool(CTX_TYPE.search(e.ctx))
        if not (fontish or (key and typo_ctx)):
            return False
        if t & {"size", "weight", "line", "letter", "height", "spacing"}:
            return False
        if any(dm.unit for dm in values.dims(e.value)) and not fontish:
            return False
        if not re.search(r"[A-Za-z]{2}", e.value):
            return False
        key = key or "body"
        fields, rejected = values.parse_font(e.value, key)
        if rejected:
            self.warn(
                "font_rejected",
                "warning",
                f'Part of the font value for "{label}" was dropped (names may only use '
                "letters, digits, spaces and hyphens).",
                e.line,
            )
        if fields is None:
            return True
        self._put(
            self.fonts,
            key,
            token(
                fields["value"], "stated", e.line, stack=fields["stack"], generic=fields["generic"]
            ),
        )
        return True

    def _weight_scale(self, e: Entry, toks: list[str], label: str) -> bool:
        t = set(toks)
        if "weights" in t or (
            "weight" in t and not t & {"bold", "regular", "medium", "normal", "semibold", "semi"}
        ):
            nums = [int(x) for x in re.findall(r"(?<![\d.])([1-9]00)(?![\w]|\.\d)", e.value)]
            names = {400: "regular", 500: "medium", 600: "semibold", 700: "bold"}
            hit = False
            for n in nums[:10]:
                if n in names:
                    self._put(self.weight_scale, names[n], token(n, "stated", e.line))
                    hit = True
            return hit
        name = None
        if "semi" in t and "bold" in t or "semibold" in t:
            name = "semibold"
        elif "bold" in t:
            name = "bold"
        elif t & {"regular", "normal"}:
            name = "regular"
        elif "medium" in t:
            name = "medium"
        if name is None:
            return False
        if not (t & {"weight", "font"} or re.fullmatch(r"\s*[1-9]00\s*", e.value)):
            return False
        w = values.parse_weight(e.value)
        if w is None:
            return False
        self._put(self.weight_scale, name, token(w, "stated", e.line))
        return True

    # -- spacing, radii, borders, breakpoints, content width ----------------------------------
    def _dimension_groups(self, e: Entry, toks: list[str], label: str) -> bool:
        ds = values.dims(e.value)
        word = re.sub(r"[^a-z%0-9 ]", "", e.value.lower()).strip()
        t = set(toks)
        ctx = e.ctx
        if not ds and word not in values.ROUND_WORDS:
            return False
        sizes_word = {"size", "sizes", "scale", "step", "unit", "token", "default", "base"}

        def rest(words: set[str]) -> str:
            return values.slug("-".join(x for x in toks if x not in words | sizes_word))

        if t & RADIUS_WORDS or re.search(r"radius|radii|corner", ctx):
            key = rest(RADIUS_WORDS | {"border"}) or "default"
            return self._radius_value(e, self.radii, key, label)
        if not ds:
            return False
        if t & {"border", "stroke", "outline"}:
            dm = values.first_dim(e.value, "border_width")
            if not dm:
                self._range_warn(label, e.value, "border_width", e.line)
                return True
            key = rest({"border", "stroke", "outline", "width", "widths"}) or "default"
            self._put(self.border_widths, key, token(dm.px, "stated", e.line, dm.note))
            return True
        if re.search(r"border width|stroke", ctx) and ds:
            dm = values.first_dim(e.value, "border_width")
            if dm:
                self._put(
                    self.border_widths,
                    rest({"width", "border"}) or "default",
                    token(dm.px, "stated", e.line, dm.note),
                )
                return True
        if t & {"breakpoint", "breakpoints", "screen", "screens", "viewport"} or re.search(
            r"breakpoint", ctx
        ):
            dm = values.first_dim(e.value, "breakpoint")
            if re.search(r"\d\s*(?:px)?\s*[–—-]\s*\d", e.value):
                first = values.dims(e.value)[0]  # '0-639px': the lower bound starts the range
                dm = first if values.in_range(first.px, "breakpoint") else None
                if dm is None:
                    self.unmapped += 1
                    return True
            if not dm:
                self._range_warn(label, e.value, "breakpoint", e.line)
                return True
            key = (
                rest({"breakpoint", "breakpoints", "screen", "screens", "viewport", "min", "width"})
                or "default"
            )
            self._put(self.breakpoints, key, token(dm.px, "stated", e.line, dm.note))
            return True
        if (t & {"container", "content", "page", "layout", "max"}) and (
            t & {"width", "container", "maxwidth"} or "container" in t
        ):
            dm = values.first_dim(e.value, "content_width")
            if not dm:
                self._range_warn(label, e.value, "content_width", e.line)
                return True
            if self.content_width is None:
                self.content_width = token(dm.px, "stated", e.line, dm.note)
            return True
        space_words = {"space", "spacing", "gap", "spacer", "margin", "padding"}
        if t & space_words or re.search(r"\bspac(e|ing)\b|\bgap\b", ctx):
            if t & {"letter", "line"}:
                return False
            return self._spacing(e, toks, rest(space_words), label)
        return False

    def _spacing(self, e: Entry, toks: list[str], key: str, label: str) -> bool:
        ds = [dm for dm in values.dims(e.value) if values.in_range(dm.px, "spacing")]
        if not ds:
            self._range_warn(label, e.value, "spacing", e.line)
            return True
        if len(ds) >= 3 and not key and "," in e.value:
            for i, dm in enumerate(ds[:12], start=1):
                self._put(self.spacing, f"step-{i}", token(dm.px, "stated", e.line, dm.note))
            return True
        self._put(self.spacing, key or "default", token(ds[0].px, "stated", e.line, ds[0].note))
        return True

    # -- finalise ----------------------------------------------------------------------------
    def finish(self) -> dict:
        colours: dict[str, dict] = {"light": {}, "dark": {}}
        for (mode, role), cands in self.cands.items():
            cands.sort(key=lambda c: (c[0], c[1]))
            win = cands[0]
            note = "An alternative shade was used for this role." if win[0] else None
            colours[mode][role] = token(win[2], "stated", win[3], note)
            for lost in cands[1:]:
                if lost[2] == win[2]:
                    continue  # the same colour written twice
                name = lost[5] or role
                self._extra(
                    name, lost[2], mode, lost[3], f"Alternative for {role.replace('_', ' ')}."
                )
        sizes = {k: self.sizes[k] for k in self.sizes}

        def size_px(k: str) -> float:
            return float(sizes[k]["value"] if k in sizes else d.SIZES[k])

        line_heights, letter_spacing = {}, {}
        for k, (n, kind, line) in self.pending_lh.items():
            ratio = values.tidy(n / size_px(k)) if kind == "px" else values.tidy(n)
            if values.in_range(ratio, "line_height"):
                note = "Converted from a length using the type size." if kind == "px" else None
                line_heights[k] = token(ratio, "stated", line, note)
            else:
                self.warn(
                    "value_out_of_range",
                    "warning",
                    "A line height was outside 0.8 to 3 and was dropped.",
                    line,
                )
        for k, (n, kind, line) in self.pending_ls.items():
            em = values.tidy(n / size_px(k)) if kind == "px" else values.tidy(n)
            if values.in_range(em, "letter_spacing"):
                note = "Converted from a length using the type size." if kind == "px" else None
                letter_spacing[k] = token(em, "stated", line, note)
            else:
                self.warn(
                    "value_out_of_range",
                    "warning",
                    "A letter spacing was outside -0.2 to 1 em and was dropped.",
                    line,
                )
        return {
            "colors_light": colours["light"],
            "colors_dark": colours["dark"],
            "extra_colors": self.extras,
            "fonts": self.fonts,
            "typography": {
                "sizes": sizes,
                "weights": self.weights,
                "weight_scale": self.weight_scale,
                "line_heights": line_heights,
                "letter_spacing": letter_spacing,
            },
            "spacing": self.spacing,
            "radii": self.radii,
            "border_widths": self.border_widths,
            "shadows": self.shadows,
            "breakpoints": self.breakpoints,
            "content_width": self.content_width,
            "components": self.components,
        }


def parse(markdown: str) -> tuple[dict, list[dict], dict]:
    """-> (found tokens, parser warnings, stats)."""
    read = read_entries(markdown)
    col = Collector()
    for e in read.entries:
        col.classify(e)
    if read.truncated:
        col.warn("input_truncated", "warning", f"Only the first {MAX_LINES} lines were read.", None)
    found = col.finish()
    stats = {"lines": read.line_count, "entries": len(read.entries), "unmapped": col.unmapped}
    return found, col.warnings, stats
