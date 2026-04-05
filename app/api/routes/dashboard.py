from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import viewer_required
from app.db.session import get_db
from app.models import FinancialRecord, RecordType, User
from app.schemas.dashboard import (
    CategoryTotal,
    DashboardRecentRecord,
    DashboardSummaryResponse,
    MonthlyBarPoint,
    WeeklyBarPoint,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _date_to_ym(d: date) -> str:
    return f"{d.year}-{d.month:02d}"


def _date_to_iso_week(d: date) -> str:
    iso = d.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


@router.get("/summary", summary="Dashboard summary")
async def get_dashboard_summary(
    current_user: User = Depends(viewer_required),
    db: AsyncSession = Depends(get_db),
) -> DashboardSummaryResponse:
    """
    Return aggregated financial totals and the 5 most recent records.

    **Roles:** ADMIN, ANALYST, VIEWER

    Includes:
    - `total_income` — sum of all active INCOME records
    - `total_expense` — sum of all active EXPENSE records
    - `net_balance` — income minus expense
    - `record_count` — number of active records
    - `recent_records` — latest 5 records ordered by date
    - `category_totals` — per-category income, expense, and net breakdown
    """
    total_income = await db.scalar(
        select(func.coalesce(func.sum(FinancialRecord.amount), 0)).where(
            FinancialRecord.is_deleted.is_(False),
            FinancialRecord.type == RecordType.INCOME,
        )
    )
    total_expense = await db.scalar(
        select(func.coalesce(func.sum(FinancialRecord.amount), 0)).where(
            FinancialRecord.is_deleted.is_(False),
            FinancialRecord.type == RecordType.EXPENSE,
        )
    )
    record_count = await db.scalar(
        select(func.count()).select_from(FinancialRecord).where(
            FinancialRecord.is_deleted.is_(False)
        )
    ) or 0
    recent_records = (
        await db.scalars(
            select(FinancialRecord)
            .where(FinancialRecord.is_deleted.is_(False))
            .order_by(desc(FinancialRecord.date), desc(FinancialRecord.id))
            .limit(5)
        )
    ).all()

    # Category-wise totals
    cat_rows = (
        await db.execute(
            select(
                FinancialRecord.category,
                FinancialRecord.type,
                func.sum(FinancialRecord.amount).label("total"),
            )
            .where(FinancialRecord.is_deleted.is_(False))
            .group_by(FinancialRecord.category, FinancialRecord.type)
            .order_by(FinancialRecord.category)
        )
    ).all()

    cat_map: dict[str, dict[str, Decimal]] = {}
    for row in cat_rows:
        cat = row.category
        if cat not in cat_map:
            cat_map[cat] = {"income": Decimal(0), "expense": Decimal(0)}
        if row.type == RecordType.INCOME:
            cat_map[cat]["income"] = Decimal(str(row.total or 0))
        else:
            cat_map[cat]["expense"] = Decimal(str(row.total or 0))

    category_totals = [
        CategoryTotal(
            category=cat,
            income=vals["income"],
            expense=vals["expense"],
            net=vals["income"] - vals["expense"],
        )
        for cat, vals in sorted(cat_map.items())
    ]

    total_income = Decimal(str(total_income or 0))
    total_expense = Decimal(str(total_expense or 0))
    return DashboardSummaryResponse(
        welcome=f"Welcome, {current_user.name}",
        role=current_user.role.value,
        total_income=total_income,
        total_expense=total_expense,
        net_balance=total_income - total_expense,
        record_count=record_count,
        recent_records=[
            DashboardRecentRecord(
                id=record.id,
                amount=record.amount,
                type=record.type,
                category=record.category,
                date=record.date,
                description=record.description,
            )
            for record in recent_records
        ],
        category_totals=category_totals,
    )


@router.get("/monthly", response_model=list[MonthlyBarPoint], summary="Monthly income & expense")
async def get_monthly_summary(
    _: User = Depends(viewer_required),
    db: AsyncSession = Depends(get_db),
) -> list[MonthlyBarPoint]:
    """
    Return income and expense totals grouped by month for the **last 12 months**.

    **Roles:** ADMIN, ANALYST, VIEWER

    Always returns exactly 12 entries in chronological order. Months with no records
    have `income: 0` and `expense: 0`. Used to render the bar chart on the dashboard.
    """
    today = date.today()
    yr, mo = today.year, today.month - 11
    while mo <= 0:
        mo += 12
        yr -= 1
    cutoff = date(yr, mo, 1)

    rows = (
        await db.execute(
            select(
                FinancialRecord.date,
                FinancialRecord.type,
                func.sum(FinancialRecord.amount).label("total"),
            )
            .where(
                FinancialRecord.is_deleted.is_(False),
                FinancialRecord.date >= cutoff,
            )
            .group_by(FinancialRecord.date, FinancialRecord.type)
        )
    ).all()

    # Aggregate in Python to avoid DB-specific date functions
    buckets: dict[str, dict[str, float]] = {}
    for row in rows:
        ym = _date_to_ym(row.date)
        if ym not in buckets:
            buckets[ym] = {"income": 0.0, "expense": 0.0}
        if row.type == RecordType.INCOME:
            buckets[ym]["income"] += float(row.total or 0)
        else:
            buckets[ym]["expense"] += float(row.total or 0)

    # Fill all 12 months in order, zero for missing
    result: list[MonthlyBarPoint] = []
    for i in range(12):
        m = mo + i
        y = yr
        while m > 12:
            m -= 12
            y += 1
        key = f"{y}-{m:02d}"
        data = buckets.get(key, {"income": 0.0, "expense": 0.0})
        result.append(MonthlyBarPoint(month=key, income=data["income"], expense=data["expense"]))
    return result


@router.get("/weekly", response_model=list[WeeklyBarPoint], summary="Weekly income & expense")
async def get_weekly_summary(
    _: User = Depends(viewer_required),
    db: AsyncSession = Depends(get_db),
) -> list[WeeklyBarPoint]:
    """
    Return income and expense totals grouped by ISO week for the **last 12 weeks**.

    **Roles:** ADMIN, ANALYST, VIEWER

    Always returns exactly 12 entries in chronological order (oldest first).
    Weeks with no records have `income: 0` and `expense: 0`.
    Week labels use ISO-8601 format: `YYYY-Www` (e.g. `2026-W14`).
    """
    today = date.today()
    cutoff = today - timedelta(weeks=12)

    rows = (
        await db.execute(
            select(
                FinancialRecord.date,
                FinancialRecord.type,
                func.sum(FinancialRecord.amount).label("total"),
            )
            .where(
                FinancialRecord.is_deleted.is_(False),
                FinancialRecord.date > cutoff,
            )
            .group_by(FinancialRecord.date, FinancialRecord.type)
        )
    ).all()

    # Aggregate in Python keyed by ISO week label
    buckets: dict[str, dict[str, float]] = {}
    for row in rows:
        wk = _date_to_iso_week(row.date)
        if wk not in buckets:
            buckets[wk] = {"income": 0.0, "expense": 0.0}
        if row.type == RecordType.INCOME:
            buckets[wk]["income"] += float(row.total or 0)
        else:
            buckets[wk]["expense"] += float(row.total or 0)

    # Build ordered list of last 12 ISO weeks
    result: list[WeeklyBarPoint] = []
    for i in range(12):
        d = cutoff + timedelta(weeks=i + 1)
        iso = d.isocalendar()
        key = f"{iso.year}-W{iso.week:02d}"
        data = buckets.get(key, {"income": 0.0, "expense": 0.0})
        result.append(WeeklyBarPoint(week=key, income=data["income"], expense=data["expense"]))

    # Deduplicate while preserving order (edge case: two dates mapping to same week)
    seen: set[str] = set()
    deduped: list[WeeklyBarPoint] = []
    for pt in result:
        if pt.week not in seen:
            seen.add(pt.week)
            deduped.append(pt)
    return deduped
