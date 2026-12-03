"""Rule-based integration hints. Each one is derived from a stated fact and labelled as a rule,
separate from any AI proposal. Nothing is stated that the facts do not support."""

FRONTEND = {"Next.js", "React", "Vue", "Svelte", "Nuxt", "Angular"}


def integration_hints(facts: dict) -> list[dict]:
    hints: list[dict] = []

    def add(rule: str, evidence: str, hint: str) -> None:
        hints.append({"source": "rule", "rule": rule, "evidence": evidence, "hint": hint})

    containers = facts.get("containers", {})
    if containers.get("dockerfiles"):
        add(
            "dockerfile",
            containers["dockerfiles"][0],
            "A Dockerfile exists, so the project could run as a container alongside the "
            "workspace's docker-compose services.",
        )
    if containers.get("compose_files"):
        add(
            "compose",
            containers["compose_files"][0],
            "A compose file exists; its services could be reviewed for reuse or merged "
            "with this workspace's compose setup.",
        )
    if facts.get("api_descriptions"):
        add(
            "openapi",
            facts["api_descriptions"][0],
            "An OpenAPI/Swagger description exists, so an API client could be generated from it.",
        )
    if "GitHub Actions" in facts.get("ci", []):
        add(
            "github_actions",
            ".github/workflows",
            "GitHub Actions workflows exist and could be reused for continuous integration.",
        )
    tools = set(facts.get("tools", []))
    frameworks = set(facts.get("frameworks", []))
    manifest_types = {m["type"] for m in facts.get("manifests", [])}
    if "uv" in tools or ("python" in manifest_types and "FastAPI" in frameworks):
        add(
            "python_uv_fastapi",
            "uv.lock" if "uv" in tools else "FastAPI dependency",
            "The Python tooling matches the workspace backend (uv, FastAPI), so it could "
            "share conventions with it.",
        )
    elif "python" in manifest_types:
        add(
            "python",
            "Python manifest",
            "A Python manifest exists; it could be run under uv alongside the workspace backend.",
        )
    if frameworks & FRONTEND:
        add(
            "frontend",
            ", ".join(sorted(frameworks & FRONTEND)),
            "A web front-end framework is used, which fits the workspace's Next.js front end "
            "if components are to be shared.",
        )
    if facts.get("tests", {}).get("test_file_count"):
        add(
            "tests",
            f"{facts['tests']['test_file_count']} test files",
            "Automated tests exist and could be run in this workspace's checks.",
        )
    if facts.get("licence") is None:
        add(
            "no_licence",
            "no licence file found",
            "No licence file was found; confirm the terms of use before adopting the code.",
        )
    return hints
