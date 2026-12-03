# ADR 0012 — Claude configuration split into layers

- **Status:** Accepted · 2 December 2026 · owner approved the layout and defaults in conversation

## Context

`CLAUDE.md` had grown to 49,908 bytes (the project block plus the whole Master Standard, §1–21 and
Appendices A–H, duplicated in `standard_prompt.md`) and loaded in full every session. The 39 KB
product brief (`prompt.md`) sat beside it. A small task therefore paid for the whole standard and
risked re-reading the whole vision.

## Decision

Everything lives under `.claude/`; only `.claude/CLAUDE.md` is always loaded. All other files are read
only when `.claude/ROUTER.md` names them for the task type.

1. **Permanent instructions** — `CLAUDE.md` (project block, §1 role and principles, §19 working with
   the owner, final principle, a routing pointer). No `@` imports.
2. **Task router** — `ROUTER.md`: one row per task type (Read / Skill / Agent / Implement / Verify).
3. **Vision** — `vision/` (purpose, modules, target architecture, delivery strategy). The modules
   (brief §4, ~17 KB) are a separate file from the purpose so a task reads only what it needs.
4. **Agents** — `agents/*.md`: `code-assessor`, `security-reviewer` (read-only), `test-runner`
   (runs and reports), `docs-updater`, `implementer`. Models are `sonnet` or `haiku`, never Opus.
5. **Skills** — `skills/<name>/SKILL.md` for Appendices A, C–H, with trigger-style descriptions.
6. **Processes** — `processes/` and `processes/playbooks/`.
7. **Governance** — `governance/` (change control, engineering standards, security, testing, source
   control, records, documentation, definition of done).

Text was **moved verbatim by line range**, not reworded. Each moved file carries a header (purpose,
read-when, source). Byte-identical copies of the pre-split `CLAUDE.md`, `prompt.md` and
`standard_prompt.md` are in `.claude/history/archive/*.pre-split`. Brief phases 0–9 (done per the
roadmap) are archived in `history/archive/done-phases-0-9.md`. Root `CLAUDE.md`, `prompt.md` and the
duplicate `standard_prompt.md` were removed from the root; README and
`docs/PRODUCT_REQUIREMENTS.md` links were updated.

Only authored (not moved) text: `ROUTER.md`, `agents/`, the index READMEs,
`playbooks/implement-change.md`, this ADR, and the allow-listed edits in `CLAUDE.md` (line 3 path
change and the "Task routing" block).

## Mapping (line numbers refer to the pre-split files)

| Source | Destination |
| --- | --- |
| CLAUDE.md 1–29, 31–71, 1295–1354, 1644–1656 | `CLAUDE.md` |
| §2–3 (72–188) | `processes/discovery.md` |
| §4–5 (189–301) | `governance/engineering-standards.md` |
| §6–7 (302–503) | `governance/security.md` |
| §8 (504–527) / §9 (528–557) | `processes/playbooks/data-and-migrations.md` / `ui-change.md` |
| §10–11 (558–680) | `governance/testing.md` |
| §12 (681–732) / §13 (733–768) | `governance/change-control.md` / `source-control.md` |
| §14 (769–798) | `processes/playbooks/deploy.md` |
| §15 (799–932) | `governance/documentation.md` |
| §16.1–16.3 (933–1077), §16.7 (1174–1198), §18 (1270–1294) | `governance/records.md` |
| §16.4–16.6 (1078–1173) | `processes/playbooks/session-report.md` |
| §17 (1199–1269) | `processes/planning.md` |
| §20 (1355–1394) | `governance/definition-of-done.md` |
| §21 (1395–1480) | `processes/initial-execution.md` |
| Appendix A / B / C | `skills/assess-project` / `playbooks/development-task.md` / `skills/explain-capability` |
| Appendix D / E / F / G / H | `skills/session-end-report` / `periodic-review` / `security-review` / `release-readiness` / `status-update` |
| prompt.md 1–75 | `vision/product-purpose.md` |
| prompt.md 76–795 | `vision/product-modules.md` |
| prompt.md 796–1083 | `vision/target-architecture.md` |
| prompt.md 1084–1089, 1262–1527 | `vision/delivery-strategy.md` |
| prompt.md 1090–1261 (Phases 0–9) | `history/archive/done-phases-0-9.md` |

## Consequences

- Always-loaded instructions fall from 49,908 B to about 8 KB.
- Skill and agent front matter is read each session; the bodies load on demand.
- A rule now has exactly one home; a change must be made there, not in a copy.
- Loading behaviour (agent model fields, skill triggering) depends on the Claude Code runtime and
  was checked structurally only.

## Revisit when

A moved file grows large again, a router row is routinely ignored, or the standard changes upstream.
