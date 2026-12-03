"""Deterministic quests generated from the graph. A quest the graph cannot support is omitted
rather than invented; every step references an existing node id."""

from collections import defaultdict, deque

from app.services.repo_analyzer import facts as facts_mod

MAX_PATH_STEPS = 8


def _index(nodes: list[dict], edges: list[dict]):
    by_id = {n["id"]: n for n in nodes}
    out: dict[str, list[dict]] = defaultdict(list)
    for e in edges:
        out[e["source"]].append(e)
    return by_id, out


def _step(node: dict, text: str) -> dict:
    return {"node_id": node["id"], "instruction": text}


def _label(node: dict) -> str:
    return node["qname"] if node["kind"] != "file" else node["path"]


def _entry_point(nodes: list[dict], by_id: dict, out: dict) -> dict | None:
    files = [n for n in nodes if n["kind"] == "file" and not n.get("is_test")]
    named = [f for f in files if f["name"].lower() in facts_mod.ENTRY_NAMES]
    if named:
        return min(named, key=lambda n: (n["path"].count("/"), n["path"]))
    return None


def _file_graph(nodes: list[dict], edges: list[dict]) -> dict[str, list[str]]:
    """Directed file-level graph (imports and calls collapsed onto the files that hold them)."""
    path_of = {
        n["id"]: f"f:{n['path']}"
        for n in nodes
        if n["kind"] in {"file", "class", "function", "method"}
    }
    adj: dict[str, set[str]] = defaultdict(set)
    for e in edges:
        if e["kind"] not in {"imports", "calls"}:
            continue
        s, t = path_of.get(e["source"]), path_of.get(e["target"]) or e["target"]
        if s and t and s != t and (t.startswith("f:") or t.startswith("x:")):
            adj[s].add(t)
    return {k: sorted(v) for k, v in adj.items()}


def _entry_quest(nodes, by_id, out) -> dict | None:
    entry = _entry_point(nodes, by_id, out)
    if entry is None:
        return None
    steps = [_step(entry, f"Open {entry['path']}. It is where this project starts.")]
    pulled = [
        by_id[e["target"]]
        for e in sorted(out.get(entry["id"], []), key=lambda e: e["target"])
        if e["kind"] == "imports" and e["target"] in by_id and by_id[e["target"]]["kind"] == "file"
    ]
    for node in sorted(pulled, key=lambda n: -n["degree"])[:3]:
        steps.append(
            _step(node, f"The entry point imports {node['path']}. Open it to see what it adds.")
        )
    return {
        "id": "entry-point",
        "title": "Find the entry point",
        "summary": "Start where the code starts, then see the first modules it pulls in.",
        "steps": steps,
    }


def _data_files(nodes: list[dict], edges: list[dict]) -> dict[str, str]:
    """file node id -> name of the database/ORM package it imports."""
    ext = {n["id"]: n["name"] for n in nodes if n["kind"] == "external" and n.get("data_layer")}
    return {
        e["source"]: ext[e["target"]]
        for e in edges
        if e["kind"] == "imports" and e["target"] in ext
    }


def _request_quest(nodes, edges, by_id) -> dict | None:
    adj = _file_graph(nodes, edges)
    data_files = _data_files(nodes, edges)
    if not data_files:
        return None
    routes = sorted((n for n in nodes if n.get("route")), key=lambda n: (-n["degree"], n["id"]))
    entry = next(
        (
            n
            for n in nodes
            if n["kind"] == "file"
            and n["name"].lower() in facts_mod.ENTRY_NAMES
            and not n.get("is_test")
        ),
        None,
    )
    starts = [(r, f"f:{r['path']}") for r in routes[:5]]
    if entry:
        starts.append((entry, entry["id"]))
    for start_node, start in starts:
        prev: dict[str, str | None] = {start: None}
        queue = deque([start])
        goal = None
        while queue and goal is None:
            cur = queue.popleft()
            for nxt in adj.get(cur, []):
                if nxt in prev or not nxt.startswith("f:"):
                    continue
                prev[nxt] = cur
                if nxt in data_files:  # a different file that imports a database/ORM package
                    goal = nxt
                    break
                queue.append(nxt)
        if goal is None:
            continue
        chain: list[str] = []
        cur: str | None = goal
        while cur is not None:
            chain.append(cur)
            cur = prev[cur]
        chain.reverse()
        if len(chain) > MAX_PATH_STEPS:
            continue
        route_text = f" ({start_node['route']})" if start_node.get("route") else ""
        steps = [_step(start_node, f"A request arrives at {_label(start_node)}{route_text}.")]
        for nid in chain[1:-1]:
            steps.append(_step(by_id[nid], f"It then reaches {by_id[nid]['path']}."))
        last = by_id[goal]
        steps.append(
            _step(last, f"Finally {last['path']} uses {data_files[goal]} to reach the data.")
        )
        return {
            "id": "request-to-data",
            "title": "Follow a request to the data layer",
            "summary": "Trace one path from the web surface down to a database or storage package.",
            "steps": steps,
        }
    return None


def _core_quest(nodes) -> dict | None:
    core = sorted(
        (n for n in nodes if n["kind"] == "class" and n["degree"] > 0),
        key=lambda n: (-n["degree"], n["id"]),
    )[:5]
    if not core:
        return None
    steps = [
        _step(n, f"{n['qname']} is connected to {n['degree']} other parts. Open it to see how.")
        for n in core
    ]
    return {
        "id": "core-classes",
        "title": "Meet the core classes",
        "summary": "The classes with the most connections are the heart of the design.",
        "steps": steps,
    }


def _tested_quest(nodes, edges, by_id) -> dict | None:
    links = sorted(
        (e for e in edges if e["kind"] == "tests_for"),
        key=lambda e: (-by_id[e["target"]]["degree"], e["source"]),
    )[:3]
    if not links:
        return None
    steps = []
    for e in links:
        steps.append(
            _step(by_id[e["target"]], f"Open {by_id[e['target']]['path']}, a module under test.")
        )
        steps.append(
            _step(by_id[e["source"]], f"Then open {by_id[e['source']]['path']}, which tests it.")
        )
    return {
        "id": "how-tested",
        "title": "See how it is tested",
        "summary": "Pairs of source and test files, matched by naming convention.",
        "steps": steps,
    }


def generate_quests(nodes: list[dict], edges: list[dict]) -> list[dict]:
    by_id, out = _index(nodes, edges)
    quests = [
        _entry_quest(nodes, by_id, out),
        _request_quest(nodes, edges, by_id),
        _core_quest(nodes),
        _tested_quest(nodes, edges, by_id),
    ]
    return [q for q in quests if q and q["steps"]]
