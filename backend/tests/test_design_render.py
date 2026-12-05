"""HTML renderer, fixed runtime and the headless-browser check (ADR 0017, slice 2b)."""

import base64
import copy
import hashlib
import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

from app.services.design_document.starters import get_starter, starter_ids
from app.services.design_render import RenderError, render_html, runtime_hash
from app.services.design_render.charts import render_chart
from app.services.design_render.html import runtime_source
from app.services.design_render.tokens import build_tokens, default_theme
from app.services.design_system import analyse
from app.services.design_system import defaults as d

BACKEND = Path(__file__).resolve().parents[1]
PLAYWRIGHT = BACKEND.parent / "frontend" / "node_modules" / "playwright-core"
STARTERS = starter_ids()


def starter_spec(sid):
    return get_starter(sid)["spec"]


def dark_theme():
    t = default_theme()
    t["colors"]["dark"] = {
        r: {"value": d.COLOURS_DARK[r], "source": "default", "line": None} for r in d.ROLES
    }
    return t


def node(id_, type_="text", props=None, children=None, actions=None):
    n = {"id": id_, "type": type_, "props": props if props is not None else {"text": "Hello"}}
    if children is not None:
        n["children"] = children
    if actions is not None:
        n["actions"] = actions
    return n


def small(*children, settings=None, title="T"):
    s = {
        "version": 1,
        "title": title,
        "screens": [
            {"id": "home", "name": "Home", "root": node("root", "stack", {}, list(children))}
        ],
    }
    if settings:
        s["settings"] = settings
    return s


class Scan(HTMLParser):
    """Collects what the page contains: tags, attributes, ids, script text and style text."""

    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.tags, self.attrs, self.ids, self.scripts, self.styles = [], [], [], [], {}
        self._in, self._style_id = None, None
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        for k, v in attrs:
            self.attrs.append((tag, k, v))
            if k == "id":
                self.ids.append(v)
        if tag in ("script", "style"):
            self._in = tag
            self._style_id = dict(attrs).get("id")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._in = None

    def handle_data(self, data):
        if self._in == "script":
            self.scripts.append(data)
        elif self._in == "style":
            self.styles[self._style_id] = self.styles.get(self._style_id, "") + data


def all_ids(spec):
    out, stack = [], [s["root"] for s in spec["screens"]]
    while stack:
        n = stack.pop()
        out.append(n["id"])
        stack.extend(n.get("children", []))
    return out


@pytest.fixture(scope="module")
def pages():
    return {sid: render_html(starter_spec(sid), None)[0] for sid in STARTERS}


# ---------------------------------------------------------------- structure
@pytest.mark.parametrize("sid", STARTERS)
def test_every_starter_renders_every_component_with_unique_ids(sid, pages):
    html = pages[sid]
    scan = Scan(html)
    assert html.startswith("<!DOCTYPE html>") and '<html lang="en-GB"' in html
    for cid in all_ids(starter_spec(sid)):
        assert f'id="n-{cid}"' in html or f'id="n-{cid}-0"' in html, (
            cid
        )  # radio groups id each option
    assert len(scan.ids) == len(set(scan.ids)), [i for i in scan.ids if scan.ids.count(i) > 1][:5]
    for tag, k, v in scan.attrs:
        if tag == "label" and k == "for":
            assert v in scan.ids, v
    for _tag, k, v in scan.attrs:
        if k in ("aria-controls", "aria-labelledby"):
            assert all(i in scan.ids for i in v.split()), (k, v)
    assert "<title>" in html and scan.tags.count("main") == len(starter_spec(sid)["screens"])


def test_all_component_types_produce_markup(pages):
    html = "".join(pages.values())
    for marker in (
        "dgs-stack", "dgs-row", "dgs-cols", "dgs-grid", "dgs-section", "dgs-card", "<h1", "dgs-text",
        "dgs-list", "dgs-hr", "dgs-badge", "dgs-avatar", "dgs-alert", "dgs-img", "dgs-navbar",
        "dgs-sidemenu", 'role="tablist"', "dgs-crumbs", "dgs-pagination", "dgs-footer", "dgs-btn",
        "dgs-control", "<form", 'role="dialog"', "dgs-coll", "dgs-accordion", "dgs-t ", "dgs-chart",
        'role="switch"',
    ):  # fmt: skip
        assert marker in html, marker


def test_landmarks_and_semantics(pages):
    scan = Scan(pages["landing"])
    assert {
        "main",
        "header",
        "nav",
        "footer",
        "section",
        "h1",
        "h2",
        "button",
        "form",
        "label",
    } <= set(scan.tags)
    html = pages["dashboard"]
    assert 'role="img"' in html and "<caption>" in html and 'scope="col"' in html
    assert 'aria-live="polite"' in html and 'aria-modal="true"' in pages["landing"]
    assert 'aria-sort="none"' in html and 'aria-label="Pagination"' in html
    assert "prefers-reduced-motion" in html and ":focus-visible" in html and "@media print" in html
    assert "@container dgs" in html and 'name="viewport"' in html


def test_dialog_content_is_outside_the_frame_so_fixed_positioning_works(pages):
    html = pages["landing"]
    frame_end = html.index('<div class="dgs-overlays">')
    assert html.index('data-modal="signup-modal"') > frame_end


# ---------------------------------------------------------------- CSP and script
@pytest.mark.parametrize("sid", STARTERS)
def test_csp_hash_matches_the_single_script_exactly(sid, pages):
    html = pages[sid]
    assert html.lower().count("<script") == 1 and html.lower().count("</script") == 1
    script = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
    assert script == runtime_source()
    digest = "sha256-" + base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode()
    assert digest == runtime_hash()
    csp = re.search(r'http-equiv="Content-Security-Policy" content="([^"]*)"', html).group(1)
    assert csp == (
        f"default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src '{digest}'; "
        "base-uri 'none'; form-action 'none'"
    ).replace("'", "&#x27;")
    assert html.index("Content-Security-Policy") < html.index("<style")
    assert len(Scan(html).scripts) == 1


@pytest.mark.parametrize("sid", STARTERS)
def test_no_inline_handlers_javascript_urls_or_style_attributes(sid, pages):
    scan = Scan(pages[sid])
    for tag, k, v in scan.attrs:
        assert not k.startswith("on"), (tag, k)
        assert k not in ("style", "srcdoc", "formaction", "fill", "stroke", "color", "bgcolor"), (
            tag,
            k,
        )
        assert not (v or "").strip().lower().startswith(("javascript:", "data:", "vbscript:")), (
            tag,
            k,
            v,
        )
    assert (
        "<iframe" not in pages[sid] and "<object" not in pages[sid] and "<embed" not in pages[sid]
    )
    assert not [t for t in scan.tags if t in ("link", "img", "base", "frame")]


def test_runtime_is_fixed_small_and_free_of_dynamic_code():
    src = runtime_source()
    assert len(src.encode()) < 48_000 and "</script" not in src.lower()
    for banned in (
        "eval(",
        "Function(",
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "fetch(",
        "XMLHttpRequest",
        "WebSocket",
        "sendBeacon",
        "import(",
        "importScripts",
        "setTimeout('",
        'setTimeout("',
        "javascript:",
    ):
        assert banned not in src, banned
    assert (
        src.count("localStorage.getItem") == 1
        and src.count("localStorage.setItem") == 1
        and src.count("sessionStorage.getItem") == 1  # feedback pins (slice 2c), tab-scoped
        and src.count("sessionStorage.setItem") == 1
        and "document.cookie" not in src
    )
    for call in (
        "localStorage.getItem",
        "localStorage.setItem",
        "sessionStorage.getItem",
        "sessionStorage.setItem",
    ):
        assert "try {" in src[src.index(call) - 400 : src.index(call)], call
    assert runtime_hash(src).startswith("sha256-")
    assert render_html(starter_spec("form"), None)[0] == render_html(starter_spec("form"), None)[0]


def test_two_different_documents_embed_the_identical_runtime(pages):
    a = re.search(r"<script>(.*?)</script>", pages["landing"], re.S).group(1)
    b = re.search(r"<script>(.*?)</script>", pages["settings"], re.S).group(1)
    assert a == b


# ---------------------------------------------------------------- tokens, colours, themes
@pytest.mark.parametrize("sid", STARTERS)
def test_no_literal_colour_outside_the_token_block(sid, pages):
    scan = Scan(pages[sid])
    assert set(scan.styles) == {"dgs-tokens", "dgs-styles"}
    css = scan.styles["dgs-styles"]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css)
    assert not re.search(r"\b(?:rgb|rgba|hsl|hsla|hwb|lab|lch|oklab|oklch)\s*\(", css, re.I)
    named = r"\b(?:white|black|red|green|blue|yellow|orange|purple|pink|brown|gr[ae]y|silver|gold|navy|teal|cyan|magenta|lime|maroon|olive|aqua|fuchsia|indigo|violet|beige|ivory|tan|salmon|coral|crimson)(?![-\w])"
    assert not re.search(named, re.sub(r'"[^"]*"', "", css), re.I)
    assert (
        "url(" not in css.lower()
        and "@import" not in css.lower()
        and "expression" not in css.lower()
    )
    tokens = scan.styles["dgs-tokens"]
    assert tokens.lstrip().startswith(":root{") and "--c-primary:#2563eb" in tokens
    body = re.sub(r"<style.*?</style>|<script.*?</script>", "", pages[sid], flags=re.S)
    assert not re.search(r"#[0-9a-fA-F]{6}\b", re.sub(r'href="#[^"]*"', "", body))
    assert not re.search(r"\b(?:rgb|hsl)a?\(", body)
    for var in set(re.findall(r"var\((--[a-z0-9-]+)", css)):
        assert f"{var}:" in tokens or var in ("--tone", "--d"), var  # no undefined variables


def test_dark_theme_block_and_system_default_when_a_dark_set_exists():
    html = render_html(starter_spec("form"), dark_theme())[0]
    tokens = Scan(html).styles["dgs-tokens"]
    assert ':root[data-theme="dark"]{color-scheme:dark;--c-primary:#60a5fa' in tokens
    assert (
        '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]):not([data-theme="dark"])'
        in tokens
    )
    assert (
        '<meta name="color-scheme" content="light dark">' in html and 'data-has-dark="true"' in html
    )
    assert '<option value="dark">Dark</option>' in html
    light = render_html(starter_spec("form"), None)
    assert (
        'data-theme="dark"' not in Scan(light[0]).styles["dgs-tokens"]
        and "prefers-color-scheme" not in Scan(light[0]).styles["dgs-tokens"]
    )
    assert 'data-has-dark="false"' in light[0] and any("dark colour set" in w for w in light[1])
    assert 'value="dark"' not in light[0]


def test_a_stated_theme_drives_the_tokens():
    theme, _ = analyse(
        "# Brand\n- Primary: #123456\n- Background: #fafafa\n- Heading font: Georgia\n- Body font: Verdana\n"
    )
    html = render_html(starter_spec("form"), theme)[0]
    tokens = Scan(html).styles["dgs-tokens"]
    assert "--c-primary:#123456" in tokens and "--c-background:#fafafa" in tokens
    assert '--font-heading:"Georgia", serif' in tokens
    assert (
        "--c-on-primary:#fafafa" in tokens
    )  # the theme background reads well enough on the primary


def test_hostile_theme_values_never_reach_the_page():
    t = default_theme()
    t["colors"]["light"]["primary"]["value"] = "red;}</style><script>alert(1)</script>"
    t["colors"]["light"]["text"]["value"] = "url(http://evil.example/x)"
    t["typography"]["fonts"]["body"].update(
        value='x"};</style><script>1</script>',
        stack=['x"};</style><script>1</script>', "Evil;font"],
        generic="evil",
    )
    t["spacing"]["md"]["value"] = "1px;}h1{display:none"
    t["shadows"]["md"]["value"] = "0 0 0 red;}</style>"
    t["components"]["button"]["height"]["value"] = "9999"
    t["components"]["input"]["border_color"] = {"value": "red;}", "source": "stated", "line": 1}
    html, warnings = render_html(starter_spec("form"), t)
    assert html.lower().count("<script") == 1
    for bad in ("alert(1)", "evil.example", "h1{display:none", "Evil", "red;}"):
        assert bad not in html, bad
    assert "--c-primary:#2563eb" in html and '--font-body:"Arial", sans-serif' in html
    assert render_html(starter_spec("form"), "not a dict")[0].startswith("<!DOCTYPE")  # type: ignore[arg-type]
    assert render_html(starter_spec("form"), {})[0].startswith("<!DOCTYPE")


def test_theme_scale_names_map_by_position_when_the_theme_is_free_named():
    theme, _ = analyse("# T\n## Spacing\n- 4: 4px\n- 8: 8px\n- 16: 16px\n- 32: 32px\n")
    tk = build_tokens(theme)
    assert "--space-md:" in tk.css and any("spacing step" in w for w in tk.warnings)
    assert "--space-none:0px" in tk.css and "--space-2xl:32px" in tk.css


# ---------------------------------------------------------------- modes and settings
def test_wireframe_density_viewport_and_controls_settings():
    base = render_html(small(node("a")), None)[0]
    assert (
        'data-wireframe="false"' in base
        and 'data-density="comfortable"' in base
        and 'data-viewport="desktop"' in base
    )
    assert (
        'data-control="theme"' in base
        and "Prototype controls" in base
        and 'data-controls="true"' in base
    )
    s = small(
        node("a"), settings={"wireframe_default": True, "viewport": "phone", "show_controls": False}
    )
    html = render_html(s, None)[0]
    assert 'data-wireframe="true"' in html and 'data-viewport="phone"' in html
    markup = html.replace(runtime_source(), "")
    assert (
        "data-control=" not in markup
        and "data-controls-bar" not in markup
        and 'data-controls="false"' in markup
    )
    css = Scan(html).styles["dgs-styles"]
    assert (
        'html[data-wireframe="true"]' in css
        and "grayscale(1)" in css
        and 'html[data-density="compact"]' in css
    )
    for option in ("empty", "loading", "error", "populated", "instant", "reduced", "wireframe"):
        assert option in base


def test_web_fonts_are_off_by_default_and_the_file_makes_no_external_request(pages):
    for sid, html in pages.items():
        scan = Scan(html)
        outside_script = html.replace(runtime_source(), "")
        # The CSP script hash is base64 and may legitimately contain "//"; it is not a URL.
        outside_script = re.sub(r"sha256-[A-Za-z0-9+/=]+", "sha256-HASH", outside_script)
        assert not re.search(r"https?:|//", outside_script.replace("http-equiv", "")), sid
        assert "googleapis" not in html and not [t for t in scan.tags if t == "link"]
    assert not re.search(r"https?://", runtime_source().replace("^https:\\/\\/", ""))


def test_web_fonts_opt_in_adds_a_link_and_relaxes_the_csp_for_those_hosts_only():
    theme, _ = analyse("# T\n- Heading font: Inter\n- Body font: Roboto Slab\n")
    html, warnings = render_html(small(node("a"), settings={"web_fonts": True}), theme)
    link = re.search(r'<link rel="stylesheet" href="([^"]+)">', html).group(1)
    assert (
        link.startswith("https://fonts.googleapis.com/css2?family=Inter:wght@")
        and "family=Roboto+Slab" in link
    )
    csp = (
        re.search(r'Content-Security-Policy" content="([^"]*)"', html)
        .group(1)
        .replace("&#x27;", "'")
    )
    assert (
        "style-src 'unsafe-inline' https://fonts.googleapis.com;" in csp
        and "font-src https://fonts.gstatic.com;" in csp
    )
    assert "default-src 'none'" in csp and "img-src data:" in csp and "connect-src" not in csp
    assert "loads web fonts from Google Fonts" in html
    off = render_html(small(node("a")), theme)[0]
    assert "fonts.googleapis" not in off and "font-src" not in off
    system_only, warn = render_html(small(node("a"), settings={"web_fonts": True}), None)
    assert "<link" not in system_only and any("common system font" in w for w in warn)


def test_https_links_and_screen_links_are_rendered_safely():
    s = small(
        node(
            "t",
            "text",
            {"text": "[Docs](https://example.com/a?x=1&y=2) and [home](#screen:home) **b** *i*"},
        ),
        node(
            "f",
            "footer",
            {
                "items": [
                    {"label": "Out", "href": "https://example.org"},
                    {"label": "Home", "screen": "home"},
                ]
            },
        ),
    )
    html = render_html(s, None)[0]
    assert (
        '<a href="https://example.com/a?x=1&amp;y=2" target="_blank" rel="noopener noreferrer">Docs</a>'
        in html
    )
    assert (
        '<a href="#home" data-screen="home">home</a>' in html
        and "<strong>b</strong>" in html
        and "<em>i</em>" in html
    )
    assert 'href="https://example.org"' in html and 'href="#home"' in html


# ---------------------------------------------------------------- escaping and invalid input
def test_text_is_escaped_in_content_and_attributes():
    nasty = '5 > 3 & "quoted" \'single\' " onfocus="x'
    s = small(
        node("h", "heading", {"text": nasty}),
        node("b", "button", {"label": nasty}),
        node("i", "input", {"label": nasty, "name": "k", "hint": nasty, "placeholder": nasty}),
        node("im", "image", {"alt": nasty, "caption": nasty}),
        node("av", "avatar", {"name": nasty}),
        node("t", "table", {"caption": nasty, "columns": [{"label": nasty}], "rows": [[nasty]]}),
        node(
            "c",
            "chart",
            {
                "title": nasty,
                "description": nasty,
                "data": {"categories": ['c & "d" > e'], "series": [{"name": nasty, "values": [1]}]},
            },
        ),
    )
    s["title"] = nasty
    html = render_html(s, None)[0]
    esc = "5 &gt; 3 &amp; &quot;quoted&quot; &#x27;single&#x27; &quot; onfocus=&quot;x"
    assert html.count(esc) >= 15
    assert nasty not in html.replace(runtime_source(), "")
    scan = Scan(html)
    assert not [a for a in scan.attrs if a[1].startswith("on")]


def test_injection_through_ids_and_enum_values_is_impossible_even_if_validation_is_bypassed():
    from app.services.design_render.html import _Render
    from app.services.design_render.tokens import build_tokens as bt

    spec = small(node("a", "button", {"label": "x"}))
    r = _Render({**spec, "settings": {}}, bt(None))
    n = node(
        "a",
        "stack",
        {"gap": 'x" onload="1', "align": "bad", "background": "#fff", "width": "<b>"},
        [],
    )
    out = r.r_stack(n)
    assert (
        "onload" not in out
        and "#fff" not in out
        and "<b>" not in out
        and 'class="dgs-stack g-md"' in out
    )


def test_invalid_spec_raises_with_paths():
    with pytest.raises(RenderError) as e:
        render_html(small(node("a", "text", {"text": "<script>alert(1)</script>"})), None)
    assert e.value.issues[0]["path"] == "screens[0].root.children[0].props.text"
    with pytest.raises(RenderError):
        render_html({"version": 1}, None)


def test_first_screen_is_shown_and_others_hidden_and_start_attribute_set(pages):
    html = pages["landing"]
    assert 'data-start="home"' in html
    assert re.search(r'<div class="dgs-screen" id="s-home"[^>]*tabindex="-1">', html)
    assert re.search(r'id="s-pricing"[^>]*hidden', html)


def test_actions_are_written_as_json_data_attributes_only():
    s = small(
        node("m", "modal", {"title": "M"}),
        node(
            "b",
            "button",
            {"label": "Go"},
            actions=[{"on": "click", "type": "open_modal", "target": "m"}],
        ),
    )
    html = render_html(s, None)[0]
    m = re.search(r'id="n-b"[^>]*data-actions="([^"]+)"|data-actions="([^"]+)"[^>]*id="n-b"', html)
    raw = (m.group(1) or m.group(2)).replace("&quot;", '"')
    assert json.loads(raw) == [{"on": "click", "type": "open_modal", "target": "m"}]


# ---------------------------------------------------------------- charts
@pytest.mark.parametrize("kind", ["bar", "line", "pie", "donut"])
def test_charts_are_accessible_svg_with_a_hidden_data_table(kind):
    props = {"title": "Sales", "description": "By month", "chart_type": kind, "x_label": "Month", "y_label": "£",
             "data": {"categories": ["Jan", "Feb", "Mar"], "series": [{"name": "A", "values": [3, 5, 2]}]}}  # fmt: skip
    out = render_chart("c1", props)
    assert (
        out.count("<svg") == 1 and 'role="img"' in out and 'aria-labelledby="n-c1-t n-c1-d"' in out
    )
    assert '<title id="n-c1-t">Sales</title>' in out and '<desc id="n-c1-d">By month' in out
    assert 'class="dgs-sr"' in out and "<caption>Sales</caption>" in out and out.count("<tr>") == 4
    assert not re.search(r"(fill|stroke)=", out) and "#" not in re.sub(r"&#x27;", "", out)
    assert ("dgs-bar" in out) == (kind == "bar") and ("dgs-line" in out) == (kind == "line")
    assert ("dgs-slice" in out) == (kind in ("pie", "donut"))


def test_chart_edge_cases_do_not_crash():
    one = {
        "title": "T",
        "chart_type": "donut",
        "data": {"categories": ["a", "b"], "series": [{"name": "s", "values": [5, 0]}]},
    }
    assert "evenodd" in render_chart("x", one)
    pie = {**one, "chart_type": "pie"}
    assert "<circle" in render_chart("x", pie)
    neg = {
        "title": "T",
        "data": {
            "categories": ["a", "b"],
            "series": [{"name": "s", "values": [-5, 3]}, {"name": "t", "values": [0, 0]}],
        },
    }
    assert "<rect" in render_chart("x", neg)
    flat = {
        "title": "T",
        "chart_type": "line",
        "data": {"categories": ["a"], "series": [{"name": "s", "values": [0]}]},
    }
    assert "<polyline" in render_chart("x", flat)
    many = {
        "title": "T",
        "data": {
            "categories": [f"cat{i}" for i in range(24)],
            "series": [{"name": "s", "values": list(range(24))}],
        },
    }
    assert render_chart("x", many).count("<text") < 24 + 12
    big = {"title": "T", "data": {"categories": ["a"], "series": [{"name": "s", "values": [1e9]}]}}
    assert "1,000,000,000" in render_chart("x", big)


def test_chart_colours_come_from_theme_variables():
    css = Scan(render_html(starter_spec("dashboard"), None)[0]).styles["dgs-styles"]
    assert ".s0{fill:var(--c-primary)}" in css and ".l1{stroke:var(--c-accent)}" in css


def test_table_striping_follows_the_theme_unless_overridden():
    spec = small(
        node("t", "table", {"caption": "c", "columns": [{"label": "A"}], "rows": [["1"]]}),
        node(
            "t2",
            "table",
            {"caption": "c2", "columns": [{"label": "A"}], "rows": [["1"]], "striped": "yes"},
        ),
    )
    theme = copy.deepcopy(default_theme())
    plain = render_html(spec, theme)[0]
    assert plain.count('class="dgs-t striped"') == 1
    theme["components"]["table"]["striped"]["value"] = True
    assert render_html(spec, theme)[0].count('class="dgs-t striped"') == 2


# ---------------------------------------------------------------- images and pins fixtures
IMG_ID = "0f8fad5b-d9cb-469f-a165-70867728950e"


def _png_record(image_id=IMG_ID, name="red.png"):
    import io

    from PIL import Image

    from app.services.design_document.images import ImageRecord

    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (200, 30, 30)).save(buf, format="PNG")
    return ImageRecord(image_id, "image/png", buf.getvalue(), 8, 8, name)


def _pin_spec(settings=None):
    s = small(
        node("title", "heading", {"text": "Pin test", "level": 1}),
        node("intro", "text", {"text": "Some introductory text."}),
        node("pic", "image", {"image_id": IMG_ID, "alt": "A red square", "caption": "Figure 1"}),
        node("deco", "image", {"image_id": IMG_ID, "decorative": True, "fit": "contain"}),
        node("go", "button", {"label": "Next"}, actions=[{"on": "click", "type": "navigate", "screen": "other"}]),
        node("openm", "button", {"label": "Open"}, actions=[{"on": "click", "type": "open_modal", "target": "m1"}]),
        node("m1", "modal", {"title": "Dialog"}, [node("mtext", "text", {"text": "In the dialog"})]),
        settings=settings,
        title="Pins page",
    )  # fmt: skip
    s["screens"].append(
        {"id": "other", "name": "Other", "root": node("r2", "stack", {}, [node("t2", "text", {"text": "Second"})])}
    )  # fmt: skip
    return s


def _pin_pages():
    images = {IMG_ID: _png_record()}
    return {
        "pins": render_html(_pin_spec(), None, images)[0],
        "nocontrols": render_html(_pin_spec({"show_controls": False}), None, images)[0],
    }


def _markup(html):
    return re.sub(r"<script>.*?</script>|<style.*?</style>", "", html, flags=re.S)


def _image_page(props, images=None, settings=None):
    spec = small(node("pic", "image", props), settings=settings)
    html, warnings = render_html(
        spec, None, images if images is not None else {IMG_ID: _png_record()}
    )
    return html, [w for w in warnings if "image" in w.lower()]  # not the unrelated theme notes


def test_a_real_image_is_embedded_as_a_data_uri_with_alt_fit_width_and_caption():
    html, warnings = _image_page({"image_id": IMG_ID, "alt": "A red square", "caption": "Fig 1",
                                  "fit": "contain", "width": "narrow"})  # fmt: skip
    assert warnings == []
    rec = _png_record()
    uri = "data:image/png;base64," + base64.b64encode(rec.data).decode()
    assert f'src="{uri}"' in html
    assert 'alt="A red square"' in html and 'class="dgs-pic fit-contain"' in html
    assert "<figcaption>Fig 1</figcaption>" in html and "dgs-figure w-narrow" in html
    assert 'data-node="pic"' in html and 'data-node-type="image"' in html
    assert html.count("<img") == 1 and 'width="8"' in html and 'height="8"' in html
    cover = _image_page({"image_id": IMG_ID, "alt": "x"})[0]
    assert "fit-cover" in cover and "w-full" in cover  # defaults


def test_a_decorative_image_has_empty_alt_and_a_presentation_role():
    html = _image_page({"image_id": IMG_ID, "decorative": True, "alt": "ignored"})[0]
    img = re.search(r"<img[^>]*>", html).group(0)
    assert 'alt=""' in img and 'role="presentation"' in img and "ignored" not in img
    placeholder = _image_page({"decorative": True})[0]
    assert 'aria-hidden="true"' in placeholder and 'role="img"' not in placeholder


def test_without_a_chosen_picture_the_labelled_placeholder_is_shown_without_a_warning():
    html, warnings = _image_page({"alt": "Screenshot of the board"})
    assert warnings == [] and "<img" not in html
    assert 'role="img" aria-label="Screenshot of the board"' in html
    assert '<span class="dgs-img-label">Screenshot of the board</span>' in html


def test_a_missing_picture_renders_the_placeholder_and_a_warning():
    html, warnings = _image_page({"image_id": IMG_ID, "alt": "Gone"}, images={})
    assert "<img" not in html and 'aria-label="Gone"' in html
    assert len(warnings) == 1 and "'pic'" in warnings[0] and "not found" in warnings[0]
    unresolved = render_html(small(node("p", "image", {"image_id": IMG_ID, "alt": "x"})), None)[1]
    assert any("not found" in w for w in unresolved)  # no images passed at all


def test_image_text_is_escaped_and_the_page_stays_safe():
    spec = small(
        node("pic", "image", {"image_id": IMG_ID, "alt": 'Say "hi" & more', "caption": "a&b"})
    )
    html = render_html(spec, None, {IMG_ID: _png_record(name='x"><script>.png')})[0]
    assert 'alt="Say &quot;hi&quot; &amp; more"' in html and "a&amp;b" in html
    assert html.lower().count("<script") == 1  # still only the runtime
    scan = Scan(html)
    assert not [1 for _t, k, _v in scan.attrs if k.startswith("on") or k == "style"]


def test_pages_with_pictures_keep_the_csp_one_script_and_no_literal_colours():
    html = _image_page({"image_id": IMG_ID, "alt": "x"})[0]
    csp = re.search(r'http-equiv="Content-Security-Policy" content="([^"]*)"', html).group(1)
    assert csp == (
        f"default-src 'none'; style-src 'unsafe-inline'; img-src data:; "
        f"script-src '{runtime_hash()}'; base-uri 'none'; form-action 'none'"
    ).replace("'", "&#x27;")
    scan = Scan(html)
    assert len(scan.scripts) == 1 and scan.scripts[0] == runtime_source()
    body = re.sub(
        r"<style.*?</style>|<script.*?</script>|data:image/[a-z]+;base64,[A-Za-z0-9+/=]+",
        "",
        html,
        flags=re.S,
    )
    assert not re.search(r"#[0-9a-fA-F]{6}\b", re.sub(r'href="#[^"]*"', "", body))
    assert not re.search(r"\b(?:rgb|hsl)a?\(", body)
    css = scan.styles["dgs-styles"]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css) and "url(" not in css.lower()


def test_every_component_has_a_stable_data_node_attribute(pages):
    for sid in STARTERS:
        spec = starter_spec(sid)
        html = pages[sid]
        found = set(re.findall(r'data-node="([^"]+)"', _markup(html)))
        assert found == set(all_ids(spec)), (sid, set(all_ids(spec)) ^ found)
        assert _markup(html).count("data-node-type=") == _markup(html).count(' data-node="')
    # the same input gives the same ids (stable across renders)
    assert render_html(starter_spec("form"), None)[0] == render_html(starter_spec("form"), None)[0]


def test_the_controls_bar_has_a_feedback_toggle_only_when_controls_are_shown():
    pins = _pin_pages()
    assert "data-feedback-toggle" in _markup(pins["pins"])
    assert 'aria-pressed="false"' in _markup(pins["pins"])
    assert "data-feedback-toggle" not in _markup(pins["nocontrols"])
    assert "data-controls-bar" not in _markup(pins["nocontrols"])


def test_modals_carry_a_data_node_too():
    html = _pin_pages()["pins"]
    assert re.search(
        r'<div[^>]*data-modal="m1"[^>]*data-node="m1"[^>]*data-node-type="modal"', html
    )


def test_wireframe_css_hides_pictures_and_the_runtime_stores_pins_only_in_session_storage():
    css = Scan(_pin_pages()["pins"]).styles["dgs-styles"]
    assert 'html[data-wireframe="true"] .dgs-pic{display:none}' in css
    src = runtime_source()
    for needle in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "innerHTML"):
        assert needle not in src
    assert "feedback.json" in src and "version: 1" in src


# ---------------------------------------------------------------- behaviour in a real browser
def _node_ok():
    return shutil.which("node") is not None and PLAYWRIGHT.is_dir()


@pytest.mark.skipif(
    not _node_ok(), reason="node or frontend/node_modules/playwright-core is not available"
)
def test_runtime_in_headless_chromium_from_file_urls(tmp_path):
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    for sid in STARTERS:
        (pages_dir / f"{sid}.html").write_text(
            render_html(starter_spec(sid), None)[0], encoding="utf-8"
        )
    for name, page_html in _pin_pages().items():
        (pages_dir / f"{name}.html").write_text(page_html, encoding="utf-8")
    (pages_dir / "dark.html").write_text(
        render_html(starter_spec("landing"), dark_theme())[0], encoding="utf-8"
    )
    proc = subprocess.run(
        ["node", str(BACKEND / "tests" / "browser" / "check_runtime.mjs"), str(PLAYWRIGHT), str(pages_dir)],
        capture_output=True, text=True, timeout=300, check=False,
    )  # fmt: skip
    if proc.returncode == 3:
        pytest.skip("Chromium could not be launched: " + proc.stderr.strip()[:200])
    assert proc.returncode == 0, proc.stderr[-2000:]
    results = json.loads(proc.stdout.strip().splitlines()[-1])
    failed = [f"{r['name']}: {r['detail']}" for r in results if not r["ok"]]
    assert not failed, failed
    names = " ".join(r["name"] for r in results)
    for expected in (
        "navigate",
        "modal: Esc closes",
        "focus returns",
        "tabs: ArrowRight",
        "accordion",
        "table: sort",
        "table: filter",
        "table: paginates",
        "form: inline format",
        "toast",
        "controls: theme",
        "controls: wireframe",
        "console errors",
        "390 px",
        "image: the embedded data URI",
        "image: wireframe",
        "pins: a click adds",
        "pins: Esc cancels",
        "pins: Enter on a focused",
        "pins: delete renumbers",
        "pins: kept in sessionStorage",
        "pins: absent when the controls bar is off",
        "export: Copy feedback",
        "export: JSON has exactly",
        "export: Download feedback",
        "srcdoc iframe: clipboard unavailable",
    ):
        assert expected in names, expected
    assert len(results) >= 90
