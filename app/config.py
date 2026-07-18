"""Application settings loaded from environment / .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the measurement service."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_name: str = "Aso Measurement Service"
    app_env: str = "local"
    debug: bool = True

    # Server
    host: str = "0.0.0.0"
    port: int = 8200

    # Security / integration
    shared_secret: str = "change-me-to-a-long-random-string"
    bagisto_callback_url: str = ""

    # Estimator
    default_method: str = "auto"
    openai_api_key: str = ""
    openai_organization: str = ""
    openai_model: str = "gpt-4o-mini"
    model_path: str = ""

    # Frontend / misc
    cors_origins: str = "*"
    calculating_min_ms: int = 1800

    # Storefront origin allowed to embed the wizard in an iframe. Drives the
    # CSP `frame-ancestors` header. Empty = only same-origin framing is allowed.
    # e.g. https://asosignature.com
    storefront_origin: str = ""

    # Data-use / disclaimer. Surfaced to the wizard so its acknowledgement copy
    # can link to the live policy. Leave empty to hide the link.
    privacy_policy_url: str = ""

    # Training data capture: every completed profile is appended as one JSONL line
    # to this path (anthropometric numbers only, no PII). Empty disables capture.
    submissions_log_path: str = "data/submissions.jsonl"

    @property
    def cors_origin_list(self) -> list[str]:
        raw = (self.cors_origins or "").strip()

        if not raw or raw == "*":
            return ["*"]

        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @property
    def has_openai(self) -> bool:
        return bool(self.openai_api_key.strip())

    @property
    def has_trained_model(self) -> bool:
        import os

        return bool(self.model_path.strip()) and os.path.exists(self.model_path.strip())


@lru_cache
def get_settings() -> Settings:
    """Cached settings accessor."""

    return Settings()
