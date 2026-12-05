"""Charts as pictures for the Word export (ADR 0017, slice 2c): the 'Charts as pictures' option and
the automatic fall-back when a native chart part cannot be built.

Drawn with Pillow only, at 2x scale, using the Bitstream Vera font that ships with reportlab, so the
same input always gives the same bytes (no system fonts, no randomness, no timestamps)."""

import io
import math
from pathlib import Path

import reportlab
from PIL import Image, ImageDraw, ImageFont

from app.services.design_render.docx_chart import ChartStyle
from app.services.design_render.docx_xml import clean, hex6

SCALE = 2
LOGICAL_W, LOGICAL_H = 640, 360
_SUPER = 2  # draw at SCALE * _SUPER and reduce, for smooth edges
_FONT_PATH = Path(reportlab.__file__).parent / "fonts" / "Vera.ttf"


def _font(size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(_FONT_PATH), int(round(size)))


def _t(value, limit: int) -> str:
    """Text for the picture: sanitised, and without characters Vera has no glyph for (the
    ellipsis becomes three dots)."""
    return clean(value, limit).replace("…", "...")


def _fmt(x: float) -> str:
    if float(x).is_integer():
        return f"{int(x):,}"
    return f"{x:,.4g}" if abs(x) < 1000 else f"{x:,.0f}"


def _nice_scale(values: list[float]) -> tuple[float, float, list[float]]:
    lo, hi = min(0, *values), max(0, *values)
    if hi == lo:
        hi = lo + 1
    raw = (hi - lo) / 4
    exp = 10 ** math.floor(math.log10(raw))
    f = raw / exp
    step = (1 if f <= 1 else 2 if f <= 2 else 5 if f <= 5 else 10) * exp
    lo, hi = math.floor(lo / step) * step, math.ceil(hi / step) * step
    ticks, v = [], lo
    while v <= hi + step / 2 and len(ticks) < 12:
        ticks.append(round(v, 10))
        v += step
    return lo, hi, ticks


def _rgb(h: str) -> tuple[int, int, int]:
    h = hex6(h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def draw_chart_png(props: dict, style: ChartStyle, height: str = "md") -> tuple[bytes, int, int]:
    """-> ``(png bytes, pixel width, pixel height)`` for a validated chart's properties."""
    kind = props.get("chart_type", "bar")
    data = props["data"]
    cats = [_t(c, 30) for c in data["categories"]]
    series = [{"name": _t(s["name"], 40), "values": s["values"]} for s in data["series"]]
    h_logical = {"sm": 260, "md": LOGICAL_H, "lg": 440}.get(height, LOGICAL_H)
    k = SCALE * _SUPER
    w, h = LOGICAL_W * k, h_logical * k
    img = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(img)
    text = _rgb(style.text)
    grid = _rgb(style.grid)
    f_small, f_axis = _font(11 * k), _font(11 * k)
    legend_items = (
        [(c, i) for i, c in enumerate(cats)]
        if kind in ("pie", "donut")
        else [(s["name"], i) for i, s in enumerate(series)]
    )
    show_legend = props.get("show_legend", True) and (len(series) > 1 or kind in ("pie", "donut"))
    legend_h = (26 * k) if show_legend else 0

    if kind in ("pie", "donut"):
        _pie(d, style, kind, cats, series[0]["values"], w, h - legend_h, k, f_small)
    else:
        _axes(d, style, kind, cats, series, props, w, h - legend_h, k, f_axis, text, grid)
    if show_legend:
        _legend(d, style, legend_items, w, h, k, f_small, text)
    img = img.resize((w // _SUPER, h // _SUPER), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=False, dpi=(96 * SCALE, 96 * SCALE))
    return buf.getvalue(), img.width, img.height


def _legend(d, style, items, w, h, k, font, text) -> None:
    widths = [int(d.textlength(_t(name, 30), font=font)) + 28 * k for name, _ in items]
    total = sum(widths)
    x = max(8 * k, (w - total) // 2)
    y = h - 18 * k
    for (name, i), width in zip(items, widths, strict=True):
        d.rectangle([x, y - 5 * k, x + 10 * k, y + 5 * k], fill=_rgb(style.colour(i)))
        d.text((x + 15 * k, y), _t(name, 30), fill=text, font=font, anchor="lm")
        x += width


def _axes(d, style, kind, cats, series, props, w, h, k, font, text, grid) -> None:
    left = (58 + (16 if props.get("y_label") else 0)) * k
    top, right = 14 * k, 14 * k
    bottom = (34 + (18 if props.get("x_label") else 0)) * k
    pw, ph = w - left - right, h - top - bottom
    values = [v for s in series for v in s["values"]]
    lo, hi, ticks = _nice_scale(values)

    def y(v: float) -> float:
        return top + ph * (hi - v) / (hi - lo)

    for t in ticks:
        d.line([(left, y(t)), (w - right, y(t))], fill=grid, width=k)
        d.text((left - 6 * k, y(t)), _fmt(t), fill=text, font=font, anchor="rm")
    d.line([(left, y(0)), (w - right, y(0))], fill=text, width=k)
    n, ns = len(cats), len(series)
    gw = pw / n
    every = max(1, math.ceil(n / max(1, pw // (60 * k))))
    for i, c in enumerate(cats):
        if i % every == 0:
            label = c if len(c) <= 12 else c[:11] + "."
            d.text(
                (left + (i + 0.5) * gw, top + ph + 14 * k), label, fill=text, font=font, anchor="mm"
            )
    if kind == "bar":
        inner = gw * 0.76
        bw = inner / ns
        for si, s in enumerate(series):
            for i, v in enumerate(s["values"]):
                x0 = left + i * gw + (gw - inner) / 2 + si * bw
                d.rectangle(
                    [x0, y(max(v, 0)), x0 + max(bw - k, k), y(min(v, 0))],
                    fill=_rgb(style.colour(si)),
                )
    else:
        for si, s in enumerate(series):
            colour = _rgb(style.colour(si))
            pts = [(left + (i + 0.5) * gw, y(v)) for i, v in enumerate(s["values"])]
            if len(pts) > 1:
                d.line(pts, fill=colour, width=int(2.5 * k), joint="curve")
            for px, py in pts:
                d.ellipse([px - 4 * k, py - 4 * k, px + 4 * k, py + 4 * k], fill=colour)
    if props.get("x_label"):
        d.text(
            (left + pw / 2, h - 8 * k), _t(props["x_label"], 60), fill=text, font=font, anchor="mm"
        )
    if props.get("y_label"):
        label = _t(props["y_label"], 60)
        tw = int(d.textlength(label, font=font)) + 4 * k
        tmp = Image.new("RGBA", (tw, 16 * k), (255, 255, 255, 0))
        ImageDraw.Draw(tmp).text((tw // 2, 8 * k), label, fill=text, font=font, anchor="mm")
        tmp = tmp.rotate(90, expand=True)
        d._image.paste(tmp, (6 * k, int(top + ph / 2 - tmp.height / 2)), tmp)


def _pie(d, style, kind, cats, values, w, h, k, font) -> None:
    cx, cy = w / 2, h / 2
    r = min(w, h) / 2 - 14 * k
    total = sum(values)
    start = -90.0
    for i, v in enumerate(values):
        if v <= 0:
            continue
        sweep = v / total * 360
        d.pieslice(
            [cx - r, cy - r, cx + r, cy + r],
            start,
            start + sweep,
            fill=_rgb(style.colour(i)),
            outline=(255, 255, 255),
            width=2 * k,
        )
        mid = math.radians(start + sweep / 2)
        if sweep >= 14:
            rr = r * (0.78 if kind == "donut" else 0.6)
            d.text(
                (cx + rr * math.cos(mid), cy + rr * math.sin(mid)),
                f"{v / total * 100:.0f}%",
                fill=(255, 255, 255),
                font=font,
                anchor="mm",
            )
        start += sweep
    if kind == "donut":
        hole = r * 0.55
        d.ellipse([cx - hole, cy - hole, cx + hole, cy + hole], fill=(255, 255, 255))
