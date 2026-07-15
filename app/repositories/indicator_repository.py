from datetime import date
from decimal import Decimal

from sqlalchemy import extract, func
from sqlalchemy.orm import Session

from app.models.indicator import Indicator, IndicatorType
from app.schemas.indicator import IndicatorCreate


class IndicatorRepository:
    def __init__(self, db: Session):
        self.db = db

    def insert(self, data: IndicatorCreate) -> Indicator:
        indicator = Indicator(**data.model_dump())
        self.db.add(indicator)
        self.db.commit()
        self.db.refresh(indicator)
        return indicator

    def bulk_insert(self, data: list[IndicatorCreate]) -> list[Indicator]:
        indicators = [Indicator(**d.model_dump()) for d in data]
        self.db.add_all(indicators)
        self.db.commit()
        for i in indicators:
            self.db.refresh(i)
        return indicators

    def get_all(
        self,
        indicator_type: IndicatorType | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[Indicator]:
        query = self.db.query(Indicator)
        if indicator_type:
            query = query.filter(Indicator.indicator_type == indicator_type)
        if start_date:
            query = query.filter(Indicator.reference_date >= start_date)
        if end_date:
            query = query.filter(Indicator.reference_date <= end_date)
        return query.order_by(Indicator.reference_date.desc()).all()

    def get_by_date(
        self, indicator_type: IndicatorType, reference_date: date
    ) -> Indicator | None:
        return (
            self.db.query(Indicator)
            .filter(
                Indicator.indicator_type == indicator_type,
                Indicator.reference_date == reference_date,
            )
            .first()
        )

    def get_monthly_average(
        self,
        indicator_type: IndicatorType,
        year: int,
        month: int,
    ) -> dict:
        result = (
            self.db.query(
                func.avg(Indicator.value).label("average_value"),
                func.min(Indicator.value).label("min_value"),
                func.max(Indicator.value).label("max_value"),
                func.count(Indicator.id).label("records_count"),
            )
            .filter(
                Indicator.indicator_type == indicator_type,
                extract("year", Indicator.reference_date) == year,
                extract("month", Indicator.reference_date) == month,
            )
            .first()
        )
        return {
            "indicator_type": indicator_type,
            "year": year,
            "month": month,
            "average_value": result.average_value,
            "min_value": result.min_value,
            "max_value": result.max_value,
            "records_count": result.records_count or 0,
        }

    def get_all_monthly_averages(
        self,
        indicator_type: IndicatorType,
        year: int,
    ) -> list[dict]:
        rows = (
            self.db.query(
                extract("month", Indicator.reference_date).label("month"),
                func.avg(Indicator.value).label("average_value"),
                func.min(Indicator.value).label("min_value"),
                func.max(Indicator.value).label("max_value"),
                func.count(Indicator.id).label("records_count"),
            )
            .filter(
                Indicator.indicator_type == indicator_type,
                extract("year", Indicator.reference_date) == year,
            )
            .group_by(extract("month", Indicator.reference_date))
            .order_by(extract("month", Indicator.reference_date))
            .all()
        )
        return [
            {
                "indicator_type": indicator_type,
                "year": year,
                "month": int(row.month),
                "average_value": row.average_value,
                "min_value": row.min_value,
                "max_value": row.max_value,
                "records_count": row.records_count or 0,
            }
            for row in rows
        ]

    def get_variation(
        self,
        indicator_type: IndicatorType,
        start_date: date,
        end_date: date,
    ) -> dict | None:
        start = self.get_closest_date(indicator_type, start_date)
        end = self.get_closest_date(indicator_type, end_date)
        if not start or not end:
            return None
        if start.reference_date == end.reference_date:
            return None

        absolute = end.value - start.value
        percentual = (absolute / start.value) * Decimal("100")

        return {
            "indicator_type": indicator_type,
            "start_date": start.reference_date,
            "end_date": end.reference_date,
            "start_value": start.value,
            "end_value": end.value,
            "absolute_variation": absolute,
            "percentual_variation": round(percentual, 4),
        }

    def get_closest_date(
        self, indicator_type: IndicatorType, target_date: date
    ) -> Indicator | None:
        after = (
            self.db.query(Indicator)
            .filter(
                Indicator.indicator_type == indicator_type,
                Indicator.reference_date >= target_date,
            )
            .order_by(Indicator.reference_date.asc())
            .first()
        )
        before = (
            self.db.query(Indicator)
            .filter(
                Indicator.indicator_type == indicator_type,
                Indicator.reference_date <= target_date,
            )
            .order_by(Indicator.reference_date.desc())
            .first()
        )
        if after and before:
            diff_after = abs((after.reference_date - target_date).days)
            diff_before = abs((target_date - before.reference_date).days)
            return after if diff_after <= diff_before else before
        return after or before

    def delete(self, indicator_id: int) -> bool:
        indicator = self.db.query(Indicator).filter(Indicator.id == indicator_id).first()
        if not indicator:
            return False
        self.db.delete(indicator)
        self.db.commit()
        return True

    def get_paginated(
        self,
        indicator_type: IndicatorType | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        page: int = 1,
        per_page: int = 50,
    ) -> dict:
        query = self.db.query(Indicator)
        if indicator_type:
            query = query.filter(Indicator.indicator_type == indicator_type)
        if start_date:
            query = query.filter(Indicator.reference_date >= start_date)
        if end_date:
            query = query.filter(Indicator.reference_date <= end_date)
        total = query.count()
        pages = max(1, (total + per_page - 1) // per_page)
        items = (
            query.order_by(Indicator.reference_date.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        return {"items": items, "total": total, "page": page, "per_page": per_page, "pages": pages}

    def get_chart_data(
        self,
        indicator_type: IndicatorType,
        start_date: date | None = None,
        end_date: date | None = None,
        max_points: int = 500,
    ) -> list[dict]:
        query = self.db.query(Indicator).filter(Indicator.indicator_type == indicator_type)
        if start_date:
            query = query.filter(Indicator.reference_date >= start_date)
        if end_date:
            query = query.filter(Indicator.reference_date <= end_date)
        query = query.order_by(Indicator.reference_date.asc())
        total = query.count()
        if total <= max_points:
            rows = query.all()
            return [{"reference_date": r.reference_date, "value": r.value} for r in rows]
        step = total / max_points
        results = []
        for i in range(max_points):
            idx = int(i * step)
            row = query.offset(idx).limit(1).first()
            if row:
                results.append({"reference_date": row.reference_date, "value": row.value})
        return results

    def get_data_range(self, indicator_type: IndicatorType) -> dict | None:
        first = (
            self.db.query(Indicator)
            .filter(Indicator.indicator_type == indicator_type)
            .order_by(Indicator.reference_date.asc())
            .first()
        )
        last = (
            self.db.query(Indicator)
            .filter(Indicator.indicator_type == indicator_type)
            .order_by(Indicator.reference_date.desc())
            .first()
        )
        if not first or not last:
            return None
        return {"first_date": first.reference_date, "last_date": last.reference_date}
