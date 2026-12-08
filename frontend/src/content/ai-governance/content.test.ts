import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { attributionFor, ENTRIES, LAUNCHPAD_URL, PLAYBOOK_URL } from "./entries";
import { ALL, counterText, countWords, filterEntries, NO_FILTERS, summaryText, summaryWords } from "./library";
import {
  contrastRatio, DEFAULT_OPTIONS, HIGH_CONTRAST_TOKENS as T, loadOptions, optionAttributes, parseOptions, saveOptions, STORAGE_KEY,
} from "./options";
import { GROUPS, LEVELS } from "./types";

describe("library data integrity", () => {
  it("has fifteen entries with unique ids and every required field", () => {
    expect(ENTRIES).toHaveLength(15);
    expect(new Set(ENTRIES.map((e) => e.id)).size).toBe(ENTRIES.length);
    for (const e of ENTRIES) {
      expect(e.id).toMatch(/^[a-z0-9-]+$/);
      expect(e.title.length).toBeGreaterThan(3);
      expect(GROUPS).toContain(e.group);
      expect(LEVELS).toContain(e.level);
      expect(e.summary.length).toBeGreaterThan(0);
      expect(e.useItHere.length).toBeGreaterThan(40);
      expect(e.source.title && e.source.chapter && e.source.url).toBeTruthy();
      expect(e.source.url.startsWith("https://cyberdudeuk.github.io/")).toBe(true);
      expect(e.licence).toBeTruthy();
      expect(e.version).toBeTruthy();
      expect(e.dateRead).toBe("December 2026");
      expect(e.attribution).toContain("cyberdudeuk");
      expect(e.attribution).toContain("Not official guidance.");
    }
  });

  it("uses every group and level at least once", () => {
    for (const g of GROUPS) expect(ENTRIES.some((e) => e.group === g)).toBe(true);
    for (const l of LEVELS) expect(ENTRIES.some((e) => e.level === l)).toBe(true);
  });

  it("gives chapter entries the exact attribution line, CC BY 4.0 and version 3.4.0", () => {
    const chapters = ENTRIES.filter((e) => e.source.url === PLAYBOOK_URL);
    expect(chapters).toHaveLength(14);
    for (const e of chapters) {
      expect(e.attribution).toBe(`Adapted from "${e.source.chapter}" in the AI Capability Governance playbook by cyberdudeuk (CC BY 4.0). Changes: summarised and restated. Not official guidance.`);
      expect(e.attribution).toBe(attributionFor(e.source.chapter));
      expect(e.licence).toBe("CC BY 4.0");
      expect(e.version).toBe("3.4.0");
    }
  });

  it("keeps each summary within the word bounds", () => {
    for (const e of ENTRIES) {
      const n = summaryWords(e);
      expect(n, `${e.id} has ${n} words`).toBeGreaterThanOrEqual(110);
      expect(n, `${e.id} has ${n} words`).toBeLessThanOrEqual(300);
    }
  });

  it("marks the playbook's illustrative and proposed material", () => {
    for (const id of ["assurance-tiers", "registers-and-lifecycle", "criticality-and-gates"]) expect(ENTRIES.find((e) => e.id === id)?.illustrative).toBe(true);
    for (const id of ["oversight-principles", "oversight-controls", "verifying-ai-work"]) expect(ENTRIES.find((e) => e.id === id)?.evidenceGrade).toBe("Proposed");
  });

  it("lists exactly the six related projects, links them to the launchpad and states no invented licence", () => {
    const d = ENTRIES.find((e) => e.id === "related-public-projects")!;
    expect(d.links?.map((l) => l.label)).toEqual([
      "AI Capability Governance and Implementation", "Data Asset Management capability playbooks", "Public Sector Data Quality Commons",
      "DCAT-AP-UK (proposed, not endorsed)", "The Knowledge Web", "NDL PubSec MCP",
    ]);
    for (const l of d.links!) expect(l.url.startsWith(LAUNCHPAD_URL.replace(/\/$/, ""))).toBe(true);
    expect(d.licence).toContain("shown on the project's own page");
    expect(JSON.stringify(d)).not.toMatch(/PolyForm|Apache|GPL|BSD/);
  });

  it("contains no external resources: no images, scripts or font links in the data", () => {
    expect(JSON.stringify(ENTRIES)).not.toMatch(/<img|<script|\.woff|fonts\.googleapis/i);
  });
});

const SOURCE_DIR = "/tmp/study_text";
const words = (t: string) => t.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim().split(" ").filter(Boolean);
describe.skipIf(!existsSync(SOURCE_DIR))("no long verbatim runs from the source (runs only when /tmp/study_text exists)", () => {
  const grams = new Set<string>();
  if (existsSync(SOURCE_DIR)) {
    for (const f of readdirSync(SOURCE_DIR).filter((n) => n.endsWith(".txt"))) {
      const w = words(readFileSync(join(SOURCE_DIR, f), "utf8"));
      for (let i = 0; i + 12 <= w.length; i++) grams.add(w.slice(i, i + 12).join(" "));
    }
  }
  it.each(ENTRIES.map((e) => [e.id, e] as const))("%s shares no 12-word sequence with the source", (_id, e) => {
    const w = words(`${summaryText(e)} ${e.useItHere}`);
    const hits: string[] = [];
    for (let i = 0; i + 12 <= w.length; i++) { const g = w.slice(i, i + 12).join(" "); if (grams.has(g)) hits.push(g); }
    expect(hits).toEqual([]);
  });
});

describe("search and filters", () => {
  it("returns everything with no filters and counts it", () => {
    expect(filterEntries(ENTRIES, NO_FILTERS)).toHaveLength(15);
    expect(counterText(3, 15)).toBe("3 of 15 entries");
    expect(counterText(1, 1)).toBe("1 of 1 entry");
  });
  it("filters by group and by level", () => {
    const g = filterEntries(ENTRIES, { ...NO_FILTERS, group: "Data" });
    expect(g.map((e) => e.id)).toEqual(["data-and-information-governance"]);
    const l = filterEntries(ENTRIES, { ...NO_FILTERS, level: "Advanced" });
    expect(l.length).toBeGreaterThan(0);
    expect(l.every((e) => e.level === "Advanced")).toBe(true);
  });
  it("searches case-insensitively and requires every word", () => {
    expect(filterEntries(ENTRIES, { ...NO_FILTERS, query: "AUTONOMY" }).length).toBeGreaterThan(0);
    expect(filterEntries(ENTRIES, { ...NO_FILTERS, query: "kill switch" }).map((e) => e.id)).toContain("assurance-tiers");
    expect(filterEntries(ENTRIES, { ...NO_FILTERS, query: "autonomy zzzznotaword" })).toEqual([]);
  });
  it("combines query, group and level", () => {
    const r = filterEntries(ENTRIES, { query: "risk", group: "Assure and govern", level: "Beginner" });
    expect(r.map((e) => e.id)).toEqual(["risks-and-mitigations"]);
    expect(filterEntries(ENTRIES, { query: "", group: ALL, level: ALL })).toHaveLength(15);
  });
  it("counts words", () => { expect(countWords("  one  two\nthree ")).toBe(3); });
});

describe("display options", () => {
  it("parses stored values safely and falls back to defaults", () => {
    expect(parseOptions(null)).toEqual(DEFAULT_OPTIONS);
    expect(parseOptions("not json")).toEqual(DEFAULT_OPTIONS);
    expect(parseOptions('{"theme":"neon","density":7}')).toEqual(DEFAULT_OPTIONS);
    expect(parseOptions('{"theme":"high-contrast","density":"comfortable"}')).toEqual({ theme: "high-contrast", density: "comfortable" });
  });
  it("persists and reloads, and survives blocked storage", () => {
    window.localStorage.removeItem(STORAGE_KEY);
    expect(saveOptions({ theme: "high-contrast", density: "standard" })).toBe(true);
    expect(loadOptions()).toEqual({ theme: "high-contrast", density: "standard" });
    window.localStorage.removeItem(STORAGE_KEY);
    const real = Object.getOwnPropertyDescriptor(window, "localStorage")!;
    Object.defineProperty(window, "localStorage", { configurable: true, get() { throw new Error("blocked"); } });
    try {
      expect(loadOptions()).toEqual(DEFAULT_OPTIONS);
      expect(saveOptions(DEFAULT_OPTIONS)).toBe(false);
    } finally { Object.defineProperty(window, "localStorage", real); }
  });
  it("maps options to the wrapper's data attributes", () => {
    expect(optionAttributes({ theme: "high-contrast", density: "comfortable" })).toEqual({ "data-ag-theme": "high-contrast", "data-ag-density": "comfortable" });
  });
  it("meets WCAG 2.2 AA: 4.5:1 for text, 3:1 for interface parts", () => {
    const text: [string, string][] = [[T.foreground, T.background], [T.mutedForeground, T.background], [T.mutedForeground, T.mutedBackground], [T.primaryForeground, T.primary], [T.primary, T.background]];
    for (const [a, b] of text) expect(contrastRatio(a, b), `${a} on ${b}`).toBeGreaterThanOrEqual(4.5);
    for (const [a, b] of [[T.border, T.background], [T.focus, T.background], [T.focus, T.mutedBackground]]) expect(contrastRatio(a, b), `${a} on ${b}`).toBeGreaterThanOrEqual(3);
  });
  it("keeps the stylesheet in step with the tokens and scoped to the section", () => {
    const css = readFileSync(join(__dirname, "../../app/ai-governance/ai-governance.css"), "utf8");
    for (const v of Object.values(T)) expect(css.toLowerCase()).toContain(v);
    expect(css).toContain("prefers-reduced-motion: reduce");
    expect(css).toContain("outline: 3px solid");
    expect(css).not.toMatch(/@import|url\(|@font-face/);
    const selectors = css.replace(/\/\*[\s\S]*?\*\//g, "").replace(/@media[^{]*\{[\s\S]*?\}\s*\}/g, "").replace(/\{[^}]*\}/g, "{}").split("{}").map((s) => s.trim()).filter((s) => s && !s.startsWith("@"));
    for (const s of selectors) for (const part of s.split(",")) expect(part.trim().startsWith(".ag-root"), part).toBe(true);
  });
});
