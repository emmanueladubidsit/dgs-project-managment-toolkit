"""Word renderer (ADR 0017, slice 2c): validated page spec + theme in, a ``.docx`` out.

The page spec is mapped onto native Word structures: real styles for headings, body text and
captions (created from the theme's fonts, colours and type scale), real numbered and bulleted
lists, real tables (the data table repeats its header row), shaded and bordered one-cell tables
for buttons, inputs, alerts, cards and dialogs, tables for columns and navigation, bookmarks and
in-document hyperlinks between screens, a header and footer with page numbers, and one Word
section (a new page) per screen. Charts are native editable chart parts (``docx_chart``) or
pictures (``chart_image``).

Word cannot show hover, collapse, live navigation, filtering, validation, loading or dialogs that
open, so each such component appears in its open or default state and the substitution is added
to the returned report (and, when asked, to an 'Export notes' section at the end).

Safety: the renderer reads nothing but the validated spec, the sanitised theme and, for image
components, stored images by id. Every colour is six hex digits and every font name passes the
theme allow-list; text is stripped of characters XML cannot hold. It never reads files or the
network.

Opening the result in Microsoft Word has NOT been verified (python-docx and the tests' own
structural checks only)."""

import io
import re
from dataclasses import dataclass, field

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from docx.shared import Emu, Mm, Pt, RGBColor
from docx.table import _Cell
from docx.text.paragraph import Paragraph
from sqlalchemy.orm import Session

from app.services.design_document import registry as R
from app.services.design_document.inline import check_link, parse_inline
from app.services.design_document.spec import normalise, validate_spec
from app.services.design_render import docx_xml as X
from app.services.design_render.chart_image import draw_chart_png
from app.services.design_render.docx_chart import (
    ChartStyle,
    attach_chart_part,
    chart_drawing,
)
from app.services.design_render.html import RenderError
from app.services.design_render.tokens import (
    _font_stack,
    _num,
    _on_colour,
    _palette,
    _scale,
    _tok,
    build_tokens,
    default_theme,
)
from app.services.design_system import defaults as d

CHART_MODES = ("native", "pictures")
PX = 0.75  # points per CSS pixel
SERIES_ROLES = ("primary", "accent", "info", "success", "warning", "danger")
ASPECT = {"1-1": 1.0, "4-3": 0.75, "16-9": 0.5625, "3-1": 1 / 3}  # height / width
WIDTH_PX = {"narrow": 360, "medium": 640, "wide": 960}
PAGE_MM = {"A4": (210, 297), "Letter": (215.9, 279.4)}
MARGIN_MM = {"narrow": 12.7, "normal": 25.4, "wide": 38.1}
TWIP_PER_MM = 56.6929
EMU_PER_TWIP = 635
ALIGN = {"start": "left", "left": "left", "center": "center", "end": "right", "right": "right"}
PARA_ALIGN = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
}
TONE_GLYPH = {"info": "ℹ", "success": "✔", "warning": "⚠", "danger": "✖"}
SQUARE_NOTE = (
    "Word cannot draw rounded corners or shadows: buttons, inputs, cards, alerts and dialogs have "
    "square corners, and shadows are shown as a heavier bottom and right edge."
)


def _num_text(v: float) -> str:
    if float(v).is_integer():
        return f"{int(v):,}"
    return f"{v:,.4g}" if abs(v) < 1000 else f"{v:,.0f}"


def _safe_name(value: str, limit: int = 20) -> str:
    return re.sub(r"[^A-Za-z0-9]", "_", value)[:limit]


# ---------------------------------------------------------------- theme values
@dataclass
class Theme:
    c: dict = field(default_factory=dict)  # role -> hex6
    on: dict = field(default_factory=dict)  # role -> hex6 for text on that role
    font: dict = field(default_factory=dict)  # heading | body | mono -> name
    size: dict = field(default_factory=dict)  # style key -> points
    weight: dict = field(default_factory=dict)
    line: dict = field(default_factory=dict)
    space: dict = field(default_factory=dict)  # name -> twips
    bw: dict = field(default_factory=dict)  # thin | medium | thick -> border size (1/8 pt)
    btn_h: int = 600
    btn_px: int = 240
    btn_py: int = 120
    input_h: int = 600
    input_border: str = "CBD5E1"
    modal_w: int = 8400
    striped: bool = False


def theme_values(theme: dict | None) -> Theme:
    """Read every value from the theme through the same sanitising helpers the HTML renderer
    uses; anything unusable falls back to the built-in default."""
    theme = theme if isinstance(theme, dict) else default_theme()
    tk = build_tokens(theme)
    colors = theme.get("colors") if isinstance(theme.get("colors"), dict) else {}
    pal = _palette(colors.get("light"), d.COLOURS_LIGHT)
    t = Theme()
    t.c = {r: X.hex6(pal[r]) for r in d.ROLES}
    t.on = {r: X.hex6(_on_colour(pal[r], pal)) for r in d.ROLES}
    typ = theme.get("typography") if isinstance(theme.get("typography"), dict) else {}
    fonts = typ.get("fonts") if isinstance(typ.get("fonts"), dict) else {}
    for key in ("heading", "body", "mono"):
        _, names = _font_stack(fonts.get(key), key)
        t.font[key] = names[0] if names else d.FONTS[key]["value"]
    for style in d.STYLE_KEYS:
        t.size[style] = _num(_tok(typ.get("sizes"), style), 6, 200, d.SIZES[style]) * PX
        t.weight[style] = int(_num(_tok(typ.get("weights"), style), 100, 900, d.WEIGHTS[style]))
        t.line[style] = float(
            _num(_tok(typ.get("line_heights"), style), 0.8, 3, d.LINE_HEIGHTS[style])
        )
    sp = _scale(theme.get("spacing"), R.SPACE[1:], d.SPACING, "spacing step", [], 0, 256)
    t.space = {"none": 0, **{n: X.twips(v) for n, v in sp.items()}}
    raw_bw = theme.get("border_widths") if isinstance(theme.get("border_widths"), dict) else {}
    for name in ("thin", "medium", "thick"):
        px = _num(_tok(raw_bw, name), 0, 32, d.BORDER_WIDTHS[name])
        t.bw[name] = max(2, min(96, int(round(px * PX * 8)))) if px else 2
    comps = theme.get("components") if isinstance(theme.get("components"), dict) else {}
    btn, inp = comps.get("button") or {}, comps.get("input") or {}
    mod = comps.get("modal") or {}
    t.btn_h = X.twips(_num(_tok(btn, "height"), 16, 120, 40))
    t.btn_px = X.twips(_num(_tok(btn, "padding_x"), 0, 128, 16))
    t.btn_py = X.twips(_num(_tok(btn, "padding_y"), 0, 128, 8))
    t.input_h = X.twips(_num(_tok(inp, "height"), 16, 120, 40))
    t.modal_w = X.twips(_num(_tok(mod, "width"), 200, 2000, 560))
    token = inp.get("border_color") if isinstance(inp, dict) else None
    stated = isinstance(token, dict) and token.get("source") == "stated"
    t.input_border = X.hex6(token.get("value"), t.c["border"]) if stated else t.c["border"]
    t.striped = bool(tk.striped)
    return t


# ---------------------------------------------------------------- context for one container
class Ctx:
    """A place content goes: the document body or one table cell, with its usable width (twips)."""

    def __init__(self, w: "Word", container, width: int, align: str = "left"):
        self.w, self.c, self.width, self.align = w, container, width, align
        self._reuse = None
        self._initial = False
        if isinstance(container, _Cell):
            paras = container.paragraphs
            if len(paras) == 1 and not paras[0].text and not paras[0]._p.xpath(".//w:drawing"):
                self._reuse, self._initial = paras[0], True

    def _last(self):
        if isinstance(self.c, _Cell):
            kids = list(self.c._tc)
            return kids[-1] if kids else None
        body = self.c.element.body
        kids = [k for k in body if k.tag != qn("w:sectPr")]
        return kids[-1] if kids else None

    def p(self, style: str | None = None) -> Paragraph:
        if self._reuse is not None:
            para, self._reuse, self._initial = self._reuse, None, False
            if style:
                para.style = style
            return para
        return self.c.add_paragraph(style=style)

    def table(self, rows: int, cols: int):
        if self._reuse is not None and self._initial:
            self._reuse._p.getparent().remove(self._reuse._p)
            self._reuse = None
        elif self._reuse is not None:  # trailing paragraph of the previous nested table
            X.exact_height(self._reuse, 1)
            self._reuse = None
        elif not isinstance(self.c, _Cell):
            last = self._last()
            if last is not None and last.tag == qn("w:tbl"):
                X.exact_height(self.c.add_paragraph(), 1)  # keeps two tables from merging
        tbl = self.c.add_table(rows, cols)
        if isinstance(self.c, _Cell):
            self._reuse = self.c.paragraphs[-1]
            self._initial = False
        return tbl

    def gap(self, tw: int) -> None:
        """Space after the previous block: more space-after on a paragraph, or a thin spacer."""
        if tw <= 0:
            return
        last = self._last()
        if last is None:
            return
        pt = tw / 20
        if last.tag == qn("w:p"):
            para = Paragraph(last, self.c)
            if self._reuse is not None and self._reuse._p is last:
                X.exact_height(para, pt)
                self._reuse = None
            else:
                cur = para.paragraph_format.space_after
                if cur is None or cur.pt < pt:
                    para.paragraph_format.space_after = Pt(pt)
        else:
            X.exact_height(self.c.add_paragraph(), pt)

    def close(self) -> None:
        """A cell must end with a paragraph; make a trailing one after a table thin."""
        if self._reuse is not None and not self._initial:
            X.exact_height(self._reuse, 1)


# ---------------------------------------------------------------- the renderer
class Word:
    def __init__(
        self, db: Session | None, spec: dict, theme: dict | None, charts: str, notes: bool
    ):
        self.db, self.spec, self.charts, self.notes = db, spec, charts, notes
        self.t = theme_values(theme)
        self.tokens_warnings = build_tokens(theme).warnings
        self.doc = Document()
        self.subs: list[dict] = []
        self._sub_seen: set[tuple] = set()
        self.warnings: list[str] = []
        self._bm_id = 0
        self.chart_n = 0
        self.screen_bm: dict[str, str] = {}
        self.node_bm: dict[str, str] = {}
        self.node_by_id: dict[str, dict] = {}
        self._square = False
        self._images: dict = {}
        self.settings = spec["settings"]
        self.page_w, self.page_h, self.margin = self._page_metrics()
        self.content_w = self.page_w - 2 * self.margin
        self.content_h = self.page_h - 2 * self.margin
        self._prewalk()
        self._build_styles()

    # ------------------------------------------------------------ report helpers
    def sub(self, node: dict | None, message: str) -> None:
        nid = node["id"] if node else "$"
        key = (nid, message)
        if key in self._sub_seen:
            return
        self._sub_seen.add(key)
        self.subs.append(
            {"node_id": nid, "type": node["type"] if node else "document", "message": message}
        )

    def warn(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)

    # ------------------------------------------------------------ setup
    def _page_metrics(self) -> tuple[int, int, int]:
        size = self.settings.get("page_size", "A4")
        w_mm, h_mm = PAGE_MM.get(size, PAGE_MM["A4"])
        if self.settings.get("orientation") == "landscape":
            w_mm, h_mm = h_mm, w_mm
        margin = MARGIN_MM.get(self.settings.get("margins", "normal"), MARGIN_MM["normal"])
        return int(w_mm * TWIP_PER_MM), int(h_mm * TWIP_PER_MM), int(margin * TWIP_PER_MM)

    def _prewalk(self) -> None:
        for i, scr in enumerate(self.spec["screens"]):
            self.screen_bm[scr["id"]] = f"screen_{i}_{_safe_name(scr['id'])}"
        k = 0
        stack = [s["root"] for s in self.spec["screens"]]
        while stack:
            node = stack.pop()
            self.node_by_id[node["id"]] = node
            if node["type"] in ("modal", "tab"):
                k += 1
                self.node_bm[node["id"]] = f"{node['type']}_{k}_{_safe_name(node['id'])}"
            stack.extend(node.get("children", []))

    def _style_font(self, style, font, size_pt, bold, colour, italic=None, line=None):
        style.font.size = Pt(size_pt)
        style.font.bold = bold
        if italic is not None:
            style.font.italic = italic
        style.font.color.rgb = RGBColor.from_string(X.hex6(colour))
        X.set_fonts(style.element.get_or_add_rPr(), font)
        if line:
            style.paragraph_format.line_spacing = line

    def _build_styles(self) -> None:
        t, doc = self.t, self.doc
        styles = doc.styles
        # Document defaults: explicit fonts (the template's theme fonts would override ours).
        defaults = styles.element.find(qn("w:docDefaults"))
        if defaults is not None:
            rpr = defaults.find(qn("w:rPrDefault")).find(qn("w:rPr"))
            if rpr is not None:
                X.set_fonts(rpr, t.font["body"])
                for old in rpr.findall(qn("w:lang")):
                    rpr.remove(old)
                rpr.append(X.el("lang", val="en-GB", eastAsia="en-GB", bidi="ar-SA"))
        body = styles["Normal"]
        self._style_font(
            body, t.font["body"], t.size["body"], False, t.c["text"], line=t.line["body"]
        )
        body.paragraph_format.space_after = Pt(0)
        body.paragraph_format.space_before = Pt(0)
        for n in range(1, 7):
            key = f"h{n}"
            st = styles[f"Heading {n}"]
            self._style_font(
                st,
                t.font["heading"],
                t.size[key],
                t.weight[key] >= 600,
                t.c["text"],
                line=t.line[key],
            )
            st.paragraph_format.space_before = Pt(0)
            st.paragraph_format.space_after = Pt(0)
        title = styles["Title"]
        self._style_font(
            title,
            t.font["heading"],
            t.size["display"],
            t.weight["display"] >= 600,
            t.c["text"],
            line=t.line["display"],
        )
        title.paragraph_format.space_after = Pt(6)
        ppr = title.element.get_or_add_pPr()
        for old in ppr.findall(qn("w:pBdr")):
            ppr.remove(old)
        cap = styles["Caption"]
        self._style_font(
            cap,
            t.font["body"],
            t.size["caption"],
            False,
            t.c["muted_text"],
            italic=False,
            line=t.line["caption"],
        )
        cap.paragraph_format.space_after = Pt(0)
        for name in ("Header", "Footer"):
            st = styles[name]
            self._style_font(st, t.font["body"], t.size["caption"], False, t.c["muted_text"])
            ppr = st.element.get_or_add_pPr()
            for old in ppr.findall(qn("w:tabs")):
                ppr.remove(old)
        for name in ("List Bullet", "List Number"):
            styles[name].paragraph_format.space_after = Pt(0)

        def custom(
            name, size_key, size_scale=1.0, bold=False, colour=None, font="body", based="Normal"
        ):
            st = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            st.base_style = styles[based]
            st.quick_style = True
            self._style_font(
                st,
                t.font[font],
                t.size[size_key] * size_scale,
                bold,
                colour or t.c["text"],
                line=t.line[size_key],
            )
            return st

        custom("DGS Lead", "body", 1.25, colour=t.c["text"])
        custom("DGS Small", "small", colour=t.c["text"])
        custom("DGS Hint", "small", colour=t.c["muted_text"])
        custom("DGS Label", "body", bold=True)
        custom("DGS Cell", "small")
        screen = custom(
            "DGS Screen", "h5", bold=True, colour=t.c["muted_text"], font="heading", based="Normal"
        )
        screen.paragraph_format.space_after = Pt(self.t.space["md"] / 20)
        screen.paragraph_format.keep_with_next = True
        screen.element.get_or_add_pPr().append(X.el("outlineLvl", val=0))
        link = styles.add_style("Hyperlink", WD_STYLE_TYPE.CHARACTER)
        link.font.color.rgb = RGBColor.from_string(t.c["primary"])
        link.font.underline = True
        self._table_styles()

    def _table_styles(self) -> None:
        t = self.t
        border = X.hex6(t.c["border"])
        sz = t.bw["thin"]
        cell_mar = (
            '<w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="100" w:type="dxa"/>'
            '<w:bottom w:w="60" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar>'
        )
        ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        defs = {
            "DGS Table": (
                f'<w:tblBorders><w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{border}"/>'
                f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{border}"/>'
                f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{border}"/></w:tblBorders>'
                + cell_mar,
                '<w:tblStylePr w:type="firstRow"><w:rPr><w:b/><w:color w:val="'
                f'{t.on["primary"]}"/></w:rPr><w:tcPr><w:shd w:val="clear" w:color="auto" '
                f'w:fill="{t.c["primary"]}"/></w:tcPr></w:tblStylePr>'
                '<w:tblStylePr w:type="band2Horz"><w:tcPr><w:shd w:val="clear" w:color="auto" '
                f'w:fill="{t.c["surface"]}"/></w:tcPr></w:tblStylePr>',
            ),
            "DGS Plain": ("", ""),
            "DGS Box": (
                "<w:tblBorders>"
                + "".join(
                    f'<w:{s} w:val="single" w:sz="{sz}" w:space="0" w:color="{border}"/>'
                    for s in ("top", "left", "bottom", "right")
                )
                + "</w:tblBorders>",
                "",
            ),
        }
        for name, (tbl_pr, extra) in defs.items():
            style_id = name.replace(" ", "")
            xml = (
                f'<w:style {ns} w:type="table" w:customStyle="1" w:styleId="{style_id}">'
                f'<w:name w:val="{name}"/><w:basedOn w:val="TableNormal"/><w:uiPriority w:val="59"/>'
                '<w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
                f"<w:tblPr>{tbl_pr}</w:tblPr>{extra}</w:style>"
            )
            self.doc.styles.element.append(parse_xml(xml))

    # ------------------------------------------------------------ small helpers
    def next_bm(self) -> int:
        self._bm_id += 1
        return self._bm_id

    def bookmark(self, par: Paragraph, name: str) -> None:
        X.add_bookmark(par, name, self.next_bm())

    def role(self, name, default="text") -> str:
        return self.t.c.get(name, self.t.c[default])

    def sp(self, name, default="md") -> int:
        return self.t.space.get(name if name in self.t.space else default, 0)

    def set_align(self, par: Paragraph, value: str | None) -> None:
        a = ALIGN.get(value or "start", "left")
        if a != "left":
            par.alignment = PARA_ALIGN[a]

    def run(self, par, text, *, bold=None, italic=None, colour=None, size=None, mono=False):
        r = par.add_run(X.clean(text))
        if bold is not None:
            r.bold = bold
        if italic is not None:
            r.italic = italic
        if colour:
            r.font.color.rgb = RGBColor.from_string(X.hex6(colour))
        if size:
            r.font.size = Pt(size)
        if mono:
            X.set_fonts(r._r.get_or_add_rPr(), self.t.font["mono"])
        return r

    def link_to(self, par, target: tuple[str, str], label, colour=None, size=None, bold=False):
        kind, value = target
        if kind == "screen" and value in self.screen_bm:
            X.add_internal_link(par, self.screen_bm[value], label, colour, size, bold)
        elif kind == "url":
            X.add_external_link(par, self.doc.part, value, label, colour, size, bold)
        else:
            self.run(par, label, bold=bold, colour=colour, size=size)

    def inline(self, par, text, colour=None, size=None, bold_all=False):
        for kind, value, target in parse_inline(X.clean(text)):
            if kind == "link":
                link = check_link(target or "")
                if isinstance(link, str):
                    self.run(par, value, colour=colour, size=size, bold=bold_all or None)
                else:
                    self.link_to(par, link, value, colour, size, bold_all)
            else:
                self.run(
                    par, value, bold=True if kind == "bold" or bold_all else None,
                    italic=True if kind == "italic" else None, colour=colour, size=size,
                )  # fmt: skip

    def nav_item(self, par, item: dict, colour=None, size=None) -> None:
        label = item.get("label", "")
        bold = bool(item.get("current"))
        if item.get("screen"):
            link: object = ("screen", item["screen"])
        elif item.get("href"):
            link = check_link(item["href"])
        else:
            link = ""
        if isinstance(link, tuple):
            self.link_to(
                par, link, label, colour or (self.t.c["primary"] if bold else None), size, bold
            )
        else:
            self.run(par, label, bold=bold or None, colour=colour, size=size)

    def tw(self, text: str, pt: float, bold: bool = False) -> int:
        """Rough text width in twips (no font metrics available): enough to size a button."""
        return int(len(X.clean(text, 200)) * pt * (0.6 if bold else 0.55) * 20)

    def box(
        self, ctx: Ctx, width: int, *, fill=None, border=None, border_sz=None, left=None,
        pad=(0, 0, 0, 0), align="left", height=None, valign=None, shadow=None, style=None,
    ) -> Ctx:  # fmt: skip
        """A one-cell table (the Word way to draw a filled or bordered box); returns the cell."""
        width = max(600, min(width, ctx.width))
        tbl = ctx.table(1, 1)
        X.style_table(tbl, [width], align=align, style=style)
        borders = dict(X.NO_BORDERS)
        if border:
            sz = border_sz or self.t.bw["thin"]
            borders = X.box_borders(border, sz)
            if shadow and shadow != "none":
                heavy = {"sm": 12, "md": 18, "lg": 24}.get(shadow, 12)
                borders["bottom"] = borders["right"] = (border, heavy)
                self._square = True
            if left:
                borders["left"] = (left, self.t.bw["thick"])
        cell = tbl.cell(0, 0)
        X.style_cell(cell, width, fill=fill, borders=borders, margins=pad, valign=valign)
        if height:
            X.row_props(tbl.rows[0], height=height)
        else:
            X.row_props(tbl.rows[0])
        inner = Ctx(self, cell, max(300, width - pad[1] - pad[3]), ctx.align)
        inner.align = "left"
        return inner

    def cells_table(self, ctx, widths, *, rows=1, align="left"):
        tbl = ctx.table(rows, len(widths))
        X.style_table(tbl, widths, align=align, style="DGS Plain")
        for tr in tbl.rows:
            X.row_props(tr)
        return tbl

    def cell_ctx(
        self,
        tbl,
        r,
        c,
        width,
        *,
        margins=(0, 0, 0, 0),
        fill=None,
        borders=None,
        valign="top",
        span=1,
    ):
        cell = tbl.cell(r, c)
        X.style_cell(
            cell,
            width,
            fill=fill,
            borders=borders or X.NO_BORDERS,
            margins=margins,
            valign=valign,
            span=span,
        )
        return Ctx(self, cell, max(300, width - margins[1] - margins[3]))

    # ------------------------------------------------------------ dispatch
    def children(self, ctx: Ctx, node: dict, width: int, gap: int) -> None:
        kids = node.get("children", [])
        for i, kid in enumerate(kids):
            self.node(ctx, kid, width)
            if i < len(kids) - 1:
                ctx.gap(gap)

    def node(self, ctx: Ctx, node: dict, width: int) -> None:
        fn = getattr(self, f"r_{node['type']}", None)
        if fn is None:
            self.warn(f"Component '{node['type']}' ({node['id']}) is not supported in Word.")
            return
        self._common_notes(node)
        fn(ctx, node, width)

    def _common_notes(self, node: dict) -> None:
        props = node.get("props", {})
        if props.get("show_if"):
            self.sub(
                node,
                f"Word cannot show or hide by state; shown always (show_if '{props['show_if']}').",
            )
        for act in node.get("actions", []) or []:
            atype = act.get("type")
            label = R.ACTIONS[atype].label if atype in R.ACTIONS else str(atype)
            if atype == "navigate":
                if node["type"] != "button":
                    self.sub(
                        node,
                        f"'{label}' is not clickable in Word; the target screen is '{act.get('screen')}'.",
                    )
            elif atype == "open_modal":
                if node["type"] != "button":
                    self.sub(
                        node,
                        "Opening a dialog is not available in Word; the dialog is shown open in the document.",
                    )
            elif atype in ("close_modal", "toggle", "switch_tab"):
                if node["type"] != "button":
                    self.sub(node, f"'{label}' is not available in Word.")
            else:
                self.sub(node, f"'{label}' runs only in the HTML prototype.")

    # ------------------------------------------------------------ layout
    def _layout(self, node):
        p = node.get("props", {})
        pad = self.sp(p.get("padding"), "none") if p.get("padding") in R.SPACE else 0
        return p, pad

    def _wrap(self, ctx, node, width, *, border=False, default_pad=0, title=None):
        """Render a container: a box when it needs fill, border, padding or a narrower width;
        otherwise straight into the current place. Returns (ctx, inner width, gap)."""
        p = node.get("props", {})
        pad = self.sp(p["padding"], "none") if p.get("padding") in R.SPACE else default_pad
        fill = self.role(p["background"]) if p.get("background") in R.ROLES else None
        wtok = p.get("width")
        if wtok in WIDTH_PX:
            width = min(width, X.twips(WIDTH_PX[wtok]))
        align = "center" if wtok in WIDTH_PX else "left"
        if p.get("radius") in R.RADIUS and p["radius"] != "none":
            self._square = True
        shadow = p.get("shadow") if p.get("shadow") in R.SHADOW else None
        need = border or fill or pad or wtok in WIDTH_PX or (shadow and shadow != "none")
        if not need:
            return ctx, width, self.sp(p.get("gap"), "md")
        inner = self.box(
            ctx, width, fill=fill, border=self.t.c["border"] if (border or shadow not in (None, "none")) else None,
            pad=(pad, pad, pad, pad), align=align, shadow=shadow,
        )  # fmt: skip
        inner.align = {"start": "left", "center": "center", "end": "right"}.get(
            p.get("align"), "left"
        )
        return inner, inner.width, self.sp(p.get("gap"), "md")

    def _align_scope(self, ctx, props):
        a = props.get("align")
        if a in ("start", "center", "end"):
            ctx.align = {"start": "left", "center": "center", "end": "right"}[a]

    def r_stack(self, ctx, node, width):
        inner, w, gap = self._wrap(ctx, node, width)
        saved = inner.align
        self._align_scope(inner, node.get("props", {}))
        self.children(inner, node, w, gap)
        inner.align = saved
        if inner is not ctx:
            inner.close()

    def r_section(self, ctx, node, width):
        p = node.get("props", {})
        inner, w, gap = self._wrap(ctx, node, width)
        if p.get("title"):
            par = inner.p("Heading 2")
            self.run(par, p["title"])
            inner.gap(self.sp("sm"))
        saved = inner.align
        self._align_scope(inner, p)
        self.children(inner, node, w, gap)
        inner.align = saved
        if inner is not ctx:
            inner.close()

    def r_card(self, ctx, node, width):
        p = node.get("props", {})
        self._square = True
        inner, w, _ = self._wrap(ctx, node, width, border=True, default_pad=self.sp("md"))
        gap = self.sp(p.get("gap"), "sm")
        if p.get("title"):
            par = inner.p("Heading 3")
            self.run(par, p["title"])
            if node.get("children"):
                inner.gap(gap)
        saved = inner.align
        self._align_scope(inner, p)
        self.children(inner, node, w, gap)
        inner.align = saved
        inner.close()

    @staticmethod
    def split(widths: list[int], gap: int) -> tuple[list[int], list[tuple[int, int]]]:
        """Content widths -> (cell widths, (left, right) margins) with ``gap`` between cells."""
        n = len(widths)
        margins = [
            (0 if i == 0 else gap // 2, 0 if i == n - 1 else gap - gap // 2) for i in range(n)
        ]
        return [w + m[0] + m[1] for w, m in zip(widths, margins, strict=True)], margins

    def _natural(self, node: dict, avail: int) -> int | None:
        """Width of a row item that does not stretch (button, badge, avatar), else None."""
        t, p = self.t, node.get("props", {})
        kind = node["type"]
        if kind in ("button", "toast_trigger"):
            if p.get("full_width"):
                return None
            size = p.get("size", "md")
            pt = {"sm": t.size["small"], "md": t.size["body"], "lg": t.size["h6"]}.get(
                size, t.size["body"]
            )
            return min(avail, max(1000, self.tw(p["label"], pt, True) + 2 * t.btn_px + 80))
        if kind == "badge":
            return min(avail, self.tw(p["text"], t.size["small"], False) + 360)
        if kind == "side_menu":
            return min(X.twips(280), avail // 3)
        if kind == "avatar":
            return {"sm": 560, "md": 760, "lg": 1000}.get(p.get("size", "md"), 760)
        return None

    def r_row(self, ctx, node, width):
        p = node.get("props", {})
        inner, w, gap = self._wrap(ctx, node, width)
        kids = node.get("children", [])
        if not kids:
            return
        n = len(kids)
        nat = [self._natural(k, w) for k in kids]
        fixed = sum(x for x in nat if x)
        flex_n = sum(1 for x in nat if not x)
        total_gap = gap * (n - 1)
        if flex_n == 0:
            used = fixed + total_gap
            if used > w:
                scale = (w - total_gap) / max(1, fixed)
                widths = [max(500, int(x * scale)) for x in nat]
            else:
                widths = list(nat)
            justify = p.get("justify", "start")
            align = {"center": "center", "around": "center", "end": "right"}.get(justify, "left")
            if justify == "between" and n > 1:
                gap = max(gap, (w - sum(widths)) // (n - 1))
                align = "left"
        else:
            share = max(1200, (w - fixed - total_gap) // flex_n)
            widths = [x or share for x in nat]
            if sum(widths) + total_gap > w:
                scale = (w - total_gap) / max(1, sum(widths))
                widths = [max(500, int(x * scale)) for x in widths]
            align = "left"
        valign = {"start": "top", "end": "bottom", "stretch": "top"}.get(p.get("align"), "center")
        cell_w, margins = self.split(widths, gap)
        tbl = self.cells_table(inner, cell_w, align=align)
        for i, kid in enumerate(kids):
            left, right = margins[i]
            cctx = self.cell_ctx(tbl, 0, i, cell_w[i], margins=(0, left, 0, right), valign=valign)
            self.node(cctx, kid, cctx.width)
            cctx.close()
        if inner is not ctx:
            inner.close()

    def r_columns(self, ctx, node, width):
        p = node.get("props", {})
        inner, w, gap = self._wrap(ctx, node, width)
        parts = [int(x) for x in str(p.get("ratios", "1-1")).split("-")]
        usable = max(1000, w - gap * (len(parts) - 1))
        shares = [int(usable * x / sum(parts)) for x in parts]
        shares[-1] = usable - sum(shares[:-1])
        cell_w, margins = self.split(shares, gap)
        tbl = self.cells_table(inner, cell_w)
        kids = node.get("children", [])
        for i in range(len(parts)):
            left, right = margins[i]
            cctx = self.cell_ctx(tbl, 0, i, cell_w[i], margins=(0, left, 0, right))
            if i < len(kids):
                self.node(cctx, kids[i], cctx.width)
            cctx.close()
        if inner is not ctx:
            inner.close()

    def r_grid(self, ctx, node, width):
        p = node.get("props", {})
        inner, w, gap = self._wrap(ctx, node, width)
        n = p.get("columns", 3)
        n = n if isinstance(n, int) and 1 <= n <= 6 else 3
        kids = node.get("children", [])
        rows = max(1, -(-len(kids) // n))
        usable = max(1000, w - gap * (n - 1))
        shares = [usable // n] * n
        shares[-1] = usable - sum(shares[:-1])
        cell_w, margins = self.split(shares, gap)
        tbl = self.cells_table(inner, cell_w, rows=rows)
        for r in range(rows):
            for c in range(n):
                i = r * n + c
                left, right = margins[c]
                bottom = gap if r < rows - 1 else 0
                cctx = self.cell_ctx(tbl, r, c, cell_w[c], margins=(0, left, bottom, right))
                if i < len(kids):
                    self.node(cctx, kids[i], cctx.width)
                cctx.close()
        if inner is not ctx:
            inner.close()

    # ------------------------------------------------------------ content
    def r_heading(self, ctx, node, width):
        p = node["props"]
        level = p.get("level", 2)
        level = level if isinstance(level, int) and 1 <= level <= 6 else 2
        par = ctx.p(f"Heading {level}")
        self.set_align(par, p.get("align"))
        self.run(
            par, p["text"], colour=self.role(p["color"]) if p.get("color") in R.ROLES else None
        )

    def r_text(self, ctx, node, width):
        p = node["props"]
        style = {"lead": "DGS Lead", "small": "DGS Small", "caption": "Caption"}.get(
            p.get("style"), None
        )
        par = ctx.p(style)
        self.set_align(par, p.get("align"))
        self.inline(
            par, p["text"], colour=self.role(p["color"]) if p.get("color") in R.ROLES else None
        )

    def new_numbering(self) -> int:
        """A fresh list instance, so each numbered list restarts at 1."""
        numbering = self.doc.part.numbering_part.numbering_definitions._numbering
        style_num = self.doc.styles["List Number"].element.xpath(".//w:numPr/w:numId/@w:val")
        abstract = None
        for num in numbering.xpath("w:num"):
            if style_num and num.numId == int(style_num[0]):
                abstract = num.abstractNumId.val
        if abstract is None:
            abstract = numbering.xpath("w:abstractNum")[0].abstractNumId
        num = numbering.add_num(abstract)
        override = num.add_lvlOverride(ilvl=0)
        override.add_startOverride(1)
        return num.numId

    def r_list(self, ctx, node, width):
        p = node["props"]
        ordered = bool(p.get("ordered"))
        num_id = self.new_numbering() if ordered else None
        for item in p["items"]:
            par = ctx.p("List Number" if ordered else "List Bullet")
            if num_id is not None:
                pr = par._p.get_or_add_pPr().get_or_add_numPr()
                pr.get_or_add_ilvl().val = 0
                pr.get_or_add_numId().val = num_id
            par.paragraph_format.space_after = Pt(self.t.space["xs"] / 20)
            self.run(par, item)

    def r_divider(self, ctx, node, width):
        m = self.sp(node["props"].get("margin"), "md") / 20
        par = ctx.p()
        X.para_border(par, self.t.c["border"], self.t.bw["thin"], ("bottom",), space=1)
        pf = par.paragraph_format
        pf.space_before, pf.space_after = Pt(m / 2), Pt(m / 2)
        pf.line_spacing = Pt(2)
        from docx.enum.text import WD_LINE_SPACING

        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY

    def r_spacer(self, ctx, node, width):
        X.exact_height(ctx.p(), self.sp(node["props"].get("size"), "md") / 20)

    def _tone(self, tone: str) -> str:
        return self.role({"primary": "primary", "neutral": "border"}.get(tone, tone), "border")

    def r_badge(self, ctx, node, width):
        p = node["props"]
        tone = self._tone(p.get("tone", "neutral"))
        par = ctx.p()
        self.set_align(par, {"left": "start", "center": "center", "right": "end"}[ctx.align])
        r = self.run(
            par, f" {p['text']} ", colour=self.t.c["text"], size=self.t.size["small"], bold=True
        )
        X.run_shade_border(r, X.mix(tone, self.t.c["background"], 0.14), tone)

    def r_avatar(self, ctx, node, width):
        p = node["props"]
        words = [w for w in re.split(r"\s+", X.clean(p["name"]).strip()) if w]
        initials = "".join(w[0] for w in words[:2]).upper() or "?"
        role = p["background"] if p.get("background") in R.ROLES else "accent"
        size = {"sm": 0.8, "md": 1.0, "lg": 1.3}.get(p.get("size", "md"), 1.0)
        par = ctx.p()
        self.set_align(par, {"left": "start", "center": "center", "right": "end"}[ctx.align])
        r = self.run(
            par,
            f"  {initials}  ",
            colour=self.t.on[role],
            size=self.t.size["small"] * size,
            bold=True,
        )
        X.run_shade_border(r, self.t.c[role], None)

    def r_alert(self, ctx, node, width):
        p = node["props"]
        tone = p.get("tone", "info")
        colour = self.role(tone, "info")
        self._square = True
        pad = self.sp("sm")
        inner = self.box(
            ctx, width, fill=X.mix(colour, self.t.c["background"], 0.10), border=colour,
            left=colour, pad=(pad, self.sp("md"), pad, self.sp("md")),
        )  # fmt: skip
        title = p.get("title")
        head = inner.p()
        self.run(head, f"{TONE_GLYPH.get(tone, 'ℹ')} ", colour=colour, bold=True)
        if title:
            self.run(head, title, bold=True)
            body = inner.p()
            self.inline(body, p["text"])
        else:
            self.inline(head, p["text"])
        inner.close()

    def _image(self, image_id):
        if image_id in self._images:
            return self._images[image_id]
        record = None
        if self.db is not None and image_id:
            try:
                from app.services.design_document.images import get_image  # slice 2c (agent A)

                record = get_image(self.db, image_id)
            except ImportError:
                record = None
        self._images[image_id] = record
        return record

    def _picture_bytes(self, rec, ratio: float, fit: str) -> tuple[bytes, int, int]:
        """The stored image as PNG or JPEG (python-docx cannot embed WebP). ``fit: cover`` crops
        the middle of the picture to the box's aspect ratio (height / width), as the HTML does."""
        from PIL import Image

        needs_crop = fit == "cover" and rec.width > 0 and abs(rec.height / rec.width - ratio) > 0.02
        if rec.mime in ("image/png", "image/jpeg") and not needs_crop:
            return rec.data, rec.width, rec.height
        with Image.open(io.BytesIO(rec.data)) as im:
            im.seek(0)
            im = im.convert("RGBA") if rec.mime != "image/jpeg" else im.convert("RGB")
            if needs_crop:
                w, h = im.size
                if h / w > ratio:  # too tall: trim top and bottom
                    new_h = max(1, int(w * ratio))
                    top = (h - new_h) // 2
                    im = im.crop((0, top, w, top + new_h))
                else:  # too wide: trim left and right
                    new_w = max(1, int(h / ratio))
                    left = (w - new_w) // 2
                    im = im.crop((left, 0, left + new_w, h))
            out = io.BytesIO()
            im.save(out, format="JPEG" if rec.mime == "image/jpeg" else "PNG")
            return out.getvalue(), im.width, im.height

    def r_image(self, ctx, node, width):
        p = node["props"]
        alt = X.clean(p.get("alt") or "", 300)
        decorative = bool(p.get("decorative"))
        wtok = p.get("width", "full")
        image_id = p.get("image_id")
        rec = self._image(image_id) if image_id else None
        if image_id and rec is None:
            self.warn(
                f"Image '{node['id']}': the stored image was not found; a placeholder box is used."
            )
        cap = p.get("caption")
        align = {"full": "left"}.get(wtok, "center")
        if rec is not None:
            try:
                ratio = ASPECT.get(p.get("aspect", "16-9"), 0.5625)
                fit = p.get("fit") if p.get("fit") in R.IMAGE_FITS else "cover"
                blob, pw, ph = self._picture_bytes(rec, ratio, fit)
                want = {"auto": None, "full": width}.get(wtok)
                if want is None and wtok in WIDTH_PX:
                    want = X.twips(WIDTH_PX[wtok])
                if want is None:
                    want = int(pw * 15)
                w_tw = max(300, min(width, want))
                h_tw = int(w_tw * ph / max(1, pw))
                cap_h = int(self.content_h * 0.85)
                if h_tw > cap_h:
                    w_tw, h_tw = int(w_tw * cap_h / h_tw), cap_h
                par = ctx.p()
                self.set_align(par, "center" if w_tw < width and wtok != "auto" else None)
                shape = par.add_run().add_picture(
                    io.BytesIO(blob),
                    width=Emu(w_tw * EMU_PER_TWIP),
                    height=Emu(h_tw * EMU_PER_TWIP),
                )
                doc_pr = shape._inline.docPr
                doc_pr.set("name", X.clean(f"Image {node['id']}", 100))
                doc_pr.set("descr", "" if decorative else alt)
                if decorative:
                    doc_pr.append(parse_xml(_DECORATIVE))
                if cap:
                    cp = ctx.p("Caption")
                    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    self.run(cp, cap)
                return
            except Exception as exc:  # noqa: BLE001 - one bad image must not fail the document
                self.warn(
                    f"Image '{node['id']}' could not be embedded ({type(exc).__name__}); a placeholder box is used."
                )
        label = alt or ("Decorative image" if decorative else "Image")
        w_tw = min(width, X.twips(WIDTH_PX[wtok])) if wtok in WIDTH_PX else width
        ratio = ASPECT.get(p.get("aspect", "16-9"), 0.5625)
        h_tw = int(min(w_tw * ratio, self.content_h * 0.6))
        inner = self.box(ctx, w_tw, fill=self.t.c["surface"], border=self.t.c["border"], pad=(120, 120, 120, 120),
                         align=align, height=h_tw, valign="center")  # fmt: skip
        par = inner.p()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.run(
            par,
            f"[Image] {label}" if not image_id else f"[Image not available] {label}",
            colour=self.t.c["muted_text"],
            size=self.t.size["small"],
        )
        inner.close()
        if cap:
            cp = ctx.p("Caption")
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            self.run(cp, cap)

    # ------------------------------------------------------------ navigation
    def r_navbar(self, ctx, node, width):
        p = node["props"]
        t = self.t
        items = p.get("items") or []
        kids = node.get("children", [])
        brand_w = min(max(1800, self.tw(p["brand"], t.size["h5"], True) + 400), width // 3)
        extras = [(self._natural(k, width) or min(2400, width // 4)) + 320 for k in kids]
        links_w = max(1500, width - brand_w - sum(extras))
        widths = [brand_w, links_w, *extras]
        tbl = ctx.table(1, len(widths))
        X.style_table(tbl, widths, style="DGS Plain")
        X.row_props(tbl.rows[0], height=X.twips(48))
        borders = {
            "top": None,
            "left": None,
            "right": None,
            "bottom": (t.c["border"], t.bw["thin"]),
        }
        pad = (100, 160, 100, 160)
        for i in range(len(widths)):
            cctx = self.cell_ctx(
                tbl,
                0,
                i,
                widths[i],
                margins=pad,
                fill=t.c["surface"],
                borders=borders,
                valign="center",
            )
            if i == 0:
                par = cctx.p()
                self.run(par, p["brand"], bold=True, size=t.size["h5"])
            elif i == 1:
                par = cctx.p()
                for j, item in enumerate(items):
                    if j:
                        self.run(par, "   ")
                    self.nav_item(par, item)
            else:
                self.node(cctx, kids[i - 2], cctx.width)
            cctx.close()

    def r_side_menu(self, ctx, node, width):
        p = node["props"]
        t = self.t
        w = min(width, X.twips(280))
        inner = self.box(
            ctx, w, fill=t.c["surface"], border=t.c["border"], pad=(120, 160, 120, 160)
        )
        head = inner.p()
        self.run(head, p.get("title") or "Menu", bold=True)
        inner.gap(self.sp("sm"))
        for item in p["items"]:
            par = inner.p()
            par.paragraph_format.space_after = Pt(t.space["xs"] / 20 * 1.5)
            if item.get("current"):
                self.run(par, "▸ ", colour=t.c["primary"], bold=True)
            self.nav_item(par, item)
        inner.close()

    def r_tabs(self, ctx, node, width):
        t = self.t
        tabs = node.get("children", [])
        self.sub(
            node,
            "Switching tabs is not available in Word; the tab strip is followed by every tab's panel.",
        )
        tw_ = max(1200, min(width // max(1, len(tabs)), 2400))
        widths = [tw_] * len(tabs) + [max(0, width - tw_ * len(tabs))]
        widths = [w for w in widths if w > 0]
        tbl = ctx.table(1, len(widths))
        X.style_table(tbl, widths, style="DGS Plain")
        X.row_props(tbl.rows[0])
        for i in range(len(widths)):
            sel = i == 0 and i < len(tabs)
            line = (t.c["primary"], t.bw["medium"]) if sel else (t.c["border"], t.bw["thin"])
            cctx = self.cell_ctx(tbl, 0, i, widths[i], margins=(80, 120, 80, 120),
                                 borders={"top": None, "left": None, "right": None, "bottom": line}, valign="center")  # fmt: skip
            if i < len(tabs):
                par = cctx.p()
                label = tabs[i]["props"]["label"]
                bm = self.node_bm.get(tabs[i]["id"])
                if bm:
                    X.add_internal_link(
                        par, bm, label, t.c["primary"] if sel else t.c["muted_text"], None, sel
                    )
                else:
                    self.run(par, label, bold=sel)
            cctx.close()
        ctx.gap(self.sp("sm"))
        for i, tab in enumerate(tabs):
            self.r_tab(ctx, tab, width)
            if i < len(tabs) - 1:
                ctx.gap(self.sp("md"))

    def r_tab(self, ctx, node, width):
        par = ctx.p("DGS Label")
        self.run(par, f"Tab: {node['props']['label']}", colour=self.t.c["primary"])
        bm = self.node_bm.get(node["id"])
        if bm:
            self.bookmark(par, bm)
        ctx.gap(self.sp("xs"))
        pad = self.sp("sm")
        inner = self.box(
            ctx, width, border=self.t.c["border"], pad=(pad, self.sp("md"), pad, self.sp("md"))
        )
        self.children(inner, node, inner.width, self.sp("md"))
        inner.close()

    def r_breadcrumb(self, ctx, node, width):
        items = node["props"]["items"]
        par = ctx.p()
        for i, item in enumerate(items):
            if i:
                self.run(par, "  ›  ", colour=self.t.c["muted_text"])
            last = i == len(items) - 1
            if last or item.get("current"):
                self.run(par, item["label"], bold=True)
            else:
                self.nav_item(par, item)

    def r_pagination(self, ctx, node, width):
        p = node["props"]
        t = self.t
        pages, cur = p["pages"], p.get("current", 1)
        shown = sorted({1, pages, cur - 1, cur, cur + 1} & set(range(1, pages + 1)))
        labels: list[tuple[str, bool]] = [("‹ Previous", False)]
        prev = 0
        for n in shown:
            if n - prev > 1:
                labels.append(("…", False))
            labels.append((str(n), n == cur))
            prev = n
        labels.append(("Next ›", False))
        widths = [1300 if len(lab) > 2 else 560 for lab, _ in labels]
        tbl = ctx.table(1, len(widths))
        X.style_table(tbl, widths, style="DGS Plain")
        X.row_props(tbl.rows[0])
        for i, (lab, active) in enumerate(labels):
            line = (t.c["primary"] if active else t.c["border"], t.bw["thin"])
            cctx = self.cell_ctx(tbl, 0, i, widths[i], margins=(60, 80, 60, 80), valign="center",
                                 fill=t.c["primary"] if active else None,
                                 borders=X.box_borders(*line) if lab != "…" else None)  # fmt: skip
            par = cctx.p()
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            self.run(par, lab, bold=active or None, colour=t.on["primary"] if active else None)
            cctx.close()

    def r_footer(self, ctx, node, width):
        p = node["props"]
        t = self.t
        items = p.get("items") or []
        first = True
        if p.get("text"):
            par = ctx.p("DGS Hint")
            X.para_border(par, t.c["border"], t.bw["thin"], ("top",), space=6)
            self.run(par, p["text"])
            first = False
        if items:
            par = ctx.p("DGS Small")
            if first:
                X.para_border(par, t.c["border"], t.bw["thin"], ("top",), space=6)
            for i, item in enumerate(items):
                if i:
                    self.run(par, "  ·  ", colour=t.c["muted_text"])
                self.nav_item(par, item)

    # ------------------------------------------------------------ inputs
    def _click_link(self, node: dict):
        """(kind, anchor, message) for a button whose first click action is a link in Word."""
        for act in node.get("actions", []) or []:
            if act.get("on") != "click":
                continue
            if act.get("type") == "navigate" and act.get("screen") in self.screen_bm:
                return self.screen_bm[
                    act["screen"]
                ], f"Navigation to screen '{act['screen']}' becomes a link."
            if act.get("type") == "open_modal" and act.get("target") in self.node_bm:
                return (
                    self.node_bm[act["target"]],
                    "Opening a dialog becomes a link to the dialog, which is shown open in the document.",
                )
            if act.get("type") == "switch_tab" and act.get("tab") in self.node_bm:
                return self.node_bm[
                    act["tab"]
                ], "Switching tabs becomes a link to that tab's panel; every panel is shown."
        return None

    def button(self, ctx, node, label, variant, size, full, disabled, link=None):
        t = self.t
        self._square = True
        fill, text, line = {
            "primary": (t.c["primary"], t.on["primary"], t.c["primary"]),
            "secondary": (t.c["surface"], t.c["text"], t.c["border"]),
            "ghost": (None, t.c["primary"], None),
            "danger": (t.c["danger"], t.on["danger"], t.c["danger"]),
        }[variant]
        if disabled:
            fill = X.mix(fill, t.c["background"], 0.5) if fill else None
            text = t.c["muted_text"]
        pt = {"sm": t.size["small"], "md": t.size["body"], "lg": t.size["h6"]}[size]
        scale = {"sm": 0.8, "md": 1.0, "lg": 1.2}[size]
        w = ctx.width if full else (self._natural(node, ctx.width) or ctx.width)
        tbl = ctx.table(1, 1)
        X.style_table(tbl, [w], align=ctx.align, style="DGS Plain")
        X.row_props(tbl.rows[0], height=int(t.btn_h * scale))
        borders = X.box_borders(line, t.bw["thin"]) if line else dict(X.NO_BORDERS)
        cell = tbl.cell(0, 0)
        X.style_cell(
            cell,
            w,
            fill=fill,
            borders=borders,
            margins=(t.btn_py // 2, t.btn_px // 2, t.btn_py // 2, t.btn_px // 2),
            valign="center",
        )
        cctx = Ctx(self, cell, w)
        par = cctx.p()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if link and not disabled:
            X.add_internal_link(par, link, label, text, pt, True)
        else:
            self.run(par, label, bold=True, colour=text, size=pt)
        cctx.close()

    def r_button(self, ctx, node, width):
        p = node["props"]
        link = self._click_link(node)
        if link:
            self.sub(node, link[1])
        self.button(
            ctx,
            node,
            p["label"],
            p.get("variant", "primary"),
            p.get("size", "md"),
            bool(p.get("full_width")),
            bool(p.get("disabled")),
            link[0] if link else None,
        )

    def r_toast_trigger(self, ctx, node, width):
        p = node["props"]
        self.sub(
            node,
            f"The toast ('{p['text']}') appears when the button is clicked in HTML; here it is a note under the button.",
        )
        self.button(ctx, node, p["label"], p.get("variant", "secondary"), "md", False, False)
        ctx.gap(self.sp("xs"))
        tone = self.role(p.get("kind", "info"), "info")
        inner = self.box(
            ctx,
            width,
            fill=X.mix(tone, self.t.c["background"], 0.10),
            border=tone,
            pad=(60, 120, 60, 120),
        )
        par = inner.p("DGS Small")
        self.run(par, "Toast: ", bold=True)
        self.run(par, p["text"])
        inner.close()

    def _field_box(
        self,
        ctx,
        width,
        node,
        text,
        colour,
        *,
        placeholder=False,
        caret=False,
        height=None,
        disabled=False,
    ):
        t = self.t
        invalid = bool(node["props"].get("error"))
        self._square = True
        border = t.c["danger"] if invalid else t.input_border
        fill = t.c["surface"] if disabled else t.c["background"]
        inner = self.box(ctx, width, fill=fill, border=border, border_sz=t.bw["thin"],
                         pad=(80, 140, 80, 140), height=height or t.input_h, valign="center")  # fmt: skip
        par = inner.p()
        if caret:
            par.paragraph_format.tab_stops.add_tab_stop(
                Emu((inner.width) * EMU_PER_TWIP), WD_TAB_ALIGNMENT.RIGHT
            )
        self.run(par, text, colour=colour, italic=True if placeholder else None)
        if caret:
            self.run(par, "\t▾", colour=t.c["muted_text"])
        inner.close()
        return inner

    def r_input(self, ctx, node, width):
        p = node["props"]
        t = self.t
        itype = p.get("input_type", "text")
        label, req = p["label"], bool(p.get("required"))
        hint, error = p.get("hint"), p.get("error")
        disabled = bool(p.get("disabled"))
        validated = [
            k
            for k in ("required", "min_length", "max_length", "min", "max", "match")
            if p.get(k) not in (None, False)
        ]
        if p.get("pattern") not in (None, "none"):
            validated.append("pattern")
        if validated:
            self.sub(
                node,
                "Validation is not run in Word ("
                + ", ".join(validated)
                + "); a required field is marked with *.",
            )

        def star(par):
            if req:
                self.run(par, " *", colour=t.c["danger"], bold=True)

        if itype in ("checkbox", "switch"):
            on = bool(p.get("checked"))
            glyph = ("☑" if on else "☐") if itype == "checkbox" else ("◼ On" if on else "◻ Off")
            par = ctx.p()
            self.run(
                par,
                glyph + "  ",
                colour=t.c["primary"] if on else t.c["muted_text"],
                size=t.size["body"] * 1.1,
            )
            self.run(par, label)
            star(par)
            if itype == "switch":
                self.run(par, "  (switch)", colour=t.c["muted_text"], size=t.size["small"])
        elif itype == "radio":
            par = ctx.p("DGS Label")
            self.run(par, label)
            star(par)
            for opt in p.get("options") or []:
                op = ctx.p()
                chosen = p.get("value") == opt
                self.run(
                    op,
                    ("◉" if chosen else "◯") + "  ",
                    colour=t.c["primary"] if chosen else t.c["muted_text"],
                )
                self.run(op, opt)
        else:
            par = ctx.p("DGS Label")
            self.run(par, label)
            star(par)
            ctx.gap(self.sp("xs"))
            value = p.get("value")
            if itype == "password" and value:
                text, colour, ph = "•" * min(12, len(value)), t.c["text"], False
            elif value:
                text, colour, ph = value, t.c["text"], False
            elif itype == "select":
                text, colour, ph = p.get("placeholder") or "Select…", t.c["muted_text"], True
            else:
                text, colour, ph = p.get("placeholder") or "", t.c["muted_text"], True
            height = t.input_h
            if itype == "textarea":
                height = int(max(2, min(12, p.get("rows", 4))) * t.size["body"] * 20 * 1.5 + 200)
            self._field_box(
                ctx,
                width,
                node,
                text,
                colour,
                placeholder=ph,
                caret=itype == "select",
                height=height,
                disabled=disabled,
            )
            if itype == "select":
                opts = p.get("options") or []
                self.sub(
                    node, "A drop-down is shown closed; its options are listed under the field."
                )
                op = ctx.p("DGS Hint")
                self.run(op, "Options: " + " · ".join(opts))
        if hint:
            hp = ctx.p("DGS Hint")
            self.run(hp, hint)
        if error:
            ep = ctx.p("DGS Small")
            self.run(ep, f"{TONE_GLYPH['danger']} {error}", colour=t.c["danger"], bold=True)
        if disabled:
            dp = ctx.p("DGS Hint")
            self.run(dp, "(disabled)", italic=True)

    def r_form(self, ctx, node, width):
        p = node.get("props", {})
        self.sub(
            node,
            "Form validation and submission are not run in Word; the fields are shown empty or with their initial values.",
        )
        gap = self.sp(p.get("gap"), "md")
        inner, w, _ = self._wrap(ctx, node, width)
        self.children(inner, node, w, gap)
        if inner is not ctx:
            inner.close()

    # ------------------------------------------------------------ surfaces
    def r_modal(self, ctx, node, width):
        p = node["props"]
        t = self.t
        self.sub(
            node,
            "A dialog opens on demand in HTML; here it is shown open where it is defined and linked from the buttons that open it.",
        )
        self._square = True
        lab = ctx.p("DGS Hint")
        self.run(lab, "Dialog (shown open)", italic=True)
        ctx.gap(self.sp("xs"))
        w = min(
            width,
            {"sm": int(t.modal_w * 0.75), "md": t.modal_w, "lg": int(t.modal_w * 1.3)}.get(
                p.get("size", "md"), t.modal_w
            ),
        )
        inner = self.box(ctx, w, fill=t.c["background"], border=t.c["border"], border_sz=t.bw["medium"],
                         pad=(160, 200, 160, 200), align="center", shadow="md")  # fmt: skip
        head = inner.p("Heading 3")
        head.paragraph_format.tab_stops.add_tab_stop(
            Emu(inner.width * EMU_PER_TWIP), WD_TAB_ALIGNMENT.RIGHT
        )
        self.run(head, p["title"])
        self.run(head, "\t✕", colour=t.c["muted_text"])
        bm = self.node_bm.get(node["id"])
        if bm:
            self.bookmark(head, bm)
        X.para_border(head, t.c["border"], t.bw["thin"], ("bottom",), space=6)
        head.paragraph_format.space_after = Pt(self.t.space["sm"] / 20)
        self.children(inner, node, inner.width, self.sp("md"))
        inner.close()

    def r_collapsible(self, ctx, node, width):
        p = node["props"]
        self.sub(node, "Collapsing is not available in Word; the section is shown expanded.")
        par = ctx.p("Heading 3")
        self.run(par, "▾ " + p["title"])
        ctx.gap(self.sp("xs"))
        pad = self.sp("sm")
        inner = self.box(
            ctx, width, pad=(0, self.sp("md"), 0, 0), left=self.t.c["border"], border=None
        )
        # a left rule only: border is drawn by the cell borders below.
        cell = inner.c
        X.style_cell(cell, inner.width + self.sp("md"), borders={"top": None, "bottom": None, "right": None,
                     "left": (self.t.c["border"], self.t.bw["medium"])}, margins=(pad // 2, self.sp("md"), pad // 2, 0))  # fmt: skip
        self.children(inner, node, inner.width, self.sp("sm"))
        inner.close()

    def r_accordion(self, ctx, node, width):
        mode = "one open at a time" if node["props"].get("single") else "any number open"
        self.sub(
            node,
            f"Accordion behaviour ({mode}) is not available in Word; every section is shown expanded.",
        )
        self.children(ctx, node, width, self.sp("md"))

    # ------------------------------------------------------------ data
    def r_table(self, ctx, node, width):
        p = node["props"]
        t = self.t
        cols, rows = p["columns"], p.get("rows") or []
        extras = [
            n
            for n, k in (
                ("sorting", "sortable"),
                ("filtering", "filterable"),
                ("paging", "paginated"),
            )
            if p.get(k)
        ]
        if extras:
            self.sub(
                node,
                f"Table {', '.join(extras)} is not available in Word; every row is shown in its stored order.",
            )
        striped = {"yes": True, "no": False}.get(p.get("striped", "auto"), t.striped)
        cap = ctx.p("Caption")
        self.run(cap, p["caption"], bold=True)
        ctx.gap(self.sp("xs"))
        n = len(cols)
        weights = []
        for j, col in enumerate(cols):
            longest = max(
                [len(X.clean(col["label"], 60))]
                + [len(X.clean(r[j], 60)) for r in rows if j < len(r)]
            )
            weights.append(max(6, min(30, longest)))
        widths = [int(width * w_ / sum(weights)) for w_ in weights]
        widths[-1] = width - sum(widths[:-1])
        body_rows = rows or [None]
        tbl = ctx.table(1 + len(body_rows), n)
        X.style_table(
            tbl,
            widths,
            style="DGS Table",
            caption=p["caption"],
            look={"first_row": 1, "banded": striped},
        )
        pad = (60, 100, 60, 100)
        line = (t.c["border"], t.bw["thin"])
        for i in range(1 + len(body_rows)):
            X.row_props(tbl.rows[i], header=i == 0)
            for j in range(n):
                cell = tbl.cell(i, j)
                header = i == 0
                fill = (
                    t.c["primary"]
                    if header
                    else (t.c["surface"] if striped and i % 2 == 0 else None)
                )
                X.style_cell(cell, widths[j], fill=fill, margins=pad, valign="center",
                             borders={"top": None, "left": None, "right": None, "bottom": line})  # fmt: skip
                cctx = Ctx(self, cell, widths[j])
                par = cctx.p("DGS Cell")
                self.set_align(par, cols[j].get("align"))
                if header:
                    self.run(par, cols[j]["label"], bold=True, colour=t.on["primary"])
                elif body_rows[i - 1] is None:
                    if j == 0:
                        self.run(
                            par,
                            p.get("empty_text") or "Nothing to show yet.",
                            italic=True,
                            colour=t.c["muted_text"],
                        )
                else:
                    row = body_rows[i - 1]
                    self.run(par, row[j] if j < len(row) else "")
        # The empty-state row spans all columns.
        if not rows and n > 1:
            last = tbl.rows[-1]
            first = last.cells[0]
            first.merge(last.cells[-1])

    def _chart_style(self) -> ChartStyle:
        t = self.t
        return ChartStyle(
            series=[t.c[r] for r in SERIES_ROLES],
            text=t.c["text"],
            grid=t.c["border"],
            font=t.font["body"],
            size_pt=9.0,
        )

    def r_chart(self, ctx, node, width):
        p = node["props"]
        data = p["data"]
        cats, series = data["categories"], data["series"]
        kind = p.get("chart_type", "bar")
        height_px = {"sm": 200, "md": 280, "lg": 360}.get(p.get("height", "md"), 280)
        w_emu = min(width * EMU_PER_TWIP, 640 * 9525)
        h_emu = int(height_px * 9525 * w_emu / (640 * 9525))
        alt = f"{p['title']}. {p.get('description') or ''} {kind.capitalize()} chart with {len(cats)} categories and {len(series)} series.".replace(
            "  ", " "
        )
        mode = self.charts
        if mode == "native":
            self.chart_n += 1
            try:
                rid = attach_chart_part(self.doc.part, p, self._chart_style(), self.chart_n)
                par = ctx.p()
                par.paragraph_format.keep_together = True
                shape_id = self.doc.part.next_id
                par.add_run()._r.append(
                    chart_drawing(rid, w_emu, h_emu, shape_id, f"Chart {node['id']}", alt)
                )
                if p.get("description"):
                    dp = ctx.p("Caption")
                    self.run(dp, p["description"])
                return
            except Exception as exc:  # noqa: BLE001 - fall back to a picture, never fail the export
                self.chart_n -= 1  # parts are related last, so a failure leaves nothing behind
                self.warn(
                    f"Chart '{node['id']}' could not be built as an editable Word chart ({type(exc).__name__}); a picture with its data table is used instead."
                )
        else:
            self.sub(
                node,
                "Chart exported as a picture with its data in a table (the 'charts as pictures' option); it cannot be edited in Word.",
            )
        title = ctx.p("DGS Label")
        self.run(title, p["title"])
        ctx.gap(self.sp("xs"))
        png, pw, ph = draw_chart_png(p, self._chart_style(), p.get("height", "md"))
        par = ctx.p()
        shape = par.add_run().add_picture(
            io.BytesIO(png), width=Emu(w_emu), height=Emu(int(w_emu * ph / pw))
        )
        shape._inline.docPr.set("name", X.clean(f"Chart {node['id']}", 100))
        shape._inline.docPr.set("descr", X.clean(alt, 500))
        if p.get("description"):
            dp = ctx.p("Caption")
            self.run(dp, p["description"])
        ctx.gap(self.sp("sm"))
        self._chart_table(ctx, p, width)

    def _chart_table(self, ctx, p, width):
        t = self.t
        data = p["data"]
        cats, series = data["categories"], data["series"]
        n = 1 + len(series)
        widths = [int(width * 0.4)] + [int(width * 0.6 / len(series))] * len(series)
        widths[-1] = width - sum(widths[:-1])
        tbl = ctx.table(1 + len(cats), n)
        X.style_table(
            tbl,
            widths,
            style="DGS Table",
            caption=f"Data for {p['title']}",
            look={"first_row": 1, "banded": True},
        )
        pad = (40, 100, 40, 100)
        line = (t.c["border"], t.bw["thin"])
        for i in range(1 + len(cats)):
            X.row_props(tbl.rows[i], header=i == 0)
            for j in range(n):
                cell = tbl.cell(i, j)
                fill = t.c["primary"] if i == 0 else (t.c["surface"] if i % 2 == 0 else None)
                X.style_cell(
                    cell,
                    widths[j],
                    fill=fill,
                    margins=pad,
                    valign="center",
                    borders={"top": None, "left": None, "right": None, "bottom": line},
                )
                cctx = Ctx(self, cell, widths[j])
                par = cctx.p("DGS Cell")
                if i == 0:
                    self.run(
                        par,
                        "Category" if j == 0 else series[j - 1]["name"],
                        bold=True,
                        colour=t.on["primary"],
                    )
                elif j == 0:
                    self.run(par, cats[i - 1])
                else:
                    par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    self.run(par, _num_text(series[j - 1]["values"][i - 1]))

    # ------------------------------------------------------------ document
    def _sections(self) -> None:
        doc = self.doc
        screens = self.spec["screens"]
        for i, scr in enumerate(screens):
            section = doc.sections[0] if i == 0 else doc.add_section(WD_SECTION.NEW_PAGE)
            self._page(section, scr["name"])
            ctx = Ctx(self, doc, self.content_w)
            if i == 0:
                title = doc.add_paragraph(style="Title")
                self.run(title, self.spec["title"])
            par = doc.add_paragraph(style="DGS Screen")
            self.run(par, scr["name"])
            self.bookmark(par, self.screen_bm[scr["id"]])
            self.node(ctx, scr["root"], self.content_w)
        if self.notes:
            section = doc.add_section(WD_SECTION.NEW_PAGE)
            self._page(section, "Export notes")
            self._notes_section()

    def _page(self, section, screen_name: str) -> None:
        t = self.t
        landscape = self.settings.get("orientation") == "landscape"
        section.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
        section.page_width = Emu(self.page_w * EMU_PER_TWIP)
        section.page_height = Emu(self.page_h * EMU_PER_TWIP)
        for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
            setattr(section, side, Emu(self.margin * EMU_PER_TWIP))
        section.header_distance = Mm(min(12.7, self.margin / TWIP_PER_MM / 2))
        section.footer_distance = section.header_distance
        header, footer = section.header, section.footer
        header.is_linked_to_previous = False
        footer.is_linked_to_previous = False
        hp = header.paragraphs[0]
        hp.style = "Header"
        for r in list(hp.runs):
            r._r.getparent().remove(r._r)
        hp.paragraph_format.tab_stops.add_tab_stop(
            Emu(self.content_w * EMU_PER_TWIP), WD_TAB_ALIGNMENT.RIGHT
        )
        self.run(hp, self.spec["title"])
        self.run(hp, "\t" + screen_name)
        X.para_border(hp, t.c["border"], t.bw["thin"], ("bottom",), space=4)
        fp = footer.paragraphs[0]
        fp.style = "Footer"
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.run(fp, "Page ")
        X.add_field(fp, "PAGE", "1", t.size["caption"], t.c["muted_text"])
        self.run(fp, " of ")
        X.add_field(fp, "NUMPAGES", "1", t.size["caption"], t.c["muted_text"])

    def _notes_section(self) -> None:
        doc = self.doc
        doc.add_paragraph(style="Heading 1").add_run("Export notes")
        intro = doc.add_paragraph(style="DGS Small")
        intro.add_run(
            "Word cannot reproduce hover, collapsing, live navigation, filtering, validation, "
            "loading or dialogs that open. Each component below appears in its open or default state."
        )
        if self.subs:
            doc.add_paragraph(style="Heading 2").add_run("Substitutions")
            for s in self.subs:
                par = doc.add_paragraph(style="List Bullet")
                self.run(par, f"{s['type']} ", bold=True)
                self.run(par, f"({s['node_id']}): {s['message']}")
        else:
            doc.add_paragraph(style="DGS Small").add_run("No substitutions were needed.")
        if self.warnings:
            doc.add_paragraph(style="Heading 2").add_run("Warnings")
            for w in self.warnings:
                self.run(doc.add_paragraph(style="List Bullet"), w)

    def build(self) -> tuple[bytes, dict]:
        self._sections()
        if self._square:
            self.warn(SQUARE_NOTE)
        for w in self.tokens_warnings:
            if "dark" not in w:
                self.warn(w)
        cp = self.doc.core_properties
        cp.title = X.clean(self.spec["title"], 200)
        cp.author = "DGS Workspace"
        cp.last_modified_by = "DGS Workspace"
        cp.comments = "Generated from a page spec; see the export notes for substitutions."
        buf = io.BytesIO()
        self.doc.save(buf)
        return buf.getvalue(), {"substitutions": self.subs, "warnings": self.warnings}


_DECORATIVE = (
    '<a:extLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
    '<a:ext uri="{C183D7F6-B498-43B3-948B-1728B52AA6E4}">'
    '<adec:decorative xmlns:adec="http://schemas.microsoft.com/office/drawing/2017/decorative" val="1"/>'
    "</a:ext></a:extLst>"
)


def render_docx(
    db: Session | None,
    spec: dict,
    theme: dict | None,
    *,
    charts: str = "native",
    notes: bool = False,
    validate: bool = True,
) -> tuple[bytes, dict]:
    """-> ``(docx bytes, report)`` where ``report = {substitutions: [...], warnings: [...]}``.
    Raises ``RenderError`` (with the validator's paths) when the spec is invalid."""
    if charts not in CHART_MODES:
        raise ValueError(f"charts must be one of: {', '.join(CHART_MODES)}")
    if validate:
        issues = validate_spec(spec)
        if issues:
            raise RenderError(issues)
        spec = normalise(spec)
    else:
        spec = {**spec, "settings": {**(spec.get("settings") or {})}}
    blob, report = Word(db, spec, theme, charts, notes).build()
    from app.services.design_render.docx_check import check_docx

    problems = check_docx(blob)
    if problems:
        report["warnings"].extend(f"Structure check: {x}" for x in problems[:10])
    return blob, report
