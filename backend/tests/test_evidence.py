import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from backend.app.evidence import paired_benchmark
from backend.app.data import DIRECT, DIFFUSE
from backend.app.main import app


def test_matched_benchmark_excludes_missing_baseline_and_predictions():
    idx = pd.date_range("2019-01-01", periods=48, freq="h", tz="UTC")
    frame = pd.DataFrame({"solar_kw": [10.]*24+[20.]*24, DIRECT: 1., DIFFUSE: 1.}, index=idx)
    frame.loc[idx[0], "solar_kw"] = np.nan
    primary = pd.DataFrame({"p50": 18., "p10": 15., "p90": 25., "weather_missing": False}, index=idx[24:])
    fallback = primary.copy()
    fallback["p50"] = 15.
    fallback.loc[idx[25], "p50"] = np.nan
    result = paired_benchmark(frame, primary, fallback)
    assert result["hours"] == 22
    assert result["methods"]["primary"]["mae"] == 2
    assert result["methods"]["fallback"]["mae"] == 5
    assert result["methods"]["yesterday"]["mae"] == 10
    assert result["methods"]["primary"]["coverage"] == 100
    assert result["methods"]["yesterday"]["coverage"] is None
    assert result["mae_reduction_pct"] == 80
    empty = paired_benchmark(frame, primary.iloc[:0], fallback)
    assert empty["hours"] == 0
    assert empty["mae_reduction_pct"] is None


def test_historical_evidence_route_and_scaling(tmp_path,monkeypatch,settings):
    from backend.app import settings as settings_module
    monkeypatch.setattr(settings_module,"SETTINGS_FILE",tmp_path/"settings.json")
    c=TestClient(app)
    first=c.get("/api/metrics/evidence")
    assert first.status_code==200,first.text
    a=first.json()
    assert a["unit"]=="MW"
    assert a["hours"]>0
    assert c.put("/api/settings",json=settings.model_dump()).status_code==200
    b=c.get("/api/metrics/evidence?mode=future").json()
    assert b["unit"]=="kW"
    assert a["hours"]==b["hours"]
    assert a["mae_reduction_pct"]==b["mae_reduction_pct"]
    assert b["methods"]["primary"]["mae"] / a["methods"]["primary"]["mae"] == pytest.approx(b["methods"]["fallback"]["mae"] / a["methods"]["fallback"]["mae"])
