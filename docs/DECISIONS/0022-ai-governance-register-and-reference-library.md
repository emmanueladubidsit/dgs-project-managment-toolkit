# ADR 0022 — AI governance register and reference library (learning from two public playbooks)

- **Status:** Accepted · 8 December 2026 · owner approved all three slices; summaries in our own words with attribution; themes and font scoped to this section first (answers recorded below)
- **Implementation:** Slice 1 implemented; slice 2 backend implemented, frontend not started; slice 3 not started
- **Builds on:** ADR 0004 (knowledge table), 0006/0007 (AI optional, no faked AI), 0012 (Claude layers), 0019 (agent-setup review, verdicts, waivers), 0021 (collaboration rules)

## Context

The owner asked to study two public sites and adopt their design system, methodology and knowledge:

- **AI Capability Governance playbook** (`cyberdudeuk/ai-capability-governance`, v3.4.0, 12 parts, 85 chapters). Code **MIT**, text **CC BY 4.0**, Crown-copyright quotations under OGL v3.0, font licence stated in the repository as SIL OFL for Figtree. "Not official GOV.UK guidance."
- **Public Good Works** launchpad (`cyberdudeuk/cyberdudeuk.github.io`, 19 public-sector data and AI projects). Launchpad code MIT, text CC BY 4.0, Space Grotesk under OFL; each listed project has its own licence (some are not open, for example PolyForm Noncommercial).

Both were read on the web and in shallow throw-away clones (outside this project, deleted after use). **No files are copied into this project.** Ideas are re-implemented in this project's own stack; any short quotation of text carries attribution (CC BY 4.0). Where the source's licence is unclear or restrictive, nothing is taken.

## What is useful here (and what is not)

- The playbook's governance method is directly relevant to this workspace, which uses AI in several places (ADR 0006/0007/0013–0017) and now reviews AI-agent configurations in other repositories (ADR 0019 B). It supplies a vocabulary and a scoring method that the owner currently has to improvise.
- Its **design practice** is good and cheap to adopt: design tokens with light, dark and **high-contrast** themes, a comfortable-density option, a visible focus ring, progress counters ("3 of 10 scored"), a filterable contents drawer, and content readable without JavaScript.
- Public Good Works is mostly a **directory of other projects**. Its useful pattern is the filterable, searchable project catalogue with level badges, and a few knowledge items (data quality, data asset management). It is not copied wholesale.
- Not adopted: public-sector (UK government) policy specifics, the 85-chapter text as a whole, the Python build tooling, anything with a restrictive licence.

## Decision (proposed)

### 1. AI use register and risk check (the use case) — new module `/ai-governance`

The owner records each **AI use** (for example "Claude Code on project X", "AI draft in the prototype builder",
"Groq vision in image-to-prompt") and the workspace helps decide how much oversight it needs:

- **Capability class** — Generative, Agentic or Declarative (the playbook's three) — chosen with plain-language help.
- **Criticality score** — ten dimensions each scored 1–5 (usage, audience, business impact, decision impact, data,
  autonomy, irreversibility, integration, risk and compliance, public consequence); total maps to Low / Moderate /
  High / Very high with the playbook's bands (12–20, 21–30, 31–40, 41–50), shown with the **scores and the reasons**,
  never as a bare grade.
- **Autonomy level** (six levels from "inform" to "act autonomously") with the factors that raise or lower it, and the
  **named human role** at that level; **guardrails and override controls** as a tick-list ("3 of 7 in place").
- **Decision record** — Approve, Approve with conditions, Pilot, Restrict, Extend or Stop — with owner, date, reason and
  review date; changes are kept as history, never silently edited.
- **Evidence labels** on every claim: *Verified fact · Organisation-reported · Supplier claim · Interpretation ·
  Recommendation · Unresolved*, so the register never presents a guess as a fact.
- **Link to the repository review:** for a repository analysed with ADR 0019 B, detected agent tooling and permission
  findings pre-fill the *autonomy* and *irreversibility* evidence (labelled "from review", editable). Nothing is
  scored automatically: the owner confirms every score.
- Stored locally (additive migration, one table for uses and one for decision history). No AI is required; the
  existing optional AI may only draft a plain-language summary, labelled *AI draft — awaiting review*.

### 2. Reference library (knowledge) — extends the existing Knowledge area (ADR 0004)

A curated, read-only **Reference library** of roughly 15 short entries, each a summary in our own words with a link
to the original chapter and an attribution line ("Adapted from … by cyberdudeuk, CC BY 4.0"): capability classes,
criticality and gates, autonomy boundaries, human-oversight principles and controls, verifying AI-assisted work,
evidence before assertion, data quality and data asset management pointers, plus a short "Directory of related public
projects" with each project's own licence shown. The register shows the matching entry beside each question (the
scoring guide). Entries carry source, version, licence and date read; the library is updated only by the owner.
Whole chapters are not copied; no entry is added from a project whose licence is not shown.

### 3. Design adoption — scoped, in this project's own styling

For the new section first: a **high-contrast theme** and **comfortable density** option (extending the existing
light/dark themes, ADR 0017 tokens approach), a stronger visible focus ring, progress counters and a filterable
contents drawer, built with the existing Tailwind/shadcn components. **Self-hosted Figtree** (SIL OFL, no third-party
request) is proposed as the section's font; applying the themes and font app-wide is a **separate owner choice** after
reviewing the section. Accessibility target stays WCAG 2.2 AA; meaning is never colour-only; reduced motion honoured.

## Security and privacy implications

- Nothing external is fetched at run time; all text is stored locally. Fonts are self-hosted files, not links.
- The register holds the owner's own judgements. It never stores prompts, code or secrets; repository-review links
  carry rule ids and counts only.
- Attribution is required by CC BY 4.0 and is shown on every adapted entry and on a Credits page. A licence check is a
  gate for each new entry.

## Consequences

- The workspace gets a consistent, explainable way to decide how closely each AI use should be overseen, and a place
  to record decisions and review dates.
- The scoring bands come from a UK public-sector playbook; they are a defensible starting point, not a standard for
  this owner's organisation, and the page says so. The owner can rename or re-band them later.
- A new module, a new font file and two small tables are added; all need this ADR's approval first (ADR 0021).

## Delivery slices

1. **Reference library and Credits** (read-only, no migration): entries, attribution, search and contents drawer, the
   high-contrast and density options inside this section.
2. **AI use register:** migration, scoring, tiers, decision record, history, evidence labels, tests.
3. **Link to repository review and polish:** pre-filled evidence from ADR 0019 B, summary export (Word, via the
   existing export service), optional global theme decision.

## Owner answers (8 December 2026)

Question 1: approved, order 1, 2, 3. Question 2: summaries in our own words with attribution. Question 3: this section only for now. The questions were:

1. Approve the three slices as the plan? (Recommended order: 1, 2, 3.)
2. Reference library: summaries in our own words with attribution (recommended) or verbatim short quotations?
3. Apply the high-contrast theme and Figtree only to this section for now (recommended), or app-wide from the start?

## Revisit when

The owner wants other frameworks (for example NIST AI RMF or ISO/IEC 42001 mappings), bulk import of more chapters,
or the register shared with a team.
