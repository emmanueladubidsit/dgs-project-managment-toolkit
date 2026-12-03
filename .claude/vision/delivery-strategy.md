<!-- header -->
> **Purpose:** Remaining delivery plan (Phase 10), MVP acceptance criteria, testing, documentation and working rules.
> **Read when:** The router names it: release scope, acceptance criteria or brief-level working rules are in question.
> **Source:** `prompt.md` (pre-split) §9 intro, lines 1084–1089; `prompt.md` (pre-split) §9 Phase 10, lines 1262–1278; `prompt.md` (pre-split) §10–13 Acceptance, testing, documentation, working rules, lines 1279–1527 (moved verbatim).
<!-- /header -->

# 9. MVP IMPLEMENTATION ROADMAP

Implement incrementally in the following order.

The first objective is to produce a genuinely usable project and task management application.

## PHASE 10 — ADMINISTRATION, POLISH AND RELEASE

Implement:

- System health.
- Logs.
- Diagnostics.
- Database health.
- Configuration.
- Backup guidance.
- Error handling.
- Final usability improvements.
- End-to-end testing.
- Installation and operating documentation.

---

# 10. MVP ACCEPTANCE CRITERIA

The MVP is not complete simply because the interface looks finished.

The following must work.

### Project management
- I can create a project.
- I can edit and archive a project.
- Project data persists after restarting the application.
- I can view project status and progress.

### Task management
- I can create tasks and subtasks.
- I can associate tasks with projects, workstreams and milestones.
- I can set priority, status, dates and estimates.
- I can update progress.
- I can move tasks through the Kanban board.
- I can filter and search tasks.
- I can record task updates.
- I can identify blocked and overdue tasks.
- I can view task history.
- Changes persist in the database.

### Planning
- I can plan tasks for a day and week.
- I can view upcoming deadlines.
- I can reschedule unfinished tasks.
- I can track milestones.
- I can see progress against project objectives.

### Reporting
- I can generate a daily report.
- I can generate a weekly report.
- Reports reflect actual stored task and activity data.
- I can edit and copy reports.

### Knowledge
- I can create research and knowledge records.
- I can categorise them.
- I can associate them with projects.
- I can search for previously captured knowledge.
- I can create a reusable guide or template.

### General usability
- The application starts successfully.
- The database is persistent.
- The frontend communicates with the backend.
- Errors are handled appropriately.
- Empty states are useful.
- Navigation works.
- The application can be used without an AI API key.
- The application has been tested.

Do not claim an acceptance criterion has been met unless it has been verified.

---

# 11. TESTING AND QUALITY ASSURANCE

Testing is part of implementation, not a final activity.

Create:

### Backend tests
- API endpoint tests.
- Database tests.
- Model validation.
- Business logic.
- Task status transitions.
- Progress calculations.
- Task dependency behaviour.
- Reporting calculations.
- Error handling.

### Frontend tests
- Component behaviour.
- Forms.
- Navigation.
- Task interactions.
- Filtering.
- Status updates.
- Responsive layouts.

### End-to-end tests

Test a complete user journey:

1. Create a project.
2. Create a workstream.
3. Create a milestone.
4. Create tasks and subtasks.
5. Schedule tasks.
6. Update task status.
7. Record a daily update.
8. Generate a weekly report.
9. Create a research record.
10. Create a reusable knowledge item.
11. Restart the application.
12. Confirm that the records remain available.

Test important failure scenarios, not just successful workflows.

Document known defects and limitations.

---

# 12. DOCUMENTATION REQUIREMENTS

Maintain documentation throughout implementation.

At minimum:

- README.md
- docs/PRODUCT_REQUIREMENTS.md
- docs/ARCHITECTURE.md
- docs/DATABASE_DESIGN.md
- docs/API_DESIGN.md
- docs/DESIGN_SYSTEM.md
- docs/IMPLEMENTATION_ROADMAP.md
- docs/DEVELOPMENT_SETUP.md
- docs/USER_GUIDE.md
- docs/TESTING_STRATEGY.md
- docs/SECURITY_AND_PRIVACY.md
- docs/DECISIONS/

Keep documentation aligned with the actual implementation.

When architectural decisions change, update the relevant documentation.

Document setup instructions clearly enough that I can run the application without needing Claude to explain every step.

---

# 13. DEVELOPMENT WORKING RULES

These instructions are important.

### Work incrementally

Do not attempt to implement the entire application in one enormous operation.

Work in small, logically complete increments.

For each increment:

1. Explain what you intend to implement.
2. Identify the files and modules affected.
3. Implement the change.
4. Run relevant tests.
5. Check for regressions.
6. Update documentation.
7. Summarise what was completed.
8. Identify remaining work.

### Preserve user control

- Do not overwrite existing project files without understanding their purpose.
- Do not remove existing functionality without justification and approval.
- Do not make destructive database changes without appropriate safeguards.
- Do not commit secrets.
- Do not introduce unnecessary dependencies.
- Explain significant changes.
- Keep the codebase maintainable and understandable.

### Avoid overengineering

- Use a modular monolith.
- Avoid microservices.
- Avoid unnecessary abstractions.
- Avoid speculative features.
- Avoid building advanced AI agents before core workflows work.
- Do not create decorative features that do not perform real actions.
- Prefer simple, testable solutions.

### Efficient use of context and tokens

Use the existing documentation as the persistent project source of truth.

Do not repeatedly reread the entire repository when only a particular module is relevant.

Before starting a new implementation session:

1. Read the README.
2. Read the current implementation roadmap.
3. Review the relevant architecture and module documentation.
4. Inspect the files relevant to the task.
5. Identify the current implementation state.

After completing work, update the roadmap and record what has changed.

Do not spend unnecessary tokens repeating previous analysis.

If a requirement is unclear, identify it and ask a focused question where the answer materially affects the implementation.

Otherwise, make a sensible, documented assumption and continue.

---

# 14. EXPECTED FIRST ACTION

Do not start by coding random screens.

Begin by inspecting the current repository and environment.

Then:

1. Summarise what already exists.
2. Identify any existing implementation worth retaining.
3. Identify missing components.
4. Propose the MVP architecture.
5. Define the initial database schema.
6. Create the implementation roadmap.
7. Identify any major technical risks.
8. Confirm the development and execution approach.
9. Begin Phase 0 and Phase 1.

Do not spend excessive time producing documentation without delivering working software.

Once the architecture and initial design decisions are sufficiently clear, start implementing the application.

If the repository is empty, establish the project structure.

If a partially implemented application exists, build on it rather than replacing it.

---

# 15. FINAL PRODUCT EXPECTATION

The final MVP should allow me to open the application, create a real project, organise its work, create milestones, break down tasks, plan my week, track daily progress, record decisions, preserve knowledge and generate meaningful progress reports.

It should provide a solid foundation for the more advanced capabilities discussed in the product vision:

- Research intelligence.
- Reusable project methodologies.
- Technical playbooks.
- Starter kits.
- Claude Code activity capture.
- Voice transcription and writing.
- Context-aware AI assistance.
- Automated task suggestions.
- Advanced reporting.
- System administration.

These advanced capabilities must be introduced progressively without compromising the reliability of the core product.

**The immediate success measure is simple: I should be able to use this application every working day to manage my projects, know exactly what I need to do, understand what I have completed, track progress against milestones and see what remains before a project can be delivered.**

Build a real product, not just a visual prototype.
