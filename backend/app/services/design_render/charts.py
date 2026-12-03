"""Charts as inline SVG drawn here (no library). Colours come only from CSS classes that read
theme variables (``s0``..``s5``); text is escaped; numbers are the validated inline data."""

import math
from html import escape

H = {"sm": 200, "md": 280, "lg": 360}
W = 480
SERIES_CLASSES = 6


def esc(s) -> str:
    return escape(str(s), quote=True)


def fmt(x: float) -> str:
    if float(x).is_integer():
        return f"{int(x):,}"
    return f"{x:,.4g}" if abs(x) < 1000 else f"{x:,.0f}"


def _f(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".")


def _nice_step(raw: float) -> float:
    exp = 10 ** math.floor(math.log10(raw))
    f = raw / exp
    nf = 1 if f <= 1 else 2 if f <= 2 else 5 if f <= 5 else 10
    return nf * exp


def _scale(values: list[float]) -> tuple[float, float, list[float]]:
    lo, hi = min(0, *values), max(0, *values)
    if hi == lo:
        hi = lo + 1
    step = _nice_step((hi - lo) / 4)
    lo, hi = math.floor(lo / step) * step, math.ceil(hi / step) * step
    ticks, v = [], lo
    while v <= hi + step / 2 and len(ticks) < 12:
        ticks.append(round(v, 10))
        v += step
    return lo, hi, ticks


def _short(label: str, n: int = 12) -> str:
    return label if len(label) <= n else label[: n - 1] + "…"


def _legend(items: list[tuple[int, str]]) -> str:
    lis = "".join(
        f'<li><span class="dgs-sw w{i % SERIES_CLASSES}" aria-hidden="true"></span>{esc(t)}</li>'
        for i, t in items
    )
    return f'<ul class="dgs-legend">{lis}</ul>'


def _axes_chart(kind, cats, series, height, x_label, y_label, uid) -> str:
    h = H[height]
    left = 52 + (16 if y_label else 0)
    top, right = 12, 12
    bottom = 30 + (18 if x_label else 0)
    pw, ph = W - left - right, h - top - bottom
    all_vals = [v for s in series for v in s["values"]]
    lo, hi, ticks = _scale(all_vals)

    def y(v):
        return top + ph * (hi - v) / (hi - lo)

    parts = []
    for t in ticks:
        parts.append(
            f'<line class="dgs-grid" x1="{left}" x2="{W - right}" y1="{_f(y(t))}" y2="{_f(y(t))}"/>'
        )
        parts.append(
            f'<text class="dgs-ax" x="{left - 6}" y="{_f(y(t) + 4)}" text-anchor="end">{esc(fmt(t))}</text>'
        )
    parts.append(
        f'<line class="dgs-axis" x1="{left}" x2="{W - right}" y1="{_f(y(0))}" y2="{_f(y(0))}"/>'
    )
    n, ns = len(cats), len(series)
    gw = pw / n
    every = max(1, math.ceil(n / max(1, pw // 56)))
    for i, c in enumerate(cats):
        if i % every == 0:
            parts.append(
                f'<text class="dgs-ax" x="{_f(left + (i + 0.5) * gw)}" y="{top + ph + 16}" text-anchor="middle">{esc(_short(c))}</text>'
            )
    if kind == "bar":
        inner = gw * 0.76
        bw = inner / ns
        for si, s in enumerate(series):
            for i, v in enumerate(s["values"]):
                x = left + i * gw + (gw - inner) / 2 + si * bw
                top_y, base = y(max(v, 0)), y(min(v, 0))
                parts.append(
                    f'<rect class="dgs-bar s{si % SERIES_CLASSES}" x="{_f(x)}" y="{_f(top_y)}" '
                    f'width="{_f(max(bw - 1, 1))}" height="{_f(max(base - top_y, 0))}">'
                    f"<title>{esc(s['name'])}, {esc(cats[i])}: {esc(fmt(v))}</title></rect>"
                )
    else:
        for si, s in enumerate(series):
            pts = " ".join(
                f"{_f(left + (i + 0.5) * gw)},{_f(y(v))}" for i, v in enumerate(s["values"])
            )
            parts.append(f'<polyline class="dgs-line l{si % SERIES_CLASSES}" points="{pts}"/>')
            for i, v in enumerate(s["values"]):
                parts.append(
                    f'<circle class="dgs-dot s{si % SERIES_CLASSES}" cx="{_f(left + (i + 0.5) * gw)}" cy="{_f(y(v))}" r="3.5">'
                    f"<title>{esc(s['name'])}, {esc(cats[i])}: {esc(fmt(v))}</title></circle>"
                )
    if x_label:
        parts.append(
            f'<text class="dgs-ax dgs-ax-title" x="{_f(left + pw / 2)}" y="{h - 4}" text-anchor="middle">{esc(x_label)}</text>'
        )
    if y_label:
        parts.append(
            f'<text class="dgs-ax dgs-ax-title" transform="rotate(-90 12 {_f(top + ph / 2)})" x="12" y="{_f(top + ph / 2)}" text-anchor="middle">{esc(y_label)}</text>'
        )
    return f'viewBox="0 0 {W} {h}"', "".join(parts)  # type: ignore[return-value]


def _arc(cx, cy, r, a0, a1):
    x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
    x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
    return x0, y0, x1, y1, 1 if a1 - a0 > math.pi else 0


def _pie(kind, cats, values) -> tuple[str, str]:
    cx = cy = 120
    outer, inner = 108, 62
    total = sum(values)
    parts, angle = [], -math.pi / 2
    live = [i for i, v in enumerate(values) if v > 0]
    for i, v in enumerate(values):
        if v <= 0:
            continue
        pct = v / total * 100
        title = f"<title>{esc(cats[i])}: {esc(fmt(v))} ({pct:.1f}%)</title>"
        cls = f"dgs-slice s{i % SERIES_CLASSES}"
        if len(live) == 1:
            if kind == "pie":
                parts.append(
                    f'<circle class="{cls}" cx="{cx}" cy="{cy}" r="{outer}">{title}</circle>'
                )
            else:
                d = (
                    f"M{cx - outer} {cy}A{outer} {outer} 0 1 1 {cx + outer} {cy}A{outer} {outer} 0 1 1 {cx - outer} {cy}Z"
                    f"M{cx - inner} {cy}A{inner} {inner} 0 1 0 {cx + inner} {cy}A{inner} {inner} 0 1 0 {cx - inner} {cy}Z"
                )
                parts.append(f'<path class="{cls}" fill-rule="evenodd" d="{d}">{title}</path>')
            continue
        a1 = angle + v / total * 2 * math.pi
        x0, y0, x1, y1, large = _arc(cx, cy, outer, angle, a1)
        if kind == "pie":
            d = f"M{cx} {cy}L{_f(x0)} {_f(y0)}A{outer} {outer} 0 {large} 1 {_f(x1)} {_f(y1)}Z"
        else:
            ix0, iy0, ix1, iy1, _ = _arc(cx, cy, inner, angle, a1)
            d = (
                f"M{_f(x0)} {_f(y0)}A{outer} {outer} 0 {large} 1 {_f(x1)} {_f(y1)}"
                f"L{_f(ix1)} {_f(iy1)}A{inner} {inner} 0 {large} 0 {_f(ix0)} {_f(iy0)}Z"
            )
        parts.append(f'<path class="{cls}" d="{d}">{title}</path>')
        angle = a1
    return 'viewBox="0 0 240 240"', "".join(parts)


def render_chart(uid: str, props: dict) -> str:
    """``uid`` is the validated component id; ``props`` a validated chart's properties."""
    kind = props.get("chart_type", "bar")
    data = props["data"]
    cats, series = data["categories"], data["series"]
    title = props["title"]
    desc = props.get("description") or ""
    summary = f"{kind.capitalize()} chart with {len(cats)} categories ({_short(cats[0], 20)} to {_short(cats[-1], 20)}) and {len(series)} series."
    full_desc = f"{desc} {summary}".strip()
    if kind in ("pie", "donut"):
        view, body = _pie(kind, cats, series[0]["values"])
        total = sum(series[0]["values"])
        legend = _legend(
            [
                (i, f"{c}: {fmt(v)} ({v / total * 100:.0f}%)")
                for i, (c, v) in enumerate(zip(cats, series[0]["values"], strict=True))
            ]
        )
        cls = "dgs-svg dgs-svg-round"
    else:
        view, body = _axes_chart(
            kind,
            cats,
            series,
            props.get("height", "md"),
            props.get("x_label"),
            props.get("y_label"),
            uid,
        )
        legend = _legend([(i, s["name"]) for i, s in enumerate(series)]) if len(series) > 1 else ""
        cls = "dgs-svg"
    if not props.get("show_legend", True):
        legend = ""
    svg = (
        f'<svg class="{cls}" {view} role="img" aria-labelledby="n-{uid}-t n-{uid}-d" focusable="false">'
        f'<title id="n-{uid}-t">{esc(title)}</title><desc id="n-{uid}-d">{esc(full_desc)}</desc>{body}</svg>'
    )
    head = "".join(f'<th scope="col">{esc(s["name"])}</th>' for s in series)
    rows = "".join(
        f'<tr><th scope="row">{esc(c)}</th>'
        + "".join(f"<td>{esc(fmt(s['values'][i]))}</td>" for s in series)
        + "</tr>"
        for i, c in enumerate(cats)
    )
    table = f'<table class="dgs-sr"><caption>{esc(title)}</caption><thead><tr><th scope="col">Category</th>{head}</tr></thead><tbody>{rows}</tbody></table>'
    return f'<figure class="dgs-chart"><figcaption class="dgs-chart-title">{esc(title)}</figcaption>{svg}{legend}{table}</figure>'
