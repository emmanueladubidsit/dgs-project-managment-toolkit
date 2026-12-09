# System design analysis rules

Generated from `backend/app/services/system_design/rules.py` (ADR 0023). A test fails if this file drifts.

| Rule | Effect | Tier | Usual severity | What it reports |
|---|---|---|---|---|
| `design.in_memory_state` | signal | advisory | low | Module-level mutable state (sessions, caches) that would differ between instances. |
| `design.no_api_description` | advice | advisory | low | Three or more endpoints and no OpenAPI, GraphQL or protobuf description. |
| `design.no_api_versioning` | advice | advisory | low | Five or more endpoints and no version in any path. |
| `design.no_authentication` | policy | provisional | medium | The code serves endpoints but no authentication library or marker was found. |
| `design.no_authorisation` | policy | provisional | medium | Authentication was found but no role, permission or scope check. |
| `design.no_backup_evidence` | advice | advisory | low | A data store and no backup command or schedule in the repository. |
| `design.no_cache` | advice | advisory | low | A request rate supplied by the owner is high and no cache was found. |
| `design.no_health_check` | advice | advisory | low | A service with endpoints and no health endpoint, HEALTHCHECK or probe. |
| `design.no_input_validation` | advice | advisory | low | A service with endpoints and no validation library. |
| `design.no_metrics_or_tracing` | advice | advisory | low | A service and no metrics, tracing or error-tracking library. |
| `design.no_migrations` | advice | advisory | low | A relational data store and no migration tool or folder. |
| `design.no_rate_limiting` | advice | advisory | low | A service with endpoints and no rate-limiting library or marker. |
| `design.no_retry_or_breaker` | advice | advisory | low | Outbound HTTP calls and no retry, back-off or circuit-breaker library or marker. |
| `design.outbound_call_no_timeout` | signal | advisory | medium | An HTTP client call on a line with no timeout. |
| `design.replicas_without_balancer` | signal | advisory | low | More than one replica is configured and no balancer, ingress or proxy was found. |
| `design.single_database_instance` | signal | advisory | medium | One database container and no replica, standby or managed-service setting. |
| `design.single_instance` | signal | advisory | low | Deployment configuration runs one instance of the service, with no replicas or autoscaling. |
| `design.unpaginated_list` | signal | advisory | low | Files that define routes and mention no limit, page or cursor. |

Every rule is advisory or provisional until a labelled corpus proves it precise (ADR 0019 D).
