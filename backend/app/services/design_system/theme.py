"""Theme assembly (ADR 0017). Every token is ``{value, source, line, note?}`` where ``source``
is ``"stated"`` (read from the Markdown, with its 1-based ``line``) or ``"default"``
(``line`` is null)."""

import copy

from app.services.design_system import defaults as d

THEME_VERSION = 1


def token(value, source: str, line: int | None, note: str | None = None, **extra) -> dict:
    t: dict = {"value": value, "source": source, "line": line}
    if note:
        t["note"] = note
    t.update(extra)
    return t


def default_token(value, note: str | None = None, **extra) -> dict:
    return token(value, "default", None, note, **extra)


def frozen_copy(theme: dict) -> dict:
    """A deep copy a later documents table can store, so deleting a design system never
    changes the documents that used it (ADR 0017 section 1)."""
    return copy.deepcopy(theme)


def _fill(stated: dict, defaults: dict, note: str | None = None) -> dict:
    out = {}
    for k, v in defaults.items():
        out[k] = stated[k] if k in stated else default_token(v, note)
    return out


def _group(stated: dict, defaults: dict) -> dict:
    """A free-named scale: stated entries replace the defaults wholesale."""
    if stated:
        return dict(stated)
    return {k: default_token(v) for k, v in defaults.items()}


def build_theme(found: dict) -> dict:
    """``found`` is the parser's collection of stated tokens; this adds defaults."""
    light_stated = found["colors_light"]
    dark_stated = found["colors_dark"]
    light = _fill(light_stated, d.COLOURS_LIGHT)
    dark = None
    if dark_stated:
        dark = _fill(dark_stated, d.COLOURS_DARK, "Not stated for the dark set; neutral default.")
    fonts = {}
    for key, dflt in d.FONTS.items():
        t = found["fonts"].get(key)
        fonts[key] = t if t else default_token(dflt["value"], **{
            "stack": list(dflt["stack"]), "generic": dflt["generic"]})  # fmt: skip

    typ = found["typography"]
    comp = found["components"]
    components: dict = {}
    for name, props in d.COMPONENTS.items():
        components[name] = _fill(comp.get(name, {}), props)
    border_default = light["border"]
    components["input"]["border_color"] = comp.get("input", {}).get("border_color") or (
        default_token(border_default["value"], "Follows the border colour.")
    )
    ordered_input = {k: components["input"][k] for k in sorted(components["input"])}
    components["input"] = ordered_input

    cw = found["content_width"]
    return {
        "version": THEME_VERSION,
        "colors": {"light": light, "dark": dark, "extra": found["extra_colors"]},
        "typography": {
            "fonts": fonts,
            "sizes": _fill(typ["sizes"], d.SIZES),
            "weights": _fill(typ["weights"], d.WEIGHTS),
            "weight_scale": _fill(typ["weight_scale"], d.WEIGHT_SCALE),
            "line_heights": _fill(typ["line_heights"], d.LINE_HEIGHTS),
            "letter_spacing": _fill(typ["letter_spacing"], d.LETTER_SPACING),
        },
        "spacing": _group(found["spacing"], d.SPACING),
        "radii": _group(found["radii"], d.RADII),
        "border_widths": _group(found["border_widths"], d.BORDER_WIDTHS),
        "shadows": _group(found["shadows"], d.SHADOWS),
        "breakpoints": _group(found["breakpoints"], d.BREAKPOINTS),
        "content_width": cw if cw else default_token(d.CONTENT_WIDTH),
        "components": components,
    }


def leaf_groups(theme: dict) -> dict[str, list[dict]]:
    """Tokens by coverage group (extra colours are always stated and are not counted)."""
    t = theme["typography"]
    comps = [tok for props in theme["components"].values() for tok in props.values()]
    groups = {
        "colors": list(theme["colors"]["light"].values()),
        "colors_dark": list((theme["colors"]["dark"] or {}).values()),
        "fonts": list(t["fonts"].values()),
        "sizes": list(t["sizes"].values()),
        "weights": list(t["weights"].values()) + list(t["weight_scale"].values()),
        "line_heights": list(t["line_heights"].values()),
        "letter_spacing": list(t["letter_spacing"].values()),
        "spacing": list(theme["spacing"].values()),
        "radii": list(theme["radii"].values()),
        "border_widths": list(theme["border_widths"].values()),
        "shadows": list(theme["shadows"].values()),
        "breakpoints": list(theme["breakpoints"].values()),
        "content_width": [theme["content_width"]],
        "components": comps,
    }
    return {k: v for k, v in groups.items() if v}
