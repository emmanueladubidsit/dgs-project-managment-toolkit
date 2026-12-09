# ruff: noqa: E501  (prose strings are one per line)
"""Trade-off notes (ADR 0023). A note appears only when the analysis detected the choice it is about, so
the page never shows a generic textbook table. Each note names what was found, the options, what each
favours and costs, and a plain reading for this system. Written in this project's own words."""

from app.services.system_design.detect import DATA_CONCEPTS, Model


def _note(
    note_id: str,
    title: str,
    detected: str,
    options: list[tuple[str, str, str]],
    reading: str,
    evidence: list[dict],
) -> dict:
    return {
        "id": note_id, "title": title, "detected": detected, "reading": reading,
        "options": [{"name": n, "favours": f, "costs": c} for n, f, c in options],
        "evidence": evidence, "basis": "inferred",
    }  # fmt: skip


def _ev(model: Model, *concepts: str) -> list[dict]:
    return [{"path": p, "line": ln} for c in concepts for p, ln in model.marks.get(c, [])][:4]


def build(model: Model) -> list[dict]:
    out: list[dict] = []
    if model.has("route", "web"):
        also = [n for c, n in (("graphql", "GraphQL"), ("grpc", "gRPC")) if model.has(c)]
        out.append(
            _note(
                "api_style",
                "API style: REST, GraphQL or gRPC",
                "HTTP endpoints" + (f" alongside {' and '.join(also)}" if also else "") + ".",
                [
                    (
                        "REST over HTTP",
                        "Simple, cacheable, understood by every client and tool.",
                        "Several round trips for related data; over- and under-fetching.",
                    ),
                    (
                        "GraphQL",
                        "One request shapes exactly the data a screen needs.",
                        "Caching, rate limiting and authorisation per field are harder; queries can be expensive.",
                    ),
                    (
                        "gRPC",
                        "Compact, typed, fast between your own services.",
                        "Poor fit for browsers and for people calling it by hand.",
                    ),
                ],
                "REST is the right default unless several clients need very different shapes of the same data or services call each other at high volume.",
                _ev(model, "route"),
            )
        )
    relational = model.has("relational", "orm")
    if relational or model.has("document"):
        out.append(
            _note(
                "data_model",
                "Data model: relational or document store",
                "Stores found: "
                + ", ".join(
                    sorted({e["name"] for e in model.elements if e["concept"] in DATA_CONCEPTS})
                )
                + ".",
                [
                    (
                        "Relational (SQL)",
                        "Joins, constraints and transactions keep related data consistent.",
                        "Schema changes need migrations; scaling writes beyond one primary is hard.",
                    ),
                    (
                        "Document store",
                        "Flexible shape; easy to scale reads and writes by key.",
                        "Consistency across documents is yours to manage; ad-hoc queries are weaker.",
                    ),
                ],
                "Keep a relational store while the data has relationships you need to keep consistent; add another store only for a workload it clearly suits.",
                _ev(model, "relational", "orm", "document"),
            )
        )
    if model.has("cache", "key_value"):
        out.append(
            _note(
                "cache_update",
                "Cache update strategy",
                "A cache or key-value store is present.",
                [
                    (
                        "Cache-aside",
                        "Simple; only requested data is cached.",
                        "A miss costs extra round trips; data can be stale until it expires.",
                    ),
                    (
                        "Write-through",
                        "Cache and database stay in step on every write.",
                        "Slower writes; items never read still fill the cache.",
                    ),
                    (
                        "Write-behind",
                        "Fast writes.",
                        "Data can be lost if the cache fails before it is saved; more complex.",
                    ),
                ],
                "Start with cache-aside and an expiry; change only if staleness or miss cost is measured to hurt.",
                _ev(model, "cache", "key_value"),
            )
        )
    if model.has("queue"):
        out.append(
            _note(
                "async",
                "Synchronous calls or a queue",
                "A message queue or task runner is present: "
                + ", ".join(model.names("queue"))
                + ".",
                [
                    (
                        "Synchronous call",
                        "Simple to follow and debug; the caller gets the answer.",
                        "The caller waits and fails when the callee fails.",
                    ),
                    (
                        "Queue",
                        "Absorbs bursts and retries; callers return quickly.",
                        "Results arrive later; ordering, duplicates and visibility need design.",
                    ),
                ],
                "Use the queue for work the caller does not need to wait for, and make each task safe to run twice.",
                _ev(model, "queue"),
            )
        )
    if model.has("http_call"):
        out.append(
            _note(
                "outbound",
                "Calling other services synchronously",
                "Outbound HTTP calls were found.",
                [
                    (
                        "Direct synchronous call",
                        "Easiest to build and reason about.",
                        "The service is only as available as the slowest dependency; needs timeouts and retries.",
                    ),
                    (
                        "Asynchronous or cached call",
                        "Isolates the service from a slow dependency.",
                        "More moving parts and stale or delayed data.",
                    ),
                ],
                "Keep direct calls where the user needs the answer now, with timeouts, bounded retries and a fallback.",
                _ev(model, "http_call"),
            )
        )
    if model.has("auth"):
        jwt = "JWT" in model.names("auth")
        out.append(
            _note(
                "session_token",
                "Sessions or tokens",
                "Authentication libraries found: " + ", ".join(model.names("auth")) + ".",
                [
                    (
                        "Server-side sessions",
                        "Instant revocation; small cookies.",
                        "Needs shared session storage once there are several instances.",
                    ),
                    (
                        "Signed tokens (JWT)",
                        "No lookup per request; works across services.",
                        "Hard to revoke before expiry; a leaked token is valid until it expires.",
                    ),
                ],
                "A JWT is in use, so keep tokens short-lived and decide how a stolen one is revoked."
                if jwt
                else "Sessions fit a single web application; tokens fit several services or mobile clients.",
                _ev(model, "auth"),
            )
        )
    if model.has("balancer", "balancer_config") or any(r > 1 for r in model.replica_counts):
        out.append(
            _note(
                "balancing",
                "Layer 4 or layer 7 balancing",
                "A balancer or several replicas are configured.",
                [
                    (
                        "Layer 4 (connection level)",
                        "Fast and cheap; works for any protocol.",
                        "Cannot route by path, header or cookie.",
                    ),
                    (
                        "Layer 7 (request level)",
                        "Routes by path and cookie; can terminate TLS and cache.",
                        "More work per request; more to configure.",
                    ),
                ],
                "Use layer 7 if you need path routing or TLS termination in one place; otherwise layer 4 is enough.",
                _ev(model, "balancer", "balancer_config", "replicas"),
            )
        )
    if (
        model.has("module_state")
        or any(r > 1 for r in model.replica_counts)
        or model.has("autoscale")
    ):
        out.append(
            _note(
                "scaling",
                "Scaling up or scaling out",
                "Replicas, autoscaling or process-local state were found.",
                [
                    (
                        "Vertical (bigger machine)",
                        "No code change; keeps state in one place.",
                        "A ceiling, a single point of failure, and downtime to resize.",
                    ),
                    (
                        "Horizontal (more instances)",
                        "Capacity and availability grow together.",
                        "Needs stateless services, shared storage and a balancer.",
                    ),
                ],
                "Scale out only after state is moved out of the process; until then a bigger machine is the honest option.",
                _ev(model, "module_state", "replicas", "autoscale"),
            )
        )
    if model.has("websocket", "websocket_use"):
        out.append(
            _note(
                "realtime",
                "WebSockets or polling",
                "WebSocket use was found.",
                [
                    (
                        "WebSocket",
                        "Low-latency, two-way updates.",
                        "Long-lived connections complicate balancing, scaling and restarts.",
                    ),
                    (
                        "Polling or server-sent events",
                        "Plain HTTP; simple to scale and cache.",
                        "Higher latency or more requests.",
                    ),
                ],
                "Keep WebSockets for genuinely interactive features; use polling for slow-changing data.",
                _ev(model, "websocket", "websocket_use"),
            )
        )
    return out
