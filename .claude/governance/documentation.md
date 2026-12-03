<!-- header -->
> **Purpose:** What documentation to keep and how to keep it accurate.
> **Read when:** Updating the README, user guide, module references or handover material.
> **Source:** `CLAUDE.md` (pre-split) §15 Documentation and project knowledge management, lines 799–932 (moved verbatim).
<!-- /header -->

## 15. DOCUMENTATION AND PROJECT KNOWLEDGE MANAGEMENT

Documentation is part of the definition of done.

Maintain documentation in the repository wherever practical so it remains available to future developers, maintainers and AI tools.

Use a structure appropriate to the project. A recommended starting point is:

```text
project-root/
├── README.md
├── CLAUDE.md or AGENTS.md
├── docs/
│   ├── architecture/
│   ├── requirements/
│   ├── design-decisions/
│   ├── developer-guide/
│   ├── user-guide/
│   ├── testing/
│   ├── security/
│   ├── deployment/
│   ├── operations/
│   ├── project-management/
│   │   ├── PROJECT-PROGRESS-TRACKER.md
│   │   ├── MILESTONE-TRACKER.md
│   │   ├── TASK-REGISTER.md
│   │   ├── daily-reports/
│   │   ├── weekly-reports/
│   │   └── monthly-reports/
│   └── handover/
└── ...
```

Adapt this structure to the actual project. Do not create empty or redundant documentation merely to follow a template.

### 15.1 README

The root README should help a developer quickly understand:

- What the project does.
- Who it serves.
- Current project status.
- Main capabilities.
- Technology stack.
- Architecture overview.
- Repository structure.
- Prerequisites.
- Setup and configuration.
- How to run the application.
- How to run tests.
- API or interface documentation.
- Deployment overview.
- Security and secrets guidance.
- Links to detailed documentation.
- Known limitations and troubleshooting.

### 15.2 System knowledge map

Maintain an accurate map of the actual system.

Document important:

- Entry points.
- Routes and screens.
- Modules and services.
- APIs and integrations.
- Business logic.
- Data models and relationships.
- Authentication and permissions.
- Background jobs and workflows.
- External dependencies.
- Configuration.
- Deployment components.
- Tests.

For important functionality, explain where it is implemented and how data flows through the system.

### 15.3 Function and module reference

For important modules, classes and functions, record:

- Actual file path.
- Responsibility.
- Inputs.
- Outputs.
- Dependencies.
- Callers or consumers.
- Relevant tests.
- Important implementation notes.

Use verified names and paths only. Distinguish implemented functionality from planned functionality.

### 15.4 User documentation

Where the project has end users, provide a clear user guide covering relevant workflows, navigation, functionality, permissions, common errors, troubleshooting, limitations and frequently asked questions.

### 15.5 Developer and operational documentation

Explain:

- Architecture.
- Code organisation.
- Local development.
- Dependencies.
- Configuration.
- Database setup and migrations.
- Testing.
- Build and deployment.
- Monitoring.
- Troubleshooting.
- Security practices.
- Maintenance.
- Backup and recovery.
- Handover.

### 15.6 Handover and onboarding

Maintain enough documentation that a future developer or team can understand, set up, run, test, deploy and maintain the project without depending on this conversation or the original developer.

### 15.7 Documentation discipline

Whenever implementation changes:

- Update affected documentation.
- Remove obsolete instructions.
- Update architecture and module references.
- Update API and data documentation where necessary.
- Update setup and deployment instructions.
- Keep project status accurate.

Never document a proposed capability as if it has already been implemented.

---
