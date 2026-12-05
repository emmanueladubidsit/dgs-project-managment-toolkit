"""Page spec validation (ADR 0017, slice 2b). Strict and path-precise: every problem is
``{path, message}`` with a path such as ``screens[0].root.children[2].props.variant``. Nothing is
repaired and nothing unknown is ignored. Untrusted input: this module only reads it."""

import json
import math
import re

from app.services.design_document import registry as R
from app.services.design_document.inline import check_link, parse_inline, unsafe_text

SPEC_VERSION = 1
MAX_SPEC_BYTES = 1024 * 1024
MAX_NODES = 2000
MAX_DEPTH = 8
MAX_SCREENS = 40
MAX_ACTIONS = 6
MAX_ERRORS = 50
MAX_TITLE = 120
SETTINGS_DEFAULTS = {
    "viewport": "desktop", "wireframe_default": False, "show_controls": True, "web_fonts": False,
    "page_size": "A4", "orientation": "portrait", "margins": "normal",
}  # fmt: skip
SETTING_ENUMS = {
    "viewport": R.VIEWPORTS, "page_size": R.PAGE_SIZES, "orientation": R.ORIENTATIONS,
    "margins": R.MARGINS,
}  # fmt: skip
_ID = re.compile(R.ID_PATTERN)
_TOP_KEYS = {"version", "title", "settings", "screens"}
_NODE_KEYS = {"id", "type", "props", "children", "actions"}


class _Full(Exception):
    pass


def spec_bytes(spec) -> int | None:
    try:
        return len(json.dumps(spec, ensure_ascii=False).encode("utf-8"))
    except (TypeError, ValueError, RecursionError, UnicodeEncodeError):
        return None


def is_too_large(spec) -> bool:
    size = spec_bytes(spec)
    return size is not None and size > MAX_SPEC_BYTES


def normalise(spec: dict) -> dict:
    """The spec with the settings defaults filled in (call only on a validated spec)."""
    out = dict(spec)
    out["settings"] = {**SETTINGS_DEFAULTS, **(spec.get("settings") or {})}
    return out


class _Ctx:
    def __init__(self):
        self.issues: list[dict] = []
        self.screen_ids: dict[str, int] = {}
        self.nodes: dict[str, dict] = {}  # id -> {type, path, parent, node}
        self.deferred: list[tuple] = []  # (path, kind, value, prop, node-context)

    def err(self, path: str, message: str):
        self.issues.append({"path": path, "message": message})
        if len(self.issues) >= MAX_ERRORS:
            raise _Full


def validate_spec(spec) -> list[dict]:
    """All problems found (at most 50), empty when the spec is valid."""
    ctx = _Ctx()
    try:
        _validate(ctx, spec)
    except _Full:
        pass
    except RecursionError:
        ctx.issues.append({"path": "$", "message": "The spec is nested too deeply."})
    return ctx.issues


def _validate(ctx: _Ctx, spec):
    if not isinstance(spec, dict):
        return ctx.err("$", "The spec must be a JSON object.")
    size = spec_bytes(spec)
    if size is None:
        return ctx.err(
            "$", "The spec must be plain JSON (text, numbers, true/false, lists, objects)."
        )
    if size > MAX_SPEC_BYTES:
        return ctx.err(
            "$", f"The spec is {size // 1024} KB; the limit is {MAX_SPEC_BYTES // 1024} KB."
        )
    for key in spec:
        if key not in _TOP_KEYS:
            ctx.err(key, f"Unknown field '{key}'. Allowed: {', '.join(sorted(_TOP_KEYS))}.")
    if spec.get("version") != SPEC_VERSION:
        ctx.err("version", f"Must be {SPEC_VERSION}.")
    title = spec.get("title")
    if not isinstance(title, str) or not title.strip():
        ctx.err("title", "Give the document a title (plain text).")
    else:
        _text_rules(ctx, "title", title, MAX_TITLE)
    _settings(ctx, spec.get("settings"))
    screens = spec.get("screens")
    if not isinstance(screens, list) or not screens:
        return ctx.err("screens", "Provide a list with at least one screen.")
    if len(screens) > MAX_SCREENS:
        return ctx.err("screens", f"At most {MAX_SCREENS} screens (got {len(screens)}).")
    if _count_nodes(screens) > MAX_NODES:
        return ctx.err("screens", f"At most {MAX_NODES:,} components in total.")
    for i, scr in enumerate(screens):
        _screen(ctx, f"screens[{i}]", scr)
    _resolve(ctx)


def _count_nodes(screens: list) -> int:
    total, stack = 0, []
    for scr in screens:
        if isinstance(scr, dict) and isinstance(scr.get("root"), dict):
            stack.append(scr["root"])
    while stack:
        node = stack.pop()
        total += 1
        if total > MAX_NODES:
            return total
        kids = node.get("children")
        if isinstance(kids, list):
            stack.extend(k for k in kids if isinstance(k, dict))
    return total


def _text_rules(ctx, path, value, max_length, multiline=False):
    if len(value) > max_length:
        ctx.err(path, f"At most {max_length} characters (got {len(value)}).")
    why = unsafe_text(value, multiline)
    if why:
        ctx.err(path, f"Text {why}.")


def _settings(ctx, settings):
    if settings is None:
        return
    if not isinstance(settings, dict):
        return ctx.err("settings", "Must be an object.")
    for key, value in settings.items():
        path = f"settings.{key}"
        if key not in SETTINGS_DEFAULTS:
            ctx.err(path, f"Unknown setting '{key}'. Allowed: {', '.join(SETTINGS_DEFAULTS)}.")
        elif key in SETTING_ENUMS:
            if not isinstance(value, str) or value not in SETTING_ENUMS[key]:
                ctx.err(path, f"Must be one of: {', '.join(SETTING_ENUMS[key])}.")
        elif not isinstance(value, bool):
            ctx.err(path, "Must be true or false.")


def _screen(ctx, path, scr):
    if not isinstance(scr, dict):
        return ctx.err(path, "A screen must be an object {id, name, root}.")
    for key in scr:
        if key not in ("id", "name", "root"):
            ctx.err(f"{path}.{key}", f"Unknown field '{key}'. Allowed: id, name, root.")
    sid = scr.get("id")
    if not isinstance(sid, str) or not _ID.match(sid):
        ctx.err(f"{path}.id", "Must be 1 to 40 characters from a-z, 0-9, hyphen and underscore.")
    elif sid in ctx.screen_ids:
        ctx.err(f"{path}.id", f"Screen id '{sid}' is already used.")
    else:
        ctx.screen_ids[sid] = len(ctx.screen_ids)
    name = scr.get("name")
    if not isinstance(name, str) or not name.strip():
        ctx.err(f"{path}.name", "Give the screen a name (plain text).")
    else:
        _text_rules(ctx, f"{path}.name", name, 60)
    root = scr.get("root")
    if not isinstance(root, dict):
        return ctx.err(f"{path}.root", "A screen needs a root component.")
    if root.get("type") not in R.ROOT_TYPES:
        ctx.err(f"{path}.root.type", f"The root must be one of: {', '.join(R.ROOT_TYPES)}.")
    _node(ctx, f"{path}.root", root, 1, None)


def _node(ctx: _Ctx, path: str, node, depth: int, parent: dict | None):
    if not isinstance(node, dict):
        return ctx.err(path, "A component must be an object {id, type, props, children, actions}.")
    if depth > MAX_DEPTH:
        return ctx.err(path, f"Nested deeper than {MAX_DEPTH} levels.")
    for key in node:
        if key not in _NODE_KEYS:
            ctx.err(
                f"{path}.{key}",
                f"Unknown field '{key}'. Allowed: id, type, props, children, actions.",
            )
    nid, ntype = node.get("id"), node.get("type")
    if not isinstance(nid, str) or not _ID.match(nid):
        ctx.err(f"{path}.id", "Must be 1 to 40 characters from a-z, 0-9, hyphen and underscore.")
        nid = None
    elif nid in ctx.nodes:
        ctx.err(f"{path}.id", f"Component id '{nid}' is already used.")
        nid = None
    comp = R.COMPONENTS.get(ntype) if isinstance(ntype, str) else None
    if comp is None:
        return ctx.err(f"{path}.type", f"Unknown component type {_show(ntype)}.")
    if parent is not None and comp.parents and parent["type"] not in comp.parents:
        ctx.err(
            f"{path}.type", f"'{comp.type}' can only be used inside: {', '.join(comp.parents)}."
        )
    if nid:
        ctx.nodes[nid] = {"type": comp.type, "path": path, "parent": parent, "node": node}
    info = {"id": nid, "type": comp.type, "path": path, "node": node}
    _props(ctx, path, comp, node.get("props", {}), info)
    _children(ctx, path, comp, node.get("children"), depth, info)
    _actions(ctx, path, comp, node.get("actions"), info)
    _post(ctx, path, comp, node)


def _show(value) -> str:
    return repr(value if isinstance(value, str) and len(value) <= 40 else str(value)[:40])


def _props(ctx, path, comp, props, info):
    if not isinstance(props, dict):
        return ctx.err(f"{path}.props", "Must be an object.")
    for name in props:
        if comp.prop(name) is None:
            ctx.err(f"{path}.props.{name}", f"Unknown property '{name}' for '{comp.type}'.")
    for p in comp.all_props:
        if p.name in props:
            _value(ctx, f"{path}.props.{p.name}", p, props[p.name], info)
        elif p.required:
            ctx.err(f"{path}.props.{p.name}", f"'{p.name}' is required for '{comp.type}'.")


def _children(ctx, path, comp, kids, depth, info):
    allowed = R.allowed_children(comp)
    if kids is None:
        if comp.min_children:
            ctx.err(f"{path}.children", f"'{comp.type}' needs at least {comp.min_children} child.")
        return
    if not allowed:
        return ctx.err(f"{path}.children", f"'{comp.type}' cannot have children.")
    if not isinstance(kids, list):
        return ctx.err(f"{path}.children", "Must be a list of components.")
    if len(kids) < comp.min_children:
        ctx.err(f"{path}.children", f"'{comp.type}' needs at least {comp.min_children} child.")
    if len(kids) > comp.max_children:
        ctx.err(f"{path}.children", f"At most {comp.max_children} children (got {len(kids)}).")
        kids = kids[: comp.max_children]
    for i, kid in enumerate(kids):
        cpath = f"{path}.children[{i}]"
        ktype = kid.get("type") if isinstance(kid, dict) else None
        if isinstance(ktype, str) and ktype in R.COMPONENTS and ktype not in allowed:
            ctx.err(
                f"{cpath}.type",
                f"'{ktype}' cannot be inside '{comp.type}'. Allowed: {', '.join(allowed)}.",
            )
        _node(ctx, cpath, kid, depth + 1, info)


# ---------------------------------------------------------------- values
def _value(ctx, path, p: R.Prop, v, info):
    k = p.kind
    if k == "text":
        if not isinstance(v, str):
            return ctx.err(path, "Must be text.")
        if p.required and not v.strip():
            ctx.err(path, "Must not be empty.")
        _text_rules(ctx, path, v, p.max_length or 200, p.multiline)
        if p.pattern and v and not re.fullmatch(p.pattern, v):
            ctx.err(path, "Not in the allowed format.")
        if p.inline:
            _inline_links(ctx, path, v)
    elif k in ("enum", "color-role", "space"):
        if not isinstance(v, str) or v not in (p.options or ()):
            ctx.err(path, f"Must be one of: {', '.join(p.options or ())}.")
    elif k == "bool":
        if not isinstance(v, bool):
            ctx.err(path, "Must be true or false.")
    elif k == "number":
        _number(ctx, path, p, v)
    elif k == "screen-ref":
        if not isinstance(v, str) or not _ID.match(v):
            ctx.err(path, "Must be a screen id.")
        else:
            ctx.deferred.append((path, "screen", v, p, info))
    elif k == "node-ref":
        if not isinstance(v, str) or not _ID.match(v):
            ctx.err(path, "Must be a component id.")
        else:
            ctx.deferred.append((path, "node", v, p, info))
    elif k == "image-ref":
        if not isinstance(v, str) or not re.fullmatch(R.IMAGE_ID_PATTERN, v):
            ctx.err(path, "Must be the id of an uploaded image (a lower-case UUID).")
    elif k == "link":
        res = check_link(v) if isinstance(v, str) else "must be text"
        if isinstance(res, str):
            ctx.err(path, f"Link {res}.")
        elif res[0] == "screen":
            ctx.deferred.append((path, "screen", res[1], p, info))
    elif k == "list":
        _list(ctx, path, p, v, info)
    elif k == "table-data":
        _table_data(ctx, path, p, v)
    elif k == "chart-data":
        _chart_data(ctx, path, v)


def _inline_links(ctx, path, text):
    for kind, _t, target in parse_inline(text):
        if kind == "link":
            res = check_link(target or "")
            if isinstance(res, str):
                ctx.err(path, f"Link {res}.")
            elif res[0] == "screen":
                ctx.deferred.append((path, "screen", res[1], None, None))


def _number(ctx, path, p, v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return ctx.err(path, "Must be a number.")
    if p.integer and v != int(v):
        return ctx.err(path, "Must be a whole number.")
    if (p.minimum is not None and v < p.minimum) or (p.maximum is not None and v > p.maximum):
        ctx.err(path, f"Must be between {_n(p.minimum)} and {_n(p.maximum)}.")


def _n(x):
    return int(x) if x is not None and float(x).is_integer() else x


def _list(ctx, path, p, v, info):
    if not isinstance(v, list):
        return ctx.err(path, "Must be a list.")
    cap = p.max_items or 50
    if len(v) > cap:
        ctx.err(path, f"At most {cap} items (got {len(v)}).")
        v = v[:cap]
    if p.item_fields is None:
        for i, item in enumerate(v):
            if not isinstance(item, str):
                ctx.err(f"{path}[{i}]", "Must be text.")
            else:
                _text_rules(ctx, f"{path}[{i}]", item, p.item_max_length or 200)
        return
    fields = {f.name: f for f in p.item_fields}
    for i, item in enumerate(v):
        ipath = f"{path}[{i}]"
        if not isinstance(item, dict):
            ctx.err(ipath, "Must be an object.")
            continue
        for name in item:
            if name not in fields:
                ctx.err(f"{ipath}.{name}", f"Unknown field '{name}'. Allowed: {', '.join(fields)}.")
        for f in p.item_fields:
            if f.name in item:
                _value(ctx, f"{ipath}.{f.name}", f, item[f.name], info)
            elif f.required:
                ctx.err(f"{ipath}.{f.name}", f"'{f.name}' is required.")
        if "screen" in item and "href" in item:
            ctx.err(ipath, "Use either 'screen' or 'href', not both.")


def _table_data(ctx, path, p, v):
    if not isinstance(v, list):
        return ctx.err(path, "Must be a list of rows (each a list of text cells).")
    cap = p.max_items or 200
    if len(v) > cap:
        ctx.err(path, f"At most {cap} rows (got {len(v)}).")
        v = v[:cap]
    for i, row in enumerate(v):
        if not isinstance(row, list) or len(row) > 12:
            ctx.err(f"{path}[{i}]", "Must be a list of at most 12 text cells.")
            continue
        for j, cell in enumerate(row):
            if not isinstance(cell, str):
                ctx.err(f"{path}[{i}][{j}]", "Must be text.")
            else:
                _text_rules(ctx, f"{path}[{i}][{j}]", cell, 120)


def _chart_data(ctx, path, v):
    if not isinstance(v, dict):
        return ctx.err(path, "Must be an object {categories, series}.")
    for key in v:
        if key not in ("categories", "series"):
            ctx.err(f"{path}.{key}", f"Unknown field '{key}'. Allowed: categories, series.")
    cats, series = v.get("categories"), v.get("series")
    if not isinstance(cats, list) or not 1 <= len(cats) <= 24:
        ctx.err(f"{path}.categories", "Provide 1 to 24 category labels.")
        cats = None
    else:
        for i, c in enumerate(cats):
            if not isinstance(c, str) or not c.strip():
                ctx.err(f"{path}.categories[{i}]", "Must be non-empty text.")
            else:
                _text_rules(ctx, f"{path}.categories[{i}]", c, 30)
    if not isinstance(series, list) or not 1 <= len(series) <= 6:
        return ctx.err(f"{path}.series", "Provide 1 to 6 series.")
    for i, s in enumerate(series):
        spath = f"{path}.series[{i}]"
        if not isinstance(s, dict):
            ctx.err(spath, "Must be an object {name, values}.")
            continue
        for key in s:
            if key not in ("name", "values"):
                ctx.err(f"{spath}.{key}", f"Unknown field '{key}'. Allowed: name, values.")
        name = s.get("name")
        if not isinstance(name, str) or not name.strip():
            ctx.err(f"{spath}.name", "Must be non-empty text.")
        else:
            _text_rules(ctx, f"{spath}.name", name, 40)
        vals = s.get("values")
        if not isinstance(vals, list):
            ctx.err(f"{spath}.values", "Must be a list of numbers.")
            continue
        if cats is not None and len(vals) != len(cats):
            ctx.err(
                f"{spath}.values", f"Needs {len(cats)} values, one per category (got {len(vals)})."
            )
        for j, x in enumerate(vals[:24]):
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
                ctx.err(f"{spath}.values[{j}]", "Must be a number.")
            elif abs(x) > 1e9:
                ctx.err(f"{spath}.values[{j}]", "Must be between -1,000,000,000 and 1,000,000,000.")


# ---------------------------------------------------------------- actions
def _actions(ctx, path, comp, acts, info):
    if acts is None:
        return
    events = comp.events()
    if not events:
        return ctx.err(f"{path}.actions", f"'{comp.type}' does not accept actions.")
    if not isinstance(acts, list):
        return ctx.err(f"{path}.actions", "Must be a list of actions.")
    if len(acts) > MAX_ACTIONS:
        ctx.err(f"{path}.actions", f"At most {MAX_ACTIONS} actions (got {len(acts)}).")
        acts = acts[:MAX_ACTIONS]
    for i, act in enumerate(acts):
        apath = f"{path}.actions[{i}]"
        if not isinstance(act, dict):
            ctx.err(apath, "Must be an object {on, type, ...}.")
            continue
        on, atype = act.get("on"), act.get("type")
        if not isinstance(on, str) or on not in events:
            ctx.err(f"{apath}.on", f"'{comp.type}' supports: {', '.join(events)}.")
            continue
        definition = R.ACTIONS.get(atype) if isinstance(atype, str) else None
        if definition is None:
            ctx.err(f"{apath}.type", f"Unknown action {_show(atype)}.")
            continue
        if atype not in events[on]:
            ctx.err(f"{apath}.type", f"On '{on}' a '{comp.type}' can run: {', '.join(events[on])}.")
            continue
        names = {p.name: p for p in definition.params}
        for key in act:
            if key not in ("on", "type") and key not in names:
                ctx.err(f"{apath}.{key}", f"Unknown field '{key}' for action '{atype}'.")
        for p in definition.params:
            if p.name in act:
                _value(ctx, f"{apath}.{p.name}", p, act[p.name], info)
            elif p.required:
                ctx.err(f"{apath}.{p.name}", f"'{p.name}' is required for action '{atype}'.")
        if atype == "switch_tab":
            ctx.deferred.append((apath, "tab_of", (act.get("target"), act.get("tab")), None, info))


# ---------------------------------------------------------------- node rules and references
def _post(ctx, path, comp, node):
    props = node.get("props") if isinstance(node.get("props"), dict) else {}
    kids = node.get("children") if isinstance(node.get("children"), list) else []
    t = comp.type
    if t == "image":
        alt = props.get("alt")
        if props.get("decorative") is not True and not (isinstance(alt, str) and alt.strip()):
            ctx.err(
                f"{path}.props.alt",
                "Alt text is required unless the image is marked decorative.",
            )
    elif t == "columns":
        parts = len(str(props.get("ratios", "1-1")).split("-"))
        if len(kids) > parts:
            ctx.err(
                f"{path}.children",
                f"Ratio {props.get('ratios', '1-1')} has {parts} columns but {len(kids)} children.",
            )  # noqa: E501
    elif t == "table":
        cols = props.get("columns")
        rows = props.get("rows")
        if isinstance(cols, list) and isinstance(rows, list):
            for i, row in enumerate(rows[:200]):
                if isinstance(row, list) and len(row) != len(cols):
                    ctx.err(
                        f"{path}.props.rows[{i}]",
                        f"Needs {len(cols)} cells, one per column (got {len(row)}).",
                    )  # noqa: E501
    elif t == "input":
        itype = props.get("input_type", "text")
        opts = props.get("options")
        if itype in ("select", "radio") and not (isinstance(opts, list) and opts):
            ctx.err(f"{path}.props.options", f"A {itype} input needs at least one option.")
        if itype not in ("select", "radio") and opts:
            ctx.err(f"{path}.props.options", "Options are only used by select and radio inputs.")
        lo, hi = props.get("min_length"), props.get("max_length")
        if isinstance(lo, int) and isinstance(hi, int) and lo > hi:
            ctx.err(f"{path}.props.min_length", "Must not be more than max_length.")
    elif t == "chart":
        data = props.get("data")
        if props.get("chart_type") in ("pie", "donut") and isinstance(data, dict):
            series = data.get("series")
            if isinstance(series, list) and series:
                if len(series) != 1:
                    ctx.err(
                        f"{path}.props.data.series", "Pie and donut charts use exactly one series."
                    )
                vals = series[0].get("values") if isinstance(series[0], dict) else None
                nums = [
                    x for x in vals or [] if isinstance(x, (int, float)) and not isinstance(x, bool)
                ]
                if any(x < 0 for x in nums) or (nums and sum(nums) <= 0):
                    ctx.err(
                        f"{path}.props.data.series[0].values",
                        "Pie and donut values must not be negative and must not all be 0.",
                    )  # noqa: E501
    elif t == "pagination":
        pages, cur = props.get("pages"), props.get("current")
        if isinstance(pages, int) and isinstance(cur, int) and cur > pages:
            ctx.err(f"{path}.props.current", "Must not be more than the number of pages.")


def _resolve(ctx: _Ctx):
    for path, kind, value, p, _info in ctx.deferred:
        try:
            if kind == "screen":
                if value not in ctx.screen_ids:
                    ctx.err(path, f"No screen with id '{value}'.")
            elif kind == "node":
                target = ctx.nodes.get(value)
                types = p.ref_types if p else None
                if target is None:
                    ctx.err(path, f"No component with id '{value}'.")
                elif types and target["type"] not in types:
                    ctx.err(
                        path, f"'{value}' is a '{target['type']}'; expected: {', '.join(types)}."
                    )
            elif kind == "tab_of":
                target, tab = value
                t_node, tab_node = ctx.nodes.get(target), ctx.nodes.get(tab)
                if t_node and tab_node and t_node["type"] == "tabs":
                    if tab_node["parent"] is None or tab_node["parent"].get("id") != target:
                        ctx.err(path + ".tab", f"Tab '{tab}' does not belong to tabs '{target}'.")
        except _Full:
            return
