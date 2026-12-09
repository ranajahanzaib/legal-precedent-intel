from datetime import date
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = ""
    redis_url: str = ""
    courtlistener_api_token: SecretStr | None = None
    courtlistener_base_url: str = "https://www.courtlistener.com/api/rest/v4"
    cors_allowed_origins: str = (
        "http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000,http://127.0.0.1:3001,http://localhost:3006,http://127.0.0.1:3006"
    )
    data_directory: str = "./datasets"
    treatment_rules_path: str = ""
    dataset_snapshot_date: date = date(2026, 6, 30)
    default_court: str = "ca9"
    default_start_date: date = date(2020, 1, 1)
    default_end_date: date = date(2026, 12, 31)
    max_primary_opinions: int = Field(default=5000, ge=1)
    max_download_bytes: int = Field(default=0, ge=0)
    api_request_budget: int = Field(default=100, ge=0)
    embedding_model: str | None = None
    embedding_model_revision: str | None = None
    enable_semantic_search: bool = False
    enable_external_citation_lookup: bool = True
    auth_mode: Literal["local"] = "local"
    session_secret: SecretStr = SecretStr("")
    brief_retention_days: int | None = Field(default=30, ge=1)
    log_level: str = "INFO"
    max_input_characters: int = Field(default=64000, ge=1, le=64000)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def validate_date_range(self) -> "Settings":
        if self.default_end_date < self.default_start_date:
            raise ValueError("DEFAULT_END_DATE must be on or after DEFAULT_START_DATE")
        if (
            self.auth_mode == "session"
            and self.session_secret.get_secret_value() == ""
        ):
            raise ValueError("Set SESSION_SECRET before enabling session authentication")
        return self

    @property
    def provider_token(self) -> str | None:
        return (
            self.courtlistener_api_token.get_secret_value()
            if self.courtlistener_api_token
            else None
        )


settings = Settings()
