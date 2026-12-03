"use client";
// Token preview for a design system (ADR 0017, slice 2a). Everything from the pasted Markdown is shown as
// React text. Values that reach a `style` attribute pass the allow-list helpers in lib/design-system.ts.
// Defaults are always labelled "default"; meaning is never carried by colour alone.
import { AlertTriangle, Check, Info, X } from "lucide-react";
import type { CSSProperties, ReactNode } from "react";
import { ProgressBar, Section } from "@/components/common";
import {
  GROUP_LABELS, ROLE_LABEL, safeColour, safeFontFamily, safeNumber, safeShadow,
  type Analysis, type ContrastRow, type ExtraColour, type Report, type Theme, type Token, type TokenMap, type Warning,
} from "@/lib/design-system";
import { cn } from "@/lib/utils";

const TH = "px-2 py-1.5 text-left text-xs font-medium text-muted-foreground";
const TD = "px-2 py-1.5 align-middle";

export function SourceBadge({ token }: { token: { source: string; line: number | null } }) {
  const stated = token.source === "stated";
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap">
      <span className={cn("rounded-md border px-1.5 py-0.5 text-xs font-medium",
        stated ? "border-foreground/40 bg-muted" : "border-dashed border-muted-foreground italic text-muted-foreground")}>
        {stated ? "stated" : "default"}
      </span>
      {stated && token.line != null && <span className="text-xs text-muted-foreground">line {token.line}</span>}
    </span>
  );
}

const show = (v: unknown) => (typeof v === "boolean" ? (v ? "yes" : "no") : String(v));

function Note({ token }: { token: { note?: string } }) {
  return token.note ? <span className="block text-xs text-muted-foreground">{token.note}</span> : null;
}

// ---------------------------------------------------------------- coverage
function Coverage({ report }: { report: Report }) {
  const c = report.coverage;
  const groups = Object.entries(c.groups);
  return (
    <Section title="Coverage: what was stated and what is a default">
      <p className="text-sm" data-testid="coverage-summary">
        <strong>{c.stated}</strong> stated, <strong>{c.default}</strong> default, {c.total} in total —{" "}
        <strong>{c.percent_stated}%</strong> stated.
      </p>
      <ProgressBar value={c.percent_stated} className="mt-2 h-2.5" label={`${c.percent_stated}% of values were stated`} />
      <p className="mt-1 text-xs text-muted-foreground">
        Values the text did not state use a neutral built-in default and are labelled &ldquo;default&rdquo; below.
      </p>
      <table className="mt-3 w-full text-sm">
        <caption className="sr-only">Coverage by group</caption>
        <thead><tr><th scope="col" className={TH}>Group</th><th scope="col" className={TH}>Stated</th><th scope="col" className={TH}>Default</th><th scope="col" className={cn(TH, "w-1/3")}>Share stated</th></tr></thead>
        <tbody>
          {groups.map(([key, g]) => {
            const pct = g.total ? Math.round((100 * g.stated) / g.total) : 0;
            return (
              <tr key={key} className="border-t">
                <th scope="row" className={cn(TD, "text-left font-medium")}>{GROUP_LABELS[key] ?? ROLE_LABEL(key)}</th>
                <td className={TD}>{g.stated} of {g.total}</td>
                <td className={TD}>{g.default}</td>
                <td className={TD}>
                  <div className="flex items-center gap-2">
                    <ProgressBar value={pct} className="h-2" label={`${GROUP_LABELS[key] ?? key}: ${pct}% stated`} />
                    <span className="w-9 shrink-0 text-xs tabular-nums">{pct}%</span>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Section>
  );
}

// ---------------------------------------------------------------- colours
function Swatch({ label, token }: { label: string; token: Token<string> }) {
  const colour = safeColour(token.value);
  return (
    <li className="flex gap-3 rounded-lg border p-2">
      <span className="size-12 shrink-0 rounded-md border" style={colour ? { backgroundColor: colour } : undefined} aria-hidden />
      <div className="min-w-0 text-sm">
        <p className="font-medium">{label}</p>
        <p className="font-mono text-xs">{String(token.value)}{!colour && " (not a usable colour)"}</p>
        <SourceBadge token={token} />
        <Note token={token} />
      </div>
    </li>
  );
}

function Colours({ theme }: { theme: Theme }) {
  const { light, dark, extra } = theme.colors;
  return (
    <Section title="Colours">
      <h3 className="mb-2 text-sm font-medium">Light</h3>
      <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3" aria-label="Light colours">
        {Object.entries(light).map(([role, t]) => <Swatch key={role} label={ROLE_LABEL(role)} token={t} />)}
      </ul>
      {dark ? (
        <>
          <h3 className="mb-2 mt-4 text-sm font-medium">Dark</h3>
          <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3" aria-label="Dark colours">
            {Object.entries(dark).map(([role, t]) => <Swatch key={role} label={ROLE_LABEL(role)} token={t} />)}
          </ul>
        </>
      ) : (
        <p className="mt-3 text-sm text-muted-foreground">No dark colour set was stated.</p>
      )}
      {extra.length > 0 && (
        <>
          <h3 className="mb-2 mt-4 text-sm font-medium">Other named colours</h3>
          <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3" aria-label="Other named colours">
            {extra.map((c: ExtraColour, i) => (
              <Swatch key={`${c.name}-${i}`} label={`${c.name} (${c.mode})`} token={{ value: c.value, source: "stated", line: c.line }} />
            ))}
          </ul>
        </>
      )}
    </Section>
  );
}

// ---------------------------------------------------------------- typography
const HEADING_STYLES = new Set(["display", "h1", "h2", "h3", "h4", "h5", "h6"]);

function Typography({ theme }: { theme: Theme }) {
  const t = theme.typography;
  const family = (role: string) => safeFontFamily(t.fonts[role], role === "mono" ? "monospace" : "sans-serif");
  return (
    <Section title="Typography">
      <ul className="space-y-2" aria-label="Font families">
        {Object.entries(t.fonts).map(([role, f]) => (
          <li key={role} className="rounded-lg border p-2">
            <p className="text-sm">
              <span className="font-medium">{ROLE_LABEL(role)} font:</span> {f.value} <SourceBadge token={f} />
            </p>
            <Note token={f} />
            <p className="mt-1 text-lg" style={{ fontFamily: family(role) }}>
              The quick brown fox jumps over the lazy dog 0123456789
            </p>
          </li>
        ))}
      </ul>
      <h3 className="mb-1 mt-4 text-sm font-medium">Type scale</h3>
      <table className="w-full text-sm">
        <caption className="sr-only">Type scale: size, weight, line height and letter spacing per style</caption>
        <thead>
          <tr>
            {["Style", "Sample", "Size", "Weight", "Line height", "Letter spacing"].map((h) => <th key={h} scope="col" className={TH}>{h}</th>)}
          </tr>
        </thead>
        <tbody>
          {Object.entries(t.sizes).map(([style, size]) => {
            const weight = t.weights[style], lh = t.line_heights[style], ls = t.letter_spacing[style];
            const css: CSSProperties = {
              fontFamily: family(HEADING_STYLES.has(style) ? "heading" : "body"),
              fontSize: safeNumber(size.value, 8, 64),
              fontWeight: safeNumber(weight?.value, 100, 900),
              lineHeight: safeNumber(lh?.value, 0.8, 3),
              letterSpacing: ls ? `${safeNumber(ls.value, -0.2, 0.5) ?? 0}em` : undefined,
            };
            return (
              <tr key={style} className="border-t">
                <th scope="row" className={cn(TD, "text-left font-medium")}>{style}</th>
                <td className={TD}><span style={css}>Sample text</span></td>
                <td className={TD}>{size.value} px <SourceBadge token={size} /><Note token={size} /></td>
                <td className={TD}>{weight ? <>{weight.value} <SourceBadge token={weight} /></> : "—"}</td>
                <td className={TD}>{lh ? <>{lh.value} <SourceBadge token={lh} /></> : "—"}</td>
                <td className={TD}>{ls ? <>{ls.value} em <SourceBadge token={ls} /></> : "—"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <h3 className="mb-1 mt-4 text-sm font-medium">Weight names</h3>
      <TokenTable map={t.weight_scale} caption="Named font weights" />
    </Section>
  );
}

// ---------------------------------------------------------------- generic tables and samples
function TokenTable({ map, caption, unit = "", sample }: {
  map: TokenMap; caption: string; unit?: string; sample?: (t: Token) => ReactNode;
}) {
  return (
    <table className="w-full text-sm">
      <caption className="sr-only">{caption}</caption>
      <thead><tr><th scope="col" className={TH}>Name</th><th scope="col" className={TH}>Value</th>{sample && <th scope="col" className={TH}>Sample</th>}<th scope="col" className={TH}>Source</th></tr></thead>
      <tbody>
        {Object.entries(map).map(([name, t]) => (
          <tr key={name} className="border-t">
            <th scope="row" className={cn(TD, "text-left font-medium")}>{name.replace(/_/g, " ")}</th>
            <td className={cn(TD, "font-mono text-xs")}>{show(t.value)}{unit}<Note token={t} /></td>
            {sample && <td className={TD}>{sample(t)}</td>}
            <td className={TD}><SourceBadge token={t} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Shape({ theme }: { theme: Theme }) {
  const cw = theme.content_width;
  const cwPct = safeNumber(cw.value, 0, 1600) ?? 0;
  return (
    <Section title="Spacing, shape and layout">
      <h3 className="mb-1 text-sm font-medium">Spacing</h3>
      <TokenTable map={theme.spacing} unit=" px" caption="Spacing scale"
        sample={(t) => <span className="inline-block h-3 rounded-sm bg-foreground/70" style={{ width: safeNumber(t.value, 0, 240) ?? 0 }} aria-hidden />} />
      <h3 className="mb-1 mt-4 text-sm font-medium">Corner radii</h3>
      <TokenTable map={theme.radii} unit=" px" caption="Corner radii"
        sample={(t) => <span className="inline-block size-8 border-2 border-foreground/70 bg-muted" style={{ borderRadius: safeNumber(t.value, 0, 16) ?? 0 }} aria-hidden />} />
      <h3 className="mb-1 mt-4 text-sm font-medium">Border widths</h3>
      <TokenTable map={theme.border_widths} unit=" px" caption="Border widths"
        sample={(t) => <span className="inline-block h-0 w-16 border-foreground/70" style={{ borderTopWidth: safeNumber(t.value, 0, 12) ?? 0, borderTopStyle: "solid" }} aria-hidden />} />
      <h3 className="mb-1 mt-4 text-sm font-medium">Shadows</h3>
      <TokenTable map={theme.shadows} caption="Shadows"
        sample={(t) => <span className="inline-block size-8 rounded-md border bg-card" style={{ boxShadow: safeShadow(t.value) }} aria-hidden />} />
      <h3 className="mb-1 mt-4 text-sm font-medium">Breakpoints</h3>
      <TokenTable map={theme.breakpoints} unit=" px" caption="Breakpoints" />
      <h3 className="mb-1 mt-4 text-sm font-medium">Content width</h3>
      <p className="text-sm">{cw.value} px <SourceBadge token={cw} /></p>
      <div className="mt-1 h-2 w-full rounded-full bg-muted" aria-hidden>
        <div className="h-2 rounded-full bg-foreground/70" style={{ width: `${Math.min(100, (cwPct / 1600) * 100)}%` }} />
      </div>
      <p className="mt-1 text-xs text-muted-foreground">Bar shows the width against 1,600 px.</p>
    </Section>
  );
}

function ComponentRules({ theme }: { theme: Theme }) {
  return (
    <Section title="Component rules">
      <table className="w-full text-sm">
        <caption className="sr-only">Component rules</caption>
        <thead><tr><th scope="col" className={TH}>Component</th><th scope="col" className={TH}>Property</th><th scope="col" className={TH}>Value</th><th scope="col" className={TH}>Source</th></tr></thead>
        <tbody>
          {Object.entries(theme.components).flatMap(([comp, props]) =>
            Object.entries(props).map(([prop, t], i) => (
              <tr key={`${comp}-${prop}`} className="border-t">
                <th scope="row" className={cn(TD, "text-left font-medium")}>{i === 0 ? comp : <span className="sr-only">{comp}</span>}</th>
                <td className={TD}>{prop.replace(/_/g, " ")}</td>
                <td className={cn(TD, "font-mono text-xs")}>{show(t.value)}<Note token={t} /></td>
                <td className={TD}><SourceBadge token={t} /></td>
              </tr>
            )))}
        </tbody>
      </table>
    </Section>
  );
}

// ---------------------------------------------------------------- contrast and warnings
function Pass({ ok, level }: { ok: boolean; level: string }) {
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap">
      {ok ? <Check className="size-3.5" aria-hidden /> : <X className="size-3.5" aria-hidden />}
      {level} {ok ? "pass" : "fail"}
    </span>
  );
}

function ContrastTable({ rows }: { rows: ContrastRow[] }) {
  return (
    <Section title="Contrast (WCAG 2)">
      <table className="w-full text-sm">
        <caption className="sr-only">Contrast ratio of text colours on their backgrounds, with AA and AAA results</caption>
        <thead><tr>{["Pair", "Set", "Sample", "Ratio", "AA (4.5:1)", "AAA (7:1)"].map((h) => <th key={h} scope="col" className={TH}>{h}</th>)}</tr></thead>
        <tbody>
          {rows.map((r) => {
            const fg = safeColour(r.foreground_value), bg = safeColour(r.background_value);
            return (
              <tr key={`${r.mode}-${r.foreground}-${r.background}`} className="border-t">
                <td className={TD}>{ROLE_LABEL(r.foreground)} on {r.background.replace(/_/g, " ")}</td>
                <td className={TD}>{r.mode}</td>
                <td className={TD}><span className="rounded border px-2 py-0.5 text-sm font-medium" style={{ color: fg, backgroundColor: bg }}>Aa</span></td>
                <td className={cn(TD, "tabular-nums")}>{r.ratio}:1</td>
                <td className={TD}><Pass ok={r.passes_aa} level="AA" /></td>
                <td className={TD}><Pass ok={r.passes_aaa} level="AAA" /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Section>
  );
}

function Warnings({ warnings }: { warnings: Warning[] }) {
  return (
    <Section title={`Warnings and notes (${warnings.length})`}>
      {warnings.length === 0 ? (
        <p className="text-sm text-muted-foreground">Nothing to report.</p>
      ) : (
        <ul className="space-y-1.5">
          {warnings.map((w, i) => {
            const warn = w.severity === "warning" || w.severity === "error";
            const Icon = warn ? AlertTriangle : Info;
            return (
              <li key={i} className="flex items-start gap-2 rounded-lg border p-2 text-sm">
                <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
                <span>
                  <strong>{warn ? "Warning" : "Note"}:</strong> {w.message}
                  {w.line != null && <span className="ml-1 text-xs text-muted-foreground">(line {w.line})</span>}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </Section>
  );
}

/** The whole read-only preview of one analysis. */
export function TokenPreview({ analysis }: { analysis: Analysis }) {
  const { theme, report } = analysis;
  return (
    <div className="space-y-4" data-testid="token-preview">
      <Coverage report={report} />
      <Warnings warnings={report.warnings} />
      <Colours theme={theme} />
      <Typography theme={theme} />
      <Shape theme={theme} />
      <ComponentRules theme={theme} />
      <ContrastTable rows={report.contrast} />
    </div>
  );
}
