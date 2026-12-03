"use client";
// Repository analyzer (ADR 0013): link form, history list and the live status stepper.
import { AlertTriangle, Check, Circle, Copy, Info, Loader2, Lock, ShieldCheck, Trash2, X } from "lucide-react";
import Link from "next/link";
import { useId, useState, type FormEvent } from "react";
import { toast } from "sonner";
import { EmptyState, QueryView } from "@/components/common";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { TextField } from "@/components/form-fields";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatDateTime } from "@/lib/format";
import { useCreateRepoAnalysis, useDeleteRepoAnalysis, useRepoAnalyses } from "@/lib/queries-library";
import {
  analysisName, createErrorMessage, deleteErrorMessage, githubLinkProblem, isActive, isFinished,
  shortSha, statusText, stepperSteps, STATUS_DESCRIPTION,
} from "@/lib/repo-analysis";
import type { AiNotice, RepoAnalysisSummary, RepoCreateInput, RepoSourceKind } from "@/lib/types";
import { cn } from "@/lib/utils";

export function PrivacyNote() {
  return (
    <aside aria-label="Privacy" className="mb-4 flex gap-2 rounded-xl border bg-muted/40 p-3 text-sm">
      <ShieldCheck className="mt-0.5 size-4 shrink-0 text-info" aria-hidden />
      <p>
        Repository text is treated as untrusted: it is shown as plain text and nothing in it is run, installed or built.
        Short excerpts leave this machine only if you have chosen a remote AI service; with AI off or in copy-and-paste mode
        they stay here until you paste them yourself.
      </p>
    </aside>
  );
}

const CHIP: Record<string, string> = {
  done: "border-success/30 bg-success/10 text-success",
  failed: "border-destructive/30 bg-destructive/10 text-destructive",
};

/** Status chip: text label plus an icon, never colour alone. */
export function AnalysisStatusChip({ status }: { status: string }) {
  const Icon = status === "done" ? Check : status === "failed" ? X : isActive(status) && STATUS_DESCRIPTION[status] ? Loader2 : Circle;
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-xs font-medium whitespace-nowrap", CHIP[status] ?? "border-info/30 bg-info/10 text-info")}>
      <Icon className={cn("size-3", Icon === Loader2 && "animate-spin motion-reduce:animate-none")} aria-hidden />
      {statusText(status)}
    </span>
  );
}

/** Where an allowed AI run sends data. A remote service gets stronger wording and a warning tone. */
export function AiNoticeBanner({ notice, onDismiss }: { notice: AiNotice; onDismiss?: () => void }) {
  if (!notice.allowed) return null;
  return (
    <div role="status" aria-label="AI use for this run" className={cn("mb-4 flex items-start gap-2 rounded-xl border p-3 text-sm", notice.remote ? "border-warning/50 bg-warning/10" : "border-info/30 bg-info/10")}>
      {notice.remote ? <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden /> : <Info className="mt-0.5 size-4 shrink-0" aria-hidden />}
      <div className="min-w-0 flex-1">
        <p className="font-medium">{notice.remote ? "AI drafts are allowed — data leaves this computer" : "AI drafts are allowed for this run"}</p>
        <p className="break-words">{notice.message}</p>
        <p className="text-xs text-muted-foreground">Code is never sent; AI text is labelled as a draft awaiting your review.</p>
      </div>
      {onDismiss && <Button type="button" size="sm" variant="ghost" onClick={onDismiss} aria-label="Dismiss the AI notice"><X aria-hidden /></Button>}
    </div>
  );
}

const SOURCES: { value: RepoSourceKind; label: string }[] = [
  { value: "github", label: "GitHub link" },
  { value: "local", label: "Local folder" },
];

export function NewAnalysisForm() {
  const [kind, setKind] = useState<RepoSourceKind>("github");
  const [url, setUrl] = useState("");
  const [path, setPath] = useState("");
  const [allowAi, setAllowAi] = useState(false); // AI on a private folder is opt-in for every run
  const [serverError, setServerError] = useState<string | null>(null);
  const [notice, setNotice] = useState<AiNotice | null>(null);
  const create = useCreateRepoAnalysis();
  const groupId = useId();
  const pathId = useId();
  const aiId = useId();
  const local = kind === "local";
  const problem = local ? null : githubLinkProblem(url);
  const ready = local ? !!path.trim() : !!url.trim() && !problem;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    setServerError(null);
    setNotice(null);
    const body: RepoCreateInput = local ? { source: "local", path: path.trim(), allow_ai: allowAi } : { url: url.trim() };
    create.mutate(body, {
      onSuccess: (a) => {
        setUrl(""); setPath(""); setAllowAi(false);
        if (local && a.ai_notice?.allowed) setNotice(a.ai_notice);
      },
      onError: (err) => setServerError(createErrorMessage(err, kind)),
    });
  };
  const choose = (k: RepoSourceKind) => { setKind(k); setServerError(null); };
  return (
    <>
      {notice && <AiNoticeBanner notice={notice} onDismiss={() => setNotice(null)} />}
      <form onSubmit={submit} className="mb-6 space-y-3 rounded-xl border bg-card p-4" noValidate>
        <fieldset className="flex flex-wrap gap-x-5 gap-y-1">
          <legend className="mb-1 text-sm font-medium">Source</legend>
          {SOURCES.map((o) => (
            <label key={o.value} className="flex cursor-pointer items-center gap-2 text-sm">
              <input type="radio" name={groupId} value={o.value} checked={kind === o.value} onChange={() => choose(o.value)}
                className="size-4 accent-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring" />
              {o.label}
            </label>
          ))}
        </fieldset>
        <div className="flex flex-wrap items-end gap-3">
          {local ? (
            <div className="min-w-72 flex-1 space-y-1.5">
              <Label htmlFor={pathId}>Folder path</Label>
              <Input id={pathId} value={path} onChange={(e) => { setPath(e.target.value); setServerError(null); }}
                placeholder="/Users/you/code/repository" autoComplete="off" spellCheck={false}
                aria-describedby={`${pathId}-hint`} aria-invalid={!!serverError || undefined} />
              <p id={`${pathId}-hint`} className="text-xs text-muted-foreground">
                Folder of a repository you have cloned on this computer. Read in place; nothing is copied, changed or run.
              </p>
            </div>
          ) : (
            <TextField className="min-w-72 flex-1" label="GitHub repository link" value={url} onChange={(v) => { setUrl(v); setServerError(null); }}
              placeholder="https://github.com/owner/repository" type="url"
              hint="Public repositories only. Only the link form above is accepted; the server checks it again." />
          )}
          <Button type="submit" disabled={!ready || create.isPending}>
            {create.isPending ? <Loader2 className="animate-spin" aria-hidden /> : null} {local ? "Review folder" : "Analyse repository"}
          </Button>
        </div>
        {local && (
          <div className="flex items-start gap-2">
            <input id={aiId} type="checkbox" checked={allowAi} onChange={(e) => setAllowAi(e.target.checked)} aria-describedby={`${aiId}-hint`}
              className="mt-0.5 size-4 accent-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring" />
            <div>
              <Label htmlFor={aiId}>Allow AI drafts for this run</Label>
              <p id={`${aiId}-hint`} className="text-xs text-muted-foreground">
                Off: no AI is used. On: names, signatures and first documentation lines — never code — go to the configured AI service.
              </p>
            </div>
          </div>
        )}
        {local && <p className="flex items-center gap-1.5 text-xs text-muted-foreground"><Lock className="size-3" aria-hidden /> Describes a private repository — exports are marked Confidential.</p>}
        <p role="status" className="min-h-5 text-sm text-destructive">{problem ?? serverError}</p>
      </form>
    </>
  );
}

/** Detail header extras for a local folder: the full path (detail only), with a copy button, and the confidentiality note. */
export function LocalSourceDetails({ path }: { path: string | null | undefined }) {
  const [copied, setCopied] = useState("");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(path ?? "");
      setCopied("Folder path copied.");
    } catch {
      setCopied("");
      toast.error("Could not copy automatically. Select the path and copy it yourself.");
    }
  };
  return (
    <div className="mb-4 space-y-1 rounded-xl border bg-card p-3 text-sm">
      {path && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-muted-foreground">Folder:</span>
          <code className="min-w-0 break-all">{path}</code>
          <Button type="button" size="sm" variant="outline" onClick={copy} aria-label="Copy the folder path"><Copy aria-hidden /> Copy</Button>
          <span role="status" aria-live="polite" className="text-xs text-muted-foreground">{copied}</span>
        </div>
      )}
      <p className="flex items-center gap-1.5 text-xs text-muted-foreground"><Lock className="size-3" aria-hidden /> Describes a private repository — exports are marked Confidential.</p>
    </div>
  );
}

/** Text badge (never colour alone) telling a local folder from a GitHub repository. */
export function SourceBadge({ kind }: { kind: string | undefined }) {
  const local = kind === "local";
  return <span className="ml-2 inline-flex items-center rounded-md border px-1.5 py-0.5 align-middle text-xs font-medium">{local ? "Local" : "GitHub"}</span>;
}

function HistoryRow({ a }: { a: RepoAnalysisSummary }) {
  const del = useDeleteRepoAnalysis();
  const [error, setError] = useState<string | null>(null);
  const running = isActive(a.status);
  const name = analysisName(a);
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl border bg-card p-3">
      <div className="min-w-0 flex-1">
        <Link href={`/repo-analyzer/${a.id}`} className="font-semibold hover:underline">{name}</Link>
        <SourceBadge kind={a.source_kind} />
        <p className="text-xs text-muted-foreground">
          {shortSha(a.commit_sha) ? <>Commit <code>{shortSha(a.commit_sha)}</code> · </> : null}
          Started {formatDateTime(a.created_at)}
        </p>
        {error && <p role="alert" className="text-xs text-destructive">{error}</p>}
      </div>
      <AnalysisStatusChip status={a.status} />
      <ConfirmDialog title={`Delete the analysis of ${name}?`}
        description="The stored report is removed. The repository itself is not affected."
        trigger={<Button variant="ghost" size="sm" disabled={running} aria-label={`Delete analysis of ${name}`}
          title={running ? "Wait for the analysis to finish before deleting it." : undefined}><Trash2 aria-hidden /> Delete</Button>}
        onConfirm={() => { setError(null); del.mutate(a.id, { onError: (e) => setError(deleteErrorMessage(e)) }); }} />
    </li>
  );
}

export function AnalysisHistory() {
  const list = useRepoAnalyses();
  return (
    <QueryView query={list}>
      {(items) => items.length === 0 ? (
        <EmptyState title="No analyses yet" description="Paste a public GitHub link, or choose a local folder, above to analyse your first repository." />
      ) : (
        <ul className="space-y-2" aria-label="Analysis history, newest first">{items.map((a) => <HistoryRow key={a.id} a={a} />)}</ul>
      )}
    </QueryView>
  );
}

/** Live progress. The status is announced politely to screen readers whenever it changes. */
export function StatusStepper({ status, error, sourceKind = "github" }: { status: string; error?: string | null; sourceKind?: string }) {
  const steps = stepperSteps(status, sourceKind);
  return (
    <div className="mb-4 rounded-xl border bg-card p-4">
      <ol className="flex flex-wrap gap-x-6 gap-y-2" aria-label="Analysis progress">
        {steps.map((s) => (
          <li key={s.key} className={cn("flex items-center gap-1.5 text-sm", s.state === "upcoming" && "text-muted-foreground", s.state === "current" && "font-semibold", s.state === "failed" && "font-semibold text-destructive")}
            aria-current={s.state === "current" ? "step" : undefined}>
            {s.state === "complete" ? <Check className="size-4 text-success" aria-hidden />
              : s.state === "failed" ? <AlertTriangle className="size-4" aria-hidden />
              : s.state === "current" ? <Loader2 className={cn("size-4 text-primary", !isFinished(status) && "animate-spin motion-reduce:animate-none")} aria-hidden />
              : <Circle className="size-4" aria-hidden />}
            {s.label}
            <span className="sr-only"> — {s.state === "complete" ? "complete" : s.state === "current" ? "in progress" : s.state === "failed" ? "failed" : "not started"}</span>
          </li>
        ))}
      </ol>
      <p role="status" aria-live="polite" className="mt-2 text-sm text-muted-foreground">
        {statusText(status)}. {STATUS_DESCRIPTION[status] ?? ""}
      </p>
      {status === "failed" && (
        <p role="alert" className="mt-2 rounded-md border border-destructive/30 bg-destructive/5 p-2 text-sm">
          {error || "The analysis failed. No further detail was recorded."}
        </p>
      )}
    </div>
  );
}
