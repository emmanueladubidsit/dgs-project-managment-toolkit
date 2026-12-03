// Types, safe-value helpers and data hooks for Design systems (ADR 0017, slice 2a).
// The Markdown is untrusted. The server returns an allow-listed theme, but values are checked again here
// before they reach a `style` attribute, and every string is rendered as React text, never as HTML.
import { useQuery } from "@tanstack/react-query";
import { api } from "./api";
import { useAction } from "./queries";

export const MAX_MARKDOWN_BYTES = 200 * 1024;

export interface Token<T = string | number | boolean> {
  value: T;
  source: "stated" | "default";
  line: number | null;
  note?: string;
}
export interface FontToken extends Token<string> { stack?: string[]; generic?: string }
export interface ExtraColour { name: string; value: string; mode: string; source: string; line: number | null }
export type TokenMap<T = string | number | boolean> = Record<string, Token<T>>;

export interface Theme {
  version: number;
  colors: { light: TokenMap<string>; dark: TokenMap<string> | null; extra: ExtraColour[] };
  typography: {
    fonts: Record<string, FontToken>;
    sizes: TokenMap<number>; weights: TokenMap<number>; weight_scale: TokenMap<number>;
    line_heights: TokenMap<number>; letter_spacing: TokenMap<number>;
  };
  spacing: TokenMap<number>; radii: TokenMap<number>; border_widths: TokenMap<number>;
  shadows: TokenMap<string>; breakpoints: TokenMap<number>;
  content_width: Token<number>;
  components: Record<string, TokenMap>;
}
export interface Warning { code: string; severity: string; message: string; line: number | null }
export interface ContrastRow {
  foreground: string; background: string; foreground_value: string; background_value: string;
  mode: string; ratio: number; passes_aa: boolean; passes_aaa: boolean;
}
export interface GroupCoverage { stated: number; default: number; total: number }
export interface Report {
  coverage: { stated: number; default: number; total: number; percent_stated: number; groups: Record<string, GroupCoverage> };
  warnings: Warning[];
  contrast: ContrastRow[];
  stats: Record<string, number>;
}
export interface Analysis { theme: Theme; report: Report }
export interface DesignSystem extends Analysis {
  id: string; name: string; source_markdown: string; created_at: string; updated_at: string;
}
export interface DesignSystemSummary {
  id: string; name: string; created_at: string; updated_at: string;
  counts: { stated: number; default: number; warnings: number; extra_colours: number; has_dark: boolean };
}

// ---------------------------------------------------------------- early checks
export const byteLength = (text: string) => new TextEncoder().encode(text).length;
export const kb = (bytes: number) => Math.floor(bytes / 1024);

/** Same wording as the server's 413, shown before anything is sent. Null when within the limit. */
export function sizeProblem(text: string): string | null {
  const size = byteLength(text);
  if (size <= MAX_MARKDOWN_BYTES) return null;
  return `The Markdown is ${kb(size)} KB; the limit is ${kb(MAX_MARKDOWN_BYTES)} KB. Remove sections you do not need and try again.`;
}

// ---------------------------------------------------------------- safe values for style attributes
const HEX = /^#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/i;
const FAMILY = /^[A-Za-z0-9][A-Za-z0-9 -]{0,59}$/;
const SHADOW = /^(?:-?\d+(?:\.\d+)?(?:px)?\s+){2,4}#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/i;
const GENERICS = ["sans-serif", "serif", "monospace"];

/** A colour that is safe to use as a CSS value, or undefined. */
export const safeColour = (v: unknown) => (typeof v === "string" && HEX.test(v) ? v : undefined);
export const safeShadow = (v: unknown) => (typeof v === "string" && SHADOW.test(v) ? v : undefined);

/** A number clamped to a sensible drawing range, or undefined. */
export function safeNumber(v: unknown, min: number, max: number): number | undefined {
  return typeof v === "number" && Number.isFinite(v) ? Math.min(max, Math.max(min, v)) : undefined;
}

/**
 * A font-family value for a sample: only names made of letters, digits, spaces and hyphens from the
 * theme's stack, then the generic family (falling back to sans-serif). Nothing else reaches CSS.
 */
export function safeFontFamily(font: FontToken | undefined, fallback = "sans-serif"): string {
  const names = (font?.stack?.length ? font.stack : font ? [font.value] : []).filter(
    (n) => typeof n === "string" && FAMILY.test(n),
  );
  const generic = font?.generic && GENERICS.includes(font.generic) ? font.generic : fallback;
  return [...names.map((n) => `"${n}"`), generic].join(", ");
}

export const GROUP_LABELS: Record<string, string> = {
  colors: "Colours", colors_dark: "Dark colours", fonts: "Fonts", sizes: "Type sizes", weights: "Font weights",
  line_heights: "Line heights", letter_spacing: "Letter spacing", spacing: "Spacing", radii: "Corner radii",
  border_widths: "Border widths", shadows: "Shadows", breakpoints: "Breakpoints", content_width: "Content width",
  components: "Component rules",
};
export const ROLE_LABEL = (role: string) => {
  const s = role.replace(/_/g, " ");
  return s.charAt(0).toUpperCase() + s.slice(1);
};

// ---------------------------------------------------------------- API
export const previewDesignSystem = (markdown: string, name?: string) =>
  api<Analysis>("/design-systems/preview", { method: "POST", body: { name: name || undefined, markdown } });

export const useDesignSystems = () =>
  useQuery({ queryKey: ["design-systems"], queryFn: () => api<DesignSystemSummary[]>("/design-systems") });
export const useDesignSystem = (id: string) =>
  useQuery({ queryKey: ["design-system", id], queryFn: () => api<DesignSystem>(`/design-systems/${id}`) });

export const useKeepDesignSystem = () =>
  useAction((body: { name: string; markdown: string }) => api<DesignSystem>("/design-systems", { method: "POST", body }),
    { success: "Design system kept." });
export const useUpdateDesignSystem = (id: string) =>
  useAction((body: { name?: string; markdown?: string }) => api<DesignSystem>(`/design-systems/${id}`, { method: "PATCH", body }),
    { success: "Design system saved." });
export const useDeleteDesignSystem = () =>
  useAction((id: string) => api<void>(`/design-systems/${id}`, { method: "DELETE" }), { success: "Design system deleted." });
