"use client";
// Project standards adoption (ADR 0020, slice 1): review, recommendations and a preview. Nothing is
// written to a project here; the server is authoritative for every rule (these helpers only make
// the screen friendlier).
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "./api";
import { useDocumentRoots, useRepoAnalyses } from "./queries-library";
import type { Connection } from "./types";

export type SourceKind = "project" | "folder" | "analysis";
export type AgentTarget = "claude_code" | "generic";
export type PointerFile = "CLAUDE.md" | "AGENTS.md";
export interface SourceRef { kind: SourceKind; id: string }
export interface SourceOption extends SourceRef { value: string; label: string }

export interface Recommendation {
  id: string; title: string; reason: string; finding_rule_ids: string[];
  effort: "S" | "M" | "L"; risk: "low" | "medium" | "high"; default_selected: boolean; advice_only: boolean;
  category: string; phase: string;
  plan_step: { action: string; verify: string; commit_message: string };
}
export interface StackInfo {
  language: string | null; languages: string[]; frameworks: string[]; test_runner: string | null; package_manager: string | null;
  lint_tools: string[]; format_tools: string[]; commands: Record<string, string>; supported: boolean; note: string | null;
}
export interface Convention { id: string; label: string; detail: string }
export interface RecommendResult {
  source: SourceRef & { label: string };
  review: { generated_at: string | null; summary: { total: number; by_severity: Record<string, number> } | null; limitations: string[]; reused_analysis: boolean; code_map_available: boolean };
  stack: StackInfo;
  existing_conventions: Convention[];
  recommendations: Recommendation[];
  folder: { default_name: string; available: boolean; problem: string | null };
  pointer_files: { file: PointerFile; target: AgentTarget; exists: boolean }[];
  handover: string;
}
export interface PreviewFile { path: string; kind: "standards" | "pointer"; text: string; sha256: string; size: number }
export interface PreviewResult {
  source: SourceRef & { label: string }; folder_name: string; files: PreviewFile[]; total_bytes: number; max_bytes: number;
  recommendations: Recommendation[]; warnings: string[]; handover: string; writes_nothing: boolean;
  confirmation: { token: string; expires_at: string; content_hash: string };
}
export interface PreviewInput { source: SourceRef; agent_targets: AgentTarget[]; selected: string[]; folder_name: string | null; pointer_files: PointerFile[] }

export const EFFORT_LABEL: Record<string, string> = { S: "Small effort", M: "Medium effort", L: "Large effort" };
export const RISK_LABEL: Record<string, string> = { low: "Low risk", medium: "Medium risk", high: "High risk" };
export const PHASE_LABEL: Record<string, string> = {
  owner: "Owner actions", baseline: "Protect behaviour first", tooling: "Tooling, documents and hygiene", structure: "Restructure in small steps",
};
export const TARGET_LABEL: Record<AgentTarget, string> = { claude_code: "Claude Code", generic: "Other agents (AGENTS.md)" };
export const TARGET_FILE: Record<AgentTarget, PointerFile> = { claude_code: "CLAUDE.md", generic: "AGENTS.md" };

/** Mirrors the server's rule for a single safe path segment; the server decides. Returns a message or null. */
export const FOLDER_NAME_HINT = "Use 1 to 64 letters, digits, dots, hyphens or underscores, starting with a letter or digit.";
export function folderNameProblem(name: string): string | null {
  if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(name) || name.endsWith(".") || name.includes("..")) return FOLDER_NAME_HINT;
  return null;
}

export const sourceValue = (s: SourceRef) => `${s.kind}:${s.id}`;
export function parseSource(value: string): SourceRef | null {
  const i = value.indexOf(":");
  const kind = value.slice(0, i);
  return i > 0 && (kind === "project" || kind === "folder" || kind === "analysis") ? { kind, id: value.slice(i + 1) } : null;
}

/** Connected projects, registered folders and finished local analyses, by display name only (never a path). */
export function useStandardsSources() {
  const connections = useQuery({ queryKey: ["connections"], queryFn: () => api<Connection[]>("/connections") });
  const roots = useDocumentRoots();
  const analyses = useRepoAnalyses();
  const groups = {
    project: (connections.data ?? []).filter((c) => c.available).map((c) => ({ kind: "project" as const, id: c.project_id, label: c.project_name })),
    folder: (roots.data ?? []).filter((r) => r.available).map((r) => ({ kind: "folder" as const, id: r.id, label: r.name })),
    analysis: (analyses.data ?? []).filter((a) => a.source_kind === "local" && a.status === "done" && a.review_status === "ready")
      .map((a) => ({ kind: "analysis" as const, id: a.id, label: a.source_label ?? a.repo })),
  };
  return { groups, pending: connections.isPending || roots.isPending || analyses.isPending, error: connections.error ?? roots.error ?? analyses.error };
}

export const useRecommend = () =>
  useMutation({ mutationFn: (body: { source: SourceRef; agent_targets: AgentTarget[] }) => api<RecommendResult>("/standards/recommend", { method: "POST", body }) });
export const usePreview = () =>
  useMutation({ mutationFn: (body: PreviewInput) => api<PreviewResult>("/standards/preview", { method: "POST", body }) });

// Slice 2 (apply and undo): the only calls that write into a project. They are never retried
// automatically (a second apply would be refused anyway) and the server re-checks everything.
export interface ApplyInput extends PreviewInput { confirmation_token: string; confirm: true }
export interface ApplyResult {
  folder_name: string; applied_at: string; written: { path: string; sha256: string; size: number }[];
  skipped: { path: string; reason: string }[]; handover: string;
}
export interface UndoInput { source: SourceRef; folder_name: string; confirm: true }
export interface UndoResult {
  folder_name: string; removed: string[]; kept: { path: string; reason: string }[]; missing: string[]; folder_removed: boolean;
}

/** Plain messages for the documented refusals; anything else shows the server's own message. */
export const APPLY_ERRORS: Record<string, string> = {
  folder_exists: "A file or folder with that name already exists in the project, so nothing was written. Choose another folder name and preview again.",
  confirmation_invalid: "This preview is no longer valid (it may have expired, or the choices differ from it). Nothing was written. Run the preview again.",
  unsafe_folder: "The project folder cannot be written to safely (it may be a link or a protected area). Nothing was written.",
  validation_error: "The server refused the request. Nothing was written. Check the folder name and run the preview again.",
};
export const UNDO_ERRORS: Record<string, string> = {
  folder_missing: "That folder does not exist in the project, so there is nothing to undo. Check the folder name.",
  manifest_invalid: "The folder's manifest.json is missing, damaged or does not match this folder, so it cannot be undone safely. Nothing was removed; remove the files by hand if you are sure.",
  unsafe_folder: "That folder is a link, so it was not touched.",
};
export function standardsErrorMessage(e: unknown, table: Record<string, string>): string {
  const code = (e as { code?: string } | null)?.code;
  if (code && table[code]) return table[code];
  return e instanceof Error ? e.message : "Something went wrong.";
}

export const useApply = () =>
  useMutation({ retry: false, mutationFn: (body: ApplyInput) => api<ApplyResult>("/standards/apply", { method: "POST", body }) });
export const useUndo = () =>
  useMutation({ retry: false, mutationFn: (body: UndoInput) => api<UndoResult>("/standards/undo", { method: "POST", body }) });

// Slice 3 (re-review and plan progress): reads the project again and compares it with the adopted folder's
// review-baseline.json. Nothing is written.
export interface ProgressRow { rule_id: string; path: string | null }
export type StepStatus = "open" | "resolved" | "not_readable";
export interface ProgressResult {
  source: SourceRef & { label: string }; folder_name: string; reviewed_at: string | null;
  comparison: {
    counts: { fixed: number; still_open: number; new: number }; fixed: ProgressRow[]; still_open: ProgressRow[]; new: ProgressRow[];
    shown_limit: number; baseline_truncated: boolean; baseline_generated_at: string | null;
  };
  steps: { number: number; title: string; recommendation_id: string | null; status: StepStatus; note: string }[];
  kit: { files: number; changed: string[]; missing: string[] };
  limitations: string[];
}
export const STEP_STATUS_LABEL: Record<StepStatus, string> = { open: "Still recommended", resolved: "No longer recommended", not_readable: "Not visible to the review" };
export const PROGRESS_ERRORS: Record<string, string> = {
  folder_missing: "That folder does not exist in the project. Check the folder name.",
  manifest_invalid: "The folder's manifest.json is missing or damaged, so the folder cannot be read safely.",
  baseline_invalid: "review-baseline.json is missing or damaged, so there is nothing to compare with.",
  unsafe_folder: "That folder is a link, so it was not read.",
};
export const useProgress = () =>
  useMutation({ retry: false, mutationFn: (body: { source: SourceRef; folder_name: string }) => api<ProgressResult>("/standards/progress", { method: "POST", body }) });
