// Pure helpers for the repository review (ADR 0015). The rules and counts come from the server;
// these only filter, order, label and map errors. There is deliberately no score, grade or percentage.
import { ApiError } from "./api";
import type { RepoReview, ReviewEvidence, ReviewFinding } from "./types";

export const SEVERITIES = ["critical", "high", "medium", "low"] as const;
export const CATEGORIES = ["architecture", "quality", "security", "operations", "agent_setup"] as const;
export const CONFIDENCES = ["confirmed", "approximate"] as const;

export const SEVERITY_LABEL: Record<string, string> = { critical: "Critical", high: "High", medium: "Medium", low: "Low" };
export const CATEGORY_LABEL: Record<string, string> = {
  architecture: "Architecture", quality: "Quality", security: "Security", operations: "Operations",
  agent_setup: "AI-agent setup",
};
export const CONFIDENCE_LABEL: Record<string, string> = {
  confirmed: "Confirmed by rule", approximate: "Approximate — verify",
};

// ADR 0019 A. Text, not colour, carries the meaning; the server computes every verdict.
export const VERDICT_LABEL: Record<string, string> = { FAIL: "Fail", REVIEW_REQUIRED: "Review required", PASS: "Pass" };
export const VERDICT_HELP: Record<string, string> = {
  FAIL: "An open defect that cannot be waived was found. Fix it.",
  REVIEW_REQUIRED: "A person must decide on the open policy or provisional items below.",
  PASS: "No open defect or policy finding. Advisory findings may remain.",
};
export const EFFECT_LABEL: Record<string, string> = { defect: "Defect", policy: "Policy", signal: "Signal", advice: "Advice" };
export const EFFECT_HELP: Record<string, string> = {
  defect: "Something is broken. Cannot be waived.", policy: "A fact that needs a trust decision.",
  signal: "A heuristic match; verify it.", advice: "Quality advice only.",
};
export const TIER_LABEL: Record<string, string> = { gating: "Gating", provisional: "Provisional", advisory: "Advisory" };
export const MIN_WAIVER_REASON = 10;

/** Defects can never be waived; a finding without an effect (an older review) cannot be waived either. */
export const canWaive = (f: Pick<ReviewFinding, "effect" | "key">) => !!f.key && !!f.effect && f.effect !== "defect";
export const waiveBlockedReason = (f: Pick<ReviewFinding, "effect" | "key">) =>
  f.effect === "defect" ? "A defect cannot be waived. Fix it instead." : !f.key || !f.effect ? "This review predates waivers. Run a new review to waive findings." : "";
export const reasonProblem = (reason: string) =>
  reason.trim().length >= MIN_WAIVER_REASON ? "" : `Give a reason of at least ${MIN_WAIVER_REASON} characters.`;

export const labelOf = (map: Record<string, string>, key: string) => map[key] ?? key;

/** Lower is more severe; unknown severities sort last. */
export const severityRank = (severity: string) => {
  const i = (SEVERITIES as readonly string[]).indexOf(severity);
  return i === -1 ? SEVERITIES.length : i;
};

export interface FindingFilter { severity: string; category: string; confidence: string; query: string }
export const NO_FILTER: FindingFilter = { severity: "", category: "", confidence: "", query: "" };
export const isFiltered = (f: FindingFilter) => !!(f.severity || f.category || f.confidence || f.query.trim());

export const evidenceText = (e: ReviewEvidence) => (e.line ? `${e.path}:${e.line}` : e.path);

function matchesQuery(f: ReviewFinding, q: string): boolean {
  const hay = [f.title, f.rule_id, f.explanation, f.recommendation, f.id, ...f.evidence.map(evidenceText)].join("\n").toLowerCase();
  return hay.includes(q);
}

/** Filters, then orders by severity (critical first). Ties keep the server's order. */
export function filterFindings(findings: ReviewFinding[], filter: FindingFilter): ReviewFinding[] {
  const q = filter.query.trim().toLowerCase();
  return findings
    .map((f, i) => ({ f, i }))
    .filter(({ f }) =>
      (!filter.severity || f.severity === filter.severity) &&
      (!filter.category || f.category === filter.category) &&
      (!filter.confidence || f.confidence === filter.confidence) &&
      (!q || matchesQuery(f, q)))
    .sort((a, b) => severityRank(a.f.severity) - severityRank(b.f.severity) || a.i - b.i)
    .map(({ f }) => f);
}

/** Counts rows for the two tables: every known key, in a fixed order, even when zero. */
export const countRows = (counts: Record<string, number> | undefined, keys: readonly string[]) =>
  keys.map((k) => ({ key: k, count: counts?.[k] ?? 0 }));

/** Agent tooling found in the repository (ADR 0019 B). Empty for a review stored before the category existed. */
export interface AgentTool { tool: string; label: string; scope: string; scope_text: string; files: number; not_evaluated: number }
export const agentSetupTools = (metrics: Record<string, unknown> | undefined): AgentTool[] => {
  const block = metrics?.agent_setup as { tools?: unknown } | undefined;
  if (!block || !Array.isArray(block.tools)) return [];
  return block.tools.filter(
    (t): t is AgentTool => !!t && typeof t === "object" && typeof (t as AgentTool).label === "string" && typeof (t as AgentTool).files === "number",
  );
};

// ---------------------------------------------------------------- loading the review
/** Explains a failed GET /review in plain English and says whether a retry makes sense. */
export function reviewLoadProblem(e: unknown): { kind: "not_ready" | "unavailable" | "not_found" | "error"; message: string } {
  if (e instanceof ApiError) {
    if (e.status === 409 && e.code === "review_unavailable") {
      return { kind: "unavailable", message: e.message || "The review could not be completed for this repository. The rest of the analysis is kept." };
    }
    if (e.status === 409) return { kind: "not_ready", message: "The review is not ready yet. It is produced while the analysis runs; try again in a moment." };
    if (e.status === 404) return { kind: "not_found", message: "This analysis, or its review, no longer exists." };
    return { kind: "error", message: e.message };
  }
  return { kind: "error", message: e instanceof Error ? e.message : "Something went wrong." };
}

// ---------------------------------------------------------------- downloads
export const EXPORT_FORMATS = [
  { format: "docx", label: "Word (.docx)", ext: "docx" },
  { format: "pptx", label: "PowerPoint (.pptx)", ext: "pptx" },
  { format: "pdf", label: "PDF (.pdf)", ext: "pdf" },
  { format: "md", label: "Markdown (.md)", ext: "md" },
] as const;
export type ExportFormat = (typeof EXPORT_FORMATS)[number]["format"];

export const CONFIDENTIAL_REMINDER =
  "The file is marked Confidential — it describes a private repository — and contains file paths from the repository. Share it with care.";

export interface DownloadState { enabled: boolean; reason: string | null }

/** Whether the download buttons can be used, and if not, why (shown as text, not only a tooltip). */
export function downloadState(a: { status: string; review_status?: string } | undefined, pending = false): DownloadState {
  if (!a) return { enabled: false, reason: "The analysis is still loading." };
  if (a.status === "failed") return { enabled: false, reason: "The analysis failed, so there is no review to download." };
  if (a.status !== "done") return { enabled: false, reason: "Available once the analysis has finished." };
  if (a.review_status === "unavailable") return { enabled: false, reason: "The review could not be completed for this repository, so there is nothing to download." };
  if (a.review_status !== "ready") return { enabled: false, reason: "The review is not ready yet." };
  if (pending) return { enabled: false, reason: "Preparing the document…" };
  return { enabled: true, reason: null };
}

export function exportErrorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 409) return e.message || "The review is not ready yet. Wait for the analysis to finish, then try again.";
    if (e.status === 404) return "This analysis no longer exists.";
    if (e.status === 422) return "That document format is not supported.";
    return e.message;
  }
  return e instanceof Error ? e.message : "The document could not be downloaded.";
}

/** The server's file name when sent, otherwise `<label>-repository-review.<ext>`. Never contains path separators. */
export function exportFileName(contentDisposition: string | null, label: string | null | undefined, ext: string): string {
  const fromHeader = contentDisposition?.match(/filename="([^"]+)"/)?.[1];
  const base = (fromHeader ?? `${label || "repository"}-repository-review.${ext}`).replace(/[\\/:*?"<>|\u0000-\u001f]+/g, "-");
  return base.replace(/^\.+/, "") || `repository-review.${ext}`;
}

/** Fetches the review document and returns it with its file name. Throws ApiError with the server's message. */
export async function fetchReviewDocument(id: string, format: ExportFormat, label: string | null | undefined): Promise<{ blob: Blob; fileName: string }> {
  let res: Response;
  try {
    res = await fetch(`/api/repo-analyses/${encodeURIComponent(id)}/review/export?format=${format}`);
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the workspace server. Is the backend running?");
  }
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new ApiError(res.status, data?.error?.code ?? "error", data?.error?.message ?? "The document could not be generated.");
  }
  const ext = EXPORT_FORMATS.find((f) => f.format === format)?.ext ?? format;
  return { blob: await res.blob(), fileName: exportFileName(res.headers.get("content-disposition"), label, ext) };
}

/** Hands a blob to the browser as a download. */
export function saveBlob(blob: Blob, fileName: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = fileName;
  a.click();
  URL.revokeObjectURL(a.href);
}

/** Honest wording for the method block: AI used or not, and where it went. */
export function aiMethodText(method: RepoReview["method"] | undefined): string {
  if (!method || !method.ai_allowed) return "No AI was used for this review.";
  if (method.ai_mode === "manual") return "AI drafts were allowed in copy-and-paste mode: prompts were shown to you, nothing was sent.";
  if (method.ai_mode === "disabled") return "AI drafts were allowed, but the AI assistant was turned off, so no AI was used.";
  if (method.ai_mode === "local") return `AI drafts were allowed through a service on this computer${method.ai_host ? ` (${method.ai_host})` : ""}.`;
  if (method.ai_mode === "remote") return `AI drafts were allowed through a remote service${method.ai_host ? ` (${method.ai_host})` : ""}.`;
  return "AI drafts were allowed.";
}
