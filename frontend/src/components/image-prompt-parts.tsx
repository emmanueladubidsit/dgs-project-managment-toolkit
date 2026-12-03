"use client";
// Presentational pieces of Image to prompt. All extracted or AI text is rendered as text, never HTML.
import { AlertTriangle, ShieldCheck } from "lucide-react";
import { isLowConfidence, percent, type ExtractResult, type ImagePromptStatus, type SecretHit } from "@/lib/image-prompt";

export function PrivacyNote() {
  return (
    <aside aria-label="Privacy" className="mb-4 flex gap-2 rounded-xl border bg-muted/40 p-3 text-sm">
      <ShieldCheck className="mt-0.5 size-4 shrink-0 text-info" aria-hidden />
      <p>
        Nothing is stored: the image and the text are processed in memory and shown here only. Refreshing or leaving the page loses your work, so copy
        the prompt first. Images can contain other people&apos;s personal data or secrets — review the text before pasting it into any external tool.
      </p>
    </aside>
  );
}

export function SecretWarning({ hits }: { hits: SecretHit[] }) {
  if (!hits.length) return null;
  return (
    <div role="alert" className="mb-3 flex gap-2 rounded-xl border-2 border-destructive bg-destructive/10 p-3 text-sm">
      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-destructive" aria-hidden />
      <div>
        <p className="font-semibold">Warning: this text may contain secrets</p>
        <p>Check these places before you copy or paste the prompt anywhere. The values are not repeated here.</p>
        <ul className="mt-1 list-disc pl-5">
          {hits.map((h, i) => <li key={`${h.line}-${h.type}-${i}`}>Line {h.line}: {h.type}</li>)}
        </ul>
      </div>
    </div>
  );
}

export function LineConfidence({ lines }: { lines: ExtractResult["lines"] }) {
  if (!lines.length) return null;
  const low = lines.filter((l) => isLowConfidence(l.confidence)).length;
  return (
    <details className="mt-2 text-sm">
      <summary className="cursor-pointer font-medium">
        Line-by-line confidence{low ? ` — ${low} line${low === 1 ? "" : "s"} need checking` : ""}
      </summary>
      <ol className="mt-1 max-h-64 space-y-0.5 overflow-y-auto rounded-lg border p-2">
        {lines.map((l, i) => {
          const low = isLowConfidence(l.confidence);
          return (
            <li key={i} className={low ? "rounded bg-warning/15 px-1" : "px-1"}>
              <span className="mr-2 inline-block w-14 text-xs tabular-nums text-muted-foreground">{percent(l.confidence)}</span>
              {low && <span className="mr-2 rounded border border-warning px-1 text-xs font-medium">Check this line</span>}
              <span className="whitespace-pre-wrap break-words font-mono text-xs">{l.text}</span>
            </li>
          );
        })}
      </ol>
    </details>
  );
}

export function EnginePicker({ status, engine, onEngine, confirmRemote, onConfirm, describe, onDescribe }: {
  status: ImagePromptStatus; engine: "local" | "ai_vision"; onEngine: (e: "local" | "ai_vision") => void;
  confirmRemote: boolean; onConfirm: (v: boolean) => void; describe: boolean; onDescribe: (v: boolean) => void;
}) {
  const ai = status.ai_vision;
  const service = ai.service_label ?? "the configured AI service";
  return (
    <fieldset className="space-y-2">
      <legend className="mb-1 text-sm font-medium">How should the text be read?</legend>
      <label className="flex items-start gap-2 text-sm">
        <input type="radio" name="engine" className="mt-1" checked={engine === "local"} disabled={!status.local_ocr} onChange={() => onEngine("local")} />
        <span>Local OCR (stays on this computer)
          {!status.local_ocr && <span className="block text-xs text-muted-foreground">Local OCR is not available on this computer.</span>}</span>
      </label>
      <label className="flex items-start gap-2 text-sm">
        <input type="radio" name="engine" className="mt-1" checked={engine === "ai_vision"} disabled={!ai.available} onChange={() => onEngine("ai_vision")} />
        <span>AI vision
          {!ai.available && <span className="block text-xs text-muted-foreground">Not available: {ai.reason ?? "AI vision is not set up."}</span>}
          {ai.available && <span className="block text-xs text-muted-foreground">Reads layouts and diagrams better. Sends the image to {service}.</span>}</span>
      </label>
      {engine === "ai_vision" && ai.available && (
        <div className="ml-6 space-y-2 border-l pl-3">
          {ai.locality === "remote" ? (
            <label className="flex items-start gap-2 text-sm">
              <input type="checkbox" className="mt-1" checked={confirmRemote} onChange={(e) => onConfirm(e.target.checked)} />
              <span>This image will be sent to {service}. I am allowed to share it with that service.</span>
            </label>
          ) : (
            <p className="text-xs text-muted-foreground">{service} runs on this computer, so the image does not leave it.</p>
          )}
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={describe} onChange={(e) => onDescribe(e.target.checked)} />
            Add a description of the image
          </label>
        </div>
      )}
    </fieldset>
  );
}
