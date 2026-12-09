"use client";
// System design analysis, slice 2 (ADR 0023): choose a source, optionally state your scale, read the report.
// Reading only. Everything from a repository is shown as plain text. Status is always an icon AND a word.
import { useQueryClient } from "@tanstack/react-query";
import { CircleCheck, CircleDashed, CircleQuestionMark, CircleX, Gavel, Info, Loader2, Undo2 } from "lucide-react";
import { lazy, Suspense, useId, useState, type FormEvent, type ReactNode } from "react";
import { EmptyState, Section } from "@/components/common";
import { DownloadControl } from "@/components/ai-register-evidence";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { parseSource, sourceValue, useStandardsSources } from "@/lib/standards";
import {
  BASIS_LABEL, CREDITS, EDGE_KIND_LABEL, parseConstraints, reasonProblem, STATUS_HELP, STATUS_LABEL, useDesignAnalysis, useHistory, useOpenAnalysis, useUnwaive, useWaive, VERDICT_LABEL,
  type ChecklistItem, type Comparison, type ConstraintText, type DesignFinding, type DesignReport, type EvidenceRef, type ItemStatus,
} from "@/lib/system-design";

const SystemDesignDiagram = lazy(() => import("@/components/system-design-diagram"));
const GROUP_LABEL = { project: "Connected projects", folder: "Registered folders", analysis: "Local analyses (stored review)" } as const;
const ICON: Record<ItemStatus, ReactNode> = {
  present: <CircleCheck className="size-4 text-success" aria-hidden />, partial: <CircleDashed className="size-4 text-warning" aria-hidden />,
  missing: <CircleX className="size-4 text-destructive" aria-hidden />, not_determinable: <CircleQuestionMark className="size-4 text-muted-foreground" aria-hidden />,
};

export function SystemDesignNote() {
  return (
    <aside aria-label="What this page does" className="mb-4 flex gap-2 rounded-xl border bg-muted/40 p-3 text-sm">
      <Info className="mt-0.5 size-4 shrink-0 text-info" aria-hidden />
      <p>
        This page reads a project and describes the system design it appears to have, then checks that against a fixed list. Nothing is run,
        written or sent anywhere. Each claim says whether it was <strong>stated</strong> in the code, <strong>inferred</strong>, or is
        <strong> not determinable</strong>: scale, traffic, hosting and load balancing outside the repository are only as good as the numbers you give.
      </p>
    </aside>
  );
}

function Evidence({ rows }: { rows: EvidenceRef[] }) {
  if (rows.length === 0) return null;
  return (
    <ul className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-muted-foreground" aria-label="Evidence">
      {rows.map((e, i) => <li key={`${e.path}:${e.line ?? ""}:${i}`}><code>{e.path}{e.line ? `:${e.line}` : ""}</code></li>)}
    </ul>
  );
}

function WaiverControls({ f, reportId, onReport }: { f: DesignFinding; reportId: string; onReport: (r: DesignReport) => void }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [owner, setOwner] = useState("");
  const waive = useWaive(reportId);
  const unwaive = useUnwaive(reportId);
  const id = useId();
  const problem = reasonProblem(reason);
  const failed = waive.error ?? unwaive.error;
  if (f.waiver) {
    return (
      <div className="mt-2 rounded border border-dashed p-2 text-xs">
        <p className="font-medium">Accepted</p>
        <p className="break-words">By {f.waiver.owner} on {f.waiver.waived_on}: {f.waiver.reason}</p>
        <Button type="button" size="sm" variant="outline" disabled={unwaive.isPending} onClick={() => unwaive.mutate(f.key, { onSuccess: onReport })}><Undo2 aria-hidden /> Remove acceptance</Button>
        {failed ? <p role="alert" className="mt-1 text-destructive">{errorMessage(failed)}</p> : null}
      </div>
    );
  }
  if (!open) return <Button type="button" size="sm" variant="outline" className="mt-2" onClick={() => setOpen(true)}><Gavel aria-hidden /> Accept this finding</Button>;
  return (
    <div className="mt-2 space-y-2 rounded border p-2">
      <Label htmlFor={`${id}-r`}>Why is this acceptable? (required)</Label>
      <Textarea id={`${id}-r`} rows={3} maxLength={1000} value={reason} onChange={(e) => setReason(e.target.value)} aria-invalid={!!problem && reason.length > 0} aria-describedby={`${id}-h`} />
      <p id={`${id}-h`} className="text-xs text-muted-foreground">{problem ?? "Others will read this. It is dated today."}</p>
      <Label htmlFor={`${id}-o`}>Owner</Label>
      <Input id={`${id}-o`} value={owner} maxLength={100} placeholder="owner" onChange={(e) => setOwner(e.target.value)} />
      <div className="flex gap-2">
        <Button type="button" size="sm" disabled={!!problem || waive.isPending} onClick={() => waive.mutate({ key: f.key, reason: reason.trim(), owner }, { onSuccess: (r) => { setOpen(false); setReason(""); onReport(r); } })}>
          {waive.isPending ? <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden /> : <Gavel aria-hidden />} Accept finding
        </Button>
        <Button type="button" size="sm" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
      </div>
      {failed ? <p role="alert" className="text-xs text-destructive">{errorMessage(failed)}</p> : null}
    </div>
  );
}

function Finding({ f, reportId, onReport }: { f: DesignFinding; reportId: string; onReport: (r: DesignReport) => void }) {
  return (
    <li className="rounded-lg border p-3 text-sm">
      <p className="font-medium">{f.title} <span className="ml-1 text-xs font-normal text-muted-foreground">{f.id} · {f.severity}{f.confidence === "approximate" ? " · approximate" : ""}{f.effect === "policy" ? " · needs your decision" : ""}</span></p>
      <p className="mt-1">{f.explanation}</p>
      <p className="mt-1"><strong>Recommendation:</strong> {f.recommendation}</p>
      {f.trade_off ? <p className="mt-1 text-muted-foreground"><strong>Trade-off:</strong> {f.trade_off}</p> : null}
      <Evidence rows={f.evidence} />
      <WaiverControls f={f} reportId={reportId} onReport={onReport} />
    </li>
  );
}

function Item({ item, reportId, onReport }: { item: ChecklistItem; reportId: string; onReport: (r: DesignReport) => void }) {
  return (
    <li className="rounded-lg border p-3 text-sm">
      <p className="flex flex-wrap items-center gap-2 font-medium">
        {ICON[item.status]} <span>{item.chapter}</span>
        <span className="rounded border px-1.5 text-xs font-normal" title={STATUS_HELP[item.status]}>{STATUS_LABEL[item.status]}</span>
        <span className="text-xs font-normal text-muted-foreground">{BASIS_LABEL[item.basis]}</span>
      </p>
      <p className="mt-1">{item.summary}</p>
      {item.owner_to_state ? <p className="mt-1 text-muted-foreground"><strong>Only you can say:</strong> {item.owner_to_state}</p> : null}
      <Evidence rows={item.evidence} />
      {item.findings.length > 0 && <ul className="mt-2 space-y-2">{item.findings.map((f) => <Finding key={f.key} f={f} reportId={reportId} onReport={onReport} />)}</ul>}
    </li>
  );
}

function Summary({ report }: { report: DesignReport }) {
  const c = report.summary.by_status;
  return (
    <Section title="Result">
      <p className="text-sm"><strong>{VERDICT_LABEL[report.verdict.verdict]}.</strong>{" "}
        {report.verdict.verdict === "PASS" ? "No finding needs your decision." : `${report.verdict.open_driving} finding${report.verdict.open_driving === 1 ? "" : "s"} need your decision (policy questions, not failures).`}
        {" "}There is no overall score.</p>
      <ul className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm" aria-label="Checklist counts">
        {(Object.keys(STATUS_LABEL) as ItemStatus[]).map((s) => <li key={s} className="flex items-center gap-1.5">{ICON[s]} {c[s]} {STATUS_LABEL[s].toLowerCase()}</li>)}
      </ul>
      <p className="mt-2 text-xs text-muted-foreground">Analysed {formatDateTime(report.generated_at)} · {report.model.files_read} files read · {report.model.route_count} endpoint definitions · {report.summary.findings} findings.</p>
    </Section>
  );
}

function DiagramSection({ report }: { report: DesignReport }) {
  const [view, setView] = useState<"diagram" | "list">("diagram");
  const g = report.diagram;
  const label = (id: string) => g.nodes.find((n) => n.id === id)?.label ?? id;
  return (
    <Section title="Inferred architecture" actions={g.nodes.length ? (
      <div role="group" aria-label="Diagram view" className="flex gap-1">
        {(["diagram", "list"] as const).map((v) => (
          <Button key={v} type="button" size="sm" variant={view === v ? "default" : "outline"} aria-pressed={view === v} onClick={() => setView(v)}>{v === "diagram" ? "Diagram" : "List"}</Button>
        ))}
      </div>) : undefined}>
      {g.nodes.length === 0 ? <p className="text-sm text-muted-foreground">{g.note}</p> : view === "diagram" ? (
        <Suspense fallback={<p role="status" className="text-sm text-muted-foreground">Loading the diagram.</p>}><SystemDesignDiagram nodes={g.nodes} edges={g.edges} /></Suspense>
      ) : (
        <div className="text-sm">
          <h3 className="font-medium">Elements</h3>
          <ul className="list-disc pl-5">{g.nodes.map((n) => <li key={n.id}>{n.label} — {n.kind} ({BASIS_LABEL[n.basis].toLowerCase()})</li>)}</ul>
          <h3 className="mt-2 font-medium">Connections (inferred)</h3>
          <ul className="list-disc pl-5">{g.edges.map((e, i) => <li key={i}>{label(e.source)} → {label(e.target)}: {e.label}, {EDGE_KIND_LABEL[e.kind]}</li>)}</ul>
        </div>
      )}
      <p className="mt-2 text-xs text-muted-foreground">{g.note}</p>
    </Section>
  );
}

function ComparisonSection({ c }: { c: Comparison }) {
  const rows: [string, typeof c.new][] = [["New since the previous analysis", c.new], ["Fixed since the previous analysis", c.fixed]];
  return (
    <Section title="Since the previous analysis">
      <p className="text-sm">{c.new.length} new, {c.fixed.length} fixed, {c.still_open.length} still open, {c.waived.length} accepted. Previous analysis: {formatDateTime(c.previous_analysed_at)}.</p>
      {rows.filter(([, list]) => list.length > 0).map(([label, list]) => (
        <div key={label} className="mt-2 text-sm"><h3 className="font-medium">{label}</h3><ul className="list-disc pl-5">{list.map((f) => <li key={f.key}>{f.title} <span className="text-xs text-muted-foreground">({f.rule_id})</span></li>)}</ul></div>
      ))}
    </Section>
  );
}

function ReportView({ report, onReport }: { report: DesignReport; onReport: (r: DesignReport) => void }) {
  const a = report.availability;
  return (
    <div className="space-y-4">
      <Summary report={report} />
      {report.comparison && <ComparisonSection c={report.comparison} />}
      <DiagramSection report={report} />
      <Section title="Checklist"><ul className="space-y-2">{report.checklist.map((i) => <Item key={i.id} item={i} reportId={report.id} onReport={onReport} />)}</ul></Section>
      <Section title="Trade-offs in this system">
        {report.trade_offs.length === 0 ? <p className="text-sm text-muted-foreground">No design choice was detected that a trade-off note applies to.</p> : (
          <ul className="space-y-3">{report.trade_offs.map((t) => (
            <li key={t.id} className="rounded-lg border p-3 text-sm">
              <p className="font-medium">{t.title}</p><p className="text-muted-foreground">{t.detected}</p>
              <ul className="mt-2 grid gap-2 sm:grid-cols-2">{t.options.map((o) => (
                <li key={o.name} className="rounded border p-2"><p className="font-medium">{o.name}</p><p><strong>Favours:</strong> {o.favours}</p><p><strong>Costs:</strong> {o.costs}</p></li>
              ))}</ul>
              <p className="mt-2"><strong>Reading for this system:</strong> {t.reading}</p><Evidence rows={t.evidence} />
            </li>))}</ul>)}
      </Section>
      {a && (
        <Section title="What your availability target means">
          <p className="text-sm">At {a.target_percent}% you may be down about <strong>{a.allowed_downtime_per_year}</strong> a year.
            {a.single_points.length ? ` With ${a.single_points.join(" and ")} each at that level and in series, the whole is ${a.combined_percent_in_series}% (about ${a.combined_downtime_per_year} a year).` : ""}</p>
          <p className="mt-1 text-xs text-muted-foreground">{a.note}</p>
        </Section>)}
      <Section title="Download"><DownloadControl label="Download analysis" path={`/system-design/analyses/${report.id}/export`} fallback="system-design-analysis" /></Section>
      <Section title="Limits of this analysis"><ul className="list-disc space-y-1 pl-5 text-sm">{report.limitations.map((l) => <li key={l}>{l}</li>)}</ul></Section>
      <Section title="Sources and credits"><ul className="list-disc space-y-1 pl-5 text-sm">{CREDITS.map((x) => <li key={x}>{x}</li>)}</ul></Section>
    </div>
  );
}

const FIELDS: { key: keyof ConstraintText; label: string; hint: string }[] = [
  { key: "users", label: "Users", hint: "Expected number of users" }, { key: "rps", label: "Requests per second", hint: "Peak, if known" },
  { key: "availability", label: "Availability target (%)", hint: "For example 99.9" }, { key: "dataGb", label: "Data size (GB)", hint: "Current or expected" },
];

function History({ onOpen, current }: { onOpen: (id: string) => void; current: string | null }) {
  const history = useHistory();
  const items = history.data?.items ?? [];
  if (items.length === 0) return null;
  return (
    <Section title="Earlier analyses" className="mb-6">
      <ul className="divide-y text-sm">
        {items.slice(0, 8).map((h) => (
          <li key={h.id} className="flex flex-wrap items-center justify-between gap-2 py-1.5">
            <span>{h.label} · {formatDateTime(h.analysed_at)} · {VERDICT_LABEL[h.verdict]} · {h.findings} findings{h.waived ? `, ${h.waived} accepted` : ""}</span>
            <Button type="button" size="sm" variant="outline" disabled={h.id === current} onClick={() => onOpen(h.id)}>{h.id === current ? "Showing" : "Open"}</Button>
          </li>
        ))}
      </ul>
    </Section>
  );
}

export function SystemDesignWorkspace() {
  const sources = useStandardsSources();
  const analyse = useDesignAnalysis();
  const open = useOpenAnalysis();
  const queryClient = useQueryClient();
  const [value, setValue] = useState("");
  const [text, setText] = useState<ConstraintText>({ users: "", rps: "", availability: "", dataGb: "" });
  const [report, setReport] = useState<DesignReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const sourceId = useId();
  const source = parseSource(value);
  const total = Object.values(sources.groups).reduce((n, g) => n + g.length, 0);

  const run = (e: FormEvent) => {
    e.preventDefault();
    if (!source) return;
    const parsed = parseConstraints(text);
    if ("problem" in parsed) { setError(parsed.problem); return; }
    setError(null); setReport(null);
    analyse.mutate({ source, constraints: parsed.constraints }, {
      onSuccess: (r) => { setReport(r); void queryClient.invalidateQueries({ queryKey: ["system-design-history"] }); },
      onError: (err) => setError(errorMessage(err)),
    });
  };
  const show = (r: DesignReport) => { setReport(r); void queryClient.invalidateQueries({ queryKey: ["system-design-history"] }); };
  const openOld = (id: string) => { setError(null); open.mutate(id, { onSuccess: setReport, onError: (err) => setError(errorMessage(err)) }); };

  return (
    <>
      <form onSubmit={run} className="mb-6 space-y-3 rounded-xl border bg-card p-4" noValidate>
        <div className="space-y-1.5">
          <Label htmlFor={sourceId}>Project to analyse</Label>
          <select id={sourceId} value={value} onChange={(e) => { setValue(e.target.value); setReport(null); setError(null); }} aria-describedby={`${sourceId}-hint`}
            className="h-9 w-full max-w-lg rounded-md border bg-background px-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring">
            <option value="">Choose a project or folder</option>
            {(Object.keys(GROUP_LABEL) as (keyof typeof GROUP_LABEL)[]).filter((k) => sources.groups[k].length > 0).map((k) => (
              <optgroup key={k} label={GROUP_LABEL[k]}>{sources.groups[k].map((o) => <option key={sourceValue(o)} value={sourceValue(o)}>{o.label}</option>)}</optgroup>
            ))}
          </select>
          <p id={`${sourceId}-hint`} className="text-xs text-muted-foreground">
            {sources.pending ? "Loading your projects and folders." : total === 0 ? "No folder is connected yet. Connect a codebase folder to a project, register a folder under Documents, or finish a local repository analysis." : "Folders are read in place; nothing is copied, changed or run."}
          </p>
        </div>
        <fieldset className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <legend className="mb-1 text-sm font-medium">Your scale and targets (optional)</legend>
          {FIELDS.map((f) => (
            <div key={f.key} className="space-y-1">
              <Label htmlFor={`${sourceId}-${f.key}`}>{f.label}</Label>
              <Input id={`${sourceId}-${f.key}`} inputMode="decimal" value={text[f.key]} placeholder={f.hint} onChange={(e) => setText({ ...text, [f.key]: e.target.value })} />
            </div>
          ))}
        </fieldset>
        <p className="text-xs text-muted-foreground">Leave a field blank if you do not know it. Nothing is assumed; a blank field means the matching checks say &ldquo;not determinable&rdquo;.</p>
        <Button type="submit" disabled={!source || analyse.isPending}>
          {analyse.isPending ? <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden /> : null} Analyse design
        </Button>
        {analyse.isPending && <p role="status" className="text-sm text-muted-foreground">Reading the folder. This can take a minute for a large project.</p>}
        {sources.error ? <p role="alert" className="text-sm text-destructive">{errorMessage(sources.error)}</p> : null}
      </form>
      <p role="alert" className="mb-3 min-h-5 text-sm text-destructive">{error}</p>
      <History onOpen={openOld} current={report?.id ?? null} />
      {report ? <ReportView report={report} onReport={show} /> : !analyse.isPending && <EmptyState title="No analysis yet" description="Choose a project and select Analyse design." />}
    </>
  );
}
