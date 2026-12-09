# ruff: noqa: E501  (prose strings and patterns are one per line)
"""Evidence for the design model (ADR 0023). Reads dependency names from the already-parsed manifests
and a bounded amount of text from source and configuration files, and records only **where** something
was found (path and line) and **what** it is. No text is stored. Nothing is executed.

Every element is labelled `stated` (found literally in a manifest, configuration or code) — a deduction
made from several facts is labelled `inferred` by the checklist, never here."""

import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from app.services.repo_analyzer.review.model import is_test_path
from app.services.repo_analyzer.safe_read import read_text_regular

MAX_FILES = 1500
MAX_FILE_BYTES = 200_000
MAX_EVIDENCE = 6

CODE_EXT = {
    ".py",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".go",
    ".java",
    ".kt",
    ".cs",
    ".rb",
    ".php",
    ".rs",
}
CONFIG_EXT = {".yml", ".yaml", ".conf", ".tf", ".toml", ".sh"}
CONFIG_NAMES = {"makefile", "justfile", "procfile"}
SKIP_PARTS = {
    "node_modules",
    "vendor",
    "dist",
    "build",
    ".next",
    "__pycache__",
    "migrations",
    "versions",
}

# dependency name (lower case, "_" as "-") -> (concept, label)
DEPENDENCIES: dict[str, tuple[str, str]] = {
    "fastapi": ("web", "FastAPI"), "flask": ("web", "Flask"), "django": ("web", "Django"),
    "starlette": ("web", "Starlette"), "express": ("web", "Express"), "fastify": ("web", "Fastify"),
    "@nestjs/core": ("web", "NestJS"), "next": ("web", "Next.js"), "koa": ("web", "Koa"),
    "gin-gonic/gin": ("web", "Gin"), "actix-web": ("web", "Actix Web"), "axum": ("web", "Axum"),
    "org.springframework.boot:spring-boot-starter-web": ("web", "Spring Boot"),
    "psycopg": ("relational", "PostgreSQL"), "psycopg2": ("relational", "PostgreSQL"),
    "psycopg2-binary": ("relational", "PostgreSQL"), "asyncpg": ("relational", "PostgreSQL"),
    "pg": ("relational", "PostgreSQL"), "mysql2": ("relational", "MySQL"),
    "mysqlclient": ("relational", "MySQL"), "pymysql": ("relational", "MySQL"),
    "sqlite3": ("relational", "SQLite"), "better-sqlite3": ("relational", "SQLite"),
    "sqlalchemy": ("orm", "SQLAlchemy"), "prisma": ("orm", "Prisma"), "@prisma/client": ("orm", "Prisma"),
    "typeorm": ("orm", "TypeORM"), "sequelize": ("orm", "Sequelize"), "django-orm": ("orm", "Django ORM"),
    "pymongo": ("document", "MongoDB"), "mongoose": ("document", "MongoDB"), "motor": ("document", "MongoDB"),
    "redis": ("key_value", "Redis"), "ioredis": ("key_value", "Redis"), "pymemcache": ("cache", "Memcached"),
    "memcached": ("cache", "Memcached"), "cachetools": ("cache", "In-process cache"),
    "neo4j": ("graph", "Neo4j"), "elasticsearch": ("search", "Elasticsearch"),
    "opensearch-py": ("search", "OpenSearch"),
    "celery": ("queue", "Celery"), "rq": ("queue", "RQ"), "kafka-python": ("queue", "Kafka"),
    "confluent-kafka": ("queue", "Kafka"), "kafkajs": ("queue", "Kafka"), "pika": ("queue", "RabbitMQ"),
    "amqplib": ("queue", "RabbitMQ"), "bullmq": ("queue", "BullMQ"), "bull": ("queue", "Bull"),
    "nats-py": ("queue", "NATS"),
    "pyjwt": ("auth", "JWT"), "python-jose": ("auth", "JWT"), "jsonwebtoken": ("auth", "JWT"),
    "authlib": ("auth", "OAuth (Authlib)"), "passport": ("auth", "Passport"), "next-auth": ("auth", "NextAuth"),
    "@clerk/nextjs": ("auth", "Clerk"), "fastapi-users": ("auth", "FastAPI Users"),
    "django-allauth": ("auth", "django-allauth"), "flask-login": ("auth", "Flask-Login"),
    "bcrypt": ("auth", "Password hashing"), "argon2-cffi": ("auth", "Password hashing"),
    "casbin": ("authz", "Casbin"), "pycasbin": ("authz", "Casbin"), "@casl/ability": ("authz", "CASL"),
    "django-guardian": ("authz", "django-guardian"),
    "slowapi": ("rate_limit", "SlowAPI"), "flask-limiter": ("rate_limit", "Flask-Limiter"),
    "express-rate-limit": ("rate_limit", "express-rate-limit"), "django-ratelimit": ("rate_limit", "django-ratelimit"),
    "@nestjs/throttler": ("rate_limit", "NestJS Throttler"),
    "pydantic": ("validation", "Pydantic"), "marshmallow": ("validation", "Marshmallow"),
    "zod": ("validation", "Zod"), "joi": ("validation", "Joi"), "class-validator": ("validation", "class-validator"),
    "graphene": ("graphql", "GraphQL"), "strawberry-graphql": ("graphql", "GraphQL"), "graphql": ("graphql", "GraphQL"),
    "graphql-core": ("graphql", "GraphQL"), "@apollo/server": ("graphql", "GraphQL"),
    "apollo-server": ("graphql", "GraphQL"),
    "grpcio": ("grpc", "gRPC"), "@grpc/grpc-js": ("grpc", "gRPC"),
    "websockets": ("websocket", "WebSocket"), "socket.io": ("websocket", "WebSocket"), "ws": ("websocket", "WebSocket"),
    "prometheus-client": ("metrics", "Prometheus"), "prom-client": ("metrics", "Prometheus"),
    "opentelemetry-api": ("tracing", "OpenTelemetry"), "opentelemetry-sdk": ("tracing", "OpenTelemetry"),
    "@opentelemetry/api": ("tracing", "OpenTelemetry"), "sentry-sdk": ("errors", "Sentry"),
    "@sentry/node": ("errors", "Sentry"), "@sentry/nextjs": ("errors", "Sentry"),
    "tenacity": ("retry", "tenacity"), "backoff": ("retry", "backoff"), "pybreaker": ("retry", "pybreaker"),
    "opossum": ("retry", "opossum"), "axios-retry": ("retry", "axios-retry"), "p-retry": ("retry", "p-retry"),
    "requests": ("http_client", "requests"), "httpx": ("http_client", "httpx"), "axios": ("http_client", "axios"),
    "aiohttp": ("http_client", "aiohttp"), "node-fetch": ("http_client", "node-fetch"),
    "helmet": ("security_headers", "helmet"), "secure": ("security_headers", "secure"),
}  # fmt: skip

# container image base name -> (concept, label)
IMAGES: dict[str, tuple[str, str]] = {
    "postgres": ("relational", "PostgreSQL"), "mysql": ("relational", "MySQL"), "mariadb": ("relational", "MariaDB"),
    "mongo": ("document", "MongoDB"), "redis": ("key_value", "Redis"), "valkey": ("key_value", "Valkey"),
    "memcached": ("cache", "Memcached"), "rabbitmq": ("queue", "RabbitMQ"), "kafka": ("queue", "Kafka"),
    "nats": ("queue", "NATS"), "elasticsearch": ("search", "Elasticsearch"), "opensearch": ("search", "OpenSearch"),
    "nginx": ("balancer", "nginx"), "haproxy": ("balancer", "HAProxy"), "traefik": ("balancer", "Traefik"),
    "caddy": ("balancer", "Caddy"), "envoy": ("balancer", "Envoy"), "minio": ("object_store", "MinIO"),
}  # fmt: skip
DATA_CONCEPTS = {"relational", "document", "key_value", "graph", "search"}

# line patterns: concept -> regex
LINE_PATTERNS: dict[str, re.Pattern] = {
    name: re.compile(rx, re.I if name not in {"route"} else 0)
    for name, rx in {
        "route": r"""(@\w+\.(get|post|put|patch|delete)\(|\b(app|router|api|r)\.(get|post|put|patch|delete)\(\s*['"/]|@(Get|Post|Put|Patch|Delete)Mapping|@(Get|Post|Put|Patch|Delete)\(|\.HandleFunc\()""",
        "health_path": r"""['"/](health|healthz|healthcheck|livez|readyz|ready|ping)\b""",
        "version_path": r"""['"/](api/)?v[0-9]+\b""",
        "auth_marker": r"""(get_current_user|current_user|login_required|isAuthenticated|requireAuth|OAuth2PasswordBearer|HTTPBearer|passport\.authenticate|headers\.get\(\s*['"]authorization|Header\([^)]*authorization|req(uest)?\.headers(\.|\[\s*['"])authorization)""",
        "authz_marker": r"""(has_permission|permission_required|require_role|roles_required|@Roles\(|hasRole|is_admin|check_permission|\brbac\b)""",
        "rate_limit": r"""(RateLimit|rate_limit|ratelimit|Throttl|limiter\.)""",
        "retry_marker": r"""(\bretry\b|backoff|circuit.?breaker|Retry\()""",
        "pagination": r"""\b(limit|offset|page_size|per_page|page|cursor|skip|take)\b""",
        "backup": r"""(pg_dump|mysqldump|mongodump|\bbackup\b|snapshot)""",
        "env_config": r"""(os\.environ|os\.getenv|process\.env|System\.getenv)""",
        "udp": r"""(SOCK_DGRAM|dgram\.createSocket|DatagramSocket|ListenPacket)""",
        "tcp": r"""(SOCK_STREAM|net\.createServer|net\.Listen\()""",
        "websocket_use": r"""(@\w+\.websocket|WebSocket\(|io\.on\()""",
        "http_call": r"""\b(requests|httpx)\.(get|post|put|patch|delete|request)\(|\baxios\.(get|post|put|patch|delete)\(|\bfetch\(\s*['"`]https?:""",
        "migration_tool": r"""(alembic|flyway|liquibase|knex\.migrate|prisma\s+migrate|manage\.py\s+migrate|rails\s+db:migrate)""",
        "replicas": r"""^\s*replicas:\s*([0-9]+)""",
        "autoscale": r"""(HorizontalPodAutoscaler|aws_autoscaling_group|autoscaling|minReplicas)""",
        "probe": r"""(readinessProbe|livenessProbe|startupProbe|^\s*healthcheck:|^\s*HEALTHCHECK\b)""",
        "balancer_config": r"""(upstream\s+\w+|proxy_pass|kind:\s*Ingress|aws_lb\b|aws_alb\b|aws_elb\b|load_?balancer)""",
        "cdn": r"""(aws_cloudfront|cloudflare|fastly|\bcdn\b)""",
        "replication": r"""(replica|standby|multi_az\s*=\s*true|read_replica|replication|primary_replica)""",
        "image": r"""^\s*image:\s*['"]?([\w./-]+)""",
        "from_image": r"""^\s*FROM\s+([\w./-]+)""",
    }.items()
}
CLIENT_CTOR = re.compile(
    r"(httpx\.(Async)?Client|requests\.Session|aiohttp\.ClientSession|axios\.create|urllib3\.PoolManager)\("
)
CLIENT_CALL = re.compile(
    r"\b\w*(client|session|http|api)\w*\.(get|post|put|patch|delete|request|stream)\(", re.I
)
MODULE_STATE = re.compile(
    r"^(sessions?|cache|_cache|users|state|store|_store|connections|clients)\s*(:[^=]+)?=\s*(\{\}|dict\(\)|\[\]|set\(\))"
)


@dataclass
class Model:
    """What was found. `marks` maps a concept to its evidence (path, line); `elements` are the named
    building blocks; `scanned` says how much was read."""

    elements: list[dict] = field(default_factory=list)
    marks: dict[str, list[tuple[str, int | None]]] = field(default_factory=dict)
    counts: dict[str, int] = field(default_factory=dict)
    route_files: dict[str, bool] = field(default_factory=dict)  # file -> mentions pagination
    untimed_calls: list[tuple[str, int]] = field(default_factory=list)
    replica_counts: list[int] = field(default_factory=list)
    scanned: int = 0
    truncated: bool = False

    def mark(self, concept: str, path: str, line: int | None = None) -> None:
        self.counts[concept] = self.counts.get(concept, 0) + 1
        rows = self.marks.setdefault(concept, [])
        if len(rows) < MAX_EVIDENCE and (path, line) not in rows:
            rows.append((path, line))

    def has(self, *concepts: str) -> bool:
        return any(self.counts.get(c) for c in concepts)

    def element(self, concept: str, label: str, path: str, line: int | None = None) -> None:
        for e in self.elements:
            if e["concept"] == concept and e["name"] == label:
                if len(e["evidence"]) < MAX_EVIDENCE:
                    e["evidence"].append({"path": path, "line": line})
                return
        self.elements.append({
            "concept": concept, "name": label, "label": "stated", "evidence": [{"path": path, "line": line}],
        })  # fmt: skip
        self.mark(concept, path, line)

    def names(self, concept: str) -> list[str]:
        return sorted({e["name"] for e in self.elements if e["concept"] == concept})


def _normalise(name: str) -> str:
    return name.lower().replace("_", "-").split("[")[0].strip()


def from_manifests(model: Model, manifests: list[dict]) -> None:
    for m in manifests:
        for dep in m.get("dependencies", []):
            hit = DEPENDENCIES.get(_normalise(dep.get("name", "")))
            if hit:
                model.element(hit[0], hit[1], m["path"])


def _scan_candidates(files: list[tuple[str, int]]) -> list[str]:
    out = []
    for rel, size in files:
        p = PurePosixPath(rel)
        if size > MAX_FILE_BYTES or SKIP_PARTS & {part.lower() for part in p.parts[:-1]}:
            continue
        if is_test_path(rel) or any(part.startswith("_tmp") for part in p.parts):
            continue
        name = p.name.lower()
        if (
            p.suffix.lower() in CODE_EXT | CONFIG_EXT
            or name in CONFIG_NAMES
            or name.startswith("dockerfile")
            or name.endswith(".dockerfile")
        ):
            out.append(rel)
    # configuration first, so a cap never drops the deployment files
    out.sort(key=lambda r: (PurePosixPath(r).suffix.lower() in CODE_EXT, r))
    return out


def _image_hit(model: Model, rel: str, n: int, image: str) -> None:
    base = image.rsplit("/", 1)[-1].split(":")[0].lower()
    hit = IMAGES.get(base)
    if hit:
        model.element(hit[0], hit[1], rel, n)


def scan(model: Model, root, files: list[tuple[str, int]]) -> None:
    """One bounded read of each candidate file. Locations only are kept."""
    names = {rel.lower() for rel, _ in files}
    for rel in names:
        suffix = PurePosixPath(rel).suffix
        if suffix == ".graphql" or suffix == ".gql":
            model.mark("api_description", rel)
        elif suffix == ".proto":
            model.mark("api_description", rel)
            model.mark("grpc", rel)
        elif PurePosixPath(rel).name in {
            "openapi.json",
            "openapi.yaml",
            "openapi.yml",
            "swagger.json",
            "swagger.yaml",
        }:
            model.mark("api_description", rel)
        parts = rel.split("/")
        if (
            "alembic" in parts
            or "migrations" in parts
            or "db/migrate" in rel
            or rel.endswith("schema.prisma")
        ):
            model.mark("migration_dir", rel)
    candidates = _scan_candidates(files)
    if len(candidates) > MAX_FILES:
        candidates, model.truncated = candidates[:MAX_FILES], True
    for rel in candidates:
        text = read_text_regular(root / rel, MAX_FILE_BYTES)
        if text is None:
            continue
        model.scanned += 1
        is_code = PurePosixPath(rel).suffix.lower() in CODE_EXT
        has_route = False
        paginates = False
        lines = text.splitlines()
        client = _client_state(lines) if is_code else None
        for n, line in enumerate(lines, start=1):
            if len(line) > 400:
                continue
            _scan_line(model, rel, n, line, is_code, client)
            if is_code and LINE_PATTERNS["route"].search(line):
                has_route = True
            if is_code and LINE_PATTERNS["pagination"].search(line):
                paginates = True
        if has_route:
            model.route_files[rel] = paginates


def _client_state(lines: list[str]) -> str | None:
    """How the HTTP clients built in this file were configured: 'timed' when every construction sets a timeout
    (on its line or the next three), 'untimed' when one does not, None when the file builds no client."""
    state = None
    for i, line in enumerate(lines):
        if CLIENT_CTOR.search(line):
            timed = any("timeout" in x.lower() for x in lines[i : i + 4])
            state = "untimed" if (not timed or state == "untimed") else "timed"
    return state


def _scan_line(
    model: Model, rel: str, n: int, line: str, is_code: bool, client: str | None = None
) -> None:
    if "re.compile(" in line or 'r"""' in line or "r'''" in line:
        return  # a regular-expression literal describes a pattern, it is not the construct itself
    pats = LINE_PATTERNS
    if is_code:
        if pats["route"].search(line):
            model.mark("route", rel, n)
            if pats["version_path"].search(line):
                model.mark("version_path", rel, n)
            if pats["health_path"].search(line):
                model.mark("health_path", rel, n)
        elif (
            pats["health_path"].search(line)
            and pats["version_path"].search(line) is None
            and "health" in line.lower()
        ):
            model.mark("health_path", rel, n)
        for concept in (
            "auth_marker",
            "authz_marker",
            "rate_limit",
            "retry_marker",
            "udp",
            "tcp",
            "websocket_use",
            "env_config",
        ):
            if pats[concept].search(line):
                model.mark(concept, rel, n)
        if pats["http_call"].search(line):
            model.mark("http_call", rel, n)
            if "timeout" not in line.lower():
                model.untimed_calls.append((rel, n))
        elif CLIENT_CTOR.search(line):
            model.mark(
                "http_call", rel, n
            )  # a client is built here; its calls are judged by how it was built
            if client == "untimed" and "timeout" not in line.lower():
                model.untimed_calls.append((rel, n))
        elif client and CLIENT_CALL.search(line):
            model.mark("http_call", rel, n)
            if client == "untimed" and "timeout" not in line.lower():
                model.untimed_calls.append((rel, n))
        if MODULE_STATE.match(line):
            model.mark("module_state", rel, n)
        if pats["version_path"].search(line) and "prefix" in line.lower():
            model.mark("version_path", rel, n)
        return
    # configuration, scripts, Dockerfiles
    for concept in (
        "probe",
        "autoscale",
        "balancer_config",
        "cdn",
        "replication",
        "backup",
        "migration_tool",
    ):
        if pats[concept].search(line):
            model.mark(concept, rel, n)
    m = pats["replicas"].match(line)
    if m:
        model.replica_counts.append(int(m.group(1)))
        model.mark("replicas", rel, n)
    m = pats["image"].match(line) or pats["from_image"].match(line)
    if m:
        _image_hit(model, rel, n, m.group(1))
    if rel.lower().endswith("dockerfile") or "dockerfile" in rel.lower():
        if pats["probe"].search(line):
            model.mark("probe", rel, n)
    if pats["env_config"].search(line):
        model.mark("env_config", rel, n)


def build(root, facts: dict, files: list[tuple[str, int]]) -> Model:
    model = Model()
    from_manifests(model, facts.get("manifests", []))
    for rel in facts.get("containers", {}).get("dockerfiles", []):
        model.mark("dockerfile", rel)
    for rel in facts.get("containers", {}).get("compose_files", []):
        model.mark("compose", rel)
    scan(model, root, files)
    return model
