"use client";
// Prototype builder (ADR 0017, slice 2b): start from a starter or a blank page, edit in the outline editor, preview in
// a sandbox, then Keep or Discard. Saved prototypes can be opened, duplicated and deleted at any time.
import { Copy, LayoutTemplate, Loader2, Sparkles, Trash2 } from "lucide-react";
import { useId, useState } from "react";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { EmptyState, ErrorState, QueryView, Section } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { api, errorMessage } from "@/lib/api";
import {
  blankSpec, fetchStarter, useDeleteDocument, useDocuments, useDuplicateDocument, useRegistry, useStarters,
  type DesignDocument, type DocumentSummary,
} from "@/lib/design-document";
import { aiInfoOf, type AiResult } from "@/lib/design-ai";
import { useDesignSystems } from "@/lib/design-system";
import { DraftDialog } from "./prototype-ai";
import { TidyPictures } from "./prototype-image";
import { PrototypeEditor, type EditorInit } from "./prototype-editor";
import { NativeSelect } from "./prototype-fields";

const when = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

function DocumentRow({ d, onOpen, opening }: { d: DocumentSummary; onOpen: (id: string) => void; opening: boolean }) {
  const del = useDeleteDocument();
  const dup = useDuplicateDocument();
  return (
    <li className="space-y-1 py-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="flex flex-wrap items-center gap-1.5 font-medium">
            <span className="truncate">{d.name}</span>
            {d.detached && <span className="rounded border border-amber-600/40 bg-amber-500/10 px-1.5 py-0.5 text-xs font-normal">Detached</span>}
            {d.uses_defaults && <span className="rounded border px-1.5 py-0.5 text-xs font-normal text-muted-foreground">Uses defaults</span>}
          </p>
          <p className="text-xs text-muted-foreground">
            {d.screens} screen{d.screens === 1 ? "" : "s"}, {d.components} component{d.components === 1 ? "" : "s"}
            {d.design_system_name && !d.detached ? ` · design system: ${d.design_system_name}` : ""} · updated {when(d.updated_at)}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" aria-label={`Open ${d.name}`} disabled={opening} onClick={() => onOpen(d.id)}>
            {opening && <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden />} Open
          </Button>
          <Button variant="outline" size="sm" aria-label={`Duplicate ${d.name}`} disabled={dup.isPending} onClick={() => dup.mutate(d.id)}><Copy aria-hidden /> Duplicate</Button>
          <ConfirmDialog title={`Delete “${d.name}”?`} confirmLabel="Delete prototype"
            description={<p>This permanently deletes the saved prototype and its page spec. It cannot be undone. {d.design_system_name && !d.detached ? "Its design system is not affected." : ""}</p>}
            onConfirm={() => del.mutate(d.id)}
            trigger={<Button variant="outline" size="sm" aria-label={`Delete ${d.name}`}><Trash2 aria-hidden /> Delete</Button>} />
        </div>
      </div>
      {d.detached && (
        <p className="text-xs text-muted-foreground">
          Its design system{d.design_system_name ? ` “${d.design_system_name}”` : ""} was deleted, so it uses the frozen theme it last had. Open it to re-attach it to another design system.
        </p>
      )}
    </li>
  );
}

export function Prototypes() {
  const uid = useId();
  const registry = useRegistry();
  const starters = useStarters();
  const docs = useDocuments();
  const systems = useDesignSystems();
  const [dsChoice, setDsChoice] = useState("");
  const [editing, setEditing] = useState<{ key: number; init: EditorInit } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [problem, setProblem] = useState("");
  const [drafting, setDrafting] = useState(false);

  const begin = (init: EditorInit) => setEditing((e) => ({ key: (e?.key ?? 0) + 1, init }));
  const fresh = (name: string, spec: EditorInit["spec"], origin: string) =>
    begin({ id: null, name, spec, designSystemId: dsChoice || null, designSystemName: null, detached: false, origin });

  const startFrom = async (id: string) => {
    setBusy(`starter:${id}`); setProblem("");
    try { const s = await fetchStarter(id); fresh(s.name, s.spec, `starter:${id}`); }
    catch (e) { setProblem(errorMessage(e)); } finally { setBusy(null); }
  };
  const fromDraft = (r: AiResult, designSystemId: string | null) =>
    begin({ id: null, name: (r.spec.title || "AI draft").slice(0, 120), spec: r.spec, designSystemId, designSystemName: null, detached: false, origin: "ai-draft", ai: aiInfoOf(r) });
  const open = async (id: string) => {
    setBusy(`doc:${id}`); setProblem("");
    try {
      const d = await api<DesignDocument>(`/design-documents/${id}`);
      begin({ id: d.id, name: d.name, spec: d.spec, designSystemId: d.design_system_id, designSystemName: d.design_system_name, detached: d.detached, origin: "saved" });
    } catch (e) { setProblem(errorMessage(e)); } finally { setBusy(null); }
  };

  if (editing) {
    return (
      <QueryView query={registry} rows={6}>
        {(reg) => <PrototypeEditor key={editing.key} registry={reg} init={editing.init} onClose={() => setEditing(null)} />}
      </QueryView>
    );
  }

  return (
    <div className="space-y-4">
      <Section title="Start a prototype">
        <div className="mb-4 max-w-sm space-y-1">
          <Label htmlFor={`${uid}-ds`}>Design system to use</Label>
          <NativeSelect id={`${uid}-ds`} value={dsChoice} onChange={setDsChoice}>
            <option value="">Built-in defaults</option>
            {(systems.data ?? []).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </NativeSelect>
          <p className="text-xs text-muted-foreground">You can change it in the editor. Nothing is stored until you choose Keep.</p>
        </div>
        <div className="mb-4 space-y-1">
          <Button type="button" variant="outline" size="sm" onClick={() => setDrafting(true)}><Sparkles aria-hidden /> Draft layout with AI</Button>
          <p className="text-xs text-muted-foreground">Describe the pages you want and review the AI&apos;s draft in the editor. It is not saved until you choose Keep.</p>
        </div>
        {drafting && (
          <DraftDialog open onOpenChange={(o) => { if (!o) setDrafting(false); }} systems={systems.data ?? []} defaultDsId={dsChoice || null}
            defaultViewport="desktop" onResult={fromDraft} />
        )}
        {problem && <p role="alert" className="mb-2 text-sm text-destructive">{problem}</p>}
        <QueryView query={starters} rows={2}>
          {(list) => (
            <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3" aria-label="Starters">
              <li className="flex flex-col justify-between gap-2 rounded-lg border border-dashed p-3">
                <div><p className="font-medium">Blank</p><p className="text-sm text-muted-foreground">One empty screen with a heading. Add components from the outline.</p></div>
                <Button size="sm" variant="outline" className="self-start" onClick={() => fresh("Untitled prototype", blankSpec(), "blank")}>New blank prototype</Button>
              </li>
              {list.map((s) => (
                <li key={s.id} className="flex flex-col justify-between gap-2 rounded-lg border p-3">
                  <div>
                    <p className="font-medium">{s.name}</p>
                    <p className="text-sm text-muted-foreground">{s.description}</p>
                    <p className="mt-1 text-xs text-muted-foreground">{s.screens} screen{s.screens === 1 ? "" : "s"}, {s.components.length} kinds of component</p>
                  </div>
                  <Button size="sm" variant="outline" className="self-start" disabled={busy !== null} aria-label={`New from starter: ${s.name}`} onClick={() => startFrom(s.id)}>
                    {busy === `starter:${s.id}` && <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden />} New from starter
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </QueryView>
        {registry.error && <div className="mt-3"><ErrorState error={registry.error} onRetry={() => registry.refetch()} /></div>}
      </Section>

      <Section title="Saved prototypes">
        <QueryView query={docs} rows={3}>
          {(items) => items.length === 0 ? (
            <EmptyState icon={<LayoutTemplate className="size-6" aria-hidden />} title="No prototypes kept yet"
              description="Start from a starter or a blank page above, edit it, and choose Keep to save it here." />
          ) : (
            <ul className="divide-y">{items.map((d) => <DocumentRow key={d.id} d={d} onOpen={open} opening={busy === `doc:${d.id}`} />)}</ul>
          )}
        </QueryView>
        <div className="mt-4"><TidyPictures /></div>
      </Section>
    </div>
  );
}
