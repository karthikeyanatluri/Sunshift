import numpy as np
import pandas as pd
import pytest
from backend.app.features import make_features,WEATHER
from backend.app.forecast import predict_raw
from backend.app.planner import dispatch,make_plan
from backend.app.battery import Battery
from backend.app.allocator import allocate
from backend.app.profile import profile
from backend.app.data import SOLAR,ACTUAL_LOAD,DataError
@pytest.fixture
def frame():
    idx=pd.date_range("2019-06-21",periods=24,freq="h",tz="UTC")
    return pd.DataFrame({"utc_timestamp":idx.astype(str),"time":idx.astype(str),"hour":idx.hour,"solar_kw":[0]*6+[350]*12+[0]*6,"demand_kw":[200]*12+[650]*12,"planned_demand_kw":[200]*12+[500]*12,"p10":[0]*6+[150]*12+[0]*6,"p50":[0]*6+[300]*12+[0]*6,"p90":[0]*6+[450]*12+[0]*6,"weather_missing":False},index=idx)
profile_data={"seasons":{"summer":{"peak_hours":[18,19,20,21,22]}}}
@pytest.mark.parametrize("failure,grid,battery",[(False,False,True),(True,False,True),(True,True,True),(False,True,False)])
def test_dispatch(frame,settings,failure,grid,battery):
    plan=make_plan(frame,settings,profile_data,battery=battery)
    rows=dispatch(frame,plan,settings,coal_failed=failure,grid_enabled=grid,battery=battery,fail_start=12)
    previous=None
    for i,r in enumerate(rows):
        assert r["solar_kw"]+r["discharge_kw"]+r["coal_kw"]+r["grid_kw"]+r["unserved_kwh"]==pytest.approx(r["demand_kw"]+r["charge_kw"]+r["curtailed_kwh"]+r["excess_kwh"])
        for k,a in r["allocation"].items():assert sum(a.values())+r["unserved_by_class"][k]==pytest.approx(r["demand_by_class"][k])
        if r["unserved_by_class"]["critical"]>1e-7:assert sum(r["allocation"]["essential"].values())+sum(r["allocation"]["flexible"].values())<1e-7
        if failure and i>=12:assert r["coal_kw"]==0
        elif previous is not None:assert abs(r["coal_kw"]-previous)<=settings.ramp_up+1e-7
        previous=r["coal_kw"]
        assert not (r["charge_kw"]>1e-8 and r["discharge_kw"]>1e-8)
        if battery:assert settings.battery_min-1e-7<=r["battery_pct"]<=settings.battery_max+1e-7
        else:assert r["battery_kwh"]==0
def test_reserve(settings):
    b=Battery(settings,start=30)
    a=allocate({"critical":0,"essential":500,"flexible":0},0,0,0,0,0,b,100)
    assert a["discharge_kw"]==0
    b.reset();a=allocate({"critical":500,"essential":0,"flexible":0},0,0,0,0,0,b,100)
    assert a["discharge_kw"]>0 and b.soc>=b.minimum
def test_no_leakage(frame,settings):
    a=make_plan(frame,settings,profile_data)
    frame["solar_kw"]*=100;frame["demand_kw"]*=100
    b=make_plan(frame,settings,profile_data)
    np.testing.assert_array_equal(a["coal"],b["coal"])
    with pytest.raises(DataError):profile(frame)
def test_job(frame,settings):
    from backend.app.settings import Job
    settings.jobs=[Job(name="Pump",power=20,duration=2,usual=1,earliest=0,deadline=17,season="all")]
    plan=make_plan(frame,settings,profile_data,{"Pump":"approve"})
    assert sum(plan["jobs"])==40
    assert sum(plan["demand"])==pytest.approx(sum(frame.planned_demand_kw))
    assert plan["proposals"][0]["deadline_met"]
def test_features_no_recent_solar():
    idx=pd.date_range("2018-01-01",periods=300,freq="h",tz="UTC")
    f=pd.DataFrame({"solar_kw":np.arange(300.)},index=idx)
    for col in WEATHER:f[col]=1.
    initial=make_features(f).iloc[-1];f.iloc[-24:,0]=9999
    pd.testing.assert_series_equal(initial,make_features(f).iloc[-1])
def test_quantile_order_and_fallback():
    class Fake:
        def __init__(self,n):self.n=n
        def predict(self,frame):return np.full(len(frame),self.n)
    idx=pd.date_range("2019-01-01",periods=2,freq="h",tz="UTC")
    f=pd.DataFrame({"solar_kw":[1,2]},index=idx)
    for col in WEATHER:f[col]=[1,np.nan]
    pred=predict_raw({"weather":[Fake(8),Fake(4),Fake(-1)],"fallback":[Fake(9),Fake(12),Fake(6)]},make_features(f))
    assert pred.weather_missing.tolist()==[False,True]
    assert pred[["p10","p50","p90"]].values.tolist()==[[0,4,8],[6,9,12]]
def test_live_job_deferral(frame,settings):
    from backend.app.settings import Job
    settings.jobs=[Job(name="Pump",power=20,duration=2,usual=1,earliest=1,deadline=4,season="all")]
    settings.battery_start=settings.battery_min
    settings.coal_min=0;settings.coal_max=0
    frame["p50"]=0.;frame["solar_kw"]=0.
    plan=make_plan(frame,settings,profile_data,{"Pump":"approve"})
    rows=dispatch(frame,plan,settings)
    assert any(r["jobs_delayed"] for r in rows)
    jobs=[j for r in rows for j in r["job_dispatch"]]
    assert len(jobs)==2 and sum(j["requested_kwh"] for j in jobs)==40
    assert sum(r["demand_kw"] for r in rows)==pytest.approx(sum(frame.demand_kw))
def test_profile_training_only_and_mutation():
    idx=pd.date_range("2018-01-01","2019-01-03",freq="h",tz="UTC")
    f=pd.DataFrame({SOLAR:np.arange(len(idx),dtype=float)+1,ACTUAL_LOAD:np.arange(len(idx),dtype=float)+2},index=idx)
    mask=f.index.year<2019
    original=profile(f.loc[mask])
    f.loc[~mask,[SOLAR,ACTUAL_LOAD]]=99999999
    assert profile(f.loc[mask])==original
