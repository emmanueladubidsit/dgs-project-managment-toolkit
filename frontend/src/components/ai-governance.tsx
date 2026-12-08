"use client";
// AI governance reference library and Credits (ADR 0022, slice 1). Read-only; all text is local typed data,
// nothing is fetched. Entries use native <details> so they stay readable without JavaScript where feasible.
import { ExternalLink, ListTree } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useId, useMemo, useState, useSyncExternalStore, type ReactNode } from "react";
import { PageHeader, Section } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  CAVEAT_BANDS, CAVEAT_NOT_OFFICIAL, DATE_READ, ENTRIES, LAUNCHPAD_URL, LICENCE, PLAYBOOK_URL, PLAYBOOK_VERSION,
} from "@/content/ai-governance/entries";
import { ALL, counterText, filterEntries, NO_FILTERS, type Filters } from "@/content/ai-governance/library";
import {
  DENSITIES, DENSITY_LABEL, optionAttributes, parseOptions, saveOptions, STORAGE_KEY, THEME_LABEL, THEMES,
  type Density, type DisplayOptions, type Theme,
} from "@/content/ai-governance/options";
import { GROUPS, LEVELS, type Block, type Group, type Level, type LibraryEntry } from "@/content/ai-governance/types";

const SELECT = "ag-target h-9 w-full rounded-lg border bg-background px-2.5 text-sm";
const BADGE = "inline-flex items-center rounded-md border px-1.5 py-0.5 text-xs font-medium whitespace-nowrap";

function ExternalAnchor({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 underline underline-offset-2">
      {children}<ExternalLink className="size-3" aria-hidden /><span className="sr-only"> (opens in a new tab)</span>
    </a>
  );
}

function OptionGroup<T extends string>({ legend, name, values, labels, value, onChange }: {
  legend: string; name: string; values: readonly T[]; labels: Record<T, string>; value: T; onChange: (v: T) => void;
}) {
  return (
    <fieldset className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <legend className="mr-1 text-sm font-medium">{legend}</legend>
      {values.map((v) => (
        <label key={v} className="ag-target inline-flex items-center gap-1.5 text-sm">
          <input type="radio" name={name} value={v} checked={value === v} onChange={() => onChange(v)} className="size-4 accent-primary" />
          {labels[v]}
        </label>
      ))}
    </fieldset>
  );
}

// Options live in localStorage (read through useSyncExternalStore so the server render and first client render
// agree). If storage is blocked the choice is kept in memory for the page's lifetime.
const listeners = new Set<() => void>();
let memoryRaw: string | null = null;
function subscribe(cb: () => void) {
  listeners.add(cb);
  window.addEventListener("storage", cb);
  return () => { listeners.delete(cb); window.removeEventListener("storage", cb); };
}
function readRaw(): string | null {
  try { return window.localStorage.getItem(STORAGE_KEY) ?? memoryRaw; } catch { return memoryRaw; }
}

const SECTION_LINKS = [
  { href: "/ai-governance", label: "Reference library" },
  { href: "/ai-governance/register", label: "AI use register" },
  { href: "/ai-governance/credits", label: "Credits and licences" },
] as const;

/** Wrapper for the whole section: carries the data attributes the CSS reads and the display options control. */
export function AiGovernanceShell({ children }: { children: ReactNode }) {
  const raw = useSyncExternalStore(subscribe, readRaw, () => null);
  const options = useMemo(() => parseOptions(raw), [raw]);
  const uid = useId();
  const pathname = usePathname();
  const update = (next: DisplayOptions) => {
    if (!saveOptions(next)) memoryRaw = JSON.stringify(next);
    listeners.forEach((l) => l());
  };
  return (
    <div className="ag-root" {...optionAttributes(options)}>
      <aside aria-label="Display options" className="ag-card mb-4 flex flex-wrap items-center gap-x-6 gap-y-2 rounded-xl border bg-card p-3">
        <OptionGroup<Theme> legend="Theme" name={`${uid}-theme`} values={THEMES} labels={THEME_LABEL} value={options.theme} onChange={(theme) => update({ ...options, theme })} />
        <OptionGroup<Density> legend="Density" name={`${uid}-density`} values={DENSITIES} labels={DENSITY_LABEL} value={options.density} onChange={(density) => update({ ...options, density })} />
        <p className="text-xs text-muted-foreground">These options apply to the AI governance pages only and are remembered in this browser.</p>
      </aside>
      <nav aria-label="AI governance pages" className="mb-4 flex gap-4 text-sm">
        {SECTION_LINKS.map((l) => {
          const current = l.href === "/ai-governance" ? pathname === l.href : !!pathname?.startsWith(l.href);
          return <Link key={l.href} href={l.href} aria-current={current ? "page" : undefined} className={`underline underline-offset-2 ${current ? "font-semibold" : ""}`}>{l.label}</Link>;
        })}
      </nav>
      {children}
    </div>
  );
}

export function NotOfficialNote() {
  return (
    <aside aria-label="About this library" className="ag-card ag-prose mb-4 rounded-xl border bg-muted/40 p-3">
      <p><strong>Summaries in our own words.</strong> {CAVEAT_NOT_OFFICIAL}</p>
      <p className="mt-1">{CAVEAT_BANDS}</p>
      <p className="mt-1">Everything here is stored in this workspace; nothing is fetched while you read. <Link href="/ai-governance/credits" className="underline underline-offset-2">Credits and licences</Link>.</p>
    </aside>
  );
}

function BlockView({ block }: { block: Block }) {
  if (block.type === "paragraph") return <p>{block.text}</p>;
  if (block.type === "list") {
    return (
      <div>
        {block.heading && <p className="font-medium">{block.heading}</p>}
        <ul className="list-disc space-y-1 pl-5">{block.items.map((i) => <li key={i}>{i}</li>)}</ul>
      </div>
    );
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left text-sm">
        <caption className="mb-1 text-left font-medium">{block.caption}</caption>
        <thead><tr>{block.columns.map((c, i) => <th key={`${c}-${i}`} scope="col" className="border px-2 py-1 font-semibold">{c || <span className="sr-only">Item</span>}</th>)}</tr></thead>
        <tbody>
          {block.rows.map((r) => (
            <tr key={r.join("|")}>{r.map((c, i) => (i === 0 ? <th key={`${c}-${i}`} scope="row" className="border px-2 py-1 font-medium">{c}</th> : <td key={`${c}-${i}`} className="border px-2 py-1">{c}</td>))}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function EntryView({ entry, open, onToggle }: { entry: LibraryEntry; open: boolean; onToggle: (open: boolean) => void }) {
  return (
    <details id={entry.id} open={open} onToggle={(e) => { if (e.currentTarget.open !== open) onToggle(e.currentTarget.open); }} className="ag-card group scroll-mt-4 rounded-xl border bg-card">
      <summary className="ag-target flex cursor-pointer flex-wrap items-center gap-2 p-3">
        <h3 className="mr-auto text-base font-semibold">{entry.title}</h3>
        <span className={BADGE}>{entry.group}</span>
        <span className={BADGE}>{entry.level}</span>
        {entry.illustrative && <span className={BADGE}>Illustrative</span>}
        {entry.evidenceGrade && <span className={BADGE}>Playbook grade: {entry.evidenceGrade}</span>}
      </summary>
      <div className="ag-prose ag-stack border-t p-3">
        {entry.illustrative && <p className="text-sm"><strong>Illustrative.</strong> The playbook labels this material as illustrative; use it to calibrate, not as a rule.</p>}
        {entry.summary.map((b, i) => <BlockView key={i} block={b} />)}
        {entry.links && (
          <ul className="list-disc space-y-1 pl-5">
            {entry.links.map((l) => (
              <li key={l.label}><ExternalAnchor href={l.url}>{l.label}</ExternalAnchor>: {l.note} Licence: shown on the project&apos;s own page.</li>
            ))}
          </ul>
        )}
        <div className="rounded-lg border bg-muted/40 p-2.5">
          <p className="font-medium">Use it here</p>
          <p>{entry.useItHere}</p>
        </div>
        <p className="text-xs text-muted-foreground">
          {entry.attribution}{" "}
          Source: <ExternalAnchor href={entry.source.url}>{entry.source.chapter}</ExternalAnchor>.
          {" "}Licence: {entry.licence}. Version: {entry.version}. Read: {entry.dateRead}.
        </p>
      </div>
    </details>
  );
}

export function AiGovernanceLibrary() {
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [openIds, setOpenIds] = useState<Set<string>>(new Set());
  const shown = useMemo(() => filterEntries(ENTRIES, filters), [filters]);
  const ids = { q: useId(), g: useId(), l: useId() };
  const setOpen = (id: string, open: boolean) => setOpenIds((prev) => { const n = new Set(prev); if (open) n.add(id); else n.delete(id); return n; });
  const filtered = filters.query !== "" || filters.group !== ALL || filters.level !== ALL;
  return (
    <>
      <PageHeader title="AI governance reference library"
        description="Short summaries, in our own words, of chapters from a public AI governance playbook, each with a note on how it applies to this workspace." />
      <NotOfficialNote />
      <Section title="Find an entry" className="ag-card mb-4">
        <form role="search" aria-label="Search the library" className="grid gap-3 sm:grid-cols-[2fr_1fr_1fr]" onSubmit={(e) => e.preventDefault()}>
          <div className="space-y-1">
            <Label htmlFor={ids.q}>Search</Label>
            <Input id={ids.q} type="search" value={filters.query} onChange={(e) => setFilters({ ...filters, query: e.target.value })} className="ag-target" />
          </div>
          <div className="space-y-1">
            <Label htmlFor={ids.g}>Group</Label>
            <select id={ids.g} className={SELECT} value={filters.group} onChange={(e) => setFilters({ ...filters, group: e.target.value as Group | typeof ALL })}>
              <option value={ALL}>All groups</option>
              {GROUPS.map((g) => <option key={g} value={g}>{g}</option>)}
            </select>
          </div>
          <div className="space-y-1">
            <Label htmlFor={ids.l}>Level</Label>
            <select id={ids.l} className={SELECT} value={filters.level} onChange={(e) => setFilters({ ...filters, level: e.target.value as Level | typeof ALL })}>
              <option value={ALL}>All levels</option>
              {LEVELS.map((l) => <option key={l} value={l}>{l}</option>)}
            </select>
          </div>
        </form>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <p role="status" className="text-sm font-medium">{counterText(shown.length, ENTRIES.length)}</p>
          {filtered && <Button type="button" variant="outline" size="sm" className="ag-target" onClick={() => setFilters(NO_FILTERS)}>Clear filters</Button>}
          <Button type="button" variant="outline" size="sm" className="ag-target" onClick={() => setOpenIds(new Set(shown.map((e) => e.id)))}>Expand all</Button>
          <Button type="button" variant="outline" size="sm" className="ag-target" onClick={() => setOpenIds(new Set())}>Collapse all</Button>
        </div>
      </Section>
      <details open className="ag-card mb-4 rounded-xl border bg-card">
        <summary className="ag-target flex cursor-pointer items-center gap-2 p-3 text-sm font-semibold"><ListTree className="size-4" aria-hidden /> Contents ({shown.length})</summary>
        <nav aria-label="Contents" className="border-t p-3">
          {shown.length === 0 ? <p className="text-sm">No entries to list.</p> : (
            <ol className="ag-prose list-decimal space-y-1 pl-5">
              {shown.map((e) => (
                <li key={e.id}><a href={`#${e.id}`} onClick={() => setOpen(e.id, true)} className="underline underline-offset-2">{e.title}</a> <span className="text-xs text-muted-foreground">({e.group}, {e.level})</span></li>
              ))}
            </ol>
          )}
        </nav>
      </details>
      <section aria-label="Entries" className="space-y-3">
        <h2 className="sr-only">Entries</h2>
        {shown.length === 0
          ? <p role="status" className="text-sm">No entries match. Clear the filters or try fewer words.</p>
          : shown.map((e) => <EntryView key={e.id} entry={e} open={openIds.has(e.id)} onToggle={(o) => setOpen(e.id, o)} />)}
      </section>
    </>
  );
}

export function AiGovernanceCredits() {
  const chapters = ENTRIES.filter((e) => e.source.url === PLAYBOOK_URL);
  return (
    <>
      <PageHeader title="Credits and licences" description="Where the library comes from, what was and was not adopted, and how to update it." />
      <div className="ag-prose ag-stack">
        <Section title="Source and licence" className="ag-card">
          <p>
            The reference library adapts chapters of the <ExternalAnchor href={PLAYBOOK_URL}>AI Capability Governance playbook</ExternalAnchor> by
            cyberdudeuk, version {PLAYBOOK_VERSION}, read in {DATE_READ}. The playbook text is licensed {LICENCE}, which allows adaptation
            with attribution. The playbook&apos;s code is under the MIT licence. The licence for any quotation from UK government sources inside the
            playbook (Open Government Licence v3.0) is the original publisher&apos;s and nothing from those sources is reproduced here.
          </p>
          <p className="mt-2">Each entry carries this line: <em>Adapted from &quot;chapter title&quot; in the AI Capability Governance playbook by cyberdudeuk (CC BY 4.0). Changes: summarised and restated. Not official guidance.</em></p>
          <p className="mt-2">The related-projects directory is compiled from the <ExternalAnchor href={LAUNCHPAD_URL}>Public Good Works launchpad</ExternalAnchor> (launchpad code MIT, text {LICENCE}).
            Each listed project has its own licence, shown on the project&apos;s own page; some are not open, so none is stated here.</p>
        </Section>
        <Section title="Not official guidance" className="ag-card">
          <p>{CAVEAT_NOT_OFFICIAL}</p>
          <p className="mt-2">{CAVEAT_BANDS}</p>
        </Section>
        <Section title="What was adopted" className="ag-card">
          <ul className="list-disc space-y-1 pl-5">
            <li>Fifteen summaries (fourteen playbook chapters and one directory), each written in our own words, with a note on how it applies to this workspace.</li>
            <li>Ideas about design, re-implemented in this project&apos;s own stack: a high-contrast theme, a comfortable-density option, a stronger focus ring, an entry counter, and a filterable contents list. These apply to the AI governance pages only.</li>
            <li>Illustrative material is marked as illustrative on the entry.</li>
          </ul>
        </Section>
        <Section title="What was not adopted" className="ag-card">
          <ul className="list-disc space-y-1 pl-5">
            <li>The full 85-chapter text, any copied sentences, images, code or build tools from either site.</li>
            <li>UK public-sector policy specifics as obligations for this workspace.</li>
            <li>Anything from a project whose licence is not shown or is restrictive.</li>
            <li>The Figtree font. Self-hosting Figtree (SIL Open Font Licence) is a separate asset step and is pending; for now the pages use the app&apos;s existing font stack and request nothing from outside.</li>
          </ul>
        </Section>
        <Section title={`Chapters summarised (${chapters.length})`} className="ag-card">
          <ul className="list-disc space-y-1 pl-5">{chapters.map((e) => <li key={e.id}>{e.source.chapter}</li>)}</ul>
        </Section>
        <Section title="How to update" className="ag-card">
          <ol className="list-decimal space-y-1 pl-5">
            <li>Read the chapter on the source site and check its licence is still {LICENCE}.</li>
            <li>Edit <code>frontend/src/content/ai-governance/entries.ts</code>: write the summary in your own words, add &quot;Use it here&quot;, and set the version and date read.</li>
            <li>Run the frontend tests; the data checks fail on a missing field, a duplicate id, a wrong length or a long run of words shared with the source.</li>
            <li>Update the Credits list and the roadmap session log, and record the change in the pull request.</li>
          </ol>
          <p className="mt-2">Only the owner updates the library.</p>
        </Section>
      </div>
    </>
  );
}
