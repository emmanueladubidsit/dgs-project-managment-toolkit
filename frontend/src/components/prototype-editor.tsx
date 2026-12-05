"use client";
// The Prototype builder editor (ADR 0017, slice 2b). The page spec lives in this component's state until the
// owner chooses Keep; a kept document shows "Save changes" and a dirty marker. Nothing here ever stores
// a document without a click, and spec text is only rendered as React text.
import { AlertCircle, ArrowLeft, Loader2, Save, Trash2 } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { Section } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ApiError } from "@/lib/api";
import {
  findIn, indexRegistry, mapNode, nodeAtPath, parseIssue, setScreenRoot, structureKey, useDebounced, useDeleteDocument, useKeepDocument,
  useReattach, useSaveDocument, validateSpec, type Issue, type ParsedIssue, type Registry, type Spec, type SpecNode,
} from "@/lib/design-document";
import { aiInfoOf, type AiInfo, type AiResult } from "@/lib/design-ai";
import { useDesignSystems } from "@/lib/design-system";
import { AiBanner, AiPanel } from "./prototype-ai";
import { ErrorText, NativeSelect } from "./prototype-fields";
import { ActionsEditor, JsonPanel, PropsForm, SettingsPanel } from "./prototype-inspector";
import { OutlineTree, ScreensPanel } from "./prototype-outline";
import { PreviewPanel } from "./prototype-preview";

export interface EditorInit {
  id: string | null; name: string; spec: Spec; designSystemId: string | null; designSystemName: string | null;
  detached: boolean; origin: string;
  /** Set when the spec came from the AI: what it assumed and the warnings; shown until the prototype is kept. */
  ai?: AiInfo;
}

/** Warns before the page is closed or an in-app link is followed while there are unsaved changes. */
export function useUnsavedGuard(dirty: boolean) {
  useEffect(() => {
    if (!dirty) return;
    const before = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ""; };
    const click = (e: MouseEvent) => {
      const a = (e.target as Element | null)?.closest?.("a[href]") as HTMLAnchorElement | null;
      if (!a || a.target === "_blank" || a.hasAttribute("download")) return;
      const url = new URL(a.href, window.location.href);
      if (url.origin !== window.location.origin || (url.pathname === window.location.pathname && url.search === window.location.search)) return;
      if (!window.confirm("You have unsaved changes to this prototype. Leave without saving?")) { e.preventDefault(); e.stopImmediatePropagation(); }
    };
    window.addEventListener("beforeunload", before);
    document.addEventListener("click", click, true);
    return () => { window.removeEventListener("beforeunload", before); document.removeEventListener("click", click, true); };
  }, [dirty]);
}

const stateKey = (name: string, spec: Spec, ds: string | null) => JSON.stringify([name, spec, ds]);

export function PrototypeEditor({ registry, init, onClose }: { registry: Registry; init: EditorInit; onClose: () => void }) {
  const uid = useId();
  const idx = useMemo(() => indexRegistry(registry), [registry]);
  const systems = useDesignSystems();
  const keep = useKeepDocument();
  const save = useSaveDocument(init.id ?? "none");
  const del = useDeleteDocument();
  const reattach = useReattach(init.id ?? "none");

  const [docId, setDocId] = useState<string | null>(init.id);
  const [name, setName] = useState(init.name);
  const [spec, setSpec] = useState<Spec>(init.spec);
  const [dsId, setDsId] = useState<string | null>(init.designSystemId);
  const [serverDsId, setServerDsId] = useState<string | null>(init.designSystemId); // what is stored
  const [detached, setDetached] = useState(init.detached);
  const [dsName, setDsName] = useState(init.designSystemName);
  const [baseline, setBaseline] = useState(() => stateKey(init.name, init.spec, init.designSystemId));
  const [screenIndex, setScreenIndex] = useState(0);
  const [selectedId, setSelectedId] = useState(init.spec.screens[0].root.id);
  const [status, setStatus] = useState("");
  const [wide, setWide] = useState(false);
  const [reattachTo, setReattachTo] = useState("");
  const [aiInfo, setAiInfo] = useState<AiInfo | null>(init.ai ?? null);
  const [undo, setUndo] = useState<{ spec: Spec; label: string } | null>(null);
  const [saveProblem, setSaveProblem] = useState("");
  const [validation, setValidation] = useState<{ structure: string; issues: Issue[] } | null>(null);
  const specRef = useRef(spec);
  useEffect(() => { specRef.current = spec; });

  const dirty = stateKey(name, spec, dsId) !== baseline;
  useUnsavedGuard(dirty);

  // ---- validation (debounced; nothing is stored)
  const specKey = useMemo(() => JSON.stringify(spec), [spec]);
  const debouncedKey = useDebounced(specKey, 600);
  useEffect(() => {
    let live = true;
    const s = JSON.parse(debouncedKey) as Spec;
    validateSpec(s).then((r) => { if (live) setValidation({ structure: structureKey(s), issues: r.errors }); }, () => { /* the preview reports connection problems */ });
    return () => { live = false; };
  }, [debouncedKey]);
  const checking = debouncedKey !== specKey;
  const structure = useMemo(() => structureKey(spec), [spec]);
  const issues: ParsedIssue[] = useMemo(
    () => (validation && validation.structure === structure ? validation.issues.map(parseIssue) : []),
    [validation, structure],
  );

  const safeIndex = Math.min(screenIndex, spec.screens.length - 1);
  const screen = spec.screens[safeIndex];
  const found = findIn(screen.root, selectedId) ?? findIn(screen.root, screen.root.id)!;
  const selected = found.node;
  const comp = idx.byType[selected.type];
  const ctx = { idx, spec, selfId: selected.id };
  const screenIssues = issues.filter((i) => i.screenIndex === safeIndex);
  const nodeIssues = screenIssues.filter((i) => i.nodePath && i.nodePath.length === found.path.length && i.nodePath.every((v, k) => v === found.path[k]));
  const known = new Set(comp?.props.map((p) => p.name));
  const nodeLevel = nodeIssues.filter((i) => !(i.rest.startsWith("props.") && known.has(i.rest.slice(6).split(/[.[]/)[0])) && !i.rest.startsWith("actions["));
  const actionIssues = nodeIssues.filter((i) => i.rest.startsWith("actions["));

  const announce = (m: string) => setStatus(m);
  const chooseScreen = (i: number) => { setScreenIndex(i); setSelectedId(""); }; // "" falls back to the screen's top-level container
  const updateSelected = (n: SpecNode) => setSpec(setScreenRoot(spec, screen.id, mapNode(screen.root, n.id, () => n)));
  const goTo = (i: ParsedIssue) => {
    if (i.screenIndex === null || !spec.screens[i.screenIndex]) return;
    setScreenIndex(i.screenIndex);
    const n = i.nodePath ? nodeAtPath(spec.screens[i.screenIndex].root, i.nodePath) : null;
    setSelectedId((n ?? spec.screens[i.screenIndex].root).id);
  };
  const where = (i: ParsedIssue) => {
    if (i.screenIndex === null) return "Document";
    const s = spec.screens[i.screenIndex];
    const n = s && i.nodePath ? nodeAtPath(s.root, i.nodePath) : null;
    return `${s?.name ?? "Screen"}${n ? ` › ${idx.byType[n.type]?.label ?? n.type} (${n.id})` : ""}`;
  };

  // ---- keep, save, discard
  const showDetails = (e: unknown) => {
    if (e instanceof ApiError && Array.isArray(e.details)) setValidation({ structure: structureKey(specRef.current), issues: e.details as Issue[] });
    // Whole-document picture limits have no single node to point at, so they are stated here as well as in the toast.
    if (e instanceof ApiError && ["document_images_too_large", "too_many_images", "image_in_other_document"].includes(e.code)) {
      setSaveProblem(e.code === "document_images_too_large"
        ? `${e.message} The pictures in one prototype can total at most 8 MB. Remove or replace a large picture and try again.`
        : e.code === "too_many_images" ? `${e.message} A prototype can use at most 20 different pictures.` : e.message);
    }
  };
  const adopt = (saved: { id: string; name: string; spec: Spec; design_system_id: string | null; design_system_name: string | null; detached: boolean }, sent: string) => {
    setDocId(saved.id);
    setDetached(saved.detached); setDsName(saved.design_system_name);
    setDsId(saved.design_system_id); setServerDsId(saved.design_system_id);
    setName(saved.name);
    if (JSON.stringify(specRef.current) === sent) setSpec(saved.spec);
    setBaseline(stateKey(saved.name, saved.spec, saved.design_system_id));
    setSaveProblem(""); setAiInfo(null); // once kept, it is the owner's prototype, no longer a draft awaiting review
  };
  const doKeep = async () => {
    const sent = JSON.stringify(spec);
    try { adopt(await keep.mutateAsync({ name: name.trim(), spec, design_system_id: dsId }), sent); setStatus("Kept. This prototype is now saved."); }
    catch (e) { showDetails(e); }
  };
  const doSave = async () => {
    const sent = JSON.stringify(spec);
    try {
      adopt(await save.mutateAsync({ name: name.trim(), spec, ...(dsId && dsId !== serverDsId ? { design_system_id: dsId } : {}) }), sent);
      setStatus("Changes saved.");
    } catch (e) { showDetails(e); }
  };
  const doReattach = async () => {
    if (!reattachTo || !docId) return;
    try {
      const r = await reattach.mutateAsync(reattachTo);
      setDetached(r.detached); setDsName(r.design_system_name); setDsId(r.design_system_id); setServerDsId(r.design_system_id);
      setBaseline((b) => { const [n, s] = JSON.parse(b) as [string, Spec, string | null]; return stateKey(n, s, r.design_system_id); });
      setStatus(`Re-attached to “${r.design_system_name}”.`);
    } catch { /* the toast explains */ }
  };
  const applyAi = (r: AiResult, kind: "draft" | "revise") => {
    setUndo({ spec, label: kind === "revise" ? "Undo revision" : "Undo draft" });
    setSpec(r.spec); setScreenIndex(0); setSelectedId(""); setAiInfo(aiInfoOf(r));
    setStatus(kind === "revise" ? "Revision applied in the editor. Not saved yet." : "Draft applied in the editor. Not saved yet.");
  };
  const undoAi = () => {
    if (!undo) return;
    setSpec(undo.spec); setScreenIndex(0); setSelectedId(""); setAiInfo(null); setUndo(null);
    setStatus("The previous layout was restored.");
  };
  const assumedNotes = aiInfo?.assumptions.filter((a) => a.node_id === selected.id) ?? [];
  const assumedIds = useMemo(() => new Set((aiInfo?.assumptions ?? []).map((a) => a.node_id).filter((v): v is string => !!v)), [aiInfo]);
  const leave = () => { if (!dirty || window.confirm("You have unsaved changes to this prototype. Leave without saving?")) onClose(); };
  const kept = docId !== null;
  const saving = keep.isPending || save.isPending;
  const nameBad = !name.trim();
  const dsList = systems.data ?? [];

  return (
    <div className="space-y-4">
      <div className="space-y-3 rounded-xl border bg-card p-3">
        <div className="flex flex-wrap items-end gap-3">
          <Button type="button" variant="ghost" size="sm" onClick={leave}><ArrowLeft aria-hidden /> All prototypes</Button>
          <div className="min-w-48 flex-1 space-y-1">
            <Label htmlFor={`${uid}-name`}>Prototype name <span className="font-normal text-muted-foreground">({name.length} / 120)</span></Label>
            <Input id={`${uid}-name`} value={name} maxLength={120} autoComplete="off" onChange={(e) => setName(e.target.value)} />
          </div>
          {!detached && (
            <div className="min-w-48 space-y-1">
              <Label htmlFor={`${uid}-ds`}>Design system</Label>
              <NativeSelect id={`${uid}-ds`} value={dsId ?? ""} onChange={(v) => setDsId(v || null)}>
                {(!kept || serverDsId === null) && <option value="">Built-in defaults</option>}
                {dsList.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </NativeSelect>
            </div>
          )}
          <div className="flex flex-wrap items-center gap-2">
            {kept ? (
              <>
                <Button type="button" onClick={doSave} disabled={!dirty || saving || nameBad}>
                  {save.isPending ? <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden /> : <Save aria-hidden />} Save changes
                </Button>
                <ConfirmDialog title={`Delete “${name || "this prototype"}”?`} confirmLabel="Delete prototype"
                  description={<p>This permanently deletes the saved prototype. It cannot be undone. Your design system is not affected.</p>}
                  onConfirm={() => del.mutate(docId!, { onSuccess: onClose })}
                  trigger={<Button type="button" variant="outline"><Trash2 aria-hidden /> Delete</Button>} />
              </>
            ) : (
              <>
                <Button type="button" onClick={doKeep} disabled={saving || nameBad}>
                  {keep.isPending ? <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden /> : <Save aria-hidden />} Keep
                </Button>
                <ConfirmDialog title="Discard this prototype?" confirmLabel="Discard" destructive
                  description={<p>Nothing has been stored. Discarding leaves the editor and your edits are lost.</p>}
                  onConfirm={onClose}
                  trigger={<Button type="button" variant="outline">Discard</Button>} />
              </>
            )}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
          <span className="font-medium" data-testid="save-state">
            {kept ? (dirty ? "● Unsaved changes" : "Saved") : "Not kept yet: nothing is stored until you choose Keep."}
          </span>
          {kept && dirty && <span className="text-muted-foreground">Leaving the page will ask first.</span>}
          {!kept && dirty && <span className="text-muted-foreground">Leaving the page will ask first.</span>}
          {nameBad && <span className="text-destructive">Give the prototype a name to save it.</span>}
          {kept && !detached && dsId !== null && <span className="text-muted-foreground">It can be switched to another design system, but not back to the built-in defaults.</span>}
        </div>
        {detached && (
          <div className="space-y-2 rounded-lg border border-dashed p-3" role="note">
            <p className="text-sm font-medium"><span className="rounded border px-1.5 py-0.5 text-xs">Detached</span> Its design system{dsName ? ` “${dsName}”` : ""} was deleted.</p>
            <p className="text-xs text-muted-foreground">The saved prototype keeps rendering with the frozen copy of that theme. You can attach it to another design system.</p>
            <div className="flex flex-wrap items-end gap-2">
              <div className="space-y-1">
                <Label htmlFor={`${uid}-re`}>Re-attach to</Label>
                <NativeSelect id={`${uid}-re`} value={reattachTo} onChange={setReattachTo} className="min-w-48">
                  <option value="">Choose a design system…</option>
                  {dsList.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </NativeSelect>
              </div>
              <Button type="button" variant="outline" size="sm" disabled={!reattachTo || reattach.isPending} onClick={doReattach}>Re-attach</Button>
              {dsList.length === 0 && <span className="text-xs text-muted-foreground">There is no design system to attach to yet.</span>}
            </div>
          </div>
        )}
        <p role="status" aria-live="polite" className="min-h-4 text-xs text-muted-foreground">{status}{checking ? " Checking…" : ""}</p>
      </div>

      {aiInfo && <AiBanner info={aiInfo} onDismiss={() => setAiInfo(null)} />}
      {saveProblem && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/5 p-2 text-sm text-destructive">{saveProblem}</p>}

      {issues.length > 0 && (
        <Section title={<span className="inline-flex items-center gap-1 text-destructive"><AlertCircle className="size-4" aria-hidden /> {issues.length} problem{issues.length === 1 ? "" : "s"} to fix</span>}>
          <ul className="max-h-40 space-y-1 overflow-auto text-sm">
            {issues.map((i, k) => (
              <li key={k} className="flex flex-wrap items-baseline gap-x-2">
                <span className="font-medium">{where(i)}:</span><span>{i.rest ? `${i.rest}: ` : ""}{i.message}</span>
                {i.screenIndex !== null && <Button type="button" variant="link" size="xs" onClick={() => goTo(i)}>Go to it</Button>}
              </li>
            ))}
          </ul>
        </Section>
      )}

      <div className={wide ? "space-y-4" : "grid gap-4 lg:grid-cols-2"}>
        <div className="min-w-0 space-y-4">
          <Section title="Screens"><ScreensPanel idx={idx} spec={spec} screenIndex={safeIndex} onScreenIndex={chooseScreen} onSpec={setSpec} issues={issues} announce={announce} /></Section>
          <Section title={`Outline of ${screen.name}`}>
            <OutlineTree idx={idx} spec={spec} screenIndex={safeIndex} selectedId={selected.id} onSelect={setSelectedId} onSpec={setSpec} issues={issues} announce={announce} assumed={assumedIds} />
          </Section>
          <Section title="Details">
            <Tabs defaultValue="props">
              <TabsList className="flex-wrap" aria-label="Details of the selected item">
                <TabsTrigger value="props">Properties</TabsTrigger>
                <TabsTrigger value="actions">Actions{actionIssues.length ? " ⚠" : ""}</TabsTrigger>
                <TabsTrigger value="doc">Document</TabsTrigger>
                <TabsTrigger value="json">JSON</TabsTrigger>
                <TabsTrigger value="ai">AI</TabsTrigger>
              </TabsList>
              <TabsContent value="props" className="space-y-3 pt-2">
                <p className="text-sm font-medium">{comp?.label ?? selected.type} <span className="font-normal text-muted-foreground">({selected.id})</span></p>
                <ErrorText issues={nodeLevel} />
                {assumedNotes.length > 0 && (
                  <p className="rounded-md border border-amber-600/40 bg-amber-500/10 p-2 text-xs" role="note">
                    <span className="font-medium">Assumed by the AI:</span> {assumedNotes.map((a) => a.note).join(" ")} Check this before relying on it.
                  </p>
                )}
                <PropsForm node={selected} ctx={ctx} issues={nodeIssues} onChange={updateSelected} />
              </TabsContent>
              <TabsContent value="actions" className="space-y-3 pt-2">
                <p className="text-sm font-medium">Actions of {comp?.label ?? selected.type} <span className="font-normal text-muted-foreground">({selected.id})</span></p>
                {comp && <ActionsEditor node={selected} comp={comp} ctx={ctx} issues={nodeIssues} onChange={updateSelected} />}
              </TabsContent>
              <TabsContent value="doc" className="pt-2"><SettingsPanel spec={spec} idx={idx} issues={issues} onChange={setSpec} /></TabsContent>
              <TabsContent value="json" className="pt-2">
                <JsonPanel spec={spec} idx={idx} onImport={(s) => { setSpec(s); setScreenIndex(0); setSelectedId(""); setStatus("Imported. Not saved yet."); }} />
              </TabsContent>
              <TabsContent value="ai" forceMount className="pt-2 data-[state=inactive]:hidden">
                <AiPanel spec={spec} designSystemId={detached ? null : dsId} systems={dsList} onUse={applyAi} undoLabel={undo?.label ?? null} onUndo={undoAi} />
              </TabsContent>
            </Tabs>
          </Section>
        </div>
        <div className={wide ? "min-w-0" : "min-w-0 lg:sticky lg:top-4 lg:self-start"}>
          <Section title="Preview">
            <PreviewPanel spec={spec} designSystemId={detached ? null : dsId} docId={docId} dirty={dirty} name={name} detached={detached}
              wide={wide} onToggleWide={() => setWide((w) => !w)} />
          </Section>
        </div>
      </div>
    </div>
  );
}
