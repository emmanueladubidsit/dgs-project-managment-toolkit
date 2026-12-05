// Word export for the Prototype builder (ADR 0017, slice 2c). A kept, unchanged prototype is rendered from the
// stored copy (GET); anything else is rendered from the editor's current spec (POST, nothing is stored).
import { api, ApiError } from "./api";
import { slugify, type Spec } from "./design-document";

export type ChartMode = "native" | "pictures";
export interface WordOptions { charts: ChartMode; notes: boolean }
export interface WordSource { docId: string | null; saved: boolean; spec: Spec; designSystemId: string | null }
export interface WordReport {
  filename: string; size_bytes: number; charts: string;
  report: { substitutions: { node_id: string; type: string; message: string }[]; warnings: string[] };
}
export interface WordFile { blob: Blob; substitutions: number; warnings: number }

export const wordFilename = (name: string) => `${slugify(name, 60) || "prototype"}.docx`;
const count = (res: Response, header: string) => { const n = Number(res.headers.get(header)); return Number.isFinite(n) ? n : 0; };

export function wordGetUrl(id: string, o: WordOptions, path: "render" | "docx-report") {
  const q = `charts=${o.charts}&notes=${o.notes}`;
  return path === "render" ? `/api/design-documents/${id}/render?format=docx&${q}` : `/design-documents/${id}/docx-report?${q}`;
}
const postBody = (s: WordSource, o: WordOptions) => ({
  spec: s.spec, ...(s.designSystemId ? { design_system_id: s.designSystemId } : {}), charts: o.charts, notes: o.notes,
});

export async function fetchWord(s: WordSource, o: WordOptions): Promise<WordFile> {
  let res: Response;
  try {
    res = s.saved && s.docId
      ? await fetch(wordGetUrl(s.docId, o, "render"))
      : await fetch("/api/design-documents/render-docx", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(postBody(s, o)) });
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the workspace server. Is the backend running?");
  }
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new ApiError(res.status, data?.error?.code ?? "error", data?.error?.message ?? "The Word file could not be made.", data?.error?.details);
  }
  return { blob: await res.blob(), substitutions: count(res, "X-Export-Substitutions"), warnings: count(res, "X-Export-Warnings") };
}

export function fetchWordReport(s: WordSource, o: WordOptions): Promise<WordReport> {
  if (s.saved && s.docId) return api<WordReport>(wordGetUrl(s.docId, o, "docx-report"));
  return api<WordReport>("/design-documents/docx-report", { method: "POST", body: postBody(s, o) });
}

export function saveBlob(filename: string, blob: Blob) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.rel = "noopener";
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
