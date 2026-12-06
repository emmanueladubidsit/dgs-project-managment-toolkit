"use client";
// The Review tab of a repository analysis (ADR 0015) and the review document downloads.
// Everything derived from the repository (titles, paths, explanations, evidence, AI commentary) is
// rendered as plain text through React: no HTML, no links and no markdown from repository text.
import { AlertTriangle, CheckCircle2, ChevronDown, ChevronRight, CircleAlert, Copy, Download, Gavel, Info, Loader2, Lock, OctagonAlert, RefreshCw, Search, ShieldCheck, ShieldX, Undo2 } from "lucide-react";
import { useId, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { ExportMenu } from "@/components/ai";
import { EmptyState, ErrorState, LoadingState, Section } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { formatDateTime } from "@/lib/format";
import { useRepoReview, useUnwaiveFinding, useWaiveFinding } from "@/lib/queries-library";
import {
  agentSetupTools, aiMethodText, canWaive, CATEGORIES, CATEGORY_LABEL, CONFIDENCE_LABEL, CONFIDENCES, CONFIDENTIAL_REMINDER, countRows,
  EFFECT_HELP, EFFECT_LABEL, reasonProblem, TIER_LABEL, VERDICT_HELP, VERDICT_LABEL, waiveBlockedReason,
  downloadState, EXPORT_FORMATS, evidenceText, exportErrorMessage, fetchReviewDocument, filterFindings, isFiltered,
  labelOf, NO_FILTER, reviewLoadProblem, saveBlob, SEVERITIES, SEVERITY_LABEL,
  type ExportFormat, type FindingFilter,
} from "@/lib/repo-review";
import { isLocalSource } from "@/lib/repo-analysis";
import type { RepoAnalysis, RepoAnalysisSummary, RepoReview, ReviewComparison, ReviewFinding, ReviewRoadmap, ReviewVerdict } from "@/lib/types";
import { cn } from "@/lib/utils";

type DownloadSource = Pick<RepoAnalysisSummary, "id" | "status" | "review_status" | "source_kind" | "source_label">;

// ------------------------------------------------------------ downloads
function useReviewDownload(a: DownloadSource) {
  const [pending, setPending] = useState<ExportFormat | null>(null);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const state = downloadState(a, pending !== null);
  const download = async (format: ExportFormat) => {
    setPending(format);
    setMessage(null);
    try {
      const { blob, fileName } = await fetchReviewDocument(a.id, format, a.source_label);
      saveBlob(blob, fileName);
      setMessage({ tone: "ok", text: `Downloaded ${fileName}.` });
    } catch (e) {
      setMessage({ tone: "error", text: exportErrorMessage(e) });
    } finally {
      setPending(null);
    }
  };
  return { state, pending, message, download };
}

function DownloadMessage({ message }: { message: { tone: "ok" | "error"; text: string } | null }) {
  // One live region that is always present, so screen readers announce results and errors.
  return (
    <p role="status" aria-live="polite" className={cn("min-h-5 text-sm", message?.tone === "error" ? "text-destructive" : "text-muted-foreground")}>
      {message?.text}
    </p>
  );
}

/** Download buttons for the review document, in four formats. Disabled with a stated reason until ready. */
export function ReviewDownloads({ analysis, variant = "buttons" }: { analysis: DownloadSource; variant?: "buttons" | "menu" }) {
  const { state, pending, message, download } = useReviewDownload(analysis);
  const reasonId = useId();
  const local = isLocalSource(analysis);
  if (variant === "menu") {
    return (
      <div className="flex flex-col items-end gap-1">
        {state.enabled || pending ? (
          <ExportMenu label="Download review" items={EXPORT_FORMATS.map((f) => ({ label: f.label, onSelect: () => void download(f.format) }))} />
        ) : (
          <Button type="button" variant="outline" disabled aria-describedby={reasonId}><Download aria-hidden /> Download review</Button>
        )}
        {!state.enabled && !pending && <p id={reasonId} className="max-w-xs text-right text-xs text-muted-foreground">{state.reason}</p>}
        <DownloadMessage message={message} />
      </div>
    );
  }
  return (
    <div className="space-y-2" aria-label="Download the review">
      <div className="flex flex-wrap gap-2">
        {EXPORT_FORMATS.map((f) => (
          <Button key={f.format} type="button" variant="outline" disabled={!state.enabled} aria-describedby={state.enabled ? undefined : reasonId}
            onClick={() => void download(f.format)}>
            {pending === f.format ? <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden /> : <Download aria-hidden />} {f.label}
          </Button>
        ))}
      </div>
      {!state.enabled && !pending && <p id={reasonId} className="text-sm text-muted-foreground">{state.reason}</p>}
      {local && <p className="flex items-start gap-1.5 text-xs text-muted-foreground"><Lock className="mt-0.5 size-3 shrink-0" aria-hidden /> {CONFIDENTIAL_REMINDER}</p>}
      <DownloadMessage message={message} />
    </div>
  );
}

// ------------------------------------------------------------ counts (no score, no grade)
const SEVERITY_ICON = { critical: OctagonAlert, high: AlertTriangle, medium: CircleAlert, low: Info } as const;

export function SeverityMark({ severity }: { severity: string }) {
  const Icon = SEVERITY_ICON[severity as keyof typeof SEVERITY_ICON] ?? Info;
  return <span className="inline-flex items-center gap-1 font-medium"><Icon className="size-3.5" aria-hidden />{labelOf(SEVERITY_LABEL, severity)}</span>;
}

function CountTable({ caption, head, rows, label }: { caption: string; head: string; rows: { key: string; count: number }[]; label: (k: string) => ReactNode }) {
  return (
    <table className="w-full text-sm">
      <caption className="mb-1 text-left text-sm font-semibold">{caption}</caption>
      <thead className="sr-only"><tr><th scope="col">{head}</th><th scope="col">Findings</th></tr></thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.key} className="border-b last:border-0">
            <th scope="row" className="py-1 text-left font-normal">{label(r.key)}</th>
            <td className="py-1 text-right tabular-nums">{r.count}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function ReviewCounts({ summary }: { summary: RepoReview["summary"] }) {
  return (
    <Section title={`Findings: ${summary.total}`}>
      <p className="mb-3 text-xs text-muted-foreground">
        Counts only. There is no overall score or grade, so a serious issue cannot be averaged away.
      </p>
      <div className="grid gap-6 sm:grid-cols-2">
        <CountTable caption="By severity" head="Severity" rows={countRows(summary.by_severity, SEVERITIES)} label={(k) => <SeverityMark severity={k} />} />
        <CountTable caption="By category" head="Category" rows={countRows(summary.by_category, CATEGORIES)} label={(k) => labelOf(CATEGORY_LABEL, k)} />
      </div>
    </Section>
  );
}

/** AI-agent tooling found in the repository and how far each tool was evaluated (ADR 0019 B). Text from the server. */
export function AgentSetupPanel({ metrics }: { metrics: Record<string, unknown> }) {
  const tools = agentSetupTools(metrics);
  if (tools.length === 0) return null;
  return (
    <Section title="AI-agent tooling detected">
      <p className="mb-3 text-xs text-muted-foreground">
        Configuration files were read as text and never run. A tool marked as detected, not evaluated has files that were listed but not judged.
      </p>
      <ul className="space-y-1 text-sm">
        {tools.map((t) => (
          <li key={t.tool}>
            <span className="font-medium">{t.label}</span>: {t.files} file{t.files === 1 ? "" : "s"}.{" "}
            <span className="text-muted-foreground">{t.scope_text}{t.not_evaluated > 0 ? ` (${t.not_evaluated} detected, not evaluated)` : ""}.</span>
          </li>
        ))}
      </ul>
    </Section>
  );
}

// ------------------------------------------------------------ verdict, chips, waivers (ADR 0019 A)
const VERDICT_ICON = { FAIL: ShieldX, REVIEW_REQUIRED: AlertTriangle, PASS: ShieldCheck } as const;
const VERDICT_TONE = {
  FAIL: "border-destructive/60 bg-destructive/5", REVIEW_REQUIRED: "border-warning/60 bg-warning/5", PASS: "border-success/60 bg-success/5",
} as const;

/** Verdict as text plus an icon, never colour alone. No score: the reasons say which rules drove it. */
export function VerdictBadge({ verdict }: { verdict: ReviewVerdict }) {
  const Icon = VERDICT_ICON[verdict.verdict] ?? Info;
  return (
    <section aria-labelledby="review-verdict" className={cn("mb-4 rounded-xl border-2 p-4", VERDICT_TONE[verdict.verdict])}>
      <h2 id="review-verdict" className="flex items-center gap-2 text-sm font-semibold">
        <Icon className="size-5" aria-hidden /> Verdict: <span data-testid="verdict-text">{labelOf(VERDICT_LABEL, verdict.verdict)}</span>
      </h2>
      <p className="mt-1 text-sm">{labelOf(VERDICT_HELP, verdict.verdict)}</p>
      {verdict.reasons.length > 0 && (
        <>
          <p className="mt-2 text-xs font-medium">Driven by these rules</p>
          <ul className="list-disc pl-5 text-xs">
            {verdict.reasons.map((r) => <li key={r.key} className="break-all">{r.rule_id} <span className="text-muted-foreground">({r.id})</span></li>)}
          </ul>
        </>
      )}
      {verdict.waived > 0 && <p className="mt-2 text-xs text-muted-foreground">{verdict.waived} waived finding{verdict.waived === 1 ? "" : "s"} excluded from the verdict.</p>}
      <p className="mt-2 text-xs text-muted-foreground">Computed from the rules, not a score. Advisory findings never change it.</p>
    </section>
  );
}

export function EffectChips({ f }: { f: ReviewFinding }) {
  if (!f.effect) return null;
  return (
    <span className="inline-flex flex-wrap items-center gap-1">
      <span title={labelOf(EFFECT_HELP, f.effect)} className="rounded-md border px-1.5 py-0.5 font-medium">Effect: {labelOf(EFFECT_LABEL, f.effect)}</span>
      {f.tier && <span className="rounded-md border px-1.5 py-0.5">Tier: {labelOf(TIER_LABEL, f.tier)}</span>}
    </span>
  );
}

function WaiveDialog({ f, analysisId, open, onOpenChange }: { f: ReviewFinding; analysisId: string; open: boolean; onOpenChange: (o: boolean) => void }) {
  const [reason, setReason] = useState("");
  const [owner, setOwner] = useState("");
  const waive = useWaiveFinding(analysisId);
  const reasonId = useId();
  const hintId = useId();
  const problem = reasonProblem(reason);
  const submit = () => {
    if (problem || !f.key) return;
    waive.mutate({ key: f.key, reason: reason.trim(), owner }, { onSuccess: () => { setReason(""); setOwner(""); onOpenChange(false); } });
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Waive this finding</DialogTitle>
          <DialogDescription className="break-words">{f.title}. It stays visible as waived and no longer counts towards the verdict. Dated today.</DialogDescription>
        </DialogHeader>
        <div className="space-y-3">
          <div className="space-y-1">
            <Label htmlFor={reasonId}>Reason (required)</Label>
            <Textarea id={reasonId} value={reason} onChange={(e) => setReason(e.target.value)} rows={4} maxLength={1000} aria-describedby={hintId} aria-invalid={!!problem && reason.length > 0} />
            <p id={hintId} className="text-xs text-muted-foreground">{problem || "Why is this acceptable? Others will read this."}</p>
          </div>
          <div className="space-y-1">
            <Label htmlFor={`${reasonId}-owner`}>Owner</Label>
            <Input id={`${reasonId}-owner`} value={owner} maxLength={100} placeholder="owner" onChange={(e) => setOwner(e.target.value)} />
          </div>
        </div>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button type="button" disabled={!!problem || waive.isPending} onClick={submit}>{waive.isPending ? <Loader2 className="animate-spin" aria-hidden /> : <Gavel aria-hidden />} Waive finding</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function WaiverControls({ f, analysisId }: { f: ReviewFinding; analysisId: string }) {
  const [open, setOpen] = useState(false);
  const unwaive = useUnwaiveFinding(analysisId);
  const noteId = useId();
  if (f.waiver) {
    return (
      <div className="space-y-1">
        <p className="font-medium">Waived</p>
        <p className="break-words">By {f.waiver.owner} on {f.waiver.waived_on}: {f.waiver.reason}</p>
        <Button type="button" size="sm" variant="outline" disabled={unwaive.isPending} onClick={() => f.key && unwaive.mutate(f.key)}><Undo2 aria-hidden /> Remove waiver</Button>
      </div>
    );
  }
  const blocked = !canWaive(f);
  return (
    <div className="space-y-1">
      <Button type="button" size="sm" variant="outline" disabled={blocked} aria-describedby={blocked ? noteId : undefined} onClick={() => setOpen(true)}><Gavel aria-hidden /> Waive…</Button>
      {blocked && <p id={noteId} className="text-xs text-muted-foreground">{waiveBlockedReason(f)}</p>}
      {open && <WaiveDialog f={f} analysisId={analysisId} open={open} onOpenChange={setOpen} />}
    </div>
  );
}

const COMPARISON_PARTS = [
  ["new", "New"], ["fixed", "Fixed"], ["still_open", "Still open"], ["waived", "Waived"],
] as const;

/** Counts and titles since the previous review of the same repository (matched by rule and file). */
export function ComparisonSummary({ comparison }: { comparison: ReviewComparison }) {
  return (
    <Section title="Since the previous review">
      <p className="mb-3 text-xs text-muted-foreground">
        Compared with the review of {formatDateTime(comparison.previous_reviewed_at)}, matched by rule and file, not by line.
      </p>
      <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        {COMPARISON_PARTS.map(([k, label]) => (
          <div key={k} className="rounded-lg border p-2">
            <dt className="text-xs text-muted-foreground">{label}</dt>
            <dd className="text-lg font-semibold tabular-nums">{comparison[k].length}</dd>
          </div>
        ))}
      </dl>
      {(["new", "fixed"] as const).map((k) => comparison[k].length > 0 && (
        <details key={k} className="mt-3 text-sm">
          <summary className="cursor-pointer font-medium">{k === "new" ? "New findings" : "Fixed findings"} ({comparison[k].length})</summary>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {comparison[k].slice(0, 30).map((c) => <li key={c.key} className="break-words">{c.title} <span className="text-xs text-muted-foreground">({c.rule_id})</span></li>)}
          </ul>
        </details>
      ))}
    </Section>
  );
}

// ------------------------------------------------------------ findings
function CopyEvidence({ text }: { text: string }) {
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      toast.success("Copied.");
    } catch {
      toast.error("Could not copy automatically. Select the text and copy it yourself.");
    }
  };
  return <Button type="button" size="sm" variant="ghost" onClick={copy} aria-label={`Copy ${text}`}><Copy aria-hidden /></Button>;
}

function FindingItem({ f, analysisId }: { f: ReviewFinding; analysisId: string }) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  return (
    <li className="rounded-xl border bg-card">
      <h3>
        <button type="button" aria-expanded={open} aria-controls={panelId} onClick={() => setOpen((o) => !o)}
          className="flex w-full items-start gap-2 rounded-xl p-3 text-left text-sm hover:bg-muted/50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring">
          {open ? <ChevronDown className="mt-0.5 size-4 shrink-0" aria-hidden /> : <ChevronRight className="mt-0.5 size-4 shrink-0" aria-hidden />}
          <span className="min-w-0 flex-1">
            <span className="block break-words font-semibold">{f.title}</span>
            <span className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-xs text-muted-foreground">
              <SeverityMark severity={f.severity} />
              <span>{labelOf(CATEGORY_LABEL, f.category)}</span>
              <span>{labelOf(CONFIDENCE_LABEL, f.confidence)}</span>
              <span className="break-all">{f.id} · {f.rule_id}</span>
              <EffectChips f={f} />
              {f.waiver && <span className="inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 font-medium"><CheckCircle2 className="size-3.5" aria-hidden />Waived</span>}
            </span>
          </span>
        </button>
      </h3>
      {open && (
        <div id={panelId} className="space-y-3 border-t p-3 text-sm">
          <dl className="space-y-2">
            <div><dt className="font-medium">Rule</dt><dd className="break-all">{f.rule_id}</dd></div>
            {f.effect && <div><dt className="font-medium">Effect and tier</dt><dd>{labelOf(EFFECT_LABEL, f.effect)} ({labelOf(EFFECT_HELP, f.effect)}) · {labelOf(TIER_LABEL, f.tier ?? "")}</dd></div>}
            <div><dt className="font-medium">Confidence</dt><dd>{labelOf(CONFIDENCE_LABEL, f.confidence)}</dd></div>
            <div><dt className="font-medium">Explanation</dt><dd className="break-words whitespace-pre-wrap">{f.explanation}</dd></div>
            <div><dt className="font-medium">Recommendation</dt><dd className="break-words whitespace-pre-wrap">{f.recommendation}</dd></div>
          </dl>
          <div>
            <p className="font-medium">Evidence{f.occurrences > f.evidence.length ? ` (${f.evidence.length} of ${f.occurrences} shown)` : ""}</p>
            {f.evidence.length === 0 ? <p className="text-muted-foreground">No file location applies to this finding.</p> : (
              <ul className="mt-1 space-y-0.5">
                {f.evidence.map((e, i) => (
                  <li key={`${evidenceText(e)}-${i}`} className="flex items-center gap-1">
                    <code className="min-w-0 break-all">{evidenceText(e)}</code>
                    <CopyEvidence text={evidenceText(e)} />
                  </li>
                ))}
              </ul>
            )}
          </div>
          <WaiverControls f={f} analysisId={analysisId} />
        </div>
      )}
    </li>
  );
}

function FilterSelect({ label, value, onChange, options }: { label: string; value: string; onChange: (v: string) => void; options: { value: string; label: string }[] }) {
  const id = useId();
  return (
    <div className="space-y-1">
      <Label htmlFor={id}>{label}</Label>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)}
        className="h-8 w-full rounded-lg border border-input bg-background px-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring">
        <option value="">All</option>
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </div>
  );
}

const opts = (keys: readonly string[], labels: Record<string, string>) => keys.map((k) => ({ value: k, label: labels[k] ?? k }));

export function FindingsList({ findings, analysisId }: { findings: ReviewFinding[]; analysisId: string }) {
  const [filter, setFilter] = useState<FindingFilter>(NO_FILTER);
  const searchId = useId();
  const shown = filterFindings(findings, filter);
  const set = (patch: Partial<FindingFilter>) => setFilter((f) => ({ ...f, ...patch }));
  return (
    <Section title="Findings">
      <p className="mb-3 text-xs text-muted-foreground">Most severe first. Every finding comes from a rule; none is written by AI.</p>
      <div className="mb-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <FilterSelect label="Severity" value={filter.severity} onChange={(v) => set({ severity: v })} options={opts(SEVERITIES, SEVERITY_LABEL)} />
        <FilterSelect label="Category" value={filter.category} onChange={(v) => set({ category: v })} options={opts(CATEGORIES, CATEGORY_LABEL)} />
        <FilterSelect label="Confidence" value={filter.confidence} onChange={(v) => set({ confidence: v })} options={opts(CONFIDENCES, CONFIDENCE_LABEL)} />
        <div className="space-y-1">
          <Label htmlFor={searchId}>Search findings</Label>
          <div className="relative">
            <Search className="pointer-events-none absolute top-2 left-2 size-4 text-muted-foreground" aria-hidden />
            <Input id={searchId} className="pl-8" type="search" value={filter.query} onChange={(e) => set({ query: e.target.value })} placeholder="Title, rule or path" />
          </div>
        </div>
      </div>
      <p role="status" aria-live="polite" className="mb-2 text-sm text-muted-foreground">
        Showing {shown.length} of {findings.length} finding{findings.length === 1 ? "" : "s"}.
      </p>
      {shown.length === 0 ? (
        <div className="rounded-xl border border-dashed p-4 text-center text-sm">
          <p>No findings match these filters.</p>
          {isFiltered(filter) && <Button type="button" variant="outline" size="sm" className="mt-2" onClick={() => setFilter(NO_FILTER)}>Clear filters</Button>}
        </div>
      ) : (
        <ul className="space-y-2" aria-label="Findings, most severe first">{shown.map((f) => <FindingItem key={f.id} f={f} analysisId={analysisId} />)}</ul>
      )}
    </Section>
  );
}

// ------------------------------------------------------------ limitations, roadmap, commentary
export function Limitations({ review }: { review: RepoReview }) {
  return (
    <section aria-labelledby="review-limits" className="mb-4 rounded-xl border-2 border-warning/50 bg-warning/5 p-4">
      <h2 id="review-limits" className="mb-2 flex items-center gap-2 text-sm font-semibold"><Info className="size-4" aria-hidden /> What this review did not check</h2>
      <ul className="list-disc space-y-1 pl-5 text-sm">
        {review.limitations.map((l, i) => <li key={i} className="break-words">{l}</li>)}
        <li>{aiMethodText(review.method)}</li>
      </ul>
    </section>
  );
}

export function Roadmap({ roadmap }: { roadmap: ReviewRoadmap }) {
  return (
    <Section title="Prioritised roadmap">
      <p className="mb-3 text-xs text-muted-foreground">{roadmap.note}</p>
      <div className="space-y-4">
        {roadmap.groups.map((g) => (
          <section key={g.key} aria-label={g.label}>
            <h3 className="text-sm font-semibold">{g.label} <span className="font-normal text-muted-foreground">({g.items.length})</span></h3>
            {g.items.length === 0 ? <p className="text-sm text-muted-foreground">Nothing in this group.</p> : (
              <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm">
                {g.items.map((f) => <li key={f.id} className="break-words">{f.title} <span className="text-xs text-muted-foreground">({labelOf(SEVERITY_LABEL, f.severity)}, {f.id})</span></li>)}
              </ul>
            )}
          </section>
        ))}
      </div>
    </Section>
  );
}

export function Commentary({ commentary }: { commentary: RepoReview["commentary"] }) {
  if (!commentary || commentary.source !== "ai_draft" || !commentary.text.trim()) return null;
  return (
    <section aria-labelledby="review-commentary" className="mb-4 rounded-xl border border-dashed border-warning/60 bg-muted/30 p-4">
      <h2 id="review-commentary" className="mb-1 text-sm font-semibold">AI commentary — not findings — awaiting review</h2>
      <p className="mb-2 text-xs text-muted-foreground">Written by an AI draft over the findings summary. It adds no findings and changes no counts; check it before relying on it.</p>
      <p className="text-sm break-words whitespace-pre-wrap">{commentary.text}</p>
    </section>
  );
}

// ------------------------------------------------------------ the tab
function ReviewProblem({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const p = reviewLoadProblem(error);
  if (p.kind === "error") return <ErrorState error={error} onRetry={onRetry} />;
  return (
    <div role="alert" className="rounded-xl border bg-muted/40 p-4 text-sm">
      <p className="font-medium">{p.kind === "not_ready" ? "The review is not ready" : p.kind === "unavailable" ? "No review is available" : "Not found"}</p>
      <p className="mt-1 text-muted-foreground">{p.message}</p>
      {(p.kind === "not_ready") && <Button type="button" variant="outline" size="sm" className="mt-3" onClick={onRetry}><RefreshCw aria-hidden /> Try again</Button>}
    </div>
  );
}

function ReviewBody({ review, analysis }: { review: RepoReview; analysis: RepoAnalysis }) {
  return (
    <>
      <p className="mb-4 text-xs text-muted-foreground">
        Rule-based and static: nothing from the repository was run. Generated {formatDateTime(review.generated_at)}.
        {" "}This is review material for you, not an acceptance decision.
      </p>
      {review.verdict && <VerdictBadge verdict={review.verdict} />}
      {review.comparison && <ComparisonSummary comparison={review.comparison} />}
      <Limitations review={review} />
      <Commentary commentary={review.commentary} />
      <ReviewCounts summary={review.summary} />
      <AgentSetupPanel metrics={review.metrics} />
      {review.findings.length === 0 ? (
        <EmptyState title="No findings were raised"
          description="The rules for architecture, code quality, security hygiene, delivery readiness and AI-agent setup ran and raised nothing. That is not a guarantee: read what this review did not check above." />
      ) : (
        <>
          <FindingsList findings={review.findings} analysisId={analysis.id} />
          <Roadmap roadmap={review.roadmap} />
        </>
      )}
      <Section title="Download the review">
        <ReviewDownloads analysis={analysis} />
      </Section>
    </>
  );
}

/** Fetched once, when the tab is first opened (the tab content only mounts then). Never polled. */
export function ReviewTab({ analysis }: { analysis: RepoAnalysis }) {
  const q = useRepoReview(analysis.id);
  if (q.isPending) return <LoadingState rows={5} />;
  if (q.error || !q.data) return <ReviewProblem error={q.error} onRetry={() => q.refetch()} />;
  return <ReviewBody review={q.data} analysis={analysis} />;
}
