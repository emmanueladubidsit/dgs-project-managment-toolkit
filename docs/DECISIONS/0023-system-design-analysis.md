# ADR 0023 — System design analysis (learning from public system-design resources)

- **Status:** Accepted · 9 December 2026 · owner answered yes to all four questions (three slices, evidenced trade-offs only, ClamAV, primer ideas-only, owner-supplied scale and availability targets)
- **Implementation:** Slices 1, 2 and 3 implemented, awaiting owner acceptance. Migration 0016 applied to the real database on 9 December 2026 after `make backup`.
- **Builds on:** ADR 0014 (code map), 0015 (local repository reader, exports), 0019 (rules, verdicts, waivers), 0022 (evidence labels)

## Context

The owner asked for a feature that takes a connected repository or a local application and produces a system-design
analysis: the design as it appears to be, its trade-offs, gaps, what to improve, what is missing, and recommendations.
The prompt was a video (*System Design Explained: APIs, Databases, Caching, CDNs, Load Balancing & Production Infra*)
and seven public resources.

**Limits of this research.** The video could not be watched or transcribed (the page exposed only its title), so its
topics come from the chapter list the owner pasted. Resources were read as web pages only. **Nothing external has been
cloned, downloaded or run.**

| Resource | Licence | What it teaches us | Use |
|---|---|---|---|
| system-design-primer | licence text not visible | four-step approach; availability maths (series/parallel); cache update strategies; L4 vs L7; SQL vs NoSQL | ideas only until licence confirmed |
| awesome-system-design-resources | GPL-3.0 | building-block taxonomy; paired trade-offs (consistency, scaling, sync/async, stateful/stateless) | ideas only, nothing copied |
| system-design-visualizer | MIT | typed connections (sync/async/streaming), component palette, rule-based feedback on a diagram | ideas only (we already have React Flow) |
| system-design-analyzer | MIT | sends a PDF to an LLM, no rubric or scoring | a cautionary example: no evidence, no repeatability |
| claude-code-analysis | MIT (analysis); bundled source of unclear rights | 17-section architecture write-up outline | outline idea only; **the bundled source archive is never fetched** |
| SafeCar systems analysis | none shown | preparation → analysis → implementation, with traceability | structure idea only; nothing taken |
| KDnuggets list | article | none of the ten does automated analysis | confirms the gap this feature fills |

## Critique of the idea (what to add, and what not to)

- **The valuable part is the one nobody else does:** inferring a design *from code* and checking it against a fixed
  checklist. Every listed resource is either study material or a manual drawing tool, or (the analyzer) an unevidenced
  LLM summary. We should not rebuild a whiteboard or a textbook.
- **Do not add a generic "system design textbook".** Copying the primer's topic list would be shelf-ware. Only topics
  that can be *detected or asked about for a real application* earn a place.
- **Many chapters cannot be judged from code.** Load balancing, CDN, scaling and availability depend on deployment and
  traffic. For those the tool must say **"not determinable from code — owner to state"**, ask for the number (users,
  requests per second, availability target), and compute from the owner's input. Guessing scale would be invented fact
  (project rule: never invent facts).
- **Trade-offs must be about this system.** A table of "REST vs GraphQL" is generic. "This repository exposes REST with
  no pagination on 6 list endpoints; GraphQL would not fix that, pagination would" is useful. Each trade-off appears only
  when a detected choice triggers it, with the evidence.
- **Not worth it now:** simulation of request flow, interview-case-study library (45 cases), PNG/SVG whiteboard export,
  ML and agentic-system chapters. They can follow if the core proves useful.
- **Worth adding that you did not name:** (1) the **stated vs inferred vs unknown** label on every claim (ADR 0022);
  (2) **single points of failure** found by dependency (one database, one process, one queue, no health endpoint);
  (3) **security and privacy of the design** (authentication, authorisation, secrets, rate limiting, trust boundaries);
  (4) **operability** (health checks, logging, backups, migrations, configuration) because the video's "production
  infra" half is mostly this; (5) **re-analysis comparison** and **waivers** so a decision to accept a gap is recorded,
  as in ADR 0019; (6) **traceability** from each finding to files and lines.

## Decision (proposed)

A module `/system-design` that, for a connected repository or an approved local folder, produces a **design report**.

1. **Architecture model (rules only, no AI needed).** From the existing code map and file reader, infer components
   (services, entry points, background jobs), data stores, caches, queues, external services, API styles and
   protocols, authentication and authorisation mechanisms, health endpoints, configuration and deployment files. Each
   element carries evidence (file, line) and a label: **Stated** (found in code or config), **Inferred**, **Unknown**.
2. **Checklist from the video's chapters,** in our own words, each item scored Present / Partial / Missing /
   Not determinable: single server and SPOF, scaling approach, load balancing, health checks, database choice and
   scaling, caching, API design and protocol, authentication, authorisation, security, and operability.
3. **Findings** with effect (defect / policy / signal / advice), tier, evidence, trade-off note and a recommendation;
   a verdict like ADR 0019 (Pass / Fail / Review required); waivers with reason and review date; comparison with the
   previous analysis.
4. **Owner-supplied constraints** (optional): users, requests per second, availability target, data size. Used only to
   compute availability in series and parallel and downtime per period; absent means not computed.
5. **Diagram view:** the inferred model drawn with the existing React Flow code-map component, typed connections
   (sync, async, stream). Read-only. No whiteboard editing.
6. **Exports** through the existing export service (Word, PDF, PowerPoint, Markdown), with attribution page.
7. **Optional AI narrative,** labelled "AI draft — awaiting review", never changing a finding or score.

## Security gate for anything external (owner instruction, 9 December 2026)

Before any external code or archive is touched:

1. Fetch only into a new, empty directory outside this repository (shallow clone, no submodules, no checkout hooks).
2. **Scan before opening:** a malware scan (ClamAV) plus a secrets and known-vulnerability scan; large or binary
   files (archives, executables) are listed and not opened.
3. Never run, install or import anything from the fetched material; read it as text only; Python reading it uses `-I`.
4. Delete the directory after use; record what was read, the licence and the scan result in the credits.
5. The `claude-code-analysis` source archive and unlicensed repositories are not fetched at all.

**Current status:** no malware scanner is installed on this machine. Installing one (ClamAV through Homebrew) is a new
tool and needs the owner's approval. Until then only web page text is read.

## Consequences

- A genuinely new capability: design analysis from code, with evidence and honest "unknown".
- No new dependencies are proposed for the core (rules in Python; React Flow already present). One additive migration
  for analyses, findings and waivers.
- Static analysis cannot see runtime load, so scale conclusions depend on owner input.

## Delivery slices

1. **Model and checklist:** inference rules, checklist, findings, tests against synthetic repositories (as in ADR 0019).
2. **Report and diagram:** page, trade-off notes, availability maths, diagram view.
3. **Persistence and comparison:** migration, waivers, re-analysis, exports, credits.

## Questions

1. Approve the three slices and the "only detected, evidenced trade-offs" scope (no case-study library, no whiteboard)?
2. May I install ClamAV through Homebrew for the scan gate (new tool, no project dependency)?
3. Is the primer's licence worth confirming by a scanned shallow clone, or should it stay "ideas only"? (Recommended: ideas only.)
4. Are owner-supplied scale and availability targets per project wanted, or keep the analysis purely code-based?

## Revisit when

The checklist produces mostly "not determinable", the owner wants runtime data (metrics, traces) as input, or ML and
agentic-system design chapters are wanted.

## Owner answers (9 December 2026)

Yes to all four questions. The ClamAV install through Homebrew was refused by the permission classifier, so the scan gate
is **not yet usable**; the owner can run `brew install clamav` themselves (`! brew install clamav` in the session). Until a
scanner exists, no external repository is cloned.

## Slice 1 as built

`backend/app/services/system_design/`: `rules.py` (18 `design.*` rules, none gating; `docs/SYSTEM_DESIGN_RULES.md` is
generated from it and a test keeps it in step), `detect.py` (dependencies, configuration and line patterns; paths and
line numbers only; test folders and regular-expression literals ignored), `checklist.py` (13 items, status Present /
Partial / Missing / Not determinable, basis stated / inferred / unknown), `availability.py` (series, parallel, downtime
per year), `__init__.py` (`analyse`, owner constraints, verdict reusing ADR 0019's `verdict`). No endpoint, page or migration yet.

Findings from running it on this repository (a real-world check, not a corpus): it correctly reports a single Postgres
container, process-local state in `standards_adoption/source.py`, unversioned endpoints and no metrics. It
missed outbound calls made through a client object (`client.post(...)`), so the resilience item read "not
determinable" here; **fixed in slice 3** (see below). Two false positives were found and fixed during the check (`verify_token` is this app's HMAC
confirmation check, not authentication; the detector read its own pattern text).

## Slice 2 as built

Backend: `tradeoffs.py` (nine notes, each triggered only by a detected choice, each with options, what they favour and cost, and a
plain reading), `diagram.py` (nodes by tier; every edge labelled inferred), `api/system_design.py` (`POST /api/system-design/analyse`,
read-only, reuses the standards source picker and folder validation). Frontend: `/system-design` page, a lazy React Flow canvas
(no new dependency) with a text list as the accessible alternative, owner constraints with refusal of bad numbers before any request,
status shown as an icon and a word, and a "System design" navigation entry. Diagram editing and exports are not built (slice 3 and later).

## Slice 3 as built

- **Persistence:** migration 0016 adds `design_analyses` (the report as JSON, an identity of `local:` plus a hash of the folder path; the path itself is never stored; the newest 20 per folder are kept) and `design_finding_waivers` (unique per identity and finding key; reason of at least 10 characters, owner, date).
- **Waivers:** only policy findings (`no_authentication`, `no_authorisation`) can be accepted; a defect returns `409 defect_not_waivable`. Accepting recomputes the verdict; removing the acceptance restores it.
- **Comparison:** each analysis is compared with the previous one for the same folder by stable finding key: new, fixed, still open, accepted.
- **Exports:** `GET /api/system-design/analyses/{id}/export?format=docx|pdf|pptx|md` through the existing export service, with credits and caveats.
- **Detector gap fixed:** calls made through a client object (`httpx.Client`, `requests.Session`, `aiohttp.ClientSession`, `axios.create`) are now found, and are untimed only if a construction lacks a timeout. Names that merely look like clients (no construction in the file) are ignored.
- **Browser check:** `frontend/e2e/system-design.spec.ts` ran against the rebuilt web container and the API (Chromium, headless): analyse, checklist, diagram and its list alternative, accept and remove acceptance, Markdown download, history. Word, PowerPoint and PDF files were generated but not opened in Word, PowerPoint or a PDF viewer.
- **Still open:** no scanner is installed, so nothing external was fetched; no labelled corpus exists, so detection accuracy beyond synthetic repositories and this repository is unmeasured.
