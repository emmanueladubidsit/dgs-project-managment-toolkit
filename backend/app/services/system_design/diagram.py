# ruff: noqa: E501  (prose strings are one per line)
"""The inferred architecture as a graph (ADR 0023). Nodes are the building blocks the model found; edges are
**inferred** from them (an application talks to the data stores it was found to use). Nothing here is a
measured call path. `tier` is a left-to-right column: 0 clients, 1 balancer, 2 application, 3 backing services."""

from app.services.system_design.detect import DATA_CONCEPTS, Model

KIND_OF = {
    "relational": "data store", "document": "data store", "key_value": "cache or key-value store", "graph": "data store",
    "search": "data store", "cache": "cache or key-value store", "queue": "queue", "object_store": "object store",
    "balancer": "balancer",
}  # fmt: skip


def build(model: Model) -> dict:
    nodes: list[dict] = []
    edges: list[dict] = []

    def node(node_id: str, label: str, kind: str, tier: int, basis: str) -> None:
        if not any(n["id"] == node_id for n in nodes):
            nodes.append(
                {"id": node_id, "label": label, "kind": kind, "tier": tier, "basis": basis}
            )

    def edge(source: str, target: str, kind: str, label: str) -> None:
        edges.append(
            {"source": source, "target": target, "kind": kind, "label": label, "basis": "inferred"}
        )

    service = model.has("route", "web")
    if not service and not any(e["concept"] in KIND_OF for e in model.elements):
        return {
            "nodes": [],
            "edges": [],
            "note": "No service or backing service was recognised, so there is nothing to draw.",
        }
    app_label = (
        "Application (" + ", ".join(model.names("web")) + ")"
        if model.names("web")
        else "Application"
    )
    node("app", app_label, "application", 2, "inferred" if not model.names("web") else "stated")
    if service:
        node("clients", "Clients", "clients", 0, "inferred")
    balancers = [e for e in model.elements if e["concept"] == "balancer"]
    for b in balancers:
        node(f"balancer:{b['name']}", b["name"], "balancer", 1, "stated")
    seen: set[str] = set()
    for e in model.elements:
        if e["concept"] not in KIND_OF or e["concept"] == "balancer":
            continue
        key = f"{e['concept']}:{e['name']}"
        if e["concept"] in DATA_CONCEPTS | {"cache", "queue", "object_store"} and key not in seen:
            seen.add(key)
            node(key, e["name"], KIND_OF[e["concept"]], 3, "stated")
            if e["concept"] == "queue":
                edge("app", key, "async", "publishes work")
            else:
                edge("app", key, "sync", "reads and writes")
    if model.has("http_call"):
        node("external", "Other services (outbound HTTP)", "external", 3, "stated")
        edge("app", "external", "sync", "calls")
    if service:
        entry = f"balancer:{balancers[0]['name']}" if balancers else "app"
        if balancers:
            edge("clients", entry, "sync", "requests")
            edge(entry, "app", "sync", "forwards")
        else:
            edge("clients", "app", "sync", "requests")
        if model.has("websocket", "websocket_use"):
            edge("clients", "app", "stream", "live updates")
    return {
        "nodes": nodes,
        "edges": edges,
        "note": "Drawn from what was found; connections are inferred, not traced.",
    }
