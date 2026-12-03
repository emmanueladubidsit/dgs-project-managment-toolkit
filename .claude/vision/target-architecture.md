<!-- header -->
> **Purpose:** Target UX, technical architecture, data model, and security/privacy intent.
> **Read when:** The router names it: design-system, architecture, data model or privacy intent is unclear.
> **Source:** `prompt.md` (pre-split) §5–8 UX and interface; architecture; data model; security, lines 796–1083 (moved verbatim).
<!-- /header -->

# 5. USER EXPERIENCE AND INTERFACE DESIGN

The application should feel like a professional productivity and engineering workspace.

Use a clear, modern, consistent interface.

Take inspiration from the usability of Jira, Linear and Notion, but do not copy their interfaces.

Apply GOV.UK-style design principles where useful:

- Clarity.
- Accessibility.
- Consistency.
- Readability.
- Strong information hierarchy.
- Predictable navigation.
- Clear error messages.
- Visible system status.

Do not make the application look like a government website.

### Main navigation

Use a persistent sidebar with the following sections:

1. Dashboard.
2. Projects.
3. My Tasks.
4. Planner.
5. Milestones.
6. Knowledge & Research.
7. Methodologies & Playbooks.
8. Documents & Artefacts.
9. Voice & Writing.
10. Reports.
11. Administration.

The navigation should be organised so the main project delivery workflow is immediately accessible.

Some modules may be introduced progressively, but their placement and relationship should be considered in the design.

### Dashboard

The dashboard should show:

- Welcome and date.
- Overall project overview.
- Active projects.
- Tasks due today.
- Overdue tasks.
- Upcoming deadlines.
- Current milestones.
- Blocked tasks.
- Recent activity.
- Weekly progress.
- Quick actions.

Quick actions should include:

- New project.
- New task.
- Add daily update.
- Capture research.
- Create knowledge item.
- Start a planning session.

### Project workspace

Each project should have a dedicated workspace with sections such as:

- Overview.
- Backlog.
- Milestones.
- Planner.
- Research.
- Documents.
- Architecture.
- Decisions.
- Activity.
- Reports.

Use contextual navigation where appropriate.

### Task views

Provide:

- Kanban board.
- Task list.
- Daily planner.
- Weekly planner.
- Calendar or timeline view.

All views must be connected to the same underlying task records.

Do not build decorative or disconnected mock interfaces.

### Design system

Establish reusable design tokens and components.

Define:

- Colour palette.
- Typography.
- Spacing.
- Layout.
- Buttons.
- Inputs.
- Selectors.
- Cards.
- Tables.
- Badges.
- Dialogues.
- Navigation.
- Empty states.
- Loading states.
- Error states.

Use consistent button variants, interaction states, contrast and accessibility.

The design system should be documented so it can be reused in future projects.

---

# 6. RECOMMENDED TECHNICAL ARCHITECTURE

Use a modular monolith for the MVP.

Do not introduce microservices unless there is a clear and justified requirement.

Recommended stack:

### Frontend
- Next.js.
- TypeScript.
- Tailwind CSS.
- shadcn/ui.
- Reusable React components.

### Backend
- Python.
- FastAPI.
- Pydantic.
- REST API.
- OpenAPI documentation.

### Database
- PostgreSQL.
- SQLAlchemy.
- Alembic migrations.

### Testing
- Pytest.
- Frontend component tests.
- Playwright for end-to-end testing.

### Local infrastructure
- Docker Compose where available.
- Persistent database volumes.
- Environment-based configuration.

If Docker Desktop is unavailable, document a practical alternative for running the application and its dependencies locally.

Do not make the ability to install Docker Desktop a prerequisite for understanding or developing the application.

### Architecture principles

- Clear separation of frontend and backend.
- Modular backend services.
- Clear API contracts.
- Database migrations.
- Structured logging.
- Consistent error handling.
- Input validation.
- Environment-based configuration.
- Reusable UI components.
- Dependency management.
- Automated tests.
- Clear documentation.

Keep AI provider integrations behind interfaces so that different models or local AI services can be introduced later.

The core application must continue to work without AI services.

---

# 7. CORE DATA MODEL

Design a sensible relational data model.

At minimum, consider these entities:

- Project.
- ProjectStage.
- Workstream.
- Milestone.
- Task.
- Subtask relationship.
- TaskDependency.
- TaskComment.
- TaskActivity.
- DailyPlan.
- WeeklyPlan.
- WorkLog.
- ProjectUpdate.
- ResearchRecord.
- KnowledgeItem.
- Methodology.
- MethodologyVersion.
- MethodologyStage.
- MethodologyActivity.
- DeliverableDefinition.
- Artefact.
- Template.
- Playbook.
- StarterKit.
- DecisionRecord.
- EvidenceReference.
- ProjectDocument.
- ClaudeSession.
- VoiceNote.
- Transcript.
- Report.
- SystemSetting.
- AuditEvent.

Do not implement every advanced entity immediately.

Create the initial schema around the MVP workflows and extend it as the relevant modules are implemented.

Important relationships must be designed carefully.

For example:

- A project contains workstreams, milestones and tasks.
- Tasks may depend on other tasks.
- Tasks can be linked to research, knowledge and documents.
- A methodology contains stages and activities.
- A methodology can define expected deliverables.
- A project can adopt a methodology.
- An artefact can originate from one project and be reused by others.
- A knowledge item can be associated with multiple projects.
- Decisions should link to their supporting evidence and relevant artefacts.

Include appropriate identifiers, timestamps, validation, constraints and indexes.

Support versioning for reusable knowledge and methodologies.

Avoid unnecessary database complexity.

---

# 8. SECURITY, PRIVACY AND GOVERNANCE

Apply security and privacy principles from the beginning.

Consider:

- Input validation.
- Secure configuration.
- Secrets management.
- SQL injection prevention.
- Cross-site scripting protection.
- Appropriate access controls.
- File path validation.
- Safe file handling.
- Dependency vulnerability checks.
- Error handling that does not expose secrets.
- Safe logging.
- Backup and recovery.
- Data retention.
- Local data privacy.

Do not store API keys or passwords in source code.

Use environment variables and provide an example environment file without real credentials.

Do not commit .env files, database dumps, recordings or confidential project documents to GitHub.

Treat research and AI-generated content as untrusted until reviewed.

Provide explicit confirmation before destructive operations.

The application is initially single-user and local-first. Do not implement unnecessary enterprise infrastructure.

---
