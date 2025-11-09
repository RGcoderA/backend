# app/core/config.py
from functools import lru_cache
from pydantic import BaseSettings, AnyHttpUrl, validator
from typing import List, Optional
import secrets
import os


class Settings(BaseSettings):
    APP_NAME: str = "DealBridge"
    ENV: str = os.getenv("ENV", "local")
    DEBUG: bool = True

    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./dealbridge.db")
    SQL_ECHO: bool = False

    # Security / Auth
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", secrets.token_urlsafe(32))
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # CORS
    BACKEND_CORS_ORIGINS: List[AnyHttpUrl] = []

    # Business defaults
    DEFAULT_COMMISSION_PERCENT: float = 0.02  # 2%
    DEFAULT_CURRENCY: str = "CAD"
    DEFAULT_COUNTRY: str = "Canada"

    # Admin bootstrap (optional)
    ADMIN_EMAIL: str = os.getenv("ADMIN_EMAIL", "admin@example.com")
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "admin123!")

    class Config:
        case_sensitive = True

    @validator("DATABASE_URL")
    def normalize_sqlite(cls, v: str) -> str:
        # Allow sqlite file and memory URLs
        if v.startswith("sqlite://") and not v.startswith("sqlite:///"):
            # Ensure triple slash format for sqlite relative file
            v = "sqlite:///./dealbridge.db"
        return v


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
