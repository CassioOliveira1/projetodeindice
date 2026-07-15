from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import logging

import httpx

from app.database.connection import SessionLocal
from app.models.indicator import Indicator, IndicatorType

logger = logging.getLogger(__name__)

OLINDA_BASE = "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata"
SGS_BASE = "https://api.bcb.gov.br/dados/serie/bcdata.sgs"

SGS_SERIES = {
    "INCC": 11770,
    "IPA_DI": 11772,
}

DOLAR_START = date(2002, 1, 1)
EUR_START = date(2002, 1, 1)


def _parse_decimal(value) -> Decimal | None:
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _upsert(db, indicator_type: IndicatorType, ref_date: date, value: Decimal, source: str):
    existing = (
        db.query(Indicator)
        .filter(Indicator.indicator_type == indicator_type, Indicator.reference_date == ref_date)
        .first()
    )
    if existing:
        existing.value = value
        existing.source = source
    else:
        db.add(Indicator(indicator_type=indicator_type, reference_date=ref_date, value=value, source=source))
        db.flush()


def _chunk_dates(start: date, end: date, chunk_years: int = 2):
    current = start
    while current < end:
        chunk_end = min(current.replace(year=current.year + chunk_years), end)
        yield current, chunk_end
        current = chunk_end + timedelta(days=1)


def fetch_dolar(client: httpx.Client) -> list[dict]:
    today = date.today()
    results = []
    seen_dates = set()
    url = (
        f"{OLINDA_BASE}/CotacaoDolarPeriodo(dataInicial=@di,dataFinalCotacao=@df)"
        f"?$format=json"
    )
    for chunk_start, chunk_end in _chunk_dates(DOLAR_START, today, 2):
        params = {
            "@di": f"'{chunk_start.strftime('%m-%d-%Y')}'",
            "@df": f"'{chunk_end.strftime('%m-%d-%Y')}'",
        }
        try:
            resp = client.get(url, params=params, timeout=60)
            resp.raise_for_status()
            data = resp.json().get("value", [])
            for item in data:
                raw_date = item.get("dataHoraCotacao", "")
                ref_date = datetime.strptime(raw_date[:10], "%Y-%m-%d").date()
                value = _parse_decimal(item.get("cotacaoVenda"))
                if value and ref_date not in seen_dates:
                    seen_dates.add(ref_date)
                    results.append({"type": "DOLAR", "date": ref_date, "value": value})
            logger.info(f"DOLAR chunk {chunk_start}-{chunk_end}: {len(data)} records")
        except Exception as e:
            logger.error(f"DOLAR chunk {chunk_start}-{chunk_end} error: {e}")
    return results


def fetch_euro(client: httpx.Client) -> list[dict]:
    today = date.today()
    results = []
    seen_dates = set()
    url = (
        f"{OLINDA_BASE}/CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@di,dataFinalCotacao=@df)"
        f"?$format=json"
    )
    for chunk_start, chunk_end in _chunk_dates(EUR_START, today, 2):
        params = {
            "@moeda": "'EUR'",
            "@di": f"'{chunk_start.strftime('%m-%d-%Y')}'",
            "@df": f"'{chunk_end.strftime('%m-%d-%Y')}'",
        }
        try:
            resp = client.get(url, params=params, timeout=60)
            resp.raise_for_status()
            data = resp.json().get("value", [])
            for item in data:
                raw_date = item.get("dataHoraCotacao", "")
                ref_date = datetime.strptime(raw_date[:10], "%Y-%m-%d").date()
                value = _parse_decimal(item.get("cotacaoVenda"))
                if value and ref_date not in seen_dates:
                    seen_dates.add(ref_date)
                    results.append({"type": "EURO", "date": ref_date, "value": value})
            logger.info(f"EURO chunk {chunk_start}-{chunk_end}: {len(data)} records")
        except Exception as e:
            logger.error(f"EURO chunk {chunk_start}-{chunk_end} error: {e}")
    return results


def fetch_sgs_indicator(client: httpx.Client, indicator_type: str, series_code: int) -> list[dict]:
    today = date.today()
    results = []
    seen_dates = set()
    url = f"{SGS_BASE}.{series_code}/dados?formato=json"
    for chunk_start, chunk_end in _chunk_dates(date(2002, 1, 1), today, 9):
        params = {
            "dataInicial": chunk_start.strftime("%d/%m/%Y"),
            "dataFinal": chunk_end.strftime("%d/%m/%Y"),
        }
        try:
            resp = client.get(url, params=params, timeout=60)
            resp.raise_for_status()
            data = resp.json()
            for item in data:
                raw_date = item.get("data", "")
                raw_value = item.get("valor", "")
                try:
                    ref_date = datetime.strptime(raw_date, "%d/%m/%Y").date()
                    value = _parse_decimal(raw_value)
                    if value and ref_date not in seen_dates:
                        seen_dates.add(ref_date)
                        results.append({"type": indicator_type, "date": ref_date, "value": value})
                except ValueError:
                    continue
            logger.info(f"{indicator_type} chunk {chunk_start}-{chunk_end}: {len(data)} records")
        except Exception as e:
            logger.error(f"{indicator_type} chunk {chunk_start}-{chunk_end} error: {e}")
    return results


def fetch_all() -> dict:
    results = {"inserted": 0, "errors": []}

    with httpx.Client() as client:
        fetchers = [
            ("DOLAR", lambda: fetch_dolar(client)),
            ("EURO", lambda: fetch_euro(client)),
            ("INCC", lambda: fetch_sgs_indicator(client, "INCC", SGS_SERIES["INCC"])),
            ("IPA_DI", lambda: fetch_sgs_indicator(client, "IPA_DI", SGS_SERIES["IPA_DI"])),
        ]

        for name, fetcher in fetchers:
            try:
                items = fetcher()
                db = SessionLocal()
                try:
                    for item in items:
                        _upsert(
                            db,
                            IndicatorType(item["type"]),
                            item["date"],
                            item["value"],
                            source="BCB",
                        )
                        results["inserted"] += 1
                    db.commit()
                finally:
                    db.close()
                logger.info(f"Fetched {len(items)} records for {name}")
            except Exception as e:
                error_msg = f"{name}: {str(e)}"
                results["errors"].append(error_msg)
                logger.error(f"Error fetching {name}: {e}")

    return results
