// AI layout draft and revision for the Prototype builder (ADR 0017, section 5, slice 2c). Nothing here stores
// anything: a result is a draft the owner reviews, then Keeps or Discards in the editor.
import { useQuery } from "@tanstack/react-query";
import { api, ApiError } from "./api";
import type { Issue, Spec } from "./design-document";

export interface AiStatus {
  available: boolean; mode: "off" | "connected" | "manual"; reason: string | null;
  service_label: string | null; locality: "none" | "loopback" | "remote" | "manual";
}
export const useAiStatus = () => useQuery({ queryKey: ["design-ai-status"], queryFn: () => api<AiStatus>("/design-ai/status") });

export interface Assumption { node_id: string | null; note: string }
export interface AiResult {
  spec: Spec; assumptions: Assumption[]; warnings: string[]; label: string; service_label: string | null; locality: string;
  changes?: Changes;
}
export interface Changes { added: number; removed: number; changed: number; descriptions: string[]; truncated: boolean }
/** What the editor remembers about an AI result until the owner keeps it. */
export interface AiInfo { label: string; service_label: string | null; locality: string; assumptions: Assumption[]; warnings: string[] }
export const aiInfoOf = (r: AiResult): AiInfo =>
  ({ label: r.label, service_label: r.service_label, locality: r.locality, assumptions: r.assumptions, warnings: r.warnings });

/** Where the text goes, said before anything is sent. `what` names what is sent. */
export function destination(s: AiStatus | undefined, what: string): { tone: "ok" | "remote" | "off"; text: string } {
  if (!s) return { tone: "off", text: "Checking which AI service is set up…" };
  if (!s.available) return { tone: "off", text: s.reason ?? "The AI assistant is not available." };
  if (s.mode === "manual") return { tone: "ok", text: "Copy and paste mode: nothing is sent from here. You will be shown a prompt to copy into a chat tool you choose, then paste its reply back. Only use a chat service you are allowed to share this with." };
  if (s.locality === "remote") return { tone: "remote", text: `This will be sent to ${s.service_label}. That service is not on this computer, so the text of ${what} leaves this computer.` };
  return { tone: "ok", text: `This will be sent to ${s.service_label}, which runs on this computer. Nothing leaves it.` };
}

export interface AiProblem { message: string; problems: Issue[] }
/** A plain explanation of a failed AI call; `problems` is the validator's list for a refused reply (first 10). */
export function aiProblem(e: unknown): AiProblem {
  if (e instanceof ApiError) {
    if (e.code === "ai_invalid_spec") {
      const problems = Array.isArray(e.details) ? (e.details as Issue[]).slice(0, 10) : [];
      return { message: "The AI answered, but its layout was not valid, so nothing was used. Trying again often works.", problems };
    }
    if (e.status === 429 || /rate.?limit|too many requests/i.test(e.message)) {
      return { message: `The AI service is busy or has reached its rate limit. Wait a minute, then try again. (${e.message})`, problems: [] };
    }
    if (e.status === 503 || e.code === "ai_unavailable") return { message: `The AI service could not be reached or refused the request: ${e.message}`, problems: [] };
    return { message: e.message, problems: [] };
  }
  return { message: e instanceof Error ? e.message : "The AI request failed.", problems: [] };
}

// ---------------------------------------------------------------- feedback pins (exported by the preview's Feedback mode)
export interface Pin { n?: number; screen?: string; node_id?: string; node_type?: string; text?: string }
export const MAX_PINS = 100;
export const MAX_PIN_TEXT = 500;

/** Reads the JSON that the preview's "Copy feedback" produces (or just its pins list). Returns pins or a plain problem. */
export function parsePins(text: string): { pins: Pin[] } | { problem: string } {
  let data: unknown;
  try { data = JSON.parse(text); } catch { return { problem: "That is not valid JSON. Paste the feedback exactly as the preview copied it." }; }
  const list = Array.isArray(data) ? data : data && typeof data === "object" ? (data as { pins?: unknown }).pins : undefined;
  if (!Array.isArray(list)) return { problem: "This does not look like exported feedback: it needs a “pins” list. In the preview, use Feedback, then Copy feedback." };
  if (list.length === 0) return { problem: "The feedback has no pins." };
  if (list.length > MAX_PINS) return { problem: `The feedback has ${list.length} pins. The most that can be sent is ${MAX_PINS}.` };
  const pins: Pin[] = [];
  for (let i = 0; i < list.length; i++) {
    const p = list[i] as Record<string, unknown> | null;
    if (!p || typeof p !== "object" || Array.isArray(p)) return { problem: `Pin ${i + 1} is not an object.` };
    for (const k of ["screen", "node_id", "node_type", "text"]) {
      if (p[k] != null && typeof p[k] !== "string") return { problem: `Pin ${i + 1}: “${k}” must be text.` };
    }
    if (p.n != null && typeof p.n !== "number") return { problem: `Pin ${i + 1}: “n” must be a number.` };
    if (typeof p.text === "string" && p.text.length > MAX_PIN_TEXT) return { problem: `Pin ${i + 1} has a comment over ${MAX_PIN_TEXT} characters. Shorten it in the preview first.` };
    pins.push({
      ...(typeof p.n === "number" ? { n: p.n } : {}), ...(typeof p.screen === "string" ? { screen: p.screen } : {}),
      ...(typeof p.node_id === "string" ? { node_id: p.node_id } : {}), ...(typeof p.node_type === "string" ? { node_type: p.node_type } : {}),
      ...(typeof p.text === "string" ? { text: p.text } : {}),
    });
  }
  return { pins };
}
