"""All settings, read from the environment once and validated. Empty variables count as unset."""
from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_ignore_empty=True, extra="ignore")

    database_url: str | None = None
    forge_log_level: str = "INFO"
    otel_exporter_otlp_endpoint: str | None = None  # unset = traces are not exported

    neon_auth_base_url: str | None = None
    neon_auth_jwks_url: str | None = None
    forge_dev_no_auth: bool = False

    aws_endpoint_url_s3: str | None = None
    aws_region: str | None = None
    forge_s3_public_endpoint: str | None = None  # for download links, if browsers use another host name
    forge_bucket: str | None = None
    s3_bucket: str | None = None  # what `neon env pull` writes

    neon_ai_gateway_base_url: str | None = None
    neon_ai_gateway_token: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    forge_model: str | None = None
    forge_llm_timeout: float = Field(120, gt=0)
    forge_llm_retries: int = Field(2, ge=0, le=5)
    forge_planner_model: str | None = None  # per-role overrides of forge_model
    forge_coder_model: str | None = None
    forge_reviewer_model: str | None = None
    forge_max_revisions: int = Field(2, ge=0, le=5)  # times the reviewer may send work back

    forge_max_parallel: int = Field(3, ge=1, le=50)
    forge_max_steps: int = Field(25, ge=1, le=200)
    forge_max_tokens: int = Field(200_000, ge=1000)  # per run
    forge_max_seconds: int = Field(900, ge=10)  # per run
    forge_max_active_runs: int = Field(2, ge=1)  # per user
    forge_max_runs_per_hour: int = Field(20, ge=1)  # per user
    sandbox_image: str = "forge-sandbox:latest"
    cors_origins: str = "http://localhost:5173"

    @property
    def jwks_url(self) -> str | None:
        base = (self.neon_auth_base_url or "").rstrip("/")
        return self.neon_auth_jwks_url or (f"{base}/.well-known/jwks.json" if base else None)

    @property
    def bucket(self) -> str:
        return self.forge_bucket or self.s3_bucket or "workspaces"

    @property
    def model(self) -> str:
        # each provider needs a default it actually serves
        return self.forge_model or ("gpt-oss-120b" if self.neon_ai_gateway_base_url else "gpt-5-mini")

    def model_for(self, role: str) -> str:
        return getattr(self, f"forge_{role}_model", None) or self.model

    def problems(self) -> list[str]:
        """What would make every request or run fail. Checked at startup."""
        found = []
        if not self.database_url:
            found.append("DATABASE_URL is not set")
        if not self.jwks_url and not self.forge_dev_no_auth:
            found.append("NEON_AUTH_BASE_URL is not set (or FORGE_DEV_NO_AUTH=1 for local use)")
        if self.neon_ai_gateway_base_url and not self.neon_ai_gateway_token:
            found.append("NEON_AI_GATEWAY_BASE_URL is set but NEON_AI_GATEWAY_TOKEN is not")
        if not self.neon_ai_gateway_base_url and not self.openai_api_key:
            found.append("no LLM configured: set the NEON_AI_GATEWAY_* pair or OPENAI_API_KEY")
        return found


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
