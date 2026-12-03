"""Neutral built-in defaults (ADR 0017). Used only where the Markdown is silent, and always
recorded as ``source: "default"``; they are never presented as stated."""

ROLES = (
    "primary", "secondary", "accent", "background", "surface", "text", "muted_text",
    "border", "success", "warning", "danger", "info",
)  # fmt: skip

COLOURS_LIGHT = {
    "primary": "#2563eb", "secondary": "#64748b", "accent": "#7c3aed",
    "background": "#ffffff", "surface": "#f8fafc", "text": "#0f172a",
    "muted_text": "#475569", "border": "#cbd5e1", "success": "#15803d",
    "warning": "#b45309", "danger": "#b91c1c", "info": "#0369a1",
}  # fmt: skip

COLOURS_DARK = {
    "primary": "#60a5fa", "secondary": "#94a3b8", "accent": "#a78bfa",
    "background": "#0f172a", "surface": "#1e293b", "text": "#f1f5f9",
    "muted_text": "#94a3b8", "border": "#334155", "success": "#4ade80",
    "warning": "#fbbf24", "danger": "#f87171", "info": "#38bdf8",
}  # fmt: skip

STYLE_KEYS = ("display", "h1", "h2", "h3", "h4", "h5", "h6", "body", "small", "caption")

SIZES = {  # px
    "display": 48, "h1": 36, "h2": 30, "h3": 24, "h4": 20, "h5": 18, "h6": 16,
    "body": 16, "small": 14, "caption": 12,
}  # fmt: skip
WEIGHTS = {
    "display": 700, "h1": 700, "h2": 700, "h3": 600, "h4": 600, "h5": 600, "h6": 600,
    "body": 400, "small": 400, "caption": 400,
}  # fmt: skip
LINE_HEIGHTS = {  # unitless ratio
    "display": 1.1, "h1": 1.2, "h2": 1.25, "h3": 1.3, "h4": 1.35, "h5": 1.35, "h6": 1.35,
    "body": 1.5, "small": 1.5, "caption": 1.4,
}  # fmt: skip
LETTER_SPACING = {k: 0 for k in STYLE_KEYS}  # em
WEIGHT_SCALE = {"regular": 400, "medium": 500, "semibold": 600, "bold": 700}

FONTS = {
    "heading": {"value": "Arial", "stack": ["Arial"], "generic": "sans-serif"},
    "body": {"value": "Arial", "stack": ["Arial"], "generic": "sans-serif"},
    "mono": {"value": "Courier New", "stack": ["Courier New"], "generic": "monospace"},
}

SPACING = {"xs": 4, "sm": 8, "md": 16, "lg": 24, "xl": 32, "2xl": 48}  # px
RADII = {"sm": 4, "md": 6, "lg": 12, "full": 9999}
BORDER_WIDTHS = {"thin": 1, "medium": 2, "thick": 4}
SHADOWS = {
    "sm": "0px 1px 2px 0px #0000001a",
    "md": "0px 4px 6px -1px #0000001a",
    "lg": "0px 10px 15px -3px #0000001a",
}
BREAKPOINTS = {"sm": 640, "md": 768, "lg": 1024, "xl": 1280}
CONTENT_WIDTH = 1200

COMPONENTS = {
    "button": {"height": 40, "padding_x": 16, "padding_y": 8, "radius": 6},
    "input": {"height": 40, "border_width": 1, "radius": 6},  # border_color follows the border role
    "table": {"striped": False},
    "modal": {"width": 560, "radius": 12},
}

# Fonts that ship with common operating systems or Word; anything else is a web font.
SYSTEM_FONTS = {
    "arial", "arial black", "helvetica", "helvetica neue", "times new roman", "times",
    "georgia", "verdana", "tahoma", "trebuchet ms", "courier new", "courier", "menlo",
    "monaco", "consolas", "segoe ui", "calibri", "cambria", "garamond", "palatino",
    "impact", "comic sans ms", "lucida grande", "lucida console", "gill sans", "optima",
    "futura", "avenir", "avenir next", "sf pro", "sf mono", "system-ui", "blinkmacsystemfont",
    "apple system", "courier prime",
}  # fmt: skip
SERIF_FONTS = {
    "georgia", "times new roman", "times", "garamond", "palatino", "cambria", "merriweather",
    "playfair display", "lora", "pt serif", "source serif", "source serif pro", "baskerville",
}  # fmt: skip
