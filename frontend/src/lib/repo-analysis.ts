// Pure helpers for the repository analyzer. The server is authoritative for every rule here;
// these only make the screen friendlier (early feedback, labels, status mapping).
import { ApiError } from "./api";
import type { RepoDependency, RepoSection, RepoSectionKey, RepoTreeNode } from "./types";

/** Convenience check only (mirrors the server's pattern); the server decides. Returns a message or null. */
export const GITHUB_LINK_HINT =
  "Enter a public GitHub repository link in the form https://github.com/owner/repository.";
const GITHUB_PATTERN = /^https:\/\/github\.com\/[A-Za-z0-9][A-Za-z0-9-]{0,38}\/[A-Za-z0-9._-]{1,100}?(?:\.git)?\/?$/;

export function githubLinkProblem(raw: string): string | null {
  const url = raw.trim();
  if (!url) return null; // nothing typed yet; the submit button stays disabled
  if (url.length > 300 || !GITHUB_PATTERN.test(url)) return GITHUB_LINK_HINT;
  return null;
}

export const STEP_ORDER = ["queued", "cloning", "analysing", "mapping", "reviewing", "drafting", "done"] as const;
export const STEP_LABEL: Record<string, string> = {
  queued: "Queued", cloning: "Fetching", analysing: "Analysing", mapping: "Mapping", reviewing: "Reviewing", drafting: "Drafting",
  done: "Done", failed: "Failed",
};
export const STATUS_DESCRIPTION: Record<string, string> = {
  queued: "Waiting to start.", cloning: "Fetching a shallow copy of the repository.",
  analysing: "Reading the structure and manifests.", mapping: "Building the code map.",
  reviewing: "Running the rule-based review. Nothing from the repository is run.",
  drafting: "Drafting the written sections.", done: "The analysis is complete.", failed: "The analysis did not complete.",
};

export const isFinished = (status: string) => status === "done" || status === "failed";
export const isActive = (status: string) => !isFinished(status);
/** Polling interval: only while the analysis is still moving. */
export const pollInterval = (status: string | undefined, ms = 2000): number | false =>
  status === undefined || isFinished(status) ? false : ms;

export type StepState = "complete" | "current" | "upcoming" | "failed";
export interface Step { key: string; label: string; state: StepState }

/**
 * Maps a status onto the stepper. "mapping" and "reviewing" are only shown once the server reports them
 * (or has passed them), so older records are not shown a step that never ran. A local folder is read in
 * place, so it never has a fetching ("cloning") step. Unknown statuses are shown as a single current step.
 */
export function stepperSteps(status: string, sourceKind: string = "github"): Step[] {
  const passedMapping = status === "mapping" || status === "reviewing";
  const base = STEP_ORDER.filter((s) =>
    (s !== "mapping" || passedMapping) && (s !== "reviewing" || status === "reviewing") && (s !== "cloning" || sourceKind !== "local"));
  const label = (k: string) => STEP_LABEL[k] ?? k;
  if (status === "failed") {
    return [...base.filter((s) => s !== "done"), "failed"].map((k) => ({ key: k, label: label(k), state: k === "failed" ? "failed" : "upcoming" }));
  }
  const idx = base.indexOf(status as (typeof STEP_ORDER)[number]);
  if (idx === -1) {
    return [...base.filter((s) => s !== "done").map((k) => ({ key: k, label: label(k), state: "upcoming" as const })),
      { key: status, label: status || "Unknown", state: "current" as const }];
  }
  return base.map((k, i) => ({
    key: k, label: label(k),
    state: status === "done" || i < idx ? "complete" : i === idx ? "current" : "upcoming",
  }));
}

export const statusText = (status: string) => STEP_LABEL[status] ?? `Status: ${status || "unknown"}`;

export const shortSha = (sha: string | null | undefined) => (sha ? sha.slice(0, 7) : null);

export const SECTION_TITLES: Record<RepoSectionKey, string> = {
  problem_statement: "Problem statement",
  architecture_high_level: "High-level architecture",
  architecture_technical: "Technical architecture",
  adoption_integration: "Adoption and integration",
};
export const SECTION_KEYS = Object.keys(SECTION_TITLES) as RepoSectionKey[];

export function sectionSourceLabel(source: string | undefined): string {
  if (source === "ai_draft") return "AI draft — awaiting review";
  if (source === "prompt_only") return "Prompt ready — paste the answer";
  if (source === "unavailable") return "Not available — AI is off";
  return "Source unknown";
}

export const LOCAL_PATH_HINT = "Enter the full path of a folder you have cloned on this computer.";

/** Display name of an analysis: a local folder's name, or owner/repo for GitHub. Never a full path. */
export const analysisName = (a: { source_kind?: string; source_label?: string | null; owner: string; repo: string }) =>
  a.source_kind === "local" && a.source_label ? a.source_label : `${a.owner}/${a.repo}`;
export const isLocalSource = (a: { source_kind?: string }) => a.source_kind === "local";

/** Turns an error from creating an analysis into plain English. A 422 shows the server's own words. */
export function createErrorMessage(e: unknown, kind: string = "github"): string {
  if (e instanceof ApiError) {
    if (e.status === 403) return "The repository analyzer is switched off on this server (REPO_ANALYZER_ENABLED is false).";
    if (e.status === 409) return "Another analysis is still running. Wait for it to finish, then try again.";
    if (e.status === 422) return e.message || (kind === "local" ? LOCAL_PATH_HINT : GITHUB_LINK_HINT);
    return e.message;
  }
  return e instanceof Error ? e.message : "Something went wrong.";
}

/** Turns an error from pasting an AI answer into plain English. */
export function pasteErrorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 409) return "This analysis is no longer waiting for a pasted answer. Reload the page to see its current state.";
    if (e.status === 422 && e.code === "ai_format") {
      return `That answer could not be used: ${e.message} Ask the AI to reply with only the JSON object, then paste it again.`;
    }
    return e.message;
  }
  return e instanceof Error ? e.message : "Something went wrong.";
}

export function deleteErrorMessage(e: unknown): string {
  if (e instanceof ApiError && e.status === 409) return "Wait for the analysis to finish before deleting it.";
  return e instanceof Error ? e.message : "Something went wrong.";
}

export const hasSectionText = (s: RepoSection | undefined) => !!s && s.text.trim().length > 0;

/** Flattens the tree into the rows that are visible given the set of expanded paths (for tests and keyboard nav). */
export interface TreeRow { node: RepoTreeNode; depth: number; hasChildren: boolean }
export function visibleTreeRows(nodes: RepoTreeNode[], expanded: ReadonlySet<string>, depth = 0): TreeRow[] {
  return nodes.flatMap((node) => {
    const hasChildren = !!node.children?.length;
    const row = { node, depth, hasChildren };
    return hasChildren && expanded.has(node.path) ? [row, ...visibleTreeRows(node.children!, expanded, depth + 1)] : [row];
  });
}

export interface DependencyRow extends RepoDependency { manifest: string }
export function dependencyRows(manifests: { path: string; dependencies: RepoDependency[] }[]): DependencyRow[] {
  return manifests.flatMap((m) => m.dependencies.map((d) => ({ ...d, manifest: m.path })));
}
export function filterDependencies(rows: DependencyRow[], query: string): DependencyRow[] {
  const q = query.trim().toLowerCase();
  return q ? rows.filter((r) => r.name.toLowerCase().includes(q) || r.manifest.toLowerCase().includes(q)) : rows;
}
