<!-- header -->
> **Purpose:** Archive: delivery phases 0–9 of the original brief, recorded as done in the implementation roadmap.
> **Read when:** Only when the original wording of a completed phase is needed.
> **Source:** `prompt.md` (pre-split) §9 Phases 0–9, lines 1090–1261 (moved verbatim).
<!-- /header -->

## PHASE 0 — INSPECTION AND TECHNICAL FOUNDATION

Before implementation:

1. Inspect the current repository.
2. Understand the existing files and architecture.
3. Identify existing code that can be reused.
4. Identify the current development environment and constraints.
5. Check available runtimes and dependencies.
6. Determine whether the repository already contains a working application.
7. Identify risks and missing prerequisites.

Do not overwrite existing work.

Create or update:

- Product requirements document.
- Technical architecture document.
- Database design.
- API design.
- Project structure.
- Implementation roadmap.
- Development setup guide.

Explain significant architecture decisions and their trade-offs.

## PHASE 1 — DESIGN SYSTEM AND APPLICATION SHELL

Implement:

- Application layout.
- Sidebar navigation.
- Header.
- Dashboard shell.
- Design tokens.
- Reusable components.
- Responsive layout.
- Empty states.
- Error and loading states.

The application must have a consistent design system from the beginning.

## PHASE 2 — PROJECT MANAGEMENT

Implement:

- Project creation.
- Project editing.
- Project details.
- Project lifecycle status.
- Project overview.
- Project search and filtering.
- Project archive.
- Project-specific workspace.

Verify that projects persist in PostgreSQL.

## PHASE 3 — TASKS, MILESTONES AND WORKSTREAMS

This is the most important delivery phase.

Implement:

- Workstreams.
- Milestones.
- Tasks.
- Subtasks.
- Dependencies.
- Priorities.
- Statuses.
- Progress.
- Estimates.
- Due dates.
- Acceptance criteria.
- Task comments.
- Task activity history.
- Kanban board.
- Task list.
- Search and filters.

Ensure that all views use the same persistent task data.

Test all create, read, update and delete workflows.

## PHASE 4 — DAILY AND WEEKLY PLANNING

Implement:

- Daily planner.
- Weekly planner.
- Monthly overview.
- Task scheduling.
- Rescheduling.
- Carry-over tasks.
- Workload visibility.
- Upcoming deadlines.

Ensure that task updates are reflected in planning views.

## PHASE 5 — PROJECT ACTIVITY AND REPORTING

Implement:

- Daily work logs.
- Project updates.
- Daily reports.
- Weekly reports.
- Project progress summaries.
- Planned versus actual tracking.
- Editable report outputs.

Reports must be based on real application data.

## PHASE 6 — KNOWLEDGE AND RESEARCH

Implement:

- Research records.
- Knowledge items.
- Troubleshooting guides.
- Technical documentation.
- Decisions.
- Lessons learned.
- Source references.
- Project associations.
- Global search.
- Knowledge categorisation.

Ensure knowledge can be associated with multiple projects where appropriate.

## PHASE 7 — METHODOLOGIES AND REUSABLE ARTEFACTS

Implement the foundations for:

- Methodology library.
- Methodology stages.
- Activity instructions.
- Deliverable definitions.
- Reusable templates.
- Playbooks.
- Starter kits.
- Knowledge promotion.
- Reuse across projects.
- Version history.

Prioritise a functional methodology workflow over an elaborate AI-generated workflow.

## PHASE 8 — AI-ASSISTED PRODUCTIVITY

Introduce provider-independent AI capabilities:

- Brainstorming to task suggestions.
- Requirements structuring.
- Research summarisation.
- Task breakdown.
- Planning assistance.
- Knowledge extraction.
- Daily update summarisation.
- Context-aware writing.

All AI-generated changes must be reviewable.

The application must remain usable if AI is disabled.

## PHASE 9 — VOICE AND CLAUDE CODE INTEGRATION

Implement the voice and Claude Code capabilities after the core product is stable.

Use verified integration mechanisms.

Keep integrations optional.
