from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="BYTEBLASTER_", env_ignore_empty=True, extra="ignore"
    )

    database_url: str = "postgresql+asyncpg://byteblaster:byteblaster@localhost:5432/byteblaster"
    storage_dir: Path = Path("/data/sounds")
    # Read-only local library bind-mounted from the host `./sounds` folder.
    # Top-level subfolders act as categories; browsed via the Explore "Local" tab.
    local_sounds_dir: Path = Path("/sounds")
    max_upload_bytes: int = 25 * 1024 * 1024  # 25 MB

    # CORS origins for dev (vite). Comma-separated env var.
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    # IPs (peer addresses) we trust to forward client IP via X-Forwarded-For.
    # Leave empty in dev to use request.client.host directly.
    trusted_proxies: list[str] = Field(default_factory=list)

    # Per-user rate limits. Superadmins are exempt. Set the count to 0 to disable.
    rate_limit_plays: int = 5
    rate_limit_window_seconds: int = 10
    rate_limit_stopall: int = 3
    rate_limit_stopall_window_seconds: int = 5
    rate_limit_votes: int = 3
    rate_limit_votes_window_seconds: int = 5
    # Client-reported badge actions (skin/mute). Kept tight: forging is pointless
    # (idempotent), so this just caps spam of the report endpoint.
    rate_limit_badge_action: int = 10
    rate_limit_badge_action_window_seconds: int = 10

    # Optional OpenAI-compatible DSPy model used by AI-evaluated badges.
    # Leave the model unset to disable AI badge evaluation.
    # Master kill-switch: set to false to disable AI badges even when a model
    # is configured. When true, AI badges still require ai_model to be set.
    ai_enabled: bool = True
    ai_model: str | None = None
    ai_endpoint: HttpUrl | None = None
    ai_access_token: SecretStr | None = None

    @property
    def ai_badges_enabled(self) -> bool:
        token = self.ai_access_token.get_secret_value() if self.ai_access_token else ""
        return bool(self.ai_model and self.ai_endpoint and token)


@lru_cache
def get_settings() -> Settings:
    return Settings()
