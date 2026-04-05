from collections.abc import Iterable

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.db.session import get_db
from app.models import User, UserRole, UserStatus

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_token(token, expected_token_type="access")
        user_id = int(payload["sub"])
    except Exception as exc:  # pragma: no cover - normalized below
        raise credentials_error from exc

    user = await db.scalar(
        select(User).where(User.id == user_id, User.is_deleted.is_(False))
    )
    if user is None:
        raise credentials_error

    if payload.get("ver", 0) != user.token_version:
        raise credentials_error

    if user.status == UserStatus.INACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive.",
        )

    return user


def enforce_password_change_requirement(current_user: User) -> User:
    if (
        current_user.role in {UserRole.ANALYST, UserRole.VIEWER}
        and current_user.must_change_password
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Password change required before accessing this resource.",
        )
    return current_user


def require_roles(allowed_roles: Iterable[UserRole]):
    allowed = set(allowed_roles)

    async def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
        return enforce_password_change_requirement(current_user)

    return dependency


viewer_required = require_roles(
    [UserRole.VIEWER, UserRole.ANALYST, UserRole.ADMIN]
)
analyst_required = require_roles([UserRole.ANALYST, UserRole.ADMIN])
admin_required = require_roles([UserRole.ADMIN])
