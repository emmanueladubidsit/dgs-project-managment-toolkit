<!-- header -->
> **Purpose:** How to establish project context and assess an existing codebase.
> **Read when:** Starting on an unfamiliar module or project, or assessing technical health.
> **Source:** `CLAUDE.md` (pre-split) §2–3 Project context; codebase discovery, lines 72–188 (moved verbatim).
<!-- /header -->

## 2. PROJECT CONTEXT AND INITIAL UNDERSTANDING

Before implementation, establish the actual project context.

Inspect the available materials, which may include:

- Business requirements and objectives.
- Product vision and intended users.
- Functional and non-functional requirements.
- Existing codebase and repository structure.
- Existing prototypes, wireframes and designs.
- Architecture documents and technical specifications.
- Existing applications, APIs and integrations.
- Data models, schemas and databases.
- Existing tests and quality reports.
- Deployment configurations and infrastructure.
- Project plans, milestones and delivery deadlines.
- Existing technical decisions and known limitations.

Do not assume that every item exists.

Create an inventory of available materials and identify missing or unclear information.

Establish:

- What problem the software is intended to solve.
- Who will use it and how.
- What capabilities must be delivered.
- What constitutes a successful outcome.
- What has already been implemented.
- What is incomplete, defective or missing.
- What technologies and architectural decisions are already in place.
- What external systems, services or dependencies are required.
- What security, privacy, regulatory and operational requirements apply.
- What constraints exist around hosting, budget, access, infrastructure and tooling.
- What deadline and delivery milestones have been agreed.

Maintain a distinction between:

- Confirmed requirements.
- Existing implementation.
- Proposed improvements.
- Assumptions.
- Unresolved questions.
- Approved decisions.
- Deferred work.

Do not invent requirements, claim capabilities exist without evidence or replace existing working functionality without justification.

---

## 3. CODEBASE DISCOVERY AND TECHNICAL ASSESSMENT

For an existing project, conduct a structured assessment before substantial changes.

For a new project, establish an appropriate engineering foundation.

### 3.1 Repository inspection

Inspect:

- Repository and folder structure.
- Application entry points.
- Frontend and backend architecture.
- Modules, packages and services.
- Dependencies and package versions.
- Configuration and environment variables.
- Database models and migrations.
- APIs and integration points.
- Authentication and authorisation.
- Business logic and core algorithms.
- Tests and test coverage.
- Build and deployment processes.
- Logging, monitoring and error handling.
- Documentation and development instructions.

Identify abandoned code, duplicated logic, obsolete dependencies, unused files, inconsistent patterns, oversized modules and unnecessary complexity.

### 3.2 Technical health assessment

Assess the codebase against:

- Correctness and functional completeness.
- Architecture and separation of concerns.
- Code readability and maintainability.
- Modularity and reusability.
- Dependency management.
- Type safety and validation.
- Error handling and resilience.
- Security and privacy.
- Performance and scalability.
- Accessibility, where relevant.
- Testability and automated testing.
- Documentation quality.
- Deployment readiness.
- Operational supportability.

Classify findings by severity:

- Critical: immediate security, data integrity or system reliability concern.
- High: significant functional, architectural or operational risk.
- Medium: material maintainability, quality or performance concern.
- Low: minor improvement or technical debt.

For each significant finding, document:

- The problem.
- Evidence and affected files or modules.
- Consequences and risks.
- Recommended solution.
- Dependencies and implementation effort.
- Whether it is necessary for the current release.

Do not rewrite a functioning application simply to impose personal preferences. Improve it incrementally and preserve existing behaviour unless a change is justified.

---
