// Types for the AI governance reference library (ADR 0022, slice 1). Content is plain typed data:
// nothing is fetched at run time and nothing here is copied text; entries are summaries in our own words.

export const GROUPS = ["Decide", "Design and build", "Assure and govern", "Operate and oversee", "Data"] as const;
export type Group = (typeof GROUPS)[number];

export const LEVELS = ["Beginner", "Intermediate", "Advanced"] as const;
export type Level = (typeof LEVELS)[number];

export type Block =
  | { type: "paragraph"; text: string }
  | { type: "list"; heading?: string; items: string[] }
  | { type: "table"; caption: string; columns: string[]; rows: string[][] };

export interface EntryLink { label: string; url: string; note: string }

export interface Source { title: string; url: string; chapter: string }

export interface LibraryEntry {
  id: string;
  title: string;
  group: Group;
  level: Level;
  /** The playbook marks this material as illustrative; the page says so. */
  illustrative: boolean;
  /** The playbook's own evidence grade where it gives one (for example "Proposed"). */
  evidenceGrade?: string;
  summary: Block[];
  useItHere: string;
  links?: EntryLink[];
  source: Source;
  licence: string;
  version: string;
  dateRead: string;
  attribution: string;
}
