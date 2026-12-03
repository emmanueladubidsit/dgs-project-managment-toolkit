"use client";
// Image to prompt (ADR 0016): add an image, read its text, add your thoughts, build and copy a prompt.
// Nothing is stored; the page warns before it is left with unsaved text.
import { useMutation } from "@tanstack/react-query";
import { Copy, ImagePlus, Loader2, Sparkles } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useAICall } from "@/components/ai";
import { ErrorState, LoadingState } from "@/components/common";
import { EnginePicker, LineConfidence, PrivacyNote, SecretWarning } from "@/components/image-prompt-parts";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api";
import {
  ACCEPT_ATTR, buildPrompt, copyText, extractImage, formatBytes, imageProblem, useImagePromptStatus, useImagePromptTemplates,
  type Engine, type ExtractResult, type RefineResult, type SecretHit,
} from "@/lib/image-prompt";

const AI_DRAFT_LABEL = "AI draft — awaiting review";

/** Returns the first image file on a clipboard or drop payload, if any. */
export function imageFromTransfer(data: DataTransfer | null): File | null {
  if (!data) return null;
  for (const f of Array.from(data.files ?? [])) if (f.type.startsWith("image/")) return f;
  for (const item of Array.from(data.items ?? [])) {
    if (item.kind === "file" && item.type.startsWith("image/")) return item.getAsFile();
  }
  return null;
}

export function ImagePrompt() {
  const status = useImagePromptStatus();
  const templates = useImagePromptTemplates();
  const refine = useAICall();

  const [file, setFile] = useState<File | null>(null);
  const [fileProblem, setFileProblem] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [engine, setEngine] = useState<Engine>("local");
  const [confirmRemote, setConfirmRemote] = useState(false);
  const [describe, setDescribe] = useState(false);
  const [result, setResult] = useState<ExtractResult | null>(null);
  const [text, setText] = useState("");
  const [chosenTemplate, setTemplateId] = useState("");
  const templateId = chosenTemplate || templates.data?.[0]?.id || "";
  const [thoughts, setThoughts] = useState("");
  const [reminder, setReminder] = useState(true);
  const [prompt, setPrompt] = useState("");
  const [buildHits, setBuildHits] = useState<SecretHit[]>([]);
  const [draft, setDraft] = useState<RefineResult | null>(null);
  const [copied, setCopied] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  const remote = status.data?.ai_vision.locality === "remote";
  const needsTick = engine === "ai_vision" && remote;

  const chooseFile = useCallback((f: File) => {
    const problem = imageProblem(f);
    setFileProblem(problem);
    if (problem) return;
    setFile(f);
    setResult(null); setText(""); setPrompt(""); setDraft(null); setBuildHits([]); setCopied("");
    setConfirmRemote(false);
  }, []);

  // The preview URL lives only in this tab and is released when the image changes.
  const previewUrl = useMemo(() => (file && typeof URL.createObjectURL === "function" ? URL.createObjectURL(file) : null), [file]);
  useEffect(() => () => { if (previewUrl) URL.revokeObjectURL(previewUrl); }, [previewUrl]);

  // Paste anywhere on the page: only an image on the clipboard is taken; ordinary text pastes are untouched.
  useEffect(() => {
    const onPaste = (e: ClipboardEvent) => {
      const f = imageFromTransfer(e.clipboardData);
      if (f) { e.preventDefault(); chooseFile(f); }
    };
    document.addEventListener("paste", onPaste);
    return () => document.removeEventListener("paste", onPaste);
  }, [chooseFile]);

  // Nothing is saved, so warn before the page is closed with work on it.
  const unsaved = !!(text.trim() || thoughts.trim() || prompt.trim());
  useEffect(() => {
    if (!unsaved) return;
    const warn = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [unsaved]);

  const extract = useMutation({
    mutationFn: () => extractImage(file!, engine, confirmRemote, describe),
    onSuccess: (r) => { setResult(r); setText(r.text); setPrompt(""); setDraft(null); setBuildHits([]); },
  });
  const build = useMutation({
    mutationFn: () => buildPrompt({
      template_id: templateId, extracted_text: text, thoughts,
      description: result?.description ?? null, attach_reminder: reminder,
    }),
    onSuccess: (r) => { setPrompt(r.prompt); setBuildHits(r.secret_hits); setDraft(null); setCopied(""); },
  });

  const onCopy = async () => {
    const ok = await copyText(prompt);
    setCopied(ok ? "Prompt copied to the clipboard." : "Copy was blocked. Select the prompt text and copy it yourself.");
  };
  const onRefine = async () => {
    const r = await refine.call<RefineResult>("/image-prompt/refine", { prompt });
    if (r) setDraft(r);
  };

  if (status.isLoading) return <LoadingState rows={3} />;
  if (status.error || !status.data) return <ErrorState error={status.error} onRetry={() => status.refetch()} />;

  const canExtract = !!file && !extract.isPending && (engine === "local" ? status.data.local_ocr : status.data.ai_vision.available)
    && (!needsTick || confirmRemote);
  // The same place can be reported by the extraction and again by the build; show each once.
  const secretHits = [...(result?.secret_hits ?? []), ...buildHits].filter(
    (h, i, all) => all.findIndex((o) => o.line === h.line && o.type === h.type) === i,
  );

  return (
    <div className="space-y-6">
      <PrivacyNote />

      <section aria-labelledby="ip-add" className="space-y-3 rounded-xl border p-4">
        <h2 id="ip-add" className="text-sm font-semibold">1. Add an image</h2>
        <button type="button" onClick={() => inputRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); const f = e.dataTransfer.files?.[0]; if (f) chooseFile(f); }}
          className={`flex w-full flex-col items-center gap-1 rounded-xl border-2 border-dashed p-6 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring motion-safe:transition-colors ${dragging ? "border-primary bg-primary/10" : "hover:bg-muted/50"}`}>
          <ImagePlus className="size-6" aria-hidden />
          <span className="font-medium">Drop an image here, or press to choose a file</span>
          <span className="text-muted-foreground">You can also paste an image with Ctrl+V (Cmd+V on a Mac). PNG, JPEG, WebP, GIF or BMP, up to 10 MB.</span>
        </button>
        <input ref={inputRef} type="file" accept={ACCEPT_ATTR} className="sr-only" tabIndex={-1} aria-label="Choose an image file" data-testid="file-input"
          onChange={(e) => { const f = e.target.files?.[0]; if (f) chooseFile(f); e.target.value = ""; }} />
        {fileProblem && <p role="alert" className="text-sm font-medium text-destructive">{fileProblem}</p>}
        {file && (
          <div className="flex items-start gap-3">
            {previewUrl && (
              // eslint-disable-next-line @next/next/no-img-element -- a local blob preview; next/image cannot optimise it
              <img src={previewUrl} alt="Preview of the chosen image" className="max-h-40 max-w-xs rounded-lg border object-contain" />
            )}
            <p className="text-sm"><span className="font-medium break-all">{file.name || "Pasted image"}</span><br /><span className="text-muted-foreground">{formatBytes(file.size)}</span></p>
          </div>
        )}
      </section>

      <section aria-labelledby="ip-read" className="space-y-3 rounded-xl border p-4">
        <h2 id="ip-read" className="text-sm font-semibold">2. Read the text</h2>
        <EnginePicker status={status.data} engine={engine} onEngine={setEngine} confirmRemote={confirmRemote} onConfirm={setConfirmRemote}
          describe={describe} onDescribe={setDescribe} />
        <Button onClick={() => extract.mutate()} disabled={!canExtract}>
          {extract.isPending ? <Loader2 className="animate-spin motion-reduce:animate-none" /> : null} Extract text
        </Button>
        <p role="status" aria-live="polite" className="text-sm text-muted-foreground">
          {extract.isPending ? "Reading the image… the first read can take a little longer." : extract.isSuccess ? "Text extracted. Check it below." : ""}
        </p>
        {extract.error && <p role="alert" className="text-sm font-medium text-destructive">{errorMessage(extract.error)}</p>}
      </section>

      {result && (
        <section aria-labelledby="ip-text" className="space-y-2 rounded-xl border p-4">
          <h2 id="ip-text" className="text-sm font-semibold">3. Check the extracted text</h2>
          {result.warnings.length > 0 && (
            <ul className="rounded-lg border border-warning bg-warning/10 p-2 text-sm">
              {result.warnings.map((w, i) => <li key={i}>Note: {w}</li>)}
            </ul>
          )}
          <SecretWarning hits={secretHits} />
          {result.description && (
            <p className="rounded-lg bg-muted/60 p-2 text-sm"><span className="font-medium">Description of the image: </span><span className="whitespace-pre-wrap">{result.description}</span></p>
          )}
          <label htmlFor="ip-extracted" className="text-sm font-medium">Extracted text (you can edit it)</label>
          <Textarea id="ip-extracted" value={text} onChange={(e) => setText(e.target.value)} rows={10} className="font-mono text-xs" />
          <p className="text-xs text-muted-foreground">{result.width} × {result.height} pixels · read with {result.engine === "ai_vision" ? "AI vision" : "local OCR"}</p>
          {result.engine === "local" && <LineConfidence lines={result.lines} />}
        </section>
      )}

      {result && (
        <section aria-labelledby="ip-build" className="space-y-3 rounded-xl border p-4">
          <h2 id="ip-build" className="text-sm font-semibold">4. Add your thoughts and build the prompt</h2>
          <div className="grid gap-1">
            <label htmlFor="ip-template" className="text-sm font-medium">What should the AI do?</label>
            <select id="ip-template" value={templateId} onChange={(e) => setTemplateId(e.target.value)}
              className="h-9 rounded-lg border bg-background px-2 text-sm">
              {(templates.data ?? []).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
            <p className="text-xs text-muted-foreground">{templates.data?.find((t) => t.id === templateId)?.description}</p>
          </div>
          <div className="grid gap-1">
            <label htmlFor="ip-thoughts" className="text-sm font-medium">Your thoughts</label>
            <Textarea id="ip-thoughts" value={thoughts} onChange={(e) => setThoughts(e.target.value)} rows={4}
              placeholder="What do you want from this, and what should the AI keep in mind?" />
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={reminder} onChange={(e) => setReminder(e.target.checked)} />
            Add a reminder to attach the original image
          </label>
          <Button onClick={() => build.mutate()} disabled={!templateId || !text.trim() || build.isPending}>
            {build.isPending ? <Loader2 className="animate-spin motion-reduce:animate-none" /> : null} Build prompt
          </Button>
          {build.error && <p role="alert" className="text-sm font-medium text-destructive">{errorMessage(build.error)}</p>}
        </section>
      )}

      {prompt && (
        <section aria-labelledby="ip-prompt" className="space-y-2 rounded-xl border p-4">
          <h2 id="ip-prompt" className="text-sm font-semibold">5. Your prompt</h2>
          <SecretWarning hits={secretHits} />
          <label htmlFor="ip-prompt-text" className="text-sm font-medium">Prompt (you can edit it)</label>
          <Textarea id="ip-prompt-text" value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={14} className="font-mono text-xs" />
          <div className="flex flex-wrap items-center gap-2">
            <Button size="lg" onClick={onCopy}><Copy /> Copy prompt</Button>
            <Button variant="outline" onClick={onRefine} disabled={refine.busy}>
              {refine.busy ? <Loader2 className="animate-spin motion-reduce:animate-none" /> : <Sparkles />} Refine with AI
            </Button>
          </div>
          <p role="status" aria-live="polite" className="text-sm">{copied}</p>
          {draft && (
            <div className="space-y-2 rounded-lg border-2 border-primary/40 p-3">
              <p className="inline-flex items-center gap-1 rounded bg-primary/10 px-1.5 py-0.5 text-xs font-medium text-primary">
                <Sparkles className="size-3" aria-hidden />{draft.label || AI_DRAFT_LABEL}
              </p>
              <pre className="max-h-72 overflow-auto whitespace-pre-wrap break-words text-xs" aria-label="AI refined prompt">{draft.prompt}</pre>
              <div className="flex gap-2">
                <Button size="sm" onClick={() => { setPrompt(draft.prompt); setDraft(null); setCopied(""); }}>Use this</Button>
                <Button size="sm" variant="outline" onClick={() => setDraft(null)}>Discard</Button>
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
