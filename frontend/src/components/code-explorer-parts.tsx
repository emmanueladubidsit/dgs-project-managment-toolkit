"use client";
// Shared pieces of the code map explorer (ADR 0014): XP bar, save status, node detail panel, the
// outline (the screen-reader and low-motion alternative to the canvas) and copy-and-paste mode for
// explanations. Every repository-derived string is rendered as plain text (React escapes it).
import {
  Box, Braces, ChevronDown, ChevronRight, CircleCheck, Copy, EyeOff, FileCode, Folder, Package, RefreshCw,
} from "lucide-react";
import { useId, useState, useSyncExternalStore, type ReactNode } from "react";
import { toast } from "sonner";
import { Section } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  EDGE_EXPLANATION, EDGE_LABEL, EDGE_ORDER, KIND_LABEL, visitedLabel, type NeighbourLink, type NodeDetail, type VisibleRow,
} from "@/lib/code-map";
import { gainAnnouncement, SAVE_TEXT, xpDisplay, type SaveState } from "@/lib/code-progress";
import { usePasteExplanations } from "@/lib/queries-library";
import { pasteErrorMessage, sectionSourceLabel } from "@/lib/repo-analysis";
import type { CodeNodeKind, CodePromptPack, ExplorerProgress } from "@/lib/types";
import { cn } from "@/lib/utils";

// ------------------------------------------------------------------ motion preference
const QUERY = "(prefers-reduced-motion: reduce)";
const subscribe = (cb: () => void) => {
  if (typeof window === "undefined" || !window.matchMedia) return () => undefined;
  const mq = window.matchMedia(QUERY);
  mq.addEventListener?.("change", cb);
  return () => mq.removeEventListener?.("change", cb);
};
/** True when the user asked the system for less motion. Canvas moves and XP animations check this. */
export function useReducedMotion(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => (typeof window !== "undefined" && !!window.matchMedia && window.matchMedia(QUERY).matches),
    () => false,
  );
}

// ------------------------------------------------------------------ node kind icons and state
export function KindIcon({ kind, className }: { kind: CodeNodeKind | "group"; className?: string }) {
  const c = cn("size-4 shrink-0", className);
  switch (kind) {
    case "folder": return <Folder className={c} aria-hidden />;
    case "file": return <FileCode className={c} aria-hidden />;
    case "external": case "group": return <Package className={c} aria-hidden />;
    case "class": return <Box className={c} aria-hidden />;
    default: return <Braces className={c} aria-hidden />;
  }
}

/** Explored / Unexplored with an icon and words, so state is never colour alone. */
export function VisitedBadge({ visited, className }: { visited: boolean; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1 text-xs", visited ? "font-medium text-success" : "text-muted-foreground", className)}>
      {visited ? <CircleCheck className="size-3.5" aria-hidden /> : <EyeOff className="size-3.5" aria-hidden />}
      {visitedLabel(visited)}
    </span>
  );
}

// ------------------------------------------------------------------ XP bar (values come from the server)
export function XpBar({ progress }: { progress: ExplorerProgress | null }) {
  const [seen, setSeen] = useState<ExplorerProgress | null>(progress);
  const [message, setMessage] = useState("");
  if (progress && progress !== seen) { // adjusting state while rendering: announce a gain once
    const m = gainAnnouncement(seen, progress);
    setSeen(progress);
    if (m) setMessage(m);
  }
  if (!progress) return <div className="rounded-xl border bg-card p-3 text-sm text-muted-foreground">Loading your progress…</div>;
  const x = xpDisplay(progress);
  return (
    <div className="rounded-xl border bg-card p-3" data-testid="xp-bar">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm"><span className="font-semibold">Level {x.level}</span> · {x.title}</p>
        <p className="text-sm tabular-nums">{x.xp} XP</p>
      </div>
      <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-muted" role="progressbar" aria-label="Progress to the next level"
        aria-valuemin={x.floor} aria-valuemax={x.ceiling} aria-valuenow={Math.min(x.xp, x.ceiling)}
        aria-valuetext={`${x.xp} of ${x.ceiling} XP`}>
        <div className="h-full rounded-full bg-primary motion-safe:transition-[width] motion-safe:duration-500" style={{ width: `${x.percent}%` }} />
      </div>
      <p className="mt-1 text-xs text-muted-foreground">{x.remaining} XP to level {x.level + 1}</p>
      <p role="status" aria-live="polite" className="mt-1 min-h-4 text-xs font-medium text-primary">{message}</p>
    </div>
  );
}

// ------------------------------------------------------------------ save status
export function SaveStatus({ state, error, onRetry }: { state: SaveState; error: string | null; onRetry: () => void }) {
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
      <p role="status" aria-live="polite">
        {state === "error" ? (error ?? SAVE_TEXT.error) : SAVE_TEXT[state]}
      </p>
      {state === "error" && (
        <Button type="button" size="sm" variant="outline" onClick={onRetry}><RefreshCw aria-hidden /> Retry saving</Button>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ node detail
function NeighbourList({ title, links, more, onJump }: { title: string; links: NeighbourLink[]; more: number; onJump: (id: string) => void }) {
  return (
    <div>
      <h4 className="text-xs font-medium text-muted-foreground">{title}</h4>
      {links.length === 0 ? <p className="text-sm text-muted-foreground">None recorded.</p> : (
        <ul className="mt-1 space-y-0.5 text-sm">
          {links.map((l) => (
            <li key={`${l.id}-${l.edgeKind}`}>
              <button type="button" onClick={() => onJump(l.id)} className="rounded-sm text-left font-mono text-xs text-primary underline underline-offset-2 hover:no-underline">
                {l.name}
              </button>{" "}
              <span className="text-xs text-muted-foreground">
                ({KIND_LABEL[l.kind].toLowerCase()}, {EDGE_LABEL[l.edgeKind]}{l.approximate ? ", approximate" : ""})
              </span>
            </li>
          ))}
        </ul>
      )}
      {more > 0 && <p className="mt-1 text-xs text-muted-foreground">and {more} more not listed.</p>}
    </div>
  );
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return <div><dt className="text-xs font-medium text-muted-foreground">{label}</dt><dd className="text-sm break-words">{children}</dd></div>;
}

export function NodeDetailPanel({ detail, visited, onJump }: { detail: NodeDetail | null; visited: boolean; onJump: (id: string) => void }) {
  if (!detail) {
    return (
      <aside aria-label="Node details" className="rounded-xl border bg-card p-4 text-sm text-muted-foreground">
        Select a node to see what it does, where it lives and what it connects to. Opening a node marks it as explored.
      </aside>
    );
  }
  return (
    <aside aria-label="Node details" className="space-y-3 rounded-xl border bg-card p-4">
      <header>
        <p className="text-xs text-muted-foreground">{detail.kindLabel}{detail.role ? ` · ${detail.role}` : ""}</p>
        <h3 className="font-mono text-sm font-semibold break-words" tabIndex={-1} data-detail-title>{detail.qname}</h3>
        <VisitedBadge visited={visited} />
      </header>
      <dl className="space-y-2">
        {detail.location && <Fact label="Location"><span className="font-mono text-xs">{detail.location}</span></Fact>}
        {detail.signature && <Fact label="Signature"><code className="font-mono text-xs">{detail.signature}</code></Fact>}
        {detail.route && <Fact label="Route"><code className="font-mono text-xs">{detail.route}</code></Fact>}
        {detail.decorators.length > 0 && <Fact label="Decorators"><span className="font-mono text-xs">{detail.decorators.join(", ")}</span></Fact>}
        {detail.bases.length > 0 && <Fact label="Base classes"><span className="font-mono text-xs">{detail.bases.join(", ")}</span></Fact>}
        {detail.doc && <Fact label="First documentation line">{detail.doc}</Fact>}
      </dl>
      <div>
        <h4 className="text-xs font-medium text-muted-foreground">What it does (from the code structure)</h4>
        <p className="text-sm whitespace-pre-wrap">{detail.explanation}</p>
      </div>
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <h4 className="text-xs font-medium text-muted-foreground">AI explanation</h4>
          <span className={cn("rounded-md border px-1.5 py-0.5 text-xs font-medium", detail.aiSource === "ai_draft" ? "border-warning/40 bg-warning/10" : "border-border bg-muted")}>
            {sectionSourceLabel(detail.aiSource)}
          </span>
        </div>
        {detail.aiText ? <p className="mt-1 text-sm whitespace-pre-wrap">{detail.aiText}</p> : (
          <p className="mt-1 text-sm text-muted-foreground">
            {detail.aiSource === "prompt_only" ? "Copy the prompt in the panel above the map to draft this yourself." : "No AI explanation for this item."}
          </p>
        )}
      </div>
      <NeighbourList title="Used by" links={detail.usedBy} more={detail.usedByMore} onJump={onJump} />
      <NeighbourList title="Uses" links={detail.uses} more={detail.usesMore} onJump={onJump} />
      {[...detail.uses, ...detail.usedBy].some((l) => l.approximate) && (
        <p className="text-xs text-muted-foreground">
          <strong>Approximate</strong> links are matched by name only, so they can be wrong. Dynamic calls and same-named items are not resolved.
        </p>
      )}
    </aside>
  );
}

// ------------------------------------------------------------------ legend
const DASH: Record<string, string | undefined> = { imports: undefined, inherits: undefined, calls: "6 4", tests_for: "2 4" };
export const EDGE_COLOUR: Record<string, string> = {
  imports: "var(--info)", inherits: "var(--primary)", calls: "var(--warning)", tests_for: "var(--success)",
};
export const EDGE_WIDTH: Record<string, number> = { imports: 1.5, inherits: 2.75, calls: 1.5, tests_for: 2 };

export function Legend() {
  return (
    <details className="rounded-xl border bg-card p-3 text-sm">
      <summary className="cursor-pointer font-medium">Legend</summary>
      <div className="mt-2 grid gap-3 sm:grid-cols-2">
        <ul className="space-y-1.5" aria-label="Link types">
          {EDGE_ORDER.map((k) => (
            <li key={k} className="flex items-center gap-2">
              <svg width="44" height="10" aria-hidden className="shrink-0">
                <line x1="1" y1="5" x2="43" y2="5" stroke={EDGE_COLOUR[k]} strokeWidth={EDGE_WIDTH[k]} strokeDasharray={DASH[k]} />
              </svg>
              <span><strong>{EDGE_LABEL[k]}</strong>: <span className="text-muted-foreground">{EDGE_EXPLANATION[k]}</span></span>
            </li>
          ))}
          <li className="text-xs text-muted-foreground">
            <strong>Approximate</strong> (dashed): matched by name, so it can be wrong. Calls are always approximate.
          </li>
        </ul>
        <ul className="space-y-1.5" aria-label="Node states">
          <li className="flex items-center gap-2"><VisitedBadge visited /> <span className="text-muted-foreground">opened by you: solid border</span></li>
          <li className="flex items-center gap-2"><VisitedBadge visited={false} /> <span className="text-muted-foreground">not opened yet (fog of war): dashed border, muted</span></li>
        </ul>
      </div>
    </details>
  );
}

// ------------------------------------------------------------------ outline
export function OutlineView({ rows, selectedId, visited, onSelect, onToggle, onMore }: {
  rows: readonly VisibleRow[]; selectedId: string | null; visited: ReadonlySet<string>;
  onSelect: (id: string) => void; onToggle: (id: string) => void; onMore: (parentId: string) => void;
}) {
  if (rows.length === 0) return <p className="text-sm text-muted-foreground">There is nothing to show with the current filter.</p>;
  return (
    <ul aria-label="Code map outline" className="max-h-[32rem] overflow-auto rounded-xl border bg-card p-2 text-sm">
      {rows.map((r) => {
        const pad = { paddingLeft: `${r.depth * 1.25}rem` };
        if (r.rowKind === "more") {
          return (
            <li key={r.id} style={pad} className="py-0.5">
              <Button type="button" size="sm" variant="ghost" onClick={() => onMore(r.moreFor ?? "")}>Show more ({r.hidden} more)</Button>
            </li>
          );
        }
        const n = r.node!;
        const isVisited = r.rowKind === "node" && visited.has(r.id);
        const selected = r.id === selectedId;
        return (
          <li key={r.id} style={pad} className={cn("flex items-center gap-1 rounded-sm py-0.5", selected && "bg-primary/10")}>
            {r.hasChildren ? (
              <button type="button" aria-expanded={r.expanded} onClick={() => onToggle(r.id)} className="rounded p-0.5 hover:bg-muted"
                aria-label={`${r.expanded ? "Collapse" : "Expand"} ${n.name}`}>
                {r.expanded ? <ChevronDown className="size-4" aria-hidden /> : <ChevronRight className="size-4" aria-hidden />}
              </button>
            ) : <span className="inline-block size-5" aria-hidden />}
            {r.rowKind === "group" ? (
              <span className="flex items-center gap-1.5"><KindIcon kind="group" /> <span className="font-medium">{n.name}</span></span>
            ) : (
              <button type="button" aria-current={selected ? "true" : undefined} onClick={() => onSelect(r.id)}
                className="flex min-w-0 flex-1 items-center gap-1.5 rounded-sm text-left hover:underline">
                <KindIcon kind={n.kind} />
                <span className="truncate font-mono text-xs">{n.name}</span>
                <span className="sr-only">, level {r.depth + 1}, {KIND_LABEL[n.kind]}, </span>
                <span className="shrink-0 text-xs text-muted-foreground">{KIND_LABEL[n.kind]}</span>
                <VisitedBadge visited={isVisited} className="ml-auto shrink-0" />
              </button>
            )}
          </li>
        );
      })}
    </ul>
  );
}

// ------------------------------------------------------------------ copy-and-paste mode for explanations
export function ExplanationPromptPanel({ analysisId, pack }: { analysisId: string; pack: CodePromptPack }) {
  const paste = usePasteExplanations(analysisId);
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState<string | null>(null);
  const promptId = useId();
  const answerId = useId();
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(pack.prompt);
      toast.success("Prompt copied.");
    } catch {
      toast.error("Could not copy automatically. Select the text and copy it yourself.");
    }
  };
  return (
    <Section title="Copy-and-paste mode: draft the explanations yourself">
      <p className="mb-3 text-sm">
        The prompt holds names, signatures, first documentation lines and neighbour names (no code bodies). Only paste it into a tool you trust. {pack.expected_format}
      </p>
      <div className="space-y-1.5">
        <div className="flex items-center justify-between gap-2">
          <Label htmlFor={promptId}>Prompt to copy</Label>
          <Button type="button" size="sm" variant="outline" onClick={copy}><Copy aria-hidden /> Copy prompt</Button>
        </div>
        <Textarea id={promptId} readOnly rows={6} value={pack.prompt} className="font-mono text-xs" />
      </div>
      <form className="mt-4 space-y-1.5" onSubmit={(e) => {
        e.preventDefault();
        setError(null);
        paste.mutate(answer, { onSuccess: () => setAnswer(""), onError: (err) => setError(pasteErrorMessage(err)) });
      }}>
        <Label htmlFor={answerId}>Paste the AI answer</Label>
        <Textarea id={answerId} rows={5} value={answer} onChange={(e) => { setAnswer(e.target.value); setError(null); }}
          aria-invalid={!!error} aria-describedby={error ? `${answerId}-error` : undefined} />
        <p id={`${answerId}-error`} role="alert" className="min-h-5 text-sm text-destructive">{error}</p>
        <Button type="submit" disabled={!answer.trim() || paste.isPending}>Use this answer</Button>
      </form>
    </Section>
  );
}
