import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8000"))
    jwt_secret: str = os.getenv("JWT_SECRET", "echocrm-dev-secret-change-in-production")
    jwt_expire_hours: int = int(os.getenv("JWT_EXPIRE_HOURS", "168"))
    database_path: str = os.getenv("DATABASE_PATH", "./echocrm.db")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    cors_origins: str = os.getenv("CORS_ORIGINS", "*")


def get_settings() -> Settings:
    return Settings(
        app_env=os.getenv("APP_ENV", "development"),
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        jwt_secret=os.getenv("JWT_SECRET", "echocrm-dev-secret-change-in-production"),
        jwt_expire_hours=int(os.getenv("JWT_EXPIRE_HOURS", "168")),
        database_path=os.getenv("DATABASE_PATH", "./echocrm.db"),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash"),
        cors_origins=os.getenv("CORS_ORIGINS", "*"),
    )
