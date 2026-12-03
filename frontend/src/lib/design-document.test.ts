import { describe, expect, it } from "vitest";
import { REGISTRY, SPEC } from "@/test/prototype-fixtures";
import {
  addableChildren, checkDuplicate, checkIndent, checkOutdent, cloneWithNewIds, duplicateScreen, findIn, indent, indexRegistry,
  insertChild, makeId, moveWithin, newNode, nodeAtPath, outdent, parseIssue, removeNode, safeFilename, structureKey,
  usedNodeIds, type Spec,
} from "./design-document";

const idx = indexRegistry(REGISTRY);
const root = SPEC.screens[0].root;
const ids = (n: { children?: { id: string }[] }) => (n.children ?? []).map((c) => c.id);

describe("registry-driven placement", () => {
  it("offers only components the parent allows", () => {
    const stackOptions = addableChildren(idx, SPEC, root, 1).map((c) => c.type);
    expect(stackOptions).toContain("heading");
    expect(stackOptions).not.toContain("tab"); // a tab is only valid inside tabs
    const heading = findIn(root, "h1")!;
    expect(addableChildren(idx, SPEC, heading.node, heading.depth)).toEqual([]);
  });
  it("honours max_children and allowed_parents", () => {
    const mod = findIn(root, "mod")!;
    expect(addableChildren(idx, SPEC, mod.node, mod.depth).map((c) => c.type)).toEqual(["text", "button"]);
    const full = { ...mod.node, children: [mod.node.children![0], { id: "x", type: "button" }] };
    expect(addableChildren(idx, SPEC, full, mod.depth)).toEqual([]);
    expect(checkIndent(idx, root, "t1").reason).toMatch(/Heading cannot|cannot go inside Heading/);
  });
  it("honours the nesting limit", () => {
    const deep = (n: number): Spec["screens"][0]["root"] => ({ id: `s${n}`, type: "stack", children: n > 1 ? [deep(n - 1)] : undefined });
    const tree = deep(8);
    const spec: Spec = { ...SPEC, screens: [{ id: "home", name: "H", root: tree }] };
    const innermost = findIn(tree, "s1")!;
    expect(innermost.depth).toBe(8);
    expect(addableChildren(idx, spec, innermost.node, innermost.depth)).toEqual([]);
  });
});

describe("tree operations", () => {
  it("moves within siblings and not past the ends", () => {
    const up = moveWithin(root, "t1", -1)!;
    expect(ids(up).slice(0, 2)).toEqual(["t1", "h1"]);
    expect(moveWithin(root, "h1", -1)).toBeNull();
  });
  it("indents into the previous sibling only when it may hold the node, and outdents back", () => {
    // button b1 -> previous sibling t1 (text) cannot hold it; but the modal can hold a button
    const withBtnAfterModal = insertChild(root, "root", { id: "b2", type: "button", props: { label: "B" } });
    const modIdx = ids(withBtnAfterModal).indexOf("mod");
    const reordered = moveWithin(moveWithin(withBtnAfterModal, "b2", -1)!, "b2", 1)!; // keeps it last
    expect(ids(reordered).at(-1)).toBe("b2");
    expect(modIdx).toBeGreaterThan(0);
    expect(checkIndent(idx, reordered, "b2").ok).toBe(true);
    const inMod = indent(idx, reordered, "b2")!;
    expect(ids(findIn(inMod, "mod")!.node)).toEqual(["mt", "b2"]);
    const back = outdent(idx, inMod, "b2")!;
    expect(ids(back).at(-1)).toBe("b2");
    expect(checkOutdent(idx, root, "h1").ok).toBe(false); // already directly under the top container
    expect(indent(idx, root, "h1")).toBeNull(); // first child has no previous sibling
  });
  it("deletes a node with its subtree but never the root", () => {
    const r = removeNode(root, "mod")!;
    expect(findIn(r, "mt")).toBeNull();
    expect(removeNode(root, "root")).toBeNull();
  });
  it("duplicates with fresh unique ids", () => {
    const spec = SPEC;
    const used = usedNodeIds(spec);
    const copy = cloneWithNewIds(findIn(root, "mod")!.node, used);
    expect(copy.id).toMatch(/^modal-\d+$/);
    expect(copy.children![0].id).toMatch(/^text-\d+$/);
    expect(usedNodeIds(spec).has(copy.id)).toBe(false);
    expect(checkDuplicate(idx, spec, root, "h1").ok).toBe(true);
    expect(checkDuplicate(idx, spec, root, "root").ok).toBe(false);
  });
  it("duplicates a screen with new screen and node ids", () => {
    const r = duplicateScreen(SPEC, "home");
    expect(r.id).toBe("home-copy-1");
    expect(r.spec.screens.map((s) => s.id)).toEqual(["home", "home-copy-1", "other"]);
    const all = r.spec.screens.flatMap((s) => [...usedNodeIds({ ...SPEC, screens: [s] })]);
    expect(new Set(all).size).toBe(all.length);
  });
});

describe("new nodes", () => {
  it("fills required props so a new component is as valid as possible", () => {
    const n = newNode(idx, "input", SPEC);
    expect(n.props).toMatchObject({ label: "Input", name: "field_1" });
    expect(n.id).toMatch(/^input-\d+$/);
    const t = newNode(idx, "table", SPEC);
    expect(t.props).toMatchObject({ caption: "Table", columns: [{ label: "Item 1" }] });
    expect(newNode(idx, "chart", SPEC).props?.data).toMatchObject({ categories: expect.any(Array) });
  });
  it("makeId matches the id pattern and avoids used ids", () => {
    const used = new Set(["side-menu-1"]);
    const id = makeId("side_menu", used);
    expect(id).toBe("side-menu-2");
    expect(idx.idRe.test(id)).toBe(true);
  });
});

describe("validation paths", () => {
  it("parses node paths and the rest", () => {
    expect(parseIssue({ path: "screens[0].root.children[2].props.variant", message: "m" })).toMatchObject({ screenIndex: 0, nodePath: [2], rest: "props.variant" });
    expect(parseIssue({ path: "screens[1].root.children[0].children[3].actions[0].screen", message: "m" })).toMatchObject({ screenIndex: 1, nodePath: [0, 3], rest: "actions[0].screen" });
    expect(parseIssue({ path: "screens[0].root.props.items[1].label", message: "m" })).toMatchObject({ nodePath: [], rest: "props.items[1].label" });
    expect(parseIssue({ path: "screens[2].name", message: "m" })).toMatchObject({ screenIndex: 2, nodePath: null, rest: "name" });
    expect(parseIssue({ path: "$", message: "m" })).toMatchObject({ screenIndex: null, rest: "" });
    expect(parseIssue({ path: "title", message: "m" })).toMatchObject({ screenIndex: null, rest: "title" });
    expect(nodeAtPath(root, [8, 0])?.id).toBe("mt");
  });
  it("structureKey ignores text edits but not tree changes", () => {
    const edited = { ...SPEC, title: "Other" };
    expect(structureKey(edited)).toBe(structureKey(SPEC));
    expect(structureKey({ ...SPEC, screens: [{ ...SPEC.screens[0], root: removeNode(root, "t1")! }, SPEC.screens[1]] })).not.toBe(structureKey(SPEC));
  });
  it("makes a safe download filename", () => {
    expect(safeFilename("My <b>Prototype</b> / ../x")).toBe("my-b-prototype-b-x.html");
    expect(safeFilename("   ")).toBe("prototype.html");
  });
});

describe("required children", () => {
  it("adds the children a component must have", () => {
    const tabs = newNode(idx, "tabs", SPEC);
    expect(tabs.children).toHaveLength(1);
    expect(tabs.children![0]).toMatchObject({ type: "tab", props: { label: "Tab" } });
    expect(new Set([tabs.id, tabs.children![0].id]).size).toBe(2);
  });
});
