from datetime import date
from math import ceil
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import admin_required, analyst_required
from app.db.session import get_db
from app.models import FinancialRecord, RecordType, User
from app.schemas.record import RecordCreate, RecordListResponse, RecordPatch, RecordResponse, RecordUpdate

router = APIRouter(prefix="/records", tags=["Records"])


async def get_record_or_404(record_id: int, db: AsyncSession) -> FinancialRecord:
    record = await db.scalar(
        select(FinancialRecord).where(
            FinancialRecord.id == record_id,
            FinancialRecord.is_deleted.is_(False),
        )
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Record not found.",
        )
    return record


@router.get("", response_model=RecordListResponse, summary="List records")
async def list_records(
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    limit: int = Query(20, ge=1, le=100, description="Records per page (max 100)"),
    sort_by: Literal["date", "amount", "category", "created_at"] = Query("date", description="Field to sort by"),
    sort_order: Literal["asc", "desc"] = Query("desc", description="Sort direction"),
    type: RecordType | None = Query(default=None, description="Filter by type: INCOME or EXPENSE"),
    category: str | None = Query(default=None, description="Exact category match"),
    description: str | None = Query(default=None, description="Partial description search (case-insensitive)"),
    date_from: date | None = Query(default=None, description="Include records on or after this date (YYYY-MM-DD)"),
    date_to: date | None = Query(default=None, description="Include records on or before this date (YYYY-MM-DD)"),
    amount_min: float | None = Query(default=None, ge=0, description="Minimum amount (inclusive)"),
    amount_max: float | None = Query(default=None, ge=0, description="Maximum amount (inclusive)"),
    _: User = Depends(analyst_required),
    db: AsyncSession = Depends(get_db),
) -> RecordListResponse:
    """
    Return a paginated, filterable list of active (non-deleted) financial records.

    **Roles:** ADMIN, ANALYST
    """
    query = select(FinancialRecord).where(FinancialRecord.is_deleted.is_(False))

    if type is not None:
        query = query.where(FinancialRecord.type == type)
    if category:
        query = query.where(FinancialRecord.category == category.strip())
    if description:
        query = query.where(
            FinancialRecord.description.ilike(f"%{description.strip()}%")
        )
    if date_from is not None:
        query = query.where(FinancialRecord.date >= date_from)
    if date_to is not None:
        query = query.where(FinancialRecord.date <= date_to)
    if amount_min is not None:
        query = query.where(FinancialRecord.amount >= amount_min)
    if amount_max is not None:
        query = query.where(FinancialRecord.amount <= amount_max)

    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0

    sort_columns = {
        "date": FinancialRecord.date,
        "amount": FinancialRecord.amount,
        "category": FinancialRecord.category,
        "created_at": FinancialRecord.created_at,
    }
    order_column = sort_columns[sort_by]
    query = query.order_by(
        order_column.asc() if sort_order == "asc" else order_column.desc(),
        FinancialRecord.id.desc(),
    )

    items = (
        await db.scalars(
            query.offset((page - 1) * limit).limit(limit)
        )
    ).all()

    pages = ceil(total / limit) if total else 0
    return RecordListResponse(
        items=[RecordResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        limit=limit,
        pages=pages,
        has_next=page < pages,
        has_prev=page > 1 and pages > 0,
    )


@router.get("/{record_id}", response_model=RecordResponse, summary="Get a record")
async def get_record(
    record_id: int,
    _: User = Depends(analyst_required),
    db: AsyncSession = Depends(get_db),
) -> RecordResponse:
    """
    Retrieve a single financial record by ID.

    **Roles:** ADMIN, ANALYST

    - `404` — record not found or soft-deleted
    """
    return RecordResponse.model_validate(await get_record_or_404(record_id, db))


@router.post("", response_model=RecordResponse, status_code=status.HTTP_201_CREATED, summary="Create a record")
async def create_record(
    payload: RecordCreate,
    current_user: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
) -> RecordResponse:
    """
    Create a new financial record.

    **Roles:** ADMIN only
    """
    record = FinancialRecord(
        amount=payload.amount,
        type=payload.type,
        category=payload.category.strip(),
        date=payload.date,
        description=payload.description.strip() if payload.description else None,
        created_by=current_user.id,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return RecordResponse.model_validate(record)


@router.put("/{record_id}", response_model=RecordResponse, summary="Update a record")
async def update_record(
    record_id: int,
    payload: RecordUpdate,
    _: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
) -> RecordResponse:
    """
    Fully replace a record's fields.

    **Roles:** ADMIN only

    - `404` — record not found or soft-deleted
    """
    record = await get_record_or_404(record_id, db)
    record.amount = payload.amount
    record.type = payload.type
    record.category = payload.category.strip()
    record.date = payload.date
    record.description = payload.description.strip() if payload.description else None
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return RecordResponse.model_validate(record)


@router.patch("/{record_id}", response_model=RecordResponse, summary="Partially update a record")
async def patch_record(
    record_id: int,
    payload: RecordPatch,
    _: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
) -> RecordResponse:
    """
    Partially update one or more fields of an existing record.
    Only the supplied fields are changed; omitted fields retain their current values.

    **Roles:** ADMIN only

    - `404` — record not found or soft-deleted
    """
    record = await get_record_or_404(record_id, db)
    if payload.amount is not None:
        record.amount = payload.amount
    if payload.type is not None:
        record.type = payload.type
    if payload.category is not None:
        record.category = payload.category.strip()
    if payload.date is not None:
        record.date = payload.date
    if "description" in payload.model_fields_set:
        record.description = payload.description.strip() if payload.description else None
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return RecordResponse.model_validate(record)


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a record")
async def delete_record(
    record_id: int,
    _: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Soft-delete a record. The record is hidden from all responses but retained in the database.

    **Roles:** ADMIN only

    - `404` — record not found or already deleted
    """
    record = await get_record_or_404(record_id, db)
    record.is_deleted = True
    db.add(record)
    await db.commit()
