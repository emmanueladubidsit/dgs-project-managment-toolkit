// Types, early checks and data hooks for Image to prompt (ADR 0016). The server is authoritative for
// every limit; the checks here only give quicker, plainer feedback. Nothing here is stored anywhere.
import { useQuery } from "@tanstack/react-query";
import { api } from "./api";

export const MAX_IMAGE_BYTES = 10 * 1024 * 1024;
export const ACCEPTED_TYPES = ["image/png", "image/jpeg", "image/webp", "image/gif", "image/bmp"];
export const ACCEPT_ATTR = ACCEPTED_TYPES.join(",");
export const LOW_CONFIDENCE = 0.8;

export interface ImagePromptStatus {
  local_ocr: boolean;
  ai_vision: { available: boolean; reason: string | null; service_label: string | null; locality: "loopback" | "remote" | "none" };
}
export interface PromptTemplate { id: string; name: string; description: string }
export interface SecretHit { line: number; type: string }
export interface OcrLine { text: string; confidence: number }
export type Engine = "local" | "ai_vision";
export interface ExtractResult {
  engine: Engine; text: string; lines: OcrLine[]; description: string | null;
  width: number; height: number; warnings: string[]; secret_hits: SecretHit[];
}
export interface BuildResult { prompt: string; secret_hits: SecretHit[] }
export interface RefineResult { prompt: string; label: string }

export const formatBytes = (n: number) =>
  n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : n >= 1024 ? `${Math.round(n / 1024)} KB` : `${n} bytes`;

/** Plain-language problem with a chosen file, or null if it looks acceptable. */
export function imageProblem(file: { name: string; size: number; type: string }): string | null {
  if (file.size === 0) return "That file is empty. Choose an image that has content.";
  if (file.size > MAX_IMAGE_BYTES) return `That image is ${formatBytes(file.size)}. The limit is 10 MB — try a smaller screenshot or crop it.`;
  if (!ACCEPTED_TYPES.includes(file.type)) return "That file is not a supported image. Use a PNG, JPEG, WebP, GIF or BMP file.";
  return null;
}

export const isLowConfidence = (c: number) => c < LOW_CONFIDENCE;
export const percent = (c: number) => `${Math.round(c * 100)}%`;

export function buildExtractForm(file: File, engine: Engine, confirmRemote: boolean, describe: boolean): FormData {
  const form = new FormData();
  form.append("file", file);
  form.append("engine", engine);
  form.append("confirm_remote", String(confirmRemote));
  form.append("describe", String(engine === "ai_vision" && describe));
  return form;
}

export const extractImage = (file: File, engine: Engine, confirmRemote: boolean, describe: boolean) =>
  api<ExtractResult>("/image-prompt/extract", { method: "POST", body: buildExtractForm(file, engine, confirmRemote, describe) });

export const buildPrompt = (body: { template_id: string; extracted_text: string; thoughts: string; description?: string | null; attach_reminder: boolean }) =>
  api<BuildResult>("/image-prompt/build", { method: "POST", body });

export const useImagePromptStatus = () =>
  useQuery({ queryKey: ["image-prompt-status"], queryFn: () => api<ImagePromptStatus>("/image-prompt/status") });
export const useImagePromptTemplates = () =>
  useQuery({ queryKey: ["image-prompt-templates"], queryFn: () => api<PromptTemplate[]>("/image-prompt/templates"), staleTime: Infinity });

/** Copies text; falls back to a hidden textarea where the clipboard API is blocked. Returns success. */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    try {
      const area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      const ok = document.execCommand("copy");
      area.remove();
      return ok;
    } catch {
      return false;
    }
  }
}
