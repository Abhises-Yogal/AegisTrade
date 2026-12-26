from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from environment variables or backend/.env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret: str = Field(min_length=32)  # refuse weak signing keys at start-up
    pii_key: str  # base64, 32 bytes -> AES-256-GCM key for PII encryption
    hmac_key: str  # base64, 32 bytes -> key for the email lookup hash
    audit_hmac_key: str  # base64, 32 bytes -> signs audit-log entries (keep it out of the database)

    jwt_issuer: str = "paper-trading"
    jwt_audience: str = "paper-trading-api"
    access_ttl_min: int = 15
    refresh_ttl_days: int = 7
    max_failed_attempts: int = 5
    lockout_minutes: int = 15


settings = Settings()  # type: ignore[call-arg]
