"""Page spec, component registry, starters and the documents API (ADR 0017, slice 2b)."""

import copy

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select, text

from app.db import SessionLocal, engine
from app.models import DesignDocument
from app.services.design_document import (
    components_schema,
    get_starter,
    list_starters,
    normalise,
    validate_spec,
)
from app.services.design_document import registry as R
from app.services.design_document import spec as S
from app.services.design_document.inline import check_link, parse_inline, unsafe_text
from app.services.design_document.starters import starter_ids

DOCS = "/api/design-documents"
DS = "/api/design-systems"


def node(id_, type_="text", props=None, children=None, actions=None):
    n = {"id": id_, "type": type_, "props": props if props is not None else {"text": "Hello"}}
    if children is not None:
        n["children"] = children
    if actions is not None:
        n["actions"] = actions
    return n


def spec(*children, root_props=None, extra_screens=(), settings=None):
    s = {
        "version": 1,
        "title": "T",
        "screens": [
            {
                "id": "home",
                "name": "Home",
                "root": node("root", "stack", root_props or {}, list(children)),
            },
            *extra_screens,
        ],
    }
    if settings is not None:
        s["settings"] = settings
    return s


def paths(s) -> dict[str, str]:
    return {i["path"]: i["message"] for i in validate_spec(s)}


def test_a_minimal_spec_is_valid_and_settings_are_normalised():
    s = spec(node("t1"))
    assert validate_spec(s) == []
    n = normalise(s)
    assert n["settings"] == {
        "viewport": "desktop", "wireframe_default": False, "show_controls": True, "web_fonts": False,
        "page_size": "A4", "orientation": "portrait", "margins": "normal",
    }  # fmt: skip
    assert "settings" not in s  # the input is not mutated


# ---------------------------------------------------------------- registry and schema
def test_registry_is_complete_and_consistent():
    wanted = {
        "stack", "row", "columns", "grid", "section", "card", "heading", "text", "list",
        "divider", "spacer", "badge", "avatar", "alert", "image", "navbar", "side_menu", "tabs",
        "tab", "breadcrumb", "pagination", "footer", "button", "input", "form", "modal",
        "collapsible", "accordion", "toast_trigger", "table", "chart",
    }  # fmt: skip
    assert set(R.COMPONENTS) == wanted
    for c in R.COMPONENTS.values():
        assert c.category in R.CATEGORIES
        assert len({p.name for p in c.all_props}) == len(c.all_props)
        for p in c.all_props:
            assert p.kind in R.KINDS
            if p.kind in ("enum", "color-role", "space"):
                assert p.options and (p.default is None or p.default in p.options)
        for _event, types in c.actions:
            assert set(types) <= set(R.ACTIONS)
        for child in R.allowed_children(c):
            assert child in R.COMPONENTS
    for t in R.ROOT_TYPES:
        assert R.allowed_children(R.COMPONENTS[t])


def test_layout_props_are_flow_based_with_theme_scale_names_only():
    stack = R.COMPONENTS["stack"]
    names = {p.name for p in stack.props}
    assert {
        "align",
        "justify",
        "gap",
        "padding",
        "width",
        "background",
        "radius",
        "shadow",
    } <= names
    assert not names & {"x", "y", "left", "top", "position", "style", "class"}
    assert stack.prop("gap").kind == "space" and stack.prop("background").kind == "color-role"
    assert stack.prop("background").options == tuple(R.ROLES)


def test_components_endpoint_exposes_the_registry(client):
    r = client.get("/api/design-components")
    assert r.status_code == 200
    body = r.json()
    assert body == components_schema()
    assert body["limits"] == {
        "max_spec_bytes": 1048576, "max_nodes": 2000, "max_depth": 8, "max_screens": 40,
        "max_actions_per_node": 6, "max_title_length": 120,
    }  # fmt: skip
    by = {c["type"]: c for c in body["components"]}
    assert len(by) == 31
    button = by["button"]
    assert set(button) == {
        "type", "label", "category", "description", "props", "allowed_children", "min_children",
        "max_children", "allowed_parents", "actions",
    }  # fmt: skip
    variant = next(p for p in button["props"] if p["name"] == "variant")
    assert variant["kind"] == "enum" and variant["options"] == [
        "primary",
        "secondary",
        "ghost",
        "danger",
    ]
    assert {"name", "label", "kind", "options", "default", "required", "maxLength"} <= set(variant)
    assert button["allowed_children"] == [] and button["actions"] == {
        "click": [t for t in R.ACTIONS if t != "submit_form"]
    }
    assert by["tab"]["allowed_parents"] == ["tabs"] and by["tabs"]["allowed_children"] == ["tab"]
    assert "tab" not in by["stack"]["allowed_children"]
    table = by["table"]
    cols = next(p for p in table["props"] if p["name"] == "columns")
    assert cols["kind"] == "list" and {f["name"] for f in cols["item_fields"]} == {
        "label", "align", "numeric",
    }  # fmt: skip
    assert next(p for p in table["props"] if p["name"] == "rows")["kind"] == "table-data"
    assert next(p for p in by["chart"]["props"] if p["name"] == "data")["kind"] == "chart-data"
    assert {a["type"] for a in body["actions"]} == set(R.ACTIONS)
    assert body["root_types"] == list(R.ROOT_TYPES)
    assert {"success", "danger", "muted_text"} <= set(body["vocabularies"]["colour_roles"])


# ---------------------------------------------------------------- starters
@pytest.mark.parametrize("sid", starter_ids())
def test_every_starter_is_valid(sid):
    s = get_starter(sid)
    assert validate_spec(s["spec"]) == [], sid
    assert S.spec_bytes(s["spec"]) < 100_000


def test_starters_cover_every_component_and_many_actions():
    used, actions = set(), set()
    for item in list_starters():
        used |= set(item["components"])
        stack = [sc["root"] for sc in get_starter(item["id"])["spec"]["screens"]]
        while stack:
            n = stack.pop()
            actions |= {a["type"] for a in n.get("actions", [])}
            stack.extend(n.get("children", []))
    assert used == set(R.COMPONENTS)
    assert actions >= set(R.ACTIONS)


def test_starters_api(client):
    items = client.get("/api/design-starters").json()
    assert [i["id"] for i in items] == ["landing", "dashboard", "form", "settings", "list-detail"]
    assert set(items[0]) == {"id", "name", "description", "screens", "components"}
    one = client.get("/api/design-starters/dashboard").json()
    assert set(one) == {"id", "name", "description", "spec"} and one["spec"]["version"] == 1
    assert client.get("/api/design-starters/nope").status_code == 404


# ---------------------------------------------------------------- rejection classes with paths
def test_unknown_type_prop_and_field_have_precise_paths():
    s = spec(node("a"), node("b"), node("c", "button", {"label": "Go", "variant": "huge"}))
    assert "screens[0].root.children[2].props.variant" in paths(s)
    s = spec(node("a", "wizard"))
    assert "screens[0].root.children[0].type" in paths(s)
    s = spec(node("a", "text", {"text": "x", "colour": "red"}))
    assert "Unknown property 'colour'" in paths(s)["screens[0].root.children[0].props.colour"]
    s = spec({**node("a"), "style": "color:red"})
    assert "screens[0].root.children[0].style" in paths(s)
    s = spec({**node("a"), "onclick": "x()"})
    assert "screens[0].root.children[0].onclick" in paths(s)
    s = spec(node("a", "text", {}))
    assert "screens[0].root.children[0].props.text" in paths(s)
    s = spec(node("a"))
    s["extra"] = 1
    assert "extra" in paths(s)


@pytest.mark.parametrize(
    "prop,value",
    [
        ("style", "color:red"), ("class", "x"), ("html", "<b>x</b>"), ("onclick", "x()"),
        ("src", "https://example.com/a.png"), ("url", "https://example.com"),
    ],
)  # fmt: skip
def test_style_class_html_and_src_props_are_never_accepted(prop, value):
    for comp in ("text", "button", "stack", "image", "card"):
        base = {"text": {"text": "x"}, "button": {"label": "x"}, "stack": {}, "card": {},
                "image": {"alt": "x"}}[comp]  # fmt: skip
        s = spec(node("a", comp, {**base, prop: value}))
        assert f"screens[0].root.children[0].props.{prop}" in paths(s), (comp, prop)


@pytest.mark.parametrize(
    "bad",
    [
        "<b>bold</b>", "a <script>alert(1)</script>", "</script><script>x", "<img src=x onerror=1>",
        "<!-- c -->", "javascript:alert(1)", "JaVaScRiPt : x", "background:url(http://x/y)",
        "expression(alert(1))", "&#60;script&#62;", "line\x00break", "tab\x07bell",
    ],
)  # fmt: skip
def test_hostile_text_is_refused_everywhere_text_is_accepted(bad):
    for s, where in (
        (spec(node("a", "text", {"text": bad})), "screens[0].root.children[0].props.text"),
        (spec(node("a", "button", {"label": bad})), "screens[0].root.children[0].props.label"),
        (spec(node("a", "list", {"items": [bad]})), "screens[0].root.children[0].props.items[0]"),
        (spec(node("a", "heading", {"text": "x"}), root_props={}), None),
    ):
        if where:
            assert where in paths(s), bad
    t = spec(node("a"))
    t["title"] = bad
    assert "title" in paths(t)
    t = spec(node("a"))
    t["screens"][0]["name"] = bad
    assert "screens[0].name" in paths(t)


def test_plain_text_with_symbols_is_accepted():
    assert unsafe_text("a<b") is not None  # a < followed by a letter looks like a tag
    for ok in ("5 > 3 & 4 < 9", 'Tom & Jerry\'s "best"', "100% done; (really)", "x\ny", "1 < 2"):
        s = spec(node("a", "text", {"text": ok}))
        assert validate_spec(s) == [], ok
    assert unsafe_text("one\ntwo") is not None  # single-line fields refuse a newline


def test_colours_are_roles_never_literals():
    for bad in ("#ff0000", "red", "rgb(1,2,3)", "var(--c-primary)", "Primary"):
        s = spec(node("a", "stack", {"background": bad}))
        assert "screens[0].root.children[0].props.background" in paths(s), bad
    assert validate_spec(spec(node("a", "stack", {"background": "muted_text"}))) == []
    s = spec(node("a", "heading", {"text": "x", "color": "#fff"}))
    assert "screens[0].root.children[0].props.color" in paths(s)


def test_spacing_and_sizes_are_scale_names_or_small_enums():
    for prop in ("gap", "padding"):
        for bad in ("12px", "1rem", "huge", 8):
            s = spec(node("a", "stack", {prop: bad}))
            assert f"screens[0].root.children[0].props.{prop}" in paths(s), (prop, bad)
    for bad in ("300px", "100%", "x"):
        assert "screens[0].root.children[0].props.width" in paths(
            spec(node("a", "stack", {"width": bad}))
        )
    assert (
        validate_spec(spec(node("a", "stack", {"gap": "2xl", "padding": "none", "width": "wide"})))
        == []
    )


def test_links_are_same_document_or_https_only():
    def crumb(href):
        return node("a", "footer", {"items": [{"label": "L", "href": href}]})

    for bad in (
        "javascript:alert(1)", "http://example.com", "//example.com", "data:text/html,x",
        "ftp://x", "https://exa mple.com", "https://x.com/\"onmouseover=\"x", "#other",
        "https://x.com/url(x)",
    ):  # fmt: skip
        assert "screens[0].root.children[0].props.items[0].href" in paths(spec(crumb(bad))), bad
    assert validate_spec(spec(crumb("https://example.com/a?b=1#c"))) == []
    assert validate_spec(spec(crumb("#screen:home"))) == []
    assert (
        "No screen with id 'gone'"
        in paths(spec(crumb("#screen:gone")))["screens[0].root.children[0].props.items[0].href"]
    )
    both = node(
        "a", "footer", {"items": [{"label": "L", "href": "https://x.com", "screen": "home"}]}
    )
    assert "screens[0].root.children[0].props.items[0]" in paths(spec(both))
    assert check_link("https://x.com") == ("url", "https://x.com")
    assert check_link("#screen:a-b") == ("screen", "a-b")


def test_inline_links_in_text_are_checked_too():
    ok = node(
        "a", "text", {"text": "See **this** and [home](#screen:home) or [web](https://x.com)."}
    )
    assert validate_spec(spec(ok)) == []
    for bad in ("[x](javascript:alert(1))", "[x](http://x.com)", "[x](#screen:missing)"):
        assert "screens[0].root.children[0].props.text" in paths(
            spec(node("a", "text", {"text": bad}))
        )
    kinds = [k for k, _t, _l in parse_inline("**b** *i* [l](https://x.com) plain")]
    assert kinds == ["bold", "plain", "italic", "plain", "link", "plain"]


def test_images_without_a_chosen_picture_are_placeholders_with_required_alt():
    assert validate_spec(spec(node("a", "image", {"alt": "A chart"}))) == []
    assert "screens[0].root.children[0].props.alt" in paths(spec(node("a", "image", {})))
    assert "screens[0].root.children[0].props.alt" in paths(spec(node("a", "image", {"alt": ""})))
    assert "screens[0].root.children[0].props.src" in paths(
        spec(node("a", "image", {"alt": "x", "src": "data:image/png;base64,AA"}))
    )


def test_limits_depth_nodes_screens_ids_and_size():
    deep = node("n0", "stack", {})
    cur = deep
    for i in range(1, 12):
        nxt = node(f"n{i}", "stack", {})
        cur["children"] = [nxt]
        cur = nxt
    s = spec(deep)  # root + 12 levels
    assert any("Nested deeper than 8 levels" in m for m in paths(s).values())
    seven = node("d0", "stack", {})
    cur = seven
    for i in range(1, 7):
        nxt = node(f"d{i}", "stack", {})
        cur["children"] = [nxt]
        cur = nxt
    assert validate_spec(spec(seven)) == []  # root(1) + 7 = depth 8 is the maximum
    eight = copy.deepcopy(seven)
    cur = eight
    while cur.get("children"):
        cur = cur["children"][0]
    cur["children"] = [node("d99", "stack", {})]
    assert validate_spec(spec(eight)) != []

    over = spec(
        *[node(f"y{i}", "stack", {}, [node(f"z{i}-{j}") for j in range(50)]) for i in range(40)]
    )
    assert S._count_nodes(over["screens"]) > 2000
    assert paths(over) == {"screens": "At most 2,000 components in total."}

    screens = [
        {"id": f"s{i}", "name": "S", "root": node(f"r{i}", "stack", {})} for i in range(1, 41)
    ]
    assert "screens" in paths({"version": 1, "title": "T", "screens": [*screens, screens[0]]})
    s = spec(node("a"), node("a"))
    assert "screens[0].root.children[1].id" in paths(s)
    for bad in ("A", "has space", "x" * 41, "", "ü", "a.b", 5):
        s = spec(node(bad if isinstance(bad, str) else "q"))
        s["screens"][0]["root"]["children"][0]["id"] = bad
        assert "screens[0].root.children[0].id" in paths(s), bad
    s = spec(node("a"))
    s["screens"].append({"id": "home", "name": "Again", "root": node("r2", "stack", {})})
    assert "screens[1].id" in paths(s)
    s = spec(node("a", "text", {"text": "x" * 2001}))
    assert (
        "maxLength" not in paths(s)
        and "At most 2000 characters" in paths(s)["screens[0].root.children[0].props.text"]
    )

    huge = spec(node("a", "text", {"text": "y" * 1_100_000}))
    assert S.is_too_large(huge)
    assert "$" in paths(huge)


def test_non_json_and_non_object_specs_are_refused():
    assert paths([]) == {"$": "The spec must be a JSON object."}
    assert "version" in paths({"title": "T", "screens": []})
    assert "screens" in paths({"version": 1, "title": "T", "screens": []})
    assert "settings.viewport" in paths(spec(node("a"), settings={"viewport": "tv"}))
    assert "settings.web_fonts" in paths(spec(node("a"), settings={"web_fonts": "yes"}))
    assert "settings.theme" in paths(spec(node("a"), settings={"theme": "dark"}))


def test_children_rules():
    assert "screens[0].root.children[0].children" in paths(
        spec(node("a", "text", children=[node("b")]))
    )
    s = spec(node("t", "tabs", {}, [node("p")]))
    assert "screens[0].root.children[0].children[0].type" in paths(s)
    assert "screens[0].root.children[0].children" in paths(spec(node("t", "tabs", {})))
    s = spec(node("t", "stack", {}, [node("tb", "tab", {"label": "x"})]))
    assert any("can only be used inside" in m for m in paths(s).values())
    s = spec(node("c", "columns", {"ratios": "1-1"}, [node("a"), node("b"), node("c2")]))
    assert "screens[0].root.children[0].children" in paths(s)
    s = spec(node("acc", "accordion", {}, [node("x")]))
    assert "screens[0].root.children[0].children[0].type" in paths(s)
    bad_root = spec()
    bad_root["screens"][0]["root"] = node("r", "text")
    assert "screens[0].root.type" in paths(bad_root)


def test_node_specific_rules():
    t = node(
        "t",
        "table",
        {"caption": "c", "columns": [{"label": "A"}, {"label": "B"}], "rows": [["1", "2"], ["3"]]},
    )
    assert "screens[0].root.children[0].props.rows[1]" in paths(spec(t))
    assert "screens[0].root.children[0].props.columns[0].label" in paths(
        spec(node("t", "table", {"caption": "c", "columns": [{}]}))
    )
    assert "screens[0].root.children[0].props.columns[0].width" in paths(
        spec(node("t", "table", {"caption": "c", "columns": [{"label": "A", "width": 5}]}))
    )
    s = node("i", "input", {"label": "L", "name": "x", "input_type": "select"})
    assert "screens[0].root.children[0].props.options" in paths(spec(s))
    s = node("i", "input", {"label": "L", "name": "Bad Key"})
    assert "screens[0].root.children[0].props.name" in paths(spec(s))
    s = node("i", "input", {"label": "L", "name": "x", "pattern": "(a+)+$"})
    assert "screens[0].root.children[0].props.pattern" in paths(
        spec(s)
    )  # presets only, no free regex
    s = node("i", "input", {"label": "L", "name": "x", "min_length": 9, "max_length": 3})
    assert "screens[0].root.children[0].props.min_length" in paths(spec(s))
    s = node("i", "input", {"label": "L", "name": "x", "match": "nope"})
    assert (
        "No component with id 'nope'" in paths(spec(s))["screens[0].root.children[0].props.match"]
    )
    s = spec(node("i", "input", {"label": "L", "name": "x", "match": "j"}), node("j", "text"))
    assert "'j' is a 'text'; expected: input" in paths(s)["screens[0].root.children[0].props.match"]
    chart = {
        "title": "c",
        "chart_type": "pie",
        "data": {"categories": ["a", "b"], "series": [{"name": "s", "values": [1, -2]}]},
    }
    assert "screens[0].root.children[0].props.data.series[0].values" in paths(
        spec(node("c", "chart", chart))
    )
    chart = {
        "title": "c",
        "data": {"categories": ["a", "b"], "series": [{"name": "s", "values": [1]}]},
    }
    assert "screens[0].root.children[0].props.data.series[0].values" in paths(
        spec(node("c", "chart", chart))
    )
    chart = {
        "title": "c",
        "data": {"categories": ["a"], "series": [{"name": "s", "values": [float("nan")]}]},
    }
    assert paths(spec(node("c", "chart", chart)))
    chart = {
        "title": "c",
        "data": {"categories": ["a"], "series": [{"name": "s", "values": [True]}]},
    }
    assert "screens[0].root.children[0].props.data.series[0].values[0]" in paths(
        spec(node("c", "chart", chart))
    )
    assert "screens[0].root.children[0].props.current" in paths(
        spec(node("p", "pagination", {"pages": 2, "current": 3}))
    )
    assert "screens[0].root.children[0].props.show_if" in paths(
        spec(node("a", "text", {"text": "x", "show_if": "Bad Key"}))
    )
    assert validate_spec(spec(node("a", "text", {"text": "x", "show_if": "!flag_1"}))) == []


# ---------------------------------------------------------------- actions
def act(**kw):
    return {"on": "click", **kw}


def button(id_, *actions):
    return node(id_, "button", {"label": "Go"}, actions=list(actions))


def test_actions_are_declarative_and_validated():
    ok = spec(
        node("m", "modal", {"title": "M"}, [button("close", act(type="close_modal"))]),
        button("open", act(type="open_modal", target="m"), act(type="navigate", screen="home"),
               act(type="show_toast", text="Hi", kind="success"),
               act(type="set_value", key="k", value="v"), act(type="toggle_state", key="k"),
               act(type="simulate_loading", ms=500)),
    )  # fmt: skip
    assert validate_spec(ok) == []
    base = "screens[0].root.children[%d].actions[%d]"
    cases = [
        (act(type="eval", code="alert(1)"), base % (0, 0) + ".type"),
        (act(type="navigate", screen="nowhere"), base % (0, 0) + ".screen"),
        (act(type="navigate"), base % (0, 0) + ".screen"),
        (act(type="open_modal", target="open"), base % (0, 0) + ".target"),
        (act(type="open_modal", target="ghost"), base % (0, 0) + ".target"),
        (act(type="show_toast", text="<b>x</b>"), base % (0, 0) + ".text"),
        (act(type="show_toast", text="x", kind="loud"), base % (0, 0) + ".kind"),
        (act(type="simulate_loading", ms=5), base % (0, 0) + ".ms"),
        (act(type="navigate", screen="home", script="x()"), base % (0, 0) + ".script"),
        (act(type="navigate", screen="home", code="x"), base % (0, 0) + ".code"),
        (act(type="submit_form", outcome="success", message="x"), base % (0, 0) + ".type"),
        (act(type="set_value", key="Bad", value="x"), base % (0, 0) + ".key"),
        ({"type": "back"}, base % (0, 0) + ".on"),
        ({"on": "hover", "type": "back"}, base % (0, 0) + ".on"),
        ({"on": "click", "type": 5}, base % (0, 0) + ".type"),
    ]
    for action, path in cases:
        s = spec(node("m", "modal", {"title": "M"}), button("b", action))
        s["screens"][0]["root"]["children"][1]["actions"] = [action]
        got = paths(s)
        want = path.replace("children[0]", "children[1]")
        assert want in got, (action, got)


def test_action_event_and_component_rules():
    assert "screens[0].root.children[0].actions" in paths(
        spec(node("a", "text", actions=[act(type="back")]))
    )
    form = node(
        "f",
        "form",
        {},
        [],
        actions=[{"on": "submit", "type": "submit_form", "outcome": "error", "message": "Failed"}],
    )
    assert validate_spec(spec(form)) == []
    form["actions"] = [{"on": "submit", "type": "add_row", "target": "t", "cells": []}]
    assert "screens[0].root.children[0].actions[0].type" in paths(spec(form))
    s = spec(
        node("a", "stack", {}, actions=[{"on": "load", "type": "simulate_loading", "ms": 300}])
    )
    assert validate_spec(s) == []
    too_many = spec(button("b", *[act(type="back")] * 7))
    assert "screens[0].root.children[0].actions" in paths(too_many)


def test_switch_tab_checks_the_tab_belongs_to_the_tabs():
    tabs = node(
        "ts", "tabs", {}, [node("t1", "tab", {"label": "A"}), node("t2", "tab", {"label": "B"})]
    )
    other = node("os", "tabs", {}, [node("o1", "tab", {"label": "A"})])
    good = button("g", act(type="switch_tab", target="ts", tab="t2"))
    assert validate_spec(spec(tabs, other, good)) == []
    bad = button("g", act(type="switch_tab", target="ts", tab="o1"))
    assert "screens[0].root.children[2].actions[0].tab" in paths(spec(tabs, other, bad))
    wrong_kind = button("g", act(type="switch_tab", target="ts", tab="g"))
    assert "screens[0].root.children[2].actions[0].tab" in paths(spec(tabs, other, wrong_kind))


def test_error_list_is_capped_and_never_raises():
    s = spec(*[node(f"b{i}", "wizard") for i in range(200)])
    assert len(validate_spec(s)) == S.MAX_ERRORS
    assert validate_spec({"version": 1, "title": "T", "screens": [5, None, "x"]})


# ---------------------------------------------------------------- API
def ds_body(name="Brand", primary="#123456"):
    return {"name": name, "markdown": f"# {name}\n- Primary: {primary}\n"}


def make_ds(client, **kw):
    r = client.post(DS, json=ds_body(**kw))
    assert r.status_code == 201, r.text
    return r.json()


def starter_spec(client, sid="form"):
    return client.get(f"/api/design-starters/{sid}").json()["spec"]


def test_validate_endpoint(client):
    good = client.post(f"{DOCS}/validate", json={"spec": starter_spec(client)})
    assert good.status_code == 200 and good.json() == {"ok": True, "errors": []}
    bad = spec(node("a", "button", {"label": "x", "variant": "huge"}))
    r = client.post(f"{DOCS}/validate", json={"spec": bad}).json()
    assert r["ok"] is False
    assert r["errors"] == [
        {"path": "screens[0].root.children[0].props.variant", "message": r["errors"][0]["message"]}
    ]
    assert "Must be one of: primary" in r["errors"][0]["message"]
    assert client.post(f"{DOCS}/validate", json={"spec": "x"}).status_code == 422
    assert client.post(f"{DOCS}/validate", json={}).status_code == 422


def test_preview_returns_html_and_stores_nothing(client):
    r = client.post(f"{DOCS}/preview", json={"spec": starter_spec(client)})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"html", "warnings"} and body["html"].startswith("<!DOCTYPE html>")
    ds = make_ds(client)
    r = client.post(
        f"{DOCS}/preview", json={"spec": starter_spec(client), "design_system_id": ds["id"]}
    )
    assert "#123456" in r.json()["html"]
    with SessionLocal() as s:
        assert s.scalars(select(DesignDocument)).all() == []
    assert client.get(DOCS).json() == []
    missing = client.post(
        f"{DOCS}/preview",
        json={
            "spec": starter_spec(client),
            "design_system_id": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert missing.status_code == 404
    bad = client.post(f"{DOCS}/preview", json={"spec": spec(node("a", "wizard"))})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_spec"
    assert bad.json()["error"]["details"][0]["path"] == "screens[0].root.children[0].type"


def test_create_requires_a_valid_spec_and_name(client):
    r = client.post(DOCS, json={"name": "  ", "spec": starter_spec(client)})
    assert r.status_code == 422
    r = client.post(DOCS, json={"name": "x" * 121, "spec": starter_spec(client)})
    assert r.status_code == 422
    r = client.post(
        DOCS, json={"name": "Doc", "spec": spec(node("a", "text", {"text": "<script>x"}))}
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_spec"
    assert "screens[0].root.children[0].props.text" in r.json()["error"]["message"]
    r = client.post(
        DOCS, json={"name": "Doc", "spec": spec(node("a", "text", {"text": "y" * 1_100_000}))}
    )
    assert r.status_code == 413 and r.json()["error"]["code"] == "spec_too_large"
    r = client.post(
        DOCS,
        json={
            "name": "Doc",
            "spec": starter_spec(client),
            "design_system_id": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert r.status_code == 404
    assert client.get(DOCS).json() == []


def test_document_crud_duplicate_and_detached_flag(client):
    ds = make_ds(client)
    created = client.post(
        DOCS,
        json={
            "name": "Landing",
            "spec": starter_spec(client, "landing"),
            "design_system_id": ds["id"],
        },
    )
    assert created.status_code == 201
    doc = created.json()
    assert doc["design_system_id"] == ds["id"] and doc["design_system_name"] == "Brand"
    assert doc["detached"] is False and doc["uses_defaults"] is False
    assert (
        doc["screens"] == 2
        and doc["components"] > 20
        and doc["spec"]["settings"]["show_controls"] is True
    )
    assert "theme_snapshot" not in doc

    plain = client.post(DOCS, json={"name": "Plain", "spec": starter_spec(client)}).json()
    assert (
        plain["design_system_id"] is None
        and plain["detached"] is False
        and plain["uses_defaults"] is True
    )

    listing = client.get(DOCS).json()
    assert {d["name"] for d in listing} == {"Landing", "Plain"} and "spec" not in listing[0]
    assert client.get(f"{DOCS}/{doc['id']}").json()["spec"] == doc["spec"]

    patched = client.patch(f"{DOCS}/{doc['id']}", json={"name": "Landing v2"}).json()
    assert patched["name"] == "Landing v2"
    assert client.patch(f"{DOCS}/{doc['id']}", json={"name": ""}).status_code == 422
    assert (
        client.patch(f"{DOCS}/{doc['id']}", json={"spec": spec(node("a", "wizard"))}).status_code
        == 422
    )
    new_spec = starter_spec(client, "settings")
    assert client.patch(f"{DOCS}/{doc['id']}", json={"spec": new_spec}).json()["screens"] == 1

    dup = client.post(f"{DOCS}/{doc['id']}/duplicate")
    assert dup.status_code == 201 and dup.json()["name"] == "Landing v2 (copy)"
    assert dup.json()["id"] != doc["id"] and dup.json()["design_system_id"] == ds["id"]

    assert client.delete(f"/api/design-systems/{ds['id']}").status_code == 204
    after = client.get(f"{DOCS}/{doc['id']}").json()
    assert after["design_system_id"] is None and after["detached"] is True
    assert after["design_system_name"] == "Brand" and after["uses_defaults"] is False
    assert client.get(f"{DOCS}/{plain['id']}").json()["detached"] is False
    assert client.get(f"{DOCS}/{doc['id']}/render?format=html").status_code == 200  # still renders

    ds2 = make_ds(client, name="Other", primary="#abcdef")
    reattached = client.patch(f"{DOCS}/{doc['id']}", json={"design_system_id": ds2["id"]}).json()
    assert reattached["detached"] is False and reattached["design_system_name"] == "Other"

    assert client.delete(f"{DOCS}/{doc['id']}").status_code == 204
    assert client.get(f"{DOCS}/{doc['id']}").status_code == 404
    assert client.delete(f"{DOCS}/{doc['id']}").status_code == 404
    assert client.get(f"{DOCS}/not-a-uuid").status_code == 422
    assert client.post(f"{DOCS}/{doc['id']}/duplicate").status_code == 404


def test_render_uses_live_theme_when_attached_and_snapshot_when_detached(client):
    ds = make_ds(client, primary="#111111")
    doc = client.post(
        DOCS, json={"name": "D", "spec": starter_spec(client), "design_system_id": ds["id"]}
    ).json()

    def html():
        r = client.get(f"{DOCS}/{doc['id']}/render?format=html")
        assert r.status_code == 200
        return r.text

    assert "--c-primary:#111111" in html()
    client.patch(f"{DS}/{ds['id']}", json={"markdown": "# Brand\n- Primary: #222222\n"})
    assert "--c-primary:#222222" in html()  # live theme while attached
    with SessionLocal() as s:
        row = s.get(DesignDocument, doc["id"])
        assert (
            row.theme_snapshot["colors"]["light"]["primary"]["value"] == "#111111"
        )  # not yet saved
    client.patch(f"{DOCS}/{doc['id']}", json={"name": "D2"})  # a save refreshes the snapshot
    with SessionLocal() as s:
        row = s.get(DesignDocument, doc["id"])
        assert row.theme_snapshot["colors"]["light"]["primary"]["value"] == "#222222"
        assert row.snapshot_name == "Brand"
    client.patch(f"{DS}/{ds['id']}", json={"markdown": "# Brand\n- Primary: #333333\n"})
    client.delete(f"{DS}/{ds['id']}")
    assert "--c-primary:#222222" in html()  # detached: the frozen snapshot, not the last live value


def test_render_endpoint_headers_and_formats(client):
    doc = client.post(DOCS, json={"name": "My Page: v1!", "spec": starter_spec(client)}).json()
    r = client.get(f"{DOCS}/{doc['id']}/render?format=html")
    assert r.status_code == 200
    assert r.headers["content-type"] == "text/html; charset=utf-8"
    assert r.headers["content-disposition"] == 'attachment; filename="my-page-v1.html"'
    assert r.headers["x-content-type-options"] == "nosniff"
    assert client.get(f"{DOCS}/{doc['id']}/render").status_code == 200  # html is the default
    d = client.get(f"{DOCS}/{doc['id']}/render?format=docx")  # Word output arrived in slice 2c
    assert d.status_code == 200
    assert d.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert d.content[:2] == b"PK"
    assert client.get(f"{DOCS}/{doc['id']}/render?format=pdf").status_code == 422
    assert (
        client.get("/api/design-documents/00000000-0000-0000-0000-000000000000/render").status_code
        == 404
    )


def test_the_request_guard_applies(client):
    r = client.post(DOCS, content="spec=1", headers={"content-type": "text/plain"})
    assert r.status_code == 415
    r = client.post(
        f"{DOCS}/validate", json={"spec": {}}, headers={"origin": "https://evil.example"}
    )
    assert r.status_code == 403


# ---------------------------------------------------------------- migration 0012
def test_migration_0012_up_and_down():
    cfg = Config("alembic.ini")
    command.check(cfg)  # the model matches the migration
    try:
        command.downgrade(cfg, "b5e7a9c1d046")
        with engine.connect() as conn:
            tables = {
                r[0]
                for r in conn.execute(
                    text(
                        "SELECT table_name FROM information_schema.tables WHERE table_schema='public'"
                    )
                )
            }
        assert "design_documents" not in tables and "design_systems" in tables
    finally:
        command.upgrade(cfg, "head")
    with engine.connect() as conn:
        cols = {
            r[0]: (r[1], r[2])
            for r in conn.execute(
                text(
                    "SELECT column_name, data_type, is_nullable FROM information_schema.columns WHERE table_name='design_documents'"
                )
            )
        }
        fk = conn.execute(
            text(
                "SELECT rc.delete_rule FROM information_schema.referential_constraints rc "
                "JOIN information_schema.table_constraints tc ON tc.constraint_name = rc.constraint_name "
                "WHERE tc.table_name='design_documents'"
            )
        ).scalar()
    assert cols == {
        "id": ("uuid", "NO"), "name": ("character varying", "NO"), "design_system_id": ("uuid", "YES"),
        "theme_snapshot": ("jsonb", "NO"), "snapshot_name": ("character varying", "YES"),
        "spec": ("jsonb", "NO"), "created_at": ("timestamp with time zone", "NO"),
        "updated_at": ("timestamp with time zone", "NO"),
    }  # fmt: skip
    assert fk == "SET NULL"
    command.check(cfg)


# ---------------------------------------------------------------- slice 2c: images and page setup
UUID_A = "0f8fad5b-d9cb-469f-a165-70867728950e"


def img(extra=None, id_="a"):
    return node(id_, "image", {"alt": "A chart", **(extra or {})})


def test_image_component_props_and_the_image_ref_kind():
    ok = {"image_id": UUID_A, "fit": "contain", "width": "wide", "caption": "Fig 1",
          "decorative": False}  # fmt: skip
    assert validate_spec(spec(img(ok))) == []
    base = "screens[0].root.children[0].props."
    assert base + "image_id" in paths(spec(img({"image_id": "not-a-uuid"})))
    assert base + "image_id" in paths(spec(img({"image_id": UUID_A.upper()})))  # canonical only
    assert base + "image_id" in paths(spec(img({"image_id": 5})))
    assert base + "fit" in paths(spec(img({"fit": "stretch"})))
    assert base + "width" in paths(spec(img({"width": "huge"})))
    assert base + "decorative" in paths(spec(img({"decorative": "yes"})))
    assert base + "src" in paths(spec(img({"src": "data:image/png;base64,AA"})))


def test_alt_text_is_required_unless_the_image_is_decorative():
    base = "screens[0].root.children[0].props.alt"
    assert base in paths(spec(node("a", "image", {"image_id": UUID_A})))
    assert base in paths(spec(node("a", "image", {"image_id": UUID_A, "alt": "  "})))
    assert base in paths(spec(node("a", "image", {"decorative": False})))
    assert validate_spec(spec(node("a", "image", {"image_id": UUID_A, "decorative": True}))) == []
    assert validate_spec(spec(node("a", "image", {}))) != []


def test_image_ids_are_not_resolved_by_the_pure_validator():
    assert validate_spec(spec(img({"image_id": "11111111-1111-1111-1111-111111111111"}))) == []


def test_word_page_setup_settings():
    n = normalise(spec(node("a"), settings={"page_size": "Letter", "orientation": "landscape"}))
    assert n["settings"]["page_size"] == "Letter" and n["settings"]["margins"] == "normal"
    for key, good in (("page_size", "A4"), ("orientation", "portrait"), ("margins", "wide")):
        assert validate_spec(spec(node("a"), settings={key: good})) == []
    for key, bad in (("page_size", "A3"), ("orientation", "square"), ("margins", "huge"),
                     ("page_size", 4), ("margins", None)):  # fmt: skip
        assert f"settings.{key}" in paths(spec(node("a"), settings={key: bad}))


def test_schema_lists_the_new_settings_kind_and_image_props():
    from app.services.design_document import components_schema

    schema = components_schema()
    assert "image-ref" in schema["kinds"]
    settings = {s["name"]: s for s in schema["settings"]}
    assert settings["page_size"]["options"] == ["A4", "Letter"]
    assert settings["orientation"]["options"] == ["portrait", "landscape"]
    assert settings["margins"]["options"] == ["narrow", "normal", "wide"]
    assert settings["margins"]["default"] == "normal"
    image = next(c for c in schema["components"] if c["type"] == "image")
    props = {p["name"]: p for p in image["props"]}
    assert props["image_id"]["kind"] == "image-ref" and props["image_id"]["required"] is False
    assert props["alt"]["required"] is False and "decorative" in props["alt"]["help"].lower()
    assert props["fit"]["options"] == ["cover", "contain"] and props["fit"]["default"] == "cover"
    assert props["width"]["kind"] == "enum" and props["decorative"]["kind"] == "bool"
    assert schema["image_id_pattern"]
