"use client";
// Standards adoption, slice 3 (ADR 0020): re-review a project and compare it with the adopted folder's
// review-baseline.json. Reading only. Status is always a word, never colour alone. Project text is plain text.
import { Loader2 } from "lucide-react";
import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { formatDateTime } from "@/lib/format";
import { PROGRESS_ERRORS, STEP_STATUS_LABEL, standardsErrorMessage, useProgress, type ProgressResult, type ProgressRow, type SourceRef } from "@/lib/standards";

function Rows({ title, rows, total }: { title: string; rows: ProgressRow[]; total: number }) {
  if (total === 0) return null;
  return (
    <div className="text-sm">
      <h4 className="font-medium">{title} ({total})</h4>
      <ul className="list-disc pl-5">{rows.map((r, i) => <li key={`${r.rule_id}:${r.path ?? ""}:${i}`}><code>{r.rule_id}</code>{r.path ? <> in <code className="break-all">{r.path}</code></> : " (whole project)"}</li>)}</ul>
      {total > rows.length && <p className="text-xs text-muted-foreground">Showing the first {rows.length} of {total}.</p>}
    </div>
  );
}

export function ProgressSection({ source, folder, problem }: { source: SourceRef; folder: string; problem: string | null }) {
  const progress = useProgress();
  const id = useId();
  const [result, setResult] = useState<ProgressResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const run = () => {
    if (problem) return;
    setError(null);
    progress.mutate({ source, folder_name: folder }, { onSuccess: setResult, onError: (e) => { setResult(null); setError(standardsErrorMessage(e, PROGRESS_ERRORS)); } });
  };
  const c = result?.comparison;
  return (
    <section aria-labelledby={`${id}-h`} className="space-y-3 rounded-xl border bg-card p-4">
      <h2 id={`${id}-h`} className="text-lg font-semibold">Re-review and plan progress</h2>
      <p className="text-sm">
        Reviews the project again, now, and compares it with the review saved in the standards folder, then reads each step of the
        plan against what the review recommends today. It only reads: nothing is run or written. It uses the folder name chosen above.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" variant="outline" onClick={run} disabled={!!problem || progress.isPending} aria-describedby={problem ? `${id}-why` : undefined}>
          {progress.isPending ? <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden /> : null} Re-review against the baseline
        </Button>
        {problem && <p id={`${id}-why`} className="text-sm text-muted-foreground">{problem}</p>}
      </div>
      {progress.isPending && <p role="status" className="text-sm text-muted-foreground">Reviewing the folder. This can take a minute for a large project.</p>}
      <p role="alert" className="text-sm font-medium text-destructive">{error ? `Error: ${error}` : ""}</p>
      {result && c && (
        <div className="space-y-3 rounded-md bg-muted/40 p-3">
          <h3 className="font-semibold">Since the baseline{c.baseline_generated_at ? ` (${formatDateTime(c.baseline_generated_at)})` : ""}</h3>
          <p className="text-sm" role="status">{c.counts.fixed} fixed, {c.counts.still_open} still open, {c.counts.new} new.</p>
          <Rows title="Fixed" rows={c.fixed} total={c.counts.fixed} />
          <Rows title="New" rows={c.new} total={c.counts.new} />
          <Rows title="Still open" rows={c.still_open} total={c.counts.still_open} />
          <h3 className="font-semibold">Plan steps</h3>
          {result.steps.length === 0 ? <p className="text-sm">The plan could not be read from the folder.</p> : (
            <ol className="space-y-1 text-sm">
              {result.steps.map((s) => (
                <li key={s.number}><strong>Step {s.number}: {s.title}</strong> — {STEP_STATUS_LABEL[s.status]}. <span className="text-muted-foreground">{s.note}</span></li>
              ))}
            </ol>
          )}
          {(result.kit.changed.length > 0 || result.kit.missing.length > 0) && (
            <p className="text-sm">Standards files edited since they were added: {result.kit.changed.length}; missing: {result.kit.missing.length}. Edits are normal once work starts.</p>
          )}
          <ul className="list-disc pl-5 text-xs text-muted-foreground">{result.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        </div>
      )}
    </section>
  );
}
