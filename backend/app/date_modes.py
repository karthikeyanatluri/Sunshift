"""Date-mode context and local, explicitly supplied day-ahead inputs."""
from contextvars import ContextVar
from datetime import date, datetime, timedelta, timezone
import csv, io, json, math
from threading import RLock
import pandas as pd
from fastapi import APIRouter
from pydantic import BaseModel, Field, ConfigDict
from .data import DataError, SOLAR, TEMPERATURE, DIRECT, DIFFUSE
from .guards import MAX_CSV_BYTES, MAX_NUMBER, revision
from . import config

MODE = ContextVar("sunshift_date_mode", default=None)
MODES = {"historical", "future", "current"}
LOCK = RLock()
FILE = config.DATA_DIR / "current_days.json"
COLS = ("timestamp", "solar_kw", "demand_kw", "planned_demand_kw", "temperature_c", "direct_radiation_w_m2", "diffuse_radiation_w_m2")
router = APIRouter(prefix="/api/current-data")

def selected(value):
    try:
        d = date.fromisoformat(value)
        if d.isoformat()!=value: raise ValueError()
    except (ValueError, TypeError): raise DataError("Enter a valid UTC date (YYYY-MM-DD).")
    mode=MODE.get() or "historical"
    if mode not in MODES:raise DataError("Unknown date mode")
    if mode=="historical" and d.year!=2019:raise DataError("Historical evaluation is limited to 2019. Select future simulation or imported data.")
    if mode!="historical" and not 2020<=d.year<=2099:raise DataError("Select a date in 2020–2099 for future simulation or imported data.")
    return mode,d

def source_date(d):
    # UTC-hour alignment is intentional; leap day uses the nearest preceding date.
    return d.replace(year=2019,day=28 if d.month==2 and d.day==29 else d.day).isoformat()

def stored():
    with LOCK:
        try:return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
        except (OSError,ValueError) as exc:raise DataError("Saved current-day inputs are unreadable") from exc

def get_day(value):
    day=stored().get(value)
    if day is None:raise DataError("No imported data for this UTC date. Import the 8-day CSV in Setup, or select future simulation.")
    return day

def replay_key(value):
    mode,_=selected(value)
    if mode=="historical":return value
    return f"{mode}:{value}"+(":"+revision(get_day(value)) if mode=="current" else "")

def context(date):
    value=date
    mode,d=selected(value)
    if mode=="historical":return {"mode":mode,"date":value,"reference_date":value,"notice":"Uses recorded 2019 weather, not a weather forecast. Real day-ahead error would be higher."}
    if mode=="future":return {"mode":mode,"date":value,"reference_date":source_date(d),"notice":f"Simulated scenario: historical UTC-hour reference {source_date(d)} mapped to {value}. Not actual or predicted weather for the selected date. Berlin daylight-saving labels use the selected date."}
    day=get_day(value)
    return {"mode":mode,"date":value,"reference_date":None,"weather_issued_at":day["weather_issued_at"],"notice":"Imported site data; model transferred from German historical data. Uncalibrated model quantiles, not locally validated. Dispatch uses predicted solar and user-entered planned demand, not future actuals. Imported weather is user-declared day-ahead forecast; accuracy is not guaranteed."}

def stamp(value):
    dt=datetime.fromisoformat(value.replace("Z","+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:raise ValueError("Timestamp must include timezone")
    return dt.astimezone(timezone.utc)

class ImportDay(BaseModel):
    model_config=ConfigDict(extra="forbid")
    date:str
    weather_issued_at:str
    csv:str=Field(max_length=MAX_CSV_BYTES)
    replace:bool=False
    expected_revision:str|None=None

@router.get("")
def available():
    data=stored()
    return {"dates":sorted(data),"revisions":{k:revision(v) for k,v in data.items()},"columns":list(COLS)}

@router.get("/export")
def export_day(date:str):
    return {"date":date,**get_day(date)}

@router.delete("/{date}")
def delete_day(date:str,expected_revision:str):
    with LOCK:
        data=stored()
        if date not in data:raise DataError("Date not found")
        if revision(data[date])!=expected_revision:raise DataError("Imported day changed. Reload before deleting.")
        del data[date];tmp=FILE.with_suffix(".tmp");tmp.write_text(json.dumps(data),encoding="utf-8");tmp.replace(FILE)
    return {"deleted":date}

@router.post("/import")
def import_day(p:ImportDay):
    try:d=date.fromisoformat(p.date);assert d.isoformat()==p.date and 2020<=d.year<=2099
    except (ValueError,AssertionError):raise DataError("Import a valid UTC day from 2020 to 2099")
    start=datetime.combine(d,datetime.min.time(),timezone.utc)
    try:issued=stamp(p.weather_issued_at)
    except (ValueError,OverflowError):raise DataError("Enter weather forecast issue timestamp with timezone")
    if issued>start or issued>datetime.now(timezone.utc):raise DataError("Weather forecast must have been issued no later than the selected day start")
    if len(p.csv.encode("utf-8"))>MAX_CSV_BYTES:raise DataError("CSV exceeds 2 MiB")
    reader=csv.DictReader(io.StringIO(p.csv.lstrip("\ufeff")),strict=True)
    rows={};errors=[]
    try:
        if reader.fieldnames is None or len(reader.fieldnames)!=len(COLS) or set(reader.fieldnames)!=set(COLS):raise DataError("CSV columns must be: "+", ".join(COLS))
        for row in reader:
            if reader.line_num>194:raise DataError("Import exactly 192 hourly rows (7 history days and target day)")
            try:
                if None in row or any(row.get(c) is None for c in COLS):raise ValueError("Missing or extra column")
                t=stamp(row["timestamp"])
                if t.minute or t.second or t.microsecond or not start-timedelta(days=7)<=t<start+timedelta(days=1):raise ValueError("Timestamp outside the required 8-day hourly UTC window")
                key=t.isoformat()
                if key in rows:raise ValueError("Duplicate timestamp")
                r={}
                for k in COLS[1:]:
                    v=float(row[k]) if row[k].strip() else None
                    if v is not None and (not math.isfinite(v) or abs(v)>MAX_NUMBER or (k!="temperature_c" and v<0)):raise ValueError("Invalid "+k)
                    r[k]=v
                if t<start and r["solar_kw"] is None:raise ValueError("History requires observed solar_kw")
                if t<start and t+timedelta(hours=1)>datetime.now(timezone.utc):raise ValueError("Solar history must be a completed observation")
                if t>=start:
                    if r["planned_demand_kw"] is None:raise ValueError("Target requires planned_demand_kw")
                    if t+timedelta(hours=1)>datetime.now(timezone.utc) and (r["solar_kw"] is not None or r["demand_kw"] is not None):raise ValueError("Future actual measurements must be blank")
                rows[key]=r
            except (ValueError,TypeError,OverflowError) as exc:errors.append(f"Row {reader.line_num}: {exc}")
    except csv.Error as exc:raise DataError(f"Malformed CSV at row {reader.line_num}: {exc}") from exc
    if errors:raise DataError("; ".join(errors))
    if len(rows)!=192:raise DataError(f"Expected 192 distinct UTC hours; received {len(rows)}. No data saved.")
    value={"weather_issued_at":issued.isoformat(),"rows":rows}
    with LOCK:
        data=stored()
        if p.date in data and not p.replace:raise DataError("Date already imported. Select explicit replacement to update it.")
        if p.date in data and p.expected_revision!=revision(data[p.date]):raise DataError("Imported day changed. Reload before replacing.")
        if p.date not in data and len(data)>=366:raise DataError("Imported-day storage limit reached (366 dates)")
        data[p.date]=value;tmp=FILE.with_suffix(".tmp");tmp.write_text(json.dumps(data),encoding="utf-8");tmp.replace(FILE)
    return {"date":p.date,"hours":len(rows),"source":"user imported"}

def imported_frame(value,service,settings,missing=False):
    from .features import make_features
    from .forecast import predict_raw
    if settings is None:raise DataError("Save site solar capacity and demand settings before forecasting imported site kW data.")
    day=get_day(value);frame=pd.DataFrame.from_dict(day["rows"],orient="index").sort_index();frame.index=pd.to_datetime(frame.index,utc=True)
    frame=frame.rename(columns={"temperature_c":TEMPERATURE,"direct_radiation_w_m2":DIRECT,"diffuse_radiation_w_m2":DIFFUSE}).astype(float)
    factor=settings.solar_capacity/service.quality["scale_divisors"][SOLAR]
    if factor<=0 or not math.isfinite(factor):raise DataError("Invalid solar capacity scale")
    national=frame.copy();national["solar_kw"]/=factor
    if not national["solar_kw"].dropna().map(math.isfinite).all():raise DataError("Solar history exceeds the supported scale.")
    features=make_features(national).iloc[-24:]
    result=predict_raw(service.models,features,missing)
    result[["p10","p50","p90"]]*=factor
    result=result.join(frame[["solar_kw","demand_kw","planned_demand_kw"]]);result["hour"]=result.index.tz_convert(config.DISPLAY_TIMEZONE).hour;result["time"]=result.index.tz_convert(config.DISPLAY_TIMEZONE).strftime("%d %b %H:%M %Z");result["utc_timestamp"]=result.index.strftime("%Y-%m-%dT%H:%M:%SZ")
    return result,frame
