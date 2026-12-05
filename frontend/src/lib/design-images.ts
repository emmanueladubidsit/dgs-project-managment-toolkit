// Pictures for the Prototype builder (ADR 0017, slice 2c). The server re-encodes every upload and is the
// only judge of what is acceptable; the checks here only save a round trip and explain problems plainly.
import { api, ApiError } from "./api";

export interface DesignImage { id: string; name: string; mime: string; width: number; height: number; bytes: number }
export interface PurgeResult { purged: number; freed_bytes: number }

export const IMAGE_MAX_BYTES = 10 * 1024 * 1024;
export const IMAGE_ACCEPT = "image/png,image/jpeg,image/webp,image/gif,image/bmp";
const TYPES = new Set(["image/png", "image/jpeg", "image/webp", "image/gif", "image/bmp"]);
const EXTENSIONS = /\.(png|jpe?g|webp|gif|bmp)$/i;

export const imageUrl = (id: string) => `/api/design-images/${encodeURIComponent(id)}/raw`;

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} bytes`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(n < 10 * 1024 ? 1 : 0)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

/** Why a file cannot be used, or null. Mirrors the server's first checks so the owner does not wait for a refusal. */
export function imageFileProblem(file: File): string | null {
  const typeOk = file.type ? TYPES.has(file.type) : EXTENSIONS.test(file.name);
  if (!typeOk) return "That file is not a picture this tool can use. Choose a PNG, JPEG, WebP, GIF or BMP file.";
  if (file.size === 0) return "That file is empty.";
  if (file.size > IMAGE_MAX_BYTES) return `That picture is ${formatBytes(file.size)}. The most allowed is 10 MB.`;
  return null;
}

const UPLOAD_MESSAGES: Record<string, string> = {
  unsupported_image_type: "That file is not a picture this tool can use. Choose a PNG, JPEG, WebP, GIF or BMP file.",
  image_too_large: "That picture is too large. Pictures can be up to 10 MB and 40 megapixels, and must still be under 2 MB after being reduced to 1,600 pixels. Try a smaller picture.",
  unreadable_image: "The file could not be read as a picture. It may be damaged. Try saving it again from the program that made it.",
  invalid_image: "The file is empty or is not a picture. Choose another file.",
};
/** A plain-language message for a failed upload, from the API's error code. */
export function uploadMessage(e: unknown): string {
  if (e instanceof ApiError) return UPLOAD_MESSAGES[e.code] ?? e.message;
  return e instanceof Error ? e.message : "The picture could not be uploaded.";
}

export function uploadImage(file: File): Promise<DesignImage> {
  const form = new FormData();
  form.append("file", file);
  form.append("name", file.name.slice(0, 200));
  return api<DesignImage>("/design-images", { method: "POST", body: form });
}
export const fetchImage = (id: string) => api<DesignImage>(`/design-images/${id}`);
export const deleteImage = (id: string) => api<void>(`/design-images/${id}`, { method: "DELETE" });
export const purgeImages = () => api<PurgeResult>("/design-images/purge", { method: "POST" });

export function purgeSummary(r: PurgeResult): string {
  if (r.purged === 0) return "Nothing to tidy: there are no unused pictures older than 24 hours.";
  return `Removed ${r.purged} unused picture${r.purged === 1 ? "" : "s"} and freed ${formatBytes(r.freed_bytes)}.`;
}
