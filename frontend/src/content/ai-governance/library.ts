// Pure logic for the library page: text extraction, word counts, search and filters.
import type { Block, Group, Level, LibraryEntry } from "./types";

export const ALL = "all" as const;
export interface Filters { query: string; group: Group | typeof ALL; level: Level | typeof ALL }
export const NO_FILTERS: Filters = { query: "", group: ALL, level: ALL };

export function blockText(b: Block): string {
  if (b.type === "paragraph") return b.text;
  if (b.type === "list") return [b.heading ?? "", ...b.items].join(" ");
  return [b.caption, ...b.columns, ...b.rows.flat()].join(" ");
}
export function summaryText(e: LibraryEntry): string { return e.summary.map(blockText).join(" "); }
export function countWords(text: string): number { return text.split(/\s+/).filter(Boolean).length; }
export function summaryWords(e: LibraryEntry): number { return countWords(summaryText(e)); }

export function searchText(e: LibraryEntry): string {
  return [e.title, e.group, e.level, summaryText(e), e.useItHere, e.source.chapter, ...(e.links ?? []).map((l) => l.label)].join(" ").toLowerCase();
}

/** Every word typed must appear somewhere in the entry (case-insensitive). */
export function filterEntries(entries: LibraryEntry[], f: Filters): LibraryEntry[] {
  const words = f.query.toLowerCase().split(/\s+/).filter(Boolean);
  return entries.filter((e) =>
    (f.group === ALL || e.group === f.group) && (f.level === ALL || e.level === f.level) &&
    words.every((w) => searchText(e).includes(w)));
}

export const counterText = (shown: number, total: number) => `${shown} of ${total} ${total === 1 ? "entry" : "entries"}`;
