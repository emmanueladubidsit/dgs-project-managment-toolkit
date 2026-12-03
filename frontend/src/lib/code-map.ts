// Pure helpers for the code map explorer (ADR 0014): graph index, which nodes are visible (folder
// groups collapsed by default, a hard cap on rendered nodes), layered layout, search, filters and the
// node detail mapping. No React and no browser APIs, so everything here is unit-tested directly.
// Every string comes from an untrusted repository; helpers only move text around, never interpret it.
import type { CodeEdge, CodeEdgeKind, CodeNode, CodeNodeKind, CodeAi } from "./types";

export const MAX_VISIBLE = 300; // hard cap on nodes (including "N more" placeholders) drawn at once
export const PAGE_SIZE = 40; // children shown per parent before "N more"
export const MAX_EDGES_SHOWN = 500;
export const NEIGHBOUR_LIMIT = 30;
export const GROUP_EXTERNAL = "g:external";
const ROOT = "";

export const KIND_ORDER: CodeNodeKind[] = ["folder", "file", "class", "function", "method", "external"];
export const KIND_LABEL: Record<CodeNodeKind | "group" | "more", string> = {
  folder: "Folder", file: "File", class: "Class", function: "Function", method: "Method", external: "External package",
  group: "Group", more: "More",
};
export const EDGE_ORDER: CodeEdgeKind[] = ["imports", "inherits", "calls", "tests_for"];
export const EDGE_LABEL: Record<CodeEdgeKind, string> = {
  imports: "imports", inherits: "inherits from", calls: "calls", tests_for: "tests",
};
export const EDGE_EXPLANATION: Record<CodeEdgeKind, string> = {
  imports: "A file imports another file or a package.",
  inherits: "A class extends another class.",
  calls: "A function or file calls another by name.",
  tests_for: "A test file is linked to the source file it appears to test (by naming convention).",
};

export const isVirtualId = (id: string) => id.startsWith("g:") || id.startsWith("more:");
export const moreId = (parentId: string) => `more:${parentId}`;

// ------------------------------------------------------------------ index
export interface GraphIndex {
  nodes: CodeNode[];
  byId: Map<string, CodeNode>;
  /** Children by parent id; the empty string holds the top level. */
  children: Map<string, string[]>;
  parentOf: Map<string, string>;
  out: Map<string, CodeEdge[]>;
  into: Map<string, CodeEdge[]>;
  edges: CodeEdge[];
  externalCount: number;
}

const kindRank = (k: CodeNodeKind) => KIND_ORDER.indexOf(k);

export function buildIndex(nodes: CodeNode[], edges: CodeEdge[]): GraphIndex {
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const children = new Map<string, string[]>();
  const parentOf = new Map<string, string>();
  const add = (parent: string, id: string) => {
    parentOf.set(id, parent);
    const list = children.get(parent);
    if (list) list.push(id); else children.set(parent, [id]);
  };
  let externalCount = 0;
  for (const n of nodes) {
    if (n.kind === "external") { externalCount += 1; add(GROUP_EXTERNAL, n.id); }
    else add(n.parent && byId.has(n.parent) && n.parent !== n.id ? n.parent : ROOT, n.id);
  }
  const order = (a: string, b: string) => {
    const x = byId.get(a)!, y = byId.get(b)!;
    return kindRank(x.kind) - kindRank(y.kind) || (y.degree ?? 0) - (x.degree ?? 0) || x.name.localeCompare(y.name) || a.localeCompare(b);
  };
  for (const list of children.values()) list.sort(order);
  if (externalCount > 0) children.set(ROOT, [...(children.get(ROOT) ?? []), GROUP_EXTERNAL]);
  const out = new Map<string, CodeEdge[]>();
  const into = new Map<string, CodeEdge[]>();
  const valid = edges.filter((e) => byId.has(e.source) && byId.has(e.target));
  for (const e of valid) {
    (out.get(e.source) ?? out.set(e.source, []).get(e.source)!).push(e);
    (into.get(e.target) ?? into.set(e.target, []).get(e.target)!).push(e);
  }
  return { nodes, byId, children, parentOf, out, into, edges: valid, externalCount };
}

/** Ancestors from the top down (not including the node itself). The external group counts as an ancestor. */
export function ancestors(index: GraphIndex, id: string): string[] {
  const chain: string[] = [];
  const seen = new Set<string>([id]);
  let cur = index.parentOf.get(id);
  while (cur && cur !== ROOT && !seen.has(cur)) {
    chain.push(cur);
    seen.add(cur);
    cur = index.parentOf.get(cur);
  }
  return chain.reverse();
}

export const groupNode = (): CodeNode => ({
  id: GROUP_EXTERNAL, kind: "external", name: "External packages", qname: "External packages", path: null, parent: null, degree: 0,
});

// ------------------------------------------------------------------ visibility
export type RowKind = "node" | "group" | "more";
export interface VisibleRow {
  id: string;
  rowKind: RowKind;
  node: CodeNode | null; // null for "more" rows
  depth: number;
  parentId: string | null;
  hasChildren: boolean;
  expanded: boolean;
  hidden?: number; // for "more" rows: how many siblings are not shown
  moreFor?: string; // for "more" rows: the parent whose children continue
}
export interface ViewState {
  expanded: ReadonlySet<string>;
  pages: Readonly<Record<string, number>>;
  /** Kinds to keep; null keeps everything. Containers stay when they hold a matching node. */
  kinds: ReadonlySet<CodeNodeKind> | null;
}
export interface VisibleResult { rows: VisibleRow[]; shown: number; capped: boolean }

export const emptyView = (): ViewState => ({ expanded: new Set(), pages: {}, kinds: null });

/** Ids whose own kind or any descendant's kind is allowed. */
export function matchingIds(index: GraphIndex, kinds: ReadonlySet<CodeNodeKind>): Set<string> {
  const keep = new Set<string>();
  for (const n of index.nodes) {
    if (!kinds.has(n.kind)) continue;
    let cur: string | undefined = n.id;
    while (cur && cur !== ROOT && !keep.has(cur)) {
      keep.add(cur);
      cur = index.parentOf.get(cur);
    }
  }
  return keep;
}

/**
 * Computes the rows to draw. Breadth-first so shallow, most-connected nodes win the budget; the nodes in
 * `forced` (the selection and its ancestors) are always included. Never returns more than `max` rows.
 */
export function computeVisible(index: GraphIndex, view: ViewState, forced: readonly string[] = [], max = MAX_VISIBLE): VisibleResult {
  const keep = view.kinds ? matchingIds(index, view.kinds) : null;
  const kidsOf = (pid: string) => {
    const all = index.children.get(pid) ?? [];
    return keep ? all.filter((c) => keep.has(c)) : all;
  };
  const force = new Set(forced);
  let budget = max;
  const picked = new Map<string, { ids: Set<string>; hidden: number }>();
  const queue = [ROOT];
  for (let qi = 0; qi < queue.length; qi++) {
    const pid = queue[qi];
    const kids = kidsOf(pid);
    const limit = view.pages[pid] ?? PAGE_SIZE;
    const ids = new Set<string>();
    for (const k of kids) if (force.has(k) && budget > 0) { ids.add(k); budget -= 1; }
    for (const k of kids) {
      if (ids.size >= limit || budget <= 0) break;
      if (!ids.has(k)) { ids.add(k); budget -= 1; }
    }
    let hidden = kids.length - ids.size;
    if (hidden > 0) {
      if (budget > 0) budget -= 1; // the "N more" row
      else hidden = -hidden; // no room even for the placeholder: recorded but not drawn
    }
    picked.set(pid, { ids, hidden: Math.max(0, hidden) });
    for (const k of kids) if (ids.has(k) && view.expanded.has(k) && kidsOf(k).length > 0) queue.push(k);
  }
  const rows: VisibleRow[] = [];
  const walk = (pid: string, depth: number) => {
    const sel = picked.get(pid);
    if (!sel) return;
    for (const id of kidsOf(pid)) {
      if (!sel.ids.has(id)) continue;
      const isGroup = id === GROUP_EXTERNAL;
      const hasChildren = kidsOf(id).length > 0;
      const expanded = hasChildren && view.expanded.has(id);
      rows.push({ id, rowKind: isGroup ? "group" : "node", node: isGroup ? groupNode() : index.byId.get(id)!, depth, parentId: pid || null, hasChildren, expanded });
      if (expanded) walk(id, depth + 1);
    }
    if (sel.hidden > 0) {
      rows.push({ id: moreId(pid), rowKind: "more", node: null, depth, parentId: pid || null, hasChildren: false, expanded: false, hidden: sel.hidden, moreFor: pid });
    }
  };
  walk(ROOT, 0);
  return { rows, shown: rows.length, capped: rows.some((r) => r.rowKind === "more") || budget <= 0 };
}

/** The view that makes `id` visible: its ancestors expanded and each parent's page large enough. */
export function revealPath(index: GraphIndex, view: ViewState, id: string): ViewState {
  const expanded = new Set(view.expanded);
  const pages = { ...view.pages };
  for (const a of ancestors(index, id)) expanded.add(a);
  return { ...view, expanded, pages };
}

/** Ids that must be drawn for a selection: the node and its ancestors. */
export const forcedFor = (index: GraphIndex, id: string | null): string[] => (id && index.byId.has(id) ? [...ancestors(index, id), id] : []);

export function showMore(view: ViewState, parentId: string, step = PAGE_SIZE): ViewState {
  return { ...view, pages: { ...view.pages, [parentId]: (view.pages[parentId] ?? PAGE_SIZE) + step } };
}
export function toggleExpanded(view: ViewState, id: string, open?: boolean): ViewState {
  const expanded = new Set(view.expanded);
  const next = open ?? !expanded.has(id);
  if (next) expanded.add(id); else expanded.delete(id);
  return { ...view, expanded };
}

// ------------------------------------------------------------------ edges
export interface DrawnEdge { id: string; source: string; target: string; kind: CodeEdgeKind; approximate: boolean; lifted: boolean }

/**
 * Edges between drawn rows. An edge whose end is hidden inside a collapsed group is drawn to the group
 * that holds it ("lifted"), so collapsing never hides how the code connects. Capped at `limit`, exact
 * edges first.
 */
export function visibleEdges(index: GraphIndex, rows: readonly VisibleRow[], limit = MAX_EDGES_SHOWN): { edges: DrawnEdge[]; omitted: number } {
  const shown = new Set(rows.filter((r) => r.rowKind !== "more").map((r) => r.id));
  const cache = new Map<string, string | null>();
  const rep = (id: string): string | null => {
    if (cache.has(id)) return cache.get(id)!;
    let cur: string | undefined = id;
    let found: string | null = null;
    const guard = new Set<string>();
    while (cur && cur !== ROOT && !guard.has(cur)) {
      if (shown.has(cur)) { found = cur; break; }
      guard.add(cur);
      cur = index.parentOf.get(cur);
    }
    cache.set(id, found);
    return found;
  };
  const merged = new Map<string, DrawnEdge>();
  for (const e of index.edges) {
    const s = rep(e.source), t = rep(e.target);
    if (!s || !t || s === t) continue;
    const key = `${s}\u0000${t}\u0000${e.kind}`;
    const lifted = s !== e.source || t !== e.target;
    const prev = merged.get(key);
    if (prev) {
      prev.approximate = prev.approximate && e.approximate;
      prev.lifted = prev.lifted && lifted;
    } else merged.set(key, { id: key, source: s, target: t, kind: e.kind, approximate: e.approximate, lifted });
  }
  const all = [...merged.values()].sort((a, b) => Number(a.approximate) - Number(b.approximate) || Number(a.lifted) - Number(b.lifted) || a.id.localeCompare(b.id));
  return { edges: all.slice(0, limit), omitted: Math.max(0, all.length - limit) };
}

// ------------------------------------------------------------------ layout
export const NODE_WIDTH = 232;
export const NODE_HEIGHT = 48;
export const COLUMN_GAP = 56;
export const ROW_GAP = 14;

/**
 * Layered layout: one column per depth, rows in tree order, so a parent sits directly above its children
 * and to their left. Deterministic and O(n); no layout library is needed.
 */
export function layoutRows(rows: readonly VisibleRow[]): Map<string, { x: number; y: number }> {
  const pos = new Map<string, { x: number; y: number }>();
  rows.forEach((r, i) => pos.set(r.id, { x: r.depth * (NODE_WIDTH + COLUMN_GAP), y: i * (NODE_HEIGHT + ROW_GAP) }));
  return pos;
}

// ------------------------------------------------------------------ search and filter
export interface SearchHit { node: CodeNode; score: number }

export function searchNodes(index: GraphIndex, query: string, kinds: ReadonlySet<CodeNodeKind> | null = null, limit = 20): SearchHit[] {
  const q = query.trim().toLowerCase();
  if (!q) return [];
  const hits: SearchHit[] = [];
  for (const n of index.nodes) {
    if (kinds && !kinds.has(n.kind)) continue;
    const name = n.name.toLowerCase();
    const qname = (n.qname ?? "").toLowerCase();
    const path = (n.path ?? "").toLowerCase();
    let score = 0;
    if (name === q) score = 4;
    else if (name.startsWith(q)) score = 3;
    else if (name.includes(q)) score = 2;
    else if (qname.includes(q) || path.includes(q)) score = 1;
    if (score) hits.push({ node: n, score });
  }
  hits.sort((a, b) => b.score - a.score || (b.node.degree ?? 0) - (a.node.degree ?? 0) || a.node.id.localeCompare(b.node.id));
  return hits.slice(0, limit);
}

export const kindCounts = (nodes: readonly CodeNode[]): Partial<Record<CodeNodeKind, number>> =>
  nodes.reduce<Partial<Record<CodeNodeKind, number>>>((acc, n) => ({ ...acc, [n.kind]: (acc[n.kind] ?? 0) + 1 }), {});

/** Toggles one kind in a filter; an empty or full selection means "no filter". */
export function toggleKind(current: ReadonlySet<CodeNodeKind> | null, kind: CodeNodeKind, all: readonly CodeNodeKind[]): ReadonlySet<CodeNodeKind> | null {
  const next = new Set(current ?? all);
  if (next.has(kind)) next.delete(kind); else next.add(kind);
  return next.size === 0 || next.size === all.length ? null : next;
}

// ------------------------------------------------------------------ node detail
export interface NeighbourLink { id: string; name: string; kind: CodeNodeKind; edgeKind: CodeEdgeKind; approximate: boolean }
export type AiLabelSource = "ai_draft" | "prompt_only" | "unavailable";
export interface NodeDetail {
  id: string; name: string; qname: string; kindLabel: string; role: string | null;
  location: string | null; signature: string | null; route: string | null; decorators: string[]; bases: string[]; doc: string | null;
  explanation: string; aiText: string | null; aiSource: AiLabelSource;
  uses: NeighbourLink[]; usedBy: NeighbourLink[]; usesMore: number; usedByMore: number;
}

/** The node and everything below it. */
function subtreeIds(index: GraphIndex, id: string): Set<string> {
  const seen = new Set<string>([id]);
  const stack = [id];
  while (stack.length) {
    for (const c of index.children.get(stack.pop()!) ?? []) if (!seen.has(c)) { seen.add(c); stack.push(c); }
  }
  return seen;
}

function neighbours(index: GraphIndex, edges: CodeEdge[] | undefined, pick: "source" | "target", oneLinkPerNode = false): { links: NeighbourLink[]; more: number } {
  const seen = new Set<string>();
  const links: NeighbourLink[] = [];
  for (const e of edges ?? []) {
    const other = index.byId.get(e[pick]);
    const key = oneLinkPerNode ? e[pick] : `${e[pick]}|${e.kind}`;
    if (!other || seen.has(key)) continue;
    seen.add(key);
    links.push({ id: other.id, name: other.qname || other.name, kind: other.kind, edgeKind: e.kind, approximate: e.approximate });
  }
  links.sort((a, b) => (index.byId.get(b.id)?.degree ?? 0) - (index.byId.get(a.id)?.degree ?? 0) || a.name.localeCompare(b.name));
  return { links: links.slice(0, NEIGHBOUR_LIMIT), more: Math.max(0, links.length - NEIGHBOUR_LIMIT) };
}

export function describeNode(index: GraphIndex, id: string, ai: CodeAi | null | undefined): NodeDetail | null {
  const n = index.byId.get(id);
  if (!n) return null;
  const item = ai?.items?.[id];
  const aiSource: AiLabelSource = item?.source === "ai_draft" ? "ai_draft" : item?.source === "prompt_only" ? "prompt_only" : "unavailable";
  const lines = n.line_start ? (n.line_end && n.line_end !== n.line_start ? `lines ${n.line_start}–${n.line_end}` : `line ${n.line_start}`) : null;
  const location = n.path ? (lines ? `${n.path}, ${lines}` : n.path) : null;
  // A folder or file has no edges of its own: it stands for everything inside it, so its connections are
  // the edges that cross its boundary (the same ones the canvas draws lifted onto the collapsed group).
  const inside = subtreeIds(index, id);
  const crossing = (edges: Map<string, CodeEdge[]>, otherEnd: "source" | "target") =>
    [...inside].flatMap((m) => edges.get(m) ?? []).filter((e) => !inside.has(e[otherEnd]));
  const uses = neighbours(index, crossing(index.out, "target"), "target", inside.size > 1);
  const usedBy = neighbours(index, crossing(index.into, "source"), "source", inside.size > 1);
  return {
    id: n.id, name: n.name, qname: n.qname || n.name, kindLabel: KIND_LABEL[n.kind] ?? n.kind, role: n.role ?? null,
    location, signature: n.signature || null, route: n.route || null, decorators: n.decorators ?? [], bases: n.bases ?? [], doc: n.doc ?? null,
    explanation: n.explanation || "No explanation could be generated for this item.",
    aiText: aiSource === "ai_draft" ? item!.text : null, aiSource,
    uses: uses.links, usesMore: uses.more, usedBy: usedBy.links, usedByMore: usedBy.more,
  };
}

/** Plain-language state for a node, never colour alone. */
export const visitedLabel = (visited: boolean) => (visited ? "Explored" : "Unexplored");
