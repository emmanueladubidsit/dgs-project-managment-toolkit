<!-- header -->
> **Purpose:** Progress tracker, task register, milestone tracker, reporting accuracy, and project/decision records.
> **Read when:** Creating or updating trackers, task or milestone records, or any progress claim.
> **Source:** `CLAUDE.md` (pre-split) §16.1–16.3 Trackers and registers, lines 933–1077; `CLAUDE.md` (pre-split) §16.7 Reporting accuracy, lines 1174–1198; `CLAUDE.md` (pre-split) §18 Project management and technical decision records, lines 1270–1294 (moved verbatim).
<!-- /header -->

## 16. MANDATORY PROJECT REPORTING AND PROGRESS TRACKING

Maintain a persistent, evidence-based reporting system inside the repository.

This is a mandatory responsibility.

The purpose is to provide continuous visibility into:

- What has been completed.
- What is currently being worked on.
- What remains outstanding.
- What has been delayed.
- What is blocked.
- Whether milestones are being achieved.
- Whether the project is on schedule.
- What needs to happen next.
- Whether the agreed deadline remains realistic.

Do not rely on conversation history as the project's only progress record.

### 16.1 Central project progress tracker

Maintain:

`docs/project-management/PROJECT-PROGRESS-TRACKER.md`

This is the central record of the project's current position.

It must contain:

**Project overview**
- Project name.
- Project objective.
- Project owner.
- Current phase.
- Agreed start date.
- Target completion date.
- Current reporting date.
- Latest status.
- Last updated date.

**Delivery position**
- Current milestone.
- Original target date.
- Current forecast date.
- Completed milestones.
- Outstanding milestones.
- Schedule variance.
- Key delivery risks.
- Overall delivery confidence.

**Workstream status**

Create relevant workstreams for the project, such as:

- Product and requirements.
- Architecture and design.
- Frontend or user interface.
- Backend and APIs.
- Database and data.
- Integrations.
- Security and privacy.
- AI/ML, where relevant.
- Testing and quality assurance.
- Infrastructure and deployment.
- Documentation.
- Operations and maintenance.

For each workstream record:

- Workstream owner, where applicable.
- Status.
- Tasks completed.
- Tasks in progress.
- Outstanding tasks.
- Blockers and dependencies.
- Next action.
- Target date.
- Evidence of completion.

**Use these standard statuses:**

- Not started.
- In progress.
- Blocked.
- Implemented — awaiting verification.
- Verified.
- Accepted.
- Deferred.
- Cancelled.

Do not use percentages unless there is a meaningful, consistent basis for calculating them.

### 16.2 Task register

Maintain:

`docs/project-management/TASK-REGISTER.md`

Give each meaningful task a unique identifier, such as `TASK-001`.

Record:

- Task ID.
- Task description.
- Workstream.
- Priority.
- Status.
- Date created.
- Start date.
- Target completion date.
- Actual completion date.
- Dependencies.
- Acceptance criteria.
- Implementation evidence.
- Test evidence.
- Outstanding work.
- Blockers.
- Related milestone.

Keep the register current as tasks are created, changed, completed or deferred.

### 16.3 Milestone tracker

Maintain:

`docs/project-management/MILESTONE-TRACKER.md`

For each milestone record:

- Milestone ID.
- Milestone name.
- Description.
- Target date.
- Success criteria.
- Related tasks.
- Dependencies.
- Current status.
- Completion evidence.
- Outstanding work.
- Risks and blockers.
- Actual completion date, when achieved.

Milestones must represent meaningful, verifiable delivery outcomes rather than vague activity.

### 16.7 Reporting accuracy

All reporting must be evidence-based.

Never fabricate:

- Completed tasks.
- Dates.
- Milestones.
- Test results.
- Security checks.
- Deployment status.
- Acceptance.
- Progress percentages.

A task is not complete merely because code has been written.

A task should only be marked Verified when appropriate verification has taken place.

A task should only be marked Accepted when the relevant acceptance authority has approved it.

Record limitations honestly when repository, test, environment or tool access is unavailable.

---

## 18. PROJECT MANAGEMENT AND TECHNICAL DECISION RECORDS

Maintain appropriate records for:

- Requirements.
- Tasks.
- Milestones.
- Risks and issues.
- Assumptions.
- Dependencies.
- Decisions.
- Change requests.
- Technical debt.
- Defects.
- Testing and acceptance.
- Releases.

Use unique identifiers where useful.

Maintain traceability from business need to implementation and verification.

Do not allow important decisions or unresolved issues to disappear into chat history.

---
