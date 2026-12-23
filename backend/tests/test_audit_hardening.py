import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app import building, replay_state
from backend.app import settings as storage


@pytest.fixture
def isolated(tmp_path, monkeypatch, settings):
    monkeypatch.setattr(storage, "SETTINGS_FILE", tmp_path / "site.json")
    monkeypatch.setattr(building, "FILE", tmp_path / "building.json")
    client = TestClient(app)
    assert client.put("/api/settings", json=settings.model_dump()).status_code == 200
    return client


def test_browser_conflict_and_cross_origin(isolated):
    form = isolated.get("/api/settings").json()
    value = form["settings"]
    value["solar_capacity"] *= 2
    assert isolated.put("/api/settings", json=value, headers={"If-Match": form["revision"]}).status_code == 200
    assert isolated.put("/api/settings", json=value, headers={"If-Match": form["revision"]}).status_code == 409
    assert isolated.put("/api/settings", json=value, headers={"Origin": "https://untrusted.example"}).status_code == 403
    assert isolated.put("/api/settings", json=value, headers={"Sec-Fetch-Site": "same-origin"}).status_code == 409


def test_persistent_progress_and_lock(isolated):
    form = isolated.get("/api/settings").json()["settings"]
    form["jobs"] = [{"name":"Pump","kind":"water pump","power":20,"duration":2,"usual":14,"earliest":10,"deadline":18,"season":"all"}]
    assert isolated.put("/api/settings", json=form).status_code == 200
    day = "2019-06-21"
    assert isolated.post("/api/replay/progress", json={"date":day,"hour":23}).status_code == 200
    assert replay_state.path().is_file()
    assert isolated.post("/api/replay/progress", json={"date":day,"hour":0}).json()["hour"] == 23
    assert isolated.post("/api/jobs/decision", json={"date":day,"name":"Pump","decision":"approve","replay_hour":-1}).status_code == 400


def test_csv_bad_header_and_numeric_bounds(isolated):
    assert isolated.post("/api/building/import", json={"csv":'"unfinished'}).status_code == 400
    assert isolated.post("/api/building/import", json={"csv":"x"*(2*1024*1024+1)}).status_code in (413,422)
    value=isolated.get("/api/settings").json()["settings"]
    value["solar_capacity"]=1e100
    assert isolated.put("/api/settings",json=value).status_code == 422
    assert isolated.get("/api/building/readings").json()["power_kw"] is None


def test_low_water_reclassifies_existing_job(isolated):
    day="2019-06-21"
    value=isolated.get("/api/settings").json()["settings"]
    value["jobs"]=[{"name":"Pump","kind":"water pump","power":10,"duration":1,"usual":14,"earliest":10,"deadline":18,"season":"all"}]
    assert isolated.put("/api/settings",json=value).status_code == 200
    before=isolated.get("/api/plan",params={"date":day}).json()["hours"]
    b={"buildings":[{"name":"A"}],"zones":[{"building":"A","floor":"1","name":"Water"}],"equipment":[{"building":"A","floor":"1","zone":"Water","name":"Pump","kind":"water pump","load_class":"flexible","protected":False,"rated_power":10,"tank_capacity":1000,"tank_min":200,"flow_rate":5,"scheduler_job":"Pump"}],"stale_minutes":60}
    assert isolated.put("/api/building/settings",json=b).status_code == 200
    stamp=before[2]["utc_timestamp"]
    csv="timestamp,building,floor,zone,equipment,measure,value,unit\n"+f"{stamp},A,1,Water,Pump,tank_level,100,L"
    assert isolated.post("/api/building/import",json={"csv":csv}).json()["accepted"]==1
    after=isolated.get("/api/plan",params={"date":day}).json()["hours"]
    assert before[:2]==after[:2]
    assert after[2]["emergency_pumping"]==["Pump"]
    assert after[2]["demand_by_class"]["essential"]==pytest.approx(before[2]["demand_by_class"]["essential"]+10)
    assert sum(x["demand_kw"] for x in after)==pytest.approx(sum(x["demand_kw"] for x in before))


def test_ocr_unavailable_is_explicit(monkeypatch):
    from backend.app import drawing_extract
    monkeypatch.setattr(drawing_extract,"ocr_engine",lambda:None)
    result=drawing_extract.extract_image(b"\x89PNG\r\n\x1a\n")
    assert not result["ocr_available"] and result["labels"]==[]


def test_ocr_local_text_only(monkeypatch):
    from backend.app import drawing_extract
    monkeypatch.setattr(drawing_extract,"ocr_engine",lambda:"local-engine")
    monkeypatch.setattr(drawing_extract,"ocr",lambda data,engine:"Room 101\nLab\n")
    result=drawing_extract.extract_image(b"\x89PNG\r\n\x1a\n")
    assert result["ocr_used"] and result["labels"]==[{"text":"Room 101"},{"text":"Lab"}]


def test_lan_cannot_mutate():
    import asyncio
    from backend.app.guards import RequestGuard
    async def downstream(scope,receive,send):
        raise AssertionError("LAN mutation reached application")
    async def run():
        sent=[]
        async def send(message):sent.append(message)
        async def receive():return {"type":"http.request","body":b""}
        await RequestGuard(downstream)({"type":"http","path":"/api/settings","method":"PUT","headers":[(b"host",b"192.168.1.2:8000")],"client":("192.168.1.3",1234)},receive,send)
        assert sent[0]["status"]==403
    asyncio.run(run())
