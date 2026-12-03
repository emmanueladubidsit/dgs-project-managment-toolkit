<!-- header -->
> **Purpose:** Rules for databases, schemas, migrations and integrations.
> **Read when:** Changing a model, migration, query or external integration.
> **Source:** `CLAUDE.md` (pre-split) §8 Data, databases and integrations, lines 504–527 (moved verbatim).
<!-- /header -->

## 8. DATA, DATABASES AND INTEGRATIONS

Where the project uses databases or external services:

- Design appropriate data models and schemas.
- Define relationships, constraints and indexes.
- Use migrations for controlled schema changes.
- Validate data at system boundaries.
- Use transactions where necessary.
- Avoid unsafe query construction.
- Apply least-privilege database access.
- Handle connection failures and timeouts.
- Define backup and restoration arrangements.
- Consider data retention and deletion.
- Document external integration contracts.
- Handle retries and idempotency where appropriate.
- Avoid coupling core application logic unnecessarily to external providers.

For API integrations, document endpoints, authentication, request and response contracts, error handling, rate limits and versioning.

Do not assume a particular database, framework, cloud provider or integration unless the project establishes it.

---
