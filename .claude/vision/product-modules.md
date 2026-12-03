<!-- header -->
> **Purpose:** The full module specification (Modules A–L).
> **Read when:** The router names it: you need the intended behaviour of a specific module. Read only the module you need.
> **Source:** `prompt.md` (pre-split) §4 Product modules, lines 76–795 (moved verbatim).
<!-- /header -->

# 4. PRODUCT MODULES

Design the application around the following modules. Distinguish between features required for the initial MVP and capabilities that should be introduced in later phases.

## MODULE A: PROJECT MANAGEMENT

This is the foundation of the application.

Users must be able to create, edit, archive and manage projects.

Each project should support:

- Project name.
- Project description.
- Problem statement.
- Project objectives.
- Target users.
- Business context.
- Scope and out-of-scope areas.
- Expected outcomes.
- Start date.
- Target completion date.
- Project status.
- Priority.
- Progress.
- Stakeholders or contacts, where applicable.
- Dependencies.
- Risks and assumptions.
- Technology stack.
- Repository location or URL.
- Project documentation location.
- Project notes.
- Associated knowledge and artefacts.

Support project lifecycle stages such as:

- Discovery.
- Research.
- Requirements.
- Design.
- Prototype.
- Approval.
- Development.
- Testing.
- Staging.
- Production.
- Maintenance.
- Archived.

These stages must be configurable and must not impose an unnecessarily rigid workflow.

A project overview should provide a useful summary of its status, milestones, tasks, upcoming deadlines, blockers, risks and recent activity.

## MODULE B: WORKSTREAMS, MILESTONES AND TASK MANAGEMENT

This is the highest-priority module.

Implement a proper hierarchical planning system:

Project → Workstream/Epic → Milestone → Task → Subtask.

Allow tasks to be associated with one or more relevant project entities without creating unnecessary duplication.

Typical workstreams include:

- Product and requirements.
- Research and discovery.
- UX/UI and design system.
- Frontend development.
- Backend/API development.
- Database and data architecture.
- AI and agent implementation.
- AI evaluation.
- Software testing and quality assurance.
- Security, privacy and governance.
- Integrations.
- Infrastructure and deployment.
- Documentation.
- Stakeholder engagement.
- Maintenance and operations.

Workstreams must be configurable because not every project needs every category.

### Task fields

Each task should support:

- Title.
- Detailed description.
- Project.
- Workstream or epic.
- Milestone.
- Parent task, where applicable.
- Status.
- Priority.
- Start date.
- Due date.
- Estimated effort.
- Actual effort, where available.
- Progress percentage.
- Dependencies.
- Acceptance criteria.
- Expected deliverables.
- Assignee (single-user initially, with future multi-user support considered).
- Labels and categories.
- Notes.
- Linked documents and knowledge.
- Creation date.
- Last updated date.
- Completion date.
- Activity history.

### Task statuses

Support:

- To Do.
- In Progress.
- Blocked.
- In Review.
- Completed.
- Cancelled.

Allow configuration of statuses in future.

Task status and percentage progress must be separate concepts.

A task can be In Progress at 40%, for example.

Support priority levels:

- Critical.
- High.
- Medium.
- Low.

### Task management functionality

Implement:

- Create, edit, delete and archive tasks.
- Create subtasks.
- Reorder tasks.
- Move tasks between statuses.
- Add dependencies.
- Identify blocked tasks.
- Add comments and updates.
- Link tasks to milestones and deliverables.
- Filter and search tasks.
- Sort by priority, deadline, status and project.
- Bulk update where appropriate.
- Track changes in task history.
- View overdue and upcoming tasks.
- View completed work.

Deleting important records should use confirmation and appropriate safeguards.

### Progress calculations

Project and milestone progress should be calculated transparently.

Do not calculate progress solely from the number of completed tasks if the tasks have significantly different importance.

Support weighted progress where appropriate, while clearly showing how it is calculated.

Do not automatically mark parent tasks, milestones or projects as complete simply because some child tasks have been updated.

Provide clear progress indicators and explanations.

## MODULE C: PROJECT PLANNING AND DAILY EXECUTION

The application must translate project goals into an actionable delivery plan.

Support three planning levels:

### Monthly planning

Show:

- Monthly objectives.
- Target milestones.
- Expected deliverables.
- Major dependencies.
- Risks.
- Planned versus actual progress.

### Weekly planning

Show:

- Weekly objectives.
- Tasks planned.
- Priority order.
- Expected outputs.
- Upcoming milestones.
- Dependencies.
- Carry-over tasks.
- Weekly progress.

### Daily planning

Provide a dedicated daily planner.

Show:

- Today's objectives.
- Tasks scheduled for today.
- Priorities.
- Estimated effort.
- Task deadlines.
- Time allocation, if available.
- Blockers.
- Tasks carried forward.
- Completed tasks.
- Unplanned work.

Allow tasks to be scheduled, rescheduled and moved between days.

The planner should respect available working hours and task estimates where those details have been supplied.

Do not invent working hours or assume every day is available for project work.

### Delivery planning

Allow a project target duration, for example two or three months.

Provide a planning workflow that can distribute tasks and milestones across the target period.

The application should identify:

- Dependencies.
- Potential bottlenecks.
- Unrealistic deadlines.
- Excessive workloads.
- Missing tasks.
- Milestones with no associated deliverables.
- Tasks without acceptance criteria.

AI-assisted planning may be introduced later, but deterministic scheduling and manual editing must work in the MVP.

## MODULE D: PROJECT DISCOVERY AND CONTEXT BUILDER

Create a guided project initiation workflow.

When starting a project, I should be able to provide an initial idea in natural language.

The application should help organise it into:

- Project overview.
- Problem statement.
- Business context.
- Target users.
- Objectives.
- User needs.
- Scope.
- Features.
- Functional requirements.
- Non-functional requirements.
- Technical constraints.
- Assumptions.
- Risks.
- Dependencies.
- Unknowns.
- Expected deliverables.

The workflow should help identify missing information and distinguish confirmed requirements from assumptions.

Allow the resulting project context to be edited and expanded.

Do not require every field to be completed before creating a project.

## MODULE E: IDEATION TO TASK GENERATION

Brainstorming and planning should be connected to actual project execution.

Allow me to capture ideas, discussions, research findings, meeting notes and decisions.

A future AI-assisted workflow should be able to:

1. Analyse the captured information.
2. Identify proposed actions.
3. Identify new requirements.
4. Identify potential deliverables.
5. Identify dependencies.
6. Suggest tasks and subtasks.
7. Recommend workstreams.
8. Associate tasks with milestones.
9. Suggest priority and effort estimates.
10. Identify missing acceptance criteria.

All AI-generated tasks must initially be suggestions or drafts.

I must be able to review, edit, approve, reject or defer them before they enter the official project backlog.

Never create duplicate tasks simply because the same subject appears in multiple conversations.

## MODULE F: KNOWLEDGE, RESEARCH AND DOCUMENTATION

Create a dedicated knowledge and research area.

The purpose is to preserve useful knowledge gained during project work so it can be reused in other projects.

Support these knowledge categories:

- Research.
- Troubleshooting guides.
- Technical runbooks.
- Methodologies.
- Playbooks.
- Technical standards.
- Design standards.
- Architecture patterns.
- Decisions.
- Lessons learned.
- Templates.
- Reusable components.
- Setup guides.
- Checklists.
- Project documentation.

### Research records

Each research record should support:

- Research title.
- Research question.
- Objective.
- Project association.
- Date.
- Researcher/source.
- Sources and references.
- Findings.
- Options investigated.
- Comparisons.
- Conclusions.
- Recommendations.
- Limitations.
- Outstanding questions.
- Related decisions.
- Related artefacts.
- Reuse suitability.
- Verification status.

For example, preserve research into combining different design systems, including how colours, typography, spacing, buttons, forms and other components were standardised.

### Troubleshooting and technical guides

Capture problems and their solutions in a repeatable format:

- Problem.
- Symptoms.
- Environment.
- Root cause.
- Investigation steps.
- Commands and tools used.
- Resolution steps.
- Verification.
- Prevention.
- Limitations.
- Related code changes.
- Related project.
- Related Claude session.
- Sources and references.

The goal is to allow me to follow a guide later without needing Claude.

### Knowledge verification

Distinguish clearly between:

- Verified and tested.
- Verified against official documentation.
- Successfully applied in a project.
- Research findings not yet implemented.
- AI-generated suggestions awaiting review.
- Outdated or superseded information.

Never present an unverified AI-generated answer as established fact.

## MODULE G: REUSABLE METHODOLOGIES, PLAYBOOKS AND STARTER KITS

This is a core product capability.

Create a global library of reusable methodologies and artefacts, separate from individual project records.

A methodology should define:

- Purpose.
- When to use it.
- Prerequisites.
- Stages.
- Activities.
- Instructions.
- Expected outputs.
- Required artefacts.
- Validation criteria.
- Tools.
- Relevant templates.
- Dependencies.
- Common risks.
- Completion criteria.

Initial methodology examples:

1. Starting a new software project.
2. Assessing an existing codebase.
3. Conducting domain and technical research.
4. Performing an architecture assessment.
5. Designing a future-state architecture.
6. Creating a design system.
7. Building a clickable prototype.
8. Developing an AI application.
9. Developing an agentic AI system.
10. Conducting AI evaluation.
11. Conducting software testing.
12. Preparing a deployment.
13. Troubleshooting production issues.

### Existing-codebase assessment methodology

Include a reusable workflow covering:

- Project discovery.
- Domain research.
- Repository inspection.
- Existing documentation review.
- Dependency analysis.
- Current-state architecture.
- Backend review.
- Frontend review.
- Database review.
- API review.
- Code quality.
- Security and privacy.
- Testing.
- Performance and reliability.
- Technical debt.
- Gap analysis.
- Risk assessment.
- Options analysis.
- Proposed architecture.
- Implementation roadmap.

### Artefact plans

Methodologies should define their expected deliverables.

Examples:

- Project brief.
- Research report.
- Codebase assessment.
- Current-state architecture.
- Proposed architecture.
- High-level architecture diagram.
- Detailed architecture diagram.
- Deployment architecture.
- Data architecture.
- Security architecture.
- Architecture decision records.
- Technical requirements.
- Technology stack assessment.
- Design system specification.
- Prototype.
- Testing strategy.
- AI evaluation strategy.
- Risk register.
- Delivery roadmap.
- Stakeholder presentation.

Classify deliverables as mandatory, recommended, optional or not applicable.

### Reuse across projects

Allow a user to:

- Browse global methodologies.
- Search existing knowledge.
- Reuse a complete methodology.
- Reuse individual steps.
- Reuse templates.
- Reuse technical artefacts.
- Create a starter kit.
- Adapt a methodology for a particular project.
- Record which previous project an artefact originated from.
- Track where it has subsequently been reused.

Do not blindly copy project-specific assumptions or confidential information into another project.

Preserve provenance, version history, limitations and verification status.

## MODULE H: PROJECT DOCUMENTS AND ARTEFACT LIBRARY

Provide a project document area.

Support:

- Project briefs.
- Requirements.
- Architecture documents.
- Architecture decision records.
- Design documents.
- Diagrams.
- Research.
- Reports.
- Prototypes.
- Technical specifications.
- Testing documentation.
- Release notes.
- Meeting notes.
- Presentations.

Support references to files stored in existing project directories.

Prefer indexing or linking to original files instead of duplicating them unnecessarily.

Allow users to register multiple project directories.

Do not move, delete, overwrite or modify existing project files without explicit approval.

Provide appropriate path validation and access safeguards.

For the MVP, prioritise document metadata, categorisation, linking and basic text content.

Advanced document preview and editing can be added later.

## MODULE I: CLAUDE CODE ACTIVITY CAPTURE

Design an optional integration with Claude Code.

Investigate the actual supported Claude Code session, hook and local data mechanisms before implementing this integration.

Do not invent unsupported APIs or assume access to information that is not available.

The intended functionality is to capture relevant development activity, including where supported:

- Project association.
- Session identifier.
- Start and end times.
- Session summaries.
- Files changed.
- Commands or tools used.
- Issues investigated.
- Decisions made.
- Tasks worked on.
- Errors and resolutions.
- Relevant outputs.

The application should be able to identify potential task updates and knowledge worth preserving.

For example, when Claude resolves a technical problem, the application may suggest creating a troubleshooting guide.

When Claude completes work related to an existing task, it may suggest updating the task.

All important task status changes and knowledge publication must require review and approval.

Privacy requirements:

- Do not capture full raw transcripts by default.
- Allow configuration of capture behaviour.
- Avoid collecting secrets, tokens and credentials.
- Do not expose sensitive source code or environment variables unnecessarily.
- Make the integration optional.
- The application must remain functional when Claude Code is unavailable.

Do not make this integration a blocker for the first working MVP.

## MODULE J: VOICE AND WRITING WORKSPACE

Create an architecture for voice-assisted productivity.

Planned capabilities include:

- Record.
- Pause.
- Resume.
- Stop.
- Playback.
- Transcribe.
- Edit transcript.
- Clean grammar.
- Remove unnecessary filler words.
- Improve structure.
- Preserve original meaning.

Support output types:

- Clean transcript.
- Professional rewrite.
- Concise summary.
- Bullet summary.
- Structured notes.
- Daily update.
- Weekly update.
- Requirements.
- Task breakdown.
- Meeting notes.
- Research notes.
- Email draft.
- Brainstorming record.

Use British English by default.

### Context-aware writing

Allow me to paste an email and select the relevant project.

I should be able to provide instructions by typing or speaking.

The application may use relevant project context to draft an appropriate response.

Show the context and sources used where possible.

Never invent commitments, project status, decisions or factual claims.

Never automatically send emails.

### Voice-to-task functionality

Allow spoken updates to be converted into suggested tasks, task updates, blockers and decisions.

All changes must be reviewed before being committed.

### Speech recognition architecture

Use a provider abstraction.

Investigate local speech-to-text options, such as Whisper-based solutions, and optional cloud providers.

Core application functionality must not depend on a paid transcription service.

Recording retention must be configurable, with deletion controls.

Do not store recordings unnecessarily.

Voice functionality may be phased into the MVP after core project and task management is working.

## MODULE K: REPORTING AND INSIGHTS

Provide reporting at daily, weekly, monthly and project levels.

### Daily report

Include:

- Work completed.
- Tasks updated.
- Progress.
- Decisions.
- Blockers.
- Research conducted.
- Artefacts produced.
- Next steps.

### Weekly report

Include:

- Achievements.
- Milestones progressed.
- Tasks completed.
- Tasks outstanding.
- Blockers.
- Risks.
- Decisions.
- Upcoming priorities.
- Planned versus actual progress.

### Monthly and project reporting

Include:

- Overall progress.
- Milestones.
- Deliverables.
- Schedule changes.
- Risks.
- Scope changes.
- Outstanding work.
- Lessons learned.

Support both stakeholder-friendly and technical reporting formats.

Reports should be generated from stored application data and remain editable.

Allow copying and exporting reports.

Do not invent progress or achievements.

Clearly distinguish planned work from completed work.

## MODULE L: ADMINISTRATION AND SYSTEM HEALTH

Provide a separate administration area.

Ordinary project users should not be exposed to technical administration functionality.

The admin area should eventually include:

- System health.
- Application version.
- Database status.
- Storage status.
- Integration status.
- Error logs.
- Diagnostic information.
- Activity and system observability.
- Backup and restore controls.
- Configuration.
- System settings.
- Troubleshooting.

For a single-user MVP, keep the administration experience simple.

Design role and permission boundaries so a future multi-user version can separate system administrators from ordinary project users.

Do not build a complex enterprise identity and access management system now.

---
