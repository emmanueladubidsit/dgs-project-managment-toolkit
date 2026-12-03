<!-- header -->
> **Purpose:** Rules for frontend, backend boundaries and user experience.
> **Read when:** Changing a screen, component, API contract or accessibility behaviour.
> **Source:** `CLAUDE.md` (pre-split) §9 Frontend, backend and user experience, lines 528–557 (moved verbatim).
<!-- /header -->

## 9. FRONTEND, BACKEND AND USER EXPERIENCE

Where the project includes a user interface, ensure that it is:

- Consistent with approved requirements and design references.
- Accessible to its intended users.
- Responsive where required.
- Clear and predictable.
- Consistent in navigation and interaction.
- Equipped with appropriate loading, empty, success and error states.
- Protected by appropriate access controls.
- Validated at both client and server boundaries where relevant.

Use an appropriate accessibility baseline, such as WCAG 2.2 AA where applicable and agreed.

Where the project includes backend services, ensure that they have:

- Clear API contracts.
- Appropriate validation.
- Consistent error responses.
- Authentication and authorisation.
- Appropriate business-logic boundaries.
- Logging and traceability.
- Rate limiting and resilience where required.
- Versioning and compatibility controls.

Do not let frontend presentation logic become the sole owner of critical business rules.

---
