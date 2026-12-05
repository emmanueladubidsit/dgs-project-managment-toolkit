"use client";
// Properties, actions, document settings and JSON for the Prototype builder. All forms are generated
// from the server's registry, so a new component or property needs no change here.
import { useMutation } from "@tanstack/react-query";
import { Copy, Loader2, Plus, Trash2 } from "lucide-react";
import { useId, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api";
import {
  countNodes, starterValue, validateSpec, type ComponentDef, type Issue, type ParsedIssue,
  type RegistryIndex, type Spec, type SpecAction, type SpecNode,
} from "@/lib/design-document";
import { ErrorText, NativeSelect, PropField, Switch, type FieldCtx } from "./prototype-fields";

type Obj = Record<string, unknown>;

// ---------------------------------------------------------------- properties
export function PropsForm({ node, ctx, issues, onChange }: {
  node: SpecNode; ctx: FieldCtx; issues: ParsedIssue[]; onChange: (n: SpecNode) => void;
}) {
  const comp = ctx.idx.byType[node.type];
  if (!comp) return <p className="text-sm text-destructive">Unknown component type “{node.type}”.</p>;
  const props: Obj = node.props ?? {};
  const set = (name: string, v: unknown) => {
    let next: Obj = { ...props };
    if (v === undefined) delete next[name]; else next[name] = v;
    // Table rows keep one cell per column.
    const tableProp = comp.props.find((q) => q.kind === "table-data");
    if (tableProp && name === "columns" && Array.isArray(next[tableProp.name])) {
      const n = Array.isArray(v) ? v.length : 0;
      const rows = (next[tableProp.name] as unknown[]).map((r) => Array.from({ length: n }, (_, k) => (Array.isArray(r) && typeof r[k] === "string" ? r[k] : "")));
      next = { ...next, [tableProp.name]: rows };
    }
    const { props: _drop, ...rest } = node; void _drop;
    onChange(Object.keys(next).length ? { ...rest, props: next } : rest);
  };
  return (
    <div className="space-y-3">
      <p className="text-xs text-muted-foreground">{comp.description}</p>
      {comp.props.map((def) => (
        <PropField key={`${node.id}:${def.name}`} def={def} ctx={ctx} issues={issues} path={`props.${def.name}`} value={props[def.name]}
          siblings={props} onChange={(v) => set(def.name, v)} />
      ))}
    </div>
  );
}

// ---------------------------------------------------------------- actions
export function ActionsEditor({ node, comp, ctx, issues, onChange }: {
  node: SpecNode; comp: ComponentDef; ctx: FieldCtx; issues: ParsedIssue[]; onChange: (n: SpecNode) => void;
}) {
  const actions = node.actions ?? [];
  const events = Object.keys(comp.actions);
  const max = ctx.idx.registry.limits.max_actions_per_node;
  const commit = (next: SpecAction[]) => {
    const { actions: _drop, ...rest } = node; void _drop;
    onChange(next.length ? { ...rest, actions: next } : rest);
  };
  if (events.length === 0) return <p className="text-sm text-muted-foreground">{comp.label} has no events, so it cannot run actions.</p>;

  /** An action of `type` with its required parameters filled with sensible starting values. */
  const fresh = (on: string, type: string): SpecAction => {
    const def = ctx.idx.actionByType[type];
    const a: SpecAction = { on, type };
    const names = new Set<string>();
    for (const p of def?.params ?? []) {
      if (!p.required) continue;
      const v = starterValue(ctx.idx, p, p.label, names);
      if (v !== undefined && p.kind !== "node-ref") a[p.name] = v;
    }
    return a;
  };
  const eventTypes = (on: string) => comp.actions[on] ?? [];

  return (
    <div className="space-y-3">
      <p className="text-xs text-muted-foreground">
        Actions run in the prototype when the event happens. Allowed events: {events.join(", ")}. A component can have at most {max} actions.
      </p>
      {actions.length === 0 && <p className="text-sm text-muted-foreground">No actions yet.</p>}
      {actions.map((a, i) => {
        const def = ctx.idx.actionByType[a.type];
        const here = issues.filter((x) => x.rest === `actions[${i}]` || x.rest === `actions[${i}].on` || x.rest === `actions[${i}].type`);
        return (
          <fieldset key={i} className="space-y-2 rounded-lg border p-2.5">
            <legend className="px-1 text-sm font-medium">Action {i + 1}</legend>
            <ErrorText issues={here} />
            <div className="grid grid-cols-2 gap-2">
              <div className="space-y-1">
                <Label htmlFor={`act-${node.id}-${i}-on`}>When</Label>
                <NativeSelect id={`act-${node.id}-${i}-on`} value={a.on} onChange={(on) => {
                  const types = eventTypes(on);
                  commit(actions.map((x, k) => (k === i ? (types.includes(x.type) ? { ...x, on } : fresh(on, types[0])) : x)));
                }}>
                  {events.map((e) => <option key={e} value={e}>{e}</option>)}
                  {!events.includes(a.on) && <option value={a.on}>{a.on} (not allowed)</option>}
                </NativeSelect>
              </div>
              <div className="space-y-1">
                <Label htmlFor={`act-${node.id}-${i}-type`}>Do</Label>
                <NativeSelect id={`act-${node.id}-${i}-type`} value={a.type} onChange={(type) => commit(actions.map((x, k) => (k === i ? fresh(x.on, type) : x)))}>
                  {eventTypes(a.on).map((t) => <option key={t} value={t}>{ctx.idx.actionByType[t]?.label ?? t}</option>)}
                  {!eventTypes(a.on).includes(a.type) && <option value={a.type}>{a.type} (not allowed here)</option>}
                </NativeSelect>
              </div>
            </div>
            {def && <p className="text-xs text-muted-foreground">{def.description}</p>}
            {def?.params.map((p) => (
              <PropField key={p.name} def={p} ctx={ctx} issues={issues} path={`actions[${i}].${p.name}`} value={a[p.name]}
                refFilter={p.name === "tab" ? (n, parent) => parent?.id === a.target : undefined}
                onChange={(v) => commit(actions.map((x, k) => {
                  if (k !== i) return x;
                  const nx = { ...x }; if (v === undefined) delete nx[p.name]; else nx[p.name] = v;
                  if (p.name === "target") delete nx.tab; // a tab belongs to its tab set
                  return nx;
                }))} />
            ))}
            <Button type="button" variant="outline" size="sm" onClick={() => commit(actions.filter((_, k) => k !== i))}>
              <Trash2 aria-hidden /> Remove action {i + 1}
            </Button>
          </fieldset>
        );
      })}
      <Button type="button" variant="outline" size="sm" disabled={actions.length >= max}
        onClick={() => commit([...actions, fresh(events[0], eventTypes(events[0])[0])])}>
        <Plus aria-hidden /> Add action
      </Button>
      {actions.length >= max && <p className="text-xs text-muted-foreground">A component can have at most {max} actions.</p>}
    </div>
  );
}

// ---------------------------------------------------------------- document settings
const SETTING_LABEL: Record<string, string> = {
  viewport: "Preview width preset", wireframe_default: "Start in wireframe mode (greyscale)",
  show_controls: "Show the prototype controls bar", web_fonts: "Load web fonts (Google Fonts)",
  page_size: "Word page size", orientation: "Word page orientation", margins: "Word page margins",
};
const WORD_SETTINGS = ["page_size", "orientation", "margins"];
export function SettingsPanel({ spec, idx, issues, onChange }: {
  spec: Spec; idx: RegistryIndex; issues: ParsedIssue[]; onChange: (s: Spec) => void;
}) {
  const id = useId();
  const max = idx.registry.limits.max_title_length;
  const settings: Obj = spec.settings ?? {};
  const titleIssues = issues.filter((i) => i.screenIndex === null && i.rest === "title");
  return (
    <div className="space-y-3">
      <div className="space-y-1">
        <div className="flex items-baseline justify-between"><Label htmlFor={`${id}-title`}>Title shown in the prototype</Label>
          <span className={`text-xs tabular-nums ${spec.title.length > max ? "font-medium text-destructive" : "text-muted-foreground"}`}>{spec.title.length} / {max}{spec.title.length > max ? " (too long)" : ""}</span></div>
        <Input id={`${id}-title`} value={spec.title} autoComplete="off" aria-invalid={titleIssues.length > 0 || undefined} onChange={(e) => onChange({ ...spec, title: e.target.value })} />
        <ErrorText issues={titleIssues} />
      </div>
      {idx.registry.settings.some((s) => WORD_SETTINGS.includes(s.name)) && (
        <p className="rounded-md border bg-muted/40 p-2 text-xs" role="note">
          Page size, orientation and margins apply to the Word download only. They do not change the preview or the HTML file.
        </p>
      )}
      {idx.registry.settings.map((s) => {
        const issuesHere = issues.filter((i) => i.screenIndex === null && i.rest === `settings.${s.name}`);
        const value = s.name in settings ? settings[s.name] : s.default;
        const set = (v: unknown) => onChange({ ...spec, settings: { ...settings, [s.name]: v } });
        return (
          <div key={s.name} className="space-y-1">
            {s.kind === "bool" ? (
              <div className="flex items-center justify-between gap-2">
                <Label htmlFor={`${id}-${s.name}`} className="font-normal">{SETTING_LABEL[s.name] ?? s.name}</Label>
                <Switch id={`${id}-${s.name}`} checked={Boolean(value)} onChange={set} />
              </div>
            ) : (
              <>
                <Label htmlFor={`${id}-${s.name}`}>{SETTING_LABEL[s.name] ?? s.name}</Label>
                <NativeSelect id={`${id}-${s.name}`} value={String(value ?? "")} onChange={set}>
                  {(s.options ?? []).map((o) => <option key={o} value={o}>{o}</option>)}
                </NativeSelect>
              </>
            )}
            {s.name === "web_fonts" && (
              <p className="text-xs text-muted-foreground">
                When this is on, the saved HTML file asks Google Fonts for the named fonts each time the file is viewed, which makes a network request.
                It is off by default, and the in-app preview does not make that request.
              </p>
            )}
            {s.name === "viewport" && <p className="text-xs text-muted-foreground">Stored with the document as its intended screen size.</p>}
            <ErrorText issues={issuesHere} />
          </div>
        );
      })}
    </div>
  );
}

// ---------------------------------------------------------------- JSON view and import
export function JsonPanel({ spec, idx, onImport }: { spec: Spec; idx: RegistryIndex; onImport: (s: Spec) => void }) {
  const id = useId();
  const json = useMemo(() => JSON.stringify(spec, null, 2), [spec]);
  const [copied, setCopied] = useState("");
  const [text, setText] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const [issues, setIssues] = useState<Issue[]>([]);
  const [checked, setChecked] = useState<Spec | null>(null);

  const copy = async () => {
    try { await navigator.clipboard.writeText(json); setCopied("Copied to the clipboard."); }
    catch { setCopied("Could not copy automatically. Select the text and copy it."); }
  };
  const reset = () => { setProblem(null); setIssues([]); setChecked(null); };
  const check = useMutation({
    mutationFn: async () => {
      let parsed: unknown;
      try { parsed = JSON.parse(text); } catch (e) { throw new Error(`That is not valid JSON: ${(e as Error).message}`); }
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error("The JSON must be an object with a screens list.");
      if (new TextEncoder().encode(text).length > idx.registry.limits.max_spec_bytes) throw new Error(`The JSON is over the ${Math.floor(idx.registry.limits.max_spec_bytes / 1024)} KB limit.`);
      const res = await validateSpec(parsed);
      return { parsed: parsed as Spec, res };
    },
    onSuccess: ({ parsed, res }) => {
      reset();
      if (res.ok) setChecked(parsed); else setIssues(res.errors);
    },
    onError: (e) => { reset(); setProblem(errorMessage(e)); },
  });

  return (
    <div className="space-y-5">
      <section aria-labelledby={`${id}-view`} className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <h3 id={`${id}-view`} className="text-sm font-medium">Page spec (read only)</h3>
          <Button type="button" variant="outline" size="sm" onClick={copy}><Copy aria-hidden /> Copy JSON</Button>
        </div>
        <Textarea readOnly value={json} rows={12} spellCheck={false} aria-labelledby={`${id}-view`} className="font-mono text-xs" />
        <p role="status" aria-live="polite" className="text-xs text-muted-foreground">{copied}</p>
      </section>
      <section aria-labelledby={`${id}-import`} className="space-y-2">
        <h3 id={`${id}-import`} className="text-sm font-medium">Import JSON</h3>
        <p className="text-xs text-muted-foreground">Paste a page spec. It is checked by the server first, and nothing in the editor changes unless it is valid and you choose to replace.</p>
        <Label htmlFor={`${id}-paste`} className="sr-only">JSON to import</Label>
        <Textarea id={`${id}-paste`} value={text} rows={6} spellCheck={false} className="font-mono text-xs" placeholder='{"version": 1, "title": "…", "screens": [ … ]}'
          onChange={(e) => { setText(e.target.value); reset(); }} />
        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" variant="outline" size="sm" disabled={!text.trim() || check.isPending} onClick={() => check.mutate()}>
            {check.isPending && <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden />} Check JSON
          </Button>
          {checked && (
            <Button type="button" size="sm" onClick={() => { onImport(checked); setText(""); reset(); setCopied("Imported. The previous spec was replaced in the editor; it is not saved until you save."); }}>
              Replace the current prototype
            </Button>
          )}
        </div>
        <div role="status" aria-live="polite" className="space-y-1 text-sm">
          {check.isPending && <p>Checking…</p>}
          {checked && <p>Valid: {checked.screens.length} screen{checked.screens.length === 1 ? "" : "s"}, {countNodes(checked)} components. Choose Replace to use it.</p>}
        </div>
        {problem && <p role="alert" className="text-sm text-destructive">{problem}</p>}
        {issues.length > 0 && (
          <div role="alert" className="space-y-1">
            <p className="text-sm font-medium text-destructive">Not imported. {issues.length} problem{issues.length === 1 ? "" : "s"}:</p>
            <ul className="max-h-48 list-disc space-y-0.5 overflow-auto pl-5 text-xs">
              {issues.map((i, k) => <li key={k}><code className="break-all">{i.path}</code>: {i.message}</li>)}
            </ul>
          </div>
        )}
      </section>
    </div>
  );
}
