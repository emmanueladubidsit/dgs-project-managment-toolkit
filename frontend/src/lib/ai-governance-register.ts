// AI use register (ADR 0022, slice 2): types that mirror /api/ai-governance, query keys, hooks and the small pure
// helpers the assessment page needs. The server is authoritative; the helpers only give a live preview while
// the owner is editing and never guess a tier (fewer than ten scores is always "incomplete").
import { useQuery } from "@tanstack/react-query";
import { api, ApiError } from "./api";
import { saveBlob } from "./design-word";
import { useAction } from "./queries";

export type TierId = "low" | "moderate" | "high" | "very_high" | "incomplete";
export type CapabilityClass = "generative" | "agentic" | "declarative";
export type UseKind = "workspace_feature" | "agent_on_project" | "external_tool" | "other";
export type OutcomeId = "approve" | "approve_with_conditions" | "pilot" | "restrict" | "extend" | "stop";
export type UseStatus = "draft" | "assessed";

export interface ScoreEntry { score: number; label: string; reason: string }
export type Scores = Record<string, ScoreEntry>;
export type Flags = Record<string, boolean>;

export interface Dimension { id: string; name: string; question: string; guide: Record<string, string> }
export interface Band { tier: Exclude<TierId, "incomplete">; name: string; min: number; max: number }
export interface AutonomyLevel { level: number; name: string; description: string; human_role: string }
export interface ControlItem { id: string; name: string; description: string }

export interface Reference {
  scale_note: string;
  kinds: UseKind[];
  capability_classes: { id: CapabilityClass; help: string }[];
  dimensions: Dimension[];
  score_range: { min: number; max: number };
  bands: Band[];
  bands_note: string;
  tier_controls: Record<TierId, { name: string; controls: string }>;
  autonomy_levels: AutonomyLevel[];
  guardrails: ControlItem[];
  override_controls: ControlItem[];
  evidence_labels: { id: string; name: string }[];
  outcomes: { id: OutcomeId; name: string }[];
  decision_rules: { conditions_required_for: OutcomeId[]; allowed_when_incomplete: OutcomeId[] };
}

export interface Contribution {
  id: string; name: string; score: number; label: string; label_name: string; reason: string;
  weak_evidence: boolean; guide: string; share_of_total: number;
}
export interface Assessment {
  total: number | null; partial_total: number; tier: TierId; tier_name: string; complete: boolean;
  scored_count: number; dimension_count: number; missing: string[]; missing_names: string[];
  weak_evidence_count: number; weak_evidence: string[];
  explanation: { contributions: Contribution[]; drivers: { id: string; name: string; score: number }[]; summary: string };
  required_controls: string;
}

export interface Decision {
  id: string; ai_use_id: string; outcome: OutcomeId; outcome_name: string; conditions: string; reason: string;
  decided_by: string; decided_on: string; review_by: string | null; created_at: string;
  snapshot: { total: number | null; tier: TierId; autonomy_level: number | null; capability_class: string | null; weak_evidence_count: number };
}

interface UseBase {
  id: string; name: string; description: string; kind: UseKind; project_id: string | null; repo_analysis_id: string | null;
  capability_class: CapabilityClass | null; autonomy_level: number | null; status: UseStatus; created_at: string; updated_at: string;
}
export interface UseRow extends UseBase {
  tier: TierId; tier_name: string; total: number | null; scored_count: number; weak_evidence_count: number;
  decision_count: number; latest_outcome: OutcomeId | null; review_by: string | null;
}
export interface UseFull extends UseBase {
  scores: Scores; guardrails: Flags; override_controls: Flags;
  guardrails_in_place: number; guardrails_total: number; overrides_in_place: number; overrides_total: number;
  assessment: Assessment; decision_count: number; latest_decision: Decision | null;
}
export interface Starter extends Omit<UseBase, "id" | "created_at" | "updated_at"> {
  suggested_autonomy_level: number; scores: Scores; guardrails: Flags; override_controls: Flags; saved: false;
}
export interface Summary {
  total_uses: number;
  by_tier: Record<TierId, number>;
  by_outcome: Record<OutcomeId, number>;
  overdue_reviews: { id: string; name: string; outcome: OutcomeId; review_by: string; days_overdue: number }[];
  uses_without_decision: { id: string; name: string }[];
  weak_evidence: { uses_affected: number; scores_affected: number };
  as_of: string;
}

export interface UseInput {
  name: string; description: string; kind: UseKind; project_id: string | null; capability_class: CapabilityClass | null;
  autonomy_level: number | null; scores: Scores; guardrails: Flags; override_controls: Flags;
}
export interface DecisionInput {
  outcome: OutcomeId; reason: string; conditions: string; decided_by: string; decided_on: string | null; review_by: string | null;
}

// ---------------------------------------------------------------- query keys, queries, mutations
const K = "ai-governance";
export const aiKeys = {
  reference: [K, "reference"] as const,
  uses: [K, "uses"] as const,
  use: (id: string) => [K, "use", id] as const,
  decisions: (id: string) => [K, "decisions", id] as const,
  summary: [K, "summary"] as const,
};

export const useAiReference = () =>
  useQuery({ queryKey: aiKeys.reference, queryFn: () => api<Reference>("/ai-governance/reference"), staleTime: Infinity });
export const useAiUses = () => useQuery({ queryKey: aiKeys.uses, queryFn: () => api<UseRow[]>("/ai-governance/uses") });
export const useAiSummary = () => useQuery({ queryKey: aiKeys.summary, queryFn: () => api<Summary>("/ai-governance/summary") });
export const useAiUse = (id: string) =>
  useQuery({ queryKey: aiKeys.use(id), queryFn: () => api<UseFull>(`/ai-governance/uses/${id}`), enabled: !!id });
export const useAiDecisions = (id: string) =>
  useQuery({ queryKey: aiKeys.decisions(id), queryFn: () => api<Decision[]>(`/ai-governance/uses/${id}/decisions`), enabled: !!id });

/** Starters are drafts only: the server saves nothing, so this is a plain action with no cache invalidation need. */
export const useAiStarters = () =>
  useAction(() => api<{ starters: Starter[]; saves_nothing: boolean }>("/ai-governance/uses/starters", { method: "POST" }), { silent: true });
export const useCreateAiUse = () =>
  useAction((body: Partial<UseInput>) => api<UseFull>("/ai-governance/uses", { method: "POST", body }), { success: "AI use saved." });
// Errors from save and decision calls are shown next to the fields, so their toasts are silent.
export const useUpdateAiUse = (id: string) =>
  useAction((body: Partial<UseInput>) => api<UseFull>(`/ai-governance/uses/${id}`, { method: "PATCH", body }), { success: "Assessment saved.", silent: true });
export const useAddAiDecision = (id: string) =>
  useAction((body: DecisionInput) => api<Decision>(`/ai-governance/uses/${id}/decisions`, { method: "POST", body }), { success: "Decision recorded.", silent: true });
export const useDeleteAiUse = () =>
  useAction((id: string) => api<void>(`/ai-governance/uses/${id}`, { method: "DELETE", query: { confirm: true } }), { success: "AI use deleted." });

// ---------------------------------------------------------------- pure helpers
export const TIER_LABEL: Record<TierId, string> = {
  low: "Low", moderate: "Moderate", high: "High", very_high: "Very high", incomplete: "Incomplete",
};
export const TIER_ORDER: TierId[] = ["very_high", "high", "moderate", "low", "incomplete"];
export const KIND_LABEL: Record<UseKind, string> = {
  workspace_feature: "Workspace feature", agent_on_project: "Agent on a project", external_tool: "External tool", other: "Other",
};
export const CLASS_LABEL: Record<CapabilityClass, string> = { generative: "Generative", agentic: "Agentic", declarative: "Declarative" };

/** Evidence is weak when it is labelled unresolved or has no reason (the server applies the same rule). */
export const isWeak = (e: ScoreEntry) => e.label === "unresolved" || e.reason.trim() === "";

export interface Preview {
  scoredCount: number; total: number | null; tier: TierId; missing: string[]; weak: string[];
  drivers: { id: string; name: string; score: number }[];
}
/** Live preview of the server's assessment. A tier is only given when all dimensions are scored. */
export function previewAssessment(scores: Scores, ref: Reference): Preview {
  const dims = ref.dimensions;
  const scored = dims.filter((d) => scores[d.id]);
  const missing = dims.filter((d) => !scores[d.id]).map((d) => d.id);
  const sum = scored.reduce((n, d) => n + scores[d.id].score, 0);
  const complete = missing.length === 0;
  const tier: TierId = complete ? (ref.bands.find((b) => sum >= b.min && sum <= b.max)?.tier ?? "incomplete") : "incomplete";
  const ranked = scored
    .map((d) => ({ id: d.id, name: d.name, score: scores[d.id].score }))
    .sort((a, b) => b.score - a.score || dims.findIndex((d) => d.id === a.id) - dims.findIndex((d) => d.id === b.id));
  const high = ranked.filter((r) => r.score >= 4);
  return {
    scoredCount: scored.length, total: complete ? sum : null, tier, missing,
    weak: scored.filter((d) => isWeak(scores[d.id])).map((d) => d.id), drivers: high.length ? high : ranked.slice(0, 3),
  };
}

/** Keeps only the ticks the owner set, so an unchanged checklist compares equal to the saved one. */
export const trueFlags = (f: Flags): Flags => Object.fromEntries(Object.entries(f).filter(([, v]) => v));
export const countIn = (f: Flags, items: { id: string }[]) => items.filter((i) => f[i.id]).length;

export function toInput(u: UseFull): UseInput {
  return {
    name: u.name, description: u.description, kind: u.kind, project_id: u.project_id, capability_class: u.capability_class,
    autonomy_level: u.autonomy_level, scores: u.scores, guardrails: trueFlags(u.guardrails), override_controls: trueFlags(u.override_controls),
  };
}
export const sameInput = (a: UseInput, b: UseInput) => JSON.stringify(normalise(a)) === JSON.stringify(normalise(b));
function normalise(i: UseInput): UseInput {
  const sorted = (o: object) => Object.fromEntries(Object.entries(o).sort(([x], [y]) => x.localeCompare(y)));
  return { ...i, scores: sorted(i.scores) as Scores, guardrails: sorted(trueFlags(i.guardrails)) as Flags, override_controls: sorted(trueFlags(i.override_controls)) as Flags };
}

/** Library entry ids (slice 1) that explain each part of the assessment. */
export const LIBRARY_LINKS = {
  capability: { id: "capability-classes", label: "Capability classes" },
  criticality: { id: "criticality-and-gates", label: "Criticality and gates" },
  autonomy: { id: "autonomy-boundaries", label: "Autonomy boundaries" },
} as const;

// ---------------------------------------------------------------- repository review evidence and exports (slice 3)
export type AgentSetupStatus = "tooling_detected" | "none_detected" | "no_agent_setup_section";
export type SuggestedDirection = "raises" | "informational";
export interface EvidenceRule { rule_id: string; findings: number; occurrences: number }
export interface EvidenceSuggestion {
  id: string; dimension: string; dimension_name: string; evidence_text: string; evidence_label: "verified_fact"; source: string;
  suggested_direction: SuggestedDirection; rules: EvidenceRule[]; paths?: string[]; paths_total?: number;
  tools?: { tool: string | null; label: string | null; files: unknown }[];
}
export interface ReviewEvidence {
  ai_use_id: string; repo_analysis_id: string; review_taken_at: string; review_date: string; writes_nothing: true; numeric_score_suggested: false;
  note: string; agent_setup_status: AgentSetupStatus; status_text: string | null; staleness_note: string | null; suggestions: EvidenceSuggestion[];
}
export type SkipReason = "dimension_not_scored" | "already_applied" | "no_room_in_reason";
export interface EvidenceApplyResult {
  applied: { id: string; dimension: string; truncated: boolean }[];
  skipped: { id: string; reason: SkipReason }[];
  use: UseFull;
}
export type ExportFormat = "docx" | "md" | "pdf" | "pptx";
export const EXPORT_FORMATS: { id: ExportFormat; label: string }[] = [
  { id: "docx", label: "Word (.docx)" }, { id: "md", label: "Markdown (.md)" }, { id: "pdf", label: "PDF (.pdf)" }, { id: "pptx", label: "PowerPoint (.pptx)" },
];
export const MAX_EVIDENCE_SUGGESTIONS = 20;

export const useAiReviewEvidence = (id: string, enabled: boolean) =>
  useQuery({ queryKey: [K, "review-evidence", id], queryFn: () => api<ReviewEvidence>(`/ai-governance/uses/${id}/review-evidence`), enabled: enabled && !!id, retry: false });
/** Apply is never retried automatically: it appends text to the saved assessment. */
export const useApplyReviewEvidence = (id: string) =>
  useAction((suggestion_ids: string[]) => api<EvidenceApplyResult>(`/ai-governance/uses/${id}/review-evidence/apply`, { method: "POST", body: { suggestion_ids } }),
    { silent: true });
/** Links (or unlinks, with null) a repository analysis; the use is saved separately from the scores. */
export const useLinkAiRepo = (id: string) =>
  useAction((repo_analysis_id: string | null) => api<UseFull>(`/ai-governance/uses/${id}`, { method: "PATCH", body: { repo_analysis_id } }),
    { success: "Repository analysis link saved.", silent: true });

export const SKIP_TEXT: Record<SkipReason, string> = {
  dimension_not_scored: "Score that dimension first, save, then add this evidence.",
  already_applied: "This evidence is already in the reason.",
  no_room_in_reason: "The reason has no room left for it.",
};

/** The filename from a Content-Disposition header, or a fallback built from the chosen format. */
export function filenameFrom(header: string | null, fallback: string, format: ExportFormat): string {
  const m = header?.match(/filename\*?=(?:UTF-8'')?"?([^";]+)"?/i);
  let name = "";
  try { name = m ? decodeURIComponent(m[1]).trim() : ""; } catch { name = m?.[1]?.trim() ?? ""; }
  name = name.replace(/[\\/]/g, "-");
  return name || `${fallback}.${format}`;
}

/** Downloads a server-made document. Uses fetch directly because the response is a file, not JSON. */
export async function downloadAiDocument(path: string, format: ExportFormat, fallback: string): Promise<string> {
  let res: Response;
  try { res = await fetch(`/api${path}?format=${format}`); }
  catch { throw new ApiError(0, "network_error", "Cannot reach the workspace server. Is the backend running?"); }
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new ApiError(res.status, data?.error?.code ?? "error", data?.error?.message ?? "The document could not be made.", data?.error?.details);
  }
  const name = filenameFrom(res.headers.get("Content-Disposition"), fallback, format);
  saveBlob(name, await res.blob());
  return name;
}
