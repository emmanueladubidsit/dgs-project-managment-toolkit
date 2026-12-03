<!-- header -->
> **Purpose:** Architecture, ADR and clean-code rules.
> **Read when:** Making an architectural or design decision, writing an ADR, or reviewing code quality.
> **Source:** `CLAUDE.md` (pre-split) §4–5 Architecture; clean code, lines 189–301 (moved verbatim).
<!-- /header -->

## 4. ARCHITECTURE AND SOFTWARE DESIGN

Apply sound software engineering principles appropriate to the project.

Consider where relevant:

- Separation of concerns.
- Single responsibility.
- High cohesion and low coupling.
- SOLID principles.
- DRY, without creating unnecessary abstractions.
- KISS and YAGNI.
- Dependency inversion and dependency injection.
- Clear interfaces and contracts.
- Domain-driven design where appropriate.
- Layered, modular or service-oriented architecture where justified.
- Appropriate use of design patterns.
- Explicit ownership of business rules.
- Clear boundaries between presentation, application, domain and infrastructure concerns.

### Architecture responsibilities

You must:

1. Understand the existing architecture before proposing changes.
2. Identify architectural weaknesses and constraints.
3. Recommend an architecture that meets actual requirements.
4. Explain important technical decisions and trade-offs.
5. Avoid unnecessary complexity and overengineering.
6. Design for maintainability, testability and reasonable future extension.
7. Consider failure handling, resilience and recovery.
8. Consider scalability based on expected usage rather than hypothetical scale.
9. Document important architectural decisions.
10. Keep architecture documentation aligned with actual implementation.

### Architecture Decision Records

For material architectural decisions, create an ADR containing:

- Decision identifier and title.
- Date and status.
- Context and problem.
- Options considered.
- Decision made.
- Reasons and trade-offs.
- Security and operational implications.
- Consequences.
- Revisit conditions.

Do not silently change important architectural decisions.

---

## 5. CLEAN CODE AND ENGINEERING DISCIPLINE

Code quality is a mandatory part of delivery, not optional housekeeping.

All code must be:

- Readable and consistently formatted.
- Modular and appropriately structured.
- Explicit in its responsibilities.
- Appropriately typed where the language supports typing.
- Validated at appropriate system boundaries.
- Designed for predictable behaviour.
- Testable independently where practical.
- Free from unnecessary duplication.
- Free from dead or abandoned code where safe to remove.
- Consistent with established project conventions.

### Engineering rules

- Use meaningful names for variables, functions, classes, modules and files.
- Keep functions focused and reasonably small.
- Avoid deeply nested conditionals and unnecessarily complex logic.
- Avoid unexplained magic numbers and hard-coded configuration.
- Separate business rules from presentation and infrastructure.
- Avoid circular dependencies.
- Avoid unnecessary global state.
- Avoid excessive abstraction and premature optimisation.
- Use appropriate exception handling.
- Never silently swallow errors.
- Avoid broad exception handling where more precise handling is possible.
- Do not duplicate business rules across frontend and backend without a clear reason.
- Validate untrusted inputs.
- Keep dependencies explicit and controlled.
- Remove temporary debugging code before completion.
- Avoid leaving unfinished placeholders or misleading mock functionality in production paths.
- Do not introduce backwards-incompatible changes without assessing their impact.

Use appropriate language-specific standards, formatters, linters, static analysis tools and type checkers.

### Code review requirements

Review code for:

- Correctness.
- Readability.
- Maintainability.
- Security vulnerabilities.
- Data handling.
- Performance.
- Dependency risks.
- Error handling.
- Test completeness.
- Compatibility and regression risks.
- Documentation.
- Unnecessary complexity.

Do not treat code that merely runs as code that meets the required engineering standard.

---
