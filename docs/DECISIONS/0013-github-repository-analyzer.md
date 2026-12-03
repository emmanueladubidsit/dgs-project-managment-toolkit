# ADR 0013 — GitHub repository analyzer

- **Status:** Accepted · 3 December 2026 · owner chose the options below in conversation
- **Implementation:** Implemented — awaiting owner acceptance of the running feature
- **Amends:** the localhost-only stance in `docs/SECURITY_AND_PRIVACY.md` (first outbound request, owner-initiated only); builds on ADR 0005 (read-only file access), 0006/0007 (no faked AI, AI optional) and 0008 (never store source code)

## Context

The owner wants to paste a GitHub repository link and receive a breakdown: folder structure, tech stack,
the problem it addresses, the system as built (high-level and technical architecture) and proposals
for adoption and integration with other tools. Today the workspace only reads folders on this machine.

## Options considered

| Option | Verdict |
| --- | --- |
| **Shallow `git clone`** into a temporary folder | **Chosen** — no new dependency, no API rate limit, works for any public repository |
| GitHub REST API | Rejected — 60 requests/hour unauthenticated, many calls per repo, GitHub-only |
| Tarball download | Rejected — needs an archive-extraction safety layer and gives no history |

## Decision

1. **Input:** only `https://github.com/<owner>/<repo>` (optional `.git`, optional trailing slash,
   optional `/tree/<branch>` is rejected in version 1). Anything else is refused with a clear error.
   Public repositories only; no GitHub token is stored or accepted (private repositories need a
   separate ADR).
2. **Fetch:** `git clone --depth 1 --single-branch --no-tags --no-recurse-submodules` with fixed
   arguments and no shell, `core.hooksPath` pointed at an empty location, `core.symlinks=false`,
   `GIT_TERMINAL_PROMPT=0`, `GIT_LFS_SKIP_SMUDGE=1`, a time limit and a size limit, into a temporary
   folder owned by the app. The folder is deleted when the analysis ends, whatever the outcome.
   Nothing from the repository is ever executed, installed or built.
3. **Facts are rule-based** (no AI, no cost): folder tree summary, languages by file count and
   size, manifests and lock files (names and dependency names/versions), frameworks and tools
   detected from them, CI, containers, tests, documentation, entry points, licence, and the commit
   SHA analysed. The walk does not follow symlinks, skips `.git` and dependency/build folders, **never
   reads secret-looking files** (the ADR 0005 filter), and reads only known text manifests and
   documents up to 512 KB. File caps keep huge repositories bounded.
4. **Stored:** the repository URL, commit SHA, status, the facts (JSON) and the drafted sections.
   Never source code, never author names (ADR 0008). README excerpts are limited and passed through
   `privacy.clean`.
5. **Narrative is AI-drafted through the existing provider** (Off / Connected service / Copy and
   paste, ADR 0007): problem statement, high-level architecture, technical architecture, and
   adoption and integration proposals. Prompts contain the computed facts plus bounded README and
   manifest excerpts, wrapped as **untrusted data**, with an instruction to say "not stated in the
   repository" rather than guess. Output is plain text, labelled **AI draft — awaiting review**, never
   executed, and never applied automatically. With AI Off, the facts report and rule-based
   integration hints are still produced and the draft sections show how to enable a mode.
6. **Rule-based integration hints** (for example Dockerfile present → container alongside the
   workspace compose file; OpenAPI file present → API client generation; GitHub Actions present →
   CI reuse) are labelled as rules, separate from AI proposals.
7. **Persistence:** a new `repo_analyses` table (additive migration, no change to existing data).
   One analysis runs at a time; creating more is rejected until it finishes. The request returns at
   once and the page polls status (`queued → cloning → analysing → drafting → done | failed`).
8. **Config:** `REPO_ANALYZER_ENABLED` (default on); work folder under the app data directory.

## Security and privacy implications

- First outbound traffic: `git` to `github.com` over HTTPS, only when the owner submits a link.
  No other host is contacted; redirects to other hosts are not followed by the allow-list check on the
  URL, and `git` is run with `protocol.allow=never` except `https`.
- Repository text is untrusted: it is never executed, rendered as HTML, or given tools. It can
  influence only the wording of a draft the owner reviews (prompt-injection exposure limited to
  that).
- Repository excerpts leave the machine only when the owner has chosen a remote AI service; the
  settings page already says so and the analyzer page repeats it.
- Errors never echo credentials (none exist) and never include local absolute paths beyond the
  temporary folder name.

## Consequences

- Results are as good as the repository's own documentation and manifests; unusual layouts may be
  detected as "unknown".
- Very large repositories are refused or truncated, and the report says so.
- Re-analysing a repository creates a new record (history is kept).

## Revisit when

Private repositories, other hosts (GitLab, Bitbucket), branch selection, or scheduled re-analysis are
wanted.
