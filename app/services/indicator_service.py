from sqlalchemy.orm import Session

from app.models.indicator import IndicatorType
from app.repositories.indicator_repository import IndicatorRepository
from app.schemas.indicator import (
    BulkIndicatorCreate,
    IndicatorCreate,
    IndicatorQuery,
    MonthlyAverage,
    VariationResponse,
)


class IndicatorService:
    def __init__(self, db: Session):
        self.repo = IndicatorRepository(db)

    def insert_daily_rate(self, data: IndicatorCreate):
        existing = self.repo.get_by_date(data.indicator_type, data.reference_date)
        if existing:
            existing.value = data.value
            existing.source = data.source
            self.repo.db.commit()
            self.repo.db.refresh(existing)
            return existing
        return self.repo.insert(data)

    def bulk_insert(self, data: BulkIndicatorCreate):
        return self.repo.bulk_insert(data.indicators)

    def query_indicators(self, query: IndicatorQuery):
        return self.repo.get_all(
            indicator_type=query.indicator_type,
            start_date=query.start_date,
            end_date=query.end_date,
        )

    def get_monthly_average(
        self, indicator_type: IndicatorType, year: int, month: int
    ) -> MonthlyAverage:
        result = self.repo.get_monthly_average(indicator_type, year, month)
        return MonthlyAverage(**result)

    def get_yearly_averages(self, indicator_type: IndicatorType, year: int):
        results = self.repo.get_all_monthly_averages(indicator_type, year)
        return [MonthlyAverage(**r) for r in results]

    def calculate_variation(
        self,
        indicator_type: IndicatorType,
        start_date,
        end_date,
    ) -> VariationResponse | None:
        result = self.repo.get_variation(indicator_type, start_date, end_date)
        if not result:
            return None
        return VariationResponse(**result)

    def calculate_auto_variation(
        self, indicator_type: IndicatorType, target_date
    ) -> VariationResponse | None:
        closest = self.repo.get_closest_date(indicator_type, target_date)
        if not closest:
            return None

        latest = self.repo.get_all(
            indicator_type=indicator_type, end_date=closest.reference_date
        )
        if len(latest) < 2:
            return None

        previous = latest[1]
        return self.calculate_variation(
            indicator_type, previous.reference_date, closest.reference_date
        )

    def get_latest(self, indicator_type: IndicatorType):
        results = self.repo.get_all(indicator_type=indicator_type)
        return results[0] if results else None

    def delete(self, indicator_id: int) -> bool:
        return self.repo.delete(indicator_id)

    def get_paginated(self, indicator_type, start_date, end_date, page, per_page):
        return self.repo.get_paginated(indicator_type, start_date, end_date, page, per_page)

    def get_chart_data(self, indicator_type, start_date, end_date, max_points):
        return self.repo.get_chart_data(indicator_type, start_date, end_date, max_points)

    def get_data_range(self, indicator_type):
        return self.repo.get_data_range(indicator_type)
