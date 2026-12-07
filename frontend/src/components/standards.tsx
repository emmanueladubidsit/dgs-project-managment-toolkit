"use client";
// Project standards adoption, slice 1 (ADR 0020): choose a connected project, review it, tick
// recommendations, preview every file. Nothing is written here; applying arrives in slice 2.
// Everything that comes from a project is shown as plain text (React escapes it).
import { Info, Loader2, Lock, ShieldCheck } from "lucide-react";
import { useId, useMemo, useState, type FormEvent } from "react";
import { EmptyState, Section } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { errorMessage } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import {
  EFFORT_LABEL, FOLDER_NAME_HINT, folderNameProblem, parseSource, PHASE_LABEL, RISK_LABEL, sourceValue, TARGET_LABEL,
  usePreview, useRecommend, useStandardsSources,
  type AgentTarget, type PointerFile, type PreviewResult, type RecommendResult, type Recommendation,
} from "@/lib/standards";

const CHECKBOX = "size-4 accent-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";
const GROUP_LABEL = { project: "Connected projects", folder: "Registered folders", analysis: "Local analyses (stored review)" } as const;

export function StandardsNote() {
  return (
    <aside aria-label="What this page does" className="mb-4 flex gap-2 rounded-xl border bg-muted/40 p-3 text-sm">
      <ShieldCheck className="mt-0.5 size-4 shrink-0 text-info" aria-hidden />
      <p>
        This page reviews a project, recommends changes and shows exactly which files a standards folder would contain.
        The project is only read: nothing is written, changed or run, and project text is shown as plain text.
      </p>
    </aside>
  );
}

function Chip({ children }: { children: string }) {
  return <span className="inline-flex items-center rounded-md border px-1.5 py-0.5 text-xs font-medium whitespace-nowrap">{children}</span>;
}

function StackSummary({ result }: { result: RecommendResult }) {
  const s = result.stack;
  const rows: [string, string | null][] = [
    ["Language", s.language], ["Frameworks", s.frameworks.join(", ") || null], ["Test runner", s.test_runner],
    ["Package manager", s.package_manager], ["Lint", s.lint_tools.join(", ") || null], ["Format", s.format_tools.join(", ") || null],
  ];
  return (
    <Section title="Detected stack">
      <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
        {rows.map(([k, v]) => (<div key={k} className="contents"><dt className="text-muted-foreground">{k}</dt><dd>{v ?? "Not detected"}</dd></div>))}
      </dl>
      {s.note && <p className="mt-2 flex items-center gap-1.5 text-xs text-muted-foreground"><Info className="size-3" aria-hidden /> {s.note}</p>}
      <p className="mt-2 text-xs text-muted-foreground">
        Review of {result.source.label}: {result.review.summary?.total ?? 0} finding(s)
        {result.review.generated_at ? `, ${formatDateTime(result.review.generated_at)}` : ""}
        {result.review.reused_analysis ? " (stored analysis review)" : ""}. Static review only: nothing was executed.
      </p>
      {!result.review.code_map_available && <p role="status" className="mt-1 text-xs text-muted-foreground">The code map was not available, so structural rules did not run.</p>}
    </Section>
  );
}

function Conventions({ result }: { result: RecommendResult }) {
  return (
    <Section title="Conventions the project already has">
      {result.existing_conventions.length === 0 ? <p className="text-sm text-muted-foreground">None were detected.</p> : (
        <ul className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
          {result.existing_conventions.map((c) => <li key={c.id}><span className="font-medium">{c.label}:</span> {c.detail}</li>)}
        </ul>
      )}
      <p className="mt-2 text-xs text-muted-foreground">These are kept. Recommendations are made only for gaps.</p>
    </Section>
  );
}

function RecommendationRow({ rec, checked, onChange }: { rec: Recommendation; checked: boolean; onChange: (v: boolean) => void }) {
  const id = useId();
  return (
    <li className="rounded-xl border bg-card p-3">
      <div className="flex items-start gap-2">
        <input id={id} type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className={`${CHECKBOX} mt-1`} aria-describedby={`${id}-why`} />
        <div className="min-w-0 flex-1">
          <Label htmlFor={id} className="font-semibold">{rec.title}</Label>
          <p className="mt-1 flex flex-wrap gap-1.5">
            <Chip>{EFFORT_LABEL[rec.effort]}</Chip><Chip>{RISK_LABEL[rec.risk]}</Chip>
            {rec.advice_only && <Chip>Owner action: advice only</Chip>}
            {rec.default_selected ? <Chip>Ticked by default</Chip> : null}
          </p>
          <p id={`${id}-why`} className="mt-1 text-sm">{rec.reason}</p>
          {rec.finding_rule_ids.length > 0 && (
            <p className="mt-1 text-xs text-muted-foreground">Review rules: {rec.finding_rule_ids.map((r) => <code key={r} className="mr-1 break-all">{r}</code>)}</p>
          )}
          <p className="mt-1 text-xs text-muted-foreground">Adds to the plan: {rec.plan_step.action}</p>
        </div>
      </div>
    </li>
  );
}

function Recommendations({ result, selected, setSelected }: { result: RecommendResult; selected: Set<string>; setSelected: (s: Set<string>) => void }) {
  const phases = Object.keys(PHASE_LABEL).filter((p) => result.recommendations.some((r) => r.phase === p));
  if (result.recommendations.length === 0) {
    return <EmptyState title="No gaps found" description="Every check this page makes passed, so there is nothing to recommend. You can still preview the standards folder." />;
  }
  const toggle = (id: string, on: boolean) => { const next = new Set(selected); if (on) next.add(id); else next.delete(id); setSelected(next); };
  return (
    <div className="space-y-4">
      {phases.map((p) => (
        <section key={p} aria-label={PHASE_LABEL[p]}>
          <h3 className="mb-2 text-sm font-semibold">{PHASE_LABEL[p]}</h3>
          <ul className="space-y-2">
            {result.recommendations.filter((r) => r.phase === p).map((r) => <RecommendationRow key={r.id} rec={r} checked={selected.has(r.id)} onChange={(v) => toggle(r.id, v)} />)}
          </ul>
        </section>
      ))}
    </div>
  );
}

function PreviewView({ preview }: { preview: PreviewResult }) {
  return (
    <Section title="Preview of the files">
      <p className="mb-2 text-sm">
        Nothing has been written. These are the exact files, with their full text and SHA-256, that would be created
        ({preview.files.length} files, {(preview.total_bytes / 1024).toFixed(1)} KB of {(preview.max_bytes / 1024).toFixed(0)} KB).
      </p>
      {preview.warnings.length > 0 && (
        <ul aria-label="Warnings" className="mb-3 space-y-1 text-sm">
          {preview.warnings.map((w) => <li key={w} className="flex gap-1.5"><span className="font-medium">Note:</span> {w}</li>)}
        </ul>
      )}
      <ul className="space-y-2">
        {preview.files.map((f) => (
          <li key={f.path} className="rounded-xl border bg-card">
            <details>
              <summary className="cursor-pointer px-3 py-2 text-sm font-medium focus-visible:outline-2 focus-visible:outline-ring">
                <code className="break-all">{f.path}</code>{" "}
                <span className="font-normal text-muted-foreground">{f.kind === "pointer" ? "pointer file in the project root" : "standards folder"}, {f.size} bytes</span>
              </summary>
              <p className="px-3 text-xs text-muted-foreground">SHA-256 <code className="break-all">{f.sha256}</code></p>
              <pre className="m-3 max-h-96 overflow-auto rounded-md bg-muted/50 p-3 text-xs whitespace-pre-wrap break-words" tabIndex={0} aria-label={`Text of ${f.path}`}>{f.text}</pre>
            </details>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-sm">After applying, give your agent this sentence:</p>
      <blockquote className="mt-1 border-l-2 pl-3 text-sm italic">{preview.handover}</blockquote>
      <div className="mt-4 flex flex-wrap items-center gap-3 rounded-xl border border-dashed p-3" aria-label="Apply">
        <Button type="button" disabled aria-describedby="apply-note"><Lock aria-hidden /> Apply</Button>
        <p id="apply-note" className="text-sm text-muted-foreground">Applying is not available yet (slice 2). This page never writes into a project.</p>
      </div>
    </Section>
  );
}

export function StandardsWorkspace() {
  const sources = useStandardsSources();
  const recommend = useRecommend();
  const previewMutation = usePreview();
  const [value, setValue] = useState("");
  const [targets, setTargets] = useState<Set<AgentTarget>>(new Set(["claude_code", "generic"]));
  const [result, setResult] = useState<RecommendResult | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [folder, setFolder] = useState("");
  const [pointers, setPointers] = useState<Set<PointerFile>>(new Set());
  const [preview, setPreview] = useState<PreviewResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const ids = { source: useId(), folder: useId(), targets: useId() };
  const total = Object.values(sources.groups).reduce((n, g) => n + g.length, 0);
  const source = parseSource(value);
  const targetList = useMemo(() => (["claude_code", "generic"] as AgentTarget[]).filter((t) => targets.has(t)), [targets]);
  const folderProblem = folder ? folderNameProblem(folder) : null;

  const changed = () => setPreview(null); // a preview is only valid for the choices that produced it
  const review = (e: FormEvent) => {
    e.preventDefault();
    if (!source || targetList.length === 0) return;
    setError(null); setResult(null); setPreview(null);
    recommend.mutate({ source, agent_targets: targetList }, {
      onSuccess: (r) => {
        setResult(r);
        setSelected(new Set(r.recommendations.filter((x) => x.default_selected).map((x) => x.id)));
        setFolder(r.folder.default_name);
        setPointers(new Set());
      },
      onError: (err) => setError(errorMessage(err)),
    });
  };
  const showPreview = () => {
    if (!result || !source || folderProblem) return;
    setError(null);
    previewMutation.mutate({
      source, agent_targets: targetList, selected: result.recommendations.filter((r) => selected.has(r.id)).map((r) => r.id),
      folder_name: folder, pointer_files: [...pointers],
    }, { onSuccess: setPreview, onError: (err) => setError(errorMessage(err)) });
  };
  const toggleTarget = (t: AgentTarget, on: boolean) => {
    const next = new Set(targets); if (on) next.add(t); else next.delete(t); setTargets(next); setResult(null); setPreview(null);
  };

  return (
    <>
      <form onSubmit={review} className="mb-6 space-y-3 rounded-xl border bg-card p-4" noValidate>
        <div className="space-y-1.5">
          <Label htmlFor={ids.source}>Project to review</Label>
          <select id={ids.source} value={value} onChange={(e) => { setValue(e.target.value); setResult(null); setPreview(null); setError(null); }}
            className="h-9 w-full max-w-lg rounded-md border bg-background px-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring" aria-describedby={`${ids.source}-hint`}>
            <option value="">Choose a project or folder</option>
            {(Object.keys(GROUP_LABEL) as (keyof typeof GROUP_LABEL)[]).filter((k) => sources.groups[k].length > 0).map((k) => (
              <optgroup key={k} label={GROUP_LABEL[k]}>
                {sources.groups[k].map((o) => <option key={sourceValue(o)} value={sourceValue(o)}>{o.label}</option>)}
              </optgroup>
            ))}
          </select>
          <p id={`${ids.source}-hint`} className="text-xs text-muted-foreground">
            {sources.pending ? "Loading your projects and folders." : total === 0
              ? "No folder is connected yet. Connect a codebase folder to a project, register a folder under Documents, or finish a local repository analysis."
              : "Folders are read in place; nothing is copied, changed or run."}
          </p>
        </div>
        <fieldset className="flex flex-wrap gap-x-5 gap-y-1">
          <legend className="mb-1 text-sm font-medium">Agent targets</legend>
          {(["claude_code", "generic"] as AgentTarget[]).map((t) => (
            <label key={t} className="flex cursor-pointer items-center gap-2 text-sm">
              <input type="checkbox" checked={targets.has(t)} onChange={(e) => toggleTarget(t, e.target.checked)} className={CHECKBOX} /> {TARGET_LABEL[t]}
            </label>
          ))}
        </fieldset>
        <Button type="submit" disabled={!source || targetList.length === 0 || recommend.isPending}>
          {recommend.isPending ? <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden /> : null} Run review
        </Button>
        {recommend.isPending && <p role="status" className="text-sm text-muted-foreground">Reviewing the folder. This can take a minute for a large project.</p>}
        {sources.error ? <p role="alert" className="text-sm text-destructive">{errorMessage(sources.error)}</p> : null}
      </form>
      <p role="alert" className="mb-3 min-h-5 text-sm text-destructive">{error}</p>

      {result && (
        <div className="space-y-4">
          <StackSummary result={result} />
          <Conventions result={result} />
          <Section title="Recommendations">
            <Recommendations result={result} selected={selected} setSelected={(s) => { setSelected(s); changed(); }} />
          </Section>
          <Section title="Folder and pointer files">
            <div className="max-w-md space-y-1.5">
              <Label htmlFor={ids.folder}>Standards folder name</Label>
              <Input id={ids.folder} value={folder} onChange={(e) => { setFolder(e.target.value); changed(); }} autoComplete="off" spellCheck={false}
                aria-invalid={!!folderProblem || undefined} aria-describedby={`${ids.folder}-hint`} />
              <p id={`${ids.folder}-hint`} className="text-xs text-muted-foreground">
                {folderProblem ?? (result.folder.problem && folder === result.folder.default_name ? result.folder.problem : `${FOLDER_NAME_HINT} It must not already exist in the project.`)}
              </p>
            </div>
            <fieldset className="mt-3 space-y-1">
              <legend className="mb-1 text-sm font-medium">Optional pointer files in the project root</legend>
              {result.pointer_files.map((p) => (
                <label key={p.file} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" disabled={p.exists} checked={pointers.has(p.file)} className={CHECKBOX}
                    onChange={(e) => { const n = new Set(pointers); if (e.target.checked) n.add(p.file); else n.delete(p.file); setPointers(n); changed(); }} />
                  <code>{p.file}</code> says only “read the standards folder first”
                  {p.exists ? <span className="text-muted-foreground"> (already exists; it will be left unchanged)</span> : null}
                </label>
              ))}
            </fieldset>
            <Button type="button" className="mt-4" onClick={showPreview} disabled={!!folderProblem || !folder || previewMutation.isPending}>
              {previewMutation.isPending ? <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden /> : null} Preview files
            </Button>
          </Section>
          {preview && <PreviewView preview={preview} />}
        </div>
      )}
    </>
  );
}


