from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from app.models import RecordType


class DashboardRecentRecord(BaseModel):
    id: int
    amount: Decimal
    type: RecordType
    category: str
    date: date
    description: str | None = None


class CategoryTotal(BaseModel):
    category: str
    income: Decimal
    expense: Decimal
    net: Decimal


class DashboardSummaryResponse(BaseModel):
    welcome: str
    role: str
    total_income: Decimal
    total_expense: Decimal
    net_balance: Decimal
    record_count: int
    recent_records: list[DashboardRecentRecord]
    category_totals: list[CategoryTotal]


class MonthlyBarPoint(BaseModel):
    month: str  # "YYYY-MM"
    income: float
    expense: float


class WeeklyBarPoint(BaseModel):
    week: str  # "YYYY-Www"
    income: float
    expense: float
