"""WCAG 2.x contrast (ADR 0017): relative luminance and contrast ratio, and a pass/fail table."""

from app.services.design_system.colour import to_rgba

AA = 4.5
AAA = 7.0


def _lin(c: int) -> float:
    s = c / 255
    return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4


def luminance(rgb: tuple[int, int, int]) -> float:
    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def _over(fg: tuple[int, int, int, float], bg: tuple[int, int, int]) -> tuple[int, int, int]:
    r, g, b, a = fg
    return tuple(round(c * a + k * (1 - a)) for c, k in zip((r, g, b), bg, strict=True))  # type: ignore[return-value]


def ratio_for(foreground: str, background: str) -> float:
    """Ratio between two stored colours. A translucent background is shown over white and a
    translucent foreground over the (flattened) background."""
    br, bgc, bb, ba = to_rgba(background)
    flat_bg = _over((br, bgc, bb, ba), (255, 255, 255))
    flat_fg = _over(to_rgba(foreground), flat_bg)
    return contrast_ratio(flat_fg, flat_bg)


def contrast_row(fg_name: str, fg: str, bg_name: str, bg: str, mode: str) -> dict:
    ratio = ratio_for(fg, bg)
    return {
        "foreground": fg_name,
        "background": bg_name,
        "foreground_value": fg,
        "background_value": bg,
        "mode": mode,
        "ratio": round(ratio, 2),
        "passes_aa": ratio >= AA,
        "passes_aaa": ratio >= AAA,
    }
