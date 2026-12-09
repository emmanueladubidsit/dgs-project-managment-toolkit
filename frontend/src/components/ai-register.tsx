"use client";
// AI use register: list, summary strip, new use and workspace templates (ADR 0022, slice 2).
// The register is advisory: it records judgements and enforces nothing.
import { AlertTriangle, CheckCircle2, CircleAlert, CircleDashed, OctagonAlert, Plus, Sparkles } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { DownloadControl } from "@/components/ai-register-evidence";
import { EmptyState, PageHeader, QueryView, Section } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api";
import {
  CLASS_LABEL, KIND_LABEL, TIER_LABEL, TIER_ORDER, useAiStarters, useAiSummary, useAiUses, useCreateAiUse,
  type Starter, type TierId, type UseKind, type UseRow,
} from "@/lib/ai-governance-register";
import { formatDate } from "@/lib/format";

const SELECT = "ag-target h-9 w-full rounded-lg border bg-background px-2.5 text-sm";
const TIER_ICON = { low: CheckCircle2, moderate: CircleAlert, high: AlertTriangle, very_high: OctagonAlert, incomplete: CircleDashed } as const;

/** Tier shown as icon plus words, so meaning never depends on colour. */
export function TierBadge({ tier, total }: { tier: TierId; total?: number | null }) {
  const Icon = TIER_ICON[tier];
  return (
    <span className="inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-xs font-medium whitespace-nowrap">
      <Icon className="size-3.5" aria-hidden />
      {TIER_LABEL[tier]}{total != null && <> ({total})</>}
    </span>
  );
}

export function AiRegister() {
  const uses = useAiUses();
  const [creating, setCreating] = useState(false);
  const starters = useAiStarters();
  const drafts = starters.data?.starters ?? [];
  return (
    <>
      <PageHeader
        title="AI use register"
        description="Record each AI use, score how critical it is and keep a history of decisions. Advisory only: nothing here blocks or enforces anything."
        actions={<>
          <Button className="ag-target" onClick={() => setCreating((c) => !c)} aria-expanded={creating}><Plus /> New AI use</Button>
          <Button className="ag-target" variant="outline" onClick={() => starters.mutate(undefined)} disabled={starters.isPending}><Sparkles /> Start from a workspace template</Button>
        </>}
      />
      <div className="ag-stack">
        {starters.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(starters.error)}</p>}
        {creating && <NewUseForm onDone={() => setCreating(false)} />}
        {starters.isSuccess && <Templates drafts={drafts} onClose={() => starters.reset()} />}
        <SummaryStrip />
        <Section title="Download register summary" className="ag-card"><DownloadControl label="Download register summary" path="/ai-governance/export" fallback="ai-use-register-summary" /></Section>
        <Section title="AI uses" className="ag-card">
          <QueryView query={uses}>
            {(rows) => rows.length === 0
              ? <EmptyState title="No AI uses recorded yet" description="Add one with New AI use, or start from a template for this workspace's own AI features. Nothing is saved until you choose to keep it." />
              : <UseTable rows={rows} />}
          </QueryView>
        </Section>
        <p className="text-xs text-muted-foreground">The tier bands come from a UK public-sector playbook (CC BY 4.0). They are a starting point, not a standard for your organisation. See the <Link href="/ai-governance" className="underline underline-offset-2">reference library</Link>.</p>
      </div>
    </>
  );
}

function UseTable({ rows }: { rows: UseRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left text-sm">
        <caption className="sr-only">AI uses, most recently changed first</caption>
        <thead>
          <tr>{["AI use", "Tier", "Scored", "Latest decision", "Review by", "Weak evidence"].map((h) => <th key={h} scope="col" className="border-b px-2 py-1.5 font-semibold">{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((u) => (
            <tr key={u.id} className="border-b last:border-0">
              <th scope="row" className="px-2 py-1.5 font-medium">
                <Link href={`/ai-governance/register/${u.id}`} className="underline underline-offset-2">{u.name}</Link>
                <span className="block text-xs font-normal text-muted-foreground">{KIND_LABEL[u.kind]}{u.capability_class && <> · {CLASS_LABEL[u.capability_class]}</>}</span>
              </th>
              <td className="px-2 py-1.5"><TierBadge tier={u.tier} total={u.total} /></td>
              <td className="px-2 py-1.5">{u.scored_count} of 10</td>
              <td className="px-2 py-1.5">{u.latest_outcome ? u.latest_outcome.replaceAll("_", " ") : "None yet"}</td>
              <td className="px-2 py-1.5">{formatDate(u.review_by)}</td>
              <td className="px-2 py-1.5">{u.weak_evidence_count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Stat({ label, children }: { label: string; children: ReactNode }) {
  return <div className="rounded-lg border bg-muted/30 p-2.5"><dt className="text-xs text-muted-foreground">{label}</dt><dd className="text-sm font-medium">{children}</dd></div>;
}

function SummaryStrip() {
  const q = useAiSummary();
  return (
    <Section title="Summary" className="ag-card">
      <QueryView query={q} rows={2}>
        {(s) => (
          <div className="ag-stack">
            <p role="status" className="text-sm">{s.total_uses} AI {s.total_uses === 1 ? "use" : "uses"} recorded.</p>
            <dl className="grid grid-cols-2 gap-2 md:grid-cols-5" aria-label="AI uses by tier">
              {TIER_ORDER.map((t) => <Stat key={t} label={TIER_LABEL[t]}><span className="inline-flex items-center gap-1">{(() => { const I = TIER_ICON[t]; return <I className="size-3.5" aria-hidden />; })()}{s.by_tier[t] ?? 0}</span></Stat>)}
            </dl>
            <dl className="grid gap-2 md:grid-cols-3">
              <Stat label="Without a decision">
                {s.uses_without_decision.length === 0 ? "None" : <ul className="list-disc pl-4 font-normal">{s.uses_without_decision.map((u) => <li key={u.id}><Link href={`/ai-governance/register/${u.id}`} className="underline underline-offset-2">{u.name}</Link></li>)}</ul>}
              </Stat>
              <Stat label="Overdue reviews">
                {s.overdue_reviews.length === 0 ? "None" : <ul className="list-disc pl-4 font-normal">{s.overdue_reviews.map((u) => <li key={u.id}><Link href={`/ai-governance/register/${u.id}`} className="underline underline-offset-2">{u.name}</Link> ({u.days_overdue} {u.days_overdue === 1 ? "day" : "days"} overdue)</li>)}</ul>}
              </Stat>
              <Stat label="Weak evidence">
                {s.weak_evidence.scores_affected} {s.weak_evidence.scores_affected === 1 ? "score" : "scores"} across {s.weak_evidence.uses_affected} {s.weak_evidence.uses_affected === 1 ? "use" : "uses"}
              </Stat>
            </dl>
          </div>
        )}
      </QueryView>
    </Section>
  );
}

function NewUseForm({ onDone }: { onDone: () => void }) {
  const router = useRouter();
  const create = useCreateAiUse();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [kind, setKind] = useState<UseKind>("other");
  const fieldError = name.trim() === "" && create.isError ? "Give the AI use a name." : null;
  return (
    <Section title="New AI use" className="ag-card">
      <form
        className="ag-stack"
        onSubmit={(e) => {
          e.preventDefault();
          create.mutate({ name, description, kind }, { onSuccess: (u) => { onDone(); router.push(`/ai-governance/register/${u.id}`); } });
        }}
      >
        <div className="space-y-1.5">
          <Label htmlFor="new-use-name">Name (required)</Label>
          <Input id="new-use-name" className="ag-target" value={name} onChange={(e) => setName(e.target.value)} aria-invalid={!!fieldError} aria-describedby={fieldError ? "new-use-name-err" : undefined} />
          {fieldError && <p id="new-use-name-err" className="text-sm text-destructive">{fieldError}</p>}
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="new-use-kind">Kind</Label>
          <select id="new-use-kind" className={SELECT} value={kind} onChange={(e) => setKind(e.target.value as UseKind)}>
            {(Object.keys(KIND_LABEL) as UseKind[]).map((k) => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}
          </select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="new-use-description">Description</Label>
          <Textarea id="new-use-description" value={description} onChange={(e) => setDescription(e.target.value)} />
          <p className="text-xs text-muted-foreground">Describe what it is used for. Do not paste prompts, code or secrets.</p>
        </div>
        {create.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(create.error)}</p>}
        <div className="flex gap-2">
          <Button type="submit" className="ag-target" disabled={create.isPending}>Create AI use</Button>
          <Button type="button" variant="outline" className="ag-target" onClick={onDone}>Cancel</Button>
        </div>
      </form>
    </Section>
  );
}

/** Drafts returned by POST /uses/starters. Nothing is saved until the owner chooses Keep. */
function Templates({ drafts, onClose }: { drafts: Starter[]; onClose: () => void }) {
  const router = useRouter();
  const create = useCreateAiUse();
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const shown = drafts.filter((d) => !hidden.has(d.name));
  return (
    <Section title="Workspace templates (not saved)" className="ag-card" actions={<Button size="sm" variant="outline" onClick={onClose}>Close templates</Button>}>
      <p className="mb-2 text-sm">These are drafts for this workspace&apos;s own AI features. <strong>Nothing is saved</strong> until you choose Keep, and none is scored, so no tier is assumed.</p>
      {create.isError && <p role="alert" className="mb-2 text-sm text-destructive">{errorMessage(create.error)}</p>}
      {shown.length === 0 ? <p className="text-sm text-muted-foreground">No templates left.</p> : (
        <ul className="ag-stack">
          {shown.map((d) => (
            <li key={d.name} className="rounded-lg border p-3">
              <p className="font-medium">{d.name}</p>
              <p className="text-sm">{d.description}</p>
              <p className="text-xs text-muted-foreground">{KIND_LABEL[d.kind]}{d.capability_class && <> · {CLASS_LABEL[d.capability_class]}</>} · Suggested autonomy level {d.suggested_autonomy_level} (you set the real one after keeping it)</p>
              <div className="mt-2 flex gap-2">
                <Button size="sm" className="ag-target" disabled={create.isPending} aria-label={`Keep ${d.name}`}
                  onClick={() => create.mutate({ name: d.name, description: d.description, kind: d.kind, capability_class: d.capability_class }, { onSuccess: (u) => router.push(`/ai-governance/register/${u.id}`) })}>Keep</Button>
                <Button size="sm" variant="outline" className="ag-target" aria-label={`Discard ${d.name}`} onClick={() => setHidden(new Set(hidden).add(d.name))}>Discard</Button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}
