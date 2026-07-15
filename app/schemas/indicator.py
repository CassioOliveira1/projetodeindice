from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.indicator import IndicatorType


class IndicatorCreate(BaseModel):
    indicator_type: IndicatorType
    reference_date: date
    value: Decimal = Field(..., gt=0, decimal_places=6)
    source: str | None = None


class IndicatorResponse(BaseModel):
    id: int
    indicator_type: IndicatorType
    reference_date: date
    value: Decimal
    source: str | None

    model_config = {"from_attributes": True}


class MonthlyAverage(BaseModel):
    indicator_type: IndicatorType
    year: int
    month: int
    average_value: Decimal
    min_value: Decimal
    max_value: Decimal
    records_count: int


class VariationResponse(BaseModel):
    indicator_type: IndicatorType
    start_date: date
    end_date: date
    start_value: Decimal
    end_value: Decimal
    absolute_variation: Decimal
    percentual_variation: Decimal


class IndicatorQuery(BaseModel):
    indicator_type: IndicatorType
    start_date: date | None = None
    end_date: date | None = None


class BulkIndicatorCreate(BaseModel):
    indicators: list[IndicatorCreate]


class PaginatedResponse(BaseModel):
    items: list[IndicatorResponse]
    total: int
    page: int
    per_page: int
    pages: int


class ChartDataPoint(BaseModel):
    date: date
    value: Decimal


class ChartDataResponse(BaseModel):
    indicator_type: IndicatorType
    data: list[ChartDataPoint]
