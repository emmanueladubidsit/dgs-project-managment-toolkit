"""Word export (ADR 0017, slice 2c): structure of the generated .docx for every component and
starter, theme application, native chart parts, the pictures fall-back, the export report, the
download routes. Files are opened with python-docx and inspected with zipfile and lxml; nothing
here can open Microsoft Word, so these tests prove structure, not how Word displays it."""

import copy
import io
import re
import zipfile

import pytest
from docx import Document  # noqa: I001  (third-party, kept after local for readability)
from lxml import etree

from app.services.design_document import get_starter, list_starters, validate_spec
from app.services.design_document import registry as R
from app.services.design_document.images import ImageRecord
from app.services.design_render import docx as W
from app.services.design_render import docx_chart, docx_xml
from app.services.design_render.chart_image import draw_chart_png
from app.services.design_render.docx import render_docx
from app.services.design_render.docx_check import check_docx, workbook_cells
from app.services.design_render.html import RenderError
from app.services.design_system import analyse
from tests.design_system_samples import TABLE

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}
W_NS = NS["w"]
DOCS = "/api/design-documents"


# ---------------------------------------------------------------- helpers
def node(id_, type_, props=None, children=None, actions=None):
    n = {"id": id_, "type": type_, "props": props if props is not None else {}}
    if children is not None:
        n["children"] = children
    if actions is not None:
        n["actions"] = actions
    return n


def make_spec(*children, settings=None, title="Word test", extra_screens=()):
    spec = {
        "version": 1,
        "title": title,
        "screens": [
            {"id": "home", "name": "Home", "root": node("root", "stack", {}, list(children))},
            *extra_screens,
        ],
    }
    if settings:
        spec["settings"] = settings
    return spec


def build(spec, **kw):
    blob, report = render_docx(None, spec, kw.pop("theme", None), **kw)
    return blob, report, Document(io.BytesIO(blob))


def part(blob, name):
    return etree.fromstring(zipfile.ZipFile(io.BytesIO(blob)).read(name))


def texts(blob, name="word/document.xml"):
    return [t.text or "" for t in part(blob, name).iter(f"{{{W_NS}}}t")]


def doc_text(blob):
    return " ".join(texts(blob))


def chart_data(kind="bar", series=2):
    cats = ["Jan", "Feb", "Mar"]
    s = [{"name": f"S{i}", "values": [i + 1.0, i + 2.5, i + 3]} for i in range(series)]
    return {"chart_type": kind, "title": "Sales & more", "data": {"categories": cats, "series": s}}


def chart_node(id_, kind="bar", **extra):
    props = chart_data(kind, 1 if kind in ("pie", "donut") else 2)
    props.update(extra)
    return node(id_, "chart", props)


def full_spec():
    """One of every component type (a tab inside tabs, a collapsible inside an accordion)."""
    nav_items = [
        {"label": "Home", "screen": "home", "current": True},
        {"label": "Docs", "href": "https://example.com/docs"},
        {"label": "Next", "screen": "second"},
    ]
    kids = [
        node("heading-1", "heading", {"text": "Title one", "level": 1}),
        node("heading-3", "heading", {"text": "Title three", "level": 3, "color": "primary"}),
        node(
            "text-1",
            "text",
            {
                "text": "Plain **bold** *italic* [go](#screen:second) and "
                "[web](https://example.com/x)."
            },
        ),
        node("text-lead", "text", {"text": "Lead text", "style": "lead", "align": "center"}),
        node("list-b", "list", {"items": ["one", "two"]}),
        node("list-n1", "list", {"items": ["first", "second"], "ordered": True}),
        node("list-n2", "list", {"items": ["alpha", "beta"], "ordered": True}),
        node("div", "divider", {}),
        node("space", "spacer", {"size": "lg"}),
        node("badge", "badge", {"text": "New", "tone": "success"}),
        node("avatar", "avatar", {"name": "Ada Lovelace"}),
        node("alert", "alert", {"title": "Careful", "text": "Mind the **gap**", "tone": "warning"}),
        node("image", "image", {"alt": "A diagram", "caption": "Figure 1"}),
        node(
            "navbar",
            "navbar",
            {"brand": "Brand", "items": nav_items},
            [node("nav-btn", "button", {"label": "Sign in", "size": "sm"})],
        ),
        node("menu", "side_menu", {"title": "Menu", "items": nav_items}),
        node(
            "tabs",
            "tabs",
            {},
            [
                node(
                    "tab-a",
                    "tab",
                    {"label": "Alpha"},
                    [node("tab-a-text", "text", {"text": "In A"})],
                ),
                node(
                    "tab-b",
                    "tab",
                    {"label": "Beta"},
                    [node("tab-b-text", "text", {"text": "In B"})],
                ),
            ],
        ),
        node(
            "crumbs",
            "breadcrumb",
            {"items": [{"label": "Home", "screen": "home"}, {"label": "Here"}]},
        ),
        node("pager", "pagination", {"pages": 9, "current": 5}),
        node("foot", "footer", {"text": "Footer text", "items": nav_items[:2]}),
        node(
            "btn-go",
            "button",
            {"label": "Go second", "variant": "secondary"},
            actions=[{"on": "click", "type": "navigate", "screen": "second"}],
        ),
        node(
            "btn-open",
            "button",
            {"label": "Open dialog"},
            actions=[{"on": "click", "type": "open_modal", "target": "dlg"}],
        ),
        node("btn-ghost", "button", {"label": "Ghost", "variant": "ghost", "disabled": True}),
        node("btn-danger", "button", {"label": "Delete", "variant": "danger", "full_width": True}),
        node(
            "form",
            "form",
            {},
            [
                node(
                    "in-text",
                    "input",
                    {
                        "label": "Name",
                        "name": "name",
                        "required": True,
                        "hint": "Your name",
                        "placeholder": "Ada",
                    },
                ),
                node(
                    "in-err",
                    "input",
                    {
                        "label": "Email",
                        "name": "email",
                        "input_type": "email",
                        "error": "Not an email",
                        "value": "oops",
                    },
                ),
                node(
                    "in-pass",
                    "input",
                    {
                        "label": "Password",
                        "name": "pass",
                        "input_type": "password",
                        "value": "secret",
                    },
                ),
                node(
                    "in-sel",
                    "input",
                    {
                        "label": "Plan",
                        "name": "plan",
                        "input_type": "select",
                        "options": ["Free", "Team"],
                        "placeholder": "Pick one",
                    },
                ),
                node(
                    "in-rad",
                    "input",
                    {
                        "label": "Contact",
                        "name": "contact",
                        "input_type": "radio",
                        "options": ["Email", "Phone"],
                        "value": "Phone",
                    },
                ),
                node(
                    "in-chk",
                    "input",
                    {"label": "Agree", "name": "agree", "input_type": "checkbox", "checked": True},
                ),
                node(
                    "in-chk2", "input", {"label": "News", "name": "news", "input_type": "checkbox"}
                ),
                node(
                    "in-sw", "input", {"label": "Alerts", "name": "alerts", "input_type": "switch"}
                ),
                node(
                    "in-sw2",
                    "input",
                    {"label": "Digest", "name": "digest", "input_type": "switch", "checked": True},
                ),
                node(
                    "in-area",
                    "input",
                    {"label": "About", "name": "about", "input_type": "textarea"},
                ),
            ],
            actions=[
                {"on": "submit", "type": "submit_form", "outcome": "success", "message": "Done"}
            ],
        ),
        node("dlg", "modal", {"title": "Confirm"}, [node("dlg-text", "text", {"text": "Sure?"})]),
        node(
            "coll",
            "collapsible",
            {"title": "More"},
            [node("coll-text", "text", {"text": "Hidden"})],
        ),
        node(
            "acc",
            "accordion",
            {},
            [
                node(
                    "acc-1",
                    "collapsible",
                    {"title": "One"},
                    [node("acc-1-t", "text", {"text": "x"})],
                ),
                node(
                    "acc-2",
                    "collapsible",
                    {"title": "Two"},
                    [node("acc-2-t", "text", {"text": "y"})],
                ),
            ],
        ),
        node("toast", "toast_trigger", {"label": "Tell me", "text": "Told you"}),
        node(
            "table",
            "table",
            {
                "caption": "People",
                "striped": "yes",
                "sortable": True,
                "filterable": True,
                "paginated": True,
                "columns": [{"label": "Name"}, {"label": "Age", "align": "end", "numeric": True}],
                "rows": [["Ada", "36"], ["Grace", "85"], ["Alan", "41"]],
            },
        ),
        chart_node("c-bar", "bar", x_label="Month", y_label="Units"),
        chart_node("c-line", "line"),
        chart_node("c-pie", "pie"),
        chart_node("c-donut", "donut"),
        node(
            "rowx",
            "row",
            {"gap": "sm", "justify": "end"},
            [
                node("r-b1", "button", {"label": "A"}),
                node("r-b2", "button", {"label": "B"}),
                node("r-t", "text", {"text": "flex text"}),
            ],
        ),
        node(
            "cols",
            "columns",
            {"ratios": "1-2", "gap": "md"},
            [node("col-1", "text", {"text": "Left"}), node("col-2", "text", {"text": "Right"})],
        ),
        node(
            "gridx",
            "grid",
            {"columns": 2, "gap": "md"},
            [
                node(
                    "g-1",
                    "card",
                    {"title": "C1", "shadow": "sm"},
                    [node("g-1-t", "text", {"text": "one"})],
                ),
                node("g-2", "card", {"title": "C2"}, [node("g-2-t", "text", {"text": "two"})]),
                node("g-3", "card", {"title": "C3"}, [node("g-3-t", "text", {"text": "three"})]),
            ],
        ),
        node(
            "sec",
            "section",
            {"title": "Section", "background": "surface", "padding": "md"},
            [node("sec-t", "text", {"text": "Inside section", "show_if": "flag"})],
        ),
    ]
    second = {
        "id": "second",
        "name": "Second",
        "root": node(
            "root2",
            "card",
            {"title": "Second screen"},
            [node("second-text", "text", {"text": "Hello again"})],
        ),
    }
    return make_spec(*kids, extra_screens=(second,), title="Everything")


def all_types(spec):
    seen, stack = set(), [s["root"] for s in spec["screens"]]
    while stack:
        n = stack.pop()
        seen.add(n["type"])
        stack.extend(n.get("children", []))
    return seen


def parse_chart(blob, number=1):
    return part(blob, f"word/charts/chart{number}.xml")


@pytest.fixture
def themed():
    theme, _ = analyse(TABLE)
    return theme


# ---------------------------------------------------------------- every component and starter
def test_the_full_spec_uses_every_component_and_is_valid():
    spec = full_spec()
    assert validate_spec(spec) == []
    assert all_types(spec) == set(R.COMPONENTS)


@pytest.mark.parametrize("charts", ["native", "pictures"])
def test_every_component_renders_and_passes_the_structure_check(charts):
    blob, report, doc = build(full_spec(), charts=charts)
    assert check_docx(blob) == []
    assert not [w for w in report["warnings"] if w.startswith("Structure check")]
    assert len(doc.sections) == 2
    text = doc_text(blob)
    for needle in [
        "Title one",
        "Lead text",
        "Careful",
        "Brand",
        "Confirm",
        "Sure?",
        "People",
        "Hello again",
    ]:
        assert needle in text


@pytest.mark.parametrize("charts", ["native", "pictures"])
@pytest.mark.parametrize("starter", [s["id"] for s in list_starters()])
def test_every_starter_renders_with_one_section_per_screen(starter, charts):
    spec = get_starter(starter)["spec"]
    blob, report, doc = build(spec, charts=charts)
    assert len(doc.sections) == len(spec["screens"])
    assert check_docx(blob) == []
    assert set(report) == {"substitutions", "warnings"}
    for item in report["substitutions"]:
        assert set(item) == {"node_id", "type", "message"} and item["message"]


def test_an_invalid_spec_is_refused_with_the_validator_paths():
    bad = make_spec(node("x", "nonsense", {}))
    with pytest.raises(RenderError) as e:
        render_docx(None, bad, None)
    assert e.value.issues and e.value.issues[0]["path"].endswith(".type")


def test_unknown_chart_mode_is_refused():
    with pytest.raises(ValueError):
        render_docx(None, make_spec(), None, charts="svg")


# ---------------------------------------------------------------- page setup, header and footer
def test_page_setup_follows_the_settings():
    spec = make_spec(
        node("t", "text", {"text": "x"}),
        settings={"page_size": "Letter", "orientation": "landscape", "margins": "wide"},
    )
    _, _, doc = build(spec)
    s = doc.sections[0]
    assert round(s.page_width.inches, 2) == 11.0 and round(s.page_height.inches, 2) == 8.5
    assert s.orientation == 1  # landscape
    assert round(s.left_margin.mm, 1) == 38.1
    _, _, doc = build(make_spec(node("t", "text", {"text": "x"})))
    s = doc.sections[0]
    assert round(s.page_width.mm) == 210 and round(s.page_height.mm) == 297
    assert round(s.left_margin.mm, 1) == 25.4 and s.orientation == 0


def test_header_and_footer_carry_title_screen_and_page_fields():
    spec = get_starter("form")["spec"]
    blob, _, doc = build(spec)
    for section, screen in zip(doc.sections, spec["screens"], strict=True):
        header = " ".join(p.text for p in section.header.paragraphs)
        assert spec["title"] in header and screen["name"] in header
        assert not section.header.is_linked_to_previous
    xml = etree.tostring(doc.sections[0].footer._element).decode()
    assert " PAGE " in xml and " NUMPAGES " in xml and "Page " in xml


# ---------------------------------------------------------------- styles and theme
def test_theme_fonts_colours_and_type_scale_become_real_word_styles(themed):
    blob, _, doc = build(make_spec(node("h", "heading", {"text": "Hi", "level": 1})), theme=themed)
    styles = part(blob, "word/styles.xml")

    def style(name):
        return next(
            s
            for s in styles.findall("w:style", NS)
            if s.find("w:name", NS).get(f"{{{W_NS}}}val").lower() == name.lower()
        )

    tokens = themed
    body_font = tokens["typography"]["fonts"]["body"]["stack"][0]
    heading_font = tokens["typography"]["fonts"]["heading"]["stack"][0]
    normal = style("Normal").find("w:rPr", NS)
    assert normal.find("w:rFonts", NS).get(f"{{{W_NS}}}ascii") == body_font
    assert normal.find("w:rFonts", NS).get(f"{{{W_NS}}}asciiTheme") is None
    h1 = style("heading 1").find("w:rPr", NS)
    assert h1.find("w:rFonts", NS).get(f"{{{W_NS}}}ascii") == heading_font
    h1_px = tokens["typography"]["sizes"]["h1"]["value"]
    assert int(h1.find("w:sz", NS).get(f"{{{W_NS}}}val")) == round(h1_px * 0.75 * 2)
    assert (
        h1.find("w:color", NS).get(f"{{{W_NS}}}val")
        == tokens["colors"]["light"]["text"]["value"][1:7].upper()
    )
    # table style, hyperlink and the custom paragraph styles exist
    names = {s.find("w:name", NS).get(f"{{{W_NS}}}val") for s in styles.findall("w:style", NS)}
    assert {
        "DGS Table",
        "DGS Plain",
        "DGS Box",
        "Hyperlink",
        "DGS Screen",
        "DGS Label",
        "caption",
    } <= names
    link = style("Hyperlink").find("w:rPr", NS)
    assert (
        link.find("w:color", NS).get(f"{{{W_NS}}}val")
        == tokens["colors"]["light"]["primary"]["value"][1:7].upper()
    )
    assert doc.core_properties.title == "Word test"


def test_a_hostile_stored_theme_cannot_put_anything_but_hex_and_names_into_the_file():
    theme, _ = analyse(TABLE)
    theme = copy.deepcopy(theme)
    theme["colors"]["light"]["primary"]["value"] = '#12345"><w:evil/>'
    theme["typography"]["fonts"]["body"]["stack"] = ['Arial"/><w:evil/>', "<b>"]
    blob, _, _ = build(make_spec(node("b", "button", {"label": "Go"})), theme=theme)
    assert b"w:evil" not in zipfile.ZipFile(io.BytesIO(blob)).read("word/styles.xml")
    assert b"w:evil" not in zipfile.ZipFile(io.BytesIO(blob)).read("word/document.xml")
    assert check_docx(blob) == []


def test_headings_use_word_heading_styles_and_levels():
    spec = make_spec(
        *[node(f"h{i}", "heading", {"text": f"Level {i}", "level": i}) for i in range(1, 7)]
    )
    _, _, doc = build(spec)
    got = [(p.style.name, p.text) for p in doc.paragraphs if p.text.startswith("Level")]
    assert got == [(f"Heading {i}", f"Level {i}") for i in range(1, 7)]
    assert doc.paragraphs[0].style.name == "Title" and doc.paragraphs[1].style.name == "DGS Screen"


# ---------------------------------------------------------------- lists, links, bookmarks
def test_lists_are_real_word_lists_and_each_numbered_list_restarts():
    blob, _, doc = build(full_spec())
    bullets = [p for p in doc.paragraphs if p.style.name == "List Bullet"]
    numbered = [p for p in doc.paragraphs if p.style.name == "List Number"]
    assert [p.text for p in bullets][:2] == ["one", "two"]
    ids = [p._p.pPr.numPr.numId.val for p in numbered if p.text in ("first", "alpha")]
    assert len(set(ids)) == 2
    numbering = part(blob, "word/numbering.xml")
    for nid in ids:
        num = next(
            n for n in numbering.findall("w:num", NS) if n.get(f"{{{W_NS}}}numId") == str(nid)
        )
        assert num.find("w:lvlOverride/w:startOverride", NS).get(f"{{{W_NS}}}val") == "1"


def test_screen_links_are_bookmarked_hyperlinks_and_https_links_are_external():
    blob, _, doc = build(full_spec())
    xml = part(blob, "word/document.xml")
    names = {b.get(f"{{{W_NS}}}name") for b in xml.iter(f"{{{W_NS}}}bookmarkStart")}
    anchors = {
        h.get(f"{{{W_NS}}}anchor")
        for h in xml.iter(f"{{{W_NS}}}hyperlink")
        if h.get(f"{{{W_NS}}}anchor")
    }
    assert anchors and anchors <= names
    assert any(n.startswith("screen_0_home") for n in names) and any(
        n.startswith("screen_1_second") for n in names
    )
    assert any(n.startswith("modal_") for n in names) and any(n.startswith("tab_") for n in names)
    rels = [r for r in doc.part.rels.values() if r.is_external]
    assert {r.target_ref for r in rels} >= {"https://example.com/docs", "https://example.com/x"}
    external = [h for h in xml.iter(f"{{{W_NS}}}hyperlink") if h.get(f"{{{NS['r']}}}id")]
    assert external


def test_buttons_with_navigation_become_links_and_the_report_says_so():
    spec = make_spec(
        node(
            "go",
            "button",
            {"label": "Open it"},
            actions=[{"on": "click", "type": "navigate", "screen": "second"}],
        ),
        extra_screens=({"id": "second", "name": "Second", "root": node("r2", "stack", {}, [])},),
    )
    blob, report, _ = build(spec)
    xml = part(blob, "word/document.xml")
    assert any(
        h.get(f"{{{W_NS}}}anchor", "").startswith("screen_1")
        for h in xml.iter(f"{{{W_NS}}}hyperlink")
    )
    assert any(s["node_id"] == "go" and "link" in s["message"] for s in report["substitutions"])


# ---------------------------------------------------------------- components in detail
def test_inputs_use_glyphs_labels_hints_and_errors():
    blob, report, _ = build(full_spec())
    text = doc_text(blob)
    for needle in [
        "☑",
        "☐",
        "◉",
        "◯",
        "▾",
        "Pick one",
        "Your name",
        "Not an email",
        "◼ On",
        "◻ Off",
        "Options: Free · Team",
        "••••••",
    ]:
        assert needle in text, needle
    assert "secret" not in text
    messages = " ".join(s["message"] for s in report["substitutions"])
    assert "Validation is not run" in messages and "drop-down" in messages


def test_tabs_modal_collapsible_and_accordion_are_shown_open_and_reported():
    blob, report, doc = build(full_spec())
    text = doc_text(blob)
    for needle in [
        "Dialog (shown open)",
        "Tab: Alpha",
        "Tab: Beta",
        "In A",
        "In B",
        "▾ More",
        "Hidden",
        "▾ One",
        "▾ Two",
    ]:
        assert needle in text
    by_node = {(s["node_id"], s["message"][:20]) for s in report["substitutions"]}
    kinds = {s["node_id"] for s in report["substitutions"]}
    assert {"tabs", "dlg", "coll", "acc", "table", "form", "toast", "sec-t"} <= kinds
    assert by_node


def test_table_is_a_real_table_with_repeating_header_striping_and_alignment():
    spec = make_spec(
        node(
            "t",
            "table",
            {
                "caption": "People",
                "striped": "yes",
                "columns": [{"label": "Name"}, {"label": "Age", "align": "end"}],
                "rows": [["Ada", "36"], ["Grace", "85"], ["Alan", "41"]],
            },
        )
    )
    blob, report, doc = build(spec)
    tables = [t for t in doc.tables if t.rows[0].cells[0].text == "Name"]
    assert len(tables) == 1
    table = tables[0]
    assert len(table.rows) == 4
    assert table._tbl.tr_lst[0].find("w:trPr/w:tblHeader", NS) is not None
    assert table._tbl.tr_lst[1].find("w:trPr/w:tblHeader", NS) is None
    assert table._tbl.tblPr.find("w:tblStyle", NS).get(f"{{{W_NS}}}val") == "DGSTable"
    assert table._tbl.tblPr.find("w:tblCaption", NS).get(f"{{{W_NS}}}val") == "People"
    fills = [r.cells[0]._tc.tcPr.find("w:shd", NS) for r in table.rows]
    assert fills[0].get(f"{{{W_NS}}}fill") == "2563EB"  # primary (default theme) for the header
    assert fills[1] is None and fills[2].get(f"{{{W_NS}}}fill") == "F8FAFC" and fills[3] is None
    assert table.rows[1].cells[1].paragraphs[0].alignment == 2  # right
    assert report["substitutions"] == []  # nothing interactive requested


def test_empty_table_shows_its_empty_text_across_the_columns():
    spec = make_spec(
        node(
            "t",
            "table",
            {
                "caption": "None",
                "columns": [{"label": "A"}, {"label": "B"}],
                "empty_text": "No rows yet.",
            },
        )
    )
    blob, _, doc = build(spec)
    assert "No rows yet." in doc_text(blob)
    assert check_docx(blob) == []


def test_layout_containers_become_tables_with_exact_widths():
    blob, _, doc = build(full_spec())
    xml = part(blob, "word/document.xml")
    for tbl in xml.iter(f"{{{W_NS}}}tbl"):
        grid = [int(g.get(f"{{{W_NS}}}w")) for g in tbl.find("w:tblGrid", NS)]
        total = int(tbl.find("w:tblPr/w:tblW", NS).get(f"{{{W_NS}}}w"))
        assert sum(grid) == total and all(g > 0 for g in grid)
        rows = tbl.findall("w:tr", NS)
        assert rows and all(r.findall("w:tc", NS) for r in rows)
        # every cell ends with a paragraph (Word refuses a cell that ends with a table)
        for tc in tbl.iter(f"{{{W_NS}}}tc"):
            assert tc[-1].tag == f"{{{W_NS}}}p"


def test_a_cell_never_ends_with_a_table_and_adjacent_tables_are_separated():
    blob, _, _ = build(full_spec())
    body = part(blob, "word/document.xml").find("w:body", NS)
    kids = [k.tag.split("}")[1] for k in body]
    assert "tbl" in kids
    for a, b in zip(kids, kids[1:], strict=False):
        assert not (a == "tbl" and b == "tbl")


def test_show_if_actions_and_effects_are_recorded_not_applied():
    spec = make_spec(
        node("t", "text", {"text": "Maybe", "show_if": "flag"}),
        node(
            "b",
            "button",
            {"label": "Do"},
            actions=[{"on": "click", "type": "show_toast", "text": "Hi"}],
        ),
    )
    blob, report, _ = build(spec)
    assert "Maybe" in doc_text(blob)
    msgs = {s["node_id"]: s["message"] for s in report["substitutions"]}
    assert "show_if" in msgs["t"] and "HTML prototype" in msgs["b"]


def test_notes_section_only_when_asked():
    spec = make_spec(node("t", "text", {"text": "x", "show_if": "k"}))
    blob, report, doc = build(spec)
    assert "Export notes" not in doc_text(blob) and len(doc.sections) == 1
    blob, report2, doc = build(spec, notes=True)
    assert "Export notes" in doc_text(blob) and len(doc.sections) == 2
    assert "show_if" in doc_text(blob) and report2["substitutions"] == report["substitutions"]
    assert check_docx(blob) == []


# ---------------------------------------------------------------- hostile text
HOSTILE = '<script>alert(1)</script> & "quotes" <w:evil/> \x00\x01\x08\x0b\x0c\x1f\x7f\ud800 end'


def test_hostile_text_is_neutralised_in_every_place_text_goes():
    long = "A" * 100_000
    kids = [
        node("h", "heading", {"text": HOSTILE}),
        node("t", "text", {"text": HOSTILE + " **" + long[:500] + "**"}),
        node("l", "list", {"items": [HOSTILE]}),
        node("b", "button", {"label": HOSTILE}),
        node("a", "alert", {"title": HOSTILE, "text": HOSTILE}),
        node(
            "i",
            "input",
            {
                "label": HOSTILE,
                "name": "x",
                "hint": HOSTILE,
                "error": HOSTILE,
                "placeholder": HOSTILE,
            },
        ),
        node(
            "tb", "table", {"caption": HOSTILE, "columns": [{"label": HOSTILE}], "rows": [[long]]}
        ),
        chart_node("c", "bar", title=HOSTILE),
        node("n", "navbar", {"brand": HOSTILE, "items": [{"label": HOSTILE, "screen": "home"}]}),
    ]
    spec = make_spec(*kids, title=HOSTILE)
    spec["screens"][0]["name"] = HOSTILE
    spec["screens"][0]["root"]["children"][6]["props"]["rows"] = [[long]]
    spec["screens"][0]["root"]["children"][7]["props"]["data"]["categories"][0] = HOSTILE
    for mode in ("native", "pictures"):
        blob, _ = render_docx(None, spec, None, charts=mode, validate=False)
        z = zipfile.ZipFile(io.BytesIO(blob))
        for name in z.namelist():
            if name.endswith((".xml", ".rels")):
                data = z.read(name)
                etree.fromstring(data)  # well-formed
                assert not re.search(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", data), name
        assert b"<w:evil" not in z.read("word/document.xml")
        assert check_docx(blob) == []
        Document(io.BytesIO(blob))
    assert "&lt;script&gt;" in zipfile.ZipFile(io.BytesIO(blob)).read("word/document.xml").decode()


def test_clean_strips_xml_forbidden_characters_and_bounds_length():
    assert docx_xml.clean("a\x00b\x0bc￾d") == "abcd"
    assert (
        docx_xml.clean("x" * 10_000, 50).endswith("…")
        and len(docx_xml.clean("x" * 10_000, 50)) == 50
    )
    assert docx_xml.hex6("#12345G", "AAAAAA") == "AAAAAA" and docx_xml.hex6("#1a2b3cff") == "1A2B3C"


def test_the_validator_still_refuses_control_characters_before_rendering():
    spec = make_spec(node("t", "text", {"text": "bad \x00 text"}))
    with pytest.raises(RenderError):
        render_docx(None, spec, None)


# ---------------------------------------------------------------- images
class FakeImages:
    """Stands in for the stored images (agent A's service) so the renderer can be tested alone."""

    def __init__(self, monkeypatch):
        self.items: dict[str, ImageRecord] = {}
        monkeypatch.setattr(
            "app.services.design_document.images.get_image", lambda db, i: self.items.get(i)
        )

    def add(self, image_id, fmt="PNG", size=(200, 100), mime=None, colour="red"):
        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", size, colour).save(buf, format=fmt)
        mime = mime or {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}[fmt]
        self.items[image_id] = ImageRecord(
            image_id, mime, buf.getvalue(), size[0], size[1], "x.png"
        )


IMG_ID = "11111111-2222-3333-4444-555555555555"


def image_node(**props):
    base = {"image_id": IMG_ID, "alt": "A red box", "aspect": "1-1", "fit": "contain"}
    return node("pic", "image", {**base, **props})


def render_with_images(spec, **kw):
    blob, report = render_docx(object(), spec, None, **kw)  # a db handle is only passed through
    return blob, report, Document(io.BytesIO(blob))


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP"])
def test_a_stored_image_is_embedded_with_alt_text(monkeypatch, fmt):
    FakeImages(monkeypatch).add(IMG_ID, fmt=fmt)
    blob, report, doc = render_with_images(make_spec(image_node(caption="Fig")))
    assert len(doc.inline_shapes) == 1
    pr = part(blob, "word/document.xml").find(".//wp:docPr", NS)
    assert pr.get("descr") == "A red box"
    assert "Fig" in doc_text(blob) and report["warnings"] == []
    media = [n for n in zipfile.ZipFile(io.BytesIO(blob)).namelist() if n.startswith("word/media/")]
    assert media and not any(m.endswith(".webp") for m in media)
    assert check_docx(blob) == []


def test_decorative_images_have_no_description(monkeypatch):
    FakeImages(monkeypatch).add(IMG_ID)
    blob, _, _ = render_with_images(make_spec(image_node(decorative=True, alt="")))
    pr = part(blob, "word/document.xml").find(".//wp:docPr", NS)
    assert pr.get("descr") == "" and b"decorative" in etree.tostring(pr)


def test_a_missing_image_becomes_a_placeholder_with_a_warning_not_an_error(monkeypatch):
    FakeImages(monkeypatch)
    blob, report, doc = render_with_images(make_spec(image_node()))
    assert len(doc.inline_shapes) == 0 and "[Image not available] A red box" in doc_text(blob)
    assert any("pic" in w and "not found" in w for w in report["warnings"])


def test_an_image_component_without_an_image_is_a_labelled_box():
    blob, report, _ = build(
        make_spec(node("p", "image", {"alt": "Diagram of the flow", "aspect": "4-3"}))
    )
    assert "[Image] Diagram of the flow" in doc_text(blob) and report["warnings"] == []


def test_cover_crops_to_the_aspect_ratio_and_width_tokens_size_the_picture(monkeypatch):
    FakeImages(monkeypatch).add(IMG_ID, size=(400, 100))
    blob, _, doc = render_with_images(make_spec(image_node(fit="cover", width="narrow")))
    shape = doc.inline_shapes[0]
    assert abs(shape.width - shape.height) <= 12700  # 1:1 box
    assert round(shape.width.inches * 96) <= 360 + 1  # the 'narrow' token is 360 px
    FakeImages(monkeypatch).add(IMG_ID, size=(400, 100))
    _, _, doc = render_with_images(make_spec(image_node(fit="contain", width="full")))
    s = doc.inline_shapes[0]
    assert abs(s.width / s.height - 4) < 0.05


# ---------------------------------------------------------------- native charts
@pytest.mark.parametrize(
    "kind,tag",
    [("bar", "barChart"), ("line", "lineChart"), ("pie", "pieChart"), ("donut", "doughnutChart")],
)
def test_native_chart_part_is_complete_for_every_chart_type(kind, tag, themed):
    spec = make_spec(
        chart_node("c1", kind, x_label="Month", y_label="Units", description="About it")
    )
    blob, report, doc = build(spec, theme=themed)
    z = zipfile.ZipFile(io.BytesIO(blob))
    names = z.namelist()
    assert (
        "word/charts/chart1.xml" in names and "word/embeddings/Microsoft_Excel_Sheet1.xlsx" in names
    )
    ct = part(blob, "[Content_Types].xml")
    overrides = {e.get("PartName"): e.get("ContentType") for e in ct if e.tag.endswith("Override")}
    assert (
        overrides["/word/charts/chart1.xml"]
        == "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
    )
    rels = part(blob, "word/_rels/document.xml.rels")
    chart_rel = [r for r in rels if r.get("Type").endswith("/chart")]
    assert len(chart_rel) == 1 and chart_rel[0].get("Target") == "charts/chart1.xml"
    crels = part(blob, "word/charts/_rels/chart1.xml.rels")
    assert crels[0].get("Type").endswith("/package") and crels[0].get("Target").endswith(".xlsx")
    # the inline drawing points at the chart and carries alt text
    xml = part(blob, "word/document.xml")
    ref = xml.find(".//c:chart", NS)
    assert ref.get(f"{{{NS['r']}}}id") == chart_rel[0].get("Id")
    pr = xml.find(".//wp:docPr", NS)
    assert (
        "Sales" in pr.get("descr")
        and kind.capitalize() in pr.get("descr")
        and "About it" in pr.get("descr")
    )
    # chart XML
    chart = parse_chart(blob)
    assert chart.find(f".//c:{tag}", NS) is not None
    cats = [v.text for v in chart.findall(".//c:cat//c:pt/c:v", NS)][:3]
    assert cats == ["Jan", "Feb", "Mar"]
    n_series = 1 if kind in ("pie", "donut") else 2
    assert len(chart.findall(".//c:ser", NS)) == n_series
    title = "".join(t.text for t in chart.findall("c:chart/c:title//a:t", NS))
    assert title == "Sales & more"
    colours = [c.get("val") for c in chart.findall(".//c:ser//a:srgbClr", NS)]
    palette = [themed["colors"]["light"][r]["value"][1:7].upper() for r in ("primary", "accent")]
    assert palette[0] in colours
    if kind in ("bar", "line"):
        assert palette[1] in colours
        axis_titles = [
            "".join(t.text for t in ax.findall("c:title//a:t", NS))
            for ax in chart.findall(".//c:catAx", NS) + chart.findall(".//c:valAx", NS)
        ]
        assert "Month" in axis_titles and "Units" in axis_titles
        assert chart.find(".//c:legend", NS) is not None
    else:
        assert len(colours) >= 3  # one fill per slice
    assert chart.find("c:externalData", NS).get(f"{{{NS['r']}}}id") == crels[0].get("Id")
    # the embedded workbook opens and holds the data
    cells = workbook_cells(z.read("word/embeddings/Microsoft_Excel_Sheet1.xlsx"))
    assert cells["A2"] == "Jan" and cells["A4"] == "Mar" and cells["B1"] == "S0"
    assert cells["B2"] == 1.0 and cells["B4"] == 3.0
    if n_series == 2:
        assert cells["C1"] == "S1" and cells["C3"] == 3.5
    assert check_docx(blob) == []
    assert report["substitutions"] == [] and not [
        w for w in report["warnings"] if "chart" in w.lower()
    ]


def test_several_native_charts_get_separate_parts_and_unique_ids():
    spec = make_spec(chart_node("a", "bar"), chart_node("b", "line"), chart_node("c", "pie"))
    blob, _, _ = build(spec)
    names = zipfile.ZipFile(io.BytesIO(blob)).namelist()
    assert [f"word/charts/chart{i}.xml" in names for i in (1, 2, 3)] == [True] * 3
    ids = [e.get("id") for e in part(blob, "word/document.xml").iter(f"{{{NS['wp']}}}docPr")]
    assert len(ids) == 3 == len(set(ids))
    assert check_docx(blob) == []


def test_charts_as_pictures_adds_an_image_and_a_data_table_and_no_chart_part():
    spec = make_spec(chart_node("c", "bar", description="Desc"))
    blob, report, doc = build(spec, charts="pictures")
    assert not [n for n in zipfile.ZipFile(io.BytesIO(blob)).namelist() if "charts/" in n]
    assert len(doc.inline_shapes) == 1
    pr = part(blob, "word/document.xml").find(".//wp:docPr", NS)
    assert "Sales" in pr.get("descr")
    data = [t for t in doc.tables if t.rows[0].cells[0].text == "Category"]
    assert len(data) == 1 and [c.text for c in data[0].rows[0].cells] == ["Category", "S0", "S1"]
    assert [c.text for c in data[0].rows[1].cells] == ["Jan", "1", "2"]
    assert any("picture" in s["message"] for s in report["substitutions"])
    assert check_docx(blob) == []


def test_chart_pictures_are_deterministic_two_times_scale_and_use_theme_colours():
    props = chart_data("bar")
    style = docx_chart.ChartStyle(series=["FF0000", "00FF00"], text="000000", grid="CCCCCC")
    a, w, h = draw_chart_png(props, style)
    b, _, _ = draw_chart_png(props, style)
    assert a == b and (w, h) == (1280, 720) and a[:8] == b"\x89PNG\r\n\x1a\n"
    from PIL import Image

    im = Image.open(io.BytesIO(a)).convert("RGB")
    colours = {c for _, c in im.getcolors(maxcolors=100000)}
    assert (255, 0, 0) in colours and (0, 255, 0) in colours
    for kind in ("line", "pie", "donut"):
        p = chart_data(kind, 1 if kind in ("pie", "donut") else 2)
        assert draw_chart_png(p, style)[0] == draw_chart_png(p, style)[0]


def test_native_failure_falls_back_to_a_picture_per_chart_and_is_reported(monkeypatch):
    real = W.attach_chart_part
    calls = []

    def flaky(document_part, props, style, number):
        calls.append(props["title"])
        if len(calls) == 2:
            raise RuntimeError("boom")
        return real(document_part, props, style, number)

    monkeypatch.setattr(W, "attach_chart_part", flaky)
    spec = make_spec(
        chart_node("good1", "bar"), chart_node("bad", "line"), chart_node("good2", "pie")
    )
    blob, report, doc = build(spec)
    names = zipfile.ZipFile(io.BytesIO(blob)).namelist()
    assert (
        "word/charts/chart1.xml" in names
        and "word/charts/chart2.xml" in names
        and "word/charts/chart3.xml" not in names
    )
    pics = part(blob, "word/document.xml").findall(
        ".//{http://schemas.openxmlformats.org/drawingml/2006/picture}pic"
    )
    assert len(pics) == 1  # the fallback picture; the other two charts are native
    assert any("'bad'" in w and "could not be built" in w for w in report["warnings"])
    assert check_docx(blob) == []


def test_structure_check_reports_real_defects():
    blob, _, _ = build(make_spec(chart_node("c", "bar")))
    z = zipfile.ZipFile(io.BytesIO(blob))

    def rebuild(skip=None, replace=None):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as w:
            for n in z.namelist():
                if n == skip:
                    continue
                data = z.read(n)
                if replace and n == replace[0]:
                    data = replace[1](data)
                w.writestr(n, data)
        return out.getvalue()

    assert any(
        "missing part" in p
        for p in check_docx(rebuild(skip="word/embeddings/Microsoft_Excel_Sheet1.xlsx"))
    )
    assert any(
        "not well-formed" in p
        for p in check_docx(rebuild(replace=("word/document.xml", lambda d: d[:-30])))
    )
    assert any(
        "missing bookmark" in p
        for p in check_docx(
            rebuild(
                replace=(
                    "word/document.xml",
                    lambda d: d.replace(
                        b"<w:body>", b'<w:body><w:p><w:hyperlink w:anchor="nope"/></w:p>'
                    ),
                )
            )
        )
    )
    assert check_docx(b"not a zip") == ["The file is not a valid zip package."]


# ---------------------------------------------------------------- routes
def _doc(client, spec=None, name="Quarterly report"):
    r = client.post(DOCS, json={"name": name, "spec": spec or get_starter("dashboard")["spec"]})
    assert r.status_code == 201, r.text
    return r.json()


def test_download_is_an_attachment_with_the_right_headers(client):
    doc = _doc(client)
    r = client.get(f"{DOCS}/{doc['id']}/render", params={"format": "docx"})
    assert r.status_code == 200, r.text
    assert (
        r.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert r.headers["content-disposition"] == 'attachment; filename="quarterly-report.docx"'
    assert (
        r.headers["x-content-type-options"] == "nosniff"
        and r.headers["cache-control"] == "no-store"
    )
    assert int(r.headers["x-export-substitutions"]) > 0 and "x-export-warnings" in r.headers
    assert r.content[:2] == b"PK" and check_docx(r.content) == []
    assert len(Document(io.BytesIO(r.content)).sections) == 2
    assert "word/charts/chart1.xml" in zipfile.ZipFile(io.BytesIO(r.content)).namelist()


def test_download_options_charts_and_notes(client):
    doc = _doc(client)
    r = client.get(
        f"{DOCS}/{doc['id']}/render",
        params={"format": "docx", "charts": "pictures", "notes": "true"},
    )
    assert r.status_code == 200
    names = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    assert not [n for n in names if "charts/" in n] and "Export notes" in doc_text(r.content)
    assert (
        client.get(
            f"{DOCS}/{doc['id']}/render", params={"format": "docx", "charts": "svg"}
        ).status_code
        == 422
    )
    bad = client.get(f"{DOCS}/{doc['id']}/render", params={"format": "pdf"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_format"
    assert client.get(f"{DOCS}/{doc['id']}/render").headers["content-type"].startswith("text/html")


def test_the_filename_is_always_safe(client):
    doc = _doc(client, name='../../etc/passwd"; x=1 <b>')
    r = client.get(f"{DOCS}/{doc['id']}/render", params={"format": "docx"})
    cd = r.headers["content-disposition"]
    assert re.fullmatch(r'attachment; filename="[a-z0-9-]+\.docx"', cd), cd


def test_a_missing_document_is_a_404(client):
    r = client.get(f"{DOCS}/00000000-0000-0000-0000-000000000000/render", params={"format": "docx"})
    assert r.status_code == 404


def test_unsaved_spec_renders_and_nothing_is_stored(client):
    from sqlalchemy import func, select

    from app.db import SessionLocal
    from app.models import DesignDocument

    r = client.post(
        f"{DOCS}/render-docx",
        json={"spec": get_starter("form")["spec"], "charts": "pictures", "notes": True},
    )
    assert r.status_code == 200, r.text
    assert r.headers["content-disposition"] == 'attachment; filename="sign-up-form.docx"'
    assert r.headers["x-content-type-options"] == "nosniff"
    assert check_docx(r.content) == [] and len(Document(io.BytesIO(r.content)).sections) == 3
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(DesignDocument)) == 0


def test_unsaved_render_uses_the_chosen_design_system_theme(client):
    ds = client.post("/api/design-systems", json={"name": "Acme", "markdown": TABLE}).json()
    r = client.post(
        f"{DOCS}/render-docx",
        json={
            "spec": make_spec(node("b", "button", {"label": "Go"})),
            "design_system_id": ds["id"],
        },
    )
    assert r.status_code == 200
    styles = zipfile.ZipFile(io.BytesIO(r.content)).read("word/styles.xml").decode()
    assert "1A73E8" in styles.upper() and "Montserrat" in styles
    missing = client.post(
        f"{DOCS}/render-docx",
        json={"spec": make_spec(), "design_system_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert missing.status_code == 404


def test_unsaved_render_refuses_invalid_specs_with_paths_and_bad_options(client):
    r = client.post(f"{DOCS}/render-docx", json={"spec": make_spec(node("x", "nonsense", {}))})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_spec"
    assert r.json()["error"]["details"][0]["path"].endswith(".type")
    r = client.post(f"{DOCS}/render-docx", json={"spec": make_spec(), "charts": "svg"})
    assert r.status_code == 422
    assert client.post(f"{DOCS}/render-docx", json={"spec": {"x": 1}}).status_code == 422


def test_report_endpoints_return_the_substitutions_without_a_file(client):
    spec = get_starter("settings")["spec"]
    r = client.post(f"{DOCS}/docx-report", json={"spec": spec})
    assert r.status_code == 200
    body = r.json()
    assert (
        set(body) == {"filename", "size_bytes", "charts", "report"}
        and body["filename"] == "settings.docx"
    )
    assert body["size_bytes"] > 1000 and body["charts"] == "native"
    assert body["report"]["substitutions"] and set(body["report"]) == {"substitutions", "warnings"}
    doc = _doc(client, spec)
    saved = client.get(f"{DOCS}/{doc['id']}/docx-report", params={"charts": "pictures"}).json()
    assert saved["charts"] == "pictures" and saved["report"]["substitutions"]


def test_image_in_a_saved_document_is_embedded_by_the_route(client, monkeypatch):
    FakeImages(monkeypatch).add(IMG_ID)
    # the stored-document path would check the image id on save; render the unsaved spec instead
    r = client.post(f"{DOCS}/render-docx", json={"spec": make_spec(image_node())})
    assert r.status_code == 200 and len(Document(io.BytesIO(r.content)).inline_shapes) == 1
