"""HTML prototype renderer (ADR 0017, slice 2b): validated page spec + theme in, ONE self-contained
HTML string out. Everything written into the page is either a fixed literal in this module, an
HTML-escaped text value, or a value that passed an enum/pattern check in the registry. The only
script is the fixed runtime, allowed by hash in the file's own Content-Security-Policy."""

import base64
import hashlib
import json
import re
from html import escape
from pathlib import Path
from urllib.parse import quote

from app.services.design_document import registry as R
from app.services.design_document.images import ImageRecord, data_uri
from app.services.design_document.inline import check_link, parse_inline
from app.services.design_document.spec import normalise, validate_spec
from app.services.design_render.charts import render_chart
from app.services.design_render.css import build_css
from app.services.design_render.tokens import Tokens, build_tokens

RUNTIME_PATH = Path(__file__).with_name("runtime.js")
_ID = re.compile(R.ID_PATTERN)
_VIEWPORT_WIDTH = {"desktop": None, "tablet": 768, "phone": 390}


class RenderError(ValueError):
    """The spec failed validation; ``issues`` holds ``{path, message}`` entries."""

    def __init__(self, issues: list[dict]):
        super().__init__("The page spec is not valid.")
        self.issues = issues


def runtime_source() -> str:
    return RUNTIME_PATH.read_text(encoding="utf-8")


def runtime_hash(source: str | None = None) -> str:
    digest = hashlib.sha256((source or runtime_source()).encode("utf-8")).digest()
    return "sha256-" + base64.b64encode(digest).decode("ascii")


def esc(value) -> str:
    return escape(str(value), quote=True)


def _enum(value, options, default):
    return value if isinstance(value, str) and value in options else default


def _attrs(d: dict) -> str:
    out = []
    for k, v in d.items():
        if v is None or v is False:
            continue
        out.append(f" {k}" if v is True else f' {k}="{esc(v)}"')
    return "".join(out)


def _tag(name: str, attrs: dict, inner: str = "") -> str:
    return f"<{name}{_attrs(attrs)}>{inner}</{name}>"


def _classes(*names) -> str:
    return " ".join(n for n in names if n)


class _Render:
    def __init__(self, spec: dict, tokens: Tokens, images: dict[str, ImageRecord] | None = None):
        self.spec = spec
        self.tokens = tokens
        self.images = images or {}
        self.warnings: list[str] = []
        self.overlays: list[str] = []
        self.screen_id = ""
        self.screens = {s["id"] for s in spec["screens"]}

    # ------------------------------------------------------------ shared pieces
    def common(
        self, node: dict, cls: str, extra: dict | None = None, clickable: bool = False
    ) -> dict:
        props = node.get("props", {})
        # data-node / data-node-type let the runtime's feedback pins name the component clicked.
        a: dict = {
            "id": f"n-{node['id']}",
            "class": cls,
            "data-node": node["id"],
            "data-node-type": node["type"],
        }
        if extra:
            a.update(extra)
        show_if = props.get("show_if")
        if show_if:
            a["data-show-if"] = show_if
            a["hidden"] = True
        acts = node.get("actions")
        if acts:
            a["data-actions"] = json.dumps(acts, separators=(",", ":"), ensure_ascii=True)
            if clickable and any(x.get("on") == "click" for x in acts):
                a.update({"role": "button", "tabindex": "0", "data-clickable": True})
        return a

    def layout(self, props: dict, *, gap: str | None = "md", full: bool = False) -> str:
        names = []
        if props.get("align") in R.ALIGN:
            names.append(f"al-{props['align']}")
        if props.get("justify") in R.JUSTIFY:
            names.append(f"ju-{props['justify']}")
        g = _enum(props.get("gap"), R.SPACE, gap)
        if g:
            names.append(f"g-{g}")
        if props.get("padding") in R.SPACE:
            names.append(f"p-{props['padding']}")
        if props.get("width") in R.WIDTH and props["width"] != "auto":
            names.append(f"w-{props['width']}")
        if props.get("background") in R.ROLES:
            names.append("bg-" + props["background"].replace("_", "-"))
        if props.get("radius") in R.RADIUS:
            names.append(f"r-{props['radius']}")
        if props.get("shadow") in R.SHADOW:
            names.append(f"sh-{props['shadow']}")
        return " ".join(names)

    def children(self, node: dict) -> str:
        return "".join(self.node(c) for c in node.get("children", []))

    def inline(self, text: str) -> str:
        parts = []
        for kind, value, target in parse_inline(text):
            if kind == "plain":
                parts.append(esc(value))
            elif kind == "bold":
                parts.append(f"<strong>{esc(value)}</strong>")
            elif kind == "italic":
                parts.append(f"<em>{esc(value)}</em>")
            else:
                link = check_link(target or "")
                if isinstance(link, str):
                    parts.append(esc(value))
                else:
                    parts.append(self.anchor(link, esc(value)))
        return "".join(parts).replace("\n", "<br>")

    def anchor(self, link: tuple[str, str], label_html: str, extra: dict | None = None) -> str:
        kind, target = link
        if kind == "screen" and target in self.screens:
            a = {"href": f"#{target}", "data-screen": target}
        elif kind == "url":
            a = {"href": target, "target": "_blank", "rel": "noopener noreferrer"}
        else:
            return label_html
        if extra:
            a.update(extra)
        return f"<a{_attrs(a)}>{label_html}</a>"

    def nav_item(self, item: dict, current_screen: str | None = None) -> str:
        label = esc(item.get("label", ""))
        if item.get("screen"):
            link: tuple[str, str] | str = ("screen", item["screen"])
        elif item.get("href"):
            link = check_link(item["href"])
        else:
            link = ""
        extra = {"aria-current": "page"} if item.get("current") else None
        if isinstance(link, str):
            return (
                f'<span aria-current="page">{label}</span>'
                if item.get("current")
                else f"<span>{label}</span>"
            )
        return self.anchor(link, label, extra)

    # ------------------------------------------------------------ dispatch
    def node(self, node: dict) -> str:
        fn = getattr(self, f"r_{node['type']}", None)
        return fn(node) if fn else ""

    # layout
    def container(
        self,
        node: dict,
        cls: str,
        tag: str = "div",
        inner: str | None = None,
        gap: str | None = "md",
        extra: dict | None = None,
    ) -> str:
        p = node.get("props", {})
        a = self.common(node, _classes(cls, self.layout(p, gap=gap)), extra, clickable=True)
        body = self.children(node) if inner is None else inner
        return _tag(tag, a, body)

    def r_stack(self, node, tag="div"):
        return self.container(node, "dgs-stack", tag)

    def r_row(self, node, tag="div"):
        wrap = node.get("props", {}).get("wrap", True)
        return self.container(node, _classes("dgs-row", None if wrap else "nowrap"), tag)

    def r_columns(self, node, tag="div"):
        ratio = _enum(node.get("props", {}).get("ratios"), R.COLUMN_RATIOS, "1-1")
        return self.container(node, f"dgs-cols cols-{ratio}", tag)

    def r_grid(self, node, tag="div"):
        n = node.get("props", {}).get("columns", 3)
        n = n if isinstance(n, int) and 1 <= n <= 6 else 3
        return self.container(node, f"dgs-grid gc-{n}", tag)

    def r_section(self, node, tag="section"):
        title = node.get("props", {}).get("title")
        extra = {"aria-labelledby": f"n-{node['id']}-t"} if title else None
        head = (
            _tag("h2", {"id": f"n-{node['id']}-t", "class": "dgs-section-title"}, esc(title))
            if title
            else ""
        )
        return self.container(node, "dgs-section", tag, head + self.children(node), extra=extra)

    def r_card(self, node, tag="div"):
        title = node.get("props", {}).get("title")
        head = _tag("h3", {"class": "dgs-card-title"}, esc(title)) if title else ""
        return self.container(node, "dgs-card", tag, head + self.children(node), gap=None)

    # content
    def r_heading(self, node):
        p = node["props"]
        level = p.get("level", 2)
        level = level if isinstance(level, int) and 1 <= level <= 6 else 2
        cls = _classes("dgs-heading", f"ta-{_enum(p.get('align'), ('start', 'center', 'end'), 'start')}",
                       "fg-" + p["color"].replace("_", "-") if p.get("color") in R.ROLES else None)  # fmt: skip
        return _tag(f"h{level}", self.common(node, cls), esc(p["text"]))

    def r_text(self, node):
        p = node["props"]
        cls = _classes("dgs-text", f"st-{_enum(p.get('style'), ('body', 'lead', 'small', 'caption'), 'body')}",
                       f"ta-{_enum(p.get('align'), ('start', 'center', 'end'), 'start')}",
                       "fg-" + p["color"].replace("_", "-") if p.get("color") in R.ROLES else None)  # fmt: skip
        return _tag("p", self.common(node, cls), self.inline(p["text"]))

    def r_list(self, node):
        p = node["props"]
        items = "".join(f"<li>{esc(i)}</li>" for i in p["items"])
        return _tag("ol" if p.get("ordered") else "ul", self.common(node, "dgs-list"), items)

    def r_divider(self, node):
        m = _enum(node["props"].get("margin"), R.SPACE, "md")
        return f"<hr{_attrs(self.common(node, f'dgs-hr m-{m}'))}>"

    def r_spacer(self, node):
        s = _enum(node["props"].get("size"), R.SPACE, "md")
        return _tag("div", self.common(node, f"sp-{s}", {"aria-hidden": "true"}))

    def r_badge(self, node):
        p = node["props"]
        tone = _enum(p.get("tone"), (*R.TONES, "primary", "neutral"), "neutral")
        return _tag(
            "span", self.common(node, f"dgs-badge tone-{tone}", clickable=True), esc(p["text"])
        )

    def r_avatar(self, node):
        p = node["props"]
        words = [w for w in re.split(r"\s+", p["name"].strip()) if w]
        initials = "".join(w[0] for w in words[:2]).upper() or "?"
        bg = "bg-" + p["background"].replace("_", "-") if p.get("background") in R.ROLES else None
        cls = _classes("dgs-avatar", f"sz-{_enum(p.get('size'), ('sm', 'md', 'lg'), 'md')}", bg)
        a = self.common(node, cls, {"role": "img", "aria-label": p["name"]}, clickable=True)
        if a.get("data-clickable"):
            a["role"] = "button"
        return _tag("span", a, esc(initials))

    def r_alert(self, node):
        p = node["props"]
        tone = _enum(p.get("tone"), R.TONES, "info")
        role = "alert" if tone in ("danger", "warning") else "status"
        title = f'<div class="dgs-alert-title">{esc(p["title"])}</div>' if p.get("title") else ""
        return _tag(
            "div",
            self.common(node, f"dgs-alert tone-{tone}", {"role": role}),
            title + f"<div>{self.inline(p['text'])}</div>",
        )

    def r_image(self, node):
        p = node["props"]
        asp = _enum(p.get("aspect"), ("1-1", "4-3", "16-9", "3-1"), "16-9")
        radius = p.get("radius")
        decorative = p.get("decorative") is True
        alt = p.get("alt") or ""
        width = _enum(p.get("width"), R.WIDTH, "full")
        base = ["dgs-img", f"asp-{asp}", f"r-{radius}" if radius in R.RADIUS else None]
        image_id = p.get("image_id")
        rec = self.images.get(image_id) if isinstance(image_id, str) else None
        if image_id and rec is None:
            self.warnings.append(
                f"The image for component '{node['id']}' was not found; a placeholder is shown."
            )
        label = esc(alt or "Image")
        if rec is not None:
            fit = _enum(p.get("fit"), R.IMAGE_FITS, "cover")
            img = _tag("img", {
                "class": f"dgs-pic fit-{fit}", "src": data_uri(rec), "alt": "" if decorative else alt,
                "role": "presentation" if decorative else None, "width": str(rec.width),
                "height": str(rec.height), "decoding": "async"})  # fmt: skip
            box = _tag(
                "div",
                {"class": _classes(*base, "has-pic")},
                img + f'<span class="dgs-img-label">{label}</span>',
            )
        else:
            box = _tag(
                "div",
                {
                    "class": _classes(*base),
                    "role": None if decorative else "img",
                    "aria-label": None if decorative else alt,
                    "aria-hidden": "true" if decorative else None,
                },
                f'<span class="dgs-img-label">{label}</span>',
            )
        cap = _tag("figcaption", {}, esc(p["caption"])) if p.get("caption") else ""
        return _tag("figure", self.common(node, f"dgs-figure w-{width}"), box + cap)

    # navigation
    def r_navbar(self, node):
        p = node["props"]
        items = p.get("items") or []
        lid = f"n-{node['id']}-list"
        toggle = (
            f'<button type="button" class="dgs-btn v-secondary sz-sm dgs-nav-toggle" data-menu-toggle aria-expanded="false" aria-controls="{lid}">Menu</button>'
            if items
            else ""
        )
        lis = "".join(f"<li>{self.nav_item(i)}</li>" for i in items)
        nav = f'<ul class="dgs-nav-list" id="{lid}">{lis}</ul>' if items else ""
        extra = (
            f'<div class="dgs-nav-extra">{self.children(node)}</div>'
            if node.get("children")
            else ""
        )
        brand = f'<span class="dgs-brand">{esc(p["brand"])}</span>'
        return _tag(
            "nav",
            self.common(node, "dgs-navbar", {"aria-label": f"{p['brand']} main"}),
            brand + toggle + nav + extra,
        )

    def r_side_menu(self, node):
        p = node["props"]
        title = p.get("title") or "Menu"
        lid = f"n-{node['id']}-list"
        lis = "".join(f"<li>{self.nav_item(i)}</li>" for i in p["items"])
        head = (
            f'<div class="dgs-menu-head"><span>{esc(title)}</span>'
            f'<button type="button" class="dgs-btn v-secondary sz-sm dgs-menu-toggle" data-menu-toggle aria-expanded="false" aria-controls="{lid}">Menu</button></div>'
        )
        return _tag(
            "nav",
            self.common(node, "dgs-sidemenu", {"aria-label": title}),
            head + f'<ul class="dgs-menu-list" id="{lid}">{lis}</ul>',
        )

    def r_tabs(self, node):
        tabs = node.get("children", [])
        buttons, panels = [], []
        for i, t in enumerate(tabs):
            tid = t["id"]
            sel = i == 0
            buttons.append(_tag("button", {
                "type": "button", "role": "tab", "id": f"n-{tid}-tab", "class": "dgs-tab", "data-tab": tid,
                "aria-selected": "true" if sel else "false", "aria-controls": f"n-{tid}",
                "tabindex": "0" if sel else "-1"}, esc(t["props"]["label"])))  # fmt: skip
            panels.append(_tag("div", self.common(t, "dgs-tabpanel", {
                "role": "tabpanel", "aria-labelledby": f"n-{tid}-tab", "hidden": None if sel else True,
                "tabindex": "0"}), self.children(t)))  # fmt: skip
        tl = _tag(
            "div",
            {"role": "tablist", "class": "dgs-tablist", "aria-label": "Tabs"},
            "".join(buttons),
        )
        return _tag("div", self.common(node, "dgs-tabs", {"data-tabs": True}), tl + "".join(panels))

    def r_breadcrumb(self, node):
        items = node["props"]["items"]
        lis = []
        for i, it in enumerate(items):
            last = i == len(items) - 1
            if last or it.get("current"):
                lis.append(f'<li><span aria-current="page">{esc(it["label"])}</span></li>')
            else:
                lis.append(f"<li>{self.nav_item(it)}</li>")
        return _tag(
            "nav",
            self.common(node, "dgs-crumbs", {"aria-label": "Breadcrumb"}),
            f"<ol>{''.join(lis)}</ol>",
        )

    def r_pagination(self, node):
        p = node["props"]
        pages, cur = p["pages"], p.get("current", 1)
        shown = sorted({1, pages, cur - 1, cur, cur + 1} & set(range(1, pages + 1)))
        out, prev = [], 0
        for n in shown:
            if n - prev > 1:
                out.append('<li><span class="dgs-ellipsis" aria-hidden="true">&hellip;</span></li>')
            cur_attr = {"aria-current": "page"} if n == cur else {}
            out.append(
                f'<li><button type="button" data-page="{n}" aria-label="Page {n}"{_attrs(cur_attr)}>{n}</button></li>'
            )
            prev = n
        body = (
            '<button type="button" data-page-step="-1">Previous</button>'
            f"<ol>{''.join(out)}</ol>"
            '<button type="button" data-page-step="1">Next</button>'
        )
        return _tag(
            "nav",
            self.common(
                node, "dgs-pagination", {"aria-label": "Pagination", "data-pagination": True}
            ),
            body,
        )

    def r_footer(self, node):
        p = node["props"]
        text = f"<p>{esc(p['text'])}</p>" if p.get("text") else ""
        items = p.get("items") or []
        nav = (
            '<nav aria-label="Footer"><ul class="dgs-foot-list">'
            + "".join(f"<li>{self.nav_item(i)}</li>" for i in items)
            + "</ul></nav>"
            if items
            else ""
        )
        return _tag("footer", self.common(node, "dgs-footer"), text + nav)

    # inputs
    def r_button(self, node, label=None, variant=None, actions=None):
        p = node["props"]
        a = self.common(node, "", clickable=False)
        v = _enum(
            variant or p.get("variant"), ("primary", "secondary", "ghost", "danger"), "primary"
        )
        a["class"] = _classes(
            "dgs-btn",
            f"v-{v}",
            f"sz-{_enum(p.get('size'), ('sm', 'md', 'lg'), 'md')}",
            "full" if p.get("full_width") else None,
        )
        a["type"] = "submit" if p.get("submit") else "button"
        if p.get("disabled"):
            a["disabled"] = True
        if actions:
            a["data-actions"] = json.dumps(actions, separators=(",", ":"), ensure_ascii=True)
        return _tag("button", a, esc(label or p["label"]))

    def r_toast_trigger(self, node):
        p = node["props"]
        act = [
            {
                "on": "click",
                "type": "show_toast",
                "text": p["text"],
                "kind": _enum(p.get("kind"), R.TONES, "info"),
            }
        ]
        return self.r_button(node, p["label"], p.get("variant", "secondary"), act)

    def r_input(self, node):
        p = node["props"]
        nid = f"n-{node['id']}"
        itype = _enum(p.get("input_type"), R.INPUT_TYPES, "text")
        label = p["label"]
        hint, error = p.get("hint"), p.get("error")
        hid, eid = f"{nid}-hint", f"{nid}-err"
        desc = " ".join(x for x in (hid if hint else None, eid) if x)
        req = bool(p.get("required"))
        star = ' <span class="dgs-req" aria-hidden="true">*</span>' if req else ""
        rt: dict = {"data-bind": p["name"]}
        if req:
            rt.update({"data-required": True, "aria-required": "true"})
        for key, attr in (
            ("min_length", "data-minlength"),
            ("max_length", "data-maxlength"),
            ("min", "data-min"),
            ("max", "data-max"),
        ):
            if isinstance(p.get(key), (int, float)) and not isinstance(p.get(key), bool):
                rt[attr] = str(p[key])
        if p.get("pattern") in R.PATTERNS and p["pattern"] != "none":
            rt["data-pattern"] = p["pattern"]
        if p.get("match"):
            rt["data-match"] = f"n-{p['match']}"
        if p.get("disabled"):
            rt["disabled"] = True
        if error:
            rt["aria-invalid"] = "true"
        wrapper = self.common(node, "", {"data-field": True, "data-label": label})
        wrapper.pop("id")
        hint_html = _tag("div", {"class": "dgs-hint", "id": hid}, esc(hint)) if hint else ""
        err_html = _tag(
            "div",
            {"class": "dgs-error", "id": eid, "data-error": True, "aria-live": "polite"},
            esc(error or ""),
        )
        if itype in ("checkbox", "switch"):
            wrapper["class"] = _classes(
                "dgs-field", "dgs-switch-row" if itype == "switch" else None
            )
            ctl = {"type": "checkbox", "id": nid, "name": p["name"], "aria-describedby": desc, **rt}
            if itype == "switch":
                ctl["role"] = "switch"
            if p.get("checked"):
                ctl["checked"] = True
            row = f'<div class="dgs-check-row {"dgs-switch-row" if itype == "switch" else ""}"><input{_attrs(ctl)}><label for="{nid}">{esc(label)}{star}</label></div>'
            return _tag("div", wrapper, row + hint_html + err_html)
        if itype == "radio":
            wrapper["class"] = "dgs-field"
            wrapper["data-group"] = "radio"
            opts = []
            for i, o in enumerate(p.get("options") or []):
                oid = f"{nid}-{i}"
                ctl = {"type": "radio", "id": oid, "name": p["name"], "value": o, **rt}
                if p.get("value") == o:
                    ctl["checked"] = True
                if i:
                    ctl.pop("data-required", None)
                opts.append(
                    f'<div class="dgs-check-row"><input{_attrs(ctl)}><label for="{oid}">{esc(o)}</label></div>'
                )
            legend = f"<legend>{esc(label)}{star}</legend>"
            inner = legend + "".join(opts) + hint_html + err_html
            wrapper.update({"role": "radiogroup", "aria-describedby": desc})
            return _tag("fieldset", wrapper, inner)
        wrapper["class"] = "dgs-field"
        lab = f'<label for="{nid}">{esc(label)}{star}</label>'
        base = {
            "id": nid,
            "name": p["name"],
            "class": "dgs-control",
            "aria-describedby": desc,
            **rt,
        }
        if p.get("placeholder"):
            base["placeholder"] = p["placeholder"]
        if itype == "select":
            first = f'<option value="">{esc(p.get("placeholder") or "Select…")}</option>'
            opts = "".join(
                f'<option value="{esc(o)}"{" selected" if p.get("value") == o else ""}>{esc(o)}</option>'
                for o in p.get("options") or []
            )
            ctl_html = _tag("select", base, first + opts)
        elif itype == "textarea":
            rows = p.get("rows", 4)
            base["rows"] = str(rows if isinstance(rows, int) and 2 <= rows <= 12 else 4)
            ctl_html = _tag("textarea", base, esc(p.get("value", "")))
        else:
            base["type"] = itype
            if p.get("value") is not None:
                base["value"] = p["value"]
            if itype == "number":
                base["step"] = "any"
            ctl_html = f"<input{_attrs(base)}>"
        return _tag("div", wrapper, lab + ctl_html + hint_html + err_html)

    def r_form(self, node):
        p = node["props"]
        extra = {"novalidate": True, "data-form": True}
        if p.get("disable_until_valid", True):
            extra["data-disable-invalid"] = True
        body = (
            self.children(node)
            + '<div class="dgs-form-result" role="status" aria-live="polite" data-form-result></div>'
        )
        return _tag(
            "form", self.common(node, _classes("dgs-form", self.layout(p, gap="md")), extra), body
        )

    # surfaces
    def r_modal(self, node):
        p = node["props"]
        nid = f"n-{node['id']}"
        dismiss = p.get("dismissible", True)
        head = (
            f'<div class="dgs-dialog-head"><h2 id="{nid}-title">{esc(p["title"])}</h2>'
            '<button type="button" class="dgs-icon-btn" data-modal-close aria-label="Close dialog">&times;</button></div>'
        )
        dialog = _tag(
            "div",
            {
                "class": "dgs-dialog",
                "role": "dialog",
                "aria-modal": "true",
                "aria-labelledby": f"{nid}-title",
                "tabindex": "-1",
            },
            head + self.children(node),
        )
        wrap = _tag("div", {
            "class": "dgs-modal-wrap", "id": nid, "hidden": True, "data-modal": node["id"], "data-screen": self.screen_id,
            "data-node": node["id"], "data-node-type": "modal",
            "data-size": _enum(p.get("size"), ("sm", "md", "lg"), "md"), "data-dismissible": "true" if dismiss else "false"},
            '<div class="dgs-backdrop" data-modal-backdrop></div>' + dialog)  # fmt: skip
        self.overlays.append(wrap)
        return ""

    def r_collapsible(self, node):
        p = node["props"]
        nid = f"n-{node['id']}"
        open_ = bool(p.get("open"))
        btn = _tag(
            "button",
            {
                "type": "button",
                "class": "dgs-coll-btn",
                "id": f"{nid}-btn",
                "aria-expanded": "true" if open_ else "false",
                "aria-controls": f"{nid}-body",
                "data-coll-btn": True,
            },
            esc(p["title"]),
        )
        body = _tag(
            "div",
            {
                "class": "dgs-coll-body",
                "id": f"{nid}-body",
                "role": "region",
                "aria-labelledby": f"{nid}-btn",
                "hidden": None if open_ else True,
            },
            self.children(node),
        )
        return _tag(
            "div",
            self.common(node, "dgs-coll", {"data-collapsible": True}),
            f"<h3>{btn}</h3>" + body,
        )

    def r_accordion(self, node):
        extra = {"data-accordion": True}
        if node["props"].get("single"):
            extra["data-single"] = True
        return _tag("div", self.common(node, "dgs-accordion", extra), self.children(node))

    # data
    def r_table(self, node):
        p = node["props"]
        nid = f"n-{node['id']}"
        cols = p["columns"]
        rows = p.get("rows") or []
        striped = {"yes": True, "no": False}.get(p.get("striped", "auto"), self.tokens.striped)
        sortable, filterable, paginated = (
            bool(p.get("sortable")),
            bool(p.get("filterable")),
            bool(p.get("paginated")),
        )
        ths = []
        for c in cols:
            align = _enum(c.get("align"), ("start", "center", "end"), "start")
            a = {"scope": "col", "class": f"al-{align}" if align != "start" else None}
            if c.get("numeric"):
                a["data-numeric"] = True
            if sortable:
                a["aria-sort"] = "none"
                ths.append(
                    _tag("th", a, f'<button type="button" data-sort>{esc(c["label"])}</button>')
                )
            else:
                ths.append(_tag("th", a, esc(c["label"])))
        aligns = [_enum(c.get("align"), ("start", "center", "end"), "start") for c in cols]
        trs = "".join(
            "<tr>"
            + "".join(f'<td class="al-{aligns[j]}">{esc(cell)}</td>' for j, cell in enumerate(row))
            + "</tr>"
            for row in rows
        )
        tools = ""
        if filterable:
            tools = (f'<div class="dgs-table-tools"><label class="dgs-sr" for="{nid}-filter">Filter {esc(p["caption"])}</label>'
                     f'<input type="search" class="dgs-control" id="{nid}-filter" placeholder="Filter rows" data-filter></div>')  # fmt: skip
        pager = ""
        if paginated:
            pager = ('<div class="dgs-pager"><button type="button" class="dgs-btn v-secondary sz-sm" data-pager="-1">Previous</button>'
                     '<span data-pager-status aria-live="polite"></span>'
                     '<button type="button" class="dgs-btn v-secondary sz-sm" data-pager="1">Next</button></div>')  # fmt: skip
        empty_text = p.get("empty_text") or "Nothing to show yet."
        table = (
            f'<table class="{_classes("dgs-t", "striped" if striped else None)}"><caption>{esc(p["caption"])}</caption>'
            f"<thead><tr>{''.join(ths)}</tr></thead><tbody>{trs}</tbody></table>"
        )
        body = f'<div class="dgs-data-body">{tools}<div class="dgs-table-scroll" role="region" aria-label="{esc(p["caption"])}" tabindex="0">{table}</div>{pager}</div>'
        extra = {
            "data-table": True,
            "data-page-size": str(p.get("page_size", 5)) if paginated else "0",
            "data-empty": empty_text,
        }
        return _tag(
            "div", self.common(node, "dgs-data", extra), body + self.data_states(empty_text)
        )

    def data_states(self, empty_text: str) -> str:
        return (
            f'<div class="dgs-data-state dgs-data-empty" role="status">{esc(empty_text)}</div>'
            '<div class="dgs-data-state dgs-data-error" role="alert">Could not load this data. '
            '<button type="button" class="dgs-btn v-secondary sz-sm" data-retry>Try again</button></div>'
            '<div class="dgs-data-state dgs-data-loading" role="status"><span class="dgs-sr">Loading</span></div>'
        )

    def r_chart(self, node):
        p = node["props"]
        body = f'<div class="dgs-data-body">{render_chart(node["id"], p)}</div>'
        return _tag(
            "div",
            self.common(node, "dgs-data"),
            body + self.data_states(p.get("empty_text") or "No data to show yet."),
        )

    # ------------------------------------------------------------ screens
    def screen(self, scr: dict, first: bool) -> str:
        self.screen_id = scr["id"]
        root = scr["root"]
        kids = root.get("children", [])
        head = [k for k in kids if k["type"] == "navbar"] if root["type"] != "columns" else []
        foot = [k for k in kids if k["type"] == "footer"] if root["type"] != "columns" else []
        # A navbar or footer placed directly under the root is lifted out so it is a page landmark.
        top = [
            k for k in head if kids.index(k) == 0 or all(x in head for x in kids[: kids.index(k)])
        ]
        bottom = [k for k in foot if all(x in foot for x in kids[kids.index(k) :])]
        rest = [k for k in kids if k not in top and k not in bottom]
        trimmed = {**root, "children": rest}
        fn = getattr(self, f"r_{root['type']}")
        main = (
            fn(trimmed, tag="main")
            if root["type"] != "card"
            else self.container(trimmed, "dgs-card", "main", gap=None)
        )
        main = main.replace('class="', 'class="dgs-main ', 1)
        header = (
            f'<header class="dgs-header">{"".join(self.node(k) for k in top)}</header>'
            if top
            else ""
        )
        footer = "".join(self.node(k) for k in bottom)
        a = {
            "class": "dgs-screen",
            "id": f"s-{scr['id']}",
            "data-screen-view": scr["id"],
            "data-name": scr["name"],
            "tabindex": "-1",
            "hidden": None if first else True,
        }
        return _tag("div", a, header + main + footer)


def _controls(tokens: Tokens, settings: dict, web_fonts: bool) -> str:
    def sel(key, label, options, selected):
        opts = "".join(
            f'<option value="{v}"{" selected" if v == selected else ""}>{esc(t)}</option>'
            for v, t in options
        )
        return f'<label>{esc(label)}<select data-control="{key}">{opts}</select></label>'

    theme_opts = [("auto", "System"), ("light", "Light")] + (
        [("dark", "Dark")] if tokens.has_dark else []
    )
    if not tokens.has_dark:
        theme_opts = [("light", "Light")]
    body = "".join(
        [
            sel("theme", "Theme", theme_opts, "auto" if tokens.has_dark else "light"),
            sel(
                "density",
                "Density",
                [("comfortable", "Comfortable"), ("compact", "Compact")],
                "comfortable",
            ),
            sel(
                "scenario",
                "Data",
                [
                    ("populated", "Populated"),
                    ("empty", "Empty"),
                    ("loading", "Loading"),
                    ("error", "Error"),
                ],
                "populated",
            ),
            sel(
                "motion",
                "Motion",
                [("system", "System"), ("full", "Full"), ("reduced", "Reduced")],
                "system",
            ),
            sel(
                "speed",
                "Loading speed",
                [("slow", "Slow"), ("normal", "Normal"), ("fast", "Fast"), ("instant", "Instant")],
                "normal",
            ),
            f'<label class="chk"><input type="checkbox" data-control="wireframe"{" checked" if settings["wireframe_default"] else ""}> Wireframe</label>',
            '<button type="button" data-feedback-toggle aria-pressed="false">Feedback</button>',
            '<button type="button" data-share>Copy share link</button>',
            '<label class="dgs-sr" for="dgs-share-field">Share link</label><input type="text" id="dgs-share-field" data-share-field readonly hidden>',
            '<button type="button" data-controls-hide>Hide controls</button>',
        ]
    )
    note = (
        '<p class="dgs-hint">This file loads web fonts from Google Fonts when opened.</p>'
        if web_fonts
        else ""
    )
    return (
        '<details class="dgs-controls" data-controls-bar aria-label="Prototype controls"><summary>Prototype controls</summary>'
        f'<div class="dgs-controls-body">{body}{note}</div></details>'
        '<button type="button" class="dgs-showctl" data-controls-show hidden>Show controls</button>'
    )


def _font_link(tokens: Tokens) -> str:
    fams = [
        f"family={quote(n).replace('%20', '+')}:wght@{';'.join(str(w) for w in tokens.weights[:6])}"
        for n in tokens.web_font_families
    ]
    if not fams:
        return ""
    href = "https://fonts.googleapis.com/css2?" + "&".join(fams) + "&display=swap"
    return f'<link rel="stylesheet" href="{esc(href)}">'


def render_html(
    spec: dict, theme: dict | None, images: dict[str, ImageRecord] | None = None
) -> tuple[str, list[str]]:
    """-> ``(html, warnings)``. Raises ``RenderError`` if the spec is invalid.

    ``images`` maps image id to its stored record (``images.load_images``); an image component whose
    id is not in it renders as the labelled placeholder with a warning."""
    issues = validate_spec(spec)
    if issues:
        raise RenderError(issues)
    spec = normalise(spec)
    settings = spec["settings"]
    tokens = build_tokens(theme)
    r = _Render(spec, tokens, images)
    screens = "".join(r.screen(s, i == 0) for i, s in enumerate(spec["screens"]))
    web_fonts = bool(settings["web_fonts"]) and bool(tokens.web_font_families)
    warnings = list(tokens.warnings) + r.warnings
    if settings["web_fonts"] and not tokens.web_font_families:
        warnings.append(
            "Web fonts are on, but every font in the design system is a common system font; nothing is loaded."
        )
    source = runtime_source()
    assert "</script" not in source.lower()
    csp = f"default-src 'none'; style-src 'unsafe-inline'{' https://fonts.googleapis.com' if web_fonts else ''}; img-src data:; "
    if web_fonts:
        csp += "font-src https://fonts.gstatic.com; "
    csp += f"script-src '{runtime_hash(source)}'; base-uri 'none'; form-action 'none'"
    start = spec["screens"][0]["id"]
    show = bool(settings["show_controls"])
    html_attrs = {
        "lang": "en-GB", "data-viewport": settings["viewport"], "data-density": "comfortable", "data-motion": "system",
        "data-scenario": "populated", "data-wireframe": "true" if settings["wireframe_default"] else "false",
        "data-start": start, "data-controls": "true" if show else "false", "data-has-dark": "true" if tokens.has_dark else "false",
    }  # fmt: skip
    head = (
        '<meta charset="utf-8">'
        f'<meta http-equiv="Content-Security-Policy" content="{esc(csp)}">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<meta name="color-scheme" content="{"light dark" if tokens.has_dark else "light"}">'
        f"<title>{esc(spec['title'])}</title>{_font_link(tokens) if web_fonts else ''}"
        f'<style id="dgs-tokens">\n{tokens.css}\n</style>'
        f'<style id="dgs-styles">\n{build_css(tokens.narrow)}\n</style>'
    )
    fontnote = (
        '<p class="dgs-fontnote">This file loads web fonts from Google Fonts when it is opened.</p>'
        if web_fonts
        else ""
    )
    body = (
        f'<div class="dgs-frame" id="dgs-frame">{screens}{fontnote}</div>'
        f'<div class="dgs-overlays">{"".join(r.overlays)}'
        '<div class="dgs-toasts" role="region" aria-label="Notifications" aria-live="polite" data-toasts></div></div>'
        f"{_controls(tokens, settings, web_fonts) if show else ''}"
        f"<script>{source}</script>"
    )
    return (
        f"<!DOCTYPE html>\n<html{_attrs(html_attrs)}><head>{head}</head><body>{body}</body></html>\n",
        warnings,
    )
