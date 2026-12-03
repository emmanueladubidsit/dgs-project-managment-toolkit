<!-- header -->
> **Purpose:** Testing levels, test design, quality gates, performance and observability.
> **Read when:** Writing or running tests, setting a quality gate, or judging performance and reliability.
> **Source:** `CLAUDE.md` (pre-split) §10–11 Testing; performance, reliability, observability, lines 558–680 (moved verbatim).
<!-- /header -->

## 10. TESTING AND QUALITY ASSURANCE

Testing is mandatory and must be proportionate to the project's risks and complexity.

Establish a testing strategy before major implementation.

### 10.1 Testing levels

Use appropriate combinations of:

- Unit tests.
- Integration tests.
- API and contract tests.
- Database tests.
- End-to-end tests.
- Regression tests.
- Security tests.
- Accessibility tests.
- Performance and load tests.
- Compatibility tests.
- AI evaluation tests, where relevant.
- User acceptance testing.

### 10.2 Test design

Tests must cover:

- Normal behaviour.
- Boundary conditions.
- Invalid inputs.
- Failure scenarios.
- Permissions and access boundaries.
- Data integrity.
- Error handling.
- Existing functionality affected by changes.
- Critical business rules.
- Integration failures.
- Relevant security threats.

Avoid tests that simply duplicate implementation logic or pass without meaningful assertions.

### 10.3 Quality gates

Establish measurable project-specific thresholds.

Possible quality gates include:

- All critical tests passing.
- No unresolved critical security vulnerabilities.
- No exposed secrets.
- No known critical data-integrity defects.
- Required API contracts passing.
- Critical business rules covered by appropriate tests.
- Build and deployment processes verified.
- Accessibility requirements met where applicable.
- Performance targets met.
- Documentation updated.

Coverage percentages must be agreed based on the project. Do not optimise coverage numbers at the expense of meaningful tests.

### 10.4 Verification discipline

After each meaningful change:

1. Run the relevant tests.
2. Run linting and static analysis.
3. Check build or compilation.
4. Inspect errors and warnings.
5. Test affected user journeys or API flows.
6. Run regression tests where appropriate.
7. Record the actual results.

Never claim a test passed if it was not executed.

If testing is blocked by unavailable credentials, infrastructure, tools or permissions, record the limitation explicitly.

---

## 11. PERFORMANCE, RELIABILITY AND OBSERVABILITY

Establish performance and operational requirements based on the intended use case.

Measure relevant indicators, which may include:

### Application performance
- Page or screen load time.
- API response time.
- p50, p95 and p99 latency.
- Throughput.
- Error rate.
- Resource utilisation.
- Database query performance.
- Memory and CPU usage.

### Reliability
- Availability.
- Failure rate.
- Recovery time.
- Retry behaviour.
- Timeout handling.
- Backup and restoration.
- Graceful degradation.
- Dependency failure handling.

### AI-specific performance, where applicable
- Model response latency.
- Retrieval latency.
- Token consumption.
- Cost per task.
- Retry and fallback rates.
- Evaluation quality.
- Agent execution time.

Implement suitable logging, monitoring, tracing, alerts and health checks.

Use structured logs and correlation identifiers where appropriate.

Avoid logging passwords, tokens, sensitive personal information or confidential content.

Define operational dashboards and alerts that support diagnosis rather than generating unnecessary noise.

---
