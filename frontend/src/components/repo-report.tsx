"use client";
// The Report tab of a repository analysis. All repository-derived text is rendered as plain text
// (React escapes it); AI text goes through MarkdownView, which builds React elements, never HTML.
import { ChevronDown, ChevronRight, Copy, Search } from "lucide-react";
import Link from "next/link";
import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { toast } from "sonner";
import { Section } from "@/components/common";
import { MarkdownView } from "@/components/markdown-view";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { fileSize, formatDateTime } from "@/lib/format";
import { usePasteRepoAnswer } from "@/lib/queries-library";
import {
  dependencyRows, filterDependencies, hasSectionText, pasteErrorMessage, SECTION_TITLES,
  sectionSourceLabel, shortSha, visibleTreeRows,
} from "@/lib/repo-analysis";
import type { RepoAnalysis, RepoFacts, RepoSection, RepoSectionKey, RepoTreeNode } from "@/lib/types";
import { cn } from "@/lib/utils";

// ------------------------------------------------------------ AI sections
export function SourceLabel({ source }: { source: string | undefined }) {
  const tone = source === "ai_draft" ? "border-warning/40 bg-warning/10" : "border-border bg-muted";
  return <span className={cn("rounded-md border px-1.5 py-0.5 text-xs font-medium", tone)}>{sectionSourceLabel(source)}</span>;
}

export function AiSection({ title, section }: { title: string; section: RepoSection | undefined }) {
  const source = section?.source;
  return (
    <Section title={title} actions={<SourceLabel source={source} />}>
      {source === "ai_draft" && hasSectionText(section) ? (
        <MarkdownView source={section!.text} className="text-sm" />
      ) : (
        // Placeholders from the server are plain sentences; keep whitespace, never interpret them.
        <p className="text-sm whitespace-pre-wrap text-muted-foreground">
          {section?.text || "Nothing has been drafted for this section."}
        </p>
      )}
      {source === "unavailable" && (
        <p className="mt-2 text-sm">
          Turn AI on (Connected or Copy and paste) in <Link href="/admin" className="font-medium text-primary underline">Administration → AI assistant</Link>{" "}
          and analyse the repository again to draft this section.
        </p>
      )}
    </Section>
  );
}

export function PromptPack({ analysis }: { analysis: RepoAnalysis }) {
  const pack = analysis.prompt_pack!;
  const paste = usePasteRepoAnswer(analysis.id);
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
    <Section title="Copy-and-paste mode: draft the written sections yourself">
      <ol className="mb-3 list-decimal space-y-1 pl-5 text-sm">
        <li>Copy the prompt and run it in your AI chat tool. It contains repository excerpts, so only use a tool you trust.</li>
        <li>Paste the answer below. {pack.expected_format}</li>
      </ol>
      <div className="space-y-1.5">
        <div className="flex items-center justify-between gap-2">
          <Label htmlFor={promptId}>Prompt to copy</Label>
          <Button type="button" size="sm" variant="outline" onClick={copy}><Copy aria-hidden /> Copy prompt</Button>
        </div>
        <Textarea id={promptId} readOnly rows={8} value={pack.prompt} className="font-mono text-xs" />
      </div>
      <form className="mt-4 space-y-1.5" onSubmit={(e) => {
        e.preventDefault();
        setError(null);
        paste.mutate(answer, { onSuccess: () => setAnswer(""), onError: (err) => setError(pasteErrorMessage(err)) });
      }}>
        <Label htmlFor={answerId}>Paste the AI answer</Label>
        <Textarea id={answerId} rows={6} value={answer} onChange={(e) => { setAnswer(e.target.value); setError(null); }}
          aria-invalid={!!error} aria-describedby={error ? `${answerId}-error` : undefined} />
        <p id={`${answerId}-error`} role="alert" className="min-h-5 text-sm text-destructive">{error}</p>
        <Button type="submit" disabled={!answer.trim() || paste.isPending}>Use this answer</Button>
      </form>
    </Section>
  );
}

// ------------------------------------------------------------ facts
export function FolderTree({ folders, rootFiles }: { folders: RepoTreeNode[]; rootFiles: string[] }) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [focusPath, setFocusPath] = useState<string | null>(null);
  const refs = useRef(new Map<string, HTMLLIElement>());
  const rows = visibleTreeRows(folders, expanded);
  const current = rows.find((r) => r.node.path === focusPath) ? focusPath : rows[0]?.node.path;
  const focus = (path: string | undefined) => { if (path) { setFocusPath(path); refs.current.get(path)?.focus(); } };
  const toggle = (path: string, open: boolean) =>
    setExpanded((prev) => { const next = new Set(prev); if (open) next.add(path); else next.delete(path); return next; });

  const onKey = (e: KeyboardEvent<HTMLLIElement>, i: number) => {
    const { node, hasChildren } = rows[i];
    const open = expanded.has(node.path);
    const parent = rows.slice(0, i).reverse().find((r) => r.depth < rows[i].depth);
    const handled = (fn: () => void) => { e.preventDefault(); e.stopPropagation(); fn(); };
    switch (e.key) {
      case "ArrowDown": return handled(() => focus(rows[i + 1]?.node.path));
      case "ArrowUp": return handled(() => focus(rows[i - 1]?.node.path));
      case "Home": return handled(() => focus(rows[0]?.node.path));
      case "End": return handled(() => focus(rows[rows.length - 1]?.node.path));
      case "ArrowRight": return handled(() => (hasChildren && !open ? toggle(node.path, true) : hasChildren ? focus(rows[i + 1]?.node.path) : undefined));
      case "ArrowLeft": return handled(() => (hasChildren && open ? toggle(node.path, false) : focus(parent?.node.path)));
      case "Enter": case " ": return hasChildren ? handled(() => toggle(node.path, !open)) : undefined;
    }
  };

  if (rows.length === 0 && rootFiles.length === 0) return <p className="text-sm text-muted-foreground">No folders were found.</p>;
  return (
    <div>
      {rows.length > 0 && (
        <ul role="tree" aria-label="Folder structure (top levels)" className="text-sm">
          {rows.map(({ node, depth, hasChildren }, i) => {
            const open = expanded.has(node.path);
            return (
              <li key={node.path} role="treeitem" aria-level={depth + 1} aria-expanded={hasChildren ? open : undefined}
                aria-selected={false} tabIndex={node.path === current ? 0 : -1}
                ref={(el) => { if (el) refs.current.set(node.path, el); else refs.current.delete(node.path); }}
                onKeyDown={(e) => onKey(e, i)} onFocus={(e) => { if (e.target === e.currentTarget) setFocusPath(node.path); }}
                style={{ paddingLeft: `${depth * 1.25}rem` }} className="rounded-sm py-0.5">
                <span className="flex items-center gap-1">
                  {hasChildren ? (
                    <button type="button" tabIndex={-1} aria-hidden onClick={() => toggle(node.path, !open)} className="rounded p-0.5 hover:bg-muted">
                      {open ? <ChevronDown className="size-3.5" /> : <ChevronRight className="size-3.5" />}
                    </button>
                  ) : <span className="inline-block size-5" aria-hidden />}
                  <span className="font-mono">{node.path.split("/").pop()}/</span>
                  <span className="text-xs text-muted-foreground">{node.files} {node.files === 1 ? "file" : "files"}</span>
                </span>
              </li>
            );
          })}
        </ul>
      )}
      {rootFiles.length > 0 && (
        <p className="mt-3 text-xs text-muted-foreground">
          Files in the root: <span className="font-mono">{rootFiles.join(", ")}</span>
        </p>
      )}
    </div>
  );
}

function Languages({ facts }: { facts: RepoFacts }) {
  const langs = facts.languages ?? [];
  if (!langs.length) return <p className="text-sm text-muted-foreground">No recognised source languages were found.</p>;
  return (
    <table className="w-full text-sm">
      <caption className="sr-only">Languages by share of file size</caption>
      <thead><tr className="text-left text-xs text-muted-foreground"><th scope="col" className="py-1 pr-2">Language</th><th scope="col" className="pr-2">Share</th><th scope="col" className="pr-2 text-right">Files</th><th scope="col" className="text-right">Size</th></tr></thead>
      <tbody>
        {langs.map((l) => (
          <tr key={l.language} className="border-t">
            <th scope="row" className="py-1 pr-2 text-left font-medium">{l.language}</th>
            <td className="pr-2">
              <span className="flex items-center gap-2">
                <span className="h-2 w-24 overflow-hidden rounded bg-muted" aria-hidden><span className="block h-full bg-primary" style={{ width: `${Math.min(100, l.share_percent)}%` }} /></span>
                {l.share_percent}%
              </span>
            </td>
            <td className="pr-2 text-right">{l.files}</td>
            <td className="text-right">{fileSize(l.bytes)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Dependencies({ facts }: { facts: RepoFacts }) {
  const [q, setQ] = useState("");
  const id = useId();
  const all = dependencyRows(facts.manifests ?? []);
  const rows = filterDependencies(all, q);
  return (
    <div>
      {all.length === 0 ? <p className="text-sm text-muted-foreground">No dependency manifests were recognised.</p> : (
        <>
          <div className="relative mb-2 w-full sm:w-72">
            <Label htmlFor={id} className="sr-only">Search dependencies</Label>
            <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input id={id} className="pl-8" placeholder="Search dependencies…" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <p role="status" aria-live="polite" className="mb-1 text-xs text-muted-foreground">Showing {rows.length} of {all.length} dependencies</p>
          <div className="max-h-96 overflow-auto rounded-md border">
            <table className="w-full text-sm">
              <caption className="sr-only">Dependencies by manifest</caption>
              <thead className="sticky top-0 bg-card text-left text-xs text-muted-foreground"><tr><th scope="col" className="p-2">Name</th><th scope="col" className="p-2">Version</th><th scope="col" className="p-2">Kind</th><th scope="col" className="p-2">Manifest</th></tr></thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={`${r.manifest}-${r.name}-${i}`} className="border-t">
                    <th scope="row" className="p-2 text-left font-mono font-normal">{r.name}</th>
                    <td className="p-2 font-mono">{r.version || "—"}</td>
                    <td className="p-2">{r.dev ? "Development" : "Runtime"}</td>
                    <td className="p-2 font-mono text-xs">{r.manifest}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {(facts.manifests ?? []).filter((m) => m.note || m.dependencies_truncated).map((m) => (
        <p key={m.path} className="mt-1 text-xs text-muted-foreground"><span className="font-mono">{m.path}</span>: {m.note ?? `only the first ${m.dependencies.length} of ${m.dependency_count} dependencies are listed.`}</p>
      ))}
    </div>
  );
}

function Chips({ items, empty }: { items: string[]; empty: string }) {
  if (!items.length) return <span className="text-sm text-muted-foreground">{empty}</span>;
  return <ul className="flex flex-wrap gap-1.5">{items.map((t) => <li key={t} className="rounded-md border bg-muted px-1.5 py-0.5 text-xs">{t}</li>)}</ul>;
}

function Indicator({ label, children }: { label: string; children: ReactNode }) {
  return <div className="rounded-lg border p-3"><dt className="text-xs font-medium text-muted-foreground">{label}</dt><dd className="mt-1 text-sm">{children}</dd></div>;
}

function Indicators({ facts }: { facts: RepoFacts }) {
  const c = facts.containers, t = facts.tests, d = facts.docs;
  const none = "None found";
  return (
    <dl className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
      <Indicator label="Continuous integration">{facts.ci?.length ? facts.ci.join(", ") : none}</Indicator>
      <Indicator label="Containers">
        {c?.dockerfiles.length || c?.compose_files.length
          ? <>{c.dockerfiles.length} Dockerfile(s), {c.compose_files.length} compose file(s)</> : none}
      </Indicator>
      <Indicator label="Tests">
        {t?.test_file_count || t?.folders.length ? <>{t.test_file_count} test file(s){t.folders.length ? <>; folders: <span className="font-mono">{t.folders.join(", ")}</span></> : null}</> : none}
      </Indicator>
      <Indicator label="Documentation">
        {d?.readme || d?.document_count ? <>{d.readme ? <>README (<span className="font-mono">{d.readme}</span>)</> : "No README"}; {d.document_count} other document(s)</> : none}
      </Indicator>
      <Indicator label="Licence">{facts.licence ? <>{facts.licence.type} (<span className="font-mono">{facts.licence.file}</span>)</> : "No licence file found"}</Indicator>
      <Indicator label="API descriptions">{facts.api_descriptions?.length ? <span className="font-mono">{facts.api_descriptions.join(", ")}</span> : none}</Indicator>
    </dl>
  );
}

// ------------------------------------------------------------ the tab
const NARRATIVE_KEYS: RepoSectionKey[] = ["problem_statement", "architecture_high_level", "architecture_technical"];

export function ReportTab({ analysis: a }: { analysis: RepoAnalysis }) {
  const f = a.facts ?? {};
  const sections = a.sections ?? {};
  return (
    <div className="space-y-4">
      <header className="rounded-xl border bg-card p-4">
        <h2 className="text-lg font-semibold">{a.owner}/{a.repo}</h2>
        <p className="text-sm text-muted-foreground">
          <span className="font-mono">{a.url}</span> · {shortSha(a.commit_sha) ? <>commit <code>{shortSha(a.commit_sha)}</code> · </> : null}
          analysed {formatDateTime(a.finished_at ?? a.created_at)}
          {f.totals ? <> · {f.totals.files} files, {fileSize(f.totals.bytes)}</> : null}
        </p>
      </header>

      {f.truncated && (
        <p role="note" className="rounded-md border border-warning/40 bg-warning/10 p-2 text-sm">Partial analysis: {f.truncated.note}</p>
      )}
      {(f.secret_like_files_skipped || f.symlinks_skipped) ? (
        <p role="note" className="text-xs text-muted-foreground">
          Skipped for safety: {f.secret_like_files_skipped ?? 0} secret-looking file(s) (never read) and {f.symlinks_skipped ?? 0} symbolic link(s).
        </p>
      ) : null}

      {a.prompt_pack && <PromptPack analysis={a} />}
      {NARRATIVE_KEYS.map((k) => <AiSection key={k} title={SECTION_TITLES[k]} section={sections[k]} />)}

      <Section title="Folder structure">
        <FolderTree folders={f.tree?.folders ?? []} rootFiles={f.tree?.root_files ?? []} />
      </Section>
      <Section title="Languages"><Languages facts={f} /></Section>
      <Section title="Tech stack">
        <div className="space-y-2">
          <div><h3 className="mb-1 text-xs font-medium text-muted-foreground">Frameworks and libraries</h3><Chips items={f.frameworks ?? []} empty="None recognised" /></div>
          <div><h3 className="mb-1 text-xs font-medium text-muted-foreground">Tools</h3><Chips items={f.tools ?? []} empty="None recognised" /></div>
        </div>
      </Section>
      <Section title="Dependencies"><Dependencies facts={f} /></Section>
      <Section title="Project indicators"><Indicators facts={f} /></Section>
      <Section title="Entry points">
        {f.entry_points?.length ? <ul className="space-y-0.5 font-mono text-sm">{f.entry_points.map((e) => <li key={e}>{e}</li>)}</ul>
          : <p className="text-sm text-muted-foreground">No entry points were recognised.</p>}
      </Section>

      <Section title="Integration hints" actions={<span className="rounded-md border bg-muted px-1.5 py-0.5 text-xs font-medium">Rule-based</span>}>
        {a.integration_hints?.length ? (
          <ul className="space-y-2 text-sm">
            {a.integration_hints.map((h) => (
              <li key={h.rule}><p>{h.hint}</p><p className="text-xs text-muted-foreground">Based on: <span className="font-mono">{h.evidence}</span></p></li>
            ))}
          </ul>
        ) : <p className="text-sm text-muted-foreground">No rule matched this repository.</p>}
      </Section>

      <AiSection title={SECTION_TITLES.adoption_integration} section={sections.adoption_integration} />

      {f.readme_excerpt && (
        <Section title="README excerpt (plain text)"><pre className="max-h-72 overflow-auto text-xs whitespace-pre-wrap">{f.readme_excerpt}</pre></Section>
      )}
    </div>
  );
}
