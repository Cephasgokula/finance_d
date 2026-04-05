from math import ceil

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import admin_required
from app.core.security import get_password_hash
from app.db.session import get_db
from app.models import User, UserRole, UserStatus
from app.schemas.user import (
    PasswordResetRequest,
    UserCreate,
    UserListResponse,
    UserResponse,
    UserStatusUpdate,
)

router = APIRouter(prefix="/users", tags=["Users"])


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED, summary="Create a user")
async def create_user(
    payload: UserCreate,
    _: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """
    Create a new user account with the given role.

    **Roles:** ADMIN only

    - ANALYST and VIEWER accounts will have `must_change_password = true` and must set a new password on first login.
    - `400` — email is already registered
    """
    email = payload.email.strip().lower()
    existing_user = await db.scalar(
        select(User).where(User.email == email, User.is_deleted.is_(False))
    )
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email already exists.",
        )

    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=get_password_hash(payload.password),
        role=payload.role,
        status=UserStatus.ACTIVE,
        must_change_password=payload.role in {UserRole.ANALYST, UserRole.VIEWER},
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.get("", response_model=UserListResponse, summary="List users")
async def list_users(
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    limit: int = Query(10, ge=1, le=100, description="Users per page (max 100)"),
    _: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
) -> UserListResponse:
    """
    Return a paginated list of all non-deleted users, ordered by creation date.

    **Roles:** ADMIN only
    """
    base_query = select(User).where(User.is_deleted.is_(False))
    total = await db.scalar(select(func.count()).select_from(base_query.subquery())) or 0
    pages = ceil(total / limit) if total else 0
    users = (
        await db.scalars(
            base_query.order_by(User.created_at.asc()).offset((page - 1) * limit).limit(limit)
        )
    ).all()
    return UserListResponse(
        items=[UserResponse.model_validate(user) for user in users],
        total=total,
        page=page,
        limit=limit,
        pages=pages,
        has_next=page < pages,
        has_prev=page > 1 and pages > 0,
    )


@router.post("/{user_id}/reset-password", response_model=UserResponse, summary="Reset a user's password")
async def reset_password(
    user_id: int,
    payload: PasswordResetRequest,
    _: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """
    Set a temporary password for a user.

    **Roles:** ADMIN only

    The user will be required to change this password on their next login (ANALYST and VIEWER roles only).

    - `404` — user not found
    """
    user = await db.scalar(
        select(User).where(User.id == user_id, User.is_deleted.is_(False))
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    user.password_hash = get_password_hash(payload.temporary_password)
    user.must_change_password = user.role in {UserRole.ANALYST, UserRole.VIEWER}
    user.token_version = (user.token_version or 0) + 1
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.patch("/{user_id}/status", response_model=UserResponse, summary="Update user status")
async def update_user_status(
    user_id: int,
    payload: UserStatusUpdate,
    current_admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """
    Activate or deactivate a user account.

    **Roles:** ADMIN only

    - An ADMIN cannot deactivate their own account.
    - `404` — user not found
    - `400` — admin attempting to deactivate themselves
    """
    user = await db.scalar(
        select(User).where(User.id == user_id, User.is_deleted.is_(False))
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    if user.id == current_admin.id and payload.status == UserStatus.INACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account.",
        )
    user.status = payload.status
    if payload.status == UserStatus.INACTIVE:
        user.token_version = (user.token_version or 0) + 1
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a user")
async def delete_user(
    user_id: int,
    current_admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Soft-delete a user account. The user is hidden from all responses but retained in the database.

    **Roles:** ADMIN only

    - An ADMIN cannot delete their own account.
    - `404` — user not found or already deleted
    - `400` — admin attempting to delete themselves
    """
    user = await db.scalar(
        select(User).where(User.id == user_id, User.is_deleted.is_(False))
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    if user.id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own account.",
        )
    user.is_deleted = True
    db.add(user)
    await db.commit()
