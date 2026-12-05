"use client";
// Live preview of the prototype in a sandboxed iframe, plus downloads. The generated HTML contains one
// fixed script; it runs only inside `sandbox="allow-scripts"` (no same-origin, forms, popups or top
// navigation), so it cannot reach the workspace or its API. It is never opened in a tab, because a tab
// would lose the sandbox.
import { Download, Loader2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/lib/api";
import { previewSpec, renderUrl, safeFilename, useDebounced, type Spec } from "@/lib/design-document";
import { cn } from "@/lib/utils";
import { WordDownload } from "./prototype-word";

export const PRESETS = [
  { id: "desktop", label: "Desktop", width: 1280 },
  { id: "tablet", label: "Tablet", width: 768 },
  { id: "phone", label: "Phone", width: 390 },
] as const;

interface Result { key: string; html: string | null; warnings: string[]; error: string | null }

export function downloadText(filename: string, html: string) {
  const url = URL.createObjectURL(new Blob([html], { type: "text/html;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.rel = "noopener";
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function PreviewPanel({ spec, designSystemId, docId, dirty, name, detached, wide, onToggleWide }: {
  spec: Spec; designSystemId: string | null; docId: string | null; dirty: boolean; name: string; detached: boolean;
  wide: boolean; onToggleWide: () => void;
}) {
  const initial = (spec.settings?.viewport as string | undefined) ?? "desktop";
  const [preset, setPreset] = useState<string>(PRESETS.some((p) => p.id === initial) ? initial : "desktop");
  const key = useMemo(() => JSON.stringify([spec, designSystemId]), [spec, designSystemId]);
  const debounced = useDebounced(key, 600);
  const [result, setResult] = useState<Result | null>(null);
  const [last, setLast] = useState<{ html: string; warnings: string[] } | null>(null);

  useEffect(() => {
    let live = true;
    const [s, ds] = JSON.parse(debounced) as [Spec, string | null];
    previewSpec(s, ds).then(
      (r) => { if (live) { setResult({ key: debounced, html: r.html, warnings: r.warnings, error: null }); setLast({ html: r.html, warnings: r.warnings }); } },
      (e) => { if (live) setResult({ key: debounced, html: null, warnings: [], error: errorMessage(e) }); },
    );
    return () => { live = false; };
  }, [debounced]);

  const pending = result?.key !== debounced || debounced !== key;
  const current = result?.key === key ? result : null;
  const html = current?.html ?? last?.html ?? null;
  const showingOld = !!html && (!current || current.error !== null);
  const warnings = current?.html ? current.warnings : last?.warnings ?? [];
  const width = PRESETS.find((p) => p.id === preset)?.width ?? 1280;
  const saved = docId !== null && !dirty;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div role="group" aria-label="Preview width" className="flex gap-1">
          {PRESETS.map((p) => (
            <Button key={p.id} type="button" size="sm" variant={preset === p.id ? "secondary" : "outline"} aria-pressed={preset === p.id} onClick={() => setPreset(p.id)}>
              {p.label} <span className="text-xs text-muted-foreground">{p.width}</span>
            </Button>
          ))}
        </div>
        <Button type="button" size="sm" variant="ghost" aria-pressed={wide} onClick={onToggleWide}>{wide ? "Side-by-side layout" : "Wide preview"}</Button>
      </div>
      <p role="status" aria-live="polite" className="min-h-5 text-xs text-muted-foreground">
        {pending ? <span className="inline-flex items-center gap-1"><Loader2 className="size-3 animate-spin motion-reduce:animate-none" aria-hidden /> Updating the preview…</span>
          : current?.error ? "The preview could not be updated." : "Preview is up to date. Nothing is stored by previewing."}
      </p>
      {current?.error && (
        <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/5 p-2 text-sm text-destructive">
          {current.error}{showingOld ? " The preview below is the last version that worked." : ""}
        </p>
      )}
      {detached && (
        <p className="rounded-md border bg-muted/40 p-2 text-xs">
          This prototype is detached from its design system. The preview uses the built-in defaults; the downloaded file of a saved prototype uses its frozen theme.
        </p>
      )}
      <div className="overflow-x-auto rounded-lg border bg-muted/30 p-2">
        {html ? (
          <iframe title={`Preview of ${spec.title || "the prototype"} (${preset}, ${width} pixels wide)`} sandbox="allow-scripts" srcDoc={html}
            style={{ width, maxWidth: "100%" }} className={cn("mx-auto block rounded bg-white", wide ? "h-[75vh]" : "h-[65vh]", "min-h-[420px]")} />
        ) : (
          <p className="p-6 text-center text-sm text-muted-foreground">{current?.error ? "Fix the problems listed to see a preview." : "Preparing the preview…"}</p>
        )}
      </div>
      {warnings.length > 0 && (
        <div className="rounded-md border p-2">
          <p className="text-sm font-medium">Preview notes</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 text-xs">{warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-2">
        {saved ? (
          <Button asChild variant="outline" size="sm"><a href={renderUrl(docId!)} download><Download aria-hidden /> Download HTML</a></Button>
        ) : (
          <Button type="button" variant="outline" size="sm" disabled={!html || showingOld} onClick={() => html && downloadText(safeFilename(name), html)}>
            <Download aria-hidden /> Download HTML
          </Button>
        )}
      </div>
      <WordDownload source={{ docId, saved, spec, designSystemId }} name={name} detached={detached} />
      <p className="text-xs text-muted-foreground">
        To gather comments: in the preview open Prototype controls → Feedback, click elements, then Copy feedback. Paste it into “Revise with AI” (the AI tab under Details) to have the AI apply it.
        Feedback mode adds pins instead of running actions, and pins stay in the preview only.
      </p>
      <p className="text-xs text-muted-foreground">
        {saved ? "Downloads the saved prototype." : docId ? "You have unsaved changes, so this downloads the current edits (not yet saved)." : "This prototype is not kept yet; the download is made from the current edits."}
        {" "}The file is self-contained and interactive. Open it in a browser from your computer. There is deliberately no “open in new tab” here, because that would lose the preview’s sandbox.
      </p>
    </div>
  );
}
