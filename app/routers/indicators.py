from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.indicator import IndicatorType
from app.schemas.indicator import (
    BulkIndicatorCreate,
    ChartDataResponse,
    ChartDataPoint,
    IndicatorCreate,
    IndicatorQuery,
    IndicatorResponse,
    MonthlyAverage,
    PaginatedResponse,
    VariationResponse,
)
from app.services.indicator_service import IndicatorService
from app.services.scheduler import run_sync_now, get_last_sync

router = APIRouter(prefix="/api/v1/indicators", tags=["indicators"])


def get_service(db: Session = Depends(get_db)) -> IndicatorService:
    return IndicatorService(db)


@router.post("/", response_model=IndicatorResponse, status_code=201)
def insert_indicator(data: IndicatorCreate, svc: IndicatorService = Depends(get_service)):
    return svc.insert_daily_rate(data)


@router.post("/bulk", response_model=list[IndicatorResponse], status_code=201)
def bulk_insert(data: BulkIndicatorCreate, svc: IndicatorService = Depends(get_service)):
    return svc.bulk_insert(data)


@router.get("/")
def list_indicators(
    indicator_type: IndicatorType | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    page: int | None = None,
    per_page: int = 50,
    svc: IndicatorService = Depends(get_service),
):
    if page is not None:
        result = svc.get_paginated(indicator_type, start_date, end_date, page, per_page)
        return PaginatedResponse(
            items=[IndicatorResponse.model_validate(i) for i in result["items"]],
            total=result["total"],
            page=result["page"],
            per_page=result["per_page"],
            pages=result["pages"],
        )
    if indicator_type is None:
        return svc.repo.get_all(start_date=start_date, end_date=end_date)
    query = IndicatorQuery(
        indicator_type=indicator_type,
        start_date=start_date,
        end_date=end_date,
    )
    return svc.query_indicators(query)


@router.get("/latest/{indicator_type}", response_model=IndicatorResponse)
def get_latest(indicator_type: IndicatorType, svc: IndicatorService = Depends(get_service)):
    result = svc.get_latest(indicator_type)
    if not result:
        raise HTTPException(status_code=404, detail="No data found for this indicator")
    return result


@router.get("/chart-data")
def chart_data(
    indicator_type: IndicatorType,
    start_date: date | None = None,
    end_date: date | None = None,
    max_points: int = 500,
    svc: IndicatorService = Depends(get_service),
):
    data = svc.get_chart_data(indicator_type, start_date, end_date, max_points)
    return ChartDataResponse(
        indicator_type=indicator_type,
        data=[ChartDataPoint(date=d["reference_date"], value=d["value"]) for d in data],
    )


@router.get("/data-range")
def data_range(
    indicator_type: IndicatorType,
    svc: IndicatorService = Depends(get_service),
):
    result = svc.get_data_range(indicator_type)
    if not result:
        raise HTTPException(status_code=404, detail="No data found for this indicator")
    return result


@router.get("/monthly-average", response_model=MonthlyAverage)
def monthly_average(
    indicator_type: IndicatorType,
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    svc: IndicatorService = Depends(get_service),
):
    result = svc.get_monthly_average(indicator_type, year, month)
    if result.records_count == 0:
        raise HTTPException(
            status_code=404, detail="No data found for the specified month"
        )
    return result


@router.get("/yearly-averages", response_model=list[MonthlyAverage])
def yearly_averages(
    indicator_type: IndicatorType,
    year: int = Query(..., ge=2000, le=2100),
    svc: IndicatorService = Depends(get_service),
):
    results = svc.get_yearly_averages(indicator_type, year)
    if not results:
        raise HTTPException(
            status_code=404, detail="No data found for the specified year"
        )
    return results


@router.get("/variation", response_model=VariationResponse)
def variation(
    indicator_type: IndicatorType,
    start_date: date = Query(...),
    end_date: date = Query(...),
    svc: IndicatorService = Depends(get_service),
):
    result = svc.calculate_variation(indicator_type, start_date, end_date)
    if not result:
        raise HTTPException(
            status_code=404,
            detail="Não há dados suficientes para calcular variação entre essas datas. Verifique se existem registros do indicador no período informado.",
        )
    return result


@router.get("/variation/auto/{indicator_type}", response_model=VariationResponse)
def auto_variation(
    indicator_type: IndicatorType,
    target_date: date = Query(...),
    svc: IndicatorService = Depends(get_service),
):
    result = svc.calculate_auto_variation(indicator_type, target_date)
    if not result:
        raise HTTPException(
            status_code=404,
            detail="Not enough data to calculate automatic variation",
        )
    return result


@router.delete("/{indicator_id}", status_code=204)
def delete_indicator(indicator_id: int, svc: IndicatorService = Depends(get_service)):
    if not svc.delete(indicator_id):
        raise HTTPException(status_code=404, detail="Indicator not found")


class SyncResult(BaseModel):
    inserted: int
    errors: list[str]


class SyncStatus(BaseModel):
    last_sync: str | None
    is_scheduled: bool


@router.post("/sync", response_model=SyncResult)
def sync_indicators():
    result = run_sync_now()
    return SyncResult(**result)


@router.get("/sync/status", response_model=SyncStatus)
def sync_status():
    last = get_last_sync()
    return SyncStatus(
        last_sync=last.isoformat() if last else None,
        is_scheduled=True,
    )
