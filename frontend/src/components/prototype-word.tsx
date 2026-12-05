"use client";
// Word download for the Prototype builder (ADR 0017, slice 2c): options, the download itself, and a plain list of
// what Word shows in a fixed form. The file is made by the server; this app has not opened it in Microsoft Word.
import { FileText, Loader2 } from "lucide-react";
import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { errorMessage } from "@/lib/api";
import {
  fetchWord, fetchWordReport, saveBlob, wordFilename, type ChartMode, type WordOptions, type WordReport, type WordSource,
} from "@/lib/design-word";
import { formatBytes } from "@/lib/design-images";

export function WordDownload({ source, name, detached }: { source: WordSource; name: string; detached: boolean }) {
  const uid = useId();
  const [charts, setCharts] = useState<ChartMode>("native");
  const [notes, setNotes] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [result, setResult] = useState<{ substitutions: number; warnings: number } | null>(null);
  const [report, setReport] = useState<{ open: boolean; loading: boolean; data: WordReport | null; error: string }>({ open: false, loading: false, data: null, error: "" });
  const options: WordOptions = { charts, notes };

  const download = async () => {
    setBusy(true); setProblem(""); setResult(null);
    try {
      const file = await fetchWord(source, options);
      saveBlob(wordFilename(name), file.blob);
      setResult({ substitutions: file.substitutions, warnings: file.warnings });
    } catch (e) { setProblem(errorMessage(e)); }
    finally { setBusy(false); }
  };
  const openReport = async () => {
    setReport({ open: true, loading: true, data: null, error: "" });
    try { setReport({ open: true, loading: false, data: await fetchWordReport(source, options), error: "" }); }
    catch (e) { setReport({ open: true, loading: false, data: null, error: errorMessage(e) }); }
  };

  return (
    <fieldset className="space-y-2 rounded-lg border p-2.5">
      <legend className="px-1 text-sm font-medium">Word download</legend>
      <div role="radiogroup" aria-label="Charts in the Word file" className="space-y-1 text-sm">
        <label className="flex items-start gap-2"><input type="radio" name={`${uid}-charts`} checked={charts === "native"} onChange={() => setCharts("native")} className="mt-1" />
          <span>Editable charts <span className="text-xs text-muted-foreground">(default: opens as real Word charts you can edit)</span></span></label>
        <label className="flex items-start gap-2"><input type="radio" name={`${uid}-charts`} checked={charts === "pictures"} onChange={() => setCharts("pictures")} className="mt-1" />
          <span>Pictures <span className="text-xs text-muted-foreground">(charts drawn as images, with the data in a table beneath)</span></span></label>
      </div>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={notes} onChange={(e) => setNotes(e.target.checked)} /> Include export notes at the end of the file</label>
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" variant="outline" size="sm" disabled={busy} onClick={download}>
          {busy ? <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden /> : <FileText aria-hidden />} Download Word
        </Button>
        <Button type="button" variant="ghost" size="sm" onClick={openReport}>See what changes in Word</Button>
      </div>
      <p role="status" aria-live="polite" className="text-xs">
        {result && (result.substitutions > 0
          ? `${result.substitutions} thing${result.substitutions === 1 ? "" : "s"} in this prototype appear in a fixed form in Word.`
          : "Nothing in this prototype needed a fixed form in Word.")}
        {result && result.warnings > 0 ? ` ${result.warnings} warning${result.warnings === 1 ? "" : "s"}: choose “See what changes in Word” for details.` : ""}
        {result && " The download has started."}
      </p>
      {problem && <p role="alert" className="text-xs text-destructive">{problem}</p>}
      <p className="text-xs text-muted-foreground">
        The page size, orientation and margins come from the Document settings. {charts === "native" ? "Charts open as editable Word charts." : "Charts are exported as pictures."}
        {" "}Pictures and buttons that need the browser (hover, tabs, sorting, forms) appear in a fixed form. Opening the file in Microsoft Word has not been checked by this app, so look it over before sharing it.
        {detached && " This prototype is detached; a saved copy uses its frozen theme, but unsaved edits use the built-in defaults."}
      </p>
      <Dialog open={report.open} onOpenChange={(o) => setReport((r) => ({ ...r, open: o }))}>
        <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>What changes in Word</DialogTitle>
            <DialogDescription>Word cannot do everything a browser prototype does. This lists what is shown in a fixed form instead. Nothing is saved or downloaded by opening this list.</DialogDescription>
          </DialogHeader>
          {report.loading && <p className="inline-flex items-center gap-1 text-sm"><Loader2 className="size-4 animate-spin motion-reduce:animate-none" aria-hidden /> Checking…</p>}
          {report.error && <p role="alert" className="text-sm text-destructive">{report.error}</p>}
          {report.data && <ReportBody r={report.data} />}
        </DialogContent>
      </Dialog>
    </fieldset>
  );
}

function ReportBody({ r }: { r: WordReport }) {
  const { substitutions, warnings } = r.report;
  return (
    <div className="space-y-3 text-sm">
      <p className="text-xs text-muted-foreground">{r.filename}, about {formatBytes(r.size_bytes)}. Charts: {r.charts === "native" ? "editable Word charts" : "pictures"}.</p>
      <section aria-label="Things shown in a fixed form">
        <h3 className="font-medium">Shown in a fixed form ({substitutions.length})</h3>
        {substitutions.length === 0 ? <p className="text-muted-foreground">Nothing needed a fixed form.</p> : (
          <ul className="mt-1 space-y-1">
            {substitutions.map((s, i) => <li key={i} className="rounded border p-1.5"><span className="font-medium">{s.type}</span> <code className="text-xs">{s.node_id}</code><br />{s.message}</li>)}
          </ul>
        )}
      </section>
      <section aria-label="Warnings">
        <h3 className="font-medium">Warnings ({warnings.length})</h3>
        {warnings.length === 0 ? <p className="text-muted-foreground">No warnings.</p> : <ul className="mt-1 list-disc space-y-0.5 pl-5">{warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>}
      </section>
    </div>
  );
}
