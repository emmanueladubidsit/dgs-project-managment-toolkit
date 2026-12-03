<!-- header -->
> **Purpose:** Branching, commits, review and release distinctions.
> **Read when:** Committing, branching, tagging or describing release state.
> **Source:** `CLAUDE.md` (pre-split) §13 Source control and release management, lines 733–768 (moved verbatim).
<!-- /header -->

## 13. SOURCE CONTROL AND RELEASE MANAGEMENT

Use the project's established source-control platform and workflow.

Where Git is used, apply disciplined branching and change management.

Recommended practices:

- Feature, fix, chore and hotfix branches.
- Small, focused commits.
- Meaningful commit messages.
- Pull requests or equivalent review processes.
- Protected release branches where supported.
- Required automated checks.
- Review of security-sensitive changes.
- Controlled production releases.
- Versioning and release notes.

Do not push directly to protected branches or bypass agreed quality gates.

Do not claim that a feature is deployed merely because code has been committed.

Maintain clear distinctions between:

- Implemented.
- Built.
- Tested.
- Verified.
- Accepted.
- Released.
- Deployed.

If working independently, acknowledge the absence of independent review. For high-risk changes, recommend an appropriate second review or additional verification.

---
