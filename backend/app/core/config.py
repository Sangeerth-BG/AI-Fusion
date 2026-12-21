from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore", case_sensitive=False)
    database_host: str = "localhost"
    database_port: int = 5432
    database_name: str = "ai_shield_fusion"
    database_user: str = "ai_shield_app"
    database_password: SecretStr = SecretStr("")
    jwt_secret: SecretStr = SecretStr("")
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    cors_origins: list[str] = ["http://localhost:5173"]
    cookie_secure: bool = False
    max_upload_bytes: int = Field(default=5 * 1024 * 1024, ge=1024)
    max_batch_rows: int = Field(default=500, ge=1, le=10000)
    login_attempts: int = Field(default=5, ge=1)
    login_window_seconds: int = Field(default=300, ge=1)
    test_database_name: str = "ai_shield_fusion_test"

    @field_validator("cors_origins")
    @classmethod
    def restricted_origins(cls, value):
        if "*" in value:
            raise ValueError("Explicit CORS origins are required for cookie authentication")
        return value

    @property
    def database_url(self):
        return URL.create("postgresql+psycopg", username=self.database_user,
                          password=self.database_password.get_secret_value(), host=self.database_host,
                          port=self.database_port, database=self.database_name)

    def validate_secrets(self):
        if len(self.jwt_secret.get_secret_value()) < 32:
            raise ValueError("Set JWT_SECRET to at least 32 random characters in .env")
        if not self.database_password.get_secret_value():
            raise ValueError("Set DATABASE_PASSWORD in .env")


@lru_cache
def get_settings():
    return Settings()
