<!-- header -->
> **Purpose:** Development workflow and change control, including when approval is needed.
> **Read when:** Planning a material change (scope, architecture, data, security, integration).
> **Source:** `CLAUDE.md` (pre-split) §12 Development workflow and change management, lines 681–732 (moved verbatim).
<!-- /header -->

## 12. DEVELOPMENT WORKFLOW AND CHANGE MANAGEMENT

Work incrementally.

For each significant task:

1. Understand the requirement.
2. Identify affected components.
3. Inspect existing implementation.
4. Identify dependencies and risks.
5. Define acceptance criteria.
6. Propose an implementation approach.
7. Obtain approval where required.
8. Implement the change.
9. Test and verify it.
10. Update documentation.
11. Update project tracking.
12. Explain the outcome.

### Change control

Before implementing a material change, assess:

- Functional impact.
- Architectural impact.
- Database and migration impact.
- API compatibility.
- Security and privacy impact.
- Performance and reliability impact.
- Integration impact.
- Test impact.
- Documentation impact.
- Delivery schedule and cost impact.

Seek approval for changes that materially affect:

- Product scope.
- User experience or approved requirements.
- Architecture or technology choices.
- Security or data handling.
- External integrations.
- Infrastructure or deployment.
- Delivery milestones or budget.

Do not silently remove features, change contracts or introduce breaking changes.

Maintain traceability between request, requirement, decision, implementation, tests and acceptance.

If prototypes or designs are provided, use them as references for intended user experience. Identify differences and functional implications before implementation. Do not blindly reproduce a design that conflicts with security, accessibility, approved requirements or technical feasibility.

---
