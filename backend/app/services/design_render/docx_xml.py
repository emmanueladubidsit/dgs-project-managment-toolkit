"""Low-level WordprocessingML helpers for the Word renderer (ADR 0017, slice 2c).

Everything written into the document passes through here: text is stripped of characters XML
cannot hold, colours are accepted only as six hex digits, element children are inserted in the
order the schema requires (Word is stricter than python-docx about this)."""

import re

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff￾￿]")
_HEX6 = re.compile(r"^[0-9A-Fa-f]{6}$")
MAX_TEXT = 5000


def clean(value, limit: int = MAX_TEXT) -> str:
    """Text safe for a Word run: no characters XML 1.0 forbids, no lone surrogates, bounded."""
    text = str(value if value is not None else "")
    text = (
        text.replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\u2028", "\n")
        .replace("\u2029", "\n")
    )
    text = _BAD.sub("", text)
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return text


def hex6(value, default: str = "000000") -> str:
    """Six upper-case hex digits (no '#', no alpha) from a sanitised theme colour."""
    v = value[1:7] if isinstance(value, str) and value.startswith("#") else value
    if isinstance(v, str) and _HEX6.match(v):
        return v.upper()
    return default


def mix(fg: str, bg: str, ratio: float) -> str:
    """``fg`` over ``bg`` at ``ratio`` opacity, as six hex digits (tints for alerts and badges)."""
    a, b = hex6(fg), hex6(bg, "FFFFFF")
    out = []
    for i in (0, 2, 4):
        x, y = int(a[i : i + 2], 16), int(b[i : i + 2], 16)
        out.append(f"{round(x * ratio + y * (1 - ratio)):02X}")
    return "".join(out)


def twips(px: float) -> int:
    return int(round(px * 15))


# ---------------------------------------------------------------- ordered insertion
PPR_ORDER = (
    "pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers "
    "pBdr shd tabs suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE "
    "autoSpaceDN bidi adjustRightInd snapToGrid spacing ind contextualSpacing mirrorIndents "
    "suppressOverlap jc textDirection textAlignment textboxTightWrap outlineLvl divId cnfStyle "
    "rPr sectPr pPrChange"
).split()


def insert_ordered(parent, child, order: list[str]) -> None:
    """Insert ``child`` into ``parent`` keeping the schema order; replaces a same-name child."""
    name = child.tag.split("}")[1]
    for existing in parent.findall(child.tag):
        parent.remove(existing)
    idx = order.index(name)
    for sibling in list(parent):
        sname = sibling.tag.split("}")[1]
        if sname in order and order.index(sname) > idx:
            sibling.addprevious(child)
            return
    parent.append(child)


def el(tag: str, **attrs):
    e = OxmlElement(tag if ":" in tag else f"w:{tag}")
    for k, v in attrs.items():
        e.set(qn(f"w:{k}"), str(v))
    return e


# ---------------------------------------------------------------- fonts
def set_fonts(rpr, name: str) -> None:
    """Set the font on an ``rPr`` element and drop theme-font attributes that would override it."""
    existing = rpr.find(qn("w:rFonts"))
    if existing is not None:
        rpr.remove(existing)
    fonts = el("rFonts", ascii=name, hAnsi=name, cs=name, eastAsia=name)
    style = rpr.find(qn("w:rStyle"))
    if style is not None:
        style.addnext(fonts)
    else:
        rpr.insert(0, fonts)


# ---------------------------------------------------------------- paragraphs
def para_border(paragraph, colour: str, sz: int = 6, sides=("bottom",), space: int = 1) -> None:
    pPr = paragraph._p.get_or_add_pPr()
    bdr = el("pBdr")
    for side in ("top", "left", "bottom", "right"):
        if side in sides:
            bdr.append(el(side, val="single", sz=sz, space=space, color=hex6(colour)))
    insert_ordered(pPr, bdr, PPR_ORDER)


def para_shade(paragraph, fill: str) -> None:
    pPr = paragraph._p.get_or_add_pPr()
    insert_ordered(pPr, el("shd", val="clear", color="auto", fill=hex6(fill)), PPR_ORDER)


def exact_height(paragraph, pt: float) -> None:
    pf = paragraph.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.line_spacing = Pt(max(pt, 1))
    from docx.enum.text import WD_LINE_SPACING

    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY


def run_shade_border(run, fill: str | None, border: str | None) -> None:
    rpr = run._r.get_or_add_rPr()
    if border:
        rpr.append(el("bdr", val="single", sz=4, space=0, color=hex6(border)))
    if fill:
        rpr.append(el("shd", val="clear", color="auto", fill=hex6(fill)))


# ---------------------------------------------------------------- fields, bookmarks, links
def add_field(paragraph, instruction: str, placeholder: str = "1", size_pt=None, colour=None):
    """A complex field (PAGE, NUMPAGES) so Word keeps the value up to date."""

    def run_with(child):
        r = el("r")
        if size_pt or colour:
            rpr = el("rPr")
            if colour:
                rpr.append(el("color", val=hex6(colour)))
            if size_pt:
                rpr.append(el("sz", val=int(round(size_pt * 2))))
                rpr.append(el("szCs", val=int(round(size_pt * 2))))
            r.append(rpr)
        r.append(child)
        paragraph._p.append(r)

    run_with(el("fldChar", fldCharType="begin"))
    instr = el("instrText")
    instr.set(XML_SPACE, "preserve")
    instr.text = f" {instruction} "
    run_with(instr)
    run_with(el("fldChar", fldCharType="separate"))
    text = el("t")
    text.text = placeholder
    run_with(text)
    run_with(el("fldChar", fldCharType="end"))


def add_bookmark(paragraph, name: str, bookmark_id: int) -> None:
    """Wrap the paragraph's content in a bookmark (a link target)."""
    start = el("bookmarkStart", id=bookmark_id, name=name)
    end = el("bookmarkEnd", id=bookmark_id)
    p = paragraph._p
    pPr = p.find(qn("w:pPr"))
    if pPr is not None:
        pPr.addnext(start)
    else:
        p.insert(0, start)
    p.append(end)


def _link_run(text: str, colour: str | None, size_pt: float | None, bold: bool, underline=True):
    r = el("r")
    rpr = el("rPr")
    rpr.append(el("rStyle", val="Hyperlink"))
    if bold:
        rpr.append(el("b"))
    if colour:
        rpr.append(el("color", val=hex6(colour)))
    if size_pt:
        rpr.append(el("sz", val=int(round(size_pt * 2))))
        rpr.append(el("szCs", val=int(round(size_pt * 2))))
    if not underline:
        rpr.append(el("u", val="none"))
    r.append(rpr)
    t = el("t")
    t.set(XML_SPACE, "preserve")
    t.text = clean(text, 400)
    r.append(t)
    return r


def add_internal_link(paragraph, anchor: str, text: str, colour=None, size_pt=None, bold=False):
    h = el("hyperlink", anchor=anchor, history=1)
    h.append(_link_run(text, colour, size_pt, bold))
    paragraph._p.append(h)


def add_external_link(paragraph, part, url: str, text: str, colour=None, size_pt=None, bold=False):
    from docx.opc.constants import RELATIONSHIP_TYPE as RT

    rid = part.relate_to(url, RT.HYPERLINK, is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), rid)
    h.set(qn("w:history"), "1")
    h.append(_link_run(text, colour, size_pt, bold))
    paragraph._p.append(h)


# ---------------------------------------------------------------- tables
def _borders(spec: dict | None, tag: str):
    """``spec`` maps side -> (colour, sz) or None for 'nil'."""
    if spec is None:
        return None
    node = el(tag)
    for side in ("top", "left", "bottom", "right"):
        if side in spec:
            val = spec[side]
            if val is None:
                node.append(el(side, val="nil"))
            else:
                node.append(el(side, val="single", sz=val[1], space=0, color=hex6(val[0])))
    return node


def style_table(
    table,
    widths: list[int],
    *,
    align: str = "left",
    style: str | None = None,
    caption: str | None = None,
    look: dict | None = None,
    indent: int = 0,
) -> None:
    """Rebuild ``tblPr`` and ``tblGrid`` with fixed layout and exact widths (twips)."""
    tbl = table._tbl
    old = tbl.find(qn("w:tblPr"))
    pr = el("tblPr")
    if style:
        pr.append(el("tblStyle", val=style.replace(" ", "")))
    pr.append(el("tblW", w=sum(widths), type="dxa"))
    if align in ("center", "right"):
        pr.append(el("jc", val=align))
    if indent:
        pr.append(el("tblInd", w=indent, type="dxa"))
    pr.append(el("tblLayout", type="fixed"))
    pr.append(
        el(
            "tblLook",
            val="04A0",
            firstRow=int((look or {}).get("first_row", 0)),
            lastRow=0,
            firstColumn=0,
            lastColumn=0,
            noHBand=int(not (look or {}).get("banded", False)),
            noVBand=1,
        )
    )
    if caption:
        pr.append(el("tblCaption", val=clean(caption, 200)))
    if old is not None:
        tbl.replace(old, pr)
    else:
        tbl.insert(0, pr)
    grid = tbl.find(qn("w:tblGrid"))
    for col in list(grid):
        grid.remove(col)
    for w in widths:
        grid.append(el("gridCol", w=w))


def style_cell(
    cell,
    width: int,
    *,
    fill: str | None = None,
    borders: dict | None = None,
    margins: tuple[int, int, int, int] | None = None,
    valign: str | None = None,
    span: int = 1,
) -> None:
    """Rewrite ``tcPr`` in schema order. ``margins`` = (top, left, bottom, right) in twips."""
    tc = cell._tc
    old = tc.find(qn("w:tcPr"))
    pr = el("tcPr")
    pr.append(el("tcW", w=width, type="dxa"))
    if span > 1:
        pr.append(el("gridSpan", val=span))
    b = _borders(borders, "tcBorders")
    if b is not None:
        pr.append(b)
    if fill:
        pr.append(el("shd", val="clear", color="auto", fill=hex6(fill)))
    if margins:
        m = el("tcMar")
        for side, v in zip(("top", "left", "bottom", "right"), margins, strict=True):
            m.append(el(side, w=max(0, int(v)), type="dxa"))
        pr.append(m)
    if valign:
        pr.append(el("vAlign", val=valign))
    if old is not None:
        tc.replace(old, pr)
    else:
        tc.insert(0, pr)


def row_props(row, *, header: bool = False, height: int | None = None, cant_split=True) -> None:
    trPr = row._tr.get_or_add_trPr()
    if cant_split:
        trPr.append(el("cantSplit"))
    if height:
        trPr.append(el("trHeight", val=int(height), hRule="atLeast"))
    if header:
        trPr.append(el("tblHeader"))


NO_BORDERS = {"top": None, "left": None, "bottom": None, "right": None}


def box_borders(colour: str, sz: int) -> dict:
    return {side: (colour, sz) for side in ("top", "left", "bottom", "right")}
