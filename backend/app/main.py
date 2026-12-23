from fastapi import FastAPI, Request, Header, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal
from functools import lru_cache
import os
from .data import DataError,SOLAR,ACTUAL_LOAD
from .forecast import service,records,metrics,NOTICE,PREDICTIONS
from .settings import Settings,read_settings,save_settings
from .profile import get_profile
from .planner import run_plan,make_plan,dispatch
from .alerts import collect_alerts
from .summary import energy_summary
from . import config
from .guards import RequestGuard, revision, validate_numbers
from .replay_state import decisions, LOCK as REPLAY_LOCK, read as replay_read, write as replay_write, advance
from .forecast import MODEL_FILE
from pydantic import model_validator
import pandas as pd
from .date_modes import MODE, selected, context as date_context, source_date, imported_frame, replay_key, router as current_router
app=FastAPI(title="SunShift")
app.add_middleware(RequestGuard)
@app.middleware("http")
async def date_mode_context(request:Request,call_next):
    token=MODE.set(request.query_params.get("mode"))
    try:return await call_next(request)
    finally:MODE.reset(token)
app.include_router(current_router)
app.get("/api/date-context")(date_context)
@app.exception_handler(DataError)
async def data_error(request:Request,exc:DataError):
    return PlainTextResponse(str(exc),status_code=400)
@app.exception_handler(RequestValidationError)
async def validation_error(request:Request,exc:RequestValidationError):
    return PlainTextResponse("; ".join(f"{'.'.join(map(str,e['loc']))}: {e['msg']}" for e in exc.errors()),status_code=422)
@app.get("/api/health")
def health():
    try:
        if any(not p.is_file() for p in (config.TIME_SERIES_FILE,config.WEATHER_FILE,MODEL_FILE)):raise DataError("Required file missing")
        service()
    except Exception:
        from fastapi.responses import JSONResponse
        return JSONResponse({"service":"SunShift","api_revision":2,"ready":False},status_code=503)
    return {"service":"SunShift","api_revision":2,"ready":True}
@app.get("/api/settings")
def settings():
    s=read_settings(False)
    value=s.model_dump() if s else None
    return {"settings":value,"required":list(Settings.model_fields),"source":"illustrative demo assumptions" if os.environ.get("SUNSHIFT_PUBLIC_DEMO")=="1" else "entered by user","revision":revision(value)}
@app.put("/api/settings")
def update_settings(value:Settings,if_match:str|None=Header(default=None)):
    with REPLAY_LOCK:
        previous=read_settings(False)
        if if_match is not None and if_match!=revision(previous.model_dump() if previous else None):raise HTTPException(409,"Site settings changed. Reload and review before saving.")
        saved=save_settings(value).model_dump()
        return {"settings":saved,"source":"entered by user","revision":revision(saved)}
@lru_cache(maxsize=1)
def training_profile():return get_profile(service().frame)
@app.get("/api/data-profile")
def data_profile():return training_profile()
@app.get("/api/data-quality")
def quality():return service().quality
def factors(s):
    if not s:return 1.,1.
    d=service().quality["scale_divisors"]
    return s.solar_capacity/d[SOLAR],s.peak_demand/d[ACTUAL_LOAD]
def scaled(date,s,missing=False,for_dispatch=True):
    mode,d=selected(date)
    if mode=="current":
        day,_=imported_frame(date,service(),s,missing)
        if for_dispatch:
            day["solar_kw"]=day.p50
            day["demand_kw"]=day.planned_demand_kw
        return day
    day=service().day(date if mode=="historical" else source_date(d),missing).copy();solar,load=factors(s)
    if mode=="future":
        day.index=pd.date_range(pd.Timestamp(date,tz="UTC"),periods=24,freq="h")
        local=day.index.tz_convert(config.DISPLAY_TIMEZONE)
        day["hour"]=local.hour;day["time"]=local.strftime("%d %b %H:%M %Z")
        day["utc_timestamp"]=day.index.strftime("%Y-%m-%dT%H:%M:%SZ")
    day[PREDICTIONS+["solar_kw"]]*=solar
    day[["demand_kw","planned_demand_kw"]]*=load
    return day
def scale_metrics(m,factor):
    for key in ("mae","rmse","baseline_mae"):
        if m[key] is not None:m[key]*=factor
    if m["pinball"]:m["pinball"]={k:v*factor for k,v in m["pinball"].items()}
    return m
@app.get("/api/forecast")
def forecast(date:str):
    s=read_settings(False);f=service()
    mode,_=selected(date)
    if mode!="historical":
        if mode=="current":
            day,frame=imported_frame(date,f,s)
            m=metrics(frame,day)
        else:
            day=scaled(date,s)
            m={"hours":0,"mae":None,"rmse":None,"pinball":None,"coverage":None,"baseline_mae":None}
        return {**date_context(date),"hours":records(day),"metrics":m,"unit":"kW" if s else "MW"}
    return {"date":date,"hours":records(scaled(date,s)),"metrics":scale_metrics(metrics(f.frame,f.day(date)),factors(s)[0]),"unit":"kW" if s else "MW","notice":NOTICE}
@app.get("/api/metrics")
def all_metrics():
    s=read_settings(False);f=service()
    return {**scale_metrics(metrics(f.frame,f.forecasts),factors(s)[0]),"unit":"kW" if s else "MW"}
@lru_cache(maxsize=1)
def national_benchmark():
    from .evidence import paired_benchmark
    f=service()
    return paired_benchmark(f.frame,f.forecasts,f.fallback_forecasts)
@app.get("/api/metrics/evidence")
def benchmark_evidence():
    s=read_settings(False);factor=factors(s)[0]
    data=national_benchmark()
    methods={name:{**m,**{k:m[k]*factor if m[k] is not None else None for k in ("mae","rmse")}} for name,m in data["methods"].items()}
    return {**data,"methods":methods,"unit":"kW" if s else "MW","training_start":config.TRAIN_START,
            "test_start":config.TEST_START,"test_end_exclusive":config.TEST_END,
            "notice":"Historical recorded-weather benchmark on matched daylight hours. Not a live forecast accuracy claim."}
@app.get("/api/plan")
def plan(date:str):
    from .building import emergency_events
    mode,_=selected(date)
    s=read_settings();day=scaled(date,s);result=run_plan(day,s,training_profile(),decisions.get(replay_key(date)),emergency_events(day,s,planning_only=mode=="current") if mode!="future" else None)
    return {"date":date,**(date_context(date) if mode!="historical" else {}),**result,"alerts":collect_alerts(result["hours"],s,result["jobs"])}
@app.get("/api/jobs")
def jobs(date:str):
    s=read_settings();return {"jobs":make_plan(scaled(date,s),s,training_profile(),decisions.get(replay_key(date)))["proposals"]}
class Decision(BaseModel):
    date:str
    name:str
    decision:Literal["approve","reject"]
    replay_hour:int=Field(ge=-1,le=23)
class ReplayProgress(BaseModel):
    date:str
    hour:int=Field(ge=0,le=23)
@app.post("/api/replay/progress")
def replay_progress(value:ReplayProgress):
    # Validate the historical date without changing original dispatch.
    scaled(value.date,read_settings())
    return {"hour":advance(replay_key(value.date),value.hour)}
@app.post("/api/jobs/decision")
def job_decision(value:Decision):
    with REPLAY_LOCK:
        items=jobs(value.date)["jobs"]
        found=next((j for j in items if j["name"]==value.name),None)
        if not found:raise DataError("Job not found")
        key=replay_key(value.date);data=replay_read();hour=max(value.replay_hour,data["progress"].get(key,-1))
        if hour>=found["start_index"] or (value.decision=="approve" and hour>=found["proposed_start_index"]):raise DataError("Job has already started and is locked")
        data["decisions"].setdefault(key,{})[value.name]=value.decision
        replay_write(data)
        return jobs(value.date)
class SimulationRequest(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    date:str
    cloud:float=Field(ge=0,le=1)
    cloudStartHour:int|None=Field(default=None,ge=0,le=23)
    cloudStartUtcHour:int|None=Field(default=None,ge=0,le=23)
    demandChange:float=Field(ge=-100)
    batteryStart:float=Field(ge=0,le=100)
    coalRamp:float=Field(gt=0)
    gridEnabled:bool
    weatherMissing:bool
    coalFailed:bool
    gridFailed:bool
    @model_validator(mode="after")
    def bounds(self):return validate_numbers(self)
@app.post("/api/simulate")
def simulate(p:SimulationRequest):
    s=read_settings()
    if not s.battery_min<=p.batteryStart<=s.battery_max:raise DataError("Battery start outside configured limits")
    from .building import emergency_events
    mode,_=selected(p.date)
    day=scaled(p.date,s);fixed=make_plan(day,s,training_profile(),decisions.get(replay_key(p.date)));events=emergency_events(day,s,planning_only=mode=="current") if mode!="future" else None
    before=dispatch(day,fixed,s,emergency_events=events)
    actual=scaled(p.date,s,p.weatherMissing)
    indexes=[i for i,h in enumerate(actual.hour) if h==p.cloudStartHour]
    if p.cloudStartUtcHour is not None:start=p.cloudStartUtcHour
    elif len(indexes)==1:start=indexes[0]
    else:raise DataError("Berlin start hour is missing or ambiguous; select UTC start hour")
    actual.iloc[start:,actual.columns.get_loc("solar_kw")]*=1-s.cloud_loss/100*p.cloud
    actual.iloc[start:,actual.columns.get_loc("demand_kw")]*=1+p.demandChange/100
    after=dispatch(actual,fixed,s,battery_start=p.batteryStart,coal_ramp=p.coalRamp,grid_enabled=p.gridEnabled,coal_failed=p.coalFailed,grid_failed=p.gridFailed,fail_start=start,emergency_events=events)
    return {"date":p.date,"before":before,"after":after,"before_summary":energy_summary(before),"after_summary":energy_summary(after),"alerts":collect_alerts(after,s,fixed["proposals"])}
@app.get("/api/summary")
def summary(date:str):
    s=read_settings();p=plan(date)
    return {"date":date,**(date_context(date) if selected(date)[0]!="historical" else {}),"metrics":forecast(date)["metrics"],"energy":energy_summary(p["hours"]),"baseline":energy_summary(p["baseline"]),"hours":p["hours"],"alerts":p["alerts"]}
from .building import router as building_router
app.include_router(building_router)
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
frontend_dist=config.BACKEND_DIR.parent/"frontend"/"dist"
@app.get("/privacy")
@app.get("/terms")
def legal_page():return FileResponse(frontend_dist/"index.html")
# Explicit SPA links are served before the static mount; API paths stay unchanged.
@app.get("/overview", include_in_schema=False)
@app.get("/forecast", include_in_schema=False)
@app.get("/energy-plan", include_in_schema=False)
@app.get("/buildings", include_in_schema=False)
@app.get("/sandbox", include_in_schema=False)
@app.get("/alerts", include_in_schema=False)
@app.get("/daily-summary", include_in_schema=False)
@app.get("/setup", include_in_schema=False)
def dashboard_page():return FileResponse(frontend_dist/"index.html")
if frontend_dist.is_dir():app.mount("/",StaticFiles(directory=frontend_dist,html=True),name="frontend")


