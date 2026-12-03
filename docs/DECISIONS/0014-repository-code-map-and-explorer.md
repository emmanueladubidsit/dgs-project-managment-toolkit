# ADR 0014 — Repository code map and gamified explorer

- **Status:** Accepted · 3 December 2026 · owner chose the options below in conversation
- **Implementation:** Implemented — awaiting owner acceptance of the running feature
- **Amends:** ADR 0013 (adds code-level parsing, which 0013 excluded); builds on ADR 0005, 0007, 0008

## Context

The owner wants each analysed repository to also produce an interactive, gamified interface that
shows the depth and scope of the codebase, explains what its functions and classes do, and how every
piece connects. ADR 0013 produces a facts report (structure, stack, dependencies) and AI-drafted
narrative; it does not read code. Explaining functions and classes requires parsing source files.

## Decision

1. **Parsing with tree-sitter** (owner-approved new backend dependency): `tree-sitter` plus one
   grammar package per supported language — Python, JavaScript, TypeScript/TSX, Go and Java first;
   other languages stay file-level (folders, files, imports by simple rules). Source is **parsed,
   never executed, imported or built**. Exact versions are pinned in the lock file after a
   supply-chain check (licence, maintainers, release age, wheel availability for Python 3.13) that is
   reported to the owner. A language whose grammar is unavailable degrades to file-level.
2. **What is extracted** per parsed file: modules/files; classes, functions and methods with
   qualified name, kind, line range, signature (parameters only, at most 200 characters), decorators
   (for example web-route decorators, to describe the HTTP surface), base classes, and the **first
   line only** of the docstring or leading comment (at most 200 characters, passed through
   `privacy.clean`). Edges: imports (resolved to repository files where possible, otherwise to an
   external package), inheritance, calls (best-effort name resolution, **labelled approximate**) and
   test-to-source links by naming convention.
3. **What is never stored:** function or class bodies, whole files, comments beyond the first line,
   author names (ADR 0008). Secret-looking files are never read (ADR 0005).
4. **Bounds:** at most 3,000 files parsed, 512 KB per parsed file, 5,000 symbols and 15,000 edges
   kept (highest-connected first), with a per-file parse time limit. Truncation is recorded and shown.
5. **Storage:** new table `repo_code_graphs` (nodes, edges, stats as JSON, one row per analysis,
   deleted with it) so list queries stay small, and `repo_explorer_progress` (one row per analysis:
   visited nodes, quest steps, quiz results, XP) so progress survives browsers and restarts.
   Additive migrations only.
6. **Explanations:** deterministic first (docstring line, route decorator, naming role, who
   calls/imports it). Then AI drafts for the most-connected modules and symbols (cap about 40 modules
   and 80 symbols, in batches) through the existing provider modes (Off / Connected / copy-and-paste,
   ADR 0007). The prompt contains **names, signatures, first docstring lines and neighbour names
   only — no code bodies** — inside delimited untrusted-data blocks, with "not stated in the
   repository" instead of guessing. Output is plain text labelled **AI draft — awaiting review**.
   With AI Off, deterministic explanations still show.
7. **Gamified explorer** (client-rendered, ADR 0003) on the analysis page, in tabs
   *Report · Code map · Quests · Quiz*:
   - **Code map:** React Flow (`@xyflow/react`, owner-approved new frontend dependency, MIT, exact
     version pinned after a release-age and licence check). Folders collapse into groups and expand
     on demand (about 300 visible nodes at a time). Unexplored nodes are dimmed (*fog of war*);
     opening a node reveals it, shows what it does and its callers and callees, and earns XP and
     levels. Edges are styled by kind and the approximate ones are marked.
   - **Quests:** generated deterministically from the graph (find the entry point; follow a request
     to the data layer; meet the core classes by connectivity; see how it is tested). Steps unlock as
     the right nodes are opened.
   - **Quiz:** questions generated deterministically from graph facts (which module imports X, what
     a class extends, which file defines Y) with distractors drawn from the same graph, scored with an
     explanation. No AI is involved.
   - **Accessibility:** every node is reachable by keyboard; an outline/list view mirrors the map for
     screen readers; meaning is never colour-only; animation honours reduced-motion.
8. **Deferred:** badges and a completion meter (not selected by the owner), other hosts, private
   repositories (ADR 0013 revisit conditions).

## Security and privacy implications

- All labels, docstring lines and README text come from an untrusted repository. They are rendered
  as text (never HTML) and never executed. Prompt-injection exposure is limited to the wording of
  drafts the owner reviews; the AI has no tools.
- Signatures, names and first docstring lines can still reveal what a repository does. They leave the
  machine only if the owner has configured a remote AI service; the analyzer page says so.
- Parsing untrusted source with tree-sitter is memory-safe for our use but is native code: bounded
  file size, a per-file time limit and parsing in the existing single background worker contain
  pathological input.
- New dependencies widen the supply chain; versions are pinned and reviewed.

## Consequences

- Call edges are approximate (dynamic dispatch, reflection and cross-language calls are not
  resolved) and the UI says so.
- Large repositories show a truncated, most-connected-first map.
- Install size grows (native grammar wheels, one frontend graph library).

## Revisit when

More languages are needed, call resolution accuracy matters more than size, or the map must handle
whole-monorepo scale.
