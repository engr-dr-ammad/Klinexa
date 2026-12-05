"""Runtime configuration, read from environment variables."""
import os
import secrets
import warnings


def _normalize_db_url(url: str) -> str:
    """Hosting providers (Render, Heroku…) hand out postgres:// URLs; SQLAlchemy needs the psycopg 3 driver name."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


class Settings:
    APP_NAME: str = "Klinexa"
    VERSION: str = "1.0.0"
    DATABASE_URL: str = _normalize_db_url(os.getenv("KLINEXA_DATABASE_URL", "sqlite:///./klinexa.db"))
    SECRET_KEY: str = os.getenv("KLINEXA_SECRET_KEY", "")
    TOKEN_EXPIRE_MINUTES: int = int(os.getenv("KLINEXA_TOKEN_EXPIRE_MINUTES", "480"))
    CORS_ORIGINS: list[str] = [
        o.strip()
        for o in os.getenv("KLINEXA_CORS_ORIGINS", "http://localhost:5173,http://localhost:8080").split(",")
        if o.strip()
    ]
    # AI provider: "offline" (built-in rule engine), "anthropic" or "openai"
    LLM_PROVIDER: str = os.getenv("KLINEXA_LLM_PROVIDER", "offline").lower()
    LLM_MODEL: str = os.getenv("KLINEXA_LLM_MODEL", "")
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    DEFAULT_CURRENCY: str = os.getenv("KLINEXA_CURRENCY", "RSD")
    VAT_RATE: float = float(os.getenv("KLINEXA_VAT_RATE", "0"))  # medical services are usually VAT-exempt in RS/EU
    CLINIC_NAME: str = os.getenv("KLINEXA_CLINIC_NAME", "Klinexa Clinic")
    CLINIC_PHONE: str = os.getenv("KLINEXA_CLINIC_PHONE", "+381 11 000 0000")
    WORKDAY_START_HOUR: int = int(os.getenv("KLINEXA_WORKDAY_START", "8"))
    WORKDAY_END_HOUR: int = int(os.getenv("KLINEXA_WORKDAY_END", "16"))
    SEED_DEMO_DATA: bool = os.getenv("KLINEXA_SEED_DEMO", "true").lower() == "true"


settings = Settings()

if not settings.SECRET_KEY:
    settings.SECRET_KEY = secrets.token_urlsafe(48)
    warnings.warn(
        "KLINEXA_SECRET_KEY is not set; using a random key. Tokens will be invalid after restart. "
        "Set KLINEXA_SECRET_KEY in production."
    )
