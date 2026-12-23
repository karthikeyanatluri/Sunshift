import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
@pytest.fixture
def client(tmp_path,monkeypatch,settings):
    import backend.app.settings as module
    monkeypatch.setattr(module,"SETTINGS_FILE",tmp_path/"settings.json")
    c=TestClient(app)
    assert c.get("/api/settings").json()["settings"] is None
    assert c.get("/api/plan?date=2019-06-21").status_code==400
    assert c.get("/api/forecast?date=2019-06-21").json()["unit"]=="MW"
    assert c.put("/api/settings",json={}).status_code==422
    assert c.put("/api/settings",json=settings.model_dump()).status_code==200
    return c
@pytest.mark.parametrize("change",[{},{"cloud":1},{"batteryStart":25},{"weatherMissing":True},{"coalFailed":True},{"gridFailed":True}])
def test_presets(client,change):
    payload={"date":"2019-06-21","cloud":0,"cloudStartHour":12,"demandChange":0,"batteryStart":50,"coalRamp":100,"gridEnabled":False,"weatherMissing":False,"coalFailed":False,"gridFailed":False,**change}
    res=client.post("/api/simulate",json=payload)
    assert res.status_code==200,res.text
    result=res.json();assert len(result["before"])==len(result["after"])==24
    for a,b in zip(result["before"],result["after"]):
        assert a["coal_scheduled_kw"]==b["coal_scheduled_kw"]
        assert b["solar_kw"]+b["discharge_kw"]+b["coal_kw"]+b["grid_kw"]+b["unserved_kwh"]==pytest.approx(b["demand_kw"]+b["charge_kw"]+b["curtailed_kwh"]+b["excess_kwh"])
def test_endpoints(client):
    for url in ["/api/forecast?date=2019-06-21","/api/plan?date=2019-06-21","/api/summary?date=2019-06-21","/api/metrics","/api/data-quality","/api/data-profile","/api/jobs?date=2019-06-21"]:
        assert client.get(url).status_code==200,url
    assert client.get("/api/forecast?date=2019-06-21").json()["unit"]=="kW"
def test_settings_change_scale(client,settings):
    date="2019-06-21"
    original=client.get("/api/forecast",params={"date":date}).json()
    payload=settings.model_dump();payload["solar_capacity"]*=2
    assert client.put("/api/settings",json=payload).status_code==200
    changed=client.get("/api/forecast",params={"date":date}).json()
    assert sum(r["p50"] for r in changed["hours"])==pytest.approx(2*sum(r["p50"] for r in original["hours"]))
def test_job_lock(client,settings):
    payload=settings.model_dump()
    payload["jobs"]=[{"name":"Pump","power":20,"duration":2,"usual":14,"earliest":10,"deadline":18,"season":"all"}]
    assert client.put("/api/settings",json=payload).status_code==200
    j=client.get("/api/jobs?date=2019-06-21").json()["jobs"][0]
    assert client.post("/api/jobs/decision",json={"date":"2019-06-21","name":"Pump","decision":"approve","replay_hour":23}).status_code==400
    assert client.post("/api/jobs/decision",json={"date":"2019-06-21","name":"Pump","decision":"approve","replay_hour":-1}).status_code==200
