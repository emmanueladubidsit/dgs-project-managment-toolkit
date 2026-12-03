// Types, pure spec-tree operations and data hooks for the Prototype builder (ADR 0017, slice 2b).
// The component registry from the server is the single source of truth for what may be added, where, and
// which properties exist; nothing about individual components is hard-coded here. The page spec is
// untrusted: every string from it is rendered as React text, never as HTML.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api } from "./api";
import { useAction } from "./queries";

// ---------------------------------------------------------------- registry types (GET /design-components)
export interface PropDef {
  name: string; label: string; kind: string; options: string[] | null; default: unknown; required: boolean;
  maxLength: number | null; help?: string;
  pattern?: string | null; inline?: boolean; multiline?: boolean;
  min?: number | null; max?: number | null; integer?: boolean;
  max_items?: number | null; item_fields?: PropDef[] | null; item_max_length?: number | null;
  ref_types?: string[] | null;
}
export interface ComponentDef {
  type: string; label: string; category: string; description: string; props: PropDef[];
  allowed_children: string[]; min_children: number; max_children: number; allowed_parents: string[] | null;
  actions: Record<string, string[]>;
}
export interface ActionDef { type: string; label: string; description: string; params: PropDef[] }
export interface SettingDef { name: string; kind: string; options?: string[]; default: unknown }
export interface Registry {
  spec_version: number;
  limits: { max_spec_bytes: number; max_nodes: number; max_depth: number; max_screens: number; max_actions_per_node: number; max_title_length: number };
  id_pattern: string; state_key_pattern: string; kinds: string[];
  settings: SettingDef[];
  vocabularies: Record<string, string[]>;
  categories: string[]; root_types: string[];
  components: ComponentDef[]; actions: ActionDef[];
}
export interface RegistryIndex {
  registry: Registry;
  byType: Record<string, ComponentDef>;
  actionByType: Record<string, ActionDef>;
  idRe: RegExp;
}
export function indexRegistry(registry: Registry): RegistryIndex {
  return {
    registry,
    byType: Object.fromEntries(registry.components.map((c) => [c.type, c])),
    actionByType: Object.fromEntries(registry.actions.map((a) => [a.type, a])),
    idRe: new RegExp(registry.id_pattern),
  };
}

// ---------------------------------------------------------------- spec types
export type SpecAction = { on: string; type: string; [param: string]: unknown };
export interface SpecNode {
  id: string; type: string; props?: Record<string, unknown>; children?: SpecNode[]; actions?: SpecAction[];
}
export interface Screen { id: string; name: string; root: SpecNode }
export interface Spec {
  version: number; title: string; settings?: Record<string, unknown>; screens: Screen[];
}
export interface Starter { id: string; name: string; description: string; screens: number; components: string[] }
export interface DocumentSummary {
  id: string; name: string; design_system_id: string | null; design_system_name: string | null;
  detached: boolean; uses_defaults: boolean; title: string | null; screens: number; components: number;
  created_at: string; updated_at: string;
}
export interface DesignDocument extends DocumentSummary { spec: Spec }
export interface Issue { path: string; message: string }
export interface PreviewResult { html: string; warnings: string[] }

// ---------------------------------------------------------------- tree helpers
const countIn = (n: SpecNode): number => 1 + (n.children ?? []).reduce((a, c) => a + countIn(c), 0);
export const countNodes = (spec: Spec) => spec.screens.reduce((a, s) => a + countIn(s.root), 0);
/** Levels of the subtree: a leaf is 1. */
export const height = (n: SpecNode): number => 1 + Math.max(0, ...(n.children ?? []).map(height));

export function allNodes(spec: Spec): { node: SpecNode; screenId: string; parent: SpecNode | null }[] {
  const out: { node: SpecNode; screenId: string; parent: SpecNode | null }[] = [];
  const walk = (n: SpecNode, screenId: string, parent: SpecNode | null) => {
    out.push({ node: n, screenId, parent });
    (n.children ?? []).forEach((c) => walk(c, screenId, n));
  };
  spec.screens.forEach((s) => walk(s.root, s.id, null));
  return out;
}
export const usedNodeIds = (spec: Spec) => new Set(allNodes(spec).map((e) => e.node.id));

export interface Found { node: SpecNode; parent: SpecNode | null; index: number; depth: number; path: number[] }
export function findIn(root: SpecNode, id: string): Found | null {
  const go = (n: SpecNode, parent: SpecNode | null, index: number, depth: number, path: number[]): Found | null => {
    if (n.id === id) return { node: n, parent, index, depth, path };
    for (let i = 0; i < (n.children ?? []).length; i++) {
      const hit = go(n.children![i], n, i, depth + 1, [...path, i]);
      if (hit) return hit;
    }
    return null;
  };
  return go(root, null, 0, 1, []);
}
export function nodeAtPath(root: SpecNode, path: number[]): SpecNode | null {
  let cur: SpecNode | undefined = root;
  for (const i of path) cur = cur?.children?.[i];
  return cur ?? null;
}

/** Replaces one node (by id) with fn(node); returns a new tree. */
export function mapNode(root: SpecNode, id: string, fn: (n: SpecNode) => SpecNode): SpecNode {
  if (root.id === id) return fn(root);
  if (!root.children) return root;
  let changed = false;
  const children = root.children.map((c) => { const n = mapNode(c, id, fn); if (n !== c) changed = true; return n; });
  return changed ? { ...root, children } : root;
}
const withChildren = (n: SpecNode, children: SpecNode[]): SpecNode => {
  const { children: _drop, ...rest } = n; void _drop;
  return children.length ? { ...rest, children } : rest;
};

export const slugify = (text: string, max = 30) =>
  text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, max).replace(/-+$/, "");

/** A fresh id (matching the registry pattern) that is not in `used`; the id is added to `used`. */
export function makeId(base: string, used: Set<string>): string {
  const stem = slugify(base.replace(/_/g, "-"), 30) || "item";
  let n = 1;
  let id = `${stem}-${n}`;
  while (used.has(id)) id = `${stem}-${++n}`;
  used.add(id);
  return id;
}

/** Deep copy with new ids for the node and every descendant. */
export function cloneWithNewIds(node: SpecNode, used: Set<string>): SpecNode {
  const copy: SpecNode = JSON.parse(JSON.stringify(node));
  const fix = (n: SpecNode) => { n.id = makeId(n.type, used); (n.children ?? []).forEach(fix); };
  fix(copy);
  return copy;
}

/** A sensible starting node so a newly added component is as complete as its required props allow
 *  (including the children it must have, such as the first tab of a tab set). */
export function newNode(idx: RegistryIndex, type: string, spec: Spec): SpecNode {
  const used = usedNodeIds(spec);
  const names = new Set(allNodes(spec).map((e) => e.node.props?.name).filter((v): v is string => typeof v === "string"));
  return build(idx, type, used, names, 0);
}
function build(idx: RegistryIndex, type: string, used: Set<string>, names: Set<string>, depth: number): SpecNode {
  const comp = idx.byType[type];
  const props: Record<string, unknown> = {};
  for (const p of comp?.props ?? []) {
    if (!p.required) continue;
    props[p.name] = starterValue(idx, p, comp.label, names);
  }
  Object.keys(props).forEach((k) => props[k] === undefined && delete props[k]);
  const node: SpecNode = { id: makeId(type, used), type, ...(Object.keys(props).length ? { props } : {}) };
  const first = comp?.allowed_children[0];
  if (comp && first && comp.min_children > 0 && depth < 2) {
    node.children = Array.from({ length: comp.min_children }, () => build(idx, first, used, names, depth + 1));
  }
  return node;
}
export function starterValue(idx: RegistryIndex, p: PropDef, label: string, names: Set<string>): unknown {
  if (p.default !== null && p.default !== undefined) return p.default;
  switch (p.kind) {
    case "text": {
      if (p.pattern && p.pattern === idx.registry.state_key_pattern) {
        let n = 1;
        while (names.has(`field_${n}`)) n++;
        names.add(`field_${n}`);
        return `field_${n}`;
      }
      return (p.maxLength ? label.slice(0, p.maxLength) : label);
    }
    case "enum": case "color-role": case "space": return p.options?.[0];
    case "number": return p.min ?? 1;
    case "list":
      if (!p.item_fields) return ["Item 1"];
      return [Object.fromEntries(p.item_fields.filter((f) => f.required).map((f) => [f.name, starterValue(idx, f, "Item 1", names)]))];
    case "chart-data": return { categories: ["A", "B", "C"], series: [{ name: "Series 1", values: [1, 2, 3] }] };
    case "table-data": return [];
    default: return undefined;
  }
}

/** Why `child` cannot be placed inside `parent` (null when it can). `extraNodes` is how many nodes the move adds. */
export function placementProblem(
  idx: RegistryIndex, parent: SpecNode, parentDepth: number, child: { type: string; height: number },
  opts: { totalNodes?: number; addedNodes?: number } = {},
): string | null {
  const pc = idx.byType[parent.type];
  const cc = idx.byType[child.type];
  if (!pc || !cc) return "Unknown component type.";
  if (!pc.allowed_children.includes(child.type)) return `${cc.label} cannot go inside ${pc.label}.`;
  if (cc.allowed_parents && !cc.allowed_parents.includes(parent.type)) return `${cc.label} can only go inside ${cc.allowed_parents.map((t) => idx.byType[t]?.label ?? t).join(" or ")}.`;
  if ((parent.children?.length ?? 0) >= pc.max_children) return `${pc.label} already has the most children it allows (${pc.max_children}).`;
  const lim = idx.registry.limits;
  if (parentDepth + child.height > lim.max_depth) return `That would nest deeper than ${lim.max_depth} levels.`;
  if ((opts.totalNodes ?? 0) + (opts.addedNodes ?? 0) > lim.max_nodes) return `A document can have at most ${lim.max_nodes} components.`;
  return null;
}

/** Component types that may be added inside `parent` right now. */
export function addableChildren(idx: RegistryIndex, spec: Spec, parent: SpecNode, parentDepth: number): ComponentDef[] {
  const total = countNodes(spec);
  return (idx.byType[parent.type]?.allowed_children ?? [])
    .filter((t) => placementProblem(idx, parent, parentDepth, { type: t, height: 1 }, { totalNodes: total, addedNodes: 1 }) === null)
    .map((t) => idx.byType[t]);
}

// ---------------------------------------------------------------- tree operations (each returns a new root or null)
export function insertChild(root: SpecNode, parentId: string, node: SpecNode, index?: number): SpecNode {
  return mapNode(root, parentId, (p) => {
    const kids = [...(p.children ?? [])];
    kids.splice(index ?? kids.length, 0, node);
    return withChildren(p, kids);
  });
}
export function removeNode(root: SpecNode, id: string): SpecNode | null {
  const hit = findIn(root, id);
  if (!hit || !hit.parent) return null;
  return mapNode(root, hit.parent.id, (p) => withChildren(p, (p.children ?? []).filter((c) => c.id !== id)));
}
export function moveWithin(root: SpecNode, id: string, delta: -1 | 1): SpecNode | null {
  const hit = findIn(root, id);
  if (!hit?.parent) return null;
  const j = hit.index + delta;
  const kids = [...(hit.parent.children ?? [])];
  if (j < 0 || j >= kids.length) return null;
  [kids[hit.index], kids[j]] = [kids[j], kids[hit.index]];
  return mapNode(root, hit.parent.id, (p) => withChildren(p, kids));
}

export interface MoveCheck { ok: boolean; reason?: string }
/** Indent: becomes the last child of the previous sibling, when that sibling may hold it. */
export function checkIndent(idx: RegistryIndex, root: SpecNode, id: string): MoveCheck {
  const hit = findIn(root, id);
  if (!hit?.parent) return { ok: false, reason: "The top-level container cannot be indented." };
  const prev = hit.parent.children?.[hit.index - 1];
  if (!prev) return { ok: false, reason: "There is no previous sibling to move inside." };
  const reason = placementProblem(idx, prev, hit.depth, { type: hit.node.type, height: height(hit.node) });
  return reason ? { ok: false, reason } : { ok: true };
}
export function indent(idx: RegistryIndex, root: SpecNode, id: string): SpecNode | null {
  if (!checkIndent(idx, root, id).ok) return null;
  const hit = findIn(root, id)!;
  const prev = hit.parent!.children![hit.index - 1];
  const without = removeNode(root, id)!;
  return insertChild(without, prev.id, hit.node);
}
/** Outdent: becomes the next sibling of its parent, when the grandparent may hold it. */
export function checkOutdent(idx: RegistryIndex, root: SpecNode, id: string): MoveCheck {
  const hit = findIn(root, id);
  if (!hit?.parent) return { ok: false, reason: "The top-level container cannot be outdented." };
  const parentHit = findIn(root, hit.parent.id)!;
  if (!parentHit.parent) return { ok: false, reason: "It is already directly inside the top-level container." };
  const reason = placementProblem(idx, parentHit.parent, parentHit.depth - 1, { type: hit.node.type, height: height(hit.node) });
  return reason ? { ok: false, reason } : { ok: true };
}
export function outdent(idx: RegistryIndex, root: SpecNode, id: string): SpecNode | null {
  if (!checkOutdent(idx, root, id).ok) return null;
  const hit = findIn(root, id)!;
  const parentHit = findIn(root, hit.parent!.id)!;
  const without = removeNode(root, id)!;
  return insertChild(without, parentHit.parent!.id, hit.node, parentHit.index + 1);
}
export function checkDuplicate(idx: RegistryIndex, spec: Spec, root: SpecNode, id: string): MoveCheck {
  const hit = findIn(root, id);
  if (!hit?.parent) return { ok: false, reason: "The top-level container cannot be duplicated here; duplicate the screen instead." };
  const reason = placementProblem(idx, hit.parent, hit.depth - 1, { type: hit.node.type, height: height(hit.node) },
    { totalNodes: countNodes(spec), addedNodes: countIn(hit.node) });
  return reason ? { ok: false, reason } : { ok: true };
}

// ---------------------------------------------------------------- spec-level operations
export const setScreenRoot = (spec: Spec, screenId: string, root: SpecNode): Spec =>
  ({ ...spec, screens: spec.screens.map((s) => (s.id === screenId ? { ...s, root } : s)) });

export function blankSpec(title = "Untitled prototype"): Spec {
  return {
    version: 1, title,
    settings: { viewport: "desktop", wireframe_default: false, show_controls: true, web_fonts: false },
    screens: [{ id: "home", name: "Home", root: { id: "home-root", type: "stack", props: { gap: "md", padding: "lg" }, children: [
      { id: "home-title", type: "heading", props: { text: "Untitled screen", level: 1 } },
    ] } }],
  };
}
export function newScreen(spec: Spec, name: string, id: string, rootType = "stack"): Spec {
  const used = usedNodeIds(spec);
  const rootId = makeId(`${id}-root`, used);
  return { ...spec, screens: [...spec.screens, { id, name, root: { id: rootId, type: rootType } }] };
}
export function duplicateScreen(spec: Spec, screenId: string): { spec: Spec; id: string } {
  const src = spec.screens.find((s) => s.id === screenId)!;
  const ids = new Set(spec.screens.map((s) => s.id));
  const id = makeId(`${src.id}-copy`, ids);
  const root = cloneWithNewIds(src.root, usedNodeIds(spec));
  const at = spec.screens.indexOf(src) + 1;
  const screens = [...spec.screens];
  screens.splice(at, 0, { id, name: `${src.name} (copy)`.slice(0, 60), root });
  return { spec: { ...spec, screens }, id };
}
export function moveScreen(spec: Spec, screenId: string, delta: -1 | 1): Spec {
  const i = spec.screens.findIndex((s) => s.id === screenId);
  const j = i + delta;
  if (i < 0 || j < 0 || j >= spec.screens.length) return spec;
  const screens = [...spec.screens];
  [screens[i], screens[j]] = [screens[j], screens[i]];
  return { ...spec, screens };
}

/** One-line summary of a node for the outline: the first plain-text prop, if any. */
export function nodeSummary(node: SpecNode): string {
  for (const k of ["text", "title", "label", "brand", "name", "caption", "alt"]) {
    const v = node.props?.[k];
    if (typeof v === "string" && v.trim()) return v.length > 40 ? `${v.slice(0, 40)}…` : v;
  }
  return "";
}

// ---------------------------------------------------------------- validation errors
export interface ParsedIssue extends Issue { screenIndex: number | null; nodePath: number[] | null; rest: string }
/** `screens[0].root.children[2].props.variant` -> screen 0, node path [2], rest `props.variant`. */
export function parseIssue(issue: Issue): ParsedIssue {
  const m = /^screens\[(\d+)\](.*)$/.exec(issue.path);
  if (!m) return { ...issue, screenIndex: null, nodePath: null, rest: issue.path === "$" ? "" : issue.path };
  let tail = m[2];
  if (!tail.startsWith(".root")) return { ...issue, screenIndex: Number(m[1]), nodePath: null, rest: tail.replace(/^\./, "") };
  tail = tail.slice(5);
  const nodePath: number[] = [];
  for (let c = /^\.children\[(\d+)\]/.exec(tail); c; c = /^\.children\[(\d+)\]/.exec(tail)) {
    nodePath.push(Number(c[1]));
    tail = tail.slice(c[0].length);
  }
  return { ...issue, screenIndex: Number(m[1]), nodePath, rest: tail.replace(/^\./, "") };
}
/** Errors attached to one node (matched by position) with their path relative to the node. */
export function issuesForNode(issues: ParsedIssue[], screenIndex: number, path: number[]): ParsedIssue[] {
  return issues.filter((i) => i.screenIndex === screenIndex && i.nodePath && i.nodePath.length === path.length && i.nodePath.every((v, k) => v === path[k]));
}
/** A string that changes when the shape of the tree changes (ids and nesting), not when text changes. */
export function structureKey(spec: Spec): string {
  const sig = (n: SpecNode): string => `${n.id}(${(n.children ?? []).map(sig).join(",")})`;
  return spec.screens.map((s) => `${s.id}:${sig(s.root)}`).join("|");
}

// ---------------------------------------------------------------- misc
export const safeFilename = (name: string) => `${slugify(name, 60) || "prototype"}.html`;
export const specBytes = (spec: unknown) => new TextEncoder().encode(JSON.stringify(spec)).length;

export function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}

// ---------------------------------------------------------------- API
export const validateSpec = (spec: unknown) =>
  api<{ ok: boolean; errors: Issue[] }>("/design-documents/validate", { method: "POST", body: { spec } });
export const previewSpec = (spec: unknown, designSystemId: string | null) =>
  api<PreviewResult>("/design-documents/preview", { method: "POST", body: { spec, design_system_id: designSystemId ?? undefined } });
export const fetchStarter = (id: string) =>
  api<{ id: string; name: string; description: string; spec: Spec }>(`/design-starters/${id}`);
export const renderUrl = (id: string) => `/api/design-documents/${id}/render?format=html`;

export const useRegistry = () =>
  useQuery({ queryKey: ["design-components"], queryFn: () => api<Registry>("/design-components"), staleTime: Infinity });
export const useStarters = () =>
  useQuery({ queryKey: ["design-starters"], queryFn: () => api<Starter[]>("/design-starters"), staleTime: Infinity });
export const useDocuments = () =>
  useQuery({ queryKey: ["design-documents"], queryFn: () => api<DocumentSummary[]>("/design-documents") });

export const useKeepDocument = () =>
  useAction((body: { name: string; spec: Spec; design_system_id: string | null }) =>
    api<DesignDocument>("/design-documents", { method: "POST", body: { ...body, design_system_id: body.design_system_id ?? undefined } }),
    { success: "Prototype kept." });
export const useSaveDocument = (id: string) =>
  useAction((body: { name?: string; spec?: Spec; design_system_id?: string | null }) =>
    api<DesignDocument>(`/design-documents/${id}`, { method: "PATCH", body }), { success: "Changes saved." });
export const useReattach = (id: string) =>
  useAction((design_system_id: string) =>
    api<DesignDocument>(`/design-documents/${id}`, { method: "PATCH", body: { design_system_id } }), { success: "Re-attached to the design system." });
export const useDeleteDocument = () =>
  useAction((id: string) => api<void>(`/design-documents/${id}`, { method: "DELETE" }), { success: "Prototype deleted." });
export const useDuplicateDocument = () =>
  useAction((id: string) => api<DesignDocument>(`/design-documents/${id}/duplicate`, { method: "POST" }), { success: "Prototype duplicated." });
