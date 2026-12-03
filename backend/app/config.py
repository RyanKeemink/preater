from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from app.constants import (
    MAX_SESSION_TTL_SECONDS,
    SESSION_HASH_KEY_MIN_DISTINCT_CHARACTERS,
    SESSION_HASH_KEY_MIN_LENGTH,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Validated runtime configuration loaded from environment variables or the project .env."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    database_path: Path = Path("backend/data/solar.db")
    database_url: str | None = None
    session_hash_key: SecretStr
    session_ttl_seconds: int = Field(gt=0, le=MAX_SESSION_TTL_SECONDS)
    cookie_secure: bool

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str | None) -> str | None:
        """Accept PostgreSQL URLs for shared deployments and reject other URL schemes."""
        if value is None or not value.strip():
            return None
        try:
            drivername = make_url(value).drivername
        except ArgumentError as exc:
            raise ValueError("DATABASE_URL must be a valid PostgreSQL connection URL") from exc
        if drivername not in {"postgres", "postgresql", "postgresql+psycopg"}:
            raise ValueError("DATABASE_URL must use PostgreSQL")
        return value

    @field_validator("session_hash_key")
    @classmethod
    def validate_session_hash_key(cls, value: SecretStr) -> SecretStr:
        """Require a high-entropy session hashing key; returns the validated key."""
        secret = value.get_secret_value()
        if (
            len(secret) < SESSION_HASH_KEY_MIN_LENGTH
            or len(set(secret)) < SESSION_HASH_KEY_MIN_DISTINCT_CHARACTERS
        ):
            raise ValueError("SESSION_HASH_KEY must be at least 64 characters of random data")
        return value


settings = Settings()
