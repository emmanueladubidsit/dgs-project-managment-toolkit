"""Native, editable Word charts (ADR 0017, slice 2c; owner decision 4).

python-docx has no chart support, so the chart part is assembled here:

* the chart XML comes from python-pptx's chart writer (``CategoryChartData.xml_bytes``) and is
  styled with python-pptx's own chart API (theme colours, title, axis titles, legend, fonts);
* the embedded workbook is python-pptx's ``xlsx_blob`` (written with XlsxWriter), so Word's
  "Edit data" has real cells to open;
* both are attached to the Word package as generic parts (``/word/charts/chartN.xml`` and
  ``/word/embeddings/Microsoft_Excel_SheetN.xlsx``), related from the document part, and an inline
  drawing points at the chart.

The structure is checked by this project's tests (relationships, content types, XML, workbook
cells). **It has not been opened in Microsoft Word**; any failure here makes the renderer fall
back to a picture for that chart."""

from dataclasses import dataclass, field

from docx.opc.constants import CONTENT_TYPE as CT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.oxml import parse_xml
from lxml import etree
from pptx.chart.chart import Chart
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.oxml import parse_xml as pptx_parse_xml
from pptx.util import Pt

from app.services.design_render.docx_xml import clean, hex6

XLSX_CT = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
CHART_TYPES = {
    "bar": XL_CHART_TYPE.COLUMN_CLUSTERED,
    "line": XL_CHART_TYPE.LINE_MARKERS,
    "pie": XL_CHART_TYPE.PIE,
    "donut": XL_CHART_TYPE.DOUGHNUT,
}


@dataclass
class ChartStyle:
    """Colours and font taken from the sanitised theme (hex only)."""

    series: list[str] = field(default_factory=lambda: ["2563EB", "7C3AED", "0369A1", "15803D"])
    text: str = "0F172A"
    grid: str = "CBD5E1"
    font: str = "Arial"
    size_pt: float = 9.0

    def colour(self, i: int) -> str:
        return hex6(self.series[i % len(self.series)], "2563EB")


def chart_xml_and_workbook(props: dict, style: ChartStyle) -> tuple[bytes, bytes]:
    """The styled chart XML (without ``c:externalData``) and the workbook blob."""
    kind = props.get("chart_type", "bar")
    data = props["data"]
    cd = CategoryChartData()
    cd.categories = [clean(c, 60) for c in data["categories"]]
    for s in data["series"]:
        cd.add_series(clean(s["name"], 60), [float(v) for v in s["values"]])
    chart_type = CHART_TYPES[kind]
    chart_space = pptx_parse_xml(cd.xml_bytes(chart_type))
    chart = Chart(chart_space, None)
    _style_chart(chart, props, style, kind, len(data["series"]))
    _no_rounded_corners(chart_space)
    xml = etree.tostring(chart_space, xml_declaration=True, encoding="UTF-8", standalone=True)
    return xml, cd.xlsx_blob


def _rgb(hex_value: str) -> RGBColor:
    return RGBColor.from_string(hex6(hex_value))


def _style_chart(chart, props: dict, style: ChartStyle, kind: str, n_series: int) -> None:
    chart.font.size = Pt(style.size_pt)
    chart.font.name = style.font
    chart.font.color.rgb = _rgb(style.text)
    chart.has_title = True
    chart.chart_title.include_in_layout = False
    frame = chart.chart_title.text_frame
    frame.text = clean(props["title"], 80)
    run = frame.paragraphs[0].runs[0]
    run.font.size = Pt(style.size_pt + 3)
    run.font.bold = True
    run.font.name = style.font
    run.font.color.rgb = _rgb(style.text)
    plot = chart.plots[0]
    if kind in ("pie", "donut"):
        series = plot.series[0]
        for i in range(len(props["data"]["categories"])):
            fill = series.points[i].format.fill
            fill.solid()
            fill.fore_color.rgb = _rgb(style.colour(i))
        plot.has_data_labels = True
        labels = plot.data_labels
        labels.show_percentage = True
        labels.show_value = False
        labels.show_category_name = False
        labels.number_format = "0%"
        labels.number_format_is_linked = False
        labels.font.size = Pt(style.size_pt)
        labels.font.color.rgb = _rgb("FFFFFF")
        labels.font.bold = True
    else:
        for i, series in enumerate(plot.series):
            colour = _rgb(style.colour(i))
            if kind == "bar":
                series.format.fill.solid()
                series.format.fill.fore_color.rgb = colour
            else:
                series.format.line.color.rgb = colour
                series.format.line.width = Pt(2.25)
                series.smooth = False
                series.marker.style = XL_MARKER_STYLE.CIRCLE
                series.marker.size = 7
                series.marker.format.fill.solid()
                series.marker.format.fill.fore_color.rgb = colour
                series.marker.format.line.color.rgb = colour
        if kind == "bar":
            plot.gap_width = 60
        vaxis, caxis = chart.value_axis, chart.category_axis
        vaxis.has_major_gridlines = True
        vaxis.major_gridlines.format.line.color.rgb = _rgb(style.grid)
        vaxis.format.line.color.rgb = _rgb(style.grid)
        caxis.format.line.color.rgb = _rgb(style.grid)
        for axis, label in ((caxis, props.get("x_label")), (vaxis, props.get("y_label"))):
            if label:
                axis.has_title = True
                axis.axis_title.text_frame.text = clean(label, 60)
                axis.axis_title.text_frame.paragraphs[0].runs[0].font.size = Pt(style.size_pt)
    show_legend = props.get("show_legend", True) and (n_series > 1 or kind in ("pie", "donut"))
    chart.has_legend = bool(show_legend)
    if show_legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False


def _no_rounded_corners(chart_space) -> None:
    ns = "http://schemas.openxmlformats.org/drawingml/2006/chart"
    if chart_space.find(f"{{{ns}}}roundedCorners") is not None:
        return
    rounded = etree.SubElement(chart_space, f"{{{ns}}}roundedCorners")
    rounded.set("val", "0")
    chart_space.remove(rounded)
    anchor = chart_space.find(f"{{{ns}}}lang")
    if anchor is None:
        anchor = chart_space.find(f"{{{ns}}}date1904")
    if anchor is not None:
        anchor.addnext(rounded)
    else:
        chart_space.insert(0, rounded)


def attach_chart_part(document_part, props: dict, style: ChartStyle, number: int) -> str:
    """Create the chart and workbook parts, relate them, and return the document's chart rId."""
    from docx.opc.part import Part

    package = document_part.package
    xml, xlsx = chart_xml_and_workbook(props, style)
    chart_part = Part(PackURI(f"/word/charts/chart{number}.xml"), CT.DML_CHART, b"", package)
    xlsx_part = Part(
        PackURI(f"/word/embeddings/Microsoft_Excel_Sheet{number}.xlsx"), XLSX_CT, xlsx, package
    )
    rid_xlsx = chart_part.relate_to(xlsx_part, RT.PACKAGE)
    chart_space = pptx_parse_xml(xml)
    external = chart_space.get_or_add_externalData()
    external.rId = rid_xlsx
    chart_part._blob = etree.tostring(
        chart_space, xml_declaration=True, encoding="UTF-8", standalone=True
    )
    return document_part.relate_to(chart_part, RT.CHART)


_DRAWING = (
    '<w:drawing xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
    '<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="0" cy="0"/>'
    '<wp:effectExtent l="0" t="0" r="0" b="0"/><wp:docPr id="0" name=""/><wp:cNvGraphicFramePr/>'
    '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart">'
    '<c:chart r:id=""/></a:graphicData></a:graphic></wp:inline></w:drawing>'
)


def chart_drawing(rid: str, cx: int, cy: int, shape_id: int, name: str, alt: str):
    """The ``w:drawing`` element holding the inline chart (sizes in EMU)."""
    from docx.oxml.ns import qn

    drawing = parse_xml(_DRAWING)
    inline = drawing[0]
    extent = inline.find(qn("wp:extent"))
    extent.set("cx", str(int(cx)))
    extent.set("cy", str(int(cy)))
    doc_pr = inline.find(qn("wp:docPr"))
    doc_pr.set("id", str(shape_id))
    doc_pr.set("name", clean(name, 100))
    doc_pr.set("descr", clean(alt, 500))
    drawing.xpath(".//c:chart")[0].set(qn("r:id"), rid)
    return drawing
