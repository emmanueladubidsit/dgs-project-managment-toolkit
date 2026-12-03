import { describe, expect, it } from "vitest";
import {
  buildIndex, computeVisible, describeNode, emptyView, forcedFor, GROUP_EXTERNAL, layoutRows, MAX_VISIBLE, NODE_HEIGHT,
  PAGE_SIZE, revealPath, searchNodes, showMore, toggleExpanded, toggleKind, visibleEdges, matchingIds,
} from "./code-map";
import type { CodeEdge, CodeNode } from "./types";

const folder = (path: string, parent: string | null = null, degree = 0): CodeNode =>
  ({ id: `d:${path}`, kind: "folder", name: path.split("/").pop()!, qname: path, path, parent, degree });
const file = (path: string, parent: string | null, degree = 0): CodeNode =>
  ({ id: `f:${path}`, kind: "file", name: path.split("/").pop()!, qname: path, path, parent, degree, explanation: "A file." });
const sym = (path: string, qname: string, kind: CodeNode["kind"] = "function", parent: string | null = null, degree = 0): CodeNode =>
  ({ id: `s:${path}::${qname}`, kind, name: qname.split(".").pop()!, qname, path, parent: parent ?? `f:${path}`, degree, line_start: 3, line_end: 9, signature: "(a)" });
const ext = (name: string): CodeNode => ({ id: `x:${name}`, kind: "external", name, qname: name, path: null, parent: null, degree: 1 });
const edge = (source: string, target: string, kind: CodeEdge["kind"] = "imports", approximate = false): CodeEdge => ({ source, target, kind, approximate });

const small = () => {
  const nodes = [
    folder("app"), file("app/main.py", "d:app", 3), file("app/db.py", "d:app", 2), file("README.md", null),
    sym("app/main.py", "run"), sym("app/main.py", "Svc", "class", null, 2), sym("app/main.py", "Svc.go", "method", "s:app/main.py::Svc"), ext("sqlalchemy"),
  ];
  const edges = [
    edge("f:app/main.py", "f:app/db.py"), edge("f:app/db.py", "x:sqlalchemy"),
    edge("s:app/main.py::run", "s:app/main.py::Svc", "calls", true),
  ];
  return buildIndex(nodes, edges);
};

describe("buildIndex", () => {
  it("nests folders, files, classes and methods and groups externals", () => {
    const i = small();
    expect(i.children.get("")).toEqual(["d:app", "f:README.md", GROUP_EXTERNAL]);
    expect(i.children.get("d:app")).toEqual(["f:app/main.py", "f:app/db.py"]);
    expect(i.children.get("f:app/main.py")).toContain("s:app/main.py::Svc");
    expect(i.children.get("s:app/main.py::Svc")).toEqual(["s:app/main.py::Svc.go"]);
    expect(i.children.get(GROUP_EXTERNAL)).toEqual(["x:sqlalchemy"]);
  });
  it("puts a node whose parent is missing at the top level and ignores dangling edges", () => {
    const i = buildIndex([file("a.py", "d:gone")], [edge("f:a.py", "f:missing")]);
    expect(i.children.get("")).toEqual(["f:a.py"]);
    expect(i.edges).toHaveLength(0);
  });
});

describe("computeVisible", () => {
  it("starts collapsed: only the top level is shown", () => {
    const r = computeVisible(small(), emptyView());
    expect(r.rows.map((x) => x.id)).toEqual(["d:app", "f:README.md", GROUP_EXTERNAL]);
    expect(r.rows[0]).toMatchObject({ hasChildren: true, expanded: false, depth: 0 });
  });
  it("expands on demand in tree order with depth", () => {
    const i = small();
    let v = toggleExpanded(emptyView(), "d:app", true);
    v = toggleExpanded(v, "f:app/main.py", true);
    const r = computeVisible(i, v);
    expect(r.rows.map((x) => [x.id, x.depth]).slice(0, 4)).toEqual([["d:app", 0], ["f:app/main.py", 1], ["s:app/main.py::Svc", 2], ["s:app/main.py::run", 2]]);
    expect(r.rows.find((x) => x.id === "f:app/db.py")?.depth).toBe(1);
  });
  it("reveals a deep node by expanding its ancestors", () => {
    const i = small();
    const id = "s:app/main.py::Svc.go";
    const r = computeVisible(i, revealPath(i, emptyView(), id), forcedFor(i, id));
    expect(r.rows.some((x) => x.id === id)).toBe(true);
  });
  it("filters by kind but keeps the containers that hold matches", () => {
    const i = small();
    const kinds = new Set(["class" as const]);
    expect([...matchingIds(i, kinds)].sort()).toEqual(["d:app", "f:app/main.py", "s:app/main.py::Svc"].sort());
    const r = computeVisible(i, { ...emptyView(), kinds });
    expect(r.rows.map((x) => x.id)).toEqual(["d:app"]);
  });
  it("never draws more than the cap for a 5,000-node graph, even fully expanded, and offers 'N more'", () => {
    const nodes: CodeNode[] = [];
    for (let f = 0; f < 62; f++) {
      const fp = `pkg${f}`;
      nodes.push(folder(fp));
      for (let m = 0; m < 20; m++) {
        const path = `${fp}/m${m}.py`;
        nodes.push(file(path, `d:${fp}`, m));
        for (let s = 0; s < 3; s++) nodes.push(sym(path, `fn${s}`, "function", null, s));
      }
    }
    expect(nodes.length).toBeGreaterThanOrEqual(5000);
    const i = buildIndex(nodes, []);
    const all = new Set(nodes.map((n) => n.id));
    const r = computeVisible(i, { ...emptyView(), expanded: all, pages: Object.fromEntries(nodes.map((n) => [n.id, 100000])) });
    expect(r.rows.length).toBeLessThanOrEqual(MAX_VISIBLE);
    expect(r.capped).toBe(true);
    const collapsed = computeVisible(i, emptyView());
    expect(collapsed.rows.length).toBeLessThanOrEqual(PAGE_SIZE + 1);
    expect(PAGE_SIZE).toBe(40);
    expect(collapsed.rows.at(-1)).toMatchObject({ rowKind: "more", hidden: 22, moreFor: "" });
    const more = computeVisible(i, showMore(emptyView(), ""));
    expect(more.rows.filter((x) => x.rowKind === "node")).toHaveLength(62);
  });
  it("always includes the selected node and its ancestors even when the budget is spent", () => {
    const nodes: CodeNode[] = [folder("a")];
    for (let m = 0; m < 400; m++) nodes.push(file(`a/f${m}.py`, "d:a", 400 - m));
    const i = buildIndex(nodes, []);
    const target = "f:a/f399.py";
    const view = revealPath(i, emptyView(), target);
    const r = computeVisible(i, view, forcedFor(i, target), 60);
    expect(r.rows.length).toBeLessThanOrEqual(60);
    expect(r.rows.some((x) => x.id === target)).toBe(true);
  });
});

describe("visibleEdges", () => {
  it("lifts edges to the collapsed group that holds the hidden end and marks approximate only when all are", () => {
    const i = small();
    const rows = computeVisible(i, emptyView()).rows;
    const { edges } = visibleEdges(i, rows);
    expect(edges.map((e) => [e.source, e.target, e.lifted])).toEqual([["d:app", GROUP_EXTERNAL, true]]);
    const expanded = computeVisible(i, toggleExpanded(emptyView(), "d:app", true)).rows;
    const e2 = visibleEdges(i, expanded).edges;
    expect(e2.find((e) => e.source === "f:app/main.py" && e.target === "f:app/db.py")).toMatchObject({ kind: "imports", lifted: false });
  });
  it("keeps exact edges ahead of approximate ones when capping", () => {
    const i = small();
    const rows = computeVisible(i, { ...emptyView(), expanded: new Set(["d:app", "f:app/main.py"]) }).rows;
    const r = visibleEdges(i, rows, 1);
    expect(r.edges[0].approximate).toBe(false);
    expect(r.omitted).toBeGreaterThan(0);
  });
});

describe("layoutRows", () => {
  it("places one column per depth and rows in order", () => {
    const rows = computeVisible(small(), toggleExpanded(emptyView(), "d:app", true)).rows;
    const pos = layoutRows(rows);
    expect(pos.get("d:app")).toEqual({ x: 0, y: 0 });
    expect(pos.get("f:app/main.py")!.x).toBeGreaterThan(0);
    expect(pos.get("f:app/main.py")!.y).toBeGreaterThanOrEqual(NODE_HEIGHT);
    expect(new Set([...pos.values()].map((p) => `${p.x},${p.y}`)).size).toBe(rows.length);
  });
});

describe("searchNodes and filters", () => {
  const i = small();
  it("ranks exact over prefix over contains and respects kind filters", () => {
    expect(searchNodes(i, "svc")[0].node.id).toBe("s:app/main.py::Svc");
    expect(searchNodes(i, "main").map((h) => h.node.id)).toContain("f:app/main.py");
    expect(searchNodes(i, "go", new Set(["class" as const]))).toEqual([]);
    expect(searchNodes(i, "  ")).toEqual([]);
    expect(searchNodes(i, "app/db")[0].node.id).toBe("f:app/db.py");
  });
  it("toggles kinds: empty or complete selection means no filter", () => {
    const all = ["folder", "file", "class"] as const;
    const one = toggleKind(null, "file", all);
    expect([...one!]).toEqual(["folder", "class"]);
    expect(toggleKind(one, "file", all)).toBeNull();
    expect(toggleKind(new Set(["class" as const]), "class", all)).toBeNull();
  });
});

describe("describeNode", () => {
  const i = small();
  it("maps a symbol with location, neighbours from edges and AI source labels", () => {
    const d = describeNode(i, "s:app/main.py::Svc", { items: { "s:app/main.py::Svc": { text: "Does <b>things</b>", source: "ai_draft" } } })!;
    expect(d.kindLabel).toBe("Class");
    expect(d.location).toBe("app/main.py, lines 3–9");
    expect(d.usedBy).toEqual([expect.objectContaining({ id: "s:app/main.py::run", edgeKind: "calls", approximate: true })]);
    expect(d.aiSource).toBe("ai_draft");
    expect(d.aiText).toBe("Does <b>things</b>"); // kept verbatim; the component renders text only
  });
  it("labels prompt_only and missing AI, and returns null for unknown ids", () => {
    expect(describeNode(i, "f:app/db.py", { items: { "f:app/db.py": { text: "Copy the prompt", source: "prompt_only" } } })!.aiText).toBeNull();
    expect(describeNode(i, "f:app/db.py", null)!.aiSource).toBe("unavailable");
    expect(describeNode(i, "s:nope", null)).toBeNull();
  });
  it("lists the uses of a file with the external package", () => {
    const d = describeNode(i, "f:app/db.py", null)!;
    expect(d.uses.map((l) => l.id)).toEqual(["x:sqlalchemy"]);
    expect(d.usedBy.map((l) => l.id)).toEqual(["f:app/main.py"]);
  });
  it("gives a folder the connections that cross its boundary, not an empty list", () => {
    const i = buildIndex(
      [folder("app"), file("app/a.py", "d:app"), file("app/b.py", "d:app"), file("tests/t.py", null), ext("sqlalchemy")],
      [edge("f:app/a.py", "f:app/b.py"), edge("f:app/b.py", "x:sqlalchemy"), edge("f:tests/t.py", "f:app/a.py", "tests_for")],
    );
    const d = describeNode(i, "d:app", null)!;
    expect(d.uses.map((l) => l.id)).toEqual(["x:sqlalchemy"]);
    expect(d.usedBy.map((l) => l.id)).toEqual(["f:tests/t.py"]);
  });
});
