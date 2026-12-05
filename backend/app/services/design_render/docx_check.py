"""Structural self-check for generated ``.docx`` files (ADR 0017, slice 2c).

Opens the package with the standard library and lxml only and reports problems it can detect
without Microsoft Word: unreadable zip, XML that does not parse, parts without a content type,
relationships whose target is missing, duplicate drawing or bookmark ids, links to bookmarks that
do not exist, styles that are used but not defined, list numbers that are not defined, and chart
parts whose embedded workbook is missing or unreadable.

This is a smoke test, not a guarantee: **Word itself has not been used to open the output**."""

import io
import posixpath
import zipfile

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
C_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
SS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS = {"w": W, "r": R_NS, "wp": WP, "c": C_NS}


def _parse(z: zipfile.ZipFile, name: str, problems: list[str]):
    try:
        return etree.fromstring(z.read(name))
    except (etree.XMLSyntaxError, KeyError) as exc:
        problems.append(f"{name} is not well-formed XML ({exc}).")
        return None


def check_docx(blob: bytes) -> list[str]:
    """Return a list of problems (empty when nothing was found)."""
    problems: list[str] = []
    try:
        z = zipfile.ZipFile(io.BytesIO(blob))
    except zipfile.BadZipFile:
        return ["The file is not a valid zip package."]
    bad = z.testzip()
    if bad:
        problems.append(f"Zip member {bad} is corrupt.")
    names = set(z.namelist())
    if len(names) != len(z.namelist()):
        problems.append("The package contains duplicate part names.")
    trees: dict[str, etree._Element] = {}
    for name in sorted(names):
        if name.endswith((".xml", ".rels")):
            tree = _parse(z, name, problems)
            if tree is not None:
                trees[name] = tree

    # content types
    ct = trees.get("[Content_Types].xml")
    if ct is None:
        problems.append("[Content_Types].xml is missing.")
    else:
        defaults = {e.get("Extension").lower() for e in ct.findall(f"{{{CT_NS}}}Default")}
        overrides = {e.get("PartName") for e in ct.findall(f"{{{CT_NS}}}Override")}
        for name in names:
            if name == "[Content_Types].xml" or name.endswith("/"):
                continue
            ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
            if f"/{name}" not in overrides and ext not in defaults:
                problems.append(f"Part /{name} has no content type.")
        for part in overrides:
            if part.lstrip("/") not in names:
                problems.append(f"Content type override for a missing part {part}.")

    # relationships
    for name, tree in trees.items():
        if not name.endswith(".rels"):
            continue
        base = posixpath.dirname(posixpath.dirname(name))  # folder of the owning part
        for rel in tree.findall(f"{{{PKG_REL}}}Relationship"):
            if rel.get("TargetMode") == "External":
                continue
            target = rel.get("Target", "")
            path = (
                target.lstrip("/")
                if target.startswith("/")
                else posixpath.normpath(posixpath.join(base, target))
            )
            if path not in names:
                problems.append(
                    f"{name}: relationship {rel.get('Id')} points to missing part {path}."
                )

    doc = trees.get("word/document.xml")
    if doc is None:
        problems.append("word/document.xml is missing.")
        return problems

    # drawing and bookmark ids, links, styles, numbering
    ids = [e.get("id") for e in doc.iter(f"{{{WP}}}docPr")]
    if len(ids) != len(set(ids)):
        problems.append("Drawing ids (wp:docPr) are not unique.")
    starts = doc.findall(".//w:bookmarkStart", NS)
    bm_ids = [e.get(f"{{{W}}}id") for e in starts]
    bm_names = [e.get(f"{{{W}}}name") for e in starts]
    if len(bm_ids) != len(set(bm_ids)):
        problems.append("Bookmark ids are not unique.")
    if len(bm_names) != len(set(bm_names)):
        problems.append("Bookmark names are not unique.")
    if {e.get(f"{{{W}}}id") for e in doc.findall(".//w:bookmarkEnd", NS)} != set(bm_ids):
        problems.append("Bookmark starts and ends do not match.")
    for h in doc.findall(".//w:hyperlink", NS):
        anchor = h.get(f"{{{W}}}anchor")
        if anchor is not None and anchor not in bm_names:
            problems.append(f"A link points to the missing bookmark '{anchor}'.")
    styles = trees.get("word/styles.xml")
    if styles is not None:
        defined = {s.get(f"{{{W}}}styleId") for s in styles.findall("w:style", NS)}
        used = set()
        for part_name in (
            "word/document.xml",
            *[n for n in trees if n.startswith(("word/header", "word/footer"))],
        ):
            for tag in ("pStyle", "rStyle", "tblStyle"):
                used |= {e.get(f"{{{W}}}val") for e in trees[part_name].iter(f"{{{W}}}{tag}")}
        for sid in sorted(used - defined):
            problems.append(f"Style '{sid}' is used but not defined.")
    numbering = trees.get("word/numbering.xml")
    if numbering is not None:
        defined_nums = {n.get(f"{{{W}}}numId") for n in numbering.findall("w:num", NS)}
        used_nums = {e.get(f"{{{W}}}val") for e in doc.findall(".//w:numPr/w:numId", NS)}
        for nid in sorted(used_nums - defined_nums):
            problems.append(f"List number {nid} is used but not defined.")

    # charts and their workbooks
    rels_doc = trees.get("word/_rels/document.xml.rels")
    chart_rids = {e.get(f"{{{R_NS}}}id") for e in doc.iter(f"{{{C_NS}}}chart")}
    if rels_doc is not None:
        known = {r.get("Id") for r in rels_doc.findall(f"{{{PKG_REL}}}Relationship")}
        for rid in chart_rids - known:
            problems.append(f"A chart refers to the missing relationship {rid}.")
    for name, tree in trees.items():
        if not name.startswith("word/charts/chart") or not name.endswith(".xml"):
            continue
        if tree.tag != f"{{{C_NS}}}chartSpace":
            problems.append(f"{name} is not a chartSpace.")
            continue
        ext = tree.find("c:externalData", NS)
        rels_name = f"word/charts/_rels/{posixpath.basename(name)}.rels"
        if ext is None or rels_name not in trees:
            problems.append(f"{name} has no embedded workbook, so Word cannot edit its data.")
            continue
        rid = ext.get(f"{{{R_NS}}}id")
        target = None
        for rel in trees[rels_name].findall(f"{{{PKG_REL}}}Relationship"):
            if rel.get("Id") == rid:
                target = posixpath.normpath(posixpath.join("word/charts", rel.get("Target")))
        if target is None or target not in names:
            problems.append(f"{name}: the workbook relationship {rid} is broken.")
            continue
        try:
            wb = zipfile.ZipFile(io.BytesIO(z.read(target)))
            if "xl/worksheets/sheet1.xml" not in wb.namelist():
                problems.append(f"{target} has no first worksheet.")
        except zipfile.BadZipFile:
            problems.append(f"{target} is not a valid workbook.")
    return problems


def workbook_cells(blob: bytes) -> dict[str, object]:
    """Cell values of the first sheet of an embedded workbook (``{"A1": "Category", "B2": 3.0}``)
    read from its XML, so tests can check the data without a spreadsheet library."""
    wb = zipfile.ZipFile(io.BytesIO(blob))
    shared: list[str] = []
    if "xl/sharedStrings.xml" in wb.namelist():
        root = etree.fromstring(wb.read("xl/sharedStrings.xml"))
        for si in root.findall(f"{{{SS}}}si"):
            shared.append("".join(t.text or "" for t in si.iter(f"{{{SS}}}t")))
    sheet = etree.fromstring(wb.read("xl/worksheets/sheet1.xml"))
    cells: dict[str, object] = {}
    for c in sheet.iter(f"{{{SS}}}c"):
        v = c.find(f"{{{SS}}}v")
        if v is None:
            inline = c.find(f"{{{SS}}}is")
            if inline is not None:
                cells[c.get("r")] = "".join(t.text or "" for t in inline.iter(f"{{{SS}}}t"))
            continue
        cells[c.get("r")] = shared[int(v.text)] if c.get("t") == "s" else float(v.text)
    return cells
