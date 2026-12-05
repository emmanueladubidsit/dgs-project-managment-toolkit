"use client";
// Screens panel and outline tree for the Prototype builder. The tree follows the ARIA tree pattern
// (roving tabindex, arrow keys, aria-expanded and aria-selected); which components may go where is decided
// by the server's registry, never here.
import {
  AlertCircle, ArrowDown, ArrowUp, ChevronDown, ChevronRight, Copy, IndentDecrease, IndentIncrease, Plus, Trash2,
} from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { ConfirmDialog } from "@/components/confirm-dialog";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  addableChildren, checkDuplicate, checkIndent, checkOutdent, cloneWithNewIds, duplicateScreen, findIn, indent,
  insertChild, moveScreen, moveWithin, newNode, newScreen, nodeAtPath, nodeSummary, outdent, removeNode, setScreenRoot,
  slugify, usedNodeIds, type ParsedIssue, type RegistryIndex, type Spec, type SpecNode,
} from "@/lib/design-document";
import { cn } from "@/lib/utils";
import { NativeSelect } from "./prototype-fields";

// ---------------------------------------------------------------- screens
export function ScreensPanel({ idx, spec, screenIndex, onScreenIndex, onSpec, issues, announce }: {
  idx: RegistryIndex; spec: Spec; screenIndex: number; onScreenIndex: (i: number) => void; onSpec: (s: Spec) => void;
  issues: ParsedIssue[]; announce: (m: string) => void;
}) {
  const uid = useId();
  const screen = spec.screens[screenIndex];
  const lim = idx.registry.limits;
  const [newName, setNewName] = useState("");
  const [newId, setNewId] = useState("");
  const [idTouched, setIdTouched] = useState(false);
  const ids = new Set(spec.screens.map((s) => s.id));
  const effectiveId = idTouched ? newId : slugify(newName, 40);
  const idProblem = !effectiveId ? "Give the screen an id." : !idx.idRe.test(effectiveId) ? "Use lower-case letters, digits, hyphens or underscores (up to 40)." : ids.has(effectiveId) ? "A screen with this id already exists." : null;
  const canAdd = !!newName.trim() && !idProblem && spec.screens.length < lim.max_screens;

  const errorCount = (i: number) => issues.filter((x) => x.screenIndex === i).length;
  const add = () => {
    onSpec(newScreen(spec, newName.trim(), effectiveId, idx.registry.root_types[0]));
    announce(`Screen “${newName.trim()}” added.`);
    onScreenIndex(spec.screens.length);
    setNewName(""); setNewId(""); setIdTouched(false);
  };

  return (
    <div className="space-y-3">
      <ul className="flex flex-wrap gap-1.5" aria-label="Screens">
        {spec.screens.map((s, i) => {
          const n = errorCount(i);
          return (
            <li key={s.id}>
              <Button type="button" size="sm" variant={i === screenIndex ? "secondary" : "outline"} aria-current={i === screenIndex ? "true" : undefined}
                onClick={() => onScreenIndex(i)}>
                <span className="max-w-32 truncate">{s.name}</span>
                {n > 0 && <span className="inline-flex items-center gap-0.5 text-destructive"><AlertCircle className="size-3" aria-hidden /><span className="text-xs">{n}<span className="sr-only"> problem{n === 1 ? "" : "s"}</span></span></span>}
              </Button>
            </li>
          );
        })}
      </ul>
      {screen && (
        <div className="space-y-2 rounded-lg border p-2.5">
          <div className="flex flex-wrap items-end gap-2">
            <div className="min-w-40 flex-1 space-y-1">
              <Label htmlFor={`${uid}-name`}>Screen name <span className="font-normal text-muted-foreground">({screen.name.length} / 60)</span></Label>
              <Input id={`${uid}-name`} value={screen.name} autoComplete="off"
                onChange={(e) => onSpec({ ...spec, screens: spec.screens.map((s, i) => (i === screenIndex ? { ...s, name: e.target.value } : s)) })} />
            </div>
            <p className="pb-1.5 text-xs text-muted-foreground">Id: <code>{screen.id}</code></p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            <Button type="button" variant="outline" size="sm" disabled={screenIndex === 0}
              onClick={() => { onSpec(moveScreen(spec, screen.id, -1)); onScreenIndex(screenIndex - 1); announce(`${screen.name} moved earlier.`); }}><ArrowUp aria-hidden /> Move earlier</Button>
            <Button type="button" variant="outline" size="sm" disabled={screenIndex === spec.screens.length - 1}
              onClick={() => { onSpec(moveScreen(spec, screen.id, 1)); onScreenIndex(screenIndex + 1); announce(`${screen.name} moved later.`); }}><ArrowDown aria-hidden /> Move later</Button>
            <Button type="button" variant="outline" size="sm" disabled={spec.screens.length >= lim.max_screens}
              onClick={() => { const r = duplicateScreen(spec, screen.id); onSpec(r.spec); onScreenIndex(screenIndex + 1); announce(`${screen.name} duplicated.`); }}><Copy aria-hidden /> Duplicate</Button>
            <ConfirmDialog title={`Delete screen “${screen.name}”?`} confirmLabel="Delete screen"
              description={<p>This removes the screen and everything on it from this prototype. Actions or links that open it will be reported as problems until you change them. It is not saved until you save the prototype.</p>}
              onConfirm={() => { onSpec({ ...spec, screens: spec.screens.filter((_, i) => i !== screenIndex) }); onScreenIndex(Math.max(0, screenIndex - 1)); announce(`Screen “${screen.name}” deleted.`); }}
              trigger={<Button type="button" variant="outline" size="sm" disabled={spec.screens.length <= 1}><Trash2 aria-hidden /> Delete</Button>} />
          </div>
          {spec.screens.length <= 1 && <p className="text-xs text-muted-foreground">A prototype needs at least one screen.</p>}
        </div>
      )}
      <form className="space-y-2 rounded-lg border border-dashed p-2.5" onSubmit={(e) => { e.preventDefault(); if (canAdd) add(); }}>
        <p className="text-sm font-medium">Add a screen</p>
        <div className="grid gap-2 sm:grid-cols-2">
          <div className="space-y-1"><Label htmlFor={`${uid}-nn`}>Name</Label><Input id={`${uid}-nn`} value={newName} autoComplete="off" onChange={(e) => setNewName(e.target.value)} placeholder="For example: Pricing" /></div>
          <div className="space-y-1"><Label htmlFor={`${uid}-ni`}>Id</Label>
            <Input id={`${uid}-ni`} value={effectiveId} autoComplete="off" aria-invalid={!!newName && !!idProblem || undefined} aria-describedby={`${uid}-ni-help`}
              onChange={(e) => { setNewId(e.target.value); setIdTouched(true); }} /></div>
        </div>
        <p id={`${uid}-ni-help`} className="text-xs text-muted-foreground">{newName && idProblem ? idProblem : "The id is how actions and links refer to the screen; it cannot be changed later."}</p>
        <Button type="submit" variant="outline" size="sm" disabled={!canAdd}><Plus aria-hidden /> Add screen</Button>
        {spec.screens.length >= lim.max_screens && <p className="text-xs text-muted-foreground">At most {lim.max_screens} screens.</p>}
      </form>
    </div>
  );
}

// ---------------------------------------------------------------- outline tree
interface Row { node: SpecNode; depth: number; parentId: string | null; setSize: number; pos: number }

export function OutlineTree({ idx, spec, screenIndex, selectedId, onSelect, onSpec, issues, announce, assumed }: {
  idx: RegistryIndex; spec: Spec; screenIndex: number; selectedId: string; onSelect: (id: string) => void;
  onSpec: (s: Spec) => void; issues: ParsedIssue[]; announce: (m: string) => void;
  /** Component ids the AI said it invented (shown with an “assumed” marker). */
  assumed?: Set<string>;
}) {
  const uid = useId();
  const screen = spec.screens[screenIndex];
  const root = screen.root;
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());
  const [pendingDelete, setPendingDelete] = useState<SpecNode | null>(null);
  const [insideType, setInsideType] = useState("");
  const [afterType, setAfterType] = useState("");
  const focusNext = useRef<string | null>(null);
  const domId = (id: string) => `${uid}-n-${id}`;

  const rows = useMemo(() => {
    const out: Row[] = [];
    const walk = (n: SpecNode, depth: number, parentId: string | null, pos: number, size: number) => {
      out.push({ node: n, depth, parentId, setSize: size, pos });
      if (!collapsed.has(n.id)) (n.children ?? []).forEach((c, i, a) => walk(c, depth + 1, n.id, i + 1, a.length));
    };
    walk(root, 1, null, 1, 1);
    return out;
  }, [root, collapsed]);

  const errCount = useMemo(() => {
    const m = new Map<string, number>();
    for (const i of issues) {
      if (i.screenIndex !== screenIndex || !i.nodePath) continue;
      const n = nodeAtPath(root, i.nodePath);
      if (n) m.set(n.id, (m.get(n.id) ?? 0) + 1);
    }
    return m;
  }, [issues, screenIndex, root]);

  useEffect(() => {
    if (focusNext.current) { document.getElementById(domId(focusNext.current))?.focus(); focusNext.current = null; }
  });

  const sel = findIn(root, selectedId) ?? findIn(root, root.id)!;
  const selNode = sel.node;
  const commit = (newRoot: SpecNode, msg: string, focus?: string) => {
    onSpec(setScreenRoot(spec, screen.id, newRoot));
    if (focus) { focusNext.current = focus; onSelect(focus); }
    announce(msg);
  };
  const label = (n: SpecNode) => idx.byType[n.type]?.label ?? n.type;

  // ---- actions on the selected node
  const move = (d: -1 | 1) => { const r = moveWithin(root, selNode.id, d); if (r) commit(r, `${label(selNode)} moved ${d < 0 ? "up" : "down"}.`, selNode.id); };
  const doIndent = () => { const r = indent(idx, root, selNode.id); if (r) { setCollapsed((c) => { const n = new Set(c); const prev = sel.parent?.children?.[sel.index - 1]; if (prev) n.delete(prev.id); return n; }); commit(r, `${label(selNode)} moved inside the previous item.`, selNode.id); } };
  const doOutdent = () => { const r = outdent(idx, root, selNode.id); if (r) commit(r, `${label(selNode)} moved out one level.`, selNode.id); };
  const doDuplicate = () => {
    if (!sel.parent || !checkDuplicate(idx, spec, root, selNode.id).ok) return;
    const copy = cloneWithNewIds(selNode, usedNodeIds(spec));
    commit(insertChild(root, sel.parent.id, copy, sel.index + 1), `${label(selNode)} duplicated.`, copy.id);
  };
  const doDelete = (n: SpecNode) => {
    const hit = findIn(root, n.id);
    const r = removeNode(root, n.id);
    if (!r || !hit?.parent) return;
    const sibling = hit.parent.children?.[hit.index + 1] ?? hit.parent.children?.[hit.index - 1];
    commit(r, `${label(n)} deleted.`, (sibling ?? hit.parent).id);
  };
  const requestDelete = (n: SpecNode) => {
    if (n.id === root.id) { announce("The top-level container of a screen cannot be deleted."); return; }
    if ((n.children?.length ?? 0) > 0) setPendingDelete(n); else doDelete(n);
  };
  const addInside = () => {
    if (!insideType) return;
    const n = newNode(idx, insideType, spec);
    setCollapsed((c) => { const s = new Set(c); s.delete(selNode.id); return s; });
    commit(insertChild(root, selNode.id, n), `${label(n)} added inside ${label(selNode)}.`, n.id);
    setInsideType("");
  };
  const addAfter = () => {
    if (!afterType || !sel.parent) return;
    const n = newNode(idx, afterType, spec);
    commit(insertChild(root, sel.parent.id, n, sel.index + 1), `${label(n)} added after ${label(selNode)}.`, n.id);
    setAfterType("");
  };

  const inside = addableChildren(idx, spec, selNode, sel.depth);
  const after = sel.parent ? addableChildren(idx, spec, sel.parent, sel.depth - 1) : [];
  const indentCheck = checkIndent(idx, root, selNode.id);
  const outdentCheck = checkOutdent(idx, root, selNode.id);
  const dupCheck = checkDuplicate(idx, spec, root, selNode.id);
  const canUp = !!sel.parent && sel.index > 0;
  const canDown = !!sel.parent && sel.index < (sel.parent.children?.length ?? 0) - 1;

  // ---- keyboard
  const onKeyDown = (e: KeyboardEvent<HTMLUListElement>) => {
    const el = (e.target as HTMLElement).closest<HTMLElement>("[role=treeitem]");
    const id = el?.dataset.nodeId;
    if (!id || (e.target as HTMLElement) !== el) return;
    const at = rows.findIndex((r) => r.node.id === id);
    const row = rows[at];
    if (!row) return;
    const go = (r?: Row) => { if (r) { e.preventDefault(); focusNext.current = r.node.id; onSelect(r.node.id); } };
    const hasKids = (row.node.children?.length ?? 0) > 0;
    if (e.altKey && !e.ctrlKey && !e.metaKey) {
      if (id !== selectedId) onSelect(id);
      const k = e.key;
      if (k === "ArrowUp" || k === "ArrowDown") { e.preventDefault(); move(k === "ArrowUp" ? -1 : 1); }
      else if (k === "ArrowRight") { e.preventDefault(); if (indentCheck.ok) doIndent(); else announce(indentCheck.reason ?? ""); }
      else if (k === "ArrowLeft") { e.preventDefault(); if (outdentCheck.ok) doOutdent(); else announce(outdentCheck.reason ?? ""); }
      return;
    }
    switch (e.key) {
      case "ArrowDown": go(rows[at + 1]); break;
      case "ArrowUp": go(rows[at - 1]); break;
      case "Home": go(rows[0]); break;
      case "End": go(rows[rows.length - 1]); break;
      case "ArrowRight":
        if (hasKids && collapsed.has(id)) { e.preventDefault(); setCollapsed((c) => { const n = new Set(c); n.delete(id); return n; }); }
        else if (hasKids) go(rows[at + 1]);
        break;
      case "ArrowLeft":
        if (hasKids && !collapsed.has(id)) { e.preventDefault(); setCollapsed((c) => new Set(c).add(id)); }
        else go(rows.find((r) => r.node.id === row.parentId));
        break;
      case "Enter": case " ": e.preventDefault(); onSelect(id); break;
      case "Delete": e.preventDefault(); requestDelete(row.node); break;
    }
  };

  const tabbableId = rows.some((r) => r.node.id === selNode.id) ? selNode.id : root.id;

  return (
    <div className="space-y-3">
      <p className="text-xs text-muted-foreground" id={`${uid}-help`}>
        Arrow keys move through the outline, Right and Left expand and collapse, Delete removes the selected item, and Alt with an arrow key moves it (up, down, indent, outdent).
      </p>
      <ul role="tree" aria-label={`Outline of ${screen.name}`} aria-describedby={`${uid}-help`} onKeyDown={onKeyDown} className="max-h-80 overflow-auto rounded-lg border p-1">
        {renderNodes()}
      </ul>

      <div className="space-y-2 rounded-lg border p-2.5" role="group" aria-label={`Actions for ${label(selNode)}`}>
        <p className="text-sm font-medium">Selected: {label(selNode)} <span className="font-normal text-muted-foreground">({selNode.id})</span></p>
        <div className="flex flex-wrap gap-1.5">
          <Button type="button" variant="outline" size="sm" disabled={!canUp} onClick={() => move(-1)}><ArrowUp aria-hidden /> Move up</Button>
          <Button type="button" variant="outline" size="sm" disabled={!canDown} onClick={() => move(1)}><ArrowDown aria-hidden /> Move down</Button>
          <Button type="button" variant="outline" size="sm" disabled={!indentCheck.ok} title={indentCheck.reason} onClick={doIndent}><IndentIncrease aria-hidden /> Indent</Button>
          <Button type="button" variant="outline" size="sm" disabled={!outdentCheck.ok} title={outdentCheck.reason} onClick={doOutdent}><IndentDecrease aria-hidden /> Outdent</Button>
          <Button type="button" variant="outline" size="sm" disabled={!dupCheck.ok} title={dupCheck.reason} onClick={doDuplicate}><Copy aria-hidden /> Duplicate</Button>
          <Button type="button" variant="outline" size="sm" disabled={!sel.parent} onClick={() => requestDelete(selNode)}><Trash2 aria-hidden /> Delete</Button>
        </div>
        {!indentCheck.ok && indentCheck.reason && <p className="text-xs text-muted-foreground">Indent: {indentCheck.reason}</p>}
        {!outdentCheck.ok && outdentCheck.reason && <p className="text-xs text-muted-foreground">Outdent: {outdentCheck.reason}</p>}
        <div className="grid gap-2 sm:grid-cols-2">
          <AddControl id={`${uid}-in`} label="Add inside the selected item" options={inside} value={insideType} onValue={setInsideType} onAdd={addInside}
            empty={`${label(selNode)} cannot hold anything else.`} />
          <AddControl id={`${uid}-after`} label="Add after the selected item" options={after} value={afterType} onValue={setAfterType} onAdd={addAfter}
            empty={sel.parent ? `Nothing more can be added next to ${label(selNode)}.` : "The top-level container has no siblings."} />
        </div>
      </div>

      <AlertDialog open={!!pendingDelete} onOpenChange={(o) => !o && setPendingDelete(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete {pendingDelete ? label(pendingDelete) : ""} and what is inside it?</AlertDialogTitle>
            <AlertDialogDescription>
              It contains {pendingDelete ? (pendingDelete.children?.length ?? 0) : 0} direct item(s), which are deleted too. Nothing is saved until you save the prototype.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction className="bg-destructive text-white hover:bg-destructive/90" onClick={() => { if (pendingDelete) doDelete(pendingDelete); setPendingDelete(null); }}>Delete</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );

  function renderNodes() {
    const item = (n: SpecNode, level: number, pos: number, size: number): ReactNode => {
      const kids = n.children ?? [];
      const open = !collapsed.has(n.id);
      const selected = n.id === selNode.id;
      const errs = errCount.get(n.id) ?? 0;
      const summary = nodeSummary(n);
      return (
        <li key={n.id} id={domId(n.id)} role="treeitem" data-node-id={n.id} aria-level={level} aria-setsize={size} aria-posinset={pos}
          aria-selected={selected} aria-expanded={kids.length ? open : undefined} tabIndex={n.id === tabbableId ? 0 : -1}
          aria-label={`${label(n)}${summary ? `: ${summary}` : ""}${errs ? `, ${errs} problem${errs === 1 ? "" : "s"}` : ""}${assumed?.has(n.id) ? ", assumed by the AI" : ""}`}
          className="list-none outline-none [&:focus-visible>.row]:ring-2 [&:focus-visible>.row]:ring-ring">
          <div className={cn("row flex items-center gap-1 rounded-md py-1 pr-2 text-sm", selected ? "bg-primary/10 font-medium text-primary" : "hover:bg-muted")}
            style={{ paddingLeft: `${(level - 1) * 14 + 4}px` }} onClick={() => onSelect(n.id)}>
            {kids.length > 0 ? (
              <button type="button" tabIndex={-1} aria-hidden className="grid size-5 place-items-center rounded hover:bg-muted"
                onClick={(e) => { e.stopPropagation(); setCollapsed((c) => { const s = new Set(c); if (s.has(n.id)) s.delete(n.id); else s.add(n.id); return s; }); }}>
                {open ? <ChevronDown className="size-3.5" /> : <ChevronRight className="size-3.5" />}
              </button>
            ) : <span className="size-5" aria-hidden />}
            <span className="truncate">{label(n)}</span>
            {summary && <span className="truncate text-xs font-normal text-muted-foreground">“{summary}”</span>}
            {assumed?.has(n.id) && <span className="shrink-0 rounded border border-amber-600/40 bg-amber-500/10 px-1 text-[10px] font-normal text-foreground" aria-hidden>assumed</span>}
            {errs > 0 && <span className="ml-auto inline-flex shrink-0 items-center gap-0.5 text-xs text-destructive" aria-hidden><AlertCircle className="size-3.5" />{errs}</span>}
          </div>
          {kids.length > 0 && open && (
            <ul role="group">{kids.map((c, i) => item(c, level + 1, i + 1, kids.length))}</ul>
          )}
        </li>
      );
    };
    return item(root, 1, 1, 1);
  }
}

function AddControl({ id, label, options, value, onValue, onAdd, empty }: {
  id: string; label: string; options: { type: string; label: string; category: string }[]; value: string;
  onValue: (v: string) => void; onAdd: () => void; empty: string;
}) {
  const cats = Array.from(new Set(options.map((o) => o.category)));
  return (
    <div className="space-y-1">
      <Label htmlFor={id}>{label}</Label>
      {options.length === 0 ? <p className="text-xs text-muted-foreground">{empty}</p> : (
        <div className="flex gap-1.5">
          <NativeSelect id={id} value={value} onChange={onValue}>
            <option value="">Choose…</option>
            {cats.map((c) => (
              <optgroup key={c} label={c.charAt(0).toUpperCase() + c.slice(1)}>
                {options.filter((o) => o.category === c).map((o) => <option key={o.type} value={o.type}>{o.label}</option>)}
              </optgroup>
            ))}
          </NativeSelect>
          <Button type="button" variant="outline" size="sm" disabled={!value} onClick={onAdd}><Plus aria-hidden /> Add</Button>
        </div>
      )}
    </div>
  );
}
