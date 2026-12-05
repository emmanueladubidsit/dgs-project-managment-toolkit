# ADR 0017 — Design-system document builder (part 1: theme, components, HTML and Word)

- **Status:** Accepted · 3 December 2026 · owner answered the six decisions in conversation (recorded below, with two changes to the original proposal: JavaScript is included, and Word charts are editable)
- **Implementation:** Slices 2a–2c implemented and tested; awaiting owner acceptance. Not verified: opening files in Microsoft Word, AI drafts at scale on the Groq free tier (about 1 in 8 valid), screen readers, Firefox and Safari.
- **Builds on:** ADR 0003 (client-rendered tools), 0006/0007 (AI optional, no faked AI), 0008 (privacy), 0015 §8 (export service), 0016 (image validation, secret hygiene)
- **Followed by:** ADR 0018 (PDF and PowerPoint from the same theme and page spec — not part of this ADR)

## Context

The owner researches design systems with an LLM and gets the result as Markdown (colours, fonts, type scale,
spacing, components and rules). They want to paste that Markdown into this workspace and use it to produce
styled documents and **app prototypes** — pages built from buttons, inputs, pop-ups, navigation, side menus,
collapsibles, tables, charts, text and images — as HTML and Word first (PDF and PowerPoint next, ADR 0018),
with control over font sizes, styles, colour palette, positioning and the arrangement of elements. The owner
may also want to instruct an AI to draft a layout from the design system.

The existing export service (`services/exports.py`) turns Markdown into fixed-style Word, PowerPoint and PDF
files. It has no notion of a configurable theme or of components, so this is a new capability, not an
extension of it.

## Decision

### 1. Three separate things, stored separately

- **Design system** — the pasted Markdown (kept verbatim) plus the **theme** parsed from it.
- **Document** — a *page spec* (JSON) that references one design system: pages, layout containers and
  components with their properties.
- **Output** — HTML or Word generated on demand from a document. Outputs are not stored; they are downloaded.

Changing the design system re-themes every document that uses it; changing a document never changes the
design system. Both are saved in the database (additive migration; the owner reuses them), with Markdown
limited to 200 KB and a page spec to 1 MB, 2,000 components and nesting depth 8.

**Keep or discard, and delete at any time (owner decision).** After a paste is parsed, the owner sees the
theme and report and chooses **Keep** (saved) or **Discard** (nothing is stored). A document is likewise
saved only when the owner chooses Keep, and autosave applies only to documents already kept. Any design
system or document can be **deleted at any time** from its list, with a confirmation that states what goes
with it. A document keeps a **frozen copy of the theme it last used**, so deleting a design system never breaks
or removes documents; those documents show as "detached" and can be re-attached to another design system.

### 2. Theme parser — deterministic, no AI

A rule-based reader extracts **tokens** from headings, tables, bullet lists and `name: value` lines:

- **Colour:** hex, `rgb()`, `hsl()` and a small set of colour names, mapped to roles — primary, secondary,
  accent, background, surface, text, muted text, border, success, warning, danger, info — plus any extra named
  colours. An optional dark set is parsed when the text states one.
- **Typography:** font families for heading, body and monospace; weights; a size scale (px, rem, pt) for
  display, h1–h6, body, small and caption; line heights and letter spacing.
- **Space and shape:** spacing scale, border radii, border widths, shadows, breakpoints, content width.
- **Component rules** when stated (for example button heights, input borders, table striping, modal width).

Every token records whether it was **stated** (with the source line) or a **default**. The design-system page
shows a coverage list ("stated: 14, defaulted: 9"), the reading it made of each role, and warnings: contrast
below WCAG AA for text on its background, a font not likely to be installed, colours given with no role,
values it could not read. It never invents a value silently and it never claims the document follows the
design system more closely than it does. Where the text is silent, a neutral built-in default is used and the
token is marked as such.

### 3. Page spec and component library (version 1)

The spec is a tree: *document → pages (screens) → layout containers → components*. All text is plain text
(inline emphasis and links only, no HTML).

- **Layout containers:** stack (vertical), row, columns (ratios such as 1:2 or 3 equal), grid (n columns),
  section, card; spacing from the spacing scale, alignment, width, padding, background token.
  **Positioning is flow-based** (alignment, ordering, spacing, column ratios, widths); free x/y dragging on a
  canvas is not in version 1.
- **Components:** heading, text, list, button (variants and sizes from the system), input (text, password,
  select, checkbox, radio, switch, textarea, with label, hint and error states), form, top navigation bar,
  side menu, tabs, breadcrumb, pagination, collapsible/accordion, modal (shown as an open dialog mock-up in
  documents; opened with the platform's own mechanism in HTML), alert/callout, badge, avatar, card, table
  (headers, rows, striping), chart (bar, line, pie, donut from inline data — drawn by this app, no chart
  library), image, divider, spacer, footer.
- **Page setup** for documents: page size, orientation and margins (Word); viewport width presets for
  prototype pages (desktop, tablet, phone).
- **Starter layouts** shipped with the app (landing page, dashboard, form, settings, list and detail) so an
  owner can begin from a working arrangement without any AI.
- **Editor:** an outline editor (add, reorder, duplicate, delete components; property forms generated from
  each component's schema), a live preview and a read-only JSON view. Unknown properties are rejected.

### 4. Renderers

- **HTML prototype:** one self-contained file. Styles are inline CSS generated from the tokens (CSS custom
  properties on `:root`, with a `data-theme` switch and a `prefers-color-scheme` block when a dark set
  exists). **JavaScript is included (owner decision) but only as one generated, fixed runtime** (see 4a);
  the owner's text, the design system and AI replies can never add script. The file carries a restrictive
  `Content-Security-Policy` meta tag that allows only that runtime by hash
  (`default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'sha256-…'`). Charts are inline
  SVG. Fonts are referenced by family stack with fallbacks; an opt-in tick adds a web-font link for the named
  families (a request made when the file is *viewed*, off by default, which the page states).
- **Word:** the same page spec mapped onto native Word structures — real styles for headings and body, tables,
  shaded and bordered cells for buttons, inputs, alerts and cards, tables for navigation and columns, page
  setup and header/footer. **Charts are native, editable Word charts** (owner decision): a chart part with an
  embedded workbook, so the owner can right-click and edit the data in Word. python-docx has no chart support,
  so the chart part is built with python-pptx's chart writer and XlsxWriter (both already dependencies) and
  attached to the document; this cannot be verified without Word itself. An export option **Charts as
  pictures** (and an automatic fall-back if a chart part cannot be built) draws the chart as an image with its
  data in a table beside it. Word cannot reproduce hover states, collapsing or live navigation, so those
  components appear in their open or default state, and the export report lists each such substitution.
- Both renderers work only from the validated spec and theme; neither reads files or the network.

### 4a. Interactivity: a fixed runtime driven by declarative actions

Prototypes must be interactive, so HTML output includes a small vanilla-JavaScript runtime (a few KB, written
and tested in this project, identical in every file, no libraries). Components carry **declarative actions**
in the spec; the renderer writes them as `data-action` / `data-bind` attributes that the runtime understands.
There is no free-form scripting. Supported in version 1:

- **Navigation:** go to a screen, back, and URL-hash state so a link opens a given screen, tab or dialog.
- **Surfaces:** open/close modal, toggle collapsible, switch tab, open/close side menu and dropdown, toast.
- **State and data:** set/toggle a value, show/hide by state, filter, sort and paginate a table from its inline
  data, add/remove a row, simulated loading with skeletons, empty and error states.
- **Forms:** required, length, pattern, min/max and match checks with inline messages, disabled-until-valid,
  fake submit with a success or error outcome.
- **Prototype controls bar** (can be hidden): theme (light/dark/each stated theme), density, data scenario
  (new / populated / power user / empty / error), motion level, loading speed (scales all simulated delays), a
  **wireframe mode** (greyscale, no imagery), and a shareable link that encodes the current screen and state.
- **Keyboard and accessibility:** every interactive component is reachable and operable by keyboard, with focus
  management for dialogs, ARIA state attributes, `prefers-reduced-motion` honoured.
- **Feedback pins:** an optional overlay to pin a comment to an element; comments export as JSON and can be
  fed back to the AI revision step (section 5).

Because the runtime is fixed and hashed, a hostile design system or spec cannot inject behaviour; the worst it
can do is choose among the actions above.

### 5. Optional AI layout drafts (owner-approved direction)

The owner chooses a *Draft layout with AI* step after pasting instructions ("a dashboard with a side menu, a
sales table and two charts"). It goes through the existing provider modes (Off / Connected service /
Copy and paste):

- The prompt carries a **compact theme summary** (role names and values, component names) and the owner's
  instructions, plus the page-spec schema, inside delimited blocks, and asks for JSON only.
- The reply is **validated strictly** against the spec schema (known components and properties only, size and
  depth limits, text-only content); invalid output is rejected with the reason, never "repaired" silently.
- A valid reply opens in the editor labelled **AI draft — awaiting review** and is saved only when the owner
  chooses (Keep or Discard). With AI Off everything else still works.
- **Revise with AI:** the owner's feedback (typed notes or exported feedback pins) plus the current spec go
  back to the AI, which returns a revised spec through the same validation; the owner sees what changed and
  can keep the previous version. The AI is also asked to mark claims it had to assume (assumed content, data
  or behaviour), which the editor shows as "assumed" so nothing invented passes as fact.
- The full design-system Markdown is sent only if the owner ticks that option; the default sends the summary.
  The page names the service first, as in ADR 0015/0016.

### 6. Images

Images in a document are uploaded by the owner, checked with the same signature, size and pixel rules as ADR
0016, metadata-stripped, downscaled for output and embedded (data URI in HTML, inline picture in Word). Limits:
2 MB per image, 8 MB per document, alt text required (or marked decorative). No image is fetched from a URL.

### 7. API (all under `/api`; contract detailed in the implementation plan)

`/design-systems` (create from Markdown, list, get, update, delete, `/{id}/theme`, `/{id}/report`),
`/design-documents` (create, list, get, update, delete, duplicate), `/design-documents/{id}/render?format=html|docx`
(download), `/design-documents/{id}/draft` (AI layout draft), `/design-starters`, `/design-components`
(schema for the editor). The request guard continues to apply to all of them.

### 8. Delivery slices inside this ADR

- **2a:** design-system storage with Keep/Discard/delete, theme parser, coverage and contrast report, token preview page.
- **2b:** page spec, component library, starters, outline editor, HTML renderer, interactivity runtime and controls bar, sandboxed preview.
- **2c:** Word renderer (native charts, substitution report), images, AI layout drafts and revision, feedback pins.

Each slice is tested and recorded in the roadmap before the next starts.

## Security and privacy implications

- The design-system Markdown, the page spec and AI replies are **untrusted input**. Every value that reaches
  generated CSS or HTML passes an allow-list (hex and numeric colour forms, font-family names limited to
  letters, digits, spaces and hyphens, numeric units from a fixed list); text is escaped; no raw HTML, `style`
  attribute passthrough or `url()` is ever accepted from input. This prevents CSS and HTML injection into
  generated files.
- Generated HTML contains only the fixed, hash-allowed runtime and no external resource by default. The in-app preview renders inside a
  sandboxed iframe (`sandbox="allow-scripts"` only — no same-origin, forms-to-network, popups or top
  navigation) using `srcdoc`, so the runtime works but the page cannot reach the workspace or its API. Downloads are served as attachments with
  `nosniff`.
- Links in components are limited to same-document anchors and `https:` URLs; other schemes are refused.
- Uploaded images are untrusted (ADR 0016 rules). Design systems and documents are stored locally like other
  workspace content; nothing leaves the machine except an AI draft or a web-font link when the owner opts in.
- The runtime is the only script ever emitted, is covered by unit tests, and its hash is written into the file's
  CSP. A test fails if any other `<script>`, event-handler attribute, `javascript:` URL or literal colour value
  outside the token block appears in generated HTML.
- **No new dependencies are required:** the work uses python-docx, Pillow and the standard library already
  in the project. PDF and PowerPoint (ADR 0018) will also reuse python-pptx and reportlab.

## Consequences

- Output fidelity follows the design system's own completeness; unstated tokens are defaults and are shown as
  such. A design system written as loose prose may parse poorly, and the report says so.
- Word output is a faithful *document* of the layout, not a clickable prototype; the HTML output is the
  prototype.
- The component library is fixed in version 1; new components need a code change and tests.
- A visual drag-and-drop canvas is a much larger build and is deliberately not in this increment.

## Owner decisions (recorded 3 December 2026)

1. **JavaScript: included.** Prototypes are interactive through a single fixed, hashed runtime driven by
   declarative actions (section 4a); no user- or AI-authored script. *(Changed from the proposal.)*
2. **Positioning: flow-based** (alignment, ordering, spacing, ratios, widths); a free canvas is a later ADR.
3. **Storage: yes**, with **Keep or Discard** on creation and **delete at any time**; documents keep a frozen
   theme copy when their design system is deleted. *(Extended from the proposal.)*
4. **Charts: editable (native) charts in Word and inline SVG in HTML**, with a pictures option and an
   automatic fall-back. *(Changed from the proposal.)*
5. **Web fonts: opt-in**, off by default.
6. **Slice order 2a → 2b → 2c** with a review point after each.

## Prior art reviewed (ideas only; no code or files were kept)

Read on the web on 3 December 2026; nothing was cloned, installed or run. Licences are noted because only
ideas are taken. Details come from each project's own page and may not reflect its code.

| Source | Licence | What it is | What we take |
| --- | --- | --- | --- |
| github/replica (and the GitHub changelog post) | MIT | Prototyping tool; design guidance and components steer generation; optional hub for sharing | Tokens as `:root` variables only; a component registry that the AI picks from (our component schema); declarative `data-action` interactivity; a lint that bans literal colours outside the token block; local-first with sharing as an export |
| ReScienceLab/super-prototyping | Apache-2.0 | Self-contained HTML artboards, measured tokens, render-and-diff verification | Every token records its evidence (stated vs default, with source line); generated files are build output, never hand-edited; undefined-`var()` audit; verification by rendering in a headless browser; sandboxed iframe previews; deep links for state. Not taken: screenshot measurement and the tldraw canvas (licence key for production) |
| plannotator/effective-html | MIT | Agent skills for single-file HTML wireframes and prototypes | Wireframe-first mode; cover empty, loading, error and populated states; one credible end-to-end flow; keyboard support from the start; check responsive behaviour |
| kurenn/claude-prototype | MIT | Skill that builds clickable HTML prototypes | A prototype controls bar (theme, density, data scenario, motion, loading speed, share); `data-theme` switching; URL-encoded state; a shared timing engine for simulated latency; feedback pins exported as JSON and applied by a revise step; variants forked without touching the original; a 390 px mobile overflow check |
| RobinVivant/llm-draw (Make Real) | MIT | Sketch on a canvas, generate HTML, annotate and regenerate | The annotate-and-regenerate loop and a free-text steering prompt. A sketch input can later reuse ADR 0016's image reading (AI vision), deferred |
| tibichi/fast-preset | MIT | Skills from product docs to Astro/Tailwind/DaisyUI prototypes | Only semantic tokens allowed (one theme edit re-skins everything); tag assumptions as assumed so they surface in review; keep sample data in a separate data layer shared by components |
| github.com/topics/ai-prototyping | n/a | Topic listing | Read as a list only, to see what exists |
| Lisuiwen/ai-html-annotation | not read | The page could not be fetched | Nothing taken; revisit if annotation formats matter |

Not adopted: React/Astro/Tailwind stacks (this app emits plain HTML/CSS/JS), cloud or hub hosting, brand-file
libraries, and anything requiring a network service.

## Revisit when

A free-form canvas, Figma or design-token file import (for example W3C design tokens JSON), multiple
themes per document, JavaScript behaviour in prototypes, or round-trip editing of generated Word files are
wanted.
