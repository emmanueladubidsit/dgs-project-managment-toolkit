"""Design systems, slice 2a (ADR 0017): colour and contrast maths, the rule-based theme parser
on realistic LLM-style Markdown, hostile input, the API, and migration 0011."""

import json
import random
import re
import time

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db import SessionLocal, engine
from app.models import DesignSystem
from app.services.design_system import MAX_MARKDOWN_BYTES, analyse, frozen_copy
from app.services.design_system import defaults as d
from app.services.design_system.colour import named_colour, scan_colours
from app.services.design_system.contrast import contrast_ratio, ratio_for
from app.services.design_system.parser import detect_role, tokens_of
from tests import design_system_samples as S

URL = "/api/design-systems"


def stated(group: dict) -> dict:
    return {k: v["value"] for k, v in group.items() if v["source"] == "stated"}


def light(theme: dict) -> dict:
    return stated(theme["colors"]["light"])


# ---------------------------------------------------------------- colour reading
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("#fff", "#ffffff"),
        ("#ABC", "#aabbcc"),
        ("#1A73E8", "#1a73e8"),
        ("#1a73e880", "#1a73e880"),
        ("#1a73e8ff", "#1a73e8"),
        ("#f008", "#ff000088"),
        ("rgb(26, 115, 232)", "#1a73e8"),
        ("rgb(26 115 232 / 50%)", "#1a73e880"),
        ("rgba(0,0,0,0.6)", "#00000099"),
        ("rgb(100%, 0%, 0%)", "#ff0000"),
        ("hsl(0, 100%, 50%)", "#ff0000"),
        ("hsl(120deg 100% 25%)", "#008000"),
        ("hsla(240, 100%, 50%, 0.5)", "#0000ff80"),
    ],
)
def test_colours_are_normalised(raw, expected):
    hits = scan_colours(f"value {raw} end")
    assert [h.value for h in hits] == [expected]


@pytest.mark.parametrize(
    "raw",
    ["#12345", "#12", "#gggggg", "rgb(300, 0, 0)", "rgb(1,2)", "hsl(10, 50, 50)", "#123456789"],
)
def test_invalid_colours_never_produce_a_value(raw):
    assert all(h.value is None for h in scan_colours(raw))


def test_named_colours_only_when_the_whole_value_is_the_name():
    assert named_colour("Navy") == "#000080"
    assert named_colour("`red`") == "#ff0000"
    assert named_colour("red; } body{display:none}") is None
    assert named_colour("use red for errors") is None


# ---------------------------------------------------------------- contrast
def test_contrast_matches_known_wcag_values():
    assert contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0)
    assert contrast_ratio((255, 255, 255), (255, 255, 255)) == pytest.approx(1.0)
    assert ratio_for("#767676", "#ffffff") == pytest.approx(4.54, abs=0.01)  # smallest grey on AA
    assert ratio_for("#777777", "#ffffff") == pytest.approx(4.48, abs=0.01)
    assert ratio_for("#0000ff", "#ffffff") == pytest.approx(8.59, abs=0.01)
    assert ratio_for("#ffffff", "#0000ff") == pytest.approx(8.59, abs=0.01)


def test_translucent_colours_are_flattened_before_comparing():
    assert ratio_for("#00000080", "#ffffff") == pytest.approx(
        ratio_for("#7f7f7f", "#ffffff"), abs=0.02
    )


def test_contrast_table_flags_aa_and_aaa():
    md = "- Text: #777777\n- Background: #FFFFFF\n- Surface: #FFFFFF\n- Primary: #000000\n"
    _, report = analyse(md)
    rows = {(r["foreground"], r["background"], r["mode"]): r for r in report["contrast"]}
    tb = rows[("text", "background", "light")]
    assert tb["ratio"] == 4.48 and tb["passes_aa"] is False and tb["passes_aaa"] is False
    pb = rows[("primary", "background", "light")]
    assert pb["ratio"] == 21.0 and pb["passes_aa"] and pb["passes_aaa"]
    codes = [w["code"] for w in report["warnings"]]
    assert codes.count("contrast_below_aa") >= 2  # text on background and on surface
    w = next(
        w
        for w in report["warnings"]
        if w["code"] == "contrast_below_aa" and w["message"].startswith("text on background")
    )
    assert w["severity"] == "warning" and w["line"] == 1


# ---------------------------------------------------------------- role names
@pytest.mark.parametrize(
    ("name", "role"),
    [
        ("Primary", "primary"), ("Brand", "primary"), ("primaryColor", "primary"),
        ("Secondary", "secondary"), ("Accent", "accent"), ("highlight", "accent"),
        ("bg", "background"), ("Page background", "background"), ("canvas", "background"),
        ("Surface", "surface"), ("card", "surface"), ("panel", "surface"),
        ("foreground", "text"), ("fg", "text"), ("Body text", "text"), ("text-primary", "text"),
        ("on-surface", "text"), ("Muted text", "muted_text"), ("text-secondary", "muted_text"),
        ("fg-muted", "muted_text"), ("muted", "muted_text"),
        ("Border", "border"), ("outline", "border"), ("divider", "border"),
        ("Success", "success"), ("positive", "success"),
        ("Warning", "warning"), ("caution", "warning"),
        ("Danger", "danger"), ("error", "danger"), ("Destructive", "danger"),
        ("Info", "info"), ("notice", "info"),
    ],
)  # fmt: skip
def test_role_synonyms(name, role):
    assert detect_role(tokens_of(name))[0] == role


@pytest.mark.parametrize("name", ["Text on primary", "Button background", "Link", "Neutral 900"])
def test_names_that_are_not_roles(name):
    assert detect_role(tokens_of(name))[0] is None


# ---------------------------------------------------------------- table sample
def test_table_sample_roles_lines_and_sources():
    theme, report = analyse(S.TABLE)
    colours = theme["colors"]["light"]
    assert light(theme) == {
        "primary": "#1a73e8", "secondary": "#5f6368", "accent": "#fbbc04",
        "background": "#ffffff", "surface": "#f8f9fa", "text": "#202124",
        "muted_text": "#80868b", "border": "#dadce0", "success": "#188038",
        "warning": "#cc7a00", "danger": "#d93025", "info": "#1967d2",
    }  # fmt: skip
    assert colours["primary"]["line"] == 7 and colours["info"]["line"] == 18
    assert all(t["source"] == "stated" for t in colours.values())
    assert theme["colors"]["dark"] is None
    extra = theme["colors"]["extra"]
    assert [(x["name"], x["value"]) for x in extra] == [("Teal 500", "#00897b")]
    assert any(w["code"] == "colour_no_role" and w["line"] == 19 for w in report["warnings"])


def test_table_sample_typography_units_and_defaults():
    theme, _ = analyse(S.TABLE)
    t = theme["typography"]
    assert stated(t["fonts"]) == {
        "heading": "Montserrat",
        "body": "Inter",
        "mono": "JetBrains Mono",
    }
    assert (
        t["fonts"]["body"]["stack"] == ["Inter"] and t["fonts"]["body"]["generic"] == "sans-serif"
    )
    assert t["fonts"]["mono"]["generic"] == "monospace"
    assert t["sizes"]["h1"]["value"] == 40 and "2.5rem" in t["sizes"]["h1"]["note"]
    assert t["sizes"]["h1"]["line"] == 29 and t["sizes"]["h2"]["value"] == 32
    assert stated(t["sizes"]) == {"h1": 40, "h2": 32, "body": 16, "caption": 12}
    assert stated(t["weights"]) == {"h1": 700, "h2": 700, "body": 400, "caption": 400}
    assert stated(t["line_heights"]) == {"h1": 1.2, "h2": 1.25, "body": 1.5, "caption": 1.4}
    # silent -> neutral default, never presented as stated
    assert t["sizes"]["h3"] == {"value": 24, "source": "default", "line": None}
    assert t["letter_spacing"]["h1"]["source"] == "default"


def test_table_sample_space_shape_and_components():
    theme, _ = analyse(S.TABLE)
    assert stated(theme["spacing"]) == {"xs": 4, "sm": 8, "md": 16}
    assert set(theme["spacing"]) == {"xs", "sm", "md"}  # stated scale replaces the default one
    assert stated(theme["radii"]) == {"sm": 4, "full": 9999}
    assert theme["content_width"] == {"value": 1100, "source": "stated", "line": 50}
    comps = theme["components"]
    assert stated(comps["button"]) == {"height": 44, "padding_x": 20, "padding_y": 10, "radius": 8}
    assert comps["table"]["striped"]["value"] is True and comps["table"]["striped"]["line"] == 48
    assert comps["modal"]["width"]["value"] == 600
    assert comps["modal"]["radius"]["source"] == "default"
    assert comps["input"]["border_color"] == {
        "value": "#dadce0", "source": "default", "line": None, "note": "Follows the border colour.",
    }  # fmt: skip
    # silent groups fall back to defaults
    assert theme["breakpoints"]["md"] == {"value": 768, "source": "default", "line": None}
    assert theme["shadows"]["md"]["source"] == "default"


def test_table_sample_report_coverage_and_fonts():
    theme, report = analyse(S.TABLE)
    cov = report["coverage"]
    assert cov["stated"] + cov["default"] == cov["total"]
    assert cov["groups"]["colors"] == {"stated": 12, "default": 0, "total": 12}
    assert cov["groups"]["sizes"] == {"stated": 4, "default": 6, "total": 10}
    assert cov["groups"]["breakpoints"]["stated"] == 0
    assert "colors_dark" not in cov["groups"]
    total_stated = sum(g["stated"] for g in cov["groups"].values())
    assert total_stated == cov["stated"]
    web = [w for w in report["warnings"] if w["code"] == "font_web_font"]
    assert {w["line"] for w in web} == {23, 24, 25}
    assert "web font" in web[0]["message"]
    muted = next(
        r for r in report["contrast"] if r["foreground"] == "muted_text" and r["mode"] == "light"
    )
    assert muted["ratio"] == pytest.approx(3.68, abs=0.01) and not muted["passes_aa"]
    assert len(report["contrast"]) == 4


# ---------------------------------------------------------------- CSS variables
def test_css_variable_sample_and_dark_selector():
    theme, report = analyse(S.CSS)
    assert light(theme)["primary"] == "#0f62fe"
    assert light(theme)["background"] == "#ffffff"  # #FFF expanded
    assert light(theme)["muted_text"] == "#525252"  # --color-text-secondary
    assert light(theme)["danger"] == "#da1e28" and light(theme)["info"] == "#0043ce"
    assert theme["colors"]["light"]["primary"]["line"] == 7
    assert stated(theme["colors"]["dark"]) == {
        "background": "#161616", "text": "#f4f4f4", "primary": "#78a9ff",
    }  # fmt: skip
    dk = theme["colors"]["dark"]
    assert dk["secondary"]["source"] == "default" and "dark" in dk["secondary"]["note"]
    assert dk["primary"]["line"] == 31
    fonts = theme["typography"]["fonts"]
    assert fonts["heading"]["stack"] == ["IBM Plex Sans", "Helvetica", "Arial"]
    assert fonts["mono"]["value"] == "IBM Plex Mono" and fonts["mono"]["generic"] == "monospace"
    assert stated(theme["radii"]) == {"md": 6}
    assert stated(theme["spacing"]) == {"4": 16}
    assert stated(theme["shadows"]) == {"sm": "0px 1px 2px 0px #0000001f"}
    assert stated(theme["breakpoints"]) == {"md": 768}
    assert theme["content_width"]["value"] == 1280
    modes = {r["mode"] for r in report["contrast"]}
    assert modes == {"light", "dark"} and len(report["contrast"]) == 8
    assert "colors_dark" in report["coverage"]["groups"]


def test_prefers_color_scheme_media_query_sets_the_dark_set():
    md = (
        "```css\n:root { --bg: #ffffff; --fg: #111111; }\n"
        "@media (prefers-color-scheme: dark) {\n  :root {\n    --bg: #000000;\n"
        "    --fg: #eeeeee;\n  }\n}\n```\n"
    )
    theme, _ = analyse(md)
    assert light(theme) == {"background": "#ffffff", "text": "#111111"}
    assert stated(theme["colors"]["dark"]) == {"background": "#000000", "text": "#eeeeee"}


# ---------------------------------------------------------------- JSON and YAML token blocks
def test_json_token_block():
    theme, _ = analyse(S.JSON)
    assert light(theme) == {
        "primary": "#6200ee", "secondary": "#03dac6", "background": "#fafafa",
        "surface": "#ffffff", "text": "#000000", "muted_text": "#00000099", "danger": "#b00020",
    }  # fmt: skip
    assert stated(theme["typography"]["fonts"]) == {"body": "Roboto"}
    assert stated(theme["spacing"]) == {"sm": 8, "md": 16}


def test_yaml_like_block_with_dark_section():
    md = (
        "```yaml\ncolors:\n  primary: \"#112233\"\n  text: '#222222'\n"
        '  dark:\n    primary: "#445566"\ntypography:\n  heading: Lora\n  mono: Fira Code\n```\n'
    )
    theme, _ = analyse(md)
    assert light(theme) == {"primary": "#112233", "text": "#222222"}
    assert stated(theme["colors"]["dark"]) == {"primary": "#445566"}
    fonts = theme["typography"]["fonts"]
    assert fonts["heading"]["value"] == "Lora" and fonts["heading"]["generic"] == "serif"
    assert fonts["mono"]["value"] == "Fira Code" and fonts["mono"]["generic"] == "monospace"


# ---------------------------------------------------------------- prose with bullets and dark mode
def test_prose_bullets_with_dark_heading():
    theme, report = analyse(S.PROSE)
    assert light(theme) == {
        "primary": "#7c3aed", "accent": "#f59e0b", "background": "#fafafa", "surface": "#ffffff",
        "text": "#111827", "muted_text": "#6b7280", "border": "#e5e7eb", "danger": "#dc2626",
    }  # fmt: skip
    assert stated(theme["colors"]["dark"]) == {
        "background": "#0b1020", "text": "#e5e7eb", "primary": "#a78bfa",
    }  # fmt: skip
    assert theme["border_widths"]["default"]["value"] == 1  # from 'Border: 1px solid #E5E7EB'
    assert stated(theme["typography"]["fonts"]) == {"heading": "Poppins", "body": "Lato"}
    assert stated(theme["typography"]["line_heights"]) == {"body": 1.6}
    assert [x["name"] for x in theme["colors"]["extra"]] == ["Brand gradient start"]
    missing = {w["message"].split()[1] for w in report["warnings"] if w["code"] == "role_missing"}
    assert missing == {"secondary", "success", "warning", "info"}


def test_dark_table_columns():
    theme, report = analyse(S.DARK_TABLE)
    assert light(theme) == {
        "background": "#ffffff", "surface": "#f5f5f5", "text": "#111111", "primary": "#0055cc",
    }  # fmt: skip
    assert stated(theme["colors"]["dark"]) == {
        "background": "#111111", "surface": "#1c1c1c", "text": "#f5f5f5", "primary": "#6aa3ff",
    }  # fmt: skip
    assert theme["colors"]["dark"]["primary"]["line"] == 10
    assert theme["colors"]["dark"]["border"]["value"] == d.COLOURS_DARK["border"]
    assert report["coverage"]["groups"]["colors_dark"]["stated"] == 4


def test_a_dark_blue_is_a_colour_name_not_a_dark_mode():
    md = "## Colours\n- Primary: #112233\n- Dark blue: #001122\n"
    theme, _ = analyse(md)
    assert theme["colors"]["dark"] is None and light(theme) == {"primary": "#112233"}


def test_label_line_switches_to_dark_until_the_next_heading():
    md = "## Colours\n- Background: #ffffff\n**Dark theme**\n- Background: #000000\n## Other\n- Text: #333333\n"
    theme, _ = analyse(md)
    assert light(theme) == {"background": "#ffffff", "text": "#333333"}
    assert stated(theme["colors"]["dark"]) == {"background": "#000000"}


# ---------------------------------------------------------------- mixed layout
def test_numbered_headings_bold_labels_scales_and_semicolon_lines():
    theme, report = analyse(S.MIXED)
    assert theme["colors"]["light"]["primary"] == {
        "value": "#0066cc",
        "source": "stated",
        "line": 6,
    }
    assert light(theme)["secondary"] == "#475569" and light(theme)["accent"] == "#ff9900"
    # the Role column names the token; the 'Off white' and contrast columns are not read as values
    assert light(theme)["background"] == "#fafaf9" and light(theme)["muted_text"] == "#57534e"
    assert theme["colors"]["extra"] == []
    assert not any(w["code"] == "value_unreadable" for w in report["warnings"])
    fonts = stated(theme["typography"]["fonts"])
    assert fonts == {"heading": "Playfair Display", "body": "Source Sans 3", "mono": "Fira Code"}
    assert theme["typography"]["fonts"]["heading"]["stack"] == ["Playfair Display", "Georgia"]
    assert theme["typography"]["fonts"]["heading"]["generic"] == "serif"
    t = theme["typography"]
    assert stated(t["sizes"]) == {"display": 56, "h1": 40, "h2": 32, "body": 16, "small": 14}
    assert t["letter_spacing"]["display"]["value"] == -0.02
    assert stated(theme["spacing"])["step-4"] == 16 and stated(theme["spacing"])["default"] == 4
    assert stated(theme["shadows"]) == {
        "level-1": "0px 1px 3px 0px #0000001a",
        "level-2": "0px 4px 12px 0px #00000026",
    }
    assert stated(theme["breakpoints"]) == {"tablet": 640, "desktop": 1024}  # '0-639px' starts at 0
    assert stated(theme["components"]["button"]) == {
        "height": 40, "padding_x": 16, "padding_y": 0, "radius": 8,
    }  # fmt: skip
    assert stated(theme["components"]["modal"]) == {"width": 560}


# ---------------------------------------------------------------- sparse
def test_sparse_text_uses_defaults_and_never_calls_them_stated():
    theme, report = analyse(S.SPARSE)
    assert light(theme) == {"primary": "#e11d48"}
    assert theme["colors"]["light"]["primary"]["line"] == 5
    for role, tok in theme["colors"]["light"].items():
        if role != "primary":
            assert tok["source"] == "default" and tok["line"] is None
            assert tok["value"] == d.COLOURS_LIGHT[role]
    assert report["coverage"]["stated"] == 1
    roles = {w["message"].split()[1] for w in report["warnings"] if w["code"] == "role_missing"}
    assert "background" in roles and "text" in roles
    sev = {w["message"].split()[1]: w["severity"] for w in report["warnings"] if w["code"] == "role_missing"}  # fmt: skip
    assert sev["background"] == "warning" and sev["secondary"] == "info"


def test_text_with_nothing_readable_is_reported():
    theme, report = analyse("Just some words about being friendly.\n")
    assert report["coverage"]["stated"] == 0
    assert [w["code"] for w in report["warnings"]][0] == "nothing_read"
    assert theme["typography"]["fonts"]["body"]["source"] == "default"


# ---------------------------------------------------------------- units and ranges
def test_unit_normalisation_and_ranges():
    md = (
        "- H1 size: 2.5rem\n- H2 size: 24pt\n- H3 size: 20\n- Body size: 1em\n"
        "- Small size: 3px\n- Caption size: 4000px\n"
        "- Radius md: 0.5rem\n- Radius lg: 99999px\n"
    )
    theme, report = analyse(md)
    sizes = theme["typography"]["sizes"]
    assert sizes["h1"]["value"] == 40
    assert sizes["h2"]["value"] == 32 and "pt" in sizes["h2"]["note"]
    assert sizes["h3"]["value"] == 20 and "px assumed" in sizes["h3"]["note"]
    assert sizes["body"]["value"] == 16
    assert sizes["small"]["source"] == "default" and sizes["caption"]["source"] == "default"
    assert stated(theme["radii"]) == {"md": 8}
    assert sum(w["code"] == "value_out_of_range" for w in report["warnings"]) == 3


def test_line_height_in_pixels_is_converted_with_the_stated_size():
    md = "| Level | Size | Line height |\n| --- | --- | --- |\n| H1 | 40px | 48px |\n| Body | 16px | 1.5 |\n"
    theme, _ = analyse(md)
    lh = theme["typography"]["line_heights"]
    assert lh["h1"]["value"] == 1.2 and "length" in lh["h1"]["note"]
    assert lh["body"]["value"] == 1.5


def test_slash_form_and_inline_weight():
    theme, _ = analyse("## Type scale\n- H1: 32px/1.25, bold 700\n- Body: 16px / 24px\n")
    t = theme["typography"]
    assert t["sizes"]["h1"]["value"] == 32 and t["weights"]["h1"]["value"] == 700
    assert t["line_heights"]["h1"]["value"] == 1.25
    assert t["line_heights"]["body"]["value"] == 1.5


def test_weights_scale_and_letter_spacing():
    md = "- Font weights: 400, 500, 600, 700\n- Letter spacing: -0.02em\n- Heading letter spacing: 0.5px\n"
    theme, _ = analyse(md)
    t = theme["typography"]
    assert stated(t["weight_scale"]) == {
        "regular": 400,
        "medium": 500,
        "semibold": 600,
        "bold": 700,
    }
    assert t["letter_spacing"]["body"]["value"] == -0.02
    assert t["letter_spacing"]["h1"]["value"] == pytest.approx(
        0.014, abs=0.001
    )  # 0.5px / the default 36px h1


def test_alternative_shades_do_not_replace_the_base_colour():
    md = "## Colours\n- Primary 700: #112244\n- Primary 500: #2255aa\n- Primary: #3366cc\n- Primary light: #99bbff\n"
    theme, _ = analyse(md)
    assert light(theme)["primary"] == "#3366cc"
    extras = {x["name"]: x.get("note") for x in theme["colors"]["extra"]}
    assert len(extras) == 3 and all("Alternative for primary" in n for n in extras.values())
    only_shades, _ = analyse("- Primary 700: #112244\n- Primary 500: #2255aa\n")
    assert light(only_shades)["primary"] == "#2255aa"
    assert "alternative shade" in only_shades["colors"]["light"]["primary"]["note"]


def test_first_stated_value_wins_for_other_tokens():
    theme, _ = analyse("- Radius: 4px\n- Radius: 8px\n")
    assert stated(theme["radii"]) == {"default": 4}


def test_value_first_form_and_colour_in_parentheses():
    theme, _ = analyse("- #123456 — Primary\n- Secondary (#654321)\n- **Accent** `#abcdef`\n")
    assert light(theme) == {"primary": "#123456", "secondary": "#654321", "accent": "#abcdef"}


def test_heading_supplies_the_name_for_hex_label_lines():
    md = "### Primary\n- Hex: #0a0a0a\n- Usage: buttons\n### Surface\n- Value: #f0f0f0\n"
    theme, _ = analyse(md)
    assert light(theme) == {"primary": "#0a0a0a", "surface": "#f0f0f0"}


def test_component_rules_under_a_heading_and_input_border():
    md = (
        "## Inputs\n- Height: 36px\n- Border: 2px solid #94a3b8\n- Radius: 4px\n"
        "## Table\n- Striped rows: no\n"
    )
    theme, _ = analyse(md)
    inp = theme["components"]["input"]
    assert inp["height"]["value"] == 36 and inp["border_width"]["value"] == 2
    assert inp["border_color"] == {"value": "#94a3b8", "source": "stated", "line": 3}
    assert inp["radius"]["value"] == 4
    assert theme["components"]["table"]["striped"]["value"] is False
    # a colour under a component heading is not mistaken for a page role
    assert light(theme) == {}


def test_frozen_copy_is_independent():
    theme, _ = analyse(S.SPARSE)
    snap = frozen_copy(theme)
    theme["colors"]["light"]["primary"]["value"] = "#000000"
    assert snap["colors"]["light"]["primary"]["value"] == "#e11d48"


def test_analysis_is_deterministic():
    assert analyse(S.TABLE) == analyse(S.TABLE)


# ---------------------------------------------------------------- hostile input
SAFE_VALUE = re.compile(r"^[A-Za-z0-9 #,.\-]*$")
COLOUR = re.compile(r"^#[0-9a-f]{6}([0-9a-f]{2})?$")


def assert_theme_safe(theme: dict) -> None:
    """Nothing but allow-listed values may be in the theme (and so in generated CSS later)."""

    def walk(node, path=()):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, (*path, k))
        elif isinstance(node, list):
            for v in node:
                walk(v, path)
        elif isinstance(node, str) and path and path[-1] != "note":
            assert SAFE_VALUE.match(node), (path, node)
            if path[-1] == "value" and node.startswith("#") and "colors" in path:
                assert COLOUR.match(node), node
        elif isinstance(node, str):
            assert not re.search(r"[<>{}\"'\\]", node), node

    walk(theme)
    json.dumps(theme)


def assert_report_safe(report: dict) -> None:
    for w in report["warnings"]:
        assert not re.search(r"[<>{}\\]", w["message"]), w
        assert w["severity"] in {"info", "warning", "error"}


HOSTILE = [
    "- Primary: red; } body{display:none}\n- Background: #fff;}</style><script>alert(1)</script>\n",
    "- Primary: url(javascript:alert(1))\n- Accent: url(https://evil.example/x.png)\n",
    "</style><script>alert(document.cookie)</script>\n- Text: #000\n",
    "- Heading font: Inter; } body{display:none}\n- Body font: Arial</style><script>x</script>\n",
    '- Body font: "Inter", url(https://evil.example/f.woff), sans-serif\n',
    "- Mono: Courier New'}; body{color:red}\n",
    "```css\n:root { --color-primary: #fff; } body { background: url(x) }\n--x: expression(alert(1));\n```\n",
    "- Primary: #12345g\n- Secondary: rgb(0,0,0); evil\n- Accent: hsl(1,2,3)\n",
    "- Shadow: 0 0 0 red; } * { display:none }\n- Radius: 4px; background:url(x)\n",
    "- Primary: <img src=x onerror=alert(1)>\n- Surface: <b>#abcdef</b>\n",
    "- [Primary](javascript:alert(1)): #123456\n",
    '- Primary: "><script>alert(1)</script>\n',
    '| Name | Hex |\n| --- | --- |\n| Primary | #123456"; } * {x} |\n| </td><script> | #abc |\n',
    '```json\n{"colors": {"primary": "#fff", "__proto__": {"x": "#000"}, "constructor": "1"}}\n```\n',
]


@pytest.mark.parametrize("md", HOSTILE)
def test_hostile_input_never_reaches_the_theme(md):
    theme, report = analyse(md)
    assert_theme_safe(theme)
    assert_report_safe(report)


def test_css_injection_values_are_not_stored():
    theme, report = analyse("- Primary: red; } body{display:none}\n- Text: #111111;}</style>\n")
    assert theme["colors"]["light"]["primary"]["source"] == "default"
    assert theme["colors"]["light"]["text"]["value"] == "#111111"  # only the validated literal
    assert any(w["code"] == "value_unreadable" and w["line"] == 1 for w in report["warnings"])


def test_url_and_html_never_survive_in_fonts():
    theme, report = analyse(
        "- Heading font: Inter; } body{display:none}\n- Body font: Roboto, url(https://x.example/f), serif\n"
    )
    fonts = theme["typography"]["fonts"]
    assert fonts["heading"]["source"] == "default"  # refused whole
    assert fonts["body"]["source"] == "default"
    assert any(w["code"] == "font_rejected" for w in report["warnings"])
    assert_theme_safe(theme)


def test_font_names_are_limited_to_letters_digits_spaces_hyphens():
    theme, report = analyse(
        '- Heading font: "Bad!Name", Good Font-2, "Evil$Name"\n- Body font: "Ünï Sans"\n'
    )
    h = theme["typography"]["fonts"]["heading"]
    assert h["value"] == "Good Font-2" and h["stack"] == ["Good Font-2"]
    assert theme["typography"]["fonts"]["body"]["source"] == "default"
    assert sum(w["code"] == "font_rejected" for w in report["warnings"]) == 2
    assert_theme_safe(theme)


def test_huge_and_pathological_inputs_finish_quickly_and_safely():
    cases = {
        "many_lines": "- Primary: #123456\n" * 20000,
        "long_line": "- Primary: " + "#" * 150000 + "\n",
        "long_hex": "- Primary: #" + "a" * 100000 + "\n",
        "braces": "{" * 50000 + "}" * 50000 + "\n",
        "pairs": "```css\n" + ("{a:b" * 150 + "}\n") * 3000 + "```\n",
        "table": "| a | b |\n| - | - |\n" + "| x | #fff |\n" * 8000,
        "spaces": "-" + " " * 100000 + "x: y\n",
        "colons": ": " * 90000,
    }
    for name, md in cases.items():
        start = time.monotonic()
        theme, report = analyse(md[:MAX_MARKDOWN_BYTES])
        assert time.monotonic() - start < 8, name
        assert_theme_safe(theme)
        assert_report_safe(report)


def test_input_beyond_the_line_cap_is_reported():
    _, report = analyse("- Primary: #123456\n" * 7000)
    assert any(w["code"] == "input_truncated" for w in report["warnings"])


def test_binary_junk_and_control_characters():
    rnd = random.Random(7)
    junk = "".join(chr(rnd.randrange(1, 0x2FFF)) for _ in range(60000))
    theme, report = analyse(junk + "\n- Primary: #123456\n")
    assert_theme_safe(theme)
    assert_report_safe(report)
    theme, _ = analyse("- Primary:\x01\x02 #123456\x7f\n")
    assert light(theme) == {"primary": "#123456"}


def test_deeply_nested_lists_and_blocks():
    md = "".join("  " * i + "- Level: x\n" for i in range(500)) + "- Primary: #123456\n"
    theme, _ = analyse(md)
    assert light(theme) == {"primary": "#123456"}
    nested = "```json\n" + '{"a":' * 3000 + "1" + "}" * 3000 + "\n```\n"
    assert_theme_safe(analyse(nested)[0])
    deep = "```json\n" + '"k": {\n' * 3000 + '"primary": "#abcdef"\n' + "}\n" * 3000 + "```\n"
    assert_theme_safe(analyse(deep)[0])


def test_fuzz_random_markdown_never_crashes_or_leaks():
    rnd = random.Random(2026)
    pieces = [
        "#", "##", "|", "---", "- ", "* ", "1. ", ":", "=", "—", "->", "```", "~~~", "{", "}", "[", "]",
        "(", ")", "\"", "'", ";", "<script>", "</style>", "url(", "rgb(", "hsl(", "#fff", "#12345",
        "primary", "Primary:", "dark", "Dark mode", "font", "Heading font:", "16px", "2rem",
        "700", "bold", "red", "\n", "\n", "\n", " ", "  ", "\t", "radius", "shadow", "0 1px 2px",
    ]  # fmt: skip
    for _ in range(300):
        md = "".join(rnd.choice(pieces) for _ in range(rnd.randrange(1, 200)))
        theme, report = analyse(md)
        assert_theme_safe(theme)
        assert_report_safe(report)


def test_names_in_messages_are_cleaned():
    theme, report = analyse("- Cool<b>Colour</b>: #123456\n- Weird;name{}: #654321\n")
    for x in theme["colors"]["extra"]:
        assert re.fullmatch(r"[A-Za-z0-9 \-]+", x["name"])
    assert_report_safe(report)


# ---------------------------------------------------------------- API
def create(client, md=S.TABLE, name="Acme"):
    r = client.post(URL, json={"name": name, "markdown": md})
    assert r.status_code == 201, r.text
    return r.json()


def rows() -> int:
    with SessionLocal() as s:
        return s.query(DesignSystem).count()


def test_preview_returns_theme_and_report_and_stores_nothing(client):
    r = client.post(f"{URL}/preview", json={"name": "Throwaway", "markdown": S.TABLE})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"theme", "report"}
    assert body["theme"]["colors"]["light"]["primary"]["value"] == "#1a73e8"
    assert body["report"]["coverage"]["stated"] > 0
    assert rows() == 0
    assert client.get(URL).json() == []
    assert client.post(f"{URL}/preview", json={"markdown": S.SPARSE}).status_code == 200


def test_keep_get_list_theme_report(client):
    made = create(client)
    assert set(made) == {
        "id", "name", "source_markdown", "theme", "report", "created_at", "updated_at",
    }  # fmt: skip
    assert made["source_markdown"] == S.TABLE  # verbatim
    assert made["name"] == "Acme"
    got = client.get(f"{URL}/{made['id']}").json()
    assert got["theme"] == made["theme"] and got["report"] == made["report"]
    assert client.get(f"{URL}/{made['id']}/theme").json() == made["theme"]
    assert client.get(f"{URL}/{made['id']}/report").json() == made["report"]
    listed = client.get(URL).json()
    assert len(listed) == 1
    item = listed[0]
    assert set(item) == {"id", "name", "created_at", "updated_at", "counts"}
    assert "source_markdown" not in item and "theme" not in item
    assert item["counts"] == {
        "stated": made["report"]["coverage"]["stated"],
        "default": made["report"]["coverage"]["default"],
        "warnings": len(made["report"]["warnings"]),
        "extra_colours": 1,
        "has_dark": False,
    }


def test_list_is_newest_updated_first(client):
    a = create(client, name="First")
    b = create(client, name="Second")
    client.patch(f"{URL}/{a['id']}", json={"name": "First renamed"})
    assert [i["name"] for i in client.get(URL).json()] == ["First renamed", "Second"]
    assert b["id"] != a["id"]


def test_patch_name_keeps_theme_and_markdown_reparses(client):
    made = create(client)
    r = client.patch(f"{URL}/{made['id']}", json={"name": "  Renamed  "})
    assert r.status_code == 200 and r.json()["name"] == "Renamed"
    assert r.json()["theme"] == made["theme"]
    r = client.patch(f"{URL}/{made['id']}", json={"markdown": S.DARK_TABLE})
    body = r.json()
    assert body["source_markdown"] == S.DARK_TABLE and body["name"] == "Renamed"
    assert body["theme"]["colors"]["dark"]["primary"]["value"] == "#6aa3ff"
    assert client.get(f"{URL}/{made['id']}/theme").json() == body["theme"]
    assert client.get(URL).json()[0]["counts"]["has_dark"] is True


def test_patch_validation(client):
    made = create(client)
    url = f"{URL}/{made['id']}"
    assert client.patch(url, json={"name": "  "}).status_code == 422
    assert client.patch(url, json={"name": None}).status_code == 422
    assert client.patch(url, json={"markdown": ""}).status_code == 422
    assert client.patch(url, json={"markdown": "x" * (MAX_MARKDOWN_BYTES + 1)}).status_code == 413
    assert client.get(url).json()["source_markdown"] == S.TABLE
    assert client.patch(f"{URL}/00000000-0000-0000-0000-000000000009", json={"name": "x"}).status_code == 404  # fmt: skip


def test_delete_at_any_time(client):
    made = create(client)
    assert client.delete(f"{URL}/{made['id']}").status_code == 204
    assert rows() == 0
    for suffix in ("", "/theme", "/report"):
        r = client.get(f"{URL}/{made['id']}{suffix}")
        assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert client.delete(f"{URL}/{made['id']}").status_code == 404


def test_markdown_size_limit(client):
    ok = "- Primary: #123456\n" + "x" * (MAX_MARKDOWN_BYTES - 40)
    assert len(ok.encode()) <= MAX_MARKDOWN_BYTES
    assert client.post(f"{URL}/preview", json={"markdown": ok}).status_code == 200
    big = "a" * (MAX_MARKDOWN_BYTES + 1)
    for url, body in ((f"{URL}/preview", {"markdown": big}), (URL, {"name": "n", "markdown": big})):
        r = client.post(url, json=body)
        assert r.status_code == 413
        err = r.json()["error"]
        assert err["code"] == "markdown_too_large" and "200 KB" in err["message"]
    multibyte = "é" * (MAX_MARKDOWN_BYTES // 2 + 1)  # under the character count, over in bytes
    assert client.post(f"{URL}/preview", json={"markdown": multibyte}).status_code == 413
    assert rows() == 0


def test_validation_errors(client):
    assert client.post(f"{URL}/preview", json={"markdown": "   \n"}).status_code == 422
    assert client.post(f"{URL}/preview", json={}).status_code == 422
    assert client.post(URL, json={"markdown": "x"}).status_code == 422  # no name
    assert client.post(URL, json={"name": "   ", "markdown": "x"}).status_code == 422
    assert client.post(URL, json={"name": "n" * 121, "markdown": "x"}).status_code == 422
    r = client.post(f"{URL}/preview", json={"markdown": "a\x00b"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_markdown"
    r = client.post(
        f"{URL}/preview",
        content='{"markdown": "\\ud800"}',
        headers={"content-type": "application/json"},
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_markdown"
    assert client.get(f"{URL}/not-a-uuid").status_code == 422
    assert rows() == 0


def test_request_guard_applies(client):
    r = client.post(f"{URL}/preview", content="markdown=x", headers={"content-type": "text/plain"})
    assert r.status_code == 415
    r = client.post(
        f"{URL}/preview", json={"markdown": "x"}, headers={"origin": "https://evil.example"}
    )
    assert r.status_code == 403


def test_hostile_markdown_through_the_api_is_stored_verbatim_but_the_theme_is_safe(client):
    md = HOSTILE[0] + HOSTILE[3]
    made = create(client, md=md, name="<img src=x onerror=alert(1)>")
    assert made["source_markdown"] == md
    assert_theme_safe(made["theme"])
    assert_report_safe(made["report"])
    assert made["name"] == "<img src=x onerror=alert(1)>"  # stored as text; the UI escapes it


# ---------------------------------------------------------------- migration 0011
def test_migration_0011_up_and_down():
    cfg = Config("alembic.ini")
    with SessionLocal() as s:
        s.add(DesignSystem(name="n", source_markdown="x", theme={}, report={}))
        s.commit()
    command.check(cfg)  # the model matches the migration
    try:
        command.downgrade(cfg, "a4d6f8b2c035")
        with engine.connect() as conn:
            tables = {
                r[0]
                for r in conn.execute(
                    text(
                        "SELECT table_name FROM information_schema.tables WHERE table_schema='public'"
                    )
                )
            }
            assert "design_systems" not in tables and "repo_analyses" in tables
    finally:
        command.upgrade(cfg, "head")
    with engine.connect() as conn:
        cols = {
            r[0]: r[1]
            for r in conn.execute(
                text(
                    "SELECT column_name, data_type FROM information_schema.columns "
                    "WHERE table_name='design_systems'"
                )
            )
        }
    assert cols == {
        "id": "uuid", "name": "character varying", "source_markdown": "text",
        "theme": "jsonb", "report": "jsonb",
        "created_at": "timestamp with time zone", "updated_at": "timestamp with time zone",
    }  # fmt: skip
    assert rows() == 0  # downgrade dropped the table, upgrade recreated it empty
    command.check(cfg)
