# ADR 0015 — Local repository deep-dive review and review documents

- **Status:** Accepted · 3 December 2026 · owner chose the options below in conversation
- **Implementation:** Implemented — awaiting owner acceptance of the running feature
- **Amends:** ADR 0013 (adds a local-folder source); builds on ADR 0005, 0007, 0008, 0013, 0014

## Context

The owner wants to analyse a repository they have cloned themselves, including private ones, and run
a deep-dive analysis and review that produces review documents in Word and PowerPoint. A private
repository must never need a GitHub token in this app, and its contents are more sensitive than a
public repository's.

## Decision

1. **Source = a local folder.** An analysis has `source_kind` `github` (ADR 0013) or `local`. A local
   analysis reads the folder **in place** (no copy, no clone, no credentials). The path is validated
   exactly like registered document folders (ADR 0005): resolved real path, `/`, the home folder
   itself and system areas refused, symlinks never followed, secret-looking files never read, read
   access only. If a `.git` folder exists, the commit SHA and a "working tree has uncommitted changes"
   flag are read with fixed, read-only git commands (ADR 0008); no author names are stored.
2. **The same engine runs** (facts from ADR 0013, code map from ADR 0014), followed by a **review
   layer** producing *findings*. Each finding has: id, rule id, category (Architecture, Quality,
   Security, Operations), severity (Critical, High, Medium, Low), title, explanation, `file:line`
   evidence, recommendation and confidence (*confirmed* by a rule, or *approximate*).
3. **Findings are rule-based only.** AI never creates findings; it may add clearly labelled
   *reviewer's commentary* drafts (see 7). There is **no single overall score or grade**; the report
   shows counts by severity and category so a critical issue cannot be averaged away.
4. **Review scope (owner-selected):**
   - *Architecture and structure health:* layering and dependency direction, import cycles,
     god files/classes, fan-in/fan-out hotspots, orphan modules, entry points.
   - *Code quality:* function length and cyclomatic complexity from the parse, file size,
     TODO/FIXME load, test-to-source coverage by naming (presence, not pass/fail).
   - *Security hygiene:* secret-pattern hits (**location and type only — the value is never stored
     or printed**), risky constructs (`eval`/`exec`, `shell=True`, SQL built by string formatting,
     disabled TLS verification, permissive CORS), committed env files and keys.
   - *Operations and delivery readiness:* CI, container and deployment configuration, documentation,
     licence, logging and health-check indicators, release signals.
5. **Dependencies: offline hygiene only.** Lock file present, unpinned or wildcard versions,
   duplicated manifests, declared licences. The report states "vulnerability lookup not performed".
   No third-party lookup service is contacted. An opt-in OSV.dev lookup is deferred.
6. **Never executed.** The review does not run tests, linters, builds, installs or repository
   scripts. It reports what exists, not what passes, and says so in its limitations section.
7. **AI on local folders is opt-in per run.** The default is no AI. The run form has "Allow AI drafts
   for this run", which shows which service would receive names, signatures and docstring first-lines
   (never code bodies). A local runtime (loopback endpoint such as Ollama) and copy-and-paste need
   no extra confirmation beyond the tick; a remote service always does. With AI off, every other
   part of the review is unchanged.
8. **Review documents** are generated on demand from the stored analysis through the existing export
   service (`services/exports.py`): **Word (.docx)** and **PowerPoint (.pptx)**, plus Markdown and PDF
   for free. Word sections: cover and scope; executive summary (counts, top risks); method and
   limitations (what was and was not checked, approximate edges, no execution, whether AI was used);
   repository breakdown (structure, stack); architecture (high level and technical); findings by
   severity with evidence; recommendations as a prioritised roadmap (essential for release /
   important / desirable / post-release); adoption and integration proposals; appendix (dependency
   inventory, metrics, rating definitions). PowerPoint: one slide per theme plus top findings and the
   roadmap. Documents contain no source code and no secret values, carry the commit SHA or
   "snapshot date", and are marked *Confidential — describes a private repository*. AI-drafted text
   is labelled in the documents too.
9. **Persistence:** extends the ADR 0013 table additively (`source_kind`, `local_path_label`,
   `review` JSON, `ai_consent` flag). Only the folder's display name is stored in lists; the full path
   appears only in the record owner's own detail view.

## Security and privacy implications

- No credentials are handled; no network access is needed for a local review (AI only if opted in).
- Evidence paths and findings describe private code, so exports are explicitly marked confidential
  and nothing is written to disk by the server except through the user's own download.
- Secret hits report location and type only. The repository is read, never modified.
- A malicious repository cannot execute anything here; its text is untrusted data (ADR 0013/0014).

## Consequences

- Review quality is bounded by static analysis: no runtime behaviour, test results or CVE data.
- Findings carry a confidence level; approximate ones (call edges, some risky-construct matches)
  are marked and should be verified by a human reviewer.
- The owner remains the reviewer: this produces review material, not an acceptance decision.

## Revisit when

Vulnerability lookups, running a repository's own test suite in a sandbox, or scheduled re-reviews are
wanted.
