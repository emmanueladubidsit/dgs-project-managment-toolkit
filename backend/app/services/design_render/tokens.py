"""Theme -> CSS custom properties (ADR 0017, slice 2b). Every value is re-checked against a strict
pattern before it is written (a stored theme is never trusted), and an unusable value falls back
to the built-in default, so the token block can only ever contain colours, numbers, a fixed set
of words and quoted font names."""

import copy
import re
from dataclasses import dataclass, field

from app.services.design_document import registry as R
from app.services.design_system import analyse
from app.services.design_system import defaults as d
from app.services.design_system.contrast import AA, ratio_for
from app.services.design_system.values import GENERICS

_HEX = re.compile(r"^#[0-9a-f]{6}(?:[0-9a-f]{2})?$")
_FONT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 \-]{0,39}$")
_NUM = r"-?\d{1,4}(?:\.\d{1,3})?"
_SHADOW = re.compile(
    rf"^(?:inset )?{_NUM}px {_NUM}px {_NUM}px {_NUM}px #[0-9a-f]{{6,8}}"
    rf"(?:, (?:inset )?{_NUM}px {_NUM}px {_NUM}px {_NUM}px #[0-9a-f]{{6,8}}){{0,3}}$"
)
_DEFAULT_THEME: dict | None = None


def default_theme() -> dict:
    """The theme built from no Markdown at all: every token is a neutral default."""
    global _DEFAULT_THEME
    if _DEFAULT_THEME is None:
        _DEFAULT_THEME = analyse("")[0]
    return copy.deepcopy(_DEFAULT_THEME)


def _tok(group, key, default=None):
    t = group.get(key) if isinstance(group, dict) else None
    return t.get("value") if isinstance(t, dict) else default


def _num(v, lo, hi, default):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        return default
    return int(v) if float(v).is_integer() else round(float(v), 3)


def _hex(v, default):
    return v if isinstance(v, str) and _HEX.match(v) else default


def _css(name: str) -> str:
    return name.replace("_", "-")


@dataclass
class Tokens:
    css: str = ""
    has_dark: bool = False
    narrow: int = 640
    striped: bool = False
    content_width: int = 1200
    web_font_families: list[str] = field(default_factory=list)
    weights: list[int] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _on_colour(role_hex: str, light: dict) -> str:
    """Text colour for a role fill: the theme's own background or text if either passes AA, else
    pure white or black (whichever reads better)."""
    options = [light["background"], light["text"], "#ffffff", "#000000"]
    best, best_ratio = options[0], 0.0
    for opt in options:
        ratio = ratio_for(opt, role_hex)
        if ratio >= AA:
            return opt
        if ratio > best_ratio:
            best, best_ratio = opt, ratio
    return best


def _palette(group, defaults_) -> dict:
    return {r: _hex(_tok(group or {}, r), defaults_[r]) for r in d.ROLES}


def _colour_vars(pal: dict) -> str:
    out = [f"--c-{_css(r)}:{pal[r]};" for r in d.ROLES]
    out += [f"--c-on-{_css(r)}:{_on_colour(pal[r], pal)};" for r in d.ROLES]
    return "".join(out)


def _scale(raw: dict, names, fallback: dict, label: str, warnings: list[str], lo, hi) -> dict:
    """Map the fixed names onto the theme's free-named scale: an exact name wins, otherwise the
    value at the same relative position (reported as a warning)."""
    clean = {}
    for k, t in (raw or {}).items():
        v = _num(t.get("value") if isinstance(t, dict) else None, lo, hi, None)
        if v is not None and isinstance(k, str):
            clean[k] = v
    if not clean:
        return {n: fallback[n] for n in names}
    ordered = sorted(clean.values())
    out, missing = {}, []
    for i, n in enumerate(names):
        if n in clean:
            out[n] = clean[n]
        else:
            pos = round(i * (len(ordered) - 1) / max(1, len(names) - 1))
            out[n] = ordered[pos]
            missing.append(n)
    if missing:
        warnings.append(
            f"The design system has no {label} named {', '.join(repr(m) for m in missing)}; "
            "values from the same position on its scale are used."
        )
    return out


def _font_stack(token, key) -> tuple[str, list[str]]:
    dflt = d.FONTS[key]
    names = token.get("stack") if isinstance(token, dict) else None
    names = [n for n in (names or []) if isinstance(n, str) and _FONT.match(n)][:5]
    generic = token.get("generic") if isinstance(token, dict) else None
    if not names:
        names, generic = list(dflt["stack"]), dflt["generic"]
    if generic not in GENERICS:
        generic = dflt["generic"]
    return ", ".join([*(f'"{n}"' for n in names), generic]), names


def build_tokens(theme: dict | None) -> Tokens:
    theme = theme if isinstance(theme, dict) else default_theme()
    tk = Tokens()
    colors = theme.get("colors") if isinstance(theme.get("colors"), dict) else {}
    light = _palette(colors.get("light"), d.COLOURS_LIGHT)
    dark_raw = colors.get("dark")
    tk.has_dark = isinstance(dark_raw, dict) and bool(dark_raw)
    typ = theme.get("typography") if isinstance(theme.get("typography"), dict) else {}

    fam: list[str] = []
    vars_: list[str] = []
    fonts = typ.get("fonts") if isinstance(typ.get("fonts"), dict) else {}
    for key in ("heading", "body", "mono"):
        stack, names = _font_stack(fonts.get(key), key)
        vars_.append(f"--font-{key}:{stack};")
        fam += [n for n in names if n.lower() not in d.SYSTEM_FONTS and n not in fam]
    tk.web_font_families = fam[:6]
    weights: set[int] = {400, 700}
    for style in d.STYLE_KEYS:
        size = _num(_tok(typ.get("sizes"), style), 6, 200, d.SIZES[style])
        weight = int(_num(_tok(typ.get("weights"), style), 100, 900, d.WEIGHTS[style]))
        lh = _num(_tok(typ.get("line_heights"), style), 0.8, 3, d.LINE_HEIGHTS[style])
        ls = _num(_tok(typ.get("letter_spacing"), style), -0.2, 1, 0)
        weights.add(weight)
        vars_.append(
            f"--fs-{style}:{size}px;--fw-{style}:{weight};--lh-{style}:{lh};--ls-{style}:{ls}em;"
        )
    for name in ("regular", "medium", "semibold", "bold"):
        w = int(_num(_tok(typ.get("weight_scale"), name), 100, 900, d.WEIGHT_SCALE[name]))
        weights.add(w)
        vars_.append(f"--fw-{name}:{w};")
    tk.weights = sorted(weights)

    warn = tk.warnings
    space = _scale(theme.get("spacing"), R.SPACE[1:], d.SPACING, "spacing step", warn, 0, 256)
    vars_ += ["--space-none:0px;"] + [f"--space-{n}:{v}px;" for n, v in space.items()]
    radii_raw = {k: v for k, v in (theme.get("radii") or {}).items() if k != "full"}
    radii = _scale(radii_raw, R.RADIUS[1:4], d.RADII, "radius", warn, 0, 9999)
    full = _num(_tok(theme.get("radii"), "full"), 0, 9999, 9999)
    vars_ += ["--radius-none:0px;"] + [f"--radius-{n}:{v}px;" for n, v in radii.items()]
    vars_.append(f"--radius-full:{full}px;")
    raw_sh = theme.get("shadows") if isinstance(theme.get("shadows"), dict) else {}
    shadows = {k: _tok(raw_sh, k) for k in raw_sh}
    shadows = {k: v for k, v in shadows.items() if isinstance(v, str) and _SHADOW.match(v)}
    if shadows:
        ordered = list(shadows.values())
        picked = {}
        for i, n in enumerate(R.SHADOW[1:]):
            picked[n] = shadows.get(n) or ordered[round(i * (len(ordered) - 1) / 2)]
    else:
        picked = dict(d.SHADOWS)
    vars_ += ["--shadow-none:none;"] + [f"--shadow-{n}:{v};" for n, v in picked.items()]
    bw = theme.get("border_widths") if isinstance(theme.get("border_widths"), dict) else {}
    for name in ("thin", "medium", "thick"):
        vars_.append(f"--bw-{name}:{_num(_tok(bw, name), 0, 32, d.BORDER_WIDTHS[name])}px;")

    bps = [
        _num(_tok(theme.get("breakpoints"), k), 200, 4000, None)
        for k in (theme.get("breakpoints") or {})
    ]
    bps = sorted(b for b in bps if b is not None)
    narrow = _num(_tok(theme.get("breakpoints"), "sm"), 200, 4000, bps[0] if bps else 640)
    tk.narrow = int(min(max(narrow, 360), 900))
    tk.content_width = int(_num(_tok({"v": theme.get("content_width")}, "v"), 240, 4000, 1200))
    vars_.append(f"--content-width:{tk.content_width}px;")

    comps = theme.get("components") if isinstance(theme.get("components"), dict) else {}
    btn, inp = comps.get("button") or {}, comps.get("input") or {}
    mod, tbl = comps.get("modal") or {}, comps.get("table") or {}
    vars_ += [
        f"--btn-h:{_num(_tok(btn, 'height'), 16, 120, 40)}px;",
        f"--btn-px:{_num(_tok(btn, 'padding_x'), 0, 128, 16)}px;",
        f"--btn-py:{_num(_tok(btn, 'padding_y'), 0, 128, 8)}px;",
        f"--btn-radius:{_num(_tok(btn, 'radius'), 0, 9999, 6)}px;",
        f"--input-h:{_num(_tok(inp, 'height'), 16, 120, 40)}px;",
        f"--input-bw:{_num(_tok(inp, 'border_width'), 0, 32, 1)}px;",
        f"--input-radius:{_num(_tok(inp, 'radius'), 0, 9999, 6)}px;",
        f"--modal-w:{_num(_tok(mod, 'width'), 200, 2000, 560)}px;",
        f"--modal-radius:{_num(_tok(mod, 'radius'), 0, 9999, 12)}px;",
    ]
    border_tok = inp.get("border_color") if isinstance(inp, dict) else None
    stated_border = (
        isinstance(border_tok, dict)
        and border_tok.get("source") == "stated"
        and _HEX.match(str(border_tok.get("value")))
    )
    vars_.append(
        f"--input-border:{border_tok['value']};"
        if stated_border
        else "--input-border:var(--c-border);"
    )
    tk.striped = _tok(tbl, "striped") is True

    shared = "".join(vars_)
    css = [f":root{{color-scheme:light;{_colour_vars(light)}{shared}}}"]
    if tk.has_dark:
        dark = _palette(dark_raw, d.COLOURS_DARK)
        block = f"color-scheme:dark;{_colour_vars(dark)}"
        css.append(f':root[data-theme="dark"]{{{block}}}')
        css.append(
            "@media (prefers-color-scheme:dark){"
            f':root:not([data-theme="light"]):not([data-theme="dark"]){{{block}}}}}'
        )
    else:
        warn.append(
            "The design system states no dark colour set, so the file has a light theme only."
        )
    tk.css = "\n".join(css)
    return tk
