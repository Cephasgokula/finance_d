from datetime import UTC, datetime, timedelta

import bcrypt
from jose import JWTError, jwt

from app.core.config import get_settings

settings = get_settings()


def get_password_hash(password: str) -> str:
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def _create_token(
    subject: str,
    expires_delta: timedelta,
    token_type: str,
    token_version: int = 0,
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": subject,
        "type": token_type,
        "ver": token_version,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def create_access_token(subject: str, token_version: int = 0) -> str:
    return _create_token(
        subject,
        timedelta(minutes=settings.access_token_expire_minutes),
        "access",
        token_version=token_version,
    )


create_access_token.expires_in_seconds = (  # type: ignore[attr-defined]
    settings.access_token_expire_minutes * 60
)


def create_refresh_token(subject: str, token_version: int = 0) -> str:
    return _create_token(
        subject,
        timedelta(days=settings.refresh_token_expire_days),
        "refresh",
        token_version=token_version,
    )


def decode_token(token: str, expected_token_type: str) -> dict:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm],
        )
    except JWTError as exc:  # pragma: no cover - pass-through wrapper
        raise ValueError("Invalid token.") from exc

    if payload.get("type") != expected_token_type:
        raise ValueError("Unexpected token type.")
    if not payload.get("sub"):
        raise ValueError("Token subject missing.")
    return payload
