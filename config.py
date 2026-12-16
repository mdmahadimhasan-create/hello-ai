from functools import lru_cache
from pydantic import EmailStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    APP_NAME: str = "HELLO AI API"
    ENVIRONMENT: str = "development"
    SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_MINUTES: int = 15
    REFRESH_TOKEN_DAYS: int = 14
    DATABASE_URL: str
    INTEGRATION_KEY: str = ""
    REDIS_URL: str = "redis://localhost:6379/0"
    GOOGLE_CLIENT_ID: str = ""
    SUPER_ADMIN_EMAIL: EmailStr
    CORS_ORIGINS: list[str] = ["http://localhost:5500", "http://127.0.0.1:5500"]
    UPLOAD_DIR: str = "uploads/receipts"
    MAX_UPLOAD_BYTES: int = 5 * 1024 * 1024
    AUTO_CREATE_TABLES: bool = False
    FREE_TRIAL_HOURS: int = 72
    FREE_TRIAL_CREDITS: int = 30
    DAILY_FREE_CREDITS: int = 10

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("SECRET_KEY must contain at least 32 characters")
        return value

@lru_cache
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
