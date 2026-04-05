import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"


def _load_env_file() -> None:
    if not ENV_FILE.exists():
        return

    for raw_line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        if not key or key in os.environ:
            continue

        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        os.environ[key] = value


def _get_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(slots=True)
class Settings:
    database_url: str
    secret_key: str
    algorithm: str
    access_token_expire_minutes: int
    refresh_token_expire_days: int
    app_name: str
    debug: bool
    log_level: str
    allowed_origins: list[str]
    default_admin_name: str
    default_admin_email: str
    default_admin_password: str
    enable_seed_data: bool


@lru_cache
def get_settings() -> Settings:
    _load_env_file()
    return Settings(
        database_url=os.getenv(
            "DATABASE_URL",
            "sqlite:///./finance_dashboard.db",
        ),
        secret_key=os.getenv(
            "SECRET_KEY",
            "your-super-secret-key-change-this-in-production",
        ),
        algorithm=os.getenv("ALGORITHM", "HS256"),
        access_token_expire_minutes=int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
        ),
        refresh_token_expire_days=int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")),
        app_name=os.getenv("APP_NAME", "Finance Dashboard API"),
        debug=_get_bool(os.getenv("DEBUG"), False),
        log_level=os.getenv("LOG_LEVEL", "info"),
        allowed_origins=[
            origin.strip()
            for origin in os.getenv(
                "ALLOWED_ORIGINS",
                "http://localhost:3000,http://localhost:8000,http://localhost:8080",
            ).split(",")
            if origin.strip()
        ],
        default_admin_name=os.getenv("DEFAULT_ADMIN_NAME", "System Administrator"),
        default_admin_email=os.getenv("DEFAULT_ADMIN_EMAIL", "admin@company.com"),
        default_admin_password=os.getenv("DEFAULT_ADMIN_PASSWORD", "admin123"),
        enable_seed_data=_get_bool(os.getenv("ENABLE_SEED_DATA"), True),
    )
