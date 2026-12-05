"use client";
// Property controls for the Prototype builder, generated from the server's component registry: one
// control per prop kind. Values are plain data; spec text is only ever rendered as React text.
import { AlertCircle, ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";
import { useId, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  allNodes, type ParsedIssue, type PropDef, type RegistryIndex, type Spec, type SpecNode,
} from "@/lib/design-document";
import { cn } from "@/lib/utils";
import { ImageField } from "./prototype-image";

export interface FieldCtx { idx: RegistryIndex; spec: Spec; selfId: string | null }
type Obj = Record<string, unknown>;

const SELECT_CLASS = "h-8 w-full min-w-0 rounded-lg border border-input bg-transparent px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 aria-invalid:border-destructive";

export function NativeSelect({ id, value, onChange, children, invalid, describedBy, label, className }: {
  id?: string; value: string; onChange: (v: string) => void; children: ReactNode; invalid?: boolean;
  describedBy?: string; label?: string; className?: string;
}) {
  return (
    <select id={id} value={value} aria-label={label} aria-invalid={invalid || undefined} aria-describedby={describedBy}
      className={cn(SELECT_CLASS, className)} onChange={(e) => onChange(e.target.value)}>
      {children}
    </select>
  );
}

export function Switch({ id, checked, onChange, label, describedBy }: { id?: string; checked: boolean; onChange: (v: boolean) => void; label?: string; describedBy?: string }) {
  return (
    <button id={id} type="button" role="switch" aria-checked={checked} aria-label={label} aria-describedby={describedBy}
      onClick={() => onChange(!checked)}
      className={cn("relative inline-flex h-5 w-9 shrink-0 items-center rounded-full border transition-colors focus-visible:ring-3 focus-visible:ring-ring/50 motion-reduce:transition-none",
        checked ? "border-primary bg-primary" : "border-input bg-muted")}>
      <span aria-hidden className={cn("block size-3.5 rounded-full bg-background shadow transition-transform motion-reduce:transition-none", checked ? "translate-x-[18px]" : "translate-x-0.5")} />
    </button>
  );
}

export function ErrorText({ id, issues }: { id?: string; issues: { message: string }[] }) {
  if (!issues.length) return null;
  return (
    <div id={id} className="space-y-0.5">
      {issues.map((i, k) => (
        <p key={k} className="flex items-start gap-1 text-xs text-destructive">
          <AlertCircle className="mt-0.5 size-3.5 shrink-0" aria-hidden /><span><span className="font-medium">Problem: </span>{i.message}</span>
        </p>
      ))}
    </div>
  );
}

function Shell({ def, htmlFor, counter, issues, errId, children, inlineLabel }: {
  def: PropDef; htmlFor?: string; counter?: ReactNode; issues: ParsedIssue[]; errId: string; children: ReactNode; inlineLabel?: boolean;
}) {
  return (
    <div className="space-y-1" data-prop={def.name}>
      <div className="flex items-baseline justify-between gap-2">
        <Label htmlFor={htmlFor} className={inlineLabel ? "font-normal" : undefined}>
          {def.label}
          {def.required && <><span aria-hidden className="text-destructive"> *</span><span className="sr-only"> (required)</span></>}
        </Label>
        {counter}
      </div>
      {children}
      {def.help && <p className="text-xs text-muted-foreground">{def.help}</p>}
      <ErrorText id={errId} issues={issues} />
    </div>
  );
}

const without = (o: Obj, key: string): Obj => { const { [key]: _drop, ...rest } = o; void _drop; return rest; };
const setKey = (o: Obj, key: string, v: unknown): Obj => (v === undefined ? without(o, key) : { ...o, [key]: v });
const asObj = (v: unknown): Obj => (v && typeof v === "object" && !Array.isArray(v) ? (v as Obj) : {});
const asArr = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);
const str = (v: unknown) => (typeof v === "string" ? v : "");

function RowButtons({ i, count, label, onMove, onRemove }: { i: number; count: number; label: string; onMove: (d: -1 | 1) => void; onRemove: () => void }) {
  return (
    <span className="flex shrink-0 gap-0.5">
      <Button type="button" variant="ghost" size="icon-sm" disabled={i === 0} aria-label={`Move ${label} up`} onClick={() => onMove(-1)}><ArrowUp aria-hidden /></Button>
      <Button type="button" variant="ghost" size="icon-sm" disabled={i === count - 1} aria-label={`Move ${label} down`} onClick={() => onMove(1)}><ArrowDown aria-hidden /></Button>
      <Button type="button" variant="ghost" size="icon-sm" aria-label={`Remove ${label}`} onClick={onRemove}><Trash2 aria-hidden /></Button>
    </span>
  );
}
const swap = <T,>(arr: T[], i: number, d: -1 | 1): T[] => { const a = [...arr]; [a[i], a[i + d]] = [a[i + d], a[i]]; return a; };

export interface FieldProps {
  def: PropDef; value: unknown; onChange: (v: unknown) => void; ctx: FieldCtx;
  /** Path of this field relative to the node (for example `props.items[1].label`); matches server error paths. */
  path: string;
  issues: ParsedIssue[];
  /** Other values of the same object (the table editor needs the columns). */
  siblings?: Obj;
  refFilter?: (node: SpecNode, parent: SpecNode | null) => boolean;
}

/** One control for one prop, chosen from its kind. An empty value removes the key (undefined). */
export function PropField(p: FieldProps) {
  const { def, value, onChange, ctx, path, issues } = p;
  const id = useId();
  const errId = `${id}-err`;
  const own = issues.filter((i) => i.rest === path);
  const invalid = own.length > 0;
  const common = { id, "aria-invalid": invalid || undefined, "aria-describedby": invalid ? errId : undefined } as const;

  switch (def.kind) {
    case "text": {
      const s = str(value);
      const over = def.maxLength != null && s.length > def.maxLength;
      const counter = def.maxLength != null && (
        <span className={cn("text-xs tabular-nums", over ? "font-medium text-destructive" : "text-muted-foreground")}>
          {s.length} / {def.maxLength}{over ? " (too long)" : ""}
        </span>
      );
      return (
        <Shell def={def} htmlFor={id} counter={counter} issues={own} errId={errId}>
          {def.multiline
            ? <Textarea {...common} rows={4} value={s} onChange={(e) => onChange(e.target.value || undefined)} />
            : <Input {...common} value={s} autoComplete="off" onChange={(e) => onChange(e.target.value || undefined)} />}
        </Shell>
      );
    }
    case "enum": case "color-role": case "space": {
      const opts = def.options ?? [];
      const unset = def.default != null ? `Default (${String(def.default)})` : def.required ? "Choose…" : "Not set";
      const cur = str(value);
      return (
        <Shell def={def} htmlFor={id} issues={own} errId={errId}>
          <NativeSelect id={id} value={cur} invalid={invalid} describedBy={invalid ? errId : undefined} onChange={(v) => onChange(v || undefined)}>
            <option value="">{unset}</option>
            {cur && !opts.includes(cur) && <option value={cur}>{cur} (not allowed)</option>}
            {opts.map((o) => <option key={o} value={o}>{o}</option>)}
          </NativeSelect>
        </Shell>
      );
    }
    case "bool": {
      const checked = typeof value === "boolean" ? value : Boolean(def.default);
      return (
        <div className="space-y-1" data-prop={def.name}>
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor={id} className="font-normal">{def.label}</Label>
            <Switch id={id} checked={checked} describedBy={invalid ? errId : undefined}
              onChange={(v) => onChange(v === Boolean(def.default) ? undefined : v)} />
          </div>
          {def.help && <p className="text-xs text-muted-foreground">{def.help}</p>}
          <ErrorText id={errId} issues={own} />
        </div>
      );
    }
    case "number": {
      return (
        <Shell def={def} htmlFor={id} issues={own} errId={errId}
          counter={(def.min != null || def.max != null) && <span className="text-xs text-muted-foreground">{def.min ?? "…"} to {def.max ?? "…"}</span>}>
          <Input {...common} type="number" value={typeof value === "number" ? String(value) : ""} min={def.min ?? undefined} max={def.max ?? undefined}
            step={def.integer ? 1 : "any"}
            onChange={(e) => { const n = e.target.value === "" ? undefined : Number(e.target.value); onChange(n === undefined || Number.isNaN(n) ? undefined : n); }} />
        </Shell>
      );
    }
    case "screen-ref": {
      const cur = str(value);
      const known = ctx.spec.screens.some((s) => s.id === cur);
      return (
        <Shell def={def} htmlFor={id} issues={own} errId={errId}>
          <NativeSelect id={id} value={cur} invalid={invalid} describedBy={invalid ? errId : undefined} onChange={(v) => onChange(v || undefined)}>
            <option value="">{def.required ? "Choose a screen…" : "None"}</option>
            {cur && !known && <option value={cur}>Missing screen: {cur}</option>}
            {ctx.spec.screens.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.id})</option>)}
          </NativeSelect>
        </Shell>
      );
    }
    case "link": {
      const s = str(value);
      return (
        <Shell def={def} htmlFor={id} issues={own} errId={errId}>
          <Input {...common} value={s} autoComplete="off" placeholder="#screen:home or https://…" onChange={(e) => onChange(e.target.value || undefined)} />
          <NativeSelect label={`${def.label}: link to a screen`} value="" onChange={(v) => v && onChange(`#screen:${v}`)}>
            <option value="">Or link to a screen of this document…</option>
            {ctx.spec.screens.map((sc) => <option key={sc.id} value={sc.id}>{sc.name}</option>)}
          </NativeSelect>
        </Shell>
      );
    }
    case "node-ref": {
      const cur = str(value);
      const entries = allNodes(ctx.spec).filter((e) => e.node.id !== ctx.selfId
        && (!def.ref_types || def.ref_types.includes(e.node.type)) && (!p.refFilter || p.refFilter(e.node, e.parent)));
      const known = entries.some((e) => e.node.id === cur);
      return (
        <Shell def={def} htmlFor={id} issues={own} errId={errId}>
          <NativeSelect id={id} value={cur} invalid={invalid} describedBy={invalid ? errId : undefined} onChange={(v) => onChange(v || undefined)}>
            <option value="">{def.required ? "Choose a component…" : "None"}</option>
            {cur && !known && <option value={cur}>Not a valid target: {cur}</option>}
            {entries.map((e) => (
              <option key={e.node.id} value={e.node.id}>
                {ctx.idx.byType[e.node.type]?.label ?? e.node.type}: {String(e.node.props?.title ?? e.node.props?.label ?? e.node.props?.caption ?? "") || e.node.id} ({e.node.id})
              </option>
            ))}
          </NativeSelect>
          {entries.length === 0 && !cur && <p className="text-xs text-muted-foreground">There is no valid target in this document yet. Add one first.</p>}
        </Shell>
      );
    }
    case "image-ref":
      return <ImageField label={def.label} required={def.required} help={def.help} value={value} onChange={onChange} siblings={p.siblings} issues={own} />;
    case "list": return <ListField {...p} />;
    case "table-data": return <TableData {...p} />;
    case "chart-data": return <ChartData {...p} />;
    default:
      return <Shell def={def} issues={own} errId={errId}><p className="text-xs text-muted-foreground">This property type ({def.kind}) cannot be edited here. Use Import JSON.</p></Shell>;
  }
}

function ListField(p: FieldProps) {
  const { def, value, onChange, ctx, path, issues } = p;
  const id = useId();
  const items = asArr(value);
  const max = def.max_items ?? Infinity;
  const own = issues.filter((i) => i.rest === path);
  const push = (next: unknown[]) => onChange(next.length ? next : undefined);
  const blank = (): unknown => def.item_fields
    ? Object.fromEntries(def.item_fields.filter((f) => f.required).map((f) => [f.name, f.kind === "text" ? "New" : f.default ?? undefined]).filter(([, v]) => v !== undefined))
    : "New item";
  const noun = def.label.toLowerCase();
  return (
    <fieldset className="space-y-2 rounded-lg border p-2.5" data-prop={def.name}>
      <legend className="px-1 text-sm font-medium">
        {def.label}{def.required && <><span aria-hidden className="text-destructive"> *</span><span className="sr-only"> (required)</span></>}
        <span className="ml-2 text-xs font-normal text-muted-foreground">{items.length}{Number.isFinite(max) ? ` / ${max}` : ""}</span>
      </legend>
      {def.help && <p className="text-xs text-muted-foreground">{def.help}</p>}
      <ErrorText id={`${id}-err`} issues={own} />
      {items.length === 0 && <p className="text-xs text-muted-foreground">No items yet.</p>}
      <ul className="space-y-2">
        {items.map((item, i) => {
          const rowPath = `${path}[${i}]`;
          const rowIssues = issues.filter((x) => x.rest === rowPath);
          const label = `${def.label} item ${i + 1}`;
          return (
            <li key={i} className="rounded-md border bg-muted/30 p-2">
              <div className="mb-1 flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-muted-foreground">Item {i + 1}</span>
                <RowButtons i={i} count={items.length} label={label} onMove={(d) => push(swap(items, i, d))} onRemove={() => push(items.filter((_, k) => k !== i))} />
              </div>
              <ErrorText issues={rowIssues} />
              {def.item_fields ? (
                <div className="space-y-2">
                  {def.item_fields.map((f) => (
                    <PropField key={f.name} def={f} ctx={ctx} issues={issues} path={`${rowPath}.${f.name}`}
                      value={asObj(item)[f.name]} onChange={(v) => push(items.map((it, k) => (k === i ? setKey(asObj(it), f.name, v) : it)))} />
                  ))}
                </div>
              ) : (
                <Input aria-label={label} value={str(item)} autoComplete="off" onChange={(e) => push(items.map((it, k) => (k === i ? e.target.value : it)))} />
              )}
              {!def.item_fields && def.item_max_length != null && (
                <p className="mt-0.5 text-xs text-muted-foreground tabular-nums">{str(item).length} / {def.item_max_length}{str(item).length > def.item_max_length ? " (too long)" : ""}</p>
              )}
            </li>
          );
        })}
      </ul>
      <Button type="button" variant="outline" size="sm" disabled={items.length >= max} onClick={() => push([...items, blank()])}>
        <Plus aria-hidden /> Add {noun.endsWith("s") ? noun.slice(0, -1) : noun}
      </Button>
      {items.length >= max && <p className="text-xs text-muted-foreground">The most this allows is {max}.</p>}
    </fieldset>
  );
}

function TableData(p: FieldProps) {
  const { def, value, onChange, path, issues, siblings } = p;
  const cols = asArr(siblings?.columns).map((c) => str(asObj(c).label));
  const rows = asArr(value).map((r) => asArr(r).map(str));
  const own = issues.filter((i) => i.rest === path || i.rest.startsWith(`${path}[`));
  const max = def.max_items ?? Infinity;
  const set = (next: string[][]) => onChange(next.length ? next : undefined);
  const fit = (r: string[]) => cols.map((_, k) => r[k] ?? "");
  return (
    <fieldset className="space-y-2 rounded-lg border p-2.5" data-prop={def.name}>
      <legend className="px-1 text-sm font-medium">{def.label}<span className="ml-2 text-xs font-normal text-muted-foreground">{rows.length}{Number.isFinite(max) ? ` / ${max}` : ""} rows</span></legend>
      <ErrorText issues={own} />
      {cols.length === 0 ? (
        <p className="text-xs text-muted-foreground">Add at least one column above, then enter the rows here.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead><tr>
              <th scope="col" className="w-8 p-1 text-left text-xs font-medium text-muted-foreground">#</th>
              {cols.map((c, k) => <th key={k} scope="col" className="min-w-24 p-1 text-left text-xs font-medium">{c || `Column ${k + 1}`}</th>)}
              <th scope="col" className="p-1"><span className="sr-only">Row actions</span></th>
            </tr></thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i}>
                  <th scope="row" className="p-1 text-left text-xs font-normal text-muted-foreground">{i + 1}</th>
                  {fit(r).map((cell, k) => (
                    <td key={k} className="p-1">
                      <Input value={cell} aria-label={`Row ${i + 1}, ${cols[k] || `column ${k + 1}`}`} autoComplete="off"
                        onChange={(e) => set(rows.map((row, ri) => (ri === i ? fit(row).map((c2, ck) => (ck === k ? e.target.value : c2)) : row)))} />
                    </td>
                  ))}
                  <td className="p-1"><RowButtons i={i} count={rows.length} label={`row ${i + 1}`} onMove={(d) => set(swap(rows, i, d))} onRemove={() => set(rows.filter((_, k) => k !== i))} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Button type="button" variant="outline" size="sm" disabled={cols.length === 0 || rows.length >= max} onClick={() => set([...rows, cols.map(() => "")])}>
        <Plus aria-hidden /> Add row
      </Button>
    </fieldset>
  );
}

interface ChartValue { categories: string[]; series: { name: string; values: (number | null)[] }[] }
function ChartData(p: FieldProps) {
  const { def, value, onChange, path, issues } = p;
  const raw = asObj(value);
  const data: ChartValue = {
    categories: asArr(raw.categories).map(str),
    series: asArr(raw.series).map((s) => ({ name: str(asObj(s).name), values: asArr(asObj(s).values).map((v) => (typeof v === "number" ? v : null)) })),
  };
  const own = issues.filter((i) => i.rest === path || i.rest.startsWith(`${path}.`));
  const set = (d: ChartValue) => onChange(d);
  const n = data.categories.length;
  const fitVals = (v: (number | null)[]) => Array.from({ length: n }, (_, k) => v[k] ?? null);
  return (
    <fieldset className="space-y-3 rounded-lg border p-2.5" data-prop={def.name}>
      <legend className="px-1 text-sm font-medium">{def.label}{def.required && <><span aria-hidden className="text-destructive"> *</span><span className="sr-only"> (required)</span></>}</legend>
      <ErrorText issues={own} />
      <div className="space-y-1">
        <p className="text-xs font-medium">Categories ({n} / 24)</p>
        {data.categories.map((c, i) => (
          <div key={i} className="flex items-center gap-1">
            <Input aria-label={`Category ${i + 1}`} value={c} autoComplete="off"
              onChange={(e) => set({ ...data, categories: data.categories.map((x, k) => (k === i ? e.target.value : x)) })} />
            <Button type="button" variant="ghost" size="icon-sm" aria-label={`Remove category ${i + 1}`} disabled={n <= 1}
              onClick={() => set({ categories: data.categories.filter((_, k) => k !== i), series: data.series.map((s) => ({ ...s, values: fitVals(s.values).filter((_, k) => k !== i) })) })}><Trash2 aria-hidden /></Button>
          </div>
        ))}
        <Button type="button" variant="outline" size="sm" disabled={n >= 24}
          onClick={() => set({ categories: [...data.categories, `Category ${n + 1}`], series: data.series.map((s) => ({ ...s, values: [...fitVals(s.values), 0] })) })}><Plus aria-hidden /> Add category</Button>
      </div>
      <div className="space-y-2">
        <p className="text-xs font-medium">Series ({data.series.length} / 6)</p>
        {data.series.map((s, i) => (
          <div key={i} className="space-y-1 rounded-md border bg-muted/30 p-2">
            <div className="flex items-center gap-1">
              <Input aria-label={`Series ${i + 1} name`} value={s.name} autoComplete="off"
                onChange={(e) => set({ ...data, series: data.series.map((x, k) => (k === i ? { ...x, name: e.target.value } : x)) })} />
              <Button type="button" variant="ghost" size="icon-sm" aria-label={`Remove series ${i + 1}`} disabled={data.series.length <= 1}
                onClick={() => set({ ...data, series: data.series.filter((_, k) => k !== i) })}><Trash2 aria-hidden /></Button>
            </div>
            <div className="grid grid-cols-[repeat(auto-fill,minmax(5.5rem,1fr))] gap-1">
              {fitVals(s.values).map((v, k) => (
                <div key={k} className="space-y-0.5">
                  <span className="block truncate text-xs text-muted-foreground">{data.categories[k] || `Category ${k + 1}`}</span>
                  <Input type="number" step="any" aria-label={`Series ${i + 1}, ${data.categories[k] || `category ${k + 1}`}`} value={v == null ? "" : String(v)}
                    onChange={(e) => set({ ...data, series: data.series.map((x, sk) => (sk === i ? { ...x, values: fitVals(x.values).map((old, vk) => (vk === k ? (e.target.value === "" ? null : Number(e.target.value)) : old)) } : x)) })} />
                </div>
              ))}
            </div>
          </div>
        ))}
        <Button type="button" variant="outline" size="sm" disabled={data.series.length >= 6}
          onClick={() => set({ ...data, series: [...data.series, { name: `Series ${data.series.length + 1}`, values: Array.from({ length: n }, () => 0) }] })}><Plus aria-hidden /> Add series</Button>
      </div>
    </fieldset>
  );
}
