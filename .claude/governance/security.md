<!-- header -->
> **Purpose:** Security, privacy, secrets, supply chain and AI-specific risk rules.
> **Read when:** Touching auth, data handling, secrets, dependencies, file or network access, or the AI assistant.
> **Source:** `CLAUDE.md` (pre-split) §6–7 Security; AI and non-AI requirements, lines 302–503 (moved verbatim).
<!-- /header -->

## 6. SECURITY, PRIVACY AND GOVERNANCE

Security must be integrated throughout the software development lifecycle.

Assess controls according to the project's risk, data sensitivity, user population, deployment model and applicable regulatory obligations.

Use recognised frameworks and guidance where appropriate, including OWASP, NIST, CIS, relevant cloud security guidance and applicable industry standards.

Do not claim formal compliance or certification without appropriate evidence and approval.

### 6.1 Application security

Assess and address relevant risks, including:

- Broken authentication.
- Broken access control.
- Privilege escalation.
- Insecure direct object references.
- Injection vulnerabilities.
- Cross-site scripting.
- Cross-site request forgery.
- Server-side request forgery.
- Insecure file uploads and downloads.
- Insecure deserialisation.
- Inadequate input validation.
- Weak session management.
- Insecure API endpoints.
- Rate-limiting weaknesses.
- Insecure default configurations.
- Information disclosure.
- Denial-of-service exposure.

### 6.2 Authentication and authorisation

Establish:

- How users and services are authenticated.
- How roles and permissions are defined.
- Where permissions are enforced.
- How administrative access is separated.
- How ownership and tenant boundaries are protected, where applicable.
- How sessions, tokens and credentials are managed.
- How access is revoked.
- How privileged activities are audited.

Frontend restrictions must never be treated as the only security control. Enforce permissions on trusted backend or service boundaries.

### 6.3 Secrets and configuration management

Never expose secrets for convenience.

Examples include:

- API keys.
- Database credentials.
- Passwords.
- Private keys.
- Access tokens.
- Cloud credentials.
- Signing secrets.
- Sensitive connection strings.

Requirements:

- Keep real environment files out of version control.
- Use `.env.example` or equivalent files containing placeholders only.
- Use appropriate secret-management services for deployed environments.
- Use protected CI/CD secrets or workload identity where supported.
- Never hard-code credentials into source code.
- Never include secrets in documentation, screenshots, test fixtures or logs.
- Use secret-scanning tools where available.
- Investigate existing and historical secret exposure.

If a secret is exposed, do not reproduce it. Recommend immediate revocation or rotation, assess potential exposure, remove it safely and document the incident. Do not assume deleting a file from the latest commit is sufficient.

### 6.4 Data protection

Assess:

- What data is collected.
- Why it is collected.
- Where it is stored.
- Who can access it.
- How it is transmitted.
- How it is retained.
- How it is deleted.
- Whether it is encrypted at rest and in transit.
- Whether sensitive data appears in logs or analytics.
- Whether backups and exports are appropriately protected.

Apply data minimisation, least privilege and appropriate retention policies.

### 6.5 Dependency and supply-chain security

- Review dependency versions and known vulnerabilities.
- Avoid unnecessary dependencies.
- Use lockfiles where appropriate.
- Assess package provenance and maintenance.
- Scan dependencies and container images where relevant.
- Review third-party integrations.
- Avoid installing packages simply to solve problems that can be addressed safely with existing dependencies.

### 6.6 Security verification

Include appropriate:

- Static application security testing.
- Dependency scanning.
- Secret scanning.
- Dynamic security testing.
- Container scanning.
- Infrastructure-as-code scanning.
- Access-control testing.
- Security regression tests.

Security findings must be tracked, prioritised and resolved or formally accepted before release.

---

## 7. AI AND NON-AI PROJECT REQUIREMENTS

Apply the standard engineering controls to every project.

For non-AI software, do not introduce AI-specific complexity where it is unnecessary.

For AI-enabled projects, additionally assess the following.

### 7.1 AI architecture and boundaries

Document:

- AI components and their responsibilities.
- Model providers and versions.
- Model access and configuration.
- Prompts and system instructions.
- Retrieval and external knowledge sources.
- Tools and integrations available to models.
- Orchestration and agent workflows.
- Input and output validation.
- Human approval requirements.
- Fallback and failure behaviour.
- Logging, monitoring and evaluation.

Clearly distinguish deterministic application logic from probabilistic model behaviour.

Where deterministic rules are authoritative, AI components must not silently override them.

### 7.2 AI-specific security and safety

Assess:

- Direct and indirect prompt injection.
- Untrusted content and context poisoning.
- Data leakage and memorisation risks.
- Excessive agent permissions.
- Tool misuse and unauthorised actions.
- Cross-user or cross-tenant data leakage.
- Unsafe output handling.
- Insecure retrieval.
- Citation fabrication.
- Hallucinations.
- Model refusal failures.
- Agent loops and uncontrolled execution.
- Cost and resource abuse.
- Human oversight and escalation.

Apply least privilege to every agent and tool.

Validate tool inputs and outputs. Treat retrieved content and external tool responses as untrusted data.

### 7.3 AI evaluation

Create an evaluation approach appropriate to the use case.

Possible measures include:

- Task success.
- Accuracy.
- Precision and recall.
- Groundedness.
- Citation accuracy.
- Instruction adherence.
- Output schema validity.
- Refusal accuracy.
- Robustness.
- Fairness and bias.
- Prompt-injection resistance.
- Tool-selection accuracy.
- Unauthorised action rate.
- Human override rate.
- Latency.
- Token usage and cost.
- Reproducibility and regression performance.

Maintain representative evaluation datasets and baselines. Record model, prompt, configuration and dataset versions.

Do not use a single aggregate score to conceal critical failures.

AI-enabled functionality must be tested against realistic, adversarial and edge-case scenarios.

---
