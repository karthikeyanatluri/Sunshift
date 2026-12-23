import pytest
import numpy as np
import pandas as pd
from datetime import datetime,timezone
from backend.app.settings import Job
from backend.app.planner import make_plan,dispatch
from backend.app.allocator import allocate
from backend.app.battery import Battery
from backend.tests.test_building import client,config,import_rows

def assert_energy(rows):
    for row in rows:
        assert row["solar_kw"]+row["coal_kw"]+row["grid_kw"]+row["discharge_kw"]+row["unserved_kwh"]==pytest.approx(row["demand_kw"]+row["charge_kw"]+row["curtailed_kwh"]+row["excess_kwh"],abs=1e-7)
        for k in row["demand_by_class"]:
            assert sum(row["allocation"][k].values())+row["unserved_by_class"][k]==pytest.approx(row["demand_by_class"][k],abs=1e-7)

def post(c,scenario,**kwargs):return c.post("/api/building/simulate",json={"scenario":scenario,**kwargs})

def test_conflicting_occupancy(client):
    d=config(client);d["equipment"].append({"building":"A","floor":"1","zone":"Lab","name":"Sensor","kind":"sensor","load_class":"essential","protected":False})
    assert client.put("/api/building/settings",json=d).status_code==200
    t=datetime.now(timezone.utc).isoformat()
    import_rows(client,[f"{t},A,1,Lab,Lights,power,5,kW",f"{t},A,1,Lab,Lights,occupancy,0,count",f"{t},A,1,Lab,Sensor,occupancy,7,count",f"{t},A,1,Lab,Sensor,power,2,kW",f"{t},A,1,Lab,HVAC,power,10,kW"])
    assert client.get("/api/building/recommendations").json()["recommendations"]==[]
    assert any("Conflicting occupancy" in x["reason"] for x in client.get("/api/building/alerts").json()["alerts"])
    data=client.get("/api/building/readings").json();assert data["power_kw"]==17;assert data["equipment"][0]["occupancy"] is None

def test_protected_after_approval(client):
    d=config(client);t=datetime.now(timezone.utc).isoformat()
    import_rows(client,[f"{t},A,1,Lab,Lights,power,5,kW",f"{t},A,1,Lab,Lights,occupancy,0,count"])
    rec=client.get("/api/building/recommendations").json()["recommendations"][0]
    assert client.post(f"/api/building/recommendations/{rec['id']}/decision",json={"decision":"approve"}).status_code==200
    d["equipment"][0]["protected"]=True
    assert client.put("/api/building/settings",json=d).status_code==200
    assert post(client,"approved recommendation",recommendation_id=rec["id"]).status_code==400
    assert client.get("/api/building/readings").json()["lighting_kw"]==5

@pytest.mark.parametrize("change",[{"team_name":" "},{"contact_email":"@x.y"},{"contact_email":"x@y."},{"effective_date":"2999-01-01"}])
def test_legal_invalid(client,change):
    d={"team_name":"Team","contact_email":"team@example.com","effective_date":"2020-01-01",**change}
    assert client.put("/api/building/settings",json=d).status_code==422

def test_date_separation(client):
    config(client);t=datetime.now(timezone.utc).isoformat()
    import_rows(client,[f"{t},A,1,Lab,Lights,power,5,kW"])
    d=client.get("/api/building/readings?date=2019-06-21").json()
    assert d["class_checks"][0]["status"]=="Not available"
    assert "historical" in d["monitoring_mode"]
    assert d["lighting_kw"]==5

def test_ev_job_type_window(client,settings):
    job={"name":"Pump","power":10,"duration":1,"usual":12,"earliest":10,"deadline":15,"season":"all","kind":"water pump"}
    settings.jobs=[Job(**job)]
    client.put("/api/settings",json=settings.model_dump())
    assert post(client,"EV peak",date="2019-06-21",start_utc_hour=10,equipment=["Pump"],value=20).status_code==400
    job.update(name="EV",kind="EV charging");settings.jobs=[Job(**job)]
    client.put("/api/settings",json=settings.model_dump())
    assert post(client,"EV peak",date="2019-06-21",start_utc_hour=23,equipment=["EV"],value=20).status_code==400
    r=post(client,"EV peak",date="2019-06-21",start_utc_hour=10,equipment=["EV"],value=20)
    assert r.status_code==200,r.text
    x=r.json();assert x["before"]["demand_kwh"]==pytest.approx(x["after"]["demand_kwh"]);assert_energy(x["hours_after"])

def test_battery_failure_usable(client):
    r=post(client,"battery failure",date="2019-06-21",start_utc_hour=12)
    assert r.status_code==200,r.text
    x=r.json();assert_energy(x["hours_after"])
    assert all(q["battery_available"] is False and q["spare_battery_kwh"]==q["usable_battery_kwh"]==q["reserve_kwh"]==0 for q in x["hours_after"][12:])

def test_delta_no_double_count(client):
    d=config(client);d["equipment"][1].update(power_limit=10,kw_per_degree=2)
    assert client.put("/api/building/settings",json=d).status_code==200
    payload={"date":"2019-06-21","equipment":["A","1","Lab","HVAC"],"campus_impact":True,"start_utc_hour":12,"duration_hours":2,"baseline_power_kw":10,"value":15}
    r=post(client,"HVAC overload",**payload);assert r.status_code==200,r.text
    x=r.json();assert x["after"]["demand_kwh"]-x["before"]["demand_kwh"]==pytest.approx(10)
    for i,(a,b) in enumerate(zip(x["hours_before"],x["hours_after"])):
        assert b["demand_by_class"]["essential"]-a["demand_by_class"]["essential"]==pytest.approx(5 if i in (12,13) else 0)
        assert b["demand_by_class"]["critical"]==a["demand_by_class"]["critical"]
    assert_energy(x["hours_after"])
    assert client.get("/api/building/readings").json()["power_kw"] is None
    assert post(client,"HVAC overload",**{**payload,"baseline_power_kw":100000}).status_code==400
    assert post(client,"HVAC overload",**{**payload,"baseline_power_kw":None}).status_code==400

def test_historical_power_preferred_and_heat(client):
    d=config(client);d["equipment"][1].update(kw_per_degree=2)
    client.put("/api/building/settings",json=d)
    import_rows(client,["2019-06-21T12:00:00Z,A,1,Lab,HVAC,power,20,kW","2019-06-21T12:00:00Z,A,1,Lab,HVAC,temperature,25,C"])
    r=post(client,"extreme heat",date="2019-06-21",equipment=["A","1","Lab","HVAC"],campus_impact=True,start_utc_hour=12,duration_hours=1,value=30,baseline_power_kw=99,baseline_value=99)
    assert r.status_code==200,r.text
    x=r.json();assert x["equipment_intervals"][0]["original_kw"]==20 and x["equipment_intervals"][0]["simulated_kw"]==30
    assert x["after"]["demand_kwh"]-x["before"]["demand_kwh"]==pytest.approx(10)
    assert_energy(x["hours_after"])

def test_low_occupancy_requires_assumed_power(client):
    config(client)
    args={"date":"2019-06-21","equipment":["A","1","Lab","Lights"],"campus_impact":True,"start_utc_hour":12,"duration_hours":1,"baseline_power_kw":5,"baseline_value":10,"value":0}
    assert post(client,"low occupancy",**args).status_code==400
    r=post(client,"low occupancy",**args,simulated_power_kw=2)
    assert r.status_code==200,r.text;d=r.json();assert d["after"]["demand_kwh"]-d["before"]["demand_kwh"]==pytest.approx(-3);assert_energy(d["hours_after"])

def test_emergency_pumping(client,settings):
    d=config(client);d["equipment"].append({"building":"A","floor":"1","zone":"Lab","name":"Pump","kind":"water pump","load_class":"flexible","protected":False,"scheduler_job":"Pump","tank_capacity":1000,"tank_min":100,"flow_rate":1})
    assert client.put("/api/building/settings",json=d).status_code==200
    settings.jobs=[Job(name="Pump",kind="water pump",power=10,duration=2,usual=14,earliest=10,deadline=18,season="all")]
    client.put("/api/settings",json=settings.model_dump())
    args={"date":"2019-06-21","equipment":["A","1","Lab","Pump"],"start_utc_hour":5,"baseline_value":150,"value":50}
    r=post(client,"low water",**args);assert r.status_code==200,r.text
    x=r.json();assert x["before"]["demand_kwh"]==pytest.approx(x["after"]["demand_kwh"]);assert x["after"]["starting_tank_level_L"]==50
    assert x["hours_after"][5]["demand_by_class"]["essential"]-x["hours_before"][5]["demand_by_class"]["essential"]==pytest.approx(10)
    assert x["hours_after"][5]["job_dispatch"][0]["name"]=="Pump";assert_energy(x["hours_after"])

def test_ambiguous_berlin_hour(client):
    assert post(client,"battery failure",date="2019-10-27",start_hour=2).status_code==400
    assert post(client,"battery failure",date="2019-10-27",start_utc_hour=1).status_code==200

def test_scheduler_service_before_backup(settings):
    rng=np.random.default_rng(42);settings.battery_start=settings.battery_min;settings.coal_min=0;settings.coal_max=100;settings.ramp_up=100;settings.ramp_down=100;settings.reserve_summer=0
    settings.jobs=[Job(name="Test load",power=35,duration=2,usual=8,earliest=0,deadline=24,season="all")]
    idx=pd.date_range("2019-06-21",periods=24,freq="h",tz="UTC")
    profile={"seasons":{"summer":{"peak_hours":[]}}}
    def score(rows):return tuple(round(sum(r["unserved_by_class"][k] for r in rows),8) for k in ("critical","essential","flexible"))
    for _ in range(12):
        sun=rng.integers(0,160,24).astype(float);demand=rng.integers(40,180,24).astype(float)
        f=pd.DataFrame({"utc_timestamp":idx.astype(str),"time":idx.astype(str),"hour":idx.hour,"solar_kw":sun,"demand_kw":demand,"planned_demand_kw":demand,"p10":sun,"p50":sun,"p90":sun,"weather_missing":False},index=idx)
        original=make_plan(f,settings,profile,battery=False);proposed=make_plan(f,settings,profile,{"Test load":"approve"},battery=False)
        # Evaluate forecast schedule without online deferral; no future actual observations.
        proposed["proposals"][0]["decision"]="reject"
        a=dispatch(f,original,settings,battery=False);b=dispatch(f,proposed,settings,battery=False)
        assert score(b)<=score(a);assert_energy(b)

def test_random_energy_balance(settings):
    rng=np.random.default_rng(42)
    for _ in range(10000):
        d=dict(zip(["critical","essential","flexible"],rng.random(3)*700));b=Battery(settings)
        solar=float(rng.uniform(0,900));coal=float(rng.uniform(settings.coal_min,settings.coal_max));grid=float(rng.uniform(0,200))
        a=allocate(d,solar,coal,settings.coal_min,settings.coal_max,grid,b,100)
        assert solar+a["discharge_kw"]+a["coal_kw"]+a["grid_kw"]+a["unserved_kwh"]==pytest.approx(sum(d.values())+a["charge_kw"]+a["curtailed_kwh"]+a["excess_kwh"],abs=1e-7)
        assert all(sum(a["allocation"][k].values())+a["unserved_by_class"][k]==pytest.approx(d[k]) for k in d)

def test_sensor_failure_preserves_demand_and_missing_value(client):
    d=config(client);d["equipment"].append({"building":"A","floor":"1","zone":"Lab","name":"Sensor","kind":"sensor","load_class":"essential","protected":False})
    client.put("/api/building/settings",json=d)
    import_rows(client,["2019-06-21T12:00:00Z,A,1,Lab,Sensor,power,2,kW","2019-06-21T12:00:00Z,A,1,Lab,Sensor,co2,400,ppm"])
    r=post(client,"sensor failure",date="2019-06-21",equipment=["A","1","Lab","Sensor"],campus_impact=True,start_utc_hour=12,duration_hours=1)
    assert r.status_code==200,r.text
    x=r.json();assert x["after"]["demand_kwh"]==pytest.approx(x["before"]["demand_kwh"])
    assert all(v["simulated"] is None for v in x["sensor_readings"])
    assert_energy(x["hours_after"])

def test_low_daylight_explicit_power(client):
    config(client)
    payload={"date":"2019-06-21","equipment":["A","1","Lab","Lights"],"campus_impact":True,"start_utc_hour":12,"duration_hours":1,"baseline_power_kw":5,"baseline_value":500,"value":100,"simulated_power_kw":8}
    r=post(client,"low daylight",**payload)
    assert r.status_code==200,r.text
    assert r.json()["after"]["demand_kwh"]-r.json()["before"]["demand_kwh"]==pytest.approx(3)
    assert_energy(r.json()["hours_after"])

def test_pump_failure_linked_job_replacement(client,settings):
    d=config(client);d["equipment"].append({"building":"A","floor":"1","zone":"Lab","name":"Pump","kind":"water pump","load_class":"flexible","protected":False,"scheduler_job":"Pump"})
    client.put("/api/building/settings",json=d)
    settings.jobs=[Job(name="Pump",kind="water pump",power=10,duration=1,usual=14,earliest=10,deadline=18,season="all")]
    client.put("/api/settings",json=settings.model_dump())
    r=post(client,"pump failure",date="2019-06-21",equipment=["A","1","Lab","Pump"],campus_impact=True,start_utc_hour=12,duration_hours=1,baseline_power_kw=10)
    assert r.status_code==200,r.text
    x=r.json();assert x["before"]["demand_kwh"]-x["after"]["demand_kwh"]==pytest.approx(10);assert_energy(x["hours_after"])

def test_approved_campus_switch_off_needs_historical_occupancy(client):
    config(client);t=datetime.now(timezone.utc).isoformat()
    import_rows(client,[f"{t},A,1,Lab,Lights,power,5,kW",f"{t},A,1,Lab,Lights,occupancy,0,count"])
    rec=client.get("/api/building/recommendations").json()["recommendations"][0]
    client.post(f"/api/building/recommendations/{rec['id']}/decision",json={"decision":"approve"})
    args={"date":"2019-06-21","recommendation_id":rec["id"],"campus_impact":True,"start_utc_hour":12,"duration_hours":1,"baseline_power_kw":5}
    assert post(client,"approved recommendation",**args).status_code==400
    import_rows(client,["2019-06-21T12:00:00Z,A,1,Lab,Lights,occupancy,0,count","2019-06-21T12:00:00Z,A,1,Lab,Lights,power,5,kW"])
    r=post(client,"approved recommendation",**args)
    assert r.status_code==200,r.text
    x=r.json();assert x["before"]["demand_kwh"]-x["after"]["demand_kwh"]==pytest.approx(5);assert_energy(x["hours_after"])
