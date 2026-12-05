"""Component and action registry (ADR 0017, slice 2b): the single source of truth for what a page
spec may contain. The validator, the HTML renderer and ``GET /api/design-components`` (which the
editor is generated from) all read this module; nothing else lists components or properties."""

from dataclasses import dataclass

from app.services.design_system.defaults import ROLES

# ---------------------------------------------------------------- shared vocabularies
ID_PATTERN = r"^[a-z0-9_-]{1,40}$"
STATE_KEY_PATTERN = r"^[a-z][a-z0-9_]{0,29}$"
SHOW_IF_PATTERN = r"^!?[a-z][a-z0-9_]{0,29}$"

ALIGN = ("start", "center", "end", "stretch")
JUSTIFY = ("start", "center", "end", "between", "around")
SPACE = ("none", "xs", "sm", "md", "lg", "xl", "2xl")
WIDTH = ("auto", "full", "narrow", "medium", "wide")
RADIUS = ("none", "sm", "md", "lg", "full")
SHADOW = ("none", "sm", "md", "lg")
TONES = ("info", "success", "warning", "danger")
VIEWPORTS = ("desktop", "tablet", "phone")
PAGE_SIZES = ("A4", "Letter")  # Word page setup (slice 2c)
ORIENTATIONS = ("portrait", "landscape")
MARGINS = ("narrow", "normal", "wide")
IMAGE_FITS = ("cover", "contain")
IMAGE_ID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
CHART_TYPES = ("bar", "line", "pie", "donut")
INPUT_TYPES = (
    "text", "password", "email", "number", "select", "checkbox", "radio", "switch", "textarea",
)  # fmt: skip
PATTERNS = ("none", "digits", "letters", "alphanumeric", "email", "phone", "https_url")
COLUMN_RATIOS = ("1-1", "1-2", "2-1", "1-3", "3-1", "1-1-1", "1-2-1", "2-1-1", "1-1-1-1")
EVENTS = ("click", "change", "submit", "load")

KINDS = (
    "text", "enum", "bool", "number", "list", "table-data", "chart-data", "color-role", "space",
    "screen-ref", "link", "node-ref", "image-ref",
)  # fmt: skip


@dataclass(frozen=True)
class Prop:
    name: str
    label: str
    kind: str
    default: object = None
    required: bool = False
    max_length: int | None = None
    options: tuple[str, ...] | None = None
    minimum: float | None = None
    maximum: float | None = None
    integer: bool = False
    pattern: str | None = None  # regular expression the whole text must match
    inline: bool = False  # text may use **bold**, *italic* and [label](link)
    multiline: bool = False
    max_items: int | None = None
    item_fields: tuple["Prop", ...] | None = None  # list of objects; None = list of plain text
    item_max_length: int | None = None  # for lists of plain text
    ref_types: tuple[str, ...] | None = None  # node-ref: the referenced node must be one of these
    help: str | None = None

    def to_dict(self) -> dict:
        d: dict = {
            "name": self.name, "label": self.label, "kind": self.kind,
            "options": list(self.options) if self.options else None,
            "default": self.default, "required": self.required, "maxLength": self.max_length,
        }  # fmt: skip
        if self.kind == "number":
            d.update(min=self.minimum, max=self.maximum, integer=self.integer)
        if self.kind == "text":
            d.update(pattern=self.pattern, inline=self.inline, multiline=self.multiline)
        if self.kind in ("list", "table-data"):
            d["max_items"] = self.max_items
        if self.kind == "list":
            d["item_fields"] = [f.to_dict() for f in self.item_fields] if self.item_fields else None
            d["item_max_length"] = self.item_max_length
        if self.kind == "node-ref":
            d["ref_types"] = list(self.ref_types) if self.ref_types else None
        if self.help:
            d["help"] = self.help
        return d


def _t(name, label, max_length, **kw):
    return Prop(name, label, "text", max_length=max_length, **kw)


def _e(name, label, options, default=None, **kw):
    return Prop(name, label, "enum", default=default, options=tuple(options), **kw)


def _b(name, label, default=False, **kw):
    return Prop(name, label, "bool", default=default, **kw)


def _n(name, label, minimum, maximum, default=None, integer=True, **kw):
    return Prop(name, label, "number", default=default, minimum=minimum, maximum=maximum,
                integer=integer, **kw)  # fmt: skip


def _space(name, label, default=None):
    return Prop(name, label, "space", default=default, options=SPACE)


def _role(name, label, default=None):
    return Prop(name, label, "color-role", default=default, options=tuple(ROLES))


# A navigation entry: label plus either a screen of this document or an https link.
NAV_ITEM = (
    _t("label", "Label", 40, required=True),
    Prop("screen", "Screen", "screen-ref", help="Opens this screen of the document."),
    Prop("href", "Link", "link", help="'#screen:<id>' or an https: URL. Use screen or link, not both."),
    _b("current", "Shown as the current page"),
)  # fmt: skip

LAYOUT_PROPS = (
    _e("align", "Align items", ALIGN),
    _e("justify", "Justify content", JUSTIFY),
    _space("gap", "Gap"),
    _space("padding", "Padding"),
    _e("width", "Width", WIDTH, "auto"),
    _role("background", "Background"),
    _e("radius", "Corner radius", RADIUS),
    _e("shadow", "Shadow", SHADOW),
)
COMMON_PROPS = (
    Prop("show_if", "Show only when state key is set", "text", max_length=31,
         pattern=SHOW_IF_PATTERN, help="A state key; prefix with ! to show when it is not set."),
)  # fmt: skip


@dataclass(frozen=True)
class Component:
    type: str
    label: str
    category: str
    description: str
    props: tuple[Prop, ...] = ()
    children: tuple[str, ...] | str | None = None  # None: no children; "any"; or only these types
    min_children: int = 0
    max_children: int = 50
    parents: tuple[str, ...] | None = None  # None: may sit anywhere; else only inside these
    actions: tuple[tuple[str, tuple[str, ...]], ...] = ()  # (event, allowed action types)

    @property
    def all_props(self) -> tuple[Prop, ...]:
        return self.props + COMMON_PROPS

    def prop(self, name: str) -> Prop | None:
        return next((p for p in self.all_props if p.name == name), None)

    def events(self) -> dict[str, tuple[str, ...]]:
        return dict(self.actions)


# ---------------------------------------------------------------- actions (declarative)
@dataclass(frozen=True)
class ActionDef:
    type: str
    label: str
    description: str
    params: tuple[Prop, ...] = ()

    def to_dict(self) -> dict:
        return {"type": self.type, "label": self.label, "description": self.description,
                "params": [p.to_dict() for p in self.params]}  # fmt: skip


def _ref(name, label, *types, required=True):
    return Prop(name, label, "node-ref", required=required, ref_types=types or None)


def _key(name="key"):
    return _t(name, "State key", 30, required=True, pattern=STATE_KEY_PATTERN)


ACTIONS: dict[str, ActionDef] = {a.type: a for a in (
    ActionDef("navigate", "Go to screen", "Shows another screen of the document.",
              (Prop("screen", "Screen", "screen-ref", required=True),)),
    ActionDef("back", "Go back", "Returns to the previously shown screen."),
    ActionDef("open_modal", "Open dialog", "Opens a modal; focus returns to the opener on close.",
              (_ref("target", "Dialog", "modal"),)),
    ActionDef("close_modal", "Close dialog", "Closes the named modal, or the one that is open.",
              (_ref("target", "Dialog", "modal", required=False),)),
    ActionDef("toggle", "Expand or collapse", "Toggles a collapsible section.",
              (_ref("target", "Collapsible", "collapsible"),)),
    ActionDef("switch_tab", "Switch tab", "Selects a tab of a tab set.",
              (_ref("target", "Tabs", "tabs"), _ref("tab", "Tab", "tab"))),
    ActionDef("toggle_menu", "Open or close menu", "Opens or closes a side menu or navigation bar.",
              (_ref("target", "Menu", "side_menu", "navbar"),)),
    ActionDef("show_toast", "Show message", "Shows a short toast message.",
              (_t("text", "Message", 120, required=True),
               _e("kind", "Kind", TONES, "info"))),  # fmt: skip
    ActionDef("set_value", "Set value", "Stores a text value under a state key.",
              (_key(), _t("value", "Value", 100, required=True))),
    ActionDef("toggle_state", "Toggle state", "Flips a state key on or off.", (_key(),)),
    ActionDef("add_row", "Add table row", "Adds a demonstration row to a table.",
              (_ref("target", "Table", "table"),
               Prop("cells", "Cells", "list", required=True, max_items=12, item_max_length=120))),
    ActionDef("remove_row", "Remove table row", "Removes the last row of a table.",
              (_ref("target", "Table", "table"),)),
    ActionDef("simulate_loading", "Simulate loading",
              "Shows a skeleton over the target (or the screen) for a while; scaled by the loading speed.",
              (_n("ms", "Milliseconds", 100, 10000, 1000, required=True),
               _ref("target", "Target", required=False))),  # fmt: skip
    ActionDef("submit_form", "Submit form", "Fake submit with a success or error outcome message.",
              (_e("outcome", "Outcome", ("success", "error"), "success", required=True),
               _t("message", "Message", 160, required=True))),  # fmt: skip
)}  # fmt: skip

CLICK_ACTIONS = tuple(t for t in ACTIONS if t != "submit_form")
CHANGE_ACTIONS = ("set_value", "toggle_state", "show_toast", "simulate_loading")
SUBMIT_ACTIONS = ("submit_form", "navigate", "show_toast", "close_modal", "set_value",
                  "toggle_state")  # fmt: skip
LOAD_ACTIONS = ("simulate_loading", "show_toast", "set_value", "toggle_state")
CONTAINER_EVENTS = (("load", LOAD_ACTIONS),)

_ANY = "any"

# ---------------------------------------------------------------- components
_COMPONENTS: list[Component] = [
    # layout
    Component(
        "stack",
        "Stack",
        "layout",
        "Vertical flow of children.",
        LAYOUT_PROPS,
        _ANY,
        actions=CONTAINER_EVENTS,
    ),
    Component(
        "row",
        "Row",
        "layout",
        "Horizontal flow of children; wraps on narrow screens.",
        (*LAYOUT_PROPS, _b("wrap", "Wrap children", True)),
        _ANY,
        actions=CONTAINER_EVENTS,
    ),
    Component(
        "columns",
        "Columns",
        "layout",
        "Side-by-side columns in a ratio; stack on narrow screens.",
        (_e("ratios", "Column ratios", COLUMN_RATIOS, "1-1"), *LAYOUT_PROPS[2:]),
        _ANY,
        actions=CONTAINER_EVENTS,
    ),  # fmt: skip
    Component(
        "grid",
        "Grid",
        "layout",
        "Equal columns that reflow on narrow screens.",
        (_n("columns", "Columns", 1, 6, 3), *LAYOUT_PROPS[2:]),
        _ANY,
        actions=CONTAINER_EVENTS,
    ),  # fmt: skip
    Component(
        "section",
        "Section",
        "layout",
        "A titled region of a screen.",
        (_t("title", "Title", 120), *LAYOUT_PROPS),
        _ANY,
        actions=CONTAINER_EVENTS,
    ),
    Component(
        "card",
        "Card",
        "layout",
        "A bordered surface grouping related content.",
        (_t("title", "Title", 120), *LAYOUT_PROPS),
        _ANY,
        actions=(("click", CLICK_ACTIONS), ("load", LOAD_ACTIONS)),
    ),
    # content
    Component(
        "heading",
        "Heading",
        "content",
        "A heading (level 1 to 6).",
        (
            _t("text", "Text", 200, required=True),
            _n("level", "Level", 1, 6, 2),
            _e("align", "Align", ("start", "center", "end"), "start"),
            _role("color", "Colour"),
        ),
    ),  # fmt: skip
    Component(
        "text",
        "Text",
        "content",
        "A paragraph. Supports **bold**, *italic* and [label](link).",
        (
            _t("text", "Text", 2000, required=True, inline=True, multiline=True),
            _e("style", "Style", ("body", "lead", "small", "caption"), "body"),
            _e("align", "Align", ("start", "center", "end"), "start"),
            _role("color", "Colour"),
        ),
    ),  # fmt: skip
    Component(
        "list",
        "List",
        "content",
        "A bulleted or numbered list.",
        (
            Prop("items", "Items", "list", required=True, max_items=30, item_max_length=200),
            _b("ordered", "Numbered"),
        ),
    ),  # fmt: skip
    Component(
        "divider", "Divider", "content", "A horizontal rule.", (_space("margin", "Margin", "md"),)
    ),
    Component(
        "spacer",
        "Spacer",
        "content",
        "Empty vertical space from the spacing scale.",
        (_space("size", "Size", "md"),),
    ),
    Component(
        "badge",
        "Badge",
        "content",
        "A small label.",
        (
            _t("text", "Text", 40, required=True),
            _e("tone", "Tone", (*TONES, "primary", "neutral"), "neutral"),
        ),
        actions=(("click", CLICK_ACTIONS),),
    ),  # fmt: skip
    Component(
        "avatar",
        "Avatar",
        "content",
        "A circle with initials.",
        (
            _t("name", "Name", 60, required=True),
            _e("size", "Size", ("sm", "md", "lg"), "md"),
            _role("background", "Background"),
        ),
        actions=(("click", CLICK_ACTIONS),),
    ),  # fmt: skip
    Component(
        "alert",
        "Alert / callout",
        "content",
        "A highlighted message.",
        (
            _t("title", "Title", 80),
            _t("text", "Text", 400, required=True, inline=True),
            _e("tone", "Tone", TONES, "info"),
        ),
    ),  # fmt: skip
    Component(
        "image",
        "Image",
        "content",
        "An uploaded picture, or a labelled placeholder until one is chosen. Alt text is "
        "required unless the image is marked decorative.",
        (
            Prop(
                "image_id",
                "Image",
                "image-ref",
                help="An image uploaded with POST /api/design-images.",
            ),
            _t("alt", "Alt text", 160, help="Required unless the image is decorative."),
            _b("decorative", "Decorative (no alt text needed)"),
            _e("fit", "Fit", IMAGE_FITS, "cover"),
            _e("aspect", "Aspect ratio", ("1-1", "4-3", "16-9", "3-1"), "16-9"),
            _e("width", "Width", WIDTH, "full"),
            _t("caption", "Caption", 160),
            _e("radius", "Corner radius", RADIUS),
        ),
    ),  # fmt: skip
    # navigation
    Component(
        "navbar",
        "Top navigation bar",
        "navigation",
        "A site header with a brand and links.",
        (
            _t("brand", "Brand", 60, required=True),
            Prop("items", "Links", "list", max_items=8, item_fields=NAV_ITEM),
        ),
        ("button", "avatar", "badge", "input"),
        max_children=4,
    ),  # fmt: skip
    Component(
        "side_menu",
        "Side menu",
        "navigation",
        "A vertical menu; collapses on narrow screens.",
        (
            _t("title", "Title", 40, default="Menu"),
            Prop("items", "Links", "list", required=True, max_items=20, item_fields=NAV_ITEM),
        ),
    ),  # fmt: skip
    Component(
        "tabs",
        "Tabs",
        "navigation",
        "A tab set; each child is a tab.",
        (),
        ("tab",),
        min_children=1,
        max_children=8,
    ),
    Component(
        "tab",
        "Tab",
        "navigation",
        "One tab and its panel.",
        (_t("label", "Label", 40, required=True),),
        _ANY,
        parents=("tabs",),
    ),
    Component(
        "breadcrumb",
        "Breadcrumb",
        "navigation",
        "The path to the current screen.",
        (Prop("items", "Items", "list", required=True, max_items=6, item_fields=NAV_ITEM),),
    ),
    Component(
        "pagination",
        "Pagination",
        "navigation",
        "Page controls (a demonstration; tables page themselves).",
        (_n("pages", "Pages", 1, 50, 5, required=True), _n("current", "Current page", 1, 50, 1)),
    ),  # fmt: skip
    Component(
        "footer",
        "Footer",
        "navigation",
        "A page footer.",
        (
            _t("text", "Text", 200),
            Prop("items", "Links", "list", max_items=8, item_fields=NAV_ITEM),
        ),
    ),  # fmt: skip
    # inputs
    Component(
        "button",
        "Button",
        "inputs",
        "A button that runs actions.",
        (
            _t("label", "Label", 60, required=True),
            _e("variant", "Variant", ("primary", "secondary", "ghost", "danger"), "primary"),
            _e("size", "Size", ("sm", "md", "lg"), "md"),
            _b("full_width", "Full width"),
            _b("disabled", "Disabled"),
            _b("submit", "Submits the surrounding form"),
        ),
        actions=(("click", CLICK_ACTIONS),),
    ),  # fmt: skip
    Component(
        "input",
        "Input",
        "inputs",
        "A form control with label, hint and error.",
        (
            _t("label", "Label", 80, required=True),
            _t(
                "name",
                "State key",
                30,
                required=True,
                pattern=STATE_KEY_PATTERN,
                help="Names the value; other components can show or hide on it.",
            ),
            _e("input_type", "Type", INPUT_TYPES, "text"),
            _t("placeholder", "Placeholder", 80),
            _t("hint", "Hint", 160),
            _t("error", "Error message (shown as an error state)", 160),
            _b("required", "Required"),
            _b("disabled", "Disabled"),
            _t("value", "Initial value", 200),
            _b("checked", "Initially on (checkbox, switch)"),
            Prop("options", "Options (select, radio)", "list", max_items=20, item_max_length=60),
            _n("rows", "Rows (textarea)", 2, 12, 4),
            _n("min_length", "Minimum length", 0, 500),
            _n("max_length", "Maximum length", 1, 500),
            _n("min", "Minimum (number)", -1000000, 1000000, integer=False),
            _n("max", "Maximum (number)", -1000000, 1000000, integer=False),
            _e("pattern", "Format", PATTERNS, "none"),
            _ref("match", "Must match input", "input", required=False),
        ),
        actions=(("change", CHANGE_ACTIONS),),
    ),  # fmt: skip
    Component(
        "form",
        "Form",
        "inputs",
        "Groups inputs; validates before it submits.",
        (_b("disable_until_valid", "Disable submit until valid", True), *LAYOUT_PROPS[2:5]),
        _ANY,
        actions=(("submit", SUBMIT_ACTIONS),),
    ),  # fmt: skip
    # surfaces
    Component(
        "modal",
        "Dialog",
        "surfaces",
        "A modal dialog opened by an action.",
        (
            _t("title", "Title", 80, required=True),
            _e("size", "Size", ("sm", "md", "lg"), "md"),
            _b("dismissible", "Closes on Esc and backdrop click", True),
        ),
        _ANY,
    ),  # fmt: skip
    Component(
        "collapsible",
        "Collapsible",
        "surfaces",
        "A section that expands and collapses.",
        (_t("title", "Title", 120, required=True), _b("open", "Open initially")),
        _ANY,
    ),
    Component(
        "accordion",
        "Accordion",
        "surfaces",
        "A group of collapsibles.",
        (_b("single", "Only one open at a time"),),
        ("collapsible",),
        min_children=1,
    ),
    Component(
        "toast_trigger",
        "Toast trigger",
        "surfaces",
        "A button that shows a toast message.",
        (
            _t("label", "Label", 60, required=True),
            _t("text", "Message", 120, required=True),
            _e("kind", "Kind", TONES, "info"),
            _e("variant", "Variant", ("primary", "secondary", "ghost", "danger"), "secondary"),
        ),
    ),  # fmt: skip
    # data
    Component(
        "table",
        "Table",
        "data",
        "A table with inline data; can sort, filter and paginate.",
        (
            _t("caption", "Caption", 120, required=True),
            Prop(
                "columns",
                "Columns",
                "list",
                required=True,
                max_items=12,
                item_fields=(
                    _t("label", "Label", 40, required=True),
                    _e("align", "Align", ("start", "center", "end"), "start"),
                    _b("numeric", "Sort as numbers"),
                ),
            ),
            Prop("rows", "Rows", "table-data", max_items=200),
            _e(
                "striped",
                "Striped rows",
                ("auto", "yes", "no"),
                "auto",
                help="auto follows the design system.",
            ),
            _b("sortable", "Sortable"),
            _b("filterable", "Filterable"),
            _b("paginated", "Paginated"),
            _n("page_size", "Rows per page", 1, 50, 5),
            _t("empty_text", "Text when empty", 120, default="Nothing to show yet."),
        ),
    ),  # fmt: skip
    Component(
        "chart",
        "Chart",
        "data",
        "A bar, line, pie or donut chart drawn from inline data.",
        (
            _t("title", "Title", 80, required=True),
            _t("description", "Description", 300),
            _e("chart_type", "Chart type", CHART_TYPES, "bar"),
            Prop("data", "Data", "chart-data", required=True),
            _t("x_label", "Horizontal axis label", 40),
            _t("y_label", "Vertical axis label", 40),
            _b("show_legend", "Show legend", True),
            _e("height", "Height", ("sm", "md", "lg"), "md"),
            _t("empty_text", "Text when empty", 120, default="No data to show yet."),
        ),
    ),  # fmt: skip
]

COMPONENTS: dict[str, Component] = {c.type: c for c in _COMPONENTS}
ROOT_TYPES = ("stack", "row", "columns", "grid", "section", "card")
CATEGORIES = ("layout", "content", "navigation", "inputs", "surfaces", "data")


def allowed_children(comp: Component) -> list[str]:
    """Explicit list of child types (empty = no children)."""
    if comp.children is None:
        return []
    if comp.children == _ANY:
        return [c.type for c in _COMPONENTS if c.parents is None]
    return list(comp.children)  # type: ignore[arg-type]
