# ADR 0019 — Evaluation methodology adopted from harness-eval

- **Status:** Accepted · 5 December 2026 · owner chose adoptions A, B, C and D and approved one throwaway run of the tool
- **Implementation:** Increments C and A implemented 5 December 2026 (awaiting owner acceptance); B and D not started
- **Builds on:** ADR 0013–0015 (analyzer, code map, local review), ADR 0012 (layered Claude configuration)
- **Numbering:** 0018 stays reserved for PDF and PowerPoint output (ADR 0017).

## Context

`redhat-community-ai-tools/harness-eval` (Apache-2.0, v8.1.0) is a deterministic checker for the configuration
AI coding agents run with: instruction files, skills, commands, hooks, MCP configs and agent definitions. It
was read on the web on 3 December/5 December 2026 for its published methodology; none of its files or code were
kept. Its method is relevant to three things here: our repository review (ADR 0015), our own layered `.claude/`
setup (ADR 0012), and the quality of the review rules themselves.

**One throwaway run (owner-approved)** was made against this repository in a temporary environment outside the
project (installed from PyPI, default deterministic checks only, no LLM, no CVE lookup, directory deleted
afterwards). Results at commit `813b297`: gate — no gating findings; autonomy — **PASS** (16 of 48 selected rules
applicable; no hooks, MCP or command components exist); security — 43 components, 0 errors, 0 warnings (YARA
skipped, not installed); lint — 14 components, about 5,300 tokens (always-loaded 46 %, on-demand 54 %), **3
warnings**: `agent/constraint-body-match` on `docs-updater`, `implementer` (body says "do not commit") and
`test-runner` (body says "do not write files"), because the constraint is stated in prose but not enforced by a
`disallowedTools` entry; and 1 hint that the `session-end-report` skill description lacks "use when" phrasing.
These are real, low-severity findings and are handled by adoption C.

## Decision

### A. Review semantics (extends ADR 0015)

1. Every rule declares **effect** — `defect` (something is broken), `policy` (a fact needing a trust decision),
   `signal` (a heuristic match), `advice` (quality only) — and **tier** — `gating` (decidable, or measured
   precision at least 97 % on the corpus in D), `provisional`, `advisory`. Signal and advice rules are always
   advisory. Existing severity and confidence stay; effect and tier are added, not substituted.
2. A **verdict** is computed from findings by rule: **FAIL** (any open gating defect), **REVIEW_REQUIRED** (open
   policy facts or provisional defects), **PASS** otherwise. There is still **no single score** (ADR 0015 §3).
3. **Accept or waive** a finding with a mandatory reason, owner and date; waived findings stay visible as
   *waived*. **Defects cannot be waived.** An in-repo suppression comment is not supported (we never modify the
   reviewed repository).
4. **Re-review comparison:** two reviews of the same repository are compared by a stable finding key (rule id,
   normalised path, symbol) into *new / fixed / still open / waived*. Review documents (ADR 0015 §8) gain a
   "Changes since the previous review" section when one exists.
5. Additive migration (finding state table keyed by repository identity); existing reviews keep working.

### B. AI-agent setup review (a fifth review category)

For an analysed or reviewed repository, detect agent tooling (Claude Code, Cursor, Windsurf, Cline, Copilot,
Gemini CLI, Codex CLI, `AGENTS.md`) and evaluate its configuration with deterministic rules, using one graph of
components so rules can span files. Initial rules (each with effect and tier): instruction files present and
within a token budget; skill and agent frontmatter keys valid (misspelt keys flagged); descriptions with
activation context; referenced files and scripts exist; hooks point to existing scripts; permission wildcards
(`Bash(*)`) and disabled prompts; secrets or credentials in configs and `.env` committed; floating `:latest`
images; MCP servers unpinned or with plaintext secrets; prompt-injection phrases in instruction files; and the
cross-file checks "permission deny contradicts instruction file" and "constraint stated in prose but not
enforced". Files are read, never executed. Resource limits mirror ours (ADR 0014 caps) and are reported when hit.

### C. Self-check of this workspace and `make doctor`

1. A permanent script `scripts/check_workspace.py` (run by `make check`, with tests) replaces the one-off checks
   used for ADR 0012: relative links resolve; the router's rows point to existing documents, skills and agents;
   agent and skill frontmatter keys are valid; always-loaded size stays under a budget (currently 8 KB for
   `.claude/CLAUDE.md`); skill descriptions have activation context.
2. **Docs-versus-reality drift:** ADR status/implementation lines consistent with the roadmap; ADR numbers
   unique and contiguous; latest roadmap entry not older than the latest migration; documented test counts and
   the migration head match reality (reported as warnings with the real value, never auto-edited).
3. **Enforced constraints for our agents:** add `disallowedTools` entries to `docs-updater`, `implementer` and
   `test-runner` where the tool allows the constraint to be enforced (for example `Bash(git commit:*)`), and
   state plainly where it cannot be. This is an owner-visible change to `.claude/agents/*.md`.
4. `make doctor`: database reachable and migrations at head, API and web ports as configured (3010/8010/5433),
   AI configuration present (key presence only, never the value), Docker containers running, backup folder
   present and recent. Read-only; exit non-zero on a failure.
5. A deterministic **"needs owner approval?"** classifier over a git diff, mirroring the "seek approval before…"
   list in `.claude/CLAUDE.md`: new dependencies, migrations, changes under auth/security paths, removed files or
   routes, `.claude/` governance changes. It reports reasons; it never blocks and never approves.

### D. Rule quality

1. A small **labelled fixture corpus** (synthetic repositories committed under `backend/tests/` fixtures, no
   third-party code) with expected findings per rule. A test computes precision and recall per rule and fails
   when a `gating` rule drops below its threshold or a rule has no fixture.
2. `docs/REPO_REVIEW_RULES.md` is **generated from the rule registry** (`scripts/gen_rules_reference.py`) with a
   test that fails when the committed file is stale, covering the rules in A and B.

## Security and privacy implications

- No new runtime dependency is required; the throwaway tool run installed nothing into the project and its
  environment was deleted. The tool's own LLM review and CVE lookup were not used.
- All new checks read files only; nothing from a reviewed repository is executed. Waivers store a reason and a
  date, not source code. The "needs owner approval" check reads the diff locally.
- Accepting or waiving findings is an owner decision recorded locally; defects cannot be waived, so a waiver
  cannot hide a broken or unsafe configuration.

## Consequences

- Reviews become comparable over time and the verdict is explainable, at the cost of more rule metadata to keep
  correct (hence D).
- Rule precision is only as good as the fixture corpus; the corpus is synthetic, so real-world precision is
  unknown until the owner reviews real findings.
- The agent setup rules cover the tools listed; others are reported as "detected, not evaluated".

## Delivery order

C first (smallest, immediate value, fixes the three warnings), then A, then B, then D (D also gates new rules from
A and B). Each increment is tested and recorded in the roadmap before the next starts. Work starts after slice 2c
of ADR 0017 is finished so the two do not collide on shared files and the test database.

## Addendum — Claude plugin marketplace review (5 December 2026)

`redhat-community-ai-tools/claude-plugins` (MIT, 15 plugins; only its README page was read, no code) was reviewed
for integrations. Owner accepted the recommendations: (1) extend **B** to detect `.claude-plugin/`,
`plugin-schema.json` and MCP configs in analysed repositories and apply the same rules (unpinned servers,
plaintext secrets, prompt-injection phrases), taking the idea from its `skill-scanner` plugin; (2) later,
package this workspace's skills and agents as a plugin for reuse; (3) an MCP server exposing the workspace
read-only would need its own ADR and approval first; (4) none of the Red Hat-specific plugins are installed.

## Revisit when

An LLM rubric review is wanted (opt-in, as in harness-eval), vulnerability lookups (OSV) are approved, a CI
integration or pre-commit hook for the workspace check is wanted, or more agent tools need coverage.
