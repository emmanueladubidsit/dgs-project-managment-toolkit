# ruff: noqa: E501  (prose strings and patterns are one per line)
"""The design checklist (ADR 0023). Each item is one concern from the system-design chapters (single server,
scaling, load balancing, health checks, databases, caching, API design and protocols, authentication,
authorisation, security, resilience, observability), written in this project's own words.

An item's status is Present, Partial, Missing or Not determinable. "Not determinable" is honest, not a
gap: load balancing, CDN and scale depend on deployment and traffic that code cannot show, so the item
says what the owner would have to state. The `basis` of an item is `stated` (found literally), `inferred`
(deduced from several facts) or `unknown`."""

from app.services.repo_analyzer.review.model import finding_key
from app.services.system_design import availability
from app.services.system_design.detect import DATA_CONCEPTS, Model
from app.services.system_design.rules import classify

PRESENT, PARTIAL, MISSING, UNKNOWN = "present", "partial", "missing", "not_determinable"
HIGH_RPS = (
    100  # requests per second at which a missing cache is worth a note (owner-supplied figure only)
)


def _ev(model: Model, *concepts: str, limit: int = 5) -> list[dict]:
    rows: list[dict] = []
    for c in concepts:
        rows += [{"path": p, "line": ln} for p, ln in model.marks.get(c, [])]
    return rows[:limit]


def _finding(
    rule: str,
    severity: str,
    title: str,
    why: str,
    fix: str,
    evidence: list[dict],
    *,
    approximate: bool = False,
    tradeoff: str = "",
) -> dict:
    effect, tier = classify(rule)
    return {
        "id": "", "rule_id": rule, "effect": effect, "tier": tier,
        "key": finding_key(rule, [e["path"] for e in evidence]), "category": "design",
        "severity": severity, "title": title, "explanation": why, "recommendation": fix,
        "trade_off": tradeoff, "evidence": evidence, "occurrences": len(evidence),
        "confidence": "approximate" if approximate else "confirmed",
    }  # fmt: skip


def _item(
    item_id: str,
    chapter: str,
    title: str,
    status: str,
    summary: str,
    basis: str,
    evidence: list[dict] | None = None,
    findings: list[dict] | None = None,
    ask: str = "",
) -> dict:
    return {
        "id": item_id, "chapter": chapter, "title": title, "status": status, "summary": summary,
        "basis": basis, "evidence": evidence or [], "findings": findings or [], "owner_to_state": ask,
    }  # fmt: skip


def _service(model: Model) -> bool:
    return model.has("route", "web")


def _data_stores(model: Model) -> list[str]:
    return sorted({e["name"] for e in model.elements if e["concept"] in DATA_CONCEPTS})


# ------------------------------------------------------------------ items
def single_server(model: Model) -> dict:
    deploy = model.has("dockerfile", "compose", "replicas", "autoscale")
    multi = any(r > 1 for r in model.replica_counts) or model.has("autoscale")
    if not deploy:
        return _item(
            "single_server",
            "Single server and single point of failure",
            "Number of instances",
            UNKNOWN,
            "No container, compose or orchestration configuration was found, so how many instances run is not visible.",
            "unknown",
            ask="How many instances of each service run, and where?",
        )
    if multi:
        return _item(
            "single_server",
            "Single server and single point of failure",
            "Number of instances",
            PRESENT,
            "More than one replica or autoscaling is configured.",
            "stated",
            _ev(model, "replicas", "autoscale"),
        )
    findings = []
    if _service(model):
        findings.append(
            _finding(
                "design.single_instance",
                "low",
                "Deployment configuration runs a single instance",
                "Container configuration exists but sets no replicas and no autoscaling, so one instance serves all traffic and its failure is an outage.",
                "State whether one instance is intended. If availability matters, run at least two behind a balancer and keep the service stateless.",
                _ev(model, "compose", "dockerfile"),
                approximate=True,
                tradeoff="One instance is simpler and cheaper; two instances cost more and need shared state and a balancer.",
            )
        )
    return _item(
        "single_server",
        "Single server and single point of failure",
        "Number of instances",
        PARTIAL,
        "Containers are configured with no replicas or autoscaling, so a single instance is likely.",
        "inferred",
        _ev(model, "compose", "dockerfile"),
        findings,
        ask="Is one instance intended for each service?",
    )


def scaling(model: Model) -> dict:
    findings = []
    if model.has("module_state"):
        findings.append(
            _finding(
                "design.in_memory_state",
                "low",
                "Mutable state is held inside the process",
                "A module-level dictionary or list (sessions, cache, store) lives in one process, so a second instance would hold different data.",
                "Move shared state to the database or a cache, or confirm the service will only ever run as one process.",
                _ev(model, "module_state"),
                approximate=True,
                tradeoff="In-process state is fastest and simplest; it prevents horizontal scaling and is lost on restart.",
            )
        )
    configured = model.has("env_config")
    status = (
        PARTIAL
        if findings
        else (PRESENT if configured and model.has("dockerfile", "compose") else UNKNOWN)
    )
    summary = (
        "Process-local state was found that would block running several instances."
        if findings
        else "Configuration is read from the environment and the service is containerised, which supports scaling out."
        if status == PRESENT
        else "Scaling readiness cannot be judged from the code alone."
    )
    return _item(
        "scaling",
        "Vertical and horizontal scaling",
        "Readiness to scale out",
        status,
        summary,
        "inferred" if status != UNKNOWN else "unknown",
        _ev(model, "module_state", "env_config", "dockerfile"),
        findings,
        ask=""
        if status != UNKNOWN
        else "Expected users and requests per second, and whether the service must scale out.",
    )


def load_balancing(model: Model) -> dict:
    balancer = model.has("balancer", "balancer_config")
    multi = any(r > 1 for r in model.replica_counts)
    findings = []
    if multi and not balancer:
        findings.append(
            _finding(
                "design.replicas_without_balancer",
                "low",
                "Replicas are configured without a balancer",
                "More than one replica is configured and no proxy, ingress or load-balancer setting was found in the repository.",
                "State where traffic is balanced (for example a cloud load balancer outside this repository) or add the configuration.",
                _ev(model, "replicas"),
                approximate=True,
                tradeoff="Layer 4 balancing is cheaper and faster; layer 7 can route on paths and cookies but costs more per request.",
            )
        )
    if balancer:
        return _item(
            "load_balancing",
            "Load balancing",
            "Traffic distribution",
            PRESENT,
            "A proxy, ingress or load-balancer setting is present: "
            + (", ".join(model.names("balancer")) or "configuration found")
            + ".",
            "stated",
            _ev(model, "balancer", "balancer_config"),
        )
    return _item(
        "load_balancing",
        "Load balancing",
        "Traffic distribution",
        UNKNOWN if not findings else PARTIAL,
        "No balancer is configured in the repository. It may exist in the hosting platform, which code cannot show.",
        "unknown",
        _ev(model, "replicas"),
        findings,
        ask="Is there a load balancer or platform router in front of the service?",
    )


def health_checks(model: Model) -> dict:
    kinds = [
        n
        for n, c in (
            ("health endpoint", "health_path"),
            ("container or orchestrator probe", "probe"),
        )
        if model.has(c)
    ]
    if kinds:
        return _item(
            "health_checks",
            "Health checks",
            "Liveness and readiness",
            PRESENT if len(kinds) == 2 or not _service(model) else PARTIAL,
            "Found: " + " and ".join(kinds) + ".",
            "stated",
            _ev(model, "health_path", "probe"),
        )
    if not _service(model):
        return _item(
            "health_checks",
            "Health checks",
            "Liveness and readiness",
            UNKNOWN,
            "No service endpoints were found, so a health check may not apply.",
            "unknown",
        )
    f = _finding(
        "design.no_health_check",
        "low",
        "No health check found",
        "The service has endpoints but no health endpoint, container HEALTHCHECK or orchestrator probe, so a failed instance cannot be detected and replaced automatically.",
        "Add a cheap `/health` endpoint (is the process up) and a readiness check (can it reach its database).",
        [],
        tradeoff="A deep readiness check finds more faults but can take the service out of rotation when a dependency blips.",
    )
    return _item(
        "health_checks",
        "Health checks",
        "Liveness and readiness",
        MISSING,
        "No health endpoint, HEALTHCHECK or probe was found.",
        "stated",
        findings=[f],
    )


def databases(model: Model, constraints: dict) -> dict:
    stores = _data_stores(model)
    if not stores:
        return _item(
            "databases",
            "Databases",
            "Data stores",
            UNKNOWN,
            "No database library or image was found.",
            "unknown",
            ask="Where is data stored, and what kind of data is it?",
        )
    findings = []
    relational = model.has("relational", "orm")
    if relational and not model.has("migration_dir", "migration_tool"):
        findings.append(
            _finding(
                "design.no_migrations",
                "low",
                "No schema migration tool found",
                "A relational data store is used and no migration folder or tool was found, so schema changes may be applied by hand.",
                "Keep schema changes as versioned migrations (for example Alembic or Prisma Migrate) so environments stay identical.",
                _ev(model, "relational", "orm"),
                approximate=True,
            )
        )
    if not model.has("backup"):
        findings.append(
            _finding(
                "design.no_backup_evidence",
                "low",
                "No backup command or schedule found",
                "A data store is used and the repository mentions no backup, dump or snapshot.",
                "Add a documented, tested backup and restore step, or state where backups are handled.",
                _ev(model, "relational", "document", "key_value"),
                approximate=True,
            )
        )
    compose_db = [
        e
        for e in model.elements
        if e["concept"] in DATA_CONCEPTS
        and any(
            "compose" in x["path"].lower() or "docker" in x["path"].lower() for x in e["evidence"]
        )
    ]
    if compose_db and not model.has("replication"):
        findings.append(
            _finding(
                "design.single_database_instance",
                "medium",
                "A single database instance is a single point of failure",
                "A database container is configured with no replica, standby or managed-service setting, so its failure stops the application and may lose data.",
                "For anything beyond local use, use a managed database with automatic failover or a primary with a standby, and test restoring a backup.",
                [
                    x
                    for e in compose_db
                    for x in e["evidence"]
                    if "compose" in x["path"].lower() or "docker" in x["path"].lower()
                ][:5],
                approximate=True,
                tradeoff="A replica adds availability and read capacity; it also adds cost, replication lag and failover complexity.",
            )
        )
    kinds = {
        "relational": "relational",
        "document": "document",
        "key_value": "key-value",
        "graph": "graph",
        "search": "search",
    }
    seen = sorted({kinds[e["concept"]] for e in model.elements if e["concept"] in kinds})
    return _item(
        "databases",
        "Databases (SQL, NoSQL, graph)",
        "Data stores",
        PARTIAL if findings else PRESENT,
        "Data stores found: " + ", ".join(stores) + " (" + ", ".join(seen) + ").",
        "stated",
        _ev(model, *kinds),
        findings,
        ask="Expected data volume and the loss you can accept (recovery point and time)."
        if findings
        else "",
    )


def caching(model: Model, constraints: dict) -> dict:
    present = model.has("cache", "key_value")
    rps = constraints.get("requests_per_second")
    findings = []
    if not present and rps and rps >= HIGH_RPS:
        findings.append(
            _finding(
                "design.no_cache",
                "low",
                "No cache at the request rate you stated",
                f"You stated about {rps} requests per second and no cache or key-value store was found.",
                "Measure first. If reads dominate, cache the hottest reads (cache-aside is the simplest) and set an expiry.",
                [],
                tradeoff="Caching cuts latency and database load; it adds a second copy of data that can be stale and must be invalidated.",
            )
        )
    if present:
        return _item(
            "caching",
            "Caching",
            "Cache layer",
            PRESENT,
            "A cache or key-value store is present: "
            + ", ".join(model.names("cache") + model.names("key_value"))
            + ".",
            "stated",
            _ev(model, "cache", "key_value"),
        )
    return _item(
        "caching",
        "Caching",
        "Cache layer",
        MISSING if findings else UNKNOWN,
        "No cache was found. Whether one is needed depends on read volume, which the owner has not stated."
        if not findings
        else "No cache was found.",
        "unknown" if not findings else "stated",
        findings=findings,
        ask="" if findings else "Requests per second and the share that are reads.",
    )


def api_design(model: Model) -> dict:
    routes = model.counts.get("route", 0)
    if not routes:
        return _item(
            "api_design",
            "API design",
            "Endpoints and contract",
            UNKNOWN,
            "No endpoints were recognised.",
            "unknown",
        )
    findings = []
    if routes >= 5 and not model.has("version_path"):
        findings.append(
            _finding(
                "design.no_api_versioning",
                "low",
                "Endpoints carry no version",
                f"{routes} endpoints were found and none has a version in its path.",
                "Put a version in the path or a header before outside clients depend on the API, so breaking changes can ship alongside the old version.",
                _ev(model, "route"),
                approximate=True,
                tradeoff="Versioning keeps old clients working; each live version is code to maintain.",
            )
        )
    if (
        routes >= 3
        and not model.has("api_description", "graphql")
        and not any(n in {"FastAPI", "NestJS"} for n in model.names("web"))
    ):
        findings.append(
            _finding(
                "design.no_api_description",
                "low",
                "No machine-readable API description",
                "Three or more endpoints exist and no OpenAPI, GraphQL or protobuf description was found.",
                "Publish an OpenAPI description (generated from the code if the framework supports it) so clients and tests share one contract.",
                _ev(model, "route"),
                approximate=True,
            )
        )
    unpaged = sorted(p for p, paged in model.route_files.items() if not paged)
    if unpaged:
        findings.append(
            _finding(
                "design.unpaginated_list",
                "low",
                "Route files that mention no limit, page or cursor",
                "These files define routes and never mention a limit, page or cursor, so a list endpoint in them may return an unbounded result.",
                "Bound every list endpoint with a limit and a cursor or page, and cap the maximum.",
                [{"path": p, "line": None} for p in unpaged[:5]],
                approximate=True,
                tradeoff="Offset pages are simple but slow on deep pages; cursors stay fast but cannot jump to a page.",
            )
        )
    versions = "versioned" if model.has("version_path") else "unversioned"
    return _item(
        "api_design",
        "API design",
        "Endpoints and contract",
        PARTIAL if findings else PRESENT,
        f"{routes} endpoint definitions found, {versions}.",
        "stated",
        _ev(model, "route"),
        findings,
    )


def api_protocols(model: Model) -> dict:
    found = ["REST/HTTP"] if model.has("route", "web") else []
    for concept, name in (
        ("graphql", "GraphQL"),
        ("grpc", "gRPC"),
        ("websocket", "WebSocket"),
        ("websocket_use", "WebSocket"),
    ):
        if model.has(concept) and name not in found:
            found.append(name)
    if model.has("udp"):
        found.append("UDP socket")
    if not found:
        return _item(
            "api_protocols",
            "API protocols, TCP and UDP",
            "Protocols in use",
            UNKNOWN,
            "No protocol was recognised.",
            "unknown",
        )
    return _item(
        "api_protocols",
        "API protocols, TCP and UDP",
        "Protocols in use",
        PRESENT,
        "Protocols found: "
        + ", ".join(found)
        + ". TLS is normally terminated outside the code, so it is not judged here.",
        "stated",
        _ev(model, "route", "graphql", "grpc", "websocket", "websocket_use", "udp"),
        ask="Where is TLS terminated?",
    )


def authentication(model: Model) -> dict:
    if not _service(model):
        return _item(
            "authentication",
            "Authentication",
            "Who is calling",
            UNKNOWN,
            "No service endpoints were found.",
            "unknown",
        )
    if model.has("auth", "auth_marker"):
        return _item(
            "authentication",
            "Authentication",
            "Who is calling",
            PRESENT,
            "Authentication is present: "
            + (", ".join(model.names("auth")) or "code markers found")
            + ".",
            "stated",
            _ev(model, "auth", "auth_marker"),
        )
    f = _finding(
        "design.no_authentication",
        "medium",
        "No authentication found on a service with endpoints",
        "The code serves endpoints and no authentication library or marker was found. This may be intended for a local-only tool; the analysis cannot know the exposure.",
        "State the intended exposure. If the service is reachable beyond one machine, add authentication; if not, waive this finding with that reason.",
        _ev(model, "route"),
        approximate=True,
        tradeoff="Sessions are simple and revocable; tokens (JWT) scale across services but are hard to revoke before they expire.",
    )
    return _item(
        "authentication",
        "Authentication",
        "Who is calling",
        MISSING,
        "No authentication library or marker was found.",
        "stated",
        findings=[f],
        ask="Who can reach this service (this machine, a private network, the internet)?",
    )


def authorisation(model: Model) -> dict:
    if not model.has("auth", "auth_marker"):
        return _item(
            "authorisation",
            "Authorisation",
            "What a caller may do",
            UNKNOWN,
            "Without authentication, authorisation cannot be judged.",
            "unknown",
        )
    if model.has("authz", "authz_marker"):
        return _item(
            "authorisation",
            "Authorisation",
            "What a caller may do",
            PRESENT,
            "A role, permission or scope check was found.",
            "stated",
            _ev(model, "authz", "authz_marker"),
        )
    f = _finding(
        "design.no_authorisation",
        "medium",
        "Authentication without any permission check",
        "Callers are identified but no role, permission or scope check was found, so every authenticated caller may be able to do everything.",
        "Decide what each role may do and check it on the server for every action, not only in the interface.",
        _ev(model, "auth", "auth_marker"),
        approximate=True,
        tradeoff="Role checks are easy to reason about; per-object permissions are precise but cost more to build and test.",
    )
    return _item(
        "authorisation",
        "Authorisation",
        "What a caller may do",
        MISSING,
        "Authentication exists with no permission check.",
        "stated",
        findings=[f],
    )


def security(model: Model) -> dict:
    if not _service(model):
        return _item(
            "security",
            "Security",
            "Abuse and input handling",
            UNKNOWN,
            "No service endpoints were found.",
            "unknown",
        )
    findings = []
    if not model.has("rate_limit"):
        findings.append(
            _finding(
                "design.no_rate_limiting",
                "low",
                "No rate limiting found",
                "The service has endpoints and no rate-limiting library or marker, so one client can use all capacity.",
                "Limit requests per client at the application or the gateway, with a clear error and a retry hint.",
                _ev(model, "route"),
                approximate=True,
                tradeoff="Strict limits protect the service and block legitimate bursts; set them from measured usage.",
            )
        )
    if not model.has("validation"):
        findings.append(
            _finding(
                "design.no_input_validation",
                "low",
                "No input-validation library found",
                "The service has endpoints and no schema or validation library, so input checks, if any, are written by hand.",
                "Validate every request body and parameter against a schema at the boundary.",
                _ev(model, "route"),
                approximate=True,
            )
        )
    present = [
        n
        for n, c in (
            ("rate limiting", "rate_limit"),
            ("schema validation", "validation"),
            ("security headers", "security_headers"),
        )
        if model.has(c)
    ]
    return _item(
        "security",
        "Security",
        "Abuse and input handling",
        PARTIAL if findings else PRESENT,
        ("Present: " + ", ".join(present) + ".")
        if present
        else "None of rate limiting, validation or security headers was found.",
        "stated",
        _ev(model, "rate_limit", "validation", "security_headers"),
        findings,
    )


def resilience(model: Model) -> dict:
    if not model.has("http_call"):
        return _item(
            "resilience",
            "Resilience",
            "Calls to other services",
            UNKNOWN,
            "No outbound HTTP calls were recognised.",
            "unknown",
        )
    findings = []
    if model.untimed_calls:
        findings.append(
            _finding(
                "design.outbound_call_no_timeout",
                "medium",
                "Outbound HTTP calls on lines with no timeout",
                "A call without a timeout can wait forever, tying up workers until the whole service stalls. A multi-line call may carry its timeout on another line.",
                "Set a connect and a read timeout on every outbound call.",
                [{"path": p, "line": n} for p, n in model.untimed_calls[:5]],
                approximate=True,
            )
        )
    if not model.has("retry", "retry_marker"):
        findings.append(
            _finding(
                "design.no_retry_or_breaker",
                "low",
                "No retry, back-off or circuit breaker found",
                "Outbound calls exist and nothing retries them or stops calling a failing dependency.",
                "Retry only safe (idempotent) calls, with exponential back-off and a limit; add a circuit breaker for dependencies that fail often.",
                _ev(model, "http_call"),
                approximate=True,
                tradeoff="Retries hide brief failures and multiply load on a struggling dependency; breakers protect it and make errors visible sooner.",
            )
        )
    return _item(
        "resilience",
        "Resilience",
        "Calls to other services",
        PARTIAL if findings else PRESENT,
        f"{model.counts.get('http_call', 0)} outbound HTTP call lines found.",
        "stated",
        _ev(model, "http_call"),
        findings,
    )


def observability(model: Model) -> dict:
    if not _service(model):
        return _item(
            "observability",
            "Observability",
            "Seeing the system run",
            UNKNOWN,
            "No service endpoints were found.",
            "unknown",
        )
    if model.has("metrics", "tracing", "errors"):
        return _item(
            "observability",
            "Observability",
            "Seeing the system run",
            PRESENT,
            "Found: "
            + ", ".join(model.names("metrics") + model.names("tracing") + model.names("errors"))
            + ".",
            "stated",
            _ev(model, "metrics", "tracing", "errors"),
        )
    f = _finding(
        "design.no_metrics_or_tracing",
        "low",
        "No metrics, tracing or error tracking found",
        "The service has endpoints and no metrics, tracing or error-tracking library, so slow or failing requests are found only from logs, if at all.",
        "Expose request rate, error rate and latency; add tracing once more than one service is involved.",
        _ev(model, "route"),
        approximate=True,
    )
    return _item(
        "observability",
        "Observability",
        "Seeing the system run",
        MISSING,
        "No metrics, tracing or error tracking was found.",
        "stated",
        findings=[f],
    )


CHECKS = (
    single_server,
    scaling,
    load_balancing,
    health_checks,
    databases,
    caching,
    api_design,
    api_protocols,
    authentication,
    authorisation,
    security,
    resilience,
    observability,
)


def run(model: Model, constraints: dict) -> list[dict]:
    out = []
    for check in CHECKS:
        takes = check.__code__.co_varnames[: check.__code__.co_argcount]
        out.append(check(model, constraints) if "constraints" in takes else check(model))
    return out


def availability_note(constraints: dict, items: list[dict]) -> dict | None:
    target = constraints.get("availability_target_percent")
    if not target:
        return None
    single = []
    for it in items:
        if it["id"] == "single_server" and it["status"] in (PARTIAL, MISSING):
            single.append("application instance")
        if any(f["rule_id"] == "design.single_database_instance" for f in it["findings"]):
            single.append("database instance")
    return availability.illustrate(float(target), single)
