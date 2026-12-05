"use client";
// The `image-ref` property: pick or drop a picture, see it, replace or remove it. The picture is uploaded at
// once (nothing is attached to a prototype until it is kept), and "Remove" only detaches it from the page; the
// stored file is deleted only when the owner asks, and never while the saved prototype still uses it.
import { useQuery } from "@tanstack/react-query";
import { Eraser, ImagePlus, Loader2, Trash2 } from "lucide-react";
import { useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
import {
  deleteImage, fetchImage, formatBytes, IMAGE_ACCEPT, imageFileProblem, imageUrl, purgeImages, purgeSummary, uploadImage, uploadMessage,
  type DesignImage,
} from "@/lib/design-images";
import { cn } from "@/lib/utils";
import { ErrorText } from "./prototype-fields";

type Obj = Record<string, unknown>;

export function ImageField({ label, required, help, value, onChange, siblings, issues }: {
  label: string; required: boolean; help?: string; value: unknown; onChange: (v: unknown) => void;
  siblings?: Obj; issues: { message: string }[];
}) {
  const uid = useId();
  const fileRef = useRef<HTMLInputElement>(null);
  const id = typeof value === "string" && value ? value : null;
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [problem, setProblem] = useState("");
  const [note, setNote] = useState("");
  const [leftover, setLeftover] = useState<string | null>(null); // a picture just detached; it can be deleted
  const [broken, setBroken] = useState<string | null>(null);
  const [uploaded, setUploaded] = useState<DesignImage | null>(null);

  const meta = useQuery({ queryKey: ["design-image", id], queryFn: () => fetchImage(id!), enabled: id !== null && uploaded?.id !== id, retry: false });
  const info = uploaded && uploaded.id === id ? uploaded : meta.data;
  const decorative = siblings?.decorative === true;
  const alt = typeof siblings?.alt === "string" ? siblings.alt : "";

  const take = async (file: File | undefined) => {
    if (!file) return;
    setProblem(""); setNote("");
    const early = imageFileProblem(file);
    if (early) { setProblem(early); return; }
    setBusy(true);
    try {
      const img = await uploadImage(file);
      setUploaded(img); setBroken(null);
      if (id && id !== img.id) setLeftover(id); else setLeftover(null);
      onChange(img.id);
      setNote(`Picture added (${img.width} × ${img.height}, ${formatBytes(img.bytes)}). It is stored with the prototype when you keep it.`);
    } catch (e) { setProblem(uploadMessage(e)); }
    finally { setBusy(false); if (fileRef.current) fileRef.current.value = ""; }
  };
  const remove = () => { setProblem(""); setNote("The picture was removed from this component. The file itself is still stored."); setLeftover(id); onChange(undefined); };
  const destroy = async () => {
    if (!leftover) return;
    try { await deleteImage(leftover); setNote("The picture file was deleted."); setLeftover(null); }
    catch (e) {
      setNote("");
      setProblem(e instanceof ApiError && e.code === "image_in_use"
        ? "This picture is still used by the saved version of the prototype, so it was not deleted. Save your changes first, then delete it. Unused pictures are also tidied up automatically after 24 hours."
        : uploadMessage(e));
    }
  };

  const needsAlt = id !== null && !decorative && !alt.trim();
  return (
    <div className="space-y-2" data-prop="image_id">
      <p className="text-sm font-medium">{label}{required && <span aria-hidden className="text-destructive"> *</span>}</p>
      {id && (
        <div className="flex gap-3 rounded-lg border bg-muted/30 p-2">
          {broken === id ? (
            <div className="grid size-24 shrink-0 place-items-center rounded border border-dashed text-center text-xs text-muted-foreground">The picture could not be shown</div>
          ) : (
            // eslint-disable-next-line @next/next/no-img-element -- a stored picture served by our own API; sizes are not known up front
            <img src={imageUrl(id)} alt={decorative ? "" : alt || "Selected picture"} className="max-h-24 max-w-32 shrink-0 rounded border bg-white object-contain" onError={() => setBroken(id)} />
          )}
          <div className="min-w-0 space-y-1 text-xs">
            {info ? (
              <p><span className="font-medium">{info.name}</span><br />{info.width} × {info.height} pixels, {formatBytes(info.bytes)}</p>
            ) : meta.isError ? <p className="text-destructive">Details for this picture could not be loaded. It may have been deleted.</p> : <p className="text-muted-foreground">Loading details…</p>}
            <div className="flex flex-wrap gap-1.5">
              <Button type="button" variant="outline" size="xs" disabled={busy} onClick={() => fileRef.current?.click()}>Replace</Button>
              <Button type="button" variant="outline" size="xs" disabled={busy} onClick={remove}>Remove</Button>
            </div>
          </div>
        </div>
      )}
      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); void take(e.dataTransfer.files?.[0]); }}
        className={cn("space-y-1.5 rounded-lg border border-dashed p-3 text-center", dragging && "border-primary bg-primary/5")}>
        {!id && (
          <Button type="button" variant="outline" size="sm" disabled={busy} onClick={() => fileRef.current?.click()}>
            {busy ? <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden /> : <ImagePlus aria-hidden />} Choose a picture
          </Button>
        )}
        {id && busy && <p className="inline-flex items-center gap-1 text-xs"><Loader2 className="size-3 animate-spin motion-reduce:animate-none" aria-hidden /> Uploading…</p>}
        <p className="text-xs text-muted-foreground">{id ? "To replace it, drop another picture here or choose Replace." : "or drop a picture here."} PNG, JPEG, WebP, GIF or BMP, up to 10 MB.</p>
        <input ref={fileRef} id={`${uid}-file`} type="file" accept={IMAGE_ACCEPT} className="sr-only" aria-label={`${label}: file`} tabIndex={-1}
          onChange={(e) => void take(e.target.files?.[0])} />
      </div>
      {help && <p className="text-xs text-muted-foreground">{help}</p>}
      {needsAlt && <p className="rounded-md border border-amber-600/40 bg-amber-500/10 p-2 text-xs" role="note">Describe what the picture shows in “Alt text” below, for people who cannot see it. If it is only decoration, switch on “Decorative” instead.</p>}
      {leftover && (
        <p className="text-xs">
          The picture file is no longer used here.{" "}
          <Button type="button" variant="link" size="xs" onClick={destroy}><Trash2 aria-hidden /> Delete the picture file</Button>
        </p>
      )}
      <p role="status" aria-live="polite" className="text-xs text-muted-foreground">{note}</p>
      {problem && <p role="alert" className="text-xs text-destructive">{problem}</p>}
      <ErrorText issues={issues} />
    </div>
  );
}

/** Pictures uploaded into a prototype that was never kept stay on the server for 24 hours; this clears them now. */
export function TidyPictures() {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);
  const tidy = async () => {
    setBusy(true); setMessage(""); setFailed(false);
    try { setMessage(purgeSummary(await purgeImages())); }
    catch (e) { setFailed(true); setMessage(uploadMessage(e)); }
    finally { setBusy(false); }
  };
  return (
    <div className="space-y-1 border-t pt-3">
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" variant="outline" size="sm" disabled={busy} onClick={tidy}>
          {busy ? <Loader2 className="animate-spin motion-reduce:animate-none" aria-hidden /> : <Eraser aria-hidden />} Tidy unused pictures
        </Button>
        <span className="text-xs text-muted-foreground">Pictures that no saved prototype uses are removed once they are over 24 hours old (this also happens when the server starts). Pictures in use are never removed.</span>
      </div>
      <p role={failed ? "alert" : "status"} aria-live="polite" className={cn("text-xs", failed ? "text-destructive" : "text-muted-foreground")}>{message}</p>
    </div>
  );
}
