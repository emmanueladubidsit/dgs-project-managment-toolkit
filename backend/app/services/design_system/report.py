"""Coverage, warnings and contrast table for a parsed theme (ADR 0017)."""

from app.services.design_system import defaults as d
from app.services.design_system.contrast import AA, contrast_row
from app.services.design_system.theme import leaf_groups

CONTRAST_PAIRS = (
    ("text", "background"),
    ("text", "surface"),
    ("primary", "background"),
    ("muted_text", "background"),
)
ERROR_PAIRS = {("text", "background"), ("text", "surface"), ("primary", "background")}
IMPORTANT_ROLES = {"primary", "background", "text"}


def coverage(theme: dict) -> dict:
    groups, stated, default = {}, 0, 0
    for name, toks in leaf_groups(theme).items():
        s = sum(1 for t in toks if t["source"] == "stated")
        groups[name] = {"stated": s, "default": len(toks) - s, "total": len(toks)}
        stated += s
        default += len(toks) - s
    total = stated + default
    return {
        "stated": stated,
        "default": default,
        "total": total,
        "percent_stated": round(100 * stated / total) if total else 0,
        "groups": groups,
    }


def contrast_table(theme: dict) -> tuple[list[dict], list[dict]]:
    rows, warnings = [], []
    sets = [("light", theme["colors"]["light"])]
    if theme["colors"]["dark"]:
        sets.append(("dark", theme["colors"]["dark"]))
    for mode, colours in sets:
        for fg, bg in CONTRAST_PAIRS:
            ftok, btok = colours[fg], colours[bg]
            row = contrast_row(fg, ftok["value"], bg, btok["value"], mode)
            rows.append(row)
            if row["passes_aa"]:
                continue
            defaults_used = ftok["source"] == "default" or btok["source"] == "default"
            msg = (
                f"{fg.replace('_', ' ')} on {bg.replace('_', ' ')} ({mode}) has a contrast of "
                f"{row['ratio']}:1, below WCAG AA ({AA}:1)."
            )
            if defaults_used:
                msg += " One or both colours are defaults."
            warnings.append(
                {
                    "code": "contrast_below_aa",
                    "severity": "warning" if (fg, bg) in ERROR_PAIRS else "info",
                    "message": msg,
                    "line": ftok["line"] or btok["line"],
                }
            )
    return rows, warnings


def build_report(theme: dict, parser_warnings: list[dict], stats: dict) -> dict:
    cov = coverage(theme)
    warnings = list(parser_warnings)
    if cov["stated"] == 0 and not theme["colors"]["extra"]:
        warnings.append(
            {
                "code": "nothing_read",
                "severity": "warning",
                "message": "No design tokens could be read from this text; every value is a "
                "default. Check that colours, fonts and sizes are written as name and value "
                "(for example 'Primary: #1a73e8').",
                "line": None,
            }
        )
    else:
        for role in d.ROLES:
            if theme["colors"]["light"][role]["source"] == "default":
                label = role.replace("_", " ")
                warnings.append(
                    {
                        "code": "role_missing",
                        "severity": "warning" if role in IMPORTANT_ROLES else "info",
                        "message": f"No {label} colour was stated; a neutral default is used.",
                        "line": None,
                    }
                )
    rows, cwarn = contrast_table(theme)
    warnings += cwarn
    for key, tok in theme["typography"]["fonts"].items():
        if tok["source"] == "stated" and tok["value"].lower() not in d.SYSTEM_FONTS:
            warnings.append(
                {
                    "code": "font_web_font",
                    "severity": "info",
                    "message": f'The {key} font "{tok["value"]}" is not a common system '
                    "font: web font — add a link or expect a fallback.",
                    "line": tok["line"],
                }
            )
    if stats.get("unmapped"):
        warnings.append(
            {
                "code": "unmapped_values",
                "severity": "info",
                "message": f"{stats['unmapped']} line(s) looked like values but were not "
                "matched to a token and were ignored.",
                "line": None,
            }
        )
    return {"coverage": cov, "warnings": warnings, "contrast": rows, "stats": stats}
