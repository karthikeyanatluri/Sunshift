import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app import building
from datetime import datetime,timezone,timedelta

@pytest.fixture
def client(tmp_path,monkeypatch,settings):
    import backend.app.settings as campus
    monkeypatch.setattr(building,"FILE",tmp_path/"building.json")
    monkeypatch.setattr(campus,"SETTINGS_FILE",tmp_path/"campus.json")
    c=TestClient(app)
    c.put("/api/settings",json=settings.model_dump())
    return c

def config(c):
    x={"buildings":[{"name":"A"}],"zones":[{"building":"A","floor":"1","name":"Lab","daylight_limit":300,"co2_limit":900}],"equipment":[{"building":"A","floor":"1","zone":"Lab","name":"Lights","kind":"lighting","load_class":"flexible","protected":False},{"building":"A","floor":"1","zone":"Lab","name":"HVAC","kind":"HVAC","load_class":"essential","protected":False}],"stale_minutes":60}
    r=c.put("/api/building/settings",json=x);assert r.status_code==200,r.text
    return x
def import_rows(c,rows):
    r=c.post("/api/building/import",json={"csv": "timestamp,building,floor,zone,equipment,measure,value,unit\n"+"\n".join(rows)})
    assert r.status_code==200,r.text
    return r.json()

def test_empty(client):
    assert client.get("/api/building/settings").json()["release_ready"] is False
    data=client.get("/api/building/readings").json()
    assert data["power_kw"] is None
    assert data["tank_level"] is None
    assert data["equipment"]==[]
    assert client.get("/api/building/recommendations").json()["recommendations"]==[]

def test_import_and_reject(client):
    config(client);t=datetime.now(timezone.utc).isoformat()
    result=import_rows(client,[f"{t},A,1,Lab,Lights,power,5,kW",f"{t},A,1,Lab,Lights,occupancy,0,count",f"{t},A,1,Lab,Lights,power,5,kW","2019-06-21T10:00:00,A,1,Lab,Lights,power,5,kW",f"{t},A,1,Lab,Unknown,power,5,kW",f"{t},A,1,Lab,Lights,temperature,5,kW"])
    assert result["accepted"]==2 and len(result["rejected"])==4
    before=client.get("/api/building/readings").json()
    assert before["power_kw"] is None and before["lighting_kw"]==5
    rec=client.get("/api/building/recommendations").json()["recommendations"][0]
    result=client.post(f"/api/building/recommendations/{rec['id']}/decision",json={"decision":"reject"})
    assert result.status_code==200,result.text
    after=client.get("/api/building/readings").json()
    assert before["readings"]==after["readings"]
    assert client.post("/api/building/simulate",json={"scenario":"approved recommendation","recommendation_id":rec["id"]}).status_code==400

def test_approval_simulation_only(client):
    config(client);t=datetime.now(timezone.utc).isoformat()
    import_rows(client,[f"{t},A,1,Lab,Lights,power,5,kW",f"{t},A,1,Lab,Lights,occupancy,0,count"])
    rec=client.get("/api/building/recommendations").json()["recommendations"][0]
    assert client.post(f"/api/building/recommendations/{rec['id']}/decision",json={"decision":"approve"}).status_code==200
    r=client.post("/api/building/simulate",json={"scenario":"approved recommendation","recommendation_id":rec["id"]})
    assert r.json()["after"]["equipment_kw"]==0
    assert client.get("/api/building/readings").json()["lighting_kw"]==5

def test_excess_and_stale(client):
    config(client)
    before=client.get("/api/plan?date=2019-06-21").json()
    t="2019-06-21T12:00:00+00:00"
    import_rows(client,[f"{t},A,1,Lab,Lights,power,10000,kW"])
    data=client.get("/api/building/readings?date=2019-06-21").json()
    assert data["class_checks"][0]["excess_kw"]>0
    assert data["equipment"][0]["status"]=="Stale"
    assert client.get("/api/plan?date=2019-06-21").json()==before

def test_battery_failure(client):
    r=client.post("/api/building/simulate",json={"scenario":"battery failure","date":"2019-06-21","start_hour":12})
    assert r.status_code==200,r.text
    rows=r.json()["hours_after"];start=next(i for i,h in enumerate(rows) if h["hour"]==12)
    assert all(h["charge_kw"]==0 and h["discharge_kw"]==0 for h in rows[start:])
    assert all(h["demand_kw"]==b["demand_kw"] for h,b in zip(rows,r.json()["hours_before"]))

def test_missing_scenario(client):
    config(client)
    assert client.post("/api/building/simulate",json={"scenario":"extreme heat","equipment":["A","1","Lab","HVAC"],"value":40}).status_code==400


def test_building_types_are_optional_metadata(client):
    old = config(client)
    types = client.get("/api/building/settings").json()["building_types"]
    assert "Academic / classrooms" in types and "Laboratory" not in types
    assert "Teaching laboratory" in types and "Hostel / residence" in types
    assert {"Hospital / clinic", "Industrial / manufacturing", "Residential apartments", "Commercial office", "Agriculture / greenhouse", "Renewable energy / utility facility"} <= set(types)
    before = client.get("/api/plan?date=2019-06-21").json()
    old["buildings"][0]["category"] = "Teaching laboratory"
    r = client.put("/api/building/settings",json=old)
    assert r.status_code == 200 and r.json()["settings"]["buildings"][0]["category"] == "Teaching laboratory"
    assert client.get("/api/plan?date=2019-06-21").json() == before
    old["buildings"][0]["category"] = "Hospital / clinic"
    assert client.put("/api/building/settings",json=old).status_code == 200
    assert client.get("/api/plan?date=2019-06-21").json() == before
    old["buildings"][0]["category"] = "unsupported"
    assert client.put("/api/building/settings",json=old).status_code == 422
    del old["buildings"][0]["category"]
    assert client.put("/api/building/settings",json=old).json()["settings"]["buildings"][0]["category"] is None


def test_filters_use_saved_records_and_readings(client):
    x=config(client)
    x["buildings"].append({"name":"B"})
    x["zones"].extend([{"building":"A","floor":"2","name":"Room"},{"building":"B","floor":"1","name":"Lab"}])
    x["equipment"].extend([{"building":"A","floor":"2","zone":"Room","name":"Light2","kind":"lighting","load_class":"flexible","protected":False},{"building":"B","floor":"1","zone":"Lab","name":"LightB","kind":"lighting","load_class":"flexible","protected":False}])
    assert client.put("/api/building/settings",json=x).status_code==200
    t=datetime.now(timezone.utc).isoformat()
    rows=[f"{t},A,1,Lab,Lights,power,5,kW",f"{t},A,1,Lab,HVAC,power,10,kW",f"{t},A,2,Room,Light2,power,3,kW",f"{t},B,1,Lab,LightB,power,7,kW"]
    assert import_rows(client,rows)["accepted"]==4
    assert client.get("/api/building/readings").json()["power_kw"]==25
    a=client.get("/api/building/readings",params={"building":"A"}).json()
    assert a["power_kw"]==18 and len(a["equipment"])==3
    a2=client.get("/api/building/readings",params={"building":"A","floor":"2","zone":"Room"}).json()
    assert a2["power_kw"]==3 and len(a2["readings"])==1 and a2["hvac_kw"] is None
    b=client.get("/api/building/readings",params={"building":"B","floor":"1","zone":"Lab"}).json()
    assert b["power_kw"]==7 and b["equipment"][0]["building"]=="B"
    assert client.get("/api/building/readings",params={"building":"B","floor":"2"}).json()["power_kw"] is None


def test_duplicate_validation_identifies_record(client):
    x=config(client)
    before=client.get("/api/building/settings").json()
    x["zones"].append(dict(x["zones"][0]))
    r=client.put("/api/building/settings",json=x)
    assert r.status_code==422 and "Duplicate zone: A / 1 / Lab" in r.text
    assert client.get("/api/building/settings").json()==before


def test_local_drawing_pdf_extract_does_not_save(client):
    import base64, sys, subprocess, importlib.util
    from backend.app.config import BACKEND_DIR
    root=BACKEND_DIR.parent
    local=root/".venv"/("Scripts/python.exe" if sys.platform=="win32" else "bin/python")
    exe=sys.executable if importlib.util.find_spec("fitz") else str(local)
    if not importlib.util.find_spec("fitz") and not local.is_file():pytest.skip("Optional local PyMuPDF unavailable")
    fixture=subprocess.run([exe,"-c","import fitz,sys;d=fitz.open();p=d.new_page();p.insert_text((50,50),'Classroom 101');p.insert_text((50,100),'Library');sys.stdout.buffer.write(d.tobytes())"],capture_output=True,timeout=20)
    if fixture.returncode:pytest.skip("Optional local PyMuPDF unavailable")
    before=client.get("/api/building/settings").json()
    r=client.post("/api/building/drawing/extract",json={"pdf_base64":base64.b64encode(fixture.stdout).decode()})
    assert r.status_code==200,r.text
    assert {x["text"] for x in r.json()["labels"]}=={"Classroom 101","Library"}
    assert client.get("/api/building/settings").json()==before
    assert client.post("/api/building/drawing/extract",json={"pdf_base64":"not pdf"}).status_code==400
