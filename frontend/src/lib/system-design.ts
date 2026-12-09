"use client";
// System design analysis (ADR 0023, slice 2). The server is authoritative; these helpers only describe the
// response, turn typed text into the optional constraints, and lay the inferred diagram out in columns.
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "./api";
import type { SourceRef } from "./standards";

export type ItemStatus = "present" | "partial" | "missing" | "not_determinable";
export type Basis = "stated" | "inferred" | "unknown";
export interface EvidenceRef { path: string; line: number | null }
export interface DesignFinding {
  id: string; rule_id: string; effect: string; tier: string; key: string; severity: string; title: string;
  explanation: string; recommendation: string; trade_off: string; evidence: EvidenceRef[]; confidence: string;
  waiver?: Waiver | null;
}
export interface Waiver { reason: string; owner: string; waived_on: string }
export interface BriefFinding { key: string; id: string; rule_id: string; severity: string; title: string }
export interface Comparison {
  previous_id: string; previous_analysed_at: string;
  new: BriefFinding[]; fixed: BriefFinding[]; still_open: BriefFinding[]; waived: BriefFinding[];
}
export interface HistoryItem { id: string; label: string; kind: string; analysed_at: string; verdict: "PASS" | "REVIEW_REQUIRED" | "FAIL"; findings: number; waived: number }
export interface ChecklistItem {
  id: string; chapter: string; title: string; status: ItemStatus; summary: string; basis: Basis;
  evidence: EvidenceRef[]; findings: DesignFinding[]; owner_to_state: string;
}
export interface TradeOff {
  id: string; title: string; detected: string; reading: string; basis: Basis; evidence: EvidenceRef[];
  options: { name: string; favours: string; costs: string }[];
}
export interface DiagramNode { id: string; label: string; kind: string; tier: number; basis: Basis }
export interface DiagramEdge { source: string; target: string; kind: "sync" | "async" | "stream"; label: string; basis: Basis }
export interface Constraints { users?: number; requests_per_second?: number; availability_target_percent?: number; data_gb?: number }
export interface Availability {
  target_percent: number; allowed_downtime_per_year: string; single_points: string[];
  combined_percent_in_series: number; combined_downtime_per_year: string; note: string;
}
export interface DesignReport {
  id: string; analysed_at: string; comparison: Comparison | null;
  source: SourceRef & { label: string }; generated_at: string;
  model: { elements: { concept: string; name: string; label: Basis; evidence: EvidenceRef[] }[]; route_count: number; files_read: number };
  checklist: ChecklistItem[]; findings: DesignFinding[]; trade_offs: TradeOff[];
  diagram: { nodes: DiagramNode[]; edges: DiagramEdge[]; note: string };
  verdict: { verdict: "PASS" | "REVIEW_REQUIRED" | "FAIL"; reasons: { rule_id: string; id: string; title: string }[]; open_driving: number; waived: number };
  summary: { by_status: Record<ItemStatus, number>; findings: number };
  constraints: Constraints; availability: Availability | null; limitations: string[];
}

export const STATUS_LABEL: Record<ItemStatus, string> = { present: "Present", partial: "Partial", missing: "Missing", not_determinable: "Not determinable" };
export const STATUS_HELP: Record<ItemStatus, string> = {
  present: "Found in the repository.", partial: "Some of it is there, with a gap.", missing: "Looked for and not found.",
  not_determinable: "Code cannot show this; you would have to state it.",
};
export const BASIS_LABEL: Record<Basis, string> = { stated: "Stated in the code", inferred: "Inferred", unknown: "Unknown" };
export const VERDICT_LABEL = { PASS: "Pass", REVIEW_REQUIRED: "Review required", FAIL: "Fail" } as const;
export const EDGE_KIND_LABEL: Record<DiagramEdge["kind"], string> = { sync: "synchronous", async: "asynchronous", stream: "streaming" };

export const useDesignAnalysis = () =>
  useMutation({ mutationFn: (body: { source: SourceRef; constraints: Constraints }) => api<DesignReport>("/system-design/analyse", { method: "POST", body }) });

export interface ConstraintText { users: string; rps: string; availability: string; dataGb: string }
/** Blank means "not stated". Returns the constraints, or a message naming the first bad field. */
export function parseConstraints(t: ConstraintText): { constraints: Constraints } | { problem: string } {
  const out: Constraints = {};
  const num = (text: string, label: string, max: number, whole = false): number | string | null => {
    const s = text.trim().replace(/,/g, "");
    if (!s) return null;
    const n = Number(s);
    if (!Number.isFinite(n) || n <= 0 || n > max || (whole && !Number.isInteger(n))) return `${label} must be a positive number${whole ? " without decimals" : ""} up to ${max.toLocaleString("en-GB")}.`;
    return n;
  };
  const checks: [string, string, number, boolean, keyof Constraints][] = [
    [t.users, "Users", 1e10, true, "users"], [t.rps, "Requests per second", 1e7, false, "requests_per_second"],
    [t.dataGb, "Data size in GB", 1e9, false, "data_gb"],
  ];
  for (const [text, label, max, whole, key] of checks) {
    const v = num(text, label, max, whole);
    if (typeof v === "string") return { problem: v };
    if (v !== null) out[key] = v;
  }
  const a = num(t.availability, "Availability target", 99.99999);
  if (typeof a === "string") return { problem: "Availability target must be above 0 and below 100 per cent." };
  if (a !== null) out.availability_target_percent = a;
  return { constraints: out };
}

export const DIAGRAM_NODE = { width: 190, height: 52, gapX: 90, gapY: 24 };
/** Left-to-right columns by tier; nodes in a column are stacked and centred on the tallest column. */
export function layoutDiagram(nodes: DiagramNode[]): Map<string, { x: number; y: number }> {
  const { width, height, gapX, gapY } = DIAGRAM_NODE;
  const tiers = [...new Set(nodes.map((n) => n.tier))].sort((a, b) => a - b);
  const columns = tiers.map((t) => nodes.filter((n) => n.tier === t));
  const tallest = Math.max(0, ...columns.map((c) => c.length * (height + gapY) - gapY));
  const out = new Map<string, { x: number; y: number }>();
  columns.forEach((col, i) => {
    const offset = (tallest - (col.length * (height + gapY) - gapY)) / 2;
    col.forEach((n, j) => out.set(n.id, { x: i * (width + gapX), y: offset + j * (height + gapY) }));
  });
  return out;
}

export const useHistory = () => useQuery({ queryKey: ["system-design-history"], queryFn: () => api<{ items: HistoryItem[] }>("/system-design/analyses") });
export const useOpenAnalysis = () => useMutation({ mutationFn: (id: string) => api<DesignReport>(`/system-design/analyses/${id}`) });
export const useWaive = (id: string) =>
  useMutation({
    mutationFn: ({ key, reason, owner }: { key: string; reason: string; owner: string }) =>
      api<DesignReport>(`/system-design/analyses/${id}/findings/${key}/waiver`, { method: "PUT", body: { reason, owner: owner.trim() || null } }),
  });
export const useUnwaive = (id: string) =>
  useMutation({ mutationFn: (key: string) => api<DesignReport>(`/system-design/analyses/${id}/findings/${key}/waiver`, { method: "DELETE" }) });

export const MIN_REASON = 10;
export function reasonProblem(reason: string): string | null {
  const n = reason.trim().replace(/\s+/g, " ").length;
  return n >= MIN_REASON ? null : `Give a reason of at least ${MIN_REASON} characters.`;
}
export const CREDITS = [
  "Ideas about what a system-design review should cover were drawn from public learning resources: the System Design Primer (licence not confirmed, ideas only), Awesome System Design Resources (GPL-3.0, ideas only) and a video on system design basics.",
  "No text, code or diagrams were copied. The wording, rules and trade-off notes are this project's own.",
];
