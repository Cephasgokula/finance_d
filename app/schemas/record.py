from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models import RecordType

# Alias prevents the class-body name-shadowing bug:
# when `date: date | None = None` is processed, Python stores the default
# value (None) as class attr `date` BEFORE evaluating the annotation, so
# `date` resolves to None in the class namespace. `_Date` is never a field
# name, so it always resolves to the module-level datetime.date.
_Date = date


class RecordBase(BaseModel):
    amount: Decimal = Field(gt=0)
    type: RecordType
    category: str = Field(min_length=2, max_length=50)
    date: date
    description: str | None = Field(default=None, max_length=1000)


class RecordCreate(RecordBase):
    pass


class RecordUpdate(RecordBase):
    pass


class RecordPatch(BaseModel):
    """All fields optional for partial update."""
    amount: Decimal | None = Field(default=None, gt=0)
    type: RecordType | None = None
    category: str | None = Field(default=None, min_length=2, max_length=50)
    date: _Date | None = None
    description: str | None = Field(default=None, max_length=1000)


class RecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: Decimal
    type: RecordType
    category: str
    date: date
    description: str | None = None
    created_by: int
    created_at: datetime
    updated_at: datetime


class RecordListResponse(BaseModel):
    items: list[RecordResponse]
    total: int
    page: int
    limit: int
    pages: int
    has_next: bool
    has_prev: bool
