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
