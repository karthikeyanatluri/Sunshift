from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app import date_modes


@pytest.fixture
def dated_client(tmp_path, monkeypatch, settings):
    from backend.app import settings as setting_module
    monkeypatch.setattr(setting_module, "SETTINGS_FILE", tmp_path / "settings.json")
    monkeypatch.setattr(date_modes, "FILE", tmp_path / "current_days.json")
    client = TestClient(app)
    assert client.put("/api/settings", json=settings.model_dump()).status_code == 200
    return client


def test_mode_is_explicit_and_historical_unchanged(dated_client):
    c = dated_client
    path = "/api/forecast?date=2019-06-21"
    original = c.get(path).json()
    assert c.get(path + "&mode=historical").json() == original
    assert c.get("/api/forecast?date=2026-06-21").status_code == 400
    r = c.get("/api/forecast?date=2026-06-21&mode=future")
    assert r.status_code == 200, r.text
    future = r.json()
    assert future["reference_date"] == "2019-06-21"
    assert future["metrics"]["mae"] is None
    assert [h["p50"] for h in future["hours"]] == [h["p50"] for h in original["hours"]]
    assert all(h["utc_timestamp"].startswith("2026-06-21") for h in future["hours"])
    for route in ("plan", "jobs", "summary", "date-context"):
        r = c.get(f"/api/{route}?date=2026-06-21&mode=future")
        assert r.status_code == 200, r.text
    assert c.get("/api/date-context?date=2028-02-29&mode=future").json()["reference_date"] == "2019-02-28"
    assert c.get(path).json() == original


def payload(actual=""):
    day = datetime(2026, 1, 8, tzinfo=timezone.utc)
    rows = [",".join(date_modes.COLS)]
    for i in range(192):
        t = day - timedelta(days=7) + timedelta(hours=i)
        # Synthetic test input, never persisted in project data.
        rows.append(",".join([t.isoformat(), "20" if i < 168 else actual,
                              "", "100" if i >= 168 else "", "15", "100", "30"]))
    return {"date":"2026-01-08", "weather_issued_at":"2026-01-07T18:00:00Z", "csv":"\n".join(rows)}


def test_imported_forecast_no_target_leakage(dated_client):
    c = dated_client
    suffix = "?date=2026-01-08&mode=current"
    assert c.get("/api/forecast"+suffix).status_code == 400
    r = c.post("/api/current-data/import", json=payload())
    assert r.status_code == 200, r.text
    forecast = c.get("/api/forecast"+suffix)
    assert forecast.status_code == 200, forecast.text
    f = forecast.json()
    assert all(h["solar_kw"] is None for h in f["hours"])
    assert f["metrics"]["hours"] == 0
    plan = c.get("/api/plan"+suffix)
    assert plan.status_code == 200, plan.text
    rev = c.get("/api/current-data").json()["revisions"]["2026-01-08"]
    assert c.post("/api/current-data/import", json={**payload("100"),"replace":True,"expected_revision":"wrong"}).status_code == 400
    r = c.post("/api/current-data/import", json={**payload("100"),"replace":True,"expected_revision":rev})
    assert r.status_code == 200, r.text
    changed = c.get("/api/forecast"+suffix).json()
    assert [h["p50"] for h in changed["hours"]] == [h["p50"] for h in f["hours"]]
    assert c.get("/api/plan"+suffix).json()["hours"] == plan.json()["hours"]
    assert c.get("/api/current-data/export?date=2026-01-08").status_code == 200
    updated = c.get("/api/current-data").json()["revisions"]["2026-01-08"]
    assert c.delete("/api/current-data/2026-01-08",params={"expected_revision":updated}).status_code == 200
    assert c.get("/api/forecast"+suffix).status_code == 400


def test_bad_import_no_partial_save(dated_client):
    c = dated_client
    p = payload()
    p["csv"] = p["csv"].replace("2026-01-01T00:00:00+00:00", "2026-01-01T01:00:00+00:00")
    assert c.post("/api/current-data/import",json=p).status_code == 400
    assert c.get("/api/current-data").json()["dates"] == []
