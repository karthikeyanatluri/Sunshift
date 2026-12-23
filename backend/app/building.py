"""Optional building monitoring. No equipment data is inferred from OPSD."""
import csv, io, json, math, hashlib, re
from datetime import datetime, timezone, timedelta, date as Date
from threading import RLock
from typing import Literal, get_args
from pydantic import BaseModel, ConfigDict, Field, model_validator
from fastapi import APIRouter, Header, HTTPException
from .config import DATA_DIR
from .data import DataError
from .guards import revision, validate_numbers, MAX_CSV_BYTES, MAX_CSV_ROWS, MAX_READINGS, MAX_NUMBER

FILE=DATA_DIR/"building_data.json"
LOCK=RLock()
router=APIRouter(prefix="/api/building")
CLASSES=("critical","essential","flexible")
def valid_emails(value):
    return bool(value.strip()) and all(re.fullmatch(r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}",x.strip()) for x in value.split(","))
def legal_missing(s):
    missing=[]
    if not s.get("team_name","").strip():missing.append("team_name")
    if not valid_emails(s.get("contact_email","")):missing.append("contact_email")
    try:
        if not s.get("effective_date") or Date.fromisoformat(str(s["effective_date"]))>datetime.now(timezone.utc).date():missing.append("effective_date")
    except (ValueError,TypeError):missing.append("effective_date")
    return missing
UNITS={"power":"kW","temperature":"C","humidity":"%","occupancy":"count","daylight":"lux","tank_level":"L","co2":"ppm","flow":"L/min"}
COLS=("timestamp","building","floor","zone","equipment","measure","value","unit")
class Model(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    @model_validator(mode="after")
    def numerical_limits(self):return validate_numbers(self)
BuildingType=Literal[
    "Academic / classrooms", "Teaching laboratory", "Research laboratory",
    "Library / learning centre", "Administration / offices", "Hostel / residence",
    "Dining / cafeteria", "Auditorium / event hall", "Sports / recreation",
    "Health centre", "Workshop / makerspace", "IT / data centre",
    "Utility / plant room", "Commercial office", "Retail / shopping centre",
    "Residential apartments", "Single-family residence", "Hospital / clinic",
    "Hotel / resort", "Industrial / manufacturing", "Warehouse / logistics",
    "Public / government building", "Transport / terminal", "Agriculture / greenhouse",
    "Renewable energy / utility facility", "Community / cultural centre", "Mixed-use", "Other"
]
BUILDING_TYPES=get_args(BuildingType)
class Building(Model):
    name:str=Field(min_length=1)
    category:BuildingType|None=None
    floor_area:float|None=Field(default=None,gt=0)
class Zone(Model):
    building:str
    floor:str=Field(min_length=1)
    name:str=Field(min_length=1)
    occupancy_schedule:str|None=None
    occupancy_limit:int|None=Field(default=None,ge=0)
    daylight_limit:float|None=Field(default=None,ge=0)
    co2_limit:float|None=Field(default=None,gt=0)
class Equipment(Model):
    building:str
    floor:str
    zone:str
    name:str=Field(min_length=1)
    kind:Literal["HVAC","lighting","water pump","sensor","other"]
    load_class:Literal["critical","essential","flexible"]
    protected:bool
    rated_power:float|None=Field(default=None,gt=0)
    schedule:str|None=None
    temperature_min:float|None=None
    temperature_max:float|None=None
    humidity_min:float|None=Field(default=None,ge=0,le=100)
    humidity_max:float|None=Field(default=None,ge=0,le=100)
    kw_per_degree:float|None=Field(default=None,gt=0)
    tank_capacity:float|None=Field(default=None,gt=0)
    tank_min:float|None=Field(default=None,ge=0)
    flow_rate:float|None=Field(default=None,gt=0)
    power_limit:float|None=Field(default=None,gt=0)
    duration_minutes:float|None=Field(default=None,gt=0)
    scheduler_job:str|None=None
    @model_validator(mode="after")
    def ranges(self):
        for a,b in [(self.temperature_min,self.temperature_max),(self.humidity_min,self.humidity_max),(self.tank_min,self.tank_capacity)]:
            if a is not None and b is not None and a>b:raise ValueError("Minimum cannot exceed maximum")
        return self
class Settings(Model):
    buildings:list[Building]=Field(default_factory=list,max_length=1000)
    zones:list[Zone]=Field(default_factory=list,max_length=10000)
    equipment:list[Equipment]=Field(default_factory=list,max_length=10000)
    stale_minutes:float|None=Field(default=None,gt=0,le=5256000)
    team_name:str=""
    contact_email:str=""
    effective_date:Date|None=None
    @model_validator(mode="after")
    def refs(self):
        bn=[b.name for b in self.buildings]
        zn=[(z.building,z.floor,z.name) for z in self.zones]
        en=[key(e.model_dump()) for e in self.equipment]
        for label,values in (("building",bn),("zone",zn),("equipment",en)):
            seen={}
            for i,value in enumerate(values,1):
                if value in seen:
                    name=" / ".join(value) if isinstance(value,tuple) else value
                    raise ValueError(f"Duplicate {label}: {name} (records {seen[value]} and {i}). Rename or remove one.")
                seen[value]=i
        if any(z.building not in bn for z in self.zones):raise ValueError("Zone building not found")
        if any(k[:3] not in zn for k in en):raise ValueError("Equipment zone not found")
        if self.contact_email and not valid_emails(self.contact_email):raise ValueError("Enter valid contact email addresses")
        if self.team_name and not self.team_name.strip():raise ValueError("Enter a nonblank team name")
        if any(not x.strip() or x!=x.strip() for x in bn+[q for z in zn for q in z]+[q for e in en for q in e]):raise ValueError("Record names cannot be blank or have leading/trailing spaces")
        links=[e.scheduler_job for e in self.equipment if e.scheduler_job]
        if len(links)!=len(set(links)):raise ValueError("A scheduler job can represent only one equipment record")
        if self.effective_date and self.effective_date>datetime.now(timezone.utc).date():raise ValueError("Effective date cannot be in the future")
        return self

def key(x):return tuple(x[k] for k in ("building","floor","zone"))+(x.get("equipment",x.get("name")),)
def blank():return {"settings":Settings().model_dump(mode="json"),"readings":[],"decisions":[]}
def read():
    with LOCK:return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else blank()
def write(d):
    with LOCK:
        tmp=FILE.with_suffix(".tmp");tmp.write_text(json.dumps(d,indent=2,allow_nan=False),encoding="utf-8");tmp.replace(FILE)
def release(s):
    missing=legal_missing(s)
    return {"release_ready":not missing,"release_missing":missing}
@router.get("/settings")
def get_settings():
    import os
    s=read()["settings"];return {"settings":s,"building_types":list(BUILDING_TYPES),"revision":revision(s),**release(s),**({"public_demo":True} if os.environ.get("SUNSHIFT_PUBLIC_DEMO")=="1" else {})}
@router.put("/settings")
def put_settings(s:Settings,clear_data:bool=False,if_match:str|None=Header(default=None)):
    with LOCK:
        d=read();new=s.model_dump(mode="json");keys={key(e) for e in new["equipment"]}
        if if_match is not None and if_match!=revision(d["settings"]):raise HTTPException(409,"Building settings changed. Reload and review before saving.")
        if clear_data:d["readings"]=[];d["decisions"]=[]
        elif any(key(r) not in keys for r in d["readings"]):raise DataError("Export and explicitly clear readings before removing equipment")
        d["settings"]=new;write(d)
        return {"settings":new,"building_types":list(BUILDING_TYPES),"revision":revision(new),**release(new)}
class DrawingUpload(Model):
    pdf_base64:str|None=Field(default=None,max_length=14_000_000)
    image_base64:str|None=Field(default=None,max_length=14_000_000)

@router.post("/drawing/extract")
def drawing_extract(p:DrawingUpload):
    # PDF bytes are passed only to a local, time-limited extraction process.
    import base64, binascii, importlib.util, subprocess, sys
    from .config import BACKEND_DIR
    from .drawing_extract import MAX_BYTES
    if bool(p.pdf_base64)==bool(p.image_base64):raise DataError("Choose exactly one PDF or image.")
    image=bool(p.image_base64)
    try: data=base64.b64decode(p.image_base64 or p.pdf_base64,validate=True)
    except (ValueError,binascii.Error) as exc: raise DataError("Invalid PDF upload") from exc
    if len(data)>MAX_BYTES or (not image and not data.startswith(b"%PDF-")):raise DataError("Choose a valid drawing of up to 10 MB")
    root=BACKEND_DIR.parent
    interpreter=sys.executable
    if not image and importlib.util.find_spec("fitz") is None:
        local=root/".venv"/("Scripts/python.exe" if sys.platform=="win32" else "bin/python")
        if not local.is_file():raise DataError("PDF text extraction is unavailable. Install PyMuPDF locally or use SVG/manual labels.")
        interpreter=str(local)
    try:
        result=subprocess.run([interpreter,"-m","backend.app.drawing_extract"]+(["--image"] if image else []),input=data,capture_output=True,cwd=root,timeout=25,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        parsed=json.loads(result.stdout)
    except subprocess.TimeoutExpired as exc:raise DataError("PDF extraction timed out. Try a smaller drawing.") from exc
    except (OSError,ValueError) as exc:raise DataError("Local PDF extractor unavailable or unable to read this file.") from exc
    if result.returncode or "error" in parsed:raise DataError(parsed.get("error","PDF extraction failed"))
    return parsed

class Import(Model):
    csv:str=Field(max_length=MAX_CSV_BYTES)
    source:Literal["CSV import","entered by user"]="CSV import"
def parse_time(s):
    dt=datetime.fromisoformat(s.replace("Z","+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:raise ValueError("Timestamp must include timezone")
    return dt.astimezone(timezone.utc)
@router.post("/import")
def import_csv(p:Import):
    if len(p.csv.encode("utf-8"))>MAX_CSV_BYTES:raise HTTPException(413,"CSV exceeds 2 MiB. Split into smaller files.")
    with LOCK:
        d=read();equipment={key(e):e for e in d["settings"]["equipment"]}
        reader=csv.DictReader(io.StringIO(p.csv.lstrip("\ufeff")),strict=True)
        try:fields=reader.fieldnames
        except csv.Error as exc:raise DataError("Invalid CSV header: "+str(exc)) from exc
        if fields is None or len(fields)!=len(COLS) or set(fields)!=set(COLS):raise DataError("CSV must contain: "+", ".join(COLS))
        errors=[];accepted=0
        existing={(key(r),r["timestamp"],r["measure"]) for r in d["readings"]}
        try:
            for row_number,row in enumerate(reader,1):
                if row_number>MAX_CSV_ROWS:raise DataError("CSV exceeds 10,000 data rows. Split into smaller files; no rows saved.")
                try:
                    if None in row or any(row.get(c) is None or not row[c].strip() for c in COLS):raise ValueError("Missing or extra column")
                    r={c:row[c].strip() for c in COLS};r["timestamp"]=parse_time(r["timestamp"]).isoformat()
                    if key(r) not in equipment:raise ValueError("Equipment not configured")
                    m=r["measure"];unit=UNITS.get(m)
                    if unit is None or unit!=r["unit"]:raise ValueError("Unknown measure or incorrect unit; expected "+str(unit))
                    v=float(r["value"])
                    if not math.isfinite(v) or abs(v)>MAX_NUMBER or (m!="temperature" and v<0) or (m=="humidity" and v>100) or (m=="occupancy" and not v.is_integer()):raise ValueError("Invalid value")
                    e=equipment[key(r)]
                    if m=="tank_level" and e["tank_capacity"] is not None and v>e["tank_capacity"]:raise ValueError("Tank level exceeds capacity")
                    identifier=(key(r),r["timestamp"],m)
                    if identifier in existing:raise ValueError("Duplicate reading")
                    if len(d["readings"])>=MAX_READINGS:raise HTTPException(409,"Reading capacity reached. Export readings before deleting old data; import not saved.")
                    existing.add(identifier);r["value"]=v;r["source"]=p.source;d["readings"].append(r);accepted+=1
                except (ValueError,TypeError,OverflowError) as exc:errors.append({"row":reader.line_num,"reason":str(exc)})
        except csv.Error as exc:errors.append({"row":reader.line_num,"reason":str(exc)})
        write(d)
    return {"accepted":accepted,"rejected":errors}
def latest(d):
    result={}
    for r in d["readings"]:
        k=(key(r),r["measure"])
        if k not in result or result[k]["timestamp"]<=r["timestamp"]:result[k]=r
    return result
def freshness(r,s,now=None):
    if r is None:return "Not available"
    if s["stale_minutes"] is None:return "Age limit not configured"
    age=((now or datetime.now(timezone.utc))-parse_time(r["timestamp"])).total_seconds()
    if age<0:return "Future timestamp"
    return "Stale" if age>s["stale_minutes"]*60 else "Current"
def val(r):return r["value"] if r else None
def subset(d,building=None,floor=None,zone=None):
    return [e for e in d["settings"]["equipment"] if (not building or e["building"]==building) and (not floor or e["floor"]==floor) and (not zone or e["zone"]==zone)]
def emergency_events(frame,campus,d=None,planning_only=False):
    """Observed low water can reprioritize an existing job, never add a job.
    Every interval uses only readings already available at its start.
    """
    d=read() if d is None else d;s=d["settings"];events={}
    if s["stale_minutes"] is None:return events
    jobs={j.name:j for j in campus.jobs if j.kind=="water pump"}
    levels={}
    for r in d["readings"]:
        if r["measure"]=="tank_level" and (not planning_only or parse_time(r["timestamp"])<frame.index[0]):levels.setdefault(key(r),[]).append((parse_time(r["timestamp"]),r["value"]))
    for e in s["equipment"]:
        j=jobs.get(e["scheduler_job"])
        if e["kind"]!="water pump" or e["protected"] or e["load_class"]!="flexible" or not j or any(e[k] is None for k in ("tank_capacity","tank_min","flow_rate","rated_power")):continue
        if abs(j.power-e["rated_power"])>1e-8:continue
        readings=sorted(levels.get(key(e),()))
        n=0;previous=None
        for i,stamp in enumerate(frame.index):
            while n<len(readings) and readings[n][0]<=stamp:previous=readings[n];n+=1
            if previous is None or (stamp-previous[0]).total_seconds()>s["stale_minutes"]*60:continue
            if previous[1]<e["tank_min"] and previous[1]+e["flow_rate"]*60*j.duration<=e["tank_capacity"] and i+j.duration<=len(frame):events.setdefault(i,[]).append(j.name)
    return events
def class_checks(d,date):
    if not date:return []
    from .date_modes import MODE
    if MODE.get() in ("future","current"):return [{"status":"Not available","reason":"Simulated or planned demand is not measured site demand; no reconciliation is performed."}]
    from .main import plan
    from .settings import read_settings
    if not read_settings(False):return [{"status":"Not available","reason":"Campus setup required to reconcile equipment power"}]
    relevant=[r for r in d["readings"] if r["measure"]=="power" and r["timestamp"][:10]==date]
    if not relevant:return [{"status":"Not available","reason":"No equipment power readings match the selected historical UTC date"}] if d["readings"] else []
    if not date.startswith("2019-"):return [{"status":"Not available","reason":"Campus replay data is only available in 2019"}]
    hours={parse_time(r["utc_timestamp"]).replace(minute=0,second=0,microsecond=0):r for r in plan(date)["hours"]}
    eq={key(e):e for e in d["settings"]["equipment"]};groups={}
    for r in relevant:
        h=parse_time(r["timestamp"]).replace(minute=0,second=0,microsecond=0)
        groups.setdefault(h,{}).setdefault(key(r),[]).append(r["value"])
    out=[]
    for h,items in groups.items():
        if h not in hours:continue
        for c in CLASSES:
            vals=[sum(v)/len(v) for k,v in items.items() if ("essential" if eq[k]["scheduler_job"] in hours[h].get("essential_pump_jobs",()) else eq[k]["load_class"])==c]
            if not vals:continue
            total=sum(vals);limit=hours[h]["demand_by_class"][c]
            if total>limit+1e-8:out.append({"timestamp":h.isoformat(),"class":c,"equipment_kw":total,"demand_kw":limit,"excess_kw":total-limit,"reason":"Correct equipment readings or campus demand; equipment is already included in demand"})
    return out
@router.get("/readings")
def readings(building:str|None=None,floor:str|None=None,zone:str|None=None,date:str|None=None):
    d=read();s=d["settings"];ls=latest(d);eq=subset(d,building,floor,zone);keys={key(e) for e in eq}
    def power(items):
        values=[val(ls.get((key(e),"power"))) for e in items]
        return sum(values) if values and all(x is not None for x in values) else None
    zone_index={}
    for (k,m),r in ls.items():zone_index.setdefault((k[:3],m),[]).append(r)
    def zone_value(e,m):
        rs=zone_index.get((key(e)[:3],m),[])
        return rs[0]["value"] if rs and len({r["value"] for r in rs})==1 else None
    rows=[]
    for e in eq:
        r=ls.get((key(e),"power"))
        rows.append({**e,"kw":val(r),"occupancy":zone_value(e,"occupancy"),"temperature":zone_value(e,"temperature"),"status":freshness(r,s),"updated":r["timestamp"] if r else None})
    raw=[r for r in d["readings"] if key(r) in keys]
    series=[]
    power_by_time={}
    for r in raw:
        if r["measure"]=="power":power_by_time.setdefault(r["timestamp"],{})[key(r)]=r["value"]
    required={key(e) for e in eq}
    for t,v in sorted(power_by_time.items()):
        series.append({"timestamp":t,"power":sum(v[k] for k in required) if required and required<=v.keys() else None})
    tanks=[val(ls.get((key(e),"tank_level"))) for e in eq if e["kind"]=="water pump"]
    stamps={r["updated"] for r in rows if r["updated"] is not None}
    quality="Not available" if any(r["kw"] is None for r in rows) or not rows else "Latest readings (different timestamps)" if len(stamps)>1 else "Latest readings"
    if any(r["status"]!="Current" for r in rows):quality+="; check reading status"
    return {"readings":raw,"equipment":rows,"power_quality":quality,"power_kw":power(eq),"hvac_kw":power([e for e in eq if e["kind"]=="HVAC"]),"lighting_kw":power([e for e in eq if e["kind"]=="lighting"]),"tank_level":sum(tanks) if tanks and all(t is not None for t in tanks) else None,"series":series,"class_checks":class_checks(d,date),"monitoring_mode":"Latest user readings; not historical replay","reconciliation_date":date,"decisions":d["decisions"]}
def recommendations_for(d,date=None):
    from .date_modes import MODE, replay_key
    s=d["settings"];ls=latest(d);out=[]
    logs={x["id"]:x for x in d["decisions"]}
    zones={(z["building"],z["floor"],z["name"]):z for z in s["zones"]}
    zone_index={}
    for (k,m),r in ls.items():zone_index.setdefault((k[:3],m),[]).append(r)
    def get(e,m,zone=False):
        r=ls.get((key(e),m));rs=zone_index.get((key(e)[:3],m),[]) if zone else ([r] if r else [])
        if not rs or any(freshness(r,s)!="Current" for r in rs):return None
        if len({r["value"] for r in rs})!=1:return None
        return rs[0]["value"]
    def add(e,action,reason,values,target=None,job=None,replay_date=None):
        obj={"equipment":list(key(e)),"action":action,"reason":reason,"values":values,"target_kw":target,"scheduler_job":job,"date":replay_date}
        if replay_date and MODE.get()=="current":obj.update(mode="current",input_revision=replay_key(replay_date))
        obj["id"]=hashlib.sha256(json.dumps([obj,e,zones[key(e)[:3]],s["stale_minutes"]],sort_keys=True).encode()).hexdigest()[:24]
        log=logs.get(obj["id"])
        obj["decision"]=log["decision"] if log else "pending";out.append(obj)
    for e in s["equipment"]:
        z=zones[key(e)[:3]];p=get(e,"power");occ=get(e,"occupancy",True);daylight=get(e,"daylight",True)
        if e["kind"]=="water pump":
            level=get(e,"tank_level")
            if level is not None and e["tank_min"] is not None and level<e["tank_min"] and not e["protected"] and e["load_class"]!="critical":
                add(e,"Essential pumping","Tank below minimum; do not delay pumping",{"level_L":level,"minimum_L":e["tank_min"]},job=e["scheduler_job"])
            continue
        if e["protected"] or e["load_class"]=="critical":continue
        if p is None or p<=0 or e["load_class"]!="flexible":continue
        temp=get(e,"temperature",True);humidity=get(e,"humidity",True);co2=get(e,"co2",True)
        safe=all(x is not None for x in [temp,humidity,co2,e["temperature_min"],e["temperature_max"],e["humidity_min"],e["humidity_max"],z["co2_limit"]]) and e["temperature_min"]<temp<e["temperature_max"] and e["humidity_min"]<humidity<e["humidity_max"] and co2<z["co2_limit"]
        if occ==0 and (e["kind"]=="lighting" or (e["kind"]=="HVAC" and safe)):
            add(e,"Switch off","Empty zone; current limits satisfied where applicable. Review simulation only; future comfort and air quality are not predicted.",{"occupancy":occ,"power_kw":p,"temperature":temp,"humidity":humidity,"co2":co2},0)
        if e["kind"]=="lighting" and occ is not None and daylight is not None and z["daylight_limit"] is not None and daylight>z["daylight_limit"]:
            add(e,"Dim lighting","Daylight exceeds user limit; verify required illumination",{"daylight_lux":daylight,"limit_lux":z["daylight_limit"],"power_kw":p})
    # Scheduler recommendations use only its existing forecast-based proposals.
    if date and MODE.get()!="future":
        from .main import jobs,forecast
        from .settings import read_settings
        if read_settings(False) and any(e["scheduler_job"] for e in s["equipment"]):
            try:proposals=jobs(date)["jobs"];hours=forecast(date)["hours"]
            except DataError:
                if MODE.get()=="current":return out
                raise
            campus=read_settings()
            historical_index={}
            stamp=parse_time(hours[0]["utc_timestamp"])
            if s["stale_minutes"] is not None:
                cutoff=stamp-timedelta(minutes=s["stale_minutes"])
                for r in d["readings"]:
                    if cutoff<=parse_time(r["timestamp"])<stamp:
                        k=(key(r),r["measure"])
                        if k not in historical_index or historical_index[k]["timestamp"]<r["timestamp"]:historical_index[k]=r
            historical_zones={}
            for (k,m),r in historical_index.items():historical_zones.setdefault((k[:3],m),[]).append(r)
            def historical(e,m,j,zone=False):
                # Safety inputs must be available at planning time; do not use the replay day's future observations.
                r=historical_index.get((key(e),m));rs=historical_zones.get((key(e)[:3],m),[]) if zone else ([r] if r else [])
                return rs[0]["value"] if rs and len({r["value"] for r in rs})==1 else None
            for e in s["equipment"]:
                if e["protected"] or e["load_class"]!="flexible" or e["kind"] not in ("HVAC","water pump"):continue
                j=next((j for j in proposals if j["name"]==e["scheduler_job"]),None)
                if not j:continue
                job=next((x for x in campus.jobs if x.name==j["name"]),None)
                if not job or job.kind!=("water pump" if e["kind"]=="water pump" else "pre-cooling"):continue
                surplus=[h["p50"]-h["planned_demand_kw"] for h in hours[j["proposed_start_index"]:j["proposed_start_index"]+j["duration"]]]
                if not surplus or min(surplus)<=0 or j["proposed"]==j["usual"]:continue
                if e["kind"]=="water pump":
                    level=historical(e,"tank_level",j)
                    if any(x is None for x in [level,e["tank_min"],e["tank_capacity"],e["flow_rate"]]) or level<e["tank_min"] or level+e["flow_rate"]*60*j["duration"]>e["tank_capacity"]:continue
                else:
                    temp=historical(e,"temperature",j,True);hum=historical(e,"humidity",j,True);co2=historical(e,"co2",j,True);z=zones[key(e)[:3]]
                    if any(x is None for x in [temp,hum,co2,e["temperature_min"],e["temperature_max"],e["humidity_min"],e["humidity_max"],z["co2_limit"]]) or not (e["temperature_min"]<temp<=e["temperature_max"] and e["humidity_min"]<=hum<=e["humidity_max"] and co2<=z["co2_limit"]):continue
                add(e,"Schedule pumping" if e["kind"]=="water pump" else "Consider pre-cooling","Forecast solar surplus at existing scheduler proposal; simulation only, no thermal model",{"surplus_kw":min(surplus),"usual_hour":j["usual"],"proposed_hour":j["proposed"],"job_power_kw":j["power"],"duration_hours":j["duration"],"proposed_utc_timestamp":j["proposed_utc_timestamp"],**({"tank_level_L":level,"tank_min_L":e["tank_min"],"tank_capacity_L":e["tank_capacity"],"flow_L_min":e["flow_rate"]} if e["kind"]=="water pump" else {"temperature_C":temp,"humidity_pct":hum,"co2_ppm":co2,"temperature_min":e["temperature_min"],"temperature_max":e["temperature_max"],"humidity_min":e["humidity_min"],"humidity_max":e["humidity_max"],"co2_limit":z["co2_limit"]})},job=j["name"],replay_date=date)
    return out
@router.get("/recommendations")
def recommendations(date:str|None=None):return {"recommendations":recommendations_for(read(),date)}
class Decision(Model):
    decision:Literal["approve","reject"]
    date:str|None=None
@router.post("/recommendations/{id}/decision")
def decide(id:str,p:Decision):
    with LOCK:
        d=read();r=next((r for r in recommendations_for(d,p.date) if r["id"]==id),None)
        if not r:raise DataError("Recommendation is no longer available")
        if r["decision"]!="pending":raise DataError("Recommendation already decided")
        log={**r,"decision":p.decision,"timestamp":datetime.now(timezone.utc).isoformat(),"simulated":True}
        d["decisions"].append(log);write(d)
    return log
@router.get("/alerts")
def alerts(date:str|None=None):
    d=read();s=d["settings"];out=[];ls=latest(d);powers={};latest_by_eq={};zone_occupancy={}
    for r in d["readings"]:
        if r["measure"]=="power":powers.setdefault(key(r),[]).append(r)
    for (k,m),r in ls.items():
        latest_by_eq.setdefault(k,[]).append((m,r))
        if m=="occupancy" and freshness(r,s)=="Current":zone_occupancy.setdefault(k[:3],[]).append(r["value"])
    for e in s["equipment"]:
        rs=sorted(powers.get(key(e),[]),key=lambda r:r["timestamp"])
        for m,r in latest_by_eq.get(key(e),[]):
            if freshness(r,s) in ("Stale","Future timestamp"):out.append({"severity":"Warning","reason":freshness(r,s)+" "+m+" reading","equipment":list(key(e)),"timestamp":r["timestamp"]})
        limit=e["power_limit"];duration=e["duration_minutes"]
        if rs and limit is not None and duration is not None and s["stale_minutes"] is not None:
            run=[]
            for r in rs:
                if r["value"]<=limit:run=[];continue
                if run and (parse_time(r["timestamp"])-parse_time(run[-1]["timestamp"])).total_seconds()/60>s["stale_minutes"]:run=[]
                run.append(r)
            if run and (parse_time(run[-1]["timestamp"])-parse_time(run[0]["timestamp"])).total_seconds()/60>=duration:out.append({"severity":"Warning","reason":"Power above limit for configured duration","equipment":list(key(e)),"power_kw":run[-1]["value"],"limit_kw":limit,"duration_minutes":duration})
    for z in s["zones"]:
        zone=(z["building"],z["floor"],z["name"])
        vals=zone_occupancy.get(zone,[])
        if len(set(vals))>1:out.append({"severity":"Warning","reason":"Conflicting occupancy readings; automatic recommendations blocked","zone":list(zone),"values":vals})
    for e in s["equipment"]:
        if e["kind"]!="water pump":continue
        r=ls.get((key(e),"tank_level"));level=val(r)
        if freshness(r,s)=="Current" and e["tank_min"] is not None and level<e["tank_min"]:
            out.append({"severity":"Critical","reason":"Tank below minimum; pumping is essential and must not be delayed","equipment":list(key(e)),"level_L":level,"minimum_L":e["tank_min"]})
    for x in class_checks(d,date):out.append({"severity":"Warning",**x})
    return {"alerts":out}
class Simulation(Model):
    scenario:Literal["extreme heat","low occupancy","HVAC overload","low water","pump failure","EV peak","low daylight","sensor failure","coal failure","grid failure","battery failure","approved recommendation"]
    date:str|None=None
    equipment:list[str]|None=None
    value:float|None=None
    start_hour:int|None=Field(default=None,ge=0,le=23)
    recommendation_id:str|None=None
    campus_impact:bool=False
    start_utc_hour:int|None=Field(default=None,ge=0,le=23)
    duration_hours:int|None=Field(default=None,gt=0,le=24)
    baseline_power_kw:float|None=Field(default=None,ge=0)
    baseline_value:float|None=None
    simulated_power_kw:float|None=Field(default=None,ge=0)

def start_index(day,p):
    if p.start_utc_hour is not None:return p.start_utc_hour
    if p.start_hour is None:raise DataError("Enter simulation start hour (UTC)")
    matches=[i for i,h in enumerate(day.hour) if h==p.start_hour]
    if len(matches)!=1:raise DataError("Berlin hour is missing or ambiguous on this date; select UTC hour")
    return matches[0]

def campus_context(p):
    from .main import scaled,training_profile,decisions
    from .date_modes import replay_key
    from .settings import read_settings
    from .planner import make_plan,dispatch
    if not p.date:raise DataError("Enter simulation date")
    campus=read_settings();day=scaled(p.date,campus);fixed=make_plan(day,campus,training_profile(),decisions.get(replay_key(p.date)))
    return campus,day,fixed,dispatch(day,fixed,campus)

def summarized(before,after,note,extra=None):
    from .summary import energy_summary
    return {"simulated":True,"before":energy_summary(before),"after":energy_summary(after),"hours_before":before,"hours_after":after,"note":note,**(extra or {})}

def linked_job(e,campus,fixed,kind=None):
    if not e["scheduler_job"]:raise DataError("Configure a linked existing scheduler job")
    j=next((j for j in fixed["proposals"] if j["name"]==e["scheduler_job"]),None)
    config=next((j for j in campus.jobs if j.name==e["scheduler_job"]),None)
    if not j or not config:raise DataError("Linked job unavailable on this replay date")
    if kind and config.kind!=kind:raise DataError("Linked job must be classified as "+kind+" in campus Setup")
    if e["load_class"]!="flexible":raise DataError("Linked scheduler equipment must use flexible demand class; emergency pumping is reclassified in simulation")
    return j

def immediate_pump(e,p,level,d):
    from .planner import dispatch
    if e["protected"] or e["load_class"]=="critical":raise DataError("Protected or critical equipment cannot be modified")
    if any(e[k] is None for k in ("tank_capacity","tank_min","flow_rate")):raise DataError("Enter tank capacity, minimum level and pump flow rate")
    if level is None or not 0<=level<e["tank_min"]:raise DataError("Enter a tank level below the minimum")
    campus,day,fixed,before=campus_context(p);j=linked_job(e,campus,fixed,"water pump")
    if level+e["flow_rate"]*60*j["duration"]>e["tank_capacity"]:raise DataError("Pump duration would exceed tank capacity")
    start=start_index(day,p);duration=j["duration"]
    if start+duration>len(day):raise DataError("Pump cannot finish within the selected replay day")
    old=j["start_index"];fixed["jobs"][old:old+duration]-=j["power"];fixed["jobs"][start:start+duration]+=j["power"]
    j["start_index"]=start;j["selected"]=int(day.hour.iloc[start]);j["decision"]="essential"
    after=dispatch(day,fixed,campus,essential_jobs=(j["name"],))
    stamp=parse_time(day.iloc[start].utc_timestamp)
    recorded=[r["value"] for r in d["readings"] if key(r)==key(e) and r["measure"]=="tank_level" and stamp<=parse_time(r["timestamp"])<stamp+timedelta(hours=1)]
    original=recorded[0] if recorded and len(set(recorded))==1 else p.baseline_value
    if original is None:raise DataError("Missing original historical tank level; enter an assumed original level")
    if not 0<=original<=e["tank_capacity"]:raise DataError("Original tank level is outside capacity")
    served=sum(x["served_kwh"] for row in after for x in row["job_dispatch"] if x["name"]==j["name"])
    result=summarized(before,after,"Existing pump job starts immediately as essential; its energy is not counted twice. Projected tank filling uses configured flow only when the full job is served, with no other inflow or outflow. Partial supply leaves the resulting level unavailable.")
    result["before"]["starting_tank_level_L"]=original
    result["after"]["starting_tank_level_L"]=level
    result["after"]["projected_tank_level_L"]=level+e["flow_rate"]*60*j["duration"] if served>=j["power"]*j["duration"]-1e-8 else None
    return result

def power_impact(d,e,p,target=None,action=None):
    """Replace an existing class or scheduled-job subset for explicitly selected UTC intervals."""
    from .planner import dispatch
    if e["protected"] or e["load_class"]=="critical":raise DataError("Protected or critical equipment cannot be modified")
    if p.duration_hours is None:raise DataError("Enter simulation duration (hours)")
    campus,day,fixed,before=campus_context(p);start=start_index(day,p)
    if start+p.duration_hours>len(day):raise DataError("Simulation duration exceeds selected UTC day")
    if any(x.get("excess_kw",0)>0 for x in class_checks(d,p.date)):raise DataError("Correct equipment power exceeding campus demand before simulating")
    job=None
    if e["scheduler_job"]:job=linked_job(e,campus,fixed,"water pump" if e["kind"]=="water pump" else "pre-cooling")
    elif e["kind"]=="water pump":raise DataError("Configure linked pump job for campus simulation")
    deltas={};overrides={};details=[];sensor_readings=[]
    def hourly(i,m,zone=False):
        stamp=parse_time(day.iloc[i].utc_timestamp)
        vals=[r["value"] for r in d["readings"] if r["measure"]==m and (key(r)[:3]==key(e)[:3] if zone else key(r)==key(e)) and stamp<=parse_time(r["timestamp"])<stamp+timedelta(hours=1)]
        if not vals:return None
        if zone and len(set(vals))!=1:return None
        return sum(vals)/len(vals)
    for i in range(start,start+p.duration_hours):
        old=hourly(i,"power")
        if old is None:old=p.baseline_power_kw
        if old is None:raise DataError("Missing historical equipment power for "+day.iloc[i].utc_timestamp+"; enter an explicit assumed baseline kW")
        desired=target
        if p.scenario=="extreme heat":
            baseline=hourly(i,"temperature",True)
            if baseline is None:baseline=p.baseline_value
            if baseline is None or p.value is None or e["kw_per_degree"] is None:raise DataError("Enter original temperature, simulated temperature and HVAC kW per degree")
            if p.value<baseline:raise DataError("Simulated heat must exceed original temperature")
            desired=old+(p.value-baseline)*e["kw_per_degree"]
        if p.scenario in ("low occupancy","low daylight"):
            m="occupancy" if p.scenario=="low occupancy" else "daylight"
            baseline=hourly(i,m,True)
            if baseline is None:baseline=p.baseline_value
            if baseline is None or p.value is None or p.value<0 or p.value>baseline or (m=="occupancy" and (not p.value.is_integer() or not float(baseline).is_integer())):raise DataError("Enter valid original and lower simulated "+m)
            desired=p.simulated_power_kw
        if p.scenario=="sensor failure":
            stamp=parse_time(day.iloc[i].utc_timestamp)
            measurements=[r for r in d["readings"] if key(r)==key(e) and stamp<=parse_time(r["timestamp"])<stamp+timedelta(hours=1)]
            if not measurements:raise DataError("Missing historical sensor observations in selected UTC interval; use equipment-only mode or import matching readings")
            sensor_readings.extend({"timestamp":r["timestamp"],"measure":r["measure"],"unit":r["unit"],"original":r["value"],"simulated":None} for r in measurements)
            desired=old # missing sensor information alone does not establish a power change
        if action=="Switch off":
            # An approval of current data is not proof of an empty historical zone.
            if hourly(i,"occupancy",True)!=0:raise DataError("Missing confirmed empty-zone occupancy in historical interval")
            if e["kind"]=="HVAC":
                z=next(z for z in d["settings"]["zones"] if (z["building"],z["floor"],z["name"])==key(e)[:3])
                t,h,c=(hourly(i,m,True) for m in ("temperature","humidity","co2"))
                if any(v is None for v in (t,h,c,e["temperature_min"],e["temperature_max"],e["humidity_min"],e["humidity_max"],z["co2_limit"])) or not(e["temperature_min"]<=t<=e["temperature_max"] and e["humidity_min"]<=h<=e["humidity_max"] and c<=z["co2_limit"]):raise DataError("Historical safety limits cannot be verified")
        if action=="Dim lighting":
            # No model of illumination after dimming, so a target cannot be certified safe.
            raise DataError("Campus dimming requires independently verified target illumination; no lighting model is configured")
        if desired is None:raise DataError("Enter simulated equipment power (kW); no automatic power impact can be inferred")
        if not math.isfinite(desired) or desired<0:raise DataError("Invalid simulated equipment power")
        if job:
            active=next((j for j in before[i]["job_dispatch"] if j["name"]==job["name"]),None)
            if not active or not(job["start_index"]<=i<job["start_index"]+job["duration"]):raise DataError("Linked job must run in each selected original interval without deferral")
            if not math.isclose(old,active["requested_kwh"],abs_tol=1e-8):raise DataError("Baseline equipment power must equal the already scheduled job power")
            overrides[(i,job["name"])]=desired
        else:
            # Ensure the original equipment reading fits the non-job portion of campus demand, even for increases.
            base=before[i]["demand_by_class"][e["load_class"]]
            if e["load_class"]=="flexible":base-=sum(j["requested_kwh"] for j in before[i]["job_dispatch"])
            stamp=parse_time(day.iloc[i].utc_timestamp);others={}
            for r in d["readings"]:
                if r["measure"]=="power" and key(r)!=key(e) and stamp<=parse_time(r["timestamp"])<stamp+timedelta(hours=1):others.setdefault(key(r),[]).append(r["value"])
            same_class={key(x) for x in d["settings"]["equipment"] if x["load_class"]==e["load_class"] and not x["scheduler_job"]}
            known_other=sum(sum(v)/len(v) for k,v in others.items() if k in same_class)
            if old+known_other>base+1e-8:raise DataError("Original equipment power plus other measured equipment exceeds its non-job campus demand class")
            deltas[(i,e["load_class"])]=desired-old
        details.append({"utc_timestamp":day.iloc[i].utc_timestamp,"original_kw":old,"simulated_kw":desired,"delta_kw":desired-old,"source":"historical reading" if hourly(i,"power") is not None else "user assumption"})
    after=dispatch(day,fixed,campus,equipment_deltas=deltas,job_power_overrides=overrides)
    return summarized(before,after,"Campus replay replaces only the existing equipment power subset during the selected UTC intervals. Assumed baselines are hypothetical; sensor failure alone does not imply a power change.",{"equipment_intervals":details,"sensor_readings":sensor_readings})

@router.post("/simulate")
def simulate(p:Simulation):
    d=read();s=d["settings"];ls=latest(d)
    if p.scenario in ("coal failure","grid failure","battery failure","EV peak"):
        from .main import training_profile,decisions
        from .planner import make_plan,dispatch
        campus,day,fixed,before=campus_context(p);start=start_index(day,p)
        if p.scenario=="EV peak":
            if p.value is None or p.value<=0:raise DataError("Enter simulated EV job power (kW)")
            name=p.equipment[0] if p.equipment else None
            job=next((j for j in campus.jobs if j.name==name and j.kind=="EV charging"),None)
            if job is None:raise DataError("Select an existing job classified as EV charging")
            updated=campus.model_copy(deep=True);target=next(j for j in updated.jobs if j.name==name)
            target.power=p.value;target.usual=int(day.hour.iloc[start])
            try:
                updated=type(campus).model_validate(updated.model_dump())
                from .date_modes import replay_key
                after=dispatch(day,make_plan(day,updated,training_profile(),{**decisions.get(replay_key(p.date),{}),name:"reject"},usual_overrides={name:start}),updated)
            except ValueError as exc:raise DataError(str(exc))
            return summarized(before,after,"EV peak uses the existing job scheduler at the selected time; its energy remains within campus flexible demand.")
        after=dispatch(day,fixed,campus,coal_failed=p.scenario=="coal failure",grid_failed=p.scenario=="grid failure",battery_failed=p.scenario=="battery failure",fail_start=start)
        return summarized(before,after,"Simulated failure persists from the selected UTC interval to day end.")
    if p.scenario=="approved recommendation":
        r=next((x for x in d["decisions"] if x["id"]==p.recommendation_id and x["decision"]=="approve"),None)
        if not r:raise DataError("Select an approved recommendation")
        # Recreate the rule from current settings/readings, including safety values. Changed or expired approvals must be renewed.
        fresh=next((x for x in recommendations_for(d,r["date"]) if x["id"]==r["id"]),None)
        if not fresh:raise DataError("Approval expired or equipment settings/readings changed; review a new recommendation")
        e=next((e for e in s["equipment"] if list(key(e))==r["equipment"]),None)
        if not e or e["protected"] or e["load_class"]=="critical":raise DataError("Equipment is protected or unavailable")
        if r["action"] in ("Schedule pumping","Consider pre-cooling"):
            from .date_modes import MODE
            from .date_modes import replay_key
            if (MODE.get() or "historical")!=r.get("mode","historical"):raise DataError("Select the recommendation's original data mode")
            from .main import training_profile,decisions
            from .planner import make_plan,dispatch
            if p.date and p.date!=r["date"]:raise DataError("Select the recommendation's original replay date")
            p=p.model_copy(update={"date":r["date"]})
            campus,day,fixed,before=campus_context(p)
            linked_job(e,campus,fixed,"water pump" if e["kind"]=="water pump" else "pre-cooling")
            after=dispatch(day,make_plan(day,campus,training_profile(),{**decisions.get(replay_key(p.date),{}),r["scheduler_job"]:"approve"}),campus)
            return summarized(before,after,"Approved schedule simulated; no actual job decisions altered.")
        if r["action"]=="Essential pumping":
            if p.value is None:raise DataError("Enter an explicit simulated low tank level; current monitoring is separate from replay")
            return immediate_pump(e,p,p.value,d)
        if r["action"]=="Dim lighting":
            if p.value is None or not 0<=p.value<=r["values"]["power_kw"]:raise DataError("Enter simulated dimmed power between zero and measured kW")
            if p.campus_impact:return power_impact(d,e,p,p.value,r["action"])
            return {"simulated":True,"before":{"equipment_kw":r["values"]["power_kw"]},"after":{"equipment_kw":p.value},"note":"Hypothetical equipment power only; target illumination is not verified."}
        if r["target_kw"] is None:raise DataError("No safe target can be inferred")
        if p.campus_impact:return power_impact(d,e,p,r["target_kw"],r["action"])
        return {"simulated":True,"before":{"equipment_kw":r["values"]["power_kw"]},"after":{"equipment_kw":r["target_kw"]},"note":"Equipment-only simulation; no campus impact was calculated."}
    e=next((e for e in s["equipment"] if list(key(e))==p.equipment),None)
    if not e:raise DataError("Select configured equipment")
    expected={"extreme heat":"HVAC","HVAC overload":"HVAC","low water":"water pump","pump failure":"water pump","sensor failure":"sensor"}
    if p.scenario in expected and e["kind"]!=expected[p.scenario]:raise DataError("Select "+expected[p.scenario]+" equipment for this scenario")
    if e["protected"] or e["load_class"]=="critical":raise DataError("Protected or critical equipment cannot be modified")
    measure={"extreme heat":"temperature","low occupancy":"occupancy","HVAC overload":"power","low water":"tank_level","pump failure":"power","low daylight":"daylight","sensor failure":"power"}[p.scenario]
    if p.scenario=="sensor failure":
        available=[r for (k,m),r in ls.items() if k==key(e)]
        if not available:raise DataError("Missing original sensor reading")
        measure=max(available,key=lambda r:r["timestamp"])["measure"]
    if p.scenario not in ("pump failure","sensor failure") and p.value is None:raise DataError("Enter simulated "+measure)
    if p.value is not None and measure!="temperature" and p.value<0:raise DataError("Value cannot be negative")
    if p.scenario=="HVAC overload" and (e["power_limit"] is None or p.value<=e["power_limit"]):raise DataError("Enter a configured power limit and simulated power above it")
    if p.scenario=="low water":return immediate_pump(e,p,p.value,d)
    if p.campus_impact:return power_impact(d,e,p,0 if p.scenario=="pump failure" else p.value if p.scenario=="HVAC overload" else None)
    original=val(ls.get((key(e),measure)))
    if measure in ("occupancy","daylight","temperature") and p.scenario!="sensor failure":
        values=[r["value"] for (k,m),r in ls.items() if k[:3]==key(e)[:3] and m==measure]
        original=values[0] if values and len(set(values))==1 else None
    if original is None:raise DataError("Missing original "+measure+" reading")
    if p.scenario=="low occupancy" and (not p.value.is_integer() or p.value>original):raise DataError("Enter a lower whole occupancy count")
    if p.scenario=="low daylight" and p.value>original:raise DataError("Enter lower daylight")
    after=None if p.scenario=="sensor failure" else 0 if p.scenario=="pump failure" else p.value
    result={"simulated":True,"before":{measure:original},"after":{measure:after},"note":"Equipment-only simulation; no campus impact was calculated."}
    if p.scenario=="extreme heat":
        power=val(ls.get((key(e),"power")))
        if e["kw_per_degree"] is None or power is None:raise DataError("Missing HVAC kW per degree C or original power")
        if p.value<original:raise DataError("Enter a higher temperature")
        result["before"]["power_kw"]=power;result["after"]["power_kw"]=power+(p.value-original)*e["kw_per_degree"]
    return result
