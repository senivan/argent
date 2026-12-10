from typing import Literal

from pydantic import Field, HttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ARGENT_", hide_input_in_errors=True)

    db_host: str = "127.0.0.1"
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: str = "argent"
    db_user: str = "argent"
    db_password: SecretStr
    barcode_upcitemdb_enabled: bool = False
    immich_url: HttpUrl | None = None
    immich_api_key: SecretStr | None = Field(default=None, validation_alias="IMMICH_API_KEY")
    media_token: SecretStr | None = None
    media_staging_dir: str = "/tmp/argent-media-staging"
    media_max_upload_bytes: int = Field(default=536870912, gt=0)

    @field_validator("immich_url", mode="before")
    @classmethod
    def empty_immich_url(cls, value):
        return value or None

    @field_validator("immich_url")
    @classmethod
    def canonical_immich_url(cls, value):
        if value and (
            value.username
            or value.password
            or value.query
            or value.fragment
            or value.path not in ("", "/")
        ):
            raise ValueError(
                "Use the canonical Immich server origin without credentials or an API path."
            )
        return value

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @field_validator("db_password")
    @classmethod
    def require_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("Database password must be set")
        return value
