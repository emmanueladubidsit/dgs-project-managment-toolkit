"""Environment-based configuration. Values come from environment variables or backend/.env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "DGS Project & Engineering Intelligence Workspace"
    app_version: str = "0.1.0"
    database_url: str = "postgresql+psycopg://dgs:dgs_local_dev@localhost:5433/dgs_workspace"
    test_database_url: str = (
        "postgresql+psycopg://dgs:dgs_local_dev@localhost:5433/dgs_workspace_test"
    )
    cors_origins: str = "http://localhost:3010,http://127.0.0.1:3010"
    log_level: str = "INFO"
    # Voice: "auto" uses local Whisper when installed; "none" disables transcription.
    transcription_provider: str = "auto"
    whisper_model: str = "base"
    # "delete" removes audio as soon as it is transcribed; "keep" retains it until you delete it.
    voice_retention: str = "delete"
    recordings_dir: str = "data/recordings"
    max_upload_mb: int = 50
    # AI assistant defaults (overridable in Administration). The key is only ever read from env.
    ai_provider: str = "disabled"  # disabled | openai_compatible | manual
    ai_base_url: str = ""
    ai_model: str = ""
    ai_api_key: str = ""
    # Connected codebases: background sync interval (0 disables the background loop).
    sync_interval_seconds: int = 180
    # Recommended folder for technical projects; "Discover projects" scans it. Overridable in
    # Administration (stored as the "projects" system setting).
    projects_root: str = "~/Projects"

    # GitHub repository analyzer (ADR 0013): shallow clone of a public repo on user request only.
    repo_analyzer_enabled: bool = True
    repo_analyzer_workdir: str = "data/repo-analyzer"
    repo_analyzer_max_mb: int = 200
    repo_analyzer_max_files: int = 20000
    repo_analyzer_clone_timeout: int = 120
    # An analysis whose last status change is older than this is treated as interrupted.
    repo_analyzer_stale_minutes: int = 20
    # Host names the whole API accepts in the Host header (DNS-rebinding guard). The default
    # adds host.docker.internal because the containerised web proxies to the API under that name.
    allowed_hosts: str = "localhost,127.0.0.1,[::1],host.docker.internal"

    @property
    def allowed_host_list(self) -> list[str]:
        return [h.strip().lower() for h in self.allowed_hosts.split(",") if h.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
