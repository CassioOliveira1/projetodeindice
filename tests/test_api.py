from datetime import date
from decimal import Decimal

import pytest


def _sample_payload(indicator_type="DOLAR", ref_date="2024-01-15", value="5.850000", source="BCB"):
    return {
        "indicator_type": indicator_type,
        "reference_date": ref_date,
        "value": value,
        "source": source,
    }


class TestInsertIndicator:
    def test_create(self, client):
        r = client.post("/api/v1/indicators/", json=_sample_payload())
        assert r.status_code == 201
        data = r.json()
        assert data["indicator_type"] == "DOLAR"
        assert data["value"] == "5.850000"
        assert data["source"] == "BCB"
        assert data["id"] is not None

    def test_create_all_types(self, client):
        for t in ("DOLAR", "EURO", "INCC", "IPA_DI"):
            r = client.post("/api/v1/indicators/", json=_sample_payload(indicator_type=t))
            assert r.status_code == 201
            assert r.json()["indicator_type"] == t

    def test_upsert_existing(self, client):
        client.post("/api/v1/indicators/", json=_sample_payload(value="5.800000"))
        r = client.post("/api/v1/indicators/", json=_sample_payload(value="5.900000"))
        assert r.status_code == 201
        assert r.json()["value"] == "5.900000"

    def test_reject_negative_value(self, client):
        payload = _sample_payload(value="-1.000000")
        r = client.post("/api/v1/indicators/", json=payload)
        assert r.status_code == 422

    def test_reject_invalid_type(self, client):
        payload = _sample_payload()
        payload["indicator_type"] = "INVALID"
        r = client.post("/api/v1/indicators/", json=payload)
        assert r.status_code == 422


class TestListIndicators:
    def test_list_all(self, client):
        client.post("/api/v1/indicators/", json=_sample_payload())
        client.post("/api/v1/indicators/", json=_sample_payload(indicator_type="EURO"))
        r = client.get("/api/v1/indicators/")
        assert r.status_code == 200
        assert len(r.json()) == 2

    def test_filter_by_type(self, client):
        client.post("/api/v1/indicators/", json=_sample_payload())
        client.post("/api/v1/indicators/", json=_sample_payload(indicator_type="EURO"))
        r = client.get("/api/v1/indicators/?indicator_type=DOLAR")
        assert r.status_code == 200
        assert all(i["indicator_type"] == "DOLAR" for i in r.json())

    def test_filter_by_dates(self, client):
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-01-01"))
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-06-01"))
        r = client.get("/api/v1/indicators/?indicator_type=DOLAR&start_date=2024-03-01")
        assert r.status_code == 200
        assert len(r.json()) == 1


class TestPaginatedList:
    def _seed(self, client, count=10):
        for i in range(count):
            client.post("/api/v1/indicators/", json=_sample_payload(
                ref_date=f"2024-01-{i+1:02d}", value=f"{5 + i * 0.1:.6f}"
            ))

    def test_pagination_basic(self, client):
        self._seed(client, 12)
        r = client.get("/api/v1/indicators/?page=1&per_page=5")
        assert r.status_code == 200
        data = r.json()
        assert "items" in data
        assert len(data["items"]) == 5
        assert data["total"] == 12
        assert data["pages"] == 3
        assert data["page"] == 1

    def test_pagination_last_page(self, client):
        self._seed(client, 12)
        r = client.get("/api/v1/indicators/?page=3&per_page=5")
        data = r.json()
        assert len(data["items"]) == 2

    def test_pagination_empty(self, client):
        r = client.get("/api/v1/indicators/?page=1&per_page=50")
        data = r.json()
        assert data["items"] == []
        assert data["total"] == 0
        assert data["pages"] == 1


class TestChartData:
    def test_chart_data(self, client):
        for i in range(10):
            client.post("/api/v1/indicators/", json=_sample_payload(
                ref_date=f"2024-01-{i+1:02d}", value=f"{5 + i * 0.1:.6f}"
            ))
        r = client.get("/api/v1/indicators/chart-data?indicator_type=DOLAR")
        assert r.status_code == 200
        data = r.json()
        assert data["indicator_type"] == "DOLAR"
        assert len(data["data"]) == 10
        assert "date" in data["data"][0]
        assert "value" in data["data"][0]

    def test_chart_data_downsampled(self, client):
        for i in range(100):
            day = (i % 28) + 1
            month = (i // 28) + 1
            client.post("/api/v1/indicators/", json=_sample_payload(
                ref_date=f"2024-{month:02d}-{day:02d}", value=f"{5 + i * 0.01:.6f}"
            ))
        r = client.get("/api/v1/indicators/chart-data?indicator_type=DOLAR&max_points=10")
        data = r.json()
        assert len(data["data"]) <= 10


class TestLatest:
    def test_latest(self, client):
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-01-01", value="5.500000"))
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-06-01", value="5.900000"))
        r = client.get("/api/v1/indicators/latest/DOLAR")
        assert r.status_code == 200
        assert r.json()["reference_date"] == "2024-06-01"

    def test_latest_not_found(self, client):
        r = client.get("/api/v1/indicators/latest/DOLAR")
        assert r.status_code == 404


class TestDelete:
    def test_delete(self, client):
        created = client.post("/api/v1/indicators/", json=_sample_payload()).json()
        r = client.delete(f"/api/v1/indicators/{created['id']}")
        assert r.status_code == 204

    def test_delete_not_found(self, client):
        r = client.delete("/api/v1/indicators/99999")
        assert r.status_code == 404


class TestVariation:
    def test_variation(self, client):
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-01-01", value="5.000000"))
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-01-31", value="5.500000"))
        r = client.get("/api/v1/indicators/variation?indicator_type=DOLAR&start_date=2024-01-01&end_date=2024-01-31")
        assert r.status_code == 200
        data = r.json()
        assert float(data["percentual_variation"]) == pytest.approx(10.0, abs=0.01)
        assert float(data["start_value"]) == 5.0
        assert float(data["end_value"]) == 5.5

    def test_variation_not_found(self, client):
        r = client.get("/api/v1/indicators/variation?indicator_type=DOLAR&start_date=2024-01-01&end_date=2024-01-31")
        assert r.status_code == 404

    def test_variation_closest_dates(self, client):
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-01-01", value="5.000000"))
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-01-15", value="5.200000"))
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-01-31", value="5.500000"))
        r = client.get("/api/v1/indicators/variation?indicator_type=DOLAR&start_date=2024-01-02&end_date=2024-01-29")
        assert r.status_code == 200
        data = r.json()
        assert float(data["start_value"]) == 5.0
        assert float(data["end_value"]) == 5.5


class TestMonthlyAverages:
    def test_monthly_average(self, client):
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-01-01", value="5.000000"))
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-01-15", value="5.400000"))
        r = client.get("/api/v1/indicators/monthly-average?indicator_type=DOLAR&year=2024&month=1")
        assert r.status_code == 200
        data = r.json()
        assert data["records_count"] == 2
        assert float(data["average_value"]) == pytest.approx(5.2, abs=0.01)

    def test_yearly_averages(self, client):
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-01-01", value="5.000000"))
        client.post("/api/v1/indicators/", json=_sample_payload(ref_date="2024-02-01", value="5.400000"))
        r = client.get("/api/v1/indicators/yearly-averages?indicator_type=DOLAR&year=2024")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 2


class TestBulkInsert:
    def test_bulk(self, client):
        payload = {
            "indicators": [
                _sample_payload(ref_date="2024-01-01", value="5.000000"),
                _sample_payload(ref_date="2024-01-02", value="5.100000"),
            ]
        }
        r = client.post("/api/v1/indicators/bulk", json=payload)
        assert r.status_code == 201
        assert len(r.json()) == 2


class TestHealth:
    def test_health(self, client):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"
