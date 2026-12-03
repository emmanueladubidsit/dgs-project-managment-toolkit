# ADR 0016 — Image to prompt

- **Status:** Accepted · 3 December 2026 · owner chose the options below in conversation
- **Implementation:** Implemented — awaiting owner acceptance of the running feature
- **Builds on:** ADR 0006/0007 (AI optional, no faked AI), ADR 0005/0008 (privacy), ADR 0013 (outbound-traffic stance), ADR 0015 §7 (AI consent wording)

## Context

The owner often sees something as an image (a screenshot, a photo of a page, a diagram) and wants its text
as part of a prompt for an AI tool. The workflow wanted: drop or paste an image → extract the text → add
the owner's own thoughts → get a ready-to-use prompt → copy it into the LLM of their choice.

## Decision

1. **Two extraction engines, chosen per image (owner-approved):**
   - **Local OCR** (default): `rapidocr` with ONNX Runtime, running in this process. The models ship inside
     the package wheel, so nothing is downloaded at run time and no network is used. The image never leaves
     the machine.
   - **AI vision** (opt-in per image): sends the image to the configured AI service through the existing
     provider layer, which is extended to accept an image part. It reads layouts and diagrams better and can
     also *describe* the image. The page names the service the image would go to; a remote service always
     needs an explicit confirmation tick, a loopback runtime (such as Ollama) needs only the engine choice.
     Copy-and-paste mode cannot carry an image, so AI vision is unavailable there and the page says so.
2. **Prompt builder, both ways (owner-approved):** a rule-based template builder always works (no AI): it
   assembles *context · extracted text · the owner's thoughts · the wanted output* from a small set of
   templates (Summarise, Explain, Rewrite, Extract structured data, Review code or config, Translate,
   Custom). An optional **Refine with AI** button asks the configured provider to sharpen the prompt; the
   result is labelled *AI draft — awaiting review* and replaces nothing until the owner accepts it.
3. **Never stored.** The image and the text are processed in memory and returned to the browser. No table,
   no file on disk, no history in version 1 (the owner copies the prompt). Nothing is logged except the
   existing AI audit row (feature, provider, duration; never the prompt text, ADR 0007).
4. **Inputs are untrusted files.** Accepted types are decided by file signature, not name or declared type:
   PNG, JPEG, WebP, GIF (first frame) and BMP. At most 10 MB upload, at most 40 megapixels (decompression
   bombs refused), EXIF and other metadata dropped, long side reduced to 4,000 px before OCR. Anything
   else is refused with a plain message. Image bytes are never executed or rendered by the server.
5. **Secret hygiene.** Extracted text is scanned with the existing secret-pattern rules; a hit shows a
   warning *before* the owner copies the prompt (location by line, type only; the value is not repeated in
   the warning). The text is never altered automatically.
6. **Prompt safety.** In built prompts the extracted text sits inside a clearly delimited block labelled as
   copied from an image, so a downstream model treats it as material rather than instructions.
7. **"Include the image":** a chat prompt is text, so the image itself cannot be embedded. With AI vision
   selected the owner may tick *Add a description of the image*, which adds a short description as text; the
   prompt always ends with a reminder line option *(attach the original image)* that the owner can keep or
   remove.

## API contract (all under `/api/image-prompt`)

| Method and path | Purpose |
| --- | --- |
| `GET /status` | `{ local_ocr: bool, ai_vision: { available: bool, reason: str\|null, service_label: str\|null, locality: "loopback"\|"remote"\|"none" } }` |
| `GET /templates` | `[{ id, name, description }]` |
| `POST /extract` (multipart: `file`, `engine` = `local`\|`ai_vision`, `confirm_remote` bool, `describe` bool) | `{ engine, text, lines: [{text, confidence}], description: str\|null, width, height, warnings: [str], secret_hits: [{line, type}] }` |
| `POST /build` (JSON `{ template_id, extracted_text, thoughts, description?, attach_reminder }`) | `{ prompt, secret_hits: [{line, type}] }` |
| `POST /refine` (JSON `{ prompt, manual_response? }`) | `{ prompt, label: "AI draft — awaiting review" }`; in copy-and-paste mode returns the standard manual-required response used by the other AI features |

Errors use the project's existing error shape. The request guard (ADR 0015 app-wide) must keep protecting
these routes, including the multipart upload.

## Security and privacy implications

- A new native dependency tree (`rapidocr`, `opencv-python-headless`, `shapely`, `pyclipper`, `omegaconf`,
  `requests`, `urllib3` and small helpers) widens the supply chain. All are permissively licensed
  (Apache-2.0, MIT, BSD) and are pinned in the lock file. The OCR engine must never be allowed to download
  models: the code uses only the bundled model files and fails with a clear message if they are missing.
- Image parsing is memory-safe Python plus native decoders. Size, pixel and type limits plus parsing inside a
  worker thread with a time limit contain hostile files.
- AI vision sends the whole image to the chosen service. The page states the destination first; it is never
  the default.
- Images can contain other people's personal data or secrets; the secret scan helps but is not complete, and
  the page says the owner must review before pasting into any external tool.

## Consequences

- OCR quality varies with image quality; handwriting and dense tables are weak. Confidence per line is
  shown and low-confidence lines are marked.
- The first OCR request is slower (model load); later requests reuse the loaded engine.
- No history means a refresh loses the work; the owner is told before leaving a page with unsaved text.

## Revisit when

History of extractions, batch or PDF OCR, other languages beyond the bundled models, or a prompt library
shared with the AI assistant are wanted.
