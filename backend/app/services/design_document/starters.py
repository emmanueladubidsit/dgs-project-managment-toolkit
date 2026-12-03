"""Starter layouts (ADR 0017): five valid page specs, each a working arrangement that uses many
components and actions, so an owner can begin without any AI. Tests validate every one."""

import copy


def _n(id_, type_, props=None, children=None, actions=None) -> dict:
    node: dict = {"id": id_, "type": type_, "props": props or {}}
    if children is not None:
        node["children"] = children
    if actions:
        node["actions"] = actions
    return node


def _nav(*pairs) -> list[dict]:
    return [{"label": label, "screen": screen} for label, screen in pairs]


def _go(screen: str) -> list[dict]:
    return [{"on": "click", "type": "navigate", "screen": screen}]


def _spec(title, screens, **settings) -> dict:
    return {"version": 1, "title": title, "settings": settings, "screens": screens}


def _landing() -> dict:
    nav = _n("home-nav", "navbar", {"brand": "Northwind", "items": _nav(("Home", "home"), ("Pricing", "pricing"))},
             [_n("home-signup", "button", {"label": "Sign up", "size": "sm"},
                 actions=[{"on": "click", "type": "open_modal", "target": "signup-modal"}])])  # fmt: skip
    hero = _n("hero", "section", {"align": "center", "padding": "xl", "gap": "md", "background": "surface"}, [
        _n("hero-badge", "badge", {"text": "New: reports in one click", "tone": "primary"}),
        _n("hero-title", "heading", {"text": "Plan work you can actually finish", "level": 1, "align": "center"}),
        _n("hero-text", "text", {"text": "Northwind keeps projects, tasks and notes in **one place**. "
           "See the [pricing](#screen:pricing) or start now.", "style": "lead", "align": "center"}),
        _n("hero-actions", "row", {"justify": "center", "gap": "sm"}, [
            _n("hero-start", "button", {"label": "Get started", "size": "lg"},
               actions=[{"on": "click", "type": "open_modal", "target": "signup-modal"}]),
            _n("hero-more", "button", {"label": "See pricing", "variant": "secondary", "size": "lg"},
               actions=_go("pricing")),
        ]),
        _n("hero-image", "image", {"alt": "Screenshot of the Northwind board view", "caption": "Board view", "aspect": "16-9", "width": "wide"}),
    ])  # fmt: skip
    features = _n("features", "section", {"title": "Why teams choose it", "gap": "lg", "padding": "lg"}, [
        _n("feature-grid", "grid", {"columns": 3, "gap": "md"}, [
            _n(f"feature-{i}", "card", {"title": title, "gap": "sm", "shadow": "sm", "radius": "md"}, [
                _n(f"feature-{i}-text", "text", {"text": text, "style": "small"}),
            ])
            for i, (title, text) in enumerate([
                ("Clear priorities", "Every task has a status and a progress figure that you set."),
                ("Local first", "Your data stays on your computer unless you choose otherwise."),
                ("Honest reports", "Reports state what was done and what was not."),
            ], 1)
        ]),
        _n("feature-list", "list", {"items": ["Projects and milestones", "Task board and timeline", "Weekly review"], "ordered": False}),
        _n("feature-alert", "alert", {"title": "Free while in preview", "text": "No card is needed to try Northwind.", "tone": "info"}),
    ])  # fmt: skip
    faq = _n("faq", "section", {"title": "Questions", "gap": "sm", "padding": "lg"}, [
        _n("faq-divider", "divider", {"margin": "md"}),
        _n("faq-spacer", "spacer", {"size": "sm"}),
        _n("faq-accordion", "accordion", {"single": True}, [
            _n("faq-1", "collapsible", {"title": "Does it need an account?", "open": True}, [
                _n("faq-1-text", "text", {"text": "No. It runs on your computer."})]),
            _n("faq-2", "collapsible", {"title": "Can I export my work?"}, [
                _n("faq-2-text", "text", {"text": "Yes, to Word, PowerPoint or PDF."})]),
        ]),
        _n("faq-toggle", "button", {"label": "Show or hide the export answer", "variant": "ghost", "size": "sm"},
           actions=[{"on": "click", "type": "toggle", "target": "faq-2"}]),
        _n("faq-toast", "toast_trigger", {"label": "Ask a question", "text": "Thanks, we will reply by email.", "kind": "success"}),
    ])  # fmt: skip
    footer = _n(
        "home-footer",
        "footer",
        {"text": "Northwind prototype", "items": _nav(("Home", "home"), ("Pricing", "pricing"))},
    )
    modal = _n("signup-modal", "modal", {"title": "Create your workspace", "size": "sm"}, [
        _n("signup-form", "form", {"gap": "md"}, [
            _n("signup-email", "input", {"label": "Email", "name": "signup_email", "input_type": "email", "required": True,
                                         "hint": "We only use it to sign you in.", "pattern": "email"}),
            _n("signup-terms", "input", {"label": "I agree to the terms", "name": "signup_terms", "input_type": "checkbox", "required": True}),
            _n("signup-row", "row", {"justify": "end", "gap": "sm"}, [
                _n("signup-cancel", "button", {"label": "Cancel", "variant": "ghost"}, actions=[{"on": "click", "type": "close_modal"}]),
                _n("signup-submit", "button", {"label": "Create workspace", "submit": True}),
            ]),
        ], actions=[
            {"on": "submit", "type": "submit_form", "outcome": "success", "message": "Workspace created."},
            {"on": "submit", "type": "close_modal"},
            {"on": "submit", "type": "show_toast", "text": "Welcome to Northwind.", "kind": "success"},
        ]),
    ])  # fmt: skip
    home = {
        "id": "home",
        "name": "Home",
        "root": _n(
            "home-root", "stack", {"gap": "none"}, [nav, hero, features, faq, footer, modal]
        ),
    }
    pricing = {"id": "pricing", "name": "Pricing", "root": _n("pricing-root", "stack", {"gap": "lg", "padding": "lg"}, [
        _n("pricing-nav", "navbar", {"brand": "Northwind", "items": _nav(("Home", "home"), ("Pricing", "pricing"))}),
        _n("pricing-crumbs", "breadcrumb", {"items": [{"label": "Home", "screen": "home"}, {"label": "Pricing", "current": True}]}),
        _n("pricing-title", "heading", {"text": "Simple pricing", "level": 1}),
        _n("pricing-cols", "columns", {"ratios": "1-1-1", "gap": "md"}, [
            _n(f"plan-{pid}", "card", {"title": name, "gap": "sm", "shadow": "md", "radius": "lg"}, [
                _n(f"plan-{pid}-price", "heading", {"text": price, "level": 3}),
                _n(f"plan-{pid}-badge", "badge", {"text": note, "tone": "success"}),
                _n(f"plan-{pid}-go", "button", {"label": "Choose", "variant": "secondary", "full_width": True}, actions=_go("home")),
            ]) for pid, name, price, note in [("free", "Free", "0 per month", "Included"), ("team", "Team", "12 per month", "Popular"), ("org", "Organisation", "Ask us", "Custom")]
        ]),
        _n("pricing-back", "button", {"label": "Back", "variant": "ghost"}, actions=[{"on": "click", "type": "back"}]),
    ])}  # fmt: skip
    return _spec("Landing page", [home, pricing], viewport="desktop")


def _dashboard() -> dict:
    menu_items = _nav(("Overview", "overview"), ("Orders", "orders"))
    cards = [
        _n(f"stat-{i}", "card", {"gap": "xs", "shadow": "sm", "radius": "md"}, [
            _n(f"stat-{i}-label", "text", {"text": label, "style": "caption"}),
            _n(f"stat-{i}-value", "heading", {"text": value, "level": 3}),
            _n(f"stat-{i}-badge", "badge", {"text": change, "tone": tone}),
        ]) for i, (label, value, change, tone) in enumerate([
            ("Revenue", "48,200", "+8%", "success"), ("Orders", "1,204", "+3%", "success"),
            ("Refunds", "37", "-2%", "danger"), ("Visitors", "9,810", "+12%", "info")], 1)
    ]  # fmt: skip
    charts = _n("overview-charts", "columns", {"ratios": "2-1", "gap": "md"}, [
        _n("chart-sales", "chart", {"title": "Sales by month", "description": "Monthly sales for the first half of the year.",
                                     "chart_type": "bar", "x_label": "Month", "y_label": "Sales",
                                     "data": {"categories": ["Jan", "Feb", "Mar", "Apr", "May", "Jun"],
                                              "series": [{"name": "2025", "values": [12, 19, 14, 22, 27, 31]},
                                                         {"name": "2026", "values": [15, 21, 18, 26, 30, 38]}]}}),
        _n("chart-share", "chart", {"title": "Orders by channel", "chart_type": "donut",
                                     "data": {"categories": ["Web", "Shop", "Phone"], "series": [{"name": "Orders", "values": [62, 28, 10]}]}}),
    ])  # fmt: skip
    trend = _n("chart-trend", "chart", {"title": "Visitors per week", "chart_type": "line", "height": "sm", "x_label": "Week",
                                         "data": {"categories": ["W1", "W2", "W3", "W4", "W5"], "series": [{"name": "Visitors", "values": [1800, 2100, 1950, 2400, 2600]}]}})  # fmt: skip
    orders_table = _n("orders-table", "table", {
        "caption": "Recent orders", "sortable": True, "filterable": True, "paginated": True, "page_size": 4, "striped": "yes",
        "columns": [{"label": "Order"}, {"label": "Customer"}, {"label": "Total", "align": "end", "numeric": True}, {"label": "Status"}],
        "rows": [["#1001", "Ada Lovelace", "120", "Paid"], ["#1002", "Grace Hopper", "75", "Paid"], ["#1003", "Alan Turing", "310", "Pending"],
                 ["#1004", "Edsger Dijkstra", "42", "Refunded"], ["#1005", "Barbara Liskov", "198", "Paid"], ["#1006", "Donald Knuth", "64", "Pending"]],
        "empty_text": "No orders yet."})  # fmt: skip
    side = _n("dash-menu", "side_menu", {"title": "Shop admin", "items": [*menu_items]})

    def screen(sid, name, body):
        return {"id": sid, "name": name, "root": _n(f"{sid}-root", "stack", {"gap": "none"}, [
            _n(f"{sid}-nav", "navbar", {"brand": "Shopboard", "items": []}, [_n(f"{sid}-user", "avatar", {"name": "Ada Lovelace", "size": "sm"})]),
            _n(f"{sid}-shell", "row", {"wrap": False, "gap": "md", "padding": "md", "align": "start"}, [
                copy.deepcopy(side) if sid == "overview" else _n("dash-menu-2", "side_menu", {"title": "Shop admin", "items": menu_items}),
                _n(f"{sid}-main", "stack", {"gap": "md", "width": "full"}, body)]),
        ])}  # fmt: skip

    overview = screen("overview", "Overview", [
        _n("overview-crumbs", "breadcrumb", {"items": [{"label": "Shop", "screen": "overview"}, {"label": "Overview"}]}),
        _n("overview-title", "heading", {"text": "Overview", "level": 1}),
        _n("overview-cards", "grid", {"columns": 4, "gap": "md"}, cards),
        _n("overview-menu", "button", {"label": "Menu", "variant": "ghost", "size": "sm"},
           actions=[{"on": "click", "type": "toggle_menu", "target": "dash-menu"}]),
        _n("overview-load", "button", {"label": "Refresh figures", "variant": "secondary", "size": "sm"},
           actions=[{"on": "click", "type": "simulate_loading", "ms": 1500, "target": "overview-charts"},
                    {"on": "click", "type": "show_toast", "text": "Figures refreshed.", "kind": "success"}]),
        charts, trend,
        _n("overview-alert", "alert", {"title": "Heads up", "text": "Refunds are **up** this week. See [orders](#screen:orders).", "tone": "warning"}),
    ])  # fmt: skip
    orders = screen("orders", "Orders", [
        _n("orders-title", "heading", {"text": "Orders", "level": 1}),
        _n("orders-bar", "row", {"gap": "sm"}, [
            _n("orders-add", "button", {"label": "Add sample order", "size": "sm"},
               actions=[{"on": "click", "type": "add_row", "target": "orders-table", "cells": ["#1007", "New customer", "99", "Pending"]}]),
            _n("orders-remove", "button", {"label": "Remove last", "size": "sm", "variant": "danger"},
               actions=[{"on": "click", "type": "remove_row", "target": "orders-table"}]),
        ]),
        orders_table,
        _n("orders-pages", "pagination", {"pages": 3, "current": 1}),
    ])  # fmt: skip
    return _spec("Dashboard", [overview, orders])


def _form() -> dict:
    def field(id_, label, name, **props):
        return _n(id_, "input", {"label": label, "name": name, **props})

    form = _n("signup-form", "form", {"gap": "md", "disable_until_valid": True}, [
        field("f-name", "Full name", "full_name", required=True, min_length=2, max_length=60, pattern="letters", hint="Letters, spaces and hyphens."),
        field("f-email", "Email address", "email", input_type="email", required=True, pattern="email"),
        field("f-phone", "Phone", "phone", pattern="phone", placeholder="+44 20 7946 0000", hint="Optional."),
        field("f-pass", "Password", "password", input_type="password", required=True, min_length=8, hint="At least 8 characters."),
        field("f-pass2", "Confirm password", "password2", input_type="password", required=True, match="f-pass"),
        field("f-age", "Age", "age", input_type="number", min=16, max=120),
        field("f-plan", "Plan", "plan", input_type="select", required=True, options=["Free", "Team", "Organisation"]),
        field("f-contact", "Preferred contact", "contact", input_type="radio", options=["Email", "Phone"]),
        field("f-about", "About you", "about", input_type="textarea", max_length=300, rows=3),
        field("f-news", "Send me product news", "news", input_type="switch"),
        field("f-terms", "I accept the terms", "terms", input_type="checkbox", required=True),
        _n("f-news-note", "alert", {"text": "Thanks for subscribing to the newsletter.", "tone": "success", "show_if": "news"}),
        _n("f-actions", "row", {"gap": "sm"}, [
            _n("f-submit", "button", {"label": "Create account", "submit": True}),
            _n("f-cancel", "button", {"label": "Cancel", "variant": "ghost"}, actions=_go("form")),
        ]),
    ], actions=[
        {"on": "submit", "type": "submit_form", "outcome": "success", "message": "Account created."},
        {"on": "submit", "type": "navigate", "screen": "done"},
    ])  # fmt: skip
    first = {"id": "form", "name": "Sign up", "root": _n("form-root", "stack", {"gap": "md", "padding": "lg", "width": "medium"}, [
        _n("form-title", "heading", {"text": "Create an account", "level": 1}),
        _n("form-text", "text", {"text": "Fields marked required must be filled in. The button stays off until the form is valid."}),
        form])}  # fmt: skip
    done = {"id": "done", "name": "Done", "root": _n("done-root", "stack", {"gap": "md", "padding": "lg", "width": "medium"}, [
        _n("done-alert", "alert", {"title": "All done", "text": "Your account was created.", "tone": "success"}),
        _n("done-back", "button", {"label": "Back to the form", "variant": "secondary"}, actions=_go("form"))])}  # fmt: skip
    return _spec("Sign-up form", [first, done])


def _settings() -> dict:
    def switch(id_, label, name, checked=False):
        return _n(
            id_, "input", {"label": label, "name": name, "input_type": "switch", "checked": checked}
        )

    tabs = _n("settings-tabs", "tabs", {}, [
        _n("tab-general", "tab", {"label": "General"}, [
            _n("general-stack", "stack", {"gap": "md", "padding": "md"}, [
                _n("g-name", "input", {"label": "Display name", "name": "display_name", "value": "Ada", "required": True, "max_length": 40}),
                _n("g-lang", "input", {"label": "Language", "name": "language", "input_type": "select", "options": ["English (UK)", "English (US)", "Welsh"]}),
                _n("g-save", "toast_trigger", {"label": "Save changes", "text": "Settings saved.", "kind": "success", "variant": "primary"}),
            ])]),
        _n("tab-notify", "tab", {"label": "Notifications"}, [
            _n("notify-stack", "stack", {"gap": "md", "padding": "md"}, [
                switch("n-email", "Email alerts", "email_alerts", True),
                _n("n-email-options", "card", {"title": "Email options", "show_if": "email_alerts", "gap": "sm"}, [
                    switch("n-digest", "Daily digest", "digest"),
                    _n("n-digest-note", "text", {"text": "A digest is sent at 08:00.", "style": "small", "show_if": "digest"})]),
                switch("n-push", "Push notifications", "push"),
                _n("n-push-flip", "button", {"label": "Flip push", "variant": "ghost", "size": "sm"},
                   actions=[{"on": "click", "type": "toggle_state", "key": "push"}]),
                _n("n-lang-reset", "button", {"label": "Reset language", "variant": "ghost", "size": "sm"},
                   actions=[{"on": "click", "type": "set_value", "key": "language", "value": "English (UK)"}]),
                _n("n-push-note", "text", {"text": "Push is **off**.", "style": "small", "show_if": "!push"}),
            ])]),
        _n("tab-security", "tab", {"label": "Security"}, [
            _n("security-stack", "stack", {"gap": "md", "padding": "md"}, [
                _n("s-twofa", "input", {"label": "Two-step sign-in", "name": "twofa", "input_type": "switch"}),
                _n("s-danger", "collapsible", {"title": "Danger zone"}, [
                    _n("s-danger-text", "text", {"text": "Deleting your workspace cannot be undone."}),
                    _n("s-delete", "button", {"label": "Delete workspace", "variant": "danger"},
                       actions=[{"on": "click", "type": "open_modal", "target": "confirm-modal"}])]),
            ])]),
    ])  # fmt: skip
    confirm = _n("confirm-modal", "modal", {"title": "Delete workspace?", "size": "sm"}, [
        _n("confirm-text", "text", {"text": "This is a prototype; nothing will be deleted."}),
        _n("confirm-row", "row", {"justify": "end", "gap": "sm"}, [
            _n("confirm-no", "button", {"label": "Keep it", "variant": "secondary"}, actions=[{"on": "click", "type": "close_modal"}]),
            _n("confirm-yes", "button", {"label": "Delete", "variant": "danger"},
               actions=[{"on": "click", "type": "close_modal"}, {"on": "click", "type": "show_toast", "text": "Deleted (demonstration only).", "kind": "warning"},
                        {"on": "click", "type": "switch_tab", "target": "settings-tabs", "tab": "tab-general"}]),
        ])])  # fmt: skip
    root = _n("settings-root", "stack", {"gap": "md", "padding": "lg", "width": "medium"}, [
        _n("settings-title", "heading", {"text": "Settings", "level": 1}),
        _n("settings-go", "button", {"label": "Open notifications", "variant": "ghost", "size": "sm"},
           actions=[{"on": "click", "type": "switch_tab", "target": "settings-tabs", "tab": "tab-notify"}]),
        tabs, confirm])  # fmt: skip
    return _spec("Settings", [{"id": "settings", "name": "Settings", "root": root}])


def _list_detail() -> dict:
    rows = [["Ada Lovelace", "Engineer", "Active"], ["Grace Hopper", "Admiral", "Active"], ["Alan Turing", "Researcher", "Away"],
            ["Barbara Liskov", "Professor", "Active"], ["Edsger Dijkstra", "Scientist", "Away"], ["Donald Knuth", "Author", "Active"]]  # fmt: skip
    people = _n("people-table", "table", {
        "caption": "People", "sortable": True, "filterable": True, "paginated": True, "page_size": 4,
        "columns": [{"label": "Name"}, {"label": "Role"}, {"label": "Status"}], "rows": rows, "empty_text": "No people match."})  # fmt: skip
    detail_modal = _n("person-modal", "modal", {"title": "Ada Lovelace", "size": "md"}, [
        _n("person-row", "row", {"align": "center", "gap": "md"}, [
            _n("person-avatar", "avatar", {"name": "Ada Lovelace", "size": "lg"}),
            _n("person-info", "stack", {"gap": "xs"}, [
                _n("person-role", "text", {"text": "Engineer"}), _n("person-status", "badge", {"text": "Active", "tone": "success"})])]),
        _n("person-close", "button", {"label": "Close", "variant": "secondary"}, actions=[{"on": "click", "type": "close_modal"}])])  # fmt: skip
    list_screen = {"id": "list", "name": "People", "root": _n("list-root", "stack", {"gap": "md", "padding": "lg"}, [
        _n("list-crumbs", "breadcrumb", {"items": [{"label": "Team", "screen": "list"}, {"label": "People"}]}),
        _n("list-title", "heading", {"text": "People", "level": 1}),
        _n("list-bar", "row", {"gap": "sm"}, [
            _n("list-open", "button", {"label": "Quick view", "variant": "secondary", "size": "sm"}, actions=[{"on": "click", "type": "open_modal", "target": "person-modal"}]),
            _n("list-detail", "button", {"label": "Open full profile", "size": "sm"}, actions=_go("detail")),
            _n("list-remove", "button", {"label": "Remove last", "variant": "danger", "size": "sm"}, actions=[{"on": "click", "type": "remove_row", "target": "people-table"}])]),
        people, detail_modal])}  # fmt: skip
    detail = {"id": "detail", "name": "Profile", "root": _n("detail-root", "stack", {"gap": "md", "padding": "lg", "width": "medium"}, [
        _n("detail-crumbs", "breadcrumb", {"items": [{"label": "People", "screen": "list"}, {"label": "Ada Lovelace"}]}),
        _n("detail-title", "heading", {"text": "Ada Lovelace", "level": 1}),
        _n("detail-card", "card", {"title": "Summary", "gap": "sm", "shadow": "sm"}, [
            _n("detail-text", "text", {"text": "Wrote the first published program for a general-purpose machine."}),
            _n("detail-list", "list", {"items": ["Analytical Engine notes", "Mathematics"], "ordered": True})]),
        _n("detail-back", "button", {"label": "Back to people", "variant": "secondary"}, actions=[{"on": "click", "type": "back"}])])}  # fmt: skip
    return _spec("List and detail", [list_screen, detail])


_BUILDERS = {
    "landing": (
        "Landing page",
        "A hero, feature cards, FAQ accordion, pricing screen and a sign-up dialog.",
        _landing,
    ),
    "dashboard": (
        "Dashboard",
        "Side menu, summary cards, bar, donut and line charts and a sortable table.",
        _dashboard,
    ),
    "form": (
        "Sign-up form",
        "A validated form (required, length, format, match) that ends on a done screen.",
        _form,
    ),
    "settings": (
        "Settings",
        "Tabs with switches, conditional sections and a confirmation dialog.",
        _settings,
    ),
    "list-detail": (
        "List and detail",
        "A filterable table, a quick-view dialog and a detail screen.",
        _list_detail,
    ),
}


def starter_ids() -> list[str]:
    return list(_BUILDERS)


def get_starter(starter_id: str) -> dict | None:
    entry = _BUILDERS.get(starter_id)
    if entry is None:
        return None
    name, description, build = entry
    return {"id": starter_id, "name": name, "description": description, "spec": build()}


def _types(spec: dict) -> list[str]:
    seen: set[str] = set()
    stack = [s["root"] for s in spec["screens"]]
    while stack:
        node = stack.pop()
        seen.add(node["type"])
        stack.extend(node.get("children", []))
    return sorted(seen)


def list_starters() -> list[dict]:
    out = []
    for sid in _BUILDERS:
        s = get_starter(sid)
        assert s is not None
        out.append({"id": sid, "name": s["name"], "description": s["description"],
                    "screens": len(s["spec"]["screens"]), "components": _types(s["spec"])})  # fmt: skip
    return out
