// Display options for the AI governance section only (ADR 0022). Remembered in this browser; every storage
// access is wrapped because storage can be blocked or empty. Nothing here leaves the browser.

export const THEMES = ["default", "high-contrast"] as const;
export const DENSITIES = ["standard", "comfortable"] as const;
export type Theme = (typeof THEMES)[number];
export type Density = (typeof DENSITIES)[number];
export interface DisplayOptions { theme: Theme; density: Density }

export const THEME_LABEL: Record<Theme, string> = { default: "Default", "high-contrast": "High contrast" };
export const DENSITY_LABEL: Record<Density, string> = { standard: "Standard", comfortable: "Comfortable" };

export const DEFAULT_OPTIONS: DisplayOptions = { theme: "default", density: "standard" };
export const STORAGE_KEY = "dgs.aiGovernance.display.v1";

/** High-contrast tokens. The same values are written in ai-governance.css; a test checks both agree and meet WCAG 2.2 AA. */
export const HIGH_CONTRAST_TOKENS = {
  background: "#ffffff",
  foreground: "#000000",
  mutedBackground: "#f0f0f0",
  mutedForeground: "#262626",
  border: "#595959",
  primary: "#003078",
  primaryForeground: "#ffffff",
  focus: "#003078",
} as const;

export function parseOptions(raw: string | null): DisplayOptions {
  if (!raw) return DEFAULT_OPTIONS;
  try {
    const v = JSON.parse(raw) as Partial<DisplayOptions> | null;
    return {
      theme: THEMES.includes(v?.theme as Theme) ? (v!.theme as Theme) : DEFAULT_OPTIONS.theme,
      density: DENSITIES.includes(v?.density as Density) ? (v!.density as Density) : DEFAULT_OPTIONS.density,
    };
  } catch {
    return DEFAULT_OPTIONS;
  }
}

export function loadOptions(): DisplayOptions {
  try { return parseOptions(window.localStorage.getItem(STORAGE_KEY)); } catch { return DEFAULT_OPTIONS; }
}

export function saveOptions(options: DisplayOptions): boolean {
  try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(options)); return true; } catch { return false; }
}

/** The attributes the section wrapper carries; CSS reads them. */
export function optionAttributes(o: DisplayOptions) {
  return { "data-ag-theme": o.theme, "data-ag-density": o.density } as const;
}

// Contrast helpers (WCAG relative luminance), used by tests and kept beside the tokens they check.
function channel(c: number) { const s = c / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; }
export function luminance(hex: string): number {
  const n = parseInt(hex.slice(1), 16);
  return 0.2126 * channel((n >> 16) & 255) + 0.7152 * channel((n >> 8) & 255) + 0.0722 * channel(n & 255);
}
export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}
