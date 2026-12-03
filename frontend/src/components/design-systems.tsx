"use client";
// Design systems (ADR 0017, slice 2a): paste Markdown, read it into a theme, preview it, then Keep or
// Discard. Nothing is stored until Keep. Saved design systems can be opened, renamed, re-read and deleted.
import { useMutation } from "@tanstack/react-query";
import { Loader2, Palette, Trash2 } from "lucide-react";
import { useEffect, useId, useState } from "react";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { EmptyState, QueryView, Section } from "@/components/common";
import { TokenPreview } from "@/components/design-system-preview";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api";
import {
  byteLength, kb, MAX_MARKDOWN_BYTES, previewDesignSystem, sizeProblem, useDeleteDesignSystem, useDesignSystem,
  useDesignSystems, useKeepDesignSystem, useUpdateDesignSystem, type Analysis, type DesignSystem,
} from "@/lib/design-system";

const NAME_MAX = 120;

/** Asks the browser to confirm leaving the page while `dirty` (text pasted but not kept). */
function useUnsavedWarning(dirty: boolean) {
  useEffect(() => {
    if (!dirty) return;
    const handler = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ""; };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [dirty]);
}

/**
 * Paste, read, preview, then Keep or Discard. Used for a new paste (with a name) and for editing the
 * Markdown of a saved design system (the saved name is unchanged here).
 */
function Reader({ mode, initialMarkdown = "", keepLabel, onKeep, keeping, onDiscard }: {
  mode: "new" | "edit"; initialMarkdown?: string; keepLabel: string; keeping: boolean;
  onKeep: (v: { name: string; markdown: string }) => Promise<unknown>; onDiscard?: () => void;
}) {
  const id = useId();
  const [name, setName] = useState("");
  const [markdown, setMarkdown] = useState(initialMarkdown);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [message, setMessage] = useState("");

  const read = useMutation({
    mutationFn: () => previewDesignSystem(markdown, name.trim()),
    onSuccess: (a) => {
      setAnalysis(a);
      setMessage(`Read complete: ${a.report.coverage.percent_stated}% of values were stated and ${a.report.warnings.length} warning${a.report.warnings.length === 1 ? "" : "s"} or notes. Nothing is saved yet.`);
    },
    onError: () => { setAnalysis(null); setMessage(""); },
  });

  const bytes = byteLength(markdown);
  const tooBig = sizeProblem(markdown);
  const empty = !markdown.trim();
  const dirty = mode === "new" ? !empty : markdown !== initialMarkdown;
  useUnsavedWarning(dirty);
  const needsName = mode === "new" && !name.trim();

  const reset = () => {
    setName(""); setMarkdown(initialMarkdown); setAnalysis(null); setMessage(""); read.reset();
  };
  const discard = () => { reset(); setMessage("Discarded. Nothing was saved."); onDiscard?.(); };
  const keep = async () => {
    if (!analysis) return;
    try {
      await onKeep({ name: name.trim(), markdown });
      reset(); setMessage("");
    } catch { /* the toast from the action explains; the paste is kept so nothing is lost */ }
  };

  return (
    <div className="space-y-3">
      {mode === "new" && (
        <div className="space-y-1.5">
          <Label htmlFor={`${id}-name`}>Name</Label>
          <Input id={`${id}-name`} value={name} maxLength={NAME_MAX} onChange={(e) => setName(e.target.value)} autoComplete="off"
            placeholder="For example: Acme brand system" className="max-w-md" />
        </div>
      )}
      <div className="space-y-1.5">
        <Label htmlFor={`${id}-md`}>{mode === "new" ? "Design system Markdown" : "Markdown"}</Label>
        <Textarea id={`${id}-md`} value={markdown} rows={12} spellCheck={false} className="font-mono text-xs"
          aria-describedby={`${id}-size`} aria-invalid={tooBig ? true : undefined}
          placeholder="Paste the Markdown your AI tool wrote: colours, fonts, type scale, spacing, components…"
          onChange={(e) => { setMarkdown(e.target.value); setAnalysis(null); setMessage(""); read.reset(); }} />
        <p id={`${id}-size`} className="text-xs text-muted-foreground">
          {kb(bytes)} KB of {kb(MAX_MARKDOWN_BYTES)} KB. The text is read on this computer and nothing is saved until you choose Keep.
        </p>
      </div>
      {tooBig && <p role="alert" className="text-sm text-destructive">{tooBig}</p>}
      {read.error && <p role="alert" className="text-sm text-destructive">{errorMessage(read.error)}</p>}
      <div className="flex flex-wrap items-center gap-2">
        <Button onClick={() => read.mutate()} disabled={empty || !!tooBig || read.isPending}>
          {read.isPending && <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden />}
          {mode === "new" ? "Read design system" : "Read changes"}
        </Button>
        {!analysis && (dirty || mode === "edit") && <Button variant="ghost" onClick={discard}>{mode === "new" ? "Clear" : "Cancel editing"}</Button>}
      </div>
      <p role="status" aria-live="polite" className="text-sm">{read.isPending ? "Reading…" : message}</p>

      {analysis && (
        <>
          <div className="sticky top-0 z-10 rounded-xl border bg-card p-3 shadow-sm">
            <p className="text-sm font-medium">Nothing is saved until you choose Keep.</p>
            <p className="mt-0.5 text-xs text-muted-foreground">Keep saves the Markdown and this theme. Discard clears the paste and stores nothing.</p>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <Button onClick={keep} disabled={keeping || needsName} aria-describedby={needsName ? `${id}-need-name` : undefined}>
                {keeping && <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden />}{keepLabel}
              </Button>
              <Button variant="outline" onClick={discard}>Discard</Button>
              {needsName && <span id={`${id}-need-name`} className="text-xs text-muted-foreground">Give it a name to keep it.</span>}
            </div>
          </div>
          <TokenPreview analysis={analysis} />
        </>
      )}
    </div>
  );
}

function NewDesignSystem({ onKept }: { onKept: (id: string) => void }) {
  const keep = useKeepDesignSystem();
  return (
    <Section title="Add a design system">
      <Reader mode="new" keepLabel="Keep" keeping={keep.isPending}
        onKeep={async (v) => { const saved = await keep.mutateAsync(v); onKept(saved.id); }} />
    </Section>
  );
}

function Detail({ id, onDeleted }: { id: string; onDeleted: () => void }) {
  const query = useDesignSystem(id);
  return <QueryView query={query} rows={6}>{(ds) => <DetailBody key={`${ds.id}-${ds.updated_at}`} ds={ds} onDeleted={onDeleted} />}</QueryView>;
}

function DeleteButton({ ds, onDeleted }: { ds: { id: string; name: string }; onDeleted: () => void }) {
  const del = useDeleteDesignSystem();
  return (
    <ConfirmDialog
      title={`Delete “${ds.name}”?`}
      confirmLabel="Delete design system"
      description={
        <>
          <p>This deletes the design system, its saved Markdown and its theme. It cannot be undone.</p>
          <p className="mt-2">Documents built from it keep a frozen copy of the theme they last used, so they are not changed or removed.</p>
        </>
      }
      onConfirm={() => del.mutate(ds.id, { onSuccess: onDeleted })}
      trigger={<Button variant="outline" size="sm" aria-label={`Delete ${ds.name}`}><Trash2 aria-hidden /> Delete</Button>}
    />
  );
}

function DetailBody({ ds, onDeleted }: { ds: DesignSystem; onDeleted: () => void }) {
  const update = useUpdateDesignSystem(ds.id);
  const [name, setName] = useState(ds.name);
  const [editing, setEditing] = useState(false);
  const nameId = useId();
  const nameChanged = name.trim() !== ds.name && name.trim() !== "";
  return (
    <Section title={`Saved: ${ds.name}`} actions={<DeleteButton ds={ds} onDeleted={onDeleted} />}>
      <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); if (nameChanged) update.mutate({ name: name.trim() }); }}>
        <div className="space-y-1.5">
          <Label htmlFor={nameId}>Name</Label>
          <Input id={nameId} value={name} maxLength={NAME_MAX} onChange={(e) => setName(e.target.value)} className="w-72 max-w-full" autoComplete="off" />
        </div>
        <Button type="submit" variant="outline" disabled={!nameChanged || update.isPending}>Rename</Button>
      </form>
      <div className="mt-4">
        {editing ? (
          <>
            <h3 className="mb-2 text-sm font-medium">Edit the Markdown</h3>
            <Reader mode="edit" initialMarkdown={ds.source_markdown} keepLabel="Save changes" keeping={update.isPending}
              onKeep={async (v) => { await update.mutateAsync({ markdown: v.markdown }); setEditing(false); }}
              onDiscard={() => setEditing(false)} />
          </>
        ) : (
          <>
            <Button variant="outline" size="sm" onClick={() => setEditing(true)}>Edit Markdown</Button>
            <div className="mt-4"><TokenPreview analysis={ds} /></div>
          </>
        )}
      </div>
    </Section>
  );
}

const when = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

function SavedList({ openId, onOpen }: { openId: string | null; onOpen: (id: string | null) => void }) {
  const list = useDesignSystems();
  return (
    <Section title="Saved design systems">
      <QueryView query={list} rows={3}>
        {(items) => items.length === 0 ? (
          <EmptyState icon={<Palette className="size-6" aria-hidden />} title="No design systems kept yet"
            description="Paste one above, read it, and choose Keep to save it here." />
        ) : (
          <ul className="divide-y">
            {items.map((d) => (
              <li key={d.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <div className="min-w-0">
                  <p className="font-medium">{d.name}</p>
                  <p className="text-xs text-muted-foreground">
                    {d.counts.stated} stated, {d.counts.default} default, {d.counts.warnings} warning{d.counts.warnings === 1 ? "" : "s"}
                    {d.counts.has_dark ? ", dark set" : ""} · updated {when(d.updated_at)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Button variant={openId === d.id ? "secondary" : "outline"} size="sm" aria-expanded={openId === d.id}
                    aria-label={`${openId === d.id ? "Close" : "Open"} ${d.name}`}
                    onClick={() => onOpen(openId === d.id ? null : d.id)}>
                    {openId === d.id ? "Close" : "Open"}
                  </Button>
                  <DeleteButton ds={d} onDeleted={() => openId === d.id && onOpen(null)} />
                </div>
              </li>
            ))}
          </ul>
        )}
      </QueryView>
    </Section>
  );
}

export function DesignSystems() {
  const [openId, setOpenId] = useState<string | null>(null);
  return (
    <div className="space-y-4">
      <NewDesignSystem onKept={setOpenId} />
      <SavedList openId={openId} onOpen={setOpenId} />
      {openId && <Detail id={openId} onDeleted={() => setOpenId(null)} />}
    </div>
  );
}
