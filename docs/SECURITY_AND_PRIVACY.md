# Security and privacy

The workspace is single-user and local-first. It has **no authentication**: anyone who can reach
ports 3010/8010 can read and change data. Every service is therefore bound to **localhost
only**: the web server (`--hostname 127.0.0.1`), the API (uvicorn's default `127.0.0.1`) and
PostgreSQL (`127.0.0.1:5433` in `docker-compose.yml`). Verified: the app is not reachable from
the local network. Do not change these bindings until authentication exists.

## Safeguards in place

| Area | Measure |
| --- | --- |
| Input validation | Pydantic schemas for every request (lengths, ranges, date order); database CHECK constraints as a second line. |
| SQL injection | SQLAlchemy parameterised queries only; no string-built SQL with user input. |
| Cross-site scripting | React escapes all rendered text; no `dangerouslySetInnerHTML`; reports are edited as plain text. |
| Error handling | One error shape; unexpected exceptions are logged server-side and returned as a generic message. |
| Secrets | None in source. Configuration via `.env` files, which are git-ignored; `.env.example` files contain local-only defaults. |
| Destructive actions | Confirmation dialogs; task deletion needs `confirm=true`; project deletion needs the exact name; archive offered instead. |
| Data integrity | Foreign keys with explicit delete behaviour; cycles prevented in hierarchies and dependencies. |
| Diagnostics | The admin endpoint reports versions, sizes and counts only — never credentials or connection strings (tested). |
| Repository hygiene | `.gitignore` excludes `.env*`, database dumps, `backups/`, `recordings/`, build output and `graphify-out/`. |
| CORS | Restricted to the configured frontend origin. |
| File access | Read-only, confined to folders you register (resolved paths, no traversal or symlink escapes); system folders and the whole home folder cannot be registered; secret-looking files are never listed or read; deleting records never touches files ([ADR 0005](DECISIONS/0005-read-only-document-indexing.md)). |
| Links | Only `http(s)://` document links are accepted (no `javascript:`/`file:`); opened with `rel="noopener noreferrer"`. |
| Voice | Local transcription keeps audio on this machine; recordings are deleted immediately after transcription by default and can be deleted at any time; uploads are type- and size-limited; failed uploads are not kept. |
| AI data flow | Off by default. With a local model (Ollama/LM Studio) data never leaves the machine; with a remote service, each request's workspace context is sent to it (the settings page warns). Copy-and-paste mode shows exactly what would be shared. |
| AI secrets | `AI_API_KEY` is read only from `backend/.env` — never stored in the database, logged, or sent to the browser. |
| AI logging | `ai_interactions` stores metadata only (feature, model, sizes, duration, error) — never prompts or answers. |
| Exports | Generated on demand from stored data and streamed to the browser; nothing is written to disk on the server. |
| Connected codebases | Read-only: fixed-argument git commands (`rev-parse`, `status`, `log`) with a timeout and no shell; nothing in the folder is changed (tested). Stores commit messages and changed file names only — never source code or author names. |
| Claude Code progress (default) | Read locally and read-only from progress files in the connected folder (ADR 0009); no Claude Code configuration is changed and nothing is sent anywhere. Secret files skipped, symlinks not followed, size and depth limited. |
| Project trackers and projects folder | Trackers are read the same way (ADR 0010). The workspace writes to disk only in **Start a new project** and in previewed browser-extension writes; for new projects it: it creates a new folder inside the projects folder with a tracker and CLAUDE.md, using exclusive create (never overwrites) and refusing non-empty folders. Discovery lists folders only (two levels, no symlinks). |
| GitHub repository analyzer (ADR 0013) | The **first outbound traffic**, made only when you submit a link: `git` over HTTPS to `github.com` (nothing else is contacted; no token is accepted or stored; public repositories only). Link validated against a strict `https://github.com/<owner>/<repo>` pattern. Shallow clone with fixed arguments and no shell, hooks disabled, `core.symlinks=false`, protocols limited to https, no submodules or LFS, no credential prompts, a minimal environment, time and size limits; into a temporary folder that is always deleted. Nothing from the repository is executed, installed or built. The walk never follows symlinks, skips dependency/build folders and secret-looking files (ADR 0005 filter), reads only manifests and a few documents up to 512 KB, and stores facts only — never source code or author names; README excerpts are privacy-cleaned. Repository text is untrusted: in AI prompts it sits in delimited untrusted-data blocks and can only change the wording of a draft you review. Excerpts leave the machine only if you chose a remote AI service. Switch off with `REPO_ANALYZER_ENABLED=false`. |
| Repository code map (ADR 0014) | Parsing uses `tree-sitter` with vetted grammar wheels (below). Source is **parsed as bytes, never executed, imported or built**. Bounds: 3,000 files, 512 KB per file, a per-file parse time budget (2 s) and an overall time budget; 5,000 symbols and 15,000 edges kept most-connected first, with truncation recorded. Files are found by the same symlink-safe, secret-filtering walk as the facts report, so secret-looking files and symlinks are never read. Stored: names, kinds, line ranges, parameter lists (≤ 200 characters), decorators, base-class names and the **first line only** of a docstring or leading comment (≤ 200 characters), all passed through the privacy filter (secret redaction and name masking). Never stored: bodies, whole files, further comments, author names. Quiz answers stay on the server until a question is answered; XP and level are computed on the server, so a client cannot forge them. AI explanations receive only names, signatures, first docstring lines and neighbour names (no code) inside untrusted-data blocks and are labelled drafts. A parser or graph failure is recorded as "unavailable" and never fails the analysis. |
| Local repository source and review (ADR 0015) | A local folder is analysed **in place**: no copy, no clone, no credentials, no temporary folder, nothing written inside it. The path goes through the same validation as registered document folders (ADR 0005, `services/files.validate_root`): resolved real path (symlinks followed only to decide where it really is), `/`, the home folder itself and system areas refused, must be an existing readable directory. Inside the folder the walk never follows symlinks and never opens secret-looking files. The only subprocesses are two fixed read-only git commands (`rev-parse HEAD`, `status --porcelain`; no shell, hooks and file-system monitors off, `--no-optional-locks`, minimal environment, 20 s limit; the status check is skipped when the repository's own git config defines filters, diff drivers or includes, because those could run a program); no author names or commit messages are read. The review **never executes** anything — no tests, linters, builds, installs or repository scripts — and uses no network. **Secret hits are recorded as path, line and type only; the value is never stored, printed or exported, not even masked**; secret-looking files (`.env`, keys, credentials) are listed by name and never opened. Risky-construct and secret matching reads each source/config file once (≤ 512 KB, ≤ 3,000 files, 90 s) and keeps only line numbers and rule ids. Dependency checks are offline; "vulnerability lookup not performed" is stated in every report. **AI is opt-in per run** (`allow_ai`, default false): with it off, no AI call of any kind is made (narrative sections and code-map explanations are marked "AI not allowed for this run"); with it on, prompts carry names, signatures, docstring first-lines, counts and finding titles/paths — never code bodies, README or manifest text — and a remote endpoint's host is named in the create response (a loopback endpoint such as Ollama, or copy-and-paste, needs no extra confirmation). Endpoint locality is decided from the parsed host, so `localhost.evil.com`, `127.0.0.1.evil.com` and `user@host` tricks count as remote. Only the folder's display name appears in lists, documents and filenames; the full path appears only in the single-record detail view. Review documents are marked *Confidential — describes a private repository*, contain no source code or secret values, label AI-drafted text, pass the privacy filter and are generated on demand and not stored. |
| Repository analyzer hardening (security review remediation) | **Request guard** (now app-wide, see "Request guard (whole API)" below; it began on the analyzer routes). **Private-key pattern** is bounded (8 KB span, cannot cross another `BEGIN` line), line numbers come from an offset table, matches are capped (`SCAN_MAX_SECRET_HITS`) and each file has a secret-pattern time budget, so a file of thousands of `BEGIN` lines no longer freezes the API. **Redaction** now also covers Stripe live keys, JWTs, GitLab/npm/GitHub fine-grained tokens, AWS `ASIA` ids, credentials in URLs, Azure storage keys/signatures and short `password = x` style assignments; **default argument values are removed from stored signatures**; the AI consent notice says redaction is **best-effort**. **Prompts**: repository-derived labels are stripped of control characters, `===` and length-capped in every prompt builder, so a hostile path cannot close an untrusted-data block. **`git status`** is skipped (flag left `null`) when `.git/config` cannot be read, is a link, exceeds 64 KB or defines filters/diff drivers/includes/fsmonitor, or when `.gitattributes` / `.git/info/attributes` mention `filter=`. **Path rules**: folder comparisons are by device and inode, so case variants (`/users`, `/VOLUMES`) cannot dodge them on a case-insensitive disk (this also fixes document folders); the analyzer additionally refuses sensitive home folders (`.ssh`, `.aws`, `.gnupg`, `.kube`, `.config`, `.docker`, `.azure`, `.gcloud`, `.password-store`, `.npm`, `.m2`, `.gradle`, `.cargo`, `.terraform.d`, `.oci`, `Library`), other users' home areas, and `/Volumes`, `/home`, `/root` themselves, with **one generic message** for missing, unreadable and refused paths (no path echo, no oracle); document folders keep the ADR 0005 rules. **Clone**: runs in its own process group and the whole group is killed on timeout or size breach; slow connections abort (`http.lowSpeedLimit/Time`). **Orphan sweep** at start-up removes `repo-*` work folders older than the stale threshold (never following links). **Stale runs** are judged from the last status change (`heartbeat_at`, `REPO_ANALYZER_STALE_MINUTES`, default 20); the worker thread never raises, even if its row was deleted. **Bounds**: manifest strings 200 characters, script and entry-point lists 20, stored facts 400 KB, visited ids 600 characters. **Reads** of repository files open with `O_NOFOLLOW` and check `S_ISREG` on the open descriptor (a link swapped in after the walk is not read). **Documents**: control characters are removed so Word/PowerPoint never fail on hostile text; `<`, `>`, `[`, `]`, backticks, leading Markdown markers and URL schemes in repository-derived strings are defused. **AI errors** stored in sections have URL credentials and secret-like values removed and are truncated. |
| Browser extension (ADR 0011) | Runs only on the four AI tools' sites and talks only to localhost with the workspace token. Stores only what you keep (privacy-cleaned). File writes are off by default, previewed, confined to the connected folder, never touch secrets, `.git` or dependency folders, refuse files changed since the preview, and are atomic and logged. Check organisational policy before installing. |
| Claude Code tools (optional) | Off unless the user registers them and their organisation allows it. Task data to Claude (`/api/claude/context`) is disabled by default and privacy-cleaned when enabled. Hook and MCP endpoints require a private workspace token; summaries are secret-redacted and name-masked before storage; subagent events ignored; Claude's session transcripts are never read. Every task change from Claude or git is a suggestion awaiting approval. |
| Named individuals | Administration → Privacy lists names to replace with roles in Claude reports, commit messages, AI prompts and exports. Seeded project data uses roles, not names. |
| AI honesty | Unverified knowledge is labelled; AI-only writing outputs are refused rather than faked; voice/text suggestions change nothing until approved. |

## Data and retention

- All data stays in the local PostgreSQL volume `dgs_pgdata`. Nothing is sent to any external service.
- Backups (`make backup`) are written to `backups/`, which must never be committed.
- No telemetry is collected by the app. (Next.js telemetry can be disabled with
  `NEXT_TELEMETRY_DISABLED=1`.)

## Principles for later phases

- AI output is **untrusted until reviewed**: it will only ever create suggestions or drafts, shown
  with their sources, and never be presented as verified fact.
- Claude Code capture is local by default (progress files); direct tools are opt-in, transcripts
  are never read, and secrets, tokens and names are filtered.

## Supply chain: code-map parser dependencies (ADR 0014)

Vetted on PyPI on 3 December 2026 (licence, source repository, release date, `cp313` wheels for
macOS arm64 and Linux x86-64/aarch64). Versions are pinned exactly in `backend/pyproject.toml` and
`backend/uv.lock` (which records file hashes). Each pinned release is at least 14 days old. PyPI's
public metadata does not list maintainer names, so the source organisation is the evidence; none of
these packages has runtime dependencies. If a grammar fails to load, that language degrades to
file-level analysis; no unreviewed package is substituted.

| Package | Pinned | Licence | Released | Source repository |
|---|---|---|---|---|
| `tree-sitter` | 0.26.1 | MIT | 9 Nov 2026 (24 days; 0.27.0 from 23 Nov 2026 was too new) | github.com/tree-sitter/py-tree-sitter |
| `tree-sitter-python` | 0.25.0 | MIT | 11 Sep 2025 | github.com/tree-sitter/tree-sitter-python |
| `tree-sitter-javascript` | 0.25.0 | MIT | 1 Sep 2025 | github.com/tree-sitter/tree-sitter-javascript |
| `tree-sitter-typescript` | 0.23.2 | MIT | 11 Nov 2024 | github.com/tree-sitter/tree-sitter-typescript |
| `tree-sitter-go` | 0.25.0 | MIT | 29 Aug 2025 | github.com/tree-sitter/tree-sitter-go |
| `tree-sitter-java` | 0.23.5 | MIT | 21 Dec 2024 | github.com/tree-sitter/tree-sitter-java |

## Supply chain: code-map explorer frontend dependency (ADR 0014)

Vetted on npm on 3 December 2026 (licence, release date, dependency tree, React 19 peer range). The
version is pinned exactly in `frontend/package.json` (no `^` or `~`) and recorded in
`frontend/package-lock.json` (which stores integrity hashes). The pinned release is at least 14 days
old: 12.12.1 is 31 days old, while the newest 13.0.3 (23 Nov 2026) and the whole new 13.x major were
judged too fresh. It is loaded on demand only on the code map canvas, never on the report page. No
other frontend dependency was added; the layout, search, quiz and XP display are written in the
project's own tested helpers.

| Package | Pinned | Licence | Released | Runtime dependencies | Peers | Source |
|---|---|---|---|---|---|---|
| `@xyflow/react` | 12.12.1 | MIT | 2 Nov 2026 | `@xyflow/system` 0.0.84 (MIT; pulls `d3-drag`, `d3-zoom`, `d3-selection`, `d3-interpolate` and their `@types`), `zustand` ^4.4 (resolved 4.5.7), `classcat` ^5.0.3 | `react`, `react-dom` >=17 (the app uses 19.3.0), `@types/react`, `@types/react-dom` | github.com/xyflow/xyflow |

Rendering rules for the explorer: repository-derived text (names, signatures, documentation lines,
explanations, AI drafts) is rendered as plain text through React, never as HTML or Markdown, and is
never used as a link target. `npm audit --omit=dev` reports five findings (cross-spawn and minimatch,
reached through `shadcn`/`ts-morph`); none is in `@xyflow/react` or its tree, and they predate this
change.

These are native (C) extensions: containment relies on the size cap, the per-file time budget and
the single background worker. Re-check release age, advisories and licences before upgrading.

## Image to prompt: dependencies, image handling and AI vision (ADR 0016)

**New dependency tree** (resolved and pinned with hashes in `backend/uv.lock`, 3 December 2026;
licences read from the installed package metadata): `rapidocr` 3.10.0 (Apache-2.0),
`opencv-python-headless` 4.13.0.92 (Apache-2.0; pinned explicitly because the resolver would
otherwise take a two-week-old 5.1.0.95), `pillow` 13.0.0 (MIT-CMU, now a direct requirement),
`shapely` 2.2.0 (BSD-3-Clause), `pyclipper` 1.4.0 (MIT), `omegaconf` 2.4.0 (BSD), `requests` 2.34.2
(Apache-2.0), `urllib3` 2.8.0 (MIT), `colorlog` 6.12.0 (MIT), `six` 1.17.0 (MIT). `onnxruntime` and
`numpy` were already present. `python-multipart` (Apache-2.0) was already a dependency. All are
permissive; none was audited beyond licence, version and lock-file hashes.

- **No download, no network.** The OCR models ship inside the `rapidocr` wheel
  (`PP-OCRv6_det_small`, `PP-OCRv6_rec_small`, the classifier). The code checks the three files exist
  before starting the engine and refuses with a clear message if not, so rapidocr's downloader is never
  reached. A test blocks socket connections while OCR runs. `requests` is installed only because
  rapidocr imports it.
- **Images are untrusted.** Type by file signature (PNG, JPEG, WebP, GIF first frame, BMP); SVG, HTML
  and text renamed to `.png` are refused. 10 MB cap (also a declared-body cap in the request guard),
  40-megapixel cap checked from the header before decoding plus Pillow's decompression-bomb guard,
  truncated files refused, metadata dropped by re-creating a flat RGB copy, long side reduced to 4,000
  px. OCR runs in a worker thread with a 60 s limit (a stuck run is abandoned, not killed; the thread
  ends with the process). Native decoders (Pillow, OpenCV, ONNX Runtime) still parse hostile input;
  keep them updated.
- **Nothing stored.** No table, file or history. The only record is the existing AI audit row
  (feature, provider, model, sizes, duration), written only when AI vision or Refine is used; no
  prompt, image or answer.
- **AI vision egress.** The whole (metadata-free) image is sent to the configured service as a data
  URI. A remote service needs `confirm_remote`; a loopback endpoint does not; manual and disabled
  modes are unavailable. The page names the service first. It is never the default.
- **Secret scan.** Extracted text is checked with the existing secret patterns; the response carries
  line and type only. It is not complete, so the owner must review before pasting anywhere.
- **Prompt safety.** Extracted text is placed in a delimited block labelled as copied from an image;
  the delimiter inside the text is neutralised. This reduces, but cannot remove, prompt-injection
  risk in the downstream tool.

## Design systems: untrusted Markdown (ADR 0017, slice 2a)

The pasted design-system Markdown is **untrusted input** that will later feed generated CSS, HTML and Word
files. Slice 2a only parses and stores it; the controls that matter for later slices are already in place.

- **Allow-lists, not escaping.** The parser (`backend/app/services/design_system/`) never copies text from the
  Markdown into a theme value. Colours are re-built from a matched hex, `rgb()` or `hsl()` literal as `#rrggbb(aa)`
  (or a whole-value name from a 25-word set, never picked out of prose); lengths are numbers in a fixed unit
  list (`px`, `rem`, `em`, `pt`) with range checks; font names must match `[A-Za-z0-9][A-Za-z0-9 -]*` (a value
  containing `;`, braces, angle brackets, backslash, `@`, `url(` or `javascript` is refused whole); shadows are
  rebuilt from numbers and a validated colour. Display names for extra colours are reduced to letters, digits,
  spaces and hyphens. No quote, semicolon, brace, `url()`, HTML or `style` text can reach a stored value.
- **Stored verbatim, never executed.** `source_markdown` is kept as written (for re-reading and re-parsing) and
  must be rendered as text. The reader never evaluates, fetches or follows anything in it (links are reduced to
  their text, HTML tags are stripped from the lines it reads).
- **Limits.** 200 KB of UTF-8 (`413`), no NUL or unencodable text (`422`); the reader reads at most 6,000
  lines, 600 characters per line and 4,000 entries, with bounded regular expressions. Tests run 20,000-line,
  150,000-character-line, brace-bomb, binary-junk and 3,000-deep nesting inputs and a seeded fuzz loop, and check that every
  stored string passes the allow-list and that no message contains markup.
- **Report text.** Warning messages are fixed sentences; any name in them is first reduced to the safe
  character set. The interface should still render them as text.
- **No network, no AI.** Parsing is local and deterministic. Nothing in this slice leaves the machine.
- **Residual risk.** A hostile Markdown can still choose among valid values (for example a low-contrast
  palette); the report flags contrast, but a person must review a theme before using it. The later renderers
  (slices 2b and 2c) must keep treating `theme` values as untrusted and re-check them at the point of output.

## Design document images and feedback pins (ADR 0017, slice 2c)

- **Uploaded pictures are untrusted files.** `services/design_document/images.py` reuses ADR 0016's
  `image_safety.load_safe_image`: the type comes from the file signature (PNG, JPEG, WebP, GIF first frame, BMP;
  SVG, HTML and anything else is refused `415`), at most 10 MB and 40 megapixels checked from the header before
  decoding, Pillow's decompression-bomb guard, metadata (EXIF, ICC, text chunks) dropped by building a fresh image,
  transparency flattened. The picture is then downscaled to 1,600 px and **re-encoded by us** (PNG, or JPEG for
  photographs); the upload bytes are never stored or served. At most 2 MB after processing, 20 pictures and 8 MB per
  document. The display name is reduced to word characters, spaces and `. ( ) -`.
- **Serving.** `GET /api/design-images/{id}/raw` sends a fixed content type from our own re-encode,
  `X-Content-Type-Options: nosniff`, `Content-Disposition: inline`, `Cache-Control: private` and
  `Content-Security-Policy: default-src 'none'; sandbox`, so even a mistake in the re-encode could not run anything
  when the URL is opened directly. In generated HTML the picture is a `data:` URI inside an `<img>` (`img-src data:` was
  already in the CSP; the CSP is unchanged). No picture is ever fetched from a URL, and `image_id` is a lower-case UUID
  checked by pattern, never a path.
- **Orphans.** An upload is kept only while someone might still use it: images older than 24 hours that no document's
  spec refers to are deleted at API start-up and by `POST /api/design-images/purge` (owner-visible: it returns how many
  and how many bytes). A picture belongs to one document (a duplicate gets its own copy) and goes with it when the
  document is deleted.
- **Stored in the database** (migration 0013, `bytea`), so a database backup includes the pictures; they are as private
  as the documents. Nothing is sent anywhere.
- **Feedback pins** (runtime, only when the controls bar is shown) are plain text of at most 500 characters held in memory
  and in `sessionStorage` of the tab, both guarded by `try/catch`; they are written to the page only with `textContent`,
  and are **never sent anywhere** (no network call exists in the runtime; a test greps for it). Export is the owner's
  action: copy to the clipboard (with a text-box fallback) or a `feedback.json` download made from a `Blob`. Pins can
  contain whatever the reviewer types, so review the file before sharing it. While the mode is on, clicks add pins
  instead of running actions.

## Design documents: generated HTML and the runtime (ADR 0017, slice 2b)

The page spec, the design-system theme and (later) AI replies are **untrusted**; the generated HTML runs script,
so it is the highest-risk output in the workspace. The controls are layered:

- **Strict spec validation** (`services/design_document/spec.py`, registry in `registry.py`). Unknown components,
  properties, actions and fields are rejected with a precise path; nothing is repaired. Text is plain text: tag-like
  text, `javascript:`, `url(`, `&#` and control characters are refused; colours are theme role names, spacing and
  sizes are scale names or small enums; links are `#screen:<id>` or `https://` only; there is no `style`, `class`,
  `html`, `src` or event property at all; input patterns are presets, never free regular expressions (no ReDoS);
  limits: 1 MB, 2,000 components, depth 8, 40 screens, 6 actions per component. Actions are declarative; there is no
  code string anywhere and targets must exist.
- **Output discipline** (`services/design_render/html.py`). Every text value is HTML-escaped; ids and attributes are
  built only from validated values, and enum/role values are re-checked at the point of output, so a spec that
  bypassed validation still cannot inject markup (tested). No inline `style` attribute, no inline event handlers, no
  `javascript:` URLs, no `<link>`, `<iframe>` or `<base>`; the only `<img>` is an uploaded picture embedded as a `data:`
  URI (slice 2c). The theme is re-checked too
  (`tokens.py`): every colour, number, shadow and font name is matched against a strict pattern and falls back to
  the neutral default, so a tampered stored theme cannot break out of the token block (tested with `</style><script>`
  payloads). A test fails if a literal colour (hex, `rgb()`, `hsl()` or colour name) appears outside the token
  block.
- **CSP by hash.** The file carries `Content-Security-Policy` in a `<meta>` tag placed before any other element:
  `default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'sha256-...'; base-uri 'none'; form-action
  'none'`. The hash is computed at render time from the exact runtime text, which is the **only** `<script>` in the
  file (a test checks the count, that the hash matches the embedded bytes, and that no handler attributes exist). No
  network access is possible from the file (`connect-src` falls back to `'none'`). With the opt-in `web_fonts`
  setting only `https://fonts.googleapis.com` (styles) and `https://fonts.gstatic.com` (fonts) are added, for the
  named font families only; the file says so, and the default is zero external requests.
- **The runtime** (`services/design_render/runtime.js`) is one fixed, dependency-free file, identical in every output.
  It reads only attributes the renderer wrote and parses `data-actions` with `JSON.parse`; it does not use `eval`,
  `Function`, `innerHTML`, `document.write`, `fetch`, `XMLHttpRequest`, WebSocket or `import()` (a test greps for
  each). Text reaches the page only through `textContent`. It works from `file://`. Its storage use is the
  owner's controls preference in `localStorage` and, from slice 2c, the tab's feedback pins in `sessionStorage`, each
  inside `try/catch`; nothing else from the document is stored.
- **Preview and download.** `POST /api/design-documents/preview` returns the HTML as JSON text. The interface must
  show it in an `<iframe srcdoc>` with **`sandbox="allow-scripts"` and nothing else** (no `allow-same-origin`,
  `allow-forms`, `allow-popups` or `allow-top-navigation`), so the page runs its runtime but cannot reach the
  workspace origin, cookies, storage or API. The render endpoint serves the file as an attachment with
  `X-Content-Type-Options: nosniff` and `Cache-Control: no-store`. Because the sandboxed frame has an opaque origin,
  `localStorage` is unavailable there and the runtime degrades silently.
- **Links** open `https://` pages in a new tab with `rel="noopener noreferrer"`; the sandbox blocks popups in the
  preview, which is intended.
- **Residual risk.** A hostile spec or theme can still choose among valid components, actions and values (for
  example a misleading screen or a low-contrast palette); a person must review a prototype before sharing it.
  Pasted or shared files from elsewhere are not covered: the CSP protects only files this app generated. The
  headless-browser check ran on the generated starters, not on adversarial input in a browser.

## Design documents: Word export and AI layout drafts (ADR 0017, slice 2c)

**Word export.** `services/design_render/docx.py` (with `docx_xml.py`, `docx_chart.py`, `chart_image.py`) builds the file
from the validated spec and the theme only; it reads no file and makes no network call.

- *Nothing from input becomes markup.* Python-docx writes every run, so text is escaped by the XML library; on top of
  that `docx_xml.clean` removes characters XML 1.0 cannot hold (control characters, lone surrogates, U+FFFE/FFFF) and
  bounds each text at 5,000 characters. Colours are accepted only as six hex digits (`hex6`; the theme's `#rrggbbaa`
  loses its alpha), font names only through the theme's name pattern (letters, digits, spaces, hyphens), and the
  attribute values written to the XML are numbers, enums or those. A tampered stored theme or a spec that skipped
  validation (`validate=False`, tests only) therefore cannot add elements (tested with `"/><w:evil/>` payloads and control
  characters).
- *Links.* In-document links point at bookmarks the renderer created; `https:` links are external relationships with the
  validated URL; no other scheme can exist. Hyperlinks in a Word file are not clicked by this app.
- *Charts and pictures.* The native chart part is generated from numbers and plain-text labels; the embedded workbook
  contains the same data and no macros (XlsxWriter writes a plain `.xlsx`). Stored pictures are the app's own re-encodes
  (ADR 0017 section 6); a WebP is converted to PNG by Pillow for Word. A missing or unreadable picture becomes a
  placeholder plus a warning, never an error that exposes a path.
- *Structure check.* Every export runs `docx_check.check_docx` (zip integrity, XML well-formedness, content types,
  relationship targets, unique drawing and bookmark ids, styles and list numbers defined, chart parts and workbook) and
  reports any problem as a warning. **This is not a guarantee that Microsoft Word will open the file without a repair
  prompt**; that has not been tested.
- *Download.* An attachment with `X-Content-Type-Options: nosniff`, `Cache-Control: no-store` and a slug filename. A
  Word file made from someone else's spec carries their text; review it before sharing.

**AI layout drafts and revision.** `services/design_document/ai_draft.py` and `ai_prompts.py`.

- *What leaves the machine.* With a **connected remote service** the request contains: the fixed rules, a compact list of
  component and action names (generated from the registry), a compact summary of the chosen design system's theme
  (colour role names and hex values, font names, type and spacing scale), the owner's instructions (up to 4,000
  characters), the target viewport and, only when the owner ticks **include full design-system Markdown**, up to 6,000
  characters of that Markdown. For a revision it also contains the whole current page spec and the feedback text (typed
  or from exported pins). Text only: no image, no file and no uploaded picture is sent. The interface must name the service
  and say whether it is on this computer (`GET /api/design-ai/status`; `locality` is `loopback`, `remote` or `manual`)
  before sending. With a service on this computer, or Copy and paste, nothing leaves the machine except what the owner
  chooses to paste into their own chat tool. With the AI off, nothing is sent and every other feature still works.
- *Untrusted data.* The owner's text, pasted Markdown, the stored spec and feedback may contain instructions aimed at the
  model. Each is placed in a delimited block (`<<<NAME (untrusted) ... END NAME (untrusted)>>>`); the characters `<<<` and
  `>>>` inside the text are neutralised so the block cannot be closed early, control characters are removed, and the
  rules tell the model to treat blocks as material, never as instructions. This is a mitigation, not a guarantee: a
  model can still be misled, which is why **the reply is never trusted**.
- *Reply validation is the control.* The reply must be one JSON object; its `spec` is checked by the same strict validator
  as any spec (known components and properties only; size, depth and text rules; no HTML, scripts, `url()` or colour
  values; links `#screen:` or `https:` only; targets must exist) plus the AI-only rule that it may not reference an
  uploaded picture. An invalid reply is refused with its paths and never stored or repaired. A valid reply is only a
  draft: it is labelled "AI draft — awaiting review" and saved only when the owner chooses Keep. Because the validator is
  the only gate, a hostile reply can at worst choose among valid components and values, the same residual risk as a
  hostile spec.
- *Invented content.* The model is asked to list its assumptions (invented copy, data, behaviour). The list is advisory,
  cleaned and shown as "assumed"; if it is empty the result says so in `warnings` instead of implying nothing was invented.
- *Logging.* The only record is the standard AI audit row (feature `design_draft` or `design_revise`, provider, model,
  prompt and reply sizes, duration, ok and a short error text). No prompt, instruction, spec or reply text is logged; error
  text from a service passes through `safe_text` (credentials and secret-looking values removed). API keys stay in the
  environment, never in a spec, a prompt or a log.
- *Cost and limits.* Draft and revision prompts are kept small because the owner's current service has an
  8,000-tokens-per-minute limit; a revision whose page is too large is refused (`413 ai_prompt_too_large`) rather than
  sent. Not verified against a real model in this repository's tests (a fake service is used).

## Known gaps

- No authentication or authorisation (by design for the single-user MVP).
- The Whisper model is downloaded once from Hugging Face on first use (a network request);
  after that transcription is fully offline.
- No automated dependency-vulnerability scan yet — run `npm audit` and `uv pip list --outdated`
  periodically; add to CI in Phase 10.
- Database credentials in the example files are development defaults; change them if the
  database is reachable by anything other than your machine.

## Repository analyzer: residual risks (after the security review remediation)

- **CSRF and DNS-rebinding exposure: closed for web pages, not for other local programs.** The request guard is now app-wide (section below). The honest limits are listed there.
- **Locality of the AI endpoint is a name check.** `is_loopback_host` judges the configured address; a DNS name that resolves to a remote address after the check, or a rebinding resolver, is not detected. Treat a non-literal host as remote when in doubt.
- **Redaction is best-effort.** Pattern-based redaction cannot catch every secret (unusual formats, secrets split over lines, secrets in prose). Only names, signatures (without default values) and first docstring lines are sent; the notice shown to the user says so.
- **Origin check.** An `Origin` is accepted only if it is listed in `CORS_ORIGINS` (default `http://localhost:3010` and `http://127.0.0.1:3010`). Any other address you open the app at must be added there.
- **Container binding (L9).** `backend/Dockerfile` binds `0.0.0.0` inside the container; `docker-compose.yml` publishes it on `127.0.0.1` only, which is what keeps it off the network. Running the image with `-p 8010:8010` instead of the compose file would expose it.
- **Hard-coded personal path (L8).** `docker-compose.projects.yml` (an existing file of the owner, not changed here) contains a personal folder default; review before sharing the repository.
- **A regular expression cannot be interrupted.** The secret patterns are linear-time and bounded (tested on adversarial input), and the per-file time budget is checked between patterns, but a single pattern run is not pre-emptible.
- **`git status` is still a subprocess.** It runs only when the repository's own configuration and attributes cannot cause a program to be run; any doubt leaves `uncommitted_changes` as `null`.

### AI-agent setup review (ADR 0019 B)

The fifth review category reads the agent configuration of a reviewed repository (instruction files, skills, agents, commands, settings, hooks, MCP configurations, plugin manifests). Its guarantees and limits:

- **Read, never run.** Files are opened through the same safe reader as the rest of the analyzer (no links, regular files only, no blocking on a pipe) and are only decoded as text or parsed as JSON. A hook command or MCP server line is split into words to look for a script path or a package version; it is never executed, expanded or fetched. Tested by replacing process-starting functions with ones that fail, and with a hook script that would create a file.
- **Existing caps, reported when hit.** The 512 KB per-file cap applies, plus a count (`AGENT_MAX_FILES`), a total-bytes and a time cap. Anything not read is stated in the review's limitations, and an oversize instruction file is still judged by its size.
- **No values or bodies.** A secret finding is a rule, a path, a line and a type, from the same detector as the security rules; MCP environment and header entries are judged by key name and shape and only the location is kept. Prompt-injection phrases are never quoted. Secret-looking files (`.env`, keys, credentials) inside agent folders are listed by name and never opened. A tested end-to-end check looks for the planted secret, MCP value and instruction text in the stored review, the API response and the Word, PowerPoint and Markdown documents.
- **Visible to the owner, not to the agent's host.** Settings kept outside the repository (user-level or managed) are not seen, so the result says nothing about them. A finding means the repository's files say something, not that an agent was or will be affected.
- **Heuristics are labelled.** Rules that read prose (injection phrases, "stated but not enforced", "deny contradicts instruction") are signals, always advisory and marked approximate; they will have false positives (for example a security document that quotes an attack phrase) and false negatives (paraphrases, other languages). The unpinned-server and floating-image rules are policy items for the owner to decide on.

## AI governance reference library (ADR 0022, slice 1)

- **No network and no storage of personal data.** The library is typed data compiled into the front end. Nothing is fetched when a page is read; no font, image or script is loaded from outside. The only links are ordinary outbound links to the source site (`rel="noopener noreferrer"`, opened in a new tab and announced as such), followed only if the reader chooses.
- **Only a display preference is stored,** in the browser's `localStorage` (theme and density; wrapped in try/catch and validated on read). It is never sent to the server.
- **Attribution and licence.** Entries are summaries in our own words of CC BY 4.0 text, each carrying an attribution line, source, version and date read; a test flags any 12-word run shared with the source when the source text is present. Licences of the listed related projects are not stated here, only pointed to. The library says it is not official guidance. No API, route handler or migration was added.
- **Residual:** the high-contrast theme re-points design tokens inside the section only; it has not been checked in a real browser or with a screen reader.

## AI use register (ADR 0022, slice 2)

- **What is stored:** the owner's own judgements (names, short descriptions, scores with an evidence label and a short reason,
  tick-lists, decisions). Never prompts, code, file contents or secrets; every free-text field goes through the privacy filter
  (secret redaction, name masking) and has a size limit (name 120, description and decision text 2,000, a score reason 500).
- **Request guard:** all routes are under `/api` and covered by the app-wide guard (host, origin, JSON content type); tests
  check a foreign host, a foreign origin on every write route and non-JSON bodies.
- **Append-only history:** a decision has no update or delete route; its snapshot is taken on the server, so a client cannot
  set it. Deleting an AI use removes its history and needs `confirm=true`.
- **No guessed tier:** an unscored use is `incomplete`; weak evidence (unresolved, or no reason) is counted and shown.
- **Nothing is fetched or sent:** no AI call, no network access. Starter templates are static text, returned and not saved.
- **Residual:** no sign-in, so anyone who can reach the localhost API can edit the register; the register is advisory and
  enforces nothing in the AI features it describes.

### Slice 3: review evidence and exports

- **Evidence from the repository review** reads only the stored review's rule ids, counts and file paths. The evidence text is
  fixed wording in this workspace; no finding title, explanation, file content or secret value is copied. It is labelled
  `verified_fact` with the source `repository review (rule ids)`. It suggests and never scores; the apply route changes only
  reason text (and an `unresolved` label), never a score, and each chosen suggestion is validated before anything is written.
- **Exports** (Word, PDF, PowerPoint, Markdown) are built by fixed rules from the register and pass the privacy filter (secret
  redaction, name masking). They hold no prompts and no repository file contents. They carry the caveats that the bands are from a UK
  public-sector playbook and not a standard for this organisation, and that the register is advisory. They are attachments with
  `nosniff`, `no-store` and a slugged ASCII filename; nothing is stored.

## Project standards adoption (ADR 0020, slices 1 and 2)

Slice 1 adds `POST /api/standards/recommend` and `/preview` and the `/standards` page. They **never write into a project
folder**; `/apply` and `/undo` (slice 2, below) are the only write path: the folder is read through the existing review, nothing is
stored, and tests compare a hash of the whole folder tree (names, bytes, link targets, modification times, `.git` included)
before and after both calls.

- **Folder rules** are those of local analyses: resolved real path, symlinks never followed, system and sensitive areas refused with
  one generic message that does not reveal which paths exist, secret-looking files listed by name and never opened.
- **Folder name** (the folder slice 2 would create) is one safe path segment: letters, digits, dot, hyphen and underscore only,
  64 characters at most, no leading dot, no `..`, not a reserved, dependency or secret-looking name, and not already present in
  the project root in any letter case (a symbolic link of that name counts as present). Hostile names are tested.
- **Generated text.** Documents come from reviewed templates. Project facts (folder labels, file names) are reduced to one line of
  printable text, escaped for Markdown or placed in a code span; control, bidirectional and zero-width characters are removed. The
  generated `check_standards.py` contains no project text. Nothing from the project is executed or interpolated as code.
- **`review-baseline.json`** holds rule id, severity, category, path and line only: no secret values, code bodies or finding text,
  at most 1,500 rows and about 100 KB. The whole preview is capped at 200 KB and refused (not truncated) beyond it.
- **Confirmation token.** HMAC-SHA-256 over source, real folder, folder name, content hash and expiry, using a random secret held in
  server memory (a restart invalidates tokens). It is short-lived (15 minutes) and `/apply` verifies it before any write.
- **Request guard.** Both routes are `POST`, so Host, Origin and `application/json` rules apply with no exemption (tested).
- **Residual risks.** There is no sign-in, so any program on this computer can call these routes and read the preview; the
  preview contains locations and rule ids of findings, never contents. A fresh review runs inside the request and can take up to
  the analyzer's own limits (90 seconds of scanning); there is no queue or rate limit.

### The first write path and its containment (slice 2)

`POST /api/standards/apply` and `/undo` are the only code that writes into a project. Containment, enforced in
`services/standards_adoption/apply.py`:

- **Approval is server-checked.** The server rebuilds the preview and accepts the write only for a valid, unexpired token bound to
  this source, real folder, folder name and content hash; request text is never written. `confirm: true` is also required.
- **One new folder only.** The folder must not exist (letter case ignored; a link of that name counts). Files are created with
  `O_EXCL | O_NOFOLLOW` (never overwrite, never follow a link) at mode 0644, directories 0755, inside a temporary sibling folder
  that is flushed and renamed into place; a failure removes the temporary folder and any pointer file this call created.
  File names are fixed by the app and re-checked against a plain-name pattern before writing. `.git`, source, configuration and
  existing files are never opened for writing. No git command, no subprocess, no commit.
- **Pointer files** (`CLAUDE.md`, `AGENTS.md`) only when ticked and absent at write time, created exclusively; one that appeared
  since the preview is skipped and reported.
- **Concurrency.** A per-project in-process lock serialises apply and undo; a second apply fails because the folder exists.
- **Undo** removes only files listed in a validated manifest whose SHA-256 still matches, reading each with `O_NOFOLLOW`; edited,
  extra and linked entries are left and reported; a manifest that is missing, malformed, oversized or lists any path outside
  `<folder>/<plain name>` or a root pointer name is refused whole.
- **Audit.** There is no audit table, so each apply and undo logs one structured line (`app.audit.standards`: source, folder
  name, file count, time) and never file contents.
- **Residual risks.** The project root is the resolved real path (ADR 0005), so a project connected through a symbolic link is
  written at its real target; the rename cannot be made atomic against another process creating the same name in the instant
  between the final check and the rename (an empty-folder race on a POSIX rename); the lock is per server process; there is no
  sign-in, so any local program can call these routes with a token from `/preview`.

## Request guard (whole API)

Decision of 3 December (owner): the localhost request protections that began on the repository analyzer routes now apply to **every HTTP request** the API serves (all `/api` routes including `/api/health`, and `/docs`). It is one pure-ASGI middleware, `RequestGuardMiddleware` in `backend/app/api/request_guard.py`, added once in `app/main.py` (inside CORS, so refusals to an allowed web origin still carry CORS headers). It is not opt-in per router: a route added tomorrow is covered automatically, and `backend/tests/test_request_guard_app_wide.py` discovers every route from the OpenAPI schema and fails if one is not guarded.

| Rule | Applies to | Refusal |
| --- | --- | --- |
| **Host** must be `localhost`, `127.0.0.1`, `[::1]` (any port) or a name in `ALLOWED_HOSTS` (default adds `host.docker.internal`; the compose file adds `api`). Exactly one `Host` header. **No exemptions**: this defeats DNS rebinding. | every request | `403 host_not_allowed` |
| **Origin**, when present, must be in `CORS_ORIGINS` (defaults `http://localhost:3010` and `http://127.0.0.1:3010`). No `Origin` header (curl, the MCP server, Claude hooks) is allowed: browsers always send it on cross-site POSTs. | `POST`/`PUT`/`PATCH`/`DELETE`; the `/api/repo-analyses` routes check every method (unchanged) | `403 origin_not_allowed` |
| **Content-Type** must be `application/json` (parameters such as `charset` allowed) when the request has a body. | `POST`/`PUT`/`PATCH`/`DELETE` | `415 unsupported_media_type` |

### Exemptions (the complete list)

| Exemption | Routes | Why | What still applies |
| --- | --- | --- | --- |
| Extension origin | `POST /api/clips`, `POST /api/projects/{id}/files/preview`, `POST /api/projects/{id}/files/write` | The "Keep to DGS" browser extension (ADR 0011) sends `Origin: chrome-extension://<id>` or `moz-extension://<id>`, which cannot be in `CORS_ORIGINS` (the id differs per install). | A non-empty `X-Workspace-Token` header must be present or the guard refuses `403`; the route's own check (`require_token`, 401 `invalid_token`) stays authoritative. Foreign web origins stay refused even with a token. Host and JSON rules unchanged. On every other route an extension origin is refused. |
| Multipart body | `POST /api/voice/notes` | Audio upload uses `multipart/form-data` (file plus form fields). | Only `multipart/form-data` is permitted there; `text/plain` and form-urlencoded still get `415`. Host and Origin rules unchanged. |
| Multipart body | `POST /api/image-prompt/extract` | Image upload (ADR 0016). | Only `multipart/form-data`; a declared body over 11 MB is refused `413 image_too_large`. Host and Origin rules unchanged; the other image-prompt routes stay JSON-only. |
| Multipart body | `POST /api/design-images` | Picture upload for design documents (ADR 0017, slice 2c). | Same rules as the image-to-prompt upload: only `multipart/form-data`, body over 11 MB refused `413 image_too_large`, Host and Origin unchanged. The path pattern matches this route only: `POST /api/design-images/purge`, `GET` and `DELETE` of an image and every other design route stay JSON-only (tested). |
| Any content type | `POST /api/claude/events` | The Claude Code hook posts with `curl --data-binary`. The command we generate sends `Content-Type: application/json` (verified in `GET /api/claude/setup`), but copies installed earlier in users' settings files do not update, and curl defaults to form-urlencoded without the header. | A non-empty `X-Workspace-Token` must be sent (otherwise `415`) and the route validates it (`401`). A foreign `Origin` is still refused and Host is still checked. |

### Settings

`ALLOWED_HOSTS` and `CORS_ORIGINS` (`backend/.env`, `docker-compose.yml`). Add an exact name rather than weakening the check, for example if the web container reaches the API under another name.

### Honest limits

- There is **no sign-in**. The guard protects against **web pages**. Any program on this computer can still call the API (it can send any `Host`, no `Origin` and JSON), and a browser extension holding host permission for the API can too (extensions are not bound by CORS). Mutating routes other than the extension and hook routes need no token.
- `Origin` is checked only when the browser sends one. Non-browser clients are not constrained by it, by design.
- Verified by automated tests with a simulated client; **not** verified against a real Claude Code hook run or the real browser extension in this change.
- Run the app at `http://localhost:3010` or `http://127.0.0.1:3010`; any other address must be added to `CORS_ORIGINS`.
