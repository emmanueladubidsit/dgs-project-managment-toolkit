"use client";
// Repository review evidence and document downloads for the AI use register (ADR 0022, slice 3).
// Evidence is rule-based and only ever appended to a reason after the owner ticks it; no score is changed.
import { ArrowUpRight, Download, Info, Link2, Loader2 } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { Section } from "@/components/common";
import { Button } from "@/components/ui/button";
import { ApiError, errorMessage } from "@/lib/api";
import {
  EXPORT_FORMATS, MAX_EVIDENCE_SUGGESTIONS, SKIP_TEXT, downloadAiDocument, useAiReviewEvidence, useApplyReviewEvidence, useLinkAiRepo,
  type EvidenceApplyResult, type EvidenceSuggestion, type ExportFormat, type UseFull,
} from "@/lib/ai-governance-register";
import { formatDate } from "@/lib/format";
import { useRepoAnalyses } from "@/lib/queries-library";

const SELECT = "ag-target h-9 rounded-lg border bg-background px-2.5 text-sm";

/** A small format picker and download button. Rule-generated; no AI is involved. */
export function DownloadControl({ label, path, fallback, className }: { label: string; path: string; fallback: string; className?: string }) {
  const uid = useId();
  const [format, setFormat] = useState<ExportFormat>("docx");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [done, setDone] = useState("");
  const go = async () => {
    setBusy(true); setProblem(""); setDone("");
    try { setDone(await downloadAiDocument(path, format, fallback)); }
    catch (e) { setProblem(errorMessage(e)); }
    finally { setBusy(false); }
  };
  return (
    <div className={className}>
      <div className="flex flex-wrap items-center gap-2">
        <label htmlFor={`${uid}-f`} className="text-sm">Format</label>
        <select id={`${uid}-f`} className={SELECT} value={format} onChange={(e) => setFormat(e.target.value as ExportFormat)}>
          {EXPORT_FORMATS.map((f) => <option key={f.id} value={f.id}>{f.label}</option>)}
        </select>
        <Button type="button" variant="outline" className="ag-target" disabled={busy} onClick={go}>
          {busy ? <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden /> : <Download aria-hidden />} {label}
        </Button>
      </div>
      <p className="mt-1 text-xs text-muted-foreground">Rule-generated summary; not reviewed by AI.</p>
      <p role="status" aria-live="polite" className="text-xs">{done && `Downloaded ${done}.`}</p>
      {problem && <p role="alert" className="text-xs text-destructive">{problem}</p>}
    </div>
  );
}

const DIRECTION = { raises: "Raises concern", informational: "Informational" } as const;

export function EvidencePanel({ use, dirty }: { use: UseFull; dirty: boolean }) {
  const linked = !!use.repo_analysis_id;
  return (
    <Section title="Repository review evidence" className="ag-card">
      {linked ? <Linked use={use} dirty={dirty} /> : <Unlinked use={use} dirty={dirty} />}
    </Section>
  );
}

function Unlinked({ use, dirty }: { use: UseFull; dirty: boolean }) {
  const analyses = useRepoAnalyses();
  const link = useLinkAiRepo(use.id);
  const [pick, setPick] = useState("");
  const done = (analyses.data ?? []).filter((a) => a.status === "done" && a.review_status === "ready");
  return (
    <div className="space-y-2 text-sm">
      <p>This AI use is not linked to a repository analysis, so there is no review evidence to suggest.</p>
      <p className="text-muted-foreground">To link one, run a repository analysis on the Repositories page, then choose it below. Only analyses with a finished review are listed.</p>
      <div className="flex flex-wrap items-center gap-2">
        <label htmlFor="ag-link-repo" className="text-sm">Repository analysis</label>
        <select id="ag-link-repo" className={SELECT} value={pick} disabled={dirty || analyses.isLoading} onChange={(e) => setPick(e.target.value)}>
          <option value="">Choose an analysis…</option>
          {done.map((a) => <option key={a.id} value={a.id}>{a.source_label ?? `${a.owner}/${a.repo}`} ({formatDate(a.created_at)})</option>)}
        </select>
        <Button type="button" className="ag-target" disabled={!pick || dirty || link.isPending} onClick={() => link.mutate(pick)}><Link2 aria-hidden /> Link analysis</Button>
      </div>
      {dirty && <p className="text-xs">Save first: linking saves the assessment as it stands on the server, and your unsaved changes would be lost.</p>}
      {analyses.isSuccess && done.length === 0 && <p className="text-xs text-muted-foreground">No repository analysis with a finished review exists yet.</p>}
      {link.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(link.error)}</p>}
    </div>
  );
}

function Linked({ use, dirty }: { use: UseFull; dirty: boolean }) {
  const q = useAiReviewEvidence(use.id, true);
  const apply = useApplyReviewEvidence(use.id);
  const [ticked, setTicked] = useState<Set<string>>(new Set());
  const [result, setResult] = useState<EvidenceApplyResult | null>(null);
  const resultRef = useRef<HTMLDivElement>(null);
  useEffect(() => { if (result) resultRef.current?.focus(); }, [result]);

  if (q.isLoading) return <p role="status" className="text-sm">Loading review evidence…</p>;
  if (q.isError) {
    const e = q.error;
    const text = e instanceof ApiError && e.code === "no_repository_link" ? "This AI use is no longer linked to a repository analysis. Refresh the page."
      : e instanceof ApiError && e.code === "review_not_ready" ? "The linked repository analysis has no stored review yet. Open the analysis and wait for its review to finish, then come back."
      : errorMessage(e);
    return <p role="alert" className="text-sm">{text}</p>;
  }
  const ev = q.data!;
  const groups = new Map<string, { name: string; items: EvidenceSuggestion[] }>();
  for (const s of ev.suggestions) {
    const g = groups.get(s.dimension) ?? { name: s.dimension_name, items: [] };
    g.items.push(s); groups.set(s.dimension, g);
  }
  const toggle = (id: string) => setTicked((t) => { const n = new Set(t); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  const tooMany = ticked.size > MAX_EVIDENCE_SUGGESTIONS;
  const submit = () => apply.mutate([...ticked], { onSuccess: (r) => { setResult(r); setTicked(new Set()); } });
  const names = new Map(ev.suggestions.map((s) => [s.id, `${s.dimension_name}: ${s.evidence_text.slice(0, 60)}…`]));
  return (
    <div className="space-y-3 text-sm">
      <p className="font-medium">Suggestions only — no score is changed.</p>
      <p>Review taken {formatDate(ev.review_date)}. {ev.status_text}</p>
      {ev.staleness_note && <p className="flex items-start gap-1.5"><Info className="mt-0.5 size-4 shrink-0" aria-hidden /><span><strong>Possibly out of date.</strong> {ev.staleness_note}</span></p>}
      {ev.suggestions.length > 0 && (
        <>
          <p className="text-muted-foreground">Each suggestion is a rule-based fact from the repository review. Tick the ones you agree with and they are added to that dimension&apos;s reason text on the saved assessment. You choose every score yourself.</p>
          {[...groups.entries()].map(([dim, g]) => (
            <section key={dim} aria-labelledby={`ev-${dim}`} className="space-y-1.5">
              <h3 id={`ev-${dim}`} className="font-medium">{g.name}</h3>
              <ul className="space-y-2">{g.items.map((s) => <Suggestion key={s.id} s={s} checked={ticked.has(s.id)} onToggle={() => toggle(s.id)} />)}</ul>
            </section>
          ))}
          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" className="ag-target" disabled={dirty || ticked.size === 0 || tooMany || apply.isPending} onClick={submit}>
              {apply.isPending && <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden />} Add selected as evidence{ticked.size > 0 && ` (${ticked.size})`}
            </Button>
            {dirty && <span className="text-xs">Save first, evidence is added to the saved assessment.</span>}
            {tooMany && <span role="alert" className="text-xs text-destructive">Choose at most {MAX_EVIDENCE_SUGGESTIONS} at a time.</span>}
          </div>
        </>
      )}
      {apply.isError && <p role="alert" className="text-destructive">{errorMessage(apply.error)}</p>}
      {result && (
        <div ref={resultRef} tabIndex={-1} role="status" aria-label="Result of adding evidence" className="space-y-1 rounded-lg border p-2.5">
          <p className="font-medium">{result.applied.length} added, {result.skipped.length} skipped. Scores were not changed.</p>
          {result.applied.some((a) => a.truncated) && <p>Warning: some text was shortened to fit the reason limit. Check the reasons of the dimensions marked below.</p>}
          {result.applied.length > 0 && <ul className="list-disc pl-5">{result.applied.map((a) => <li key={a.id}>Added: {names.get(a.id) ?? a.id}{a.truncated && " (truncated)"}</li>)}</ul>}
          {result.skipped.length > 0 && <ul className="list-disc pl-5">{result.skipped.map((s) => <li key={s.id}>Skipped: {names.get(s.id) ?? s.id}. {SKIP_TEXT[s.reason] ?? s.reason}</li>)}</ul>}
        </div>
      )}
    </div>
  );
}

function Suggestion({ s, checked, onToggle }: { s: EvidenceSuggestion; checked: boolean; onToggle: () => void }) {
  const uid = useId();
  const extra = (s.paths_total ?? 0) - (s.paths?.length ?? 0);
  return (
    <li className="rounded-lg border p-2.5">
      <div className="flex items-start gap-2">
        <input id={uid} type="checkbox" className="ag-target mt-1" checked={checked} onChange={onToggle} />
        <div className="space-y-1">
          <label htmlFor={uid} className="block cursor-pointer">{s.evidence_text}</label>
          <p className="flex flex-wrap items-center gap-x-3 text-xs">
            <span className="inline-flex items-center gap-1">{s.suggested_direction === "raises" ? <ArrowUpRight className="size-3.5" aria-hidden /> : <Info className="size-3.5" aria-hidden />}{DIRECTION[s.suggested_direction]}</span>
            <span>Verified fact (rule-based)</span>
          </p>
          {s.rules.length > 0 && <p className="text-xs text-muted-foreground">Rules: {s.rules.map((r) => `${r.rule_id} (${r.occurrences})`).join(", ")}</p>}
          {s.tools && s.tools.length > 0 && <p className="text-xs text-muted-foreground">Tools: {s.tools.map((t) => t.label ?? t.tool).join(", ")}</p>}
          {s.paths && s.paths.length > 0 && (
            <p className="text-xs text-muted-foreground">Files: {s.paths.map((p) => <code key={p} className="mr-1">{p}</code>)}{extra > 0 && `and ${extra} more`}</p>
          )}
        </div>
      </div>
    </li>
  );
}
