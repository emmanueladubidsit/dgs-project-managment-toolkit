"use client";
// AI layout draft and revision for the Prototype builder (ADR 0017, section 5, slice 2c). The service is named
// before anything is sent; a result is only a draft, shown for review and never saved until the owner chooses Keep.
// Copy and paste mode is handled by the shared AI dialog (useAICall), exactly as in the other AI features.
import { Sparkles, Trash2, Undo2 } from "lucide-react";
import { useId, useState, type ReactNode } from "react";
import { useAICall } from "@/components/ai";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  aiInfoOf, aiProblem, destination, parsePins, useAiStatus, type AiInfo, type AiProblem, type AiResult, type AiStatus, type Pin,
} from "@/lib/design-ai";
import type { Spec } from "@/lib/design-document";
import type { DesignSystemSummary } from "@/lib/design-system";
import { cn } from "@/lib/utils";
import { NativeSelect } from "./prototype-fields";

const MAX_INSTRUCTIONS = 4000;

/** Runs one AI call, keeping the failure so it can be shown in place (with the validator's list for a refused layout). */
function useAiRun() {
  const ai = useAICall();
  const [error, setError] = useState<AiProblem | null>(null);
  const run = async (path: string, body: Record<string, unknown>) => {
    setError(null);
    return ai.call<AiResult>(path, body, { onError: (e) => setError(aiProblem(e)) });
  };
  return { run, busy: ai.busy, error, clear: () => setError(null) };
}

export function ServiceNote({ status, what }: { status: AiStatus | undefined; what: string }) {
  const d = destination(status, what);
  return (
    <p data-testid="ai-service" className={cn("rounded-md border p-2 text-sm", d.tone === "remote" && "border-amber-600/40 bg-amber-500/10", d.tone === "off" && "bg-muted/40 text-muted-foreground")}>
      {d.text}
    </p>
  );
}

export function ErrorBox({ error, onRetry, busy }: { error: AiProblem; onRetry: () => void; busy: boolean }) {
  return (
    <div role="alert" className="space-y-1.5 rounded-md border border-destructive/40 bg-destructive/5 p-2 text-sm">
      <p className="text-destructive">{error.message}</p>
      {error.problems.length > 0 && (
        <>
          <p className="text-xs font-medium">What was wrong (first {error.problems.length}):</p>
          <ul className="max-h-40 list-disc space-y-0.5 overflow-auto pl-5 text-xs">
            {error.problems.map((p, i) => <li key={i}><code className="break-all">{p.path}</code>: {p.message}</li>)}
          </ul>
        </>
      )}
      <Button type="button" variant="outline" size="sm" disabled={busy} onClick={onRetry}>Try again</Button>
    </div>
  );
}

// ---------------------------------------------------------------- draft
export function DraftDialog({ open, onOpenChange, systems, defaultDsId, defaultViewport, onResult }: {
  open: boolean; onOpenChange: (o: boolean) => void; systems: DesignSystemSummary[]; defaultDsId: string | null; defaultViewport: string;
  onResult: (r: AiResult, designSystemId: string | null) => void;
}) {
  const uid = useId();
  const status = useAiStatus();
  const { run, busy, error } = useAiRun();
  const [text, setText] = useState("");
  const [dsId, setDsId] = useState(defaultDsId ?? "");
  const [full, setFull] = useState(false);
  const [viewport, setViewport] = useState(["desktop", "tablet", "phone"].includes(defaultViewport) ? defaultViewport : "desktop");
  const ready = status.data?.available === true;
  const submit = async () => {
    const r = await run("/design-documents/draft", {
      instructions: text.trim(), ...(dsId ? { design_system_id: dsId } : {}), viewport, include_full_markdown: dsId ? full : false,
    });
    if (r) { onOpenChange(false); onResult(r, dsId || null); }
  };
  return (
    <Dialog open={open} onOpenChange={(o) => { if (!busy) onOpenChange(o); }}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>Draft layout with AI</DialogTitle>
          <DialogDescription>Describe the pages you want. The AI proposes a layout that opens in the editor for you to review. Nothing is saved until you choose Keep.</DialogDescription>
        </DialogHeader>
        <div className="space-y-3">
          <div className="space-y-1">
            <div className="flex items-baseline justify-between"><Label htmlFor={`${uid}-ins`}>What should it show?</Label>
              <span className={cn("text-xs tabular-nums", text.length > MAX_INSTRUCTIONS ? "font-medium text-destructive" : "text-muted-foreground")}>{text.length} / {MAX_INSTRUCTIONS}</span></div>
            <Textarea id={`${uid}-ins`} rows={5} value={text} maxLength={MAX_INSTRUCTIONS} onChange={(e) => setText(e.target.value)}
              placeholder="For example: a two-screen dashboard with a sales chart, a table of recent orders and a settings screen." />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <Label htmlFor={`${uid}-ds`}>Design system</Label>
              <NativeSelect id={`${uid}-ds`} value={dsId} onChange={(v) => { setDsId(v); if (!v) setFull(false); }}>
                <option value="">Built-in defaults</option>
                {systems.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </NativeSelect>
            </div>
            <div className="space-y-1">
              <Label htmlFor={`${uid}-vp`}>Screen size</Label>
              <NativeSelect id={`${uid}-vp`} value={viewport} onChange={setViewport}>
                {["desktop", "tablet", "phone"].map((v) => <option key={v} value={v}>{v}</option>)}
              </NativeSelect>
            </div>
          </div>
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1" checked={full} disabled={!dsId} onChange={(e) => setFull(e.target.checked)} />
            <span>Include the full design-system text (otherwise only a summary is sent)
              <span className="block text-xs text-muted-foreground">{dsId ? "The full text is longer and uses more of the AI service's allowance." : "Choose a design system to use this."}</span></span>
          </label>
          <ServiceNote status={status.data} what="your instructions and the design-system summary" />
          {error && <ErrorBox error={error} onRetry={submit} busy={busy} />}
        </div>
        <DialogFooter>
          <Button type="button" variant="outline" disabled={busy} onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button type="button" disabled={!ready || busy || !text.trim() || text.length > MAX_INSTRUCTIONS} onClick={submit}>
            <Sparkles aria-hidden /> {busy ? "Drafting…" : "Draft layout"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** The "AI draft — awaiting review" banner with what the AI says it assumed. Shown until the prototype is kept. */
export function AiBanner({ info, onDismiss }: { info: AiInfo; onDismiss: () => void }) {
  return (
    <div className="space-y-2 rounded-xl border border-primary/40 bg-primary/5 p-3" role="region" aria-label={info.label}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="inline-flex items-center gap-1.5 text-sm font-medium"><Sparkles className="size-4" aria-hidden /> {info.label}</p>
        <Button type="button" variant="ghost" size="xs" onClick={onDismiss}>Hide this note</Button>
      </div>
      <p className="text-xs text-muted-foreground">
        Written by an AI{info.service_label ? ` (${info.service_label})` : ""}. It is not saved until you choose Keep or Save changes. Check all wording, figures and behaviour: nothing here is confirmed.
      </p>
      {info.assumptions.length > 0 && (
        <div>
          <p className="text-xs font-medium">The AI says it assumed ({info.assumptions.length}). These components are marked “assumed” in the outline:</p>
          <ul className="mt-1 max-h-32 list-disc space-y-0.5 overflow-auto pl-5 text-xs">
            {info.assumptions.map((a, i) => <li key={i}>{a.node_id ? <><code>{a.node_id}</code>: </> : null}{a.note}</li>)}
          </ul>
        </div>
      )}
      {info.warnings.length > 0 && (
        <ul className="list-disc space-y-0.5 pl-5 text-xs" aria-label="Warnings about the AI result">{info.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- AI tab: draft button and revise
export function AiPanel({ spec, designSystemId, systems, onUse, undoLabel, onUndo }: {
  spec: Spec; designSystemId: string | null; systems: DesignSystemSummary[];
  onUse: (r: AiResult, kind: "draft" | "revise") => void; undoLabel: string | null; onUndo: () => void;
}) {
  const uid = useId();
  const status = useAiStatus();
  const { run, busy, error, clear } = useAiRun();
  const [drafting, setDrafting] = useState(false);
  const [notes, setNotes] = useState("");
  const [pins, setPins] = useState<Pin[]>([]);
  const [paste, setPaste] = useState("");
  const [pasteProblem, setPasteProblem] = useState("");
  const [pending, setPending] = useState<{ kind: "draft" | "revise"; result: AiResult } | null>(null);

  const withText = pins.filter((p) => (p.text ?? "").trim()).length;
  const canRevise = status.data?.available === true && !busy && (notes.trim().length > 0 || withText > 0) && notes.length <= MAX_INSTRUCTIONS;
  const importPins = () => {
    const r = parsePins(paste);
    if ("problem" in r) { setPasteProblem(r.problem); return; }
    const merged = [...pins, ...r.pins];
    if (merged.length > 100) { setPasteProblem("That would be more than 100 pins in total. Remove some first."); return; }
    setPins(merged); setPaste(""); setPasteProblem("");
  };
  const revise = async () => {
    setPending(null);
    const r = await run("/design-documents/revise", {
      spec, ...(pins.length ? { pins: { pins } } : {}), ...(notes.trim() ? { instructions: notes.trim() } : {}),
      ...(designSystemId ? { design_system_id: designSystemId } : {}),
    });
    if (r) setPending({ kind: "revise", result: r });
  };
  const use = () => {
    if (!pending) return;
    onUse(pending.result, pending.kind);
    if (pending.kind === "revise") { setNotes(""); setPins([]); }
    setPending(null);
  };

  return (
    <div className="space-y-5">
      <section aria-labelledby={`${uid}-d`} className="space-y-2">
        <h3 id={`${uid}-d`} className="text-sm font-medium">Draft a new layout</h3>
        <p className="text-xs text-muted-foreground">Ask the AI for a first layout. You will review it before it replaces what is in the editor.</p>
        <Button type="button" variant="outline" size="sm" onClick={() => setDrafting(true)}><Sparkles aria-hidden /> Draft layout with AI</Button>
      </section>
      <section aria-labelledby={`${uid}-r`} className="space-y-3">
        <h3 id={`${uid}-r`} className="text-sm font-medium">Revise with AI</h3>
        <p className="text-xs text-muted-foreground">Tell the AI what to change in the current layout. It returns a revised copy for you to review, with a summary of what changed.</p>
        <div className="space-y-1">
          <div className="flex items-baseline justify-between"><Label htmlFor={`${uid}-notes`}>Notes for the AI</Label>
            <span className="text-xs tabular-nums text-muted-foreground">{notes.length} / {MAX_INSTRUCTIONS}</span></div>
          <Textarea id={`${uid}-notes`} rows={3} value={notes} maxLength={MAX_INSTRUCTIONS} onChange={(e) => setNotes(e.target.value)}
            placeholder="For example: make the table the first thing on the Orders screen and shorten the headings." />
        </div>
        <fieldset className="space-y-2 rounded-lg border p-2.5">
          <legend className="px-1 text-sm font-medium">Import feedback pins <span className="font-normal text-muted-foreground">({pins.length})</span></legend>
          <p className="text-xs text-muted-foreground">
            To collect pins: in the preview, open Prototype controls → Feedback, click elements and write a comment on each, then choose Copy feedback. Paste what it copied here.
          </p>
          <Label htmlFor={`${uid}-paste`} className="sr-only">Feedback JSON</Label>
          <Textarea id={`${uid}-paste`} rows={4} spellCheck={false} className="font-mono text-xs" value={paste} placeholder='{"version": 1, "pins": [ … ]}'
            onChange={(e) => { setPaste(e.target.value); setPasteProblem(""); }} />
          <Button type="button" variant="outline" size="sm" disabled={!paste.trim()} onClick={importPins}>Add these pins</Button>
          {pasteProblem && <p role="alert" className="text-xs text-destructive">{pasteProblem}</p>}
          {pins.length > 0 && (
            <ul className="space-y-1" aria-label="Imported pins">
              {pins.map((p, i) => (
                <li key={i} className="flex items-start justify-between gap-2 rounded border p-1.5 text-xs">
                  <span className="min-w-0"><span className="font-medium">{p.n != null ? `Pin ${p.n}` : `Pin ${i + 1}`}</span>
                    {" · "}{p.screen ?? "no screen"}{p.node_id ? ` › ${p.node_type ? `${p.node_type} ` : ""}${p.node_id}` : ""}<br />
                    {(p.text ?? "").trim() ? <span className="break-words">{p.text}</span> : <span className="text-muted-foreground">No comment, so this pin is ignored.</span>}</span>
                  <Button type="button" variant="ghost" size="icon-sm" aria-label={`Remove pin ${p.n ?? i + 1}`} onClick={() => setPins(pins.filter((_, k) => k !== i))}><Trash2 aria-hidden /></Button>
                </li>
              ))}
            </ul>
          )}
        </fieldset>
        <ServiceNote status={status.data} what="the page spec, your notes and the pins" />
        {error && <ErrorBox error={error} onRetry={revise} busy={busy} />}
        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" size="sm" disabled={!canRevise} onClick={revise}><Sparkles aria-hidden /> {busy ? "Revising…" : "Revise with AI"}</Button>
          {undoLabel && <Button type="button" variant="outline" size="sm" onClick={onUndo}><Undo2 aria-hidden /> {undoLabel}</Button>}
        </div>
        {!notes.trim() && withText === 0 && <p className="text-xs text-muted-foreground">Write some notes or import pins that have comments to enable this.</p>}
      </section>
      {pending && <PendingResult kind={pending.kind} r={pending.result} onUse={use} onDiscard={() => setPending(null)} />}
      {drafting && (
        <DraftDialog open onOpenChange={(o) => { if (!o) setDrafting(false); }} systems={systems} defaultDsId={designSystemId}
          defaultViewport={String(spec.settings?.viewport ?? "desktop")} onResult={(r) => { clear(); setPending({ kind: "draft", result: r }); }} />
      )}
    </div>
  );
}

function PendingResult({ kind, r, onUse, onDiscard }: { kind: "draft" | "revise"; r: AiResult; onUse: () => void; onDiscard: () => void }): ReactNode {
  const c = r.changes;
  return (
    <section className="space-y-2 rounded-lg border border-primary/40 bg-primary/5 p-3" aria-label={kind === "revise" ? "Proposed revision" : "Proposed draft"}>
      <p className="text-sm font-medium">{r.label}</p>
      {kind === "draft" && <p className="text-xs">This draft replaces the layout now in the editor. You can undo that once.</p>}
      {c && (
        <div className="text-sm">
          <p>{c.added} added, {c.removed} removed, {c.changed} changed.</p>
          {c.descriptions.length > 0 && <ul className="mt-1 max-h-40 list-disc space-y-0.5 overflow-auto pl-5 text-xs">{c.descriptions.slice(0, 20).map((d, i) => <li key={i}>{d}</li>)}</ul>}
          {c.truncated && <p className="text-xs text-muted-foreground">There are more changes than are listed here.</p>}
        </div>
      )}
      {r.warnings.length > 0 && <ul className="list-disc space-y-0.5 pl-5 text-xs">{r.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>}
      <div className="flex flex-wrap gap-2">
        <Button type="button" size="sm" onClick={onUse}>{kind === "revise" ? "Use this revision" : "Use this draft"}</Button>
        <Button type="button" variant="outline" size="sm" onClick={onDiscard}>Discard</Button>
      </div>
      <p className="text-xs text-muted-foreground">Using it changes the editor only. Nothing is saved until you choose Keep or Save changes.</p>
    </section>
  );
}

export { aiInfoOf };
