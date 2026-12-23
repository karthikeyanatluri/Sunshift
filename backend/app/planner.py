"""Rule-based planning; separate planned and observed inputs."""
from copy import deepcopy
import numpy as np
from .data import DataError
from .profile import season
from .scheduler import job_schedule
from .loads import classes
from .battery import Battery
from .coal import schedule,bounds
from .allocator import allocate
def validate(frame,cols):
    for key in cols:
        if not np.isfinite(frame[key]).all() or (frame[key]<0).any():
            raise DataError(f"Missing or invalid {key} for selected date")
def make_plan(frame,s,profile,decisions=None,battery=True,usual_overrides=None):
    validate(frame,["planned_demand_kw","p50","p10"])

    ss=season(frame.index[0].tz_convert("Europe/Berlin").month)
    reserve=getattr(s,"reserve_"+ss)
    demand,jobs,energy,proposals=job_schedule(frame,s,decisions,profile["seasons"][ss]["peak_hours"],reserve,battery,usual_overrides)
    coal=schedule(demand,frame.p50,frame.hour,s,profile["seasons"][ss]["peak_hours"],reserve,battery)
    return {"coal":coal,"demand":demand,"jobs":jobs,"job_energy":energy,"proposals":proposals,"reserve":reserve}
def dispatch(frame,plan,s,*,battery=True,battery_start=None,coal_ramp=None,grid_enabled=None,coal_failed=False,grid_failed=False,fail_start=0,battery_failed=False,essential_jobs=(),equipment_deltas=None,job_power_overrides=None,emergency_events=None):
    validate(frame,["solar_kw","demand_kw","p50","p10"])
    critical,essential,flexible=classes(frame.demand_kw,s,plan["job_energy"])
    jobs=deepcopy(plan["proposals"])
    job_load=plan["jobs"].copy()
    essential_jobs=set(essential_jobs)
    hours=frame.hour.to_numpy()
    equipment_deltas=equipment_deltas or {}
    job_power_overrides=job_power_overrides or {}
    if any(i<0 or i>=len(frame) or k not in ("critical","essential","flexible") or not np.isfinite(v) for (i,k),v in equipment_deltas.items()):raise DataError("Invalid equipment delta")
    if any(i<0 or i>=len(frame) or not np.isfinite(v) or v<0 for (i,name),v in job_power_overrides.items()):raise DataError("Invalid job power override")
    b=Battery(s,battery,battery_start)
    previous=float(plan["coal"][0])
    rows=[]
    for i,(_,r) in enumerate(frame.iterrows()):
        failed=coal_failed and i>=fail_start
        lo,hi=bounds(s,previous,failed,ramp=coal_ramp)
        coal=float(np.clip(plan["coal"][i],lo,hi))
        grid=s.grid_limit if (s.grid_enabled if grid_enabled is None else grid_enabled) and not (grid_failed and i>=fail_start) else 0.
        b.reset()
        if battery_failed and i>=fail_start:b.enabled=False
        delayed=[]
        emergency=[]
        for name in (emergency_events or {}).get(i,()):
            j=next((j for j in jobs if j["name"]==name),None)
            if j is None or name in essential_jobs or i>=j["start_index"]+j["duration"]:continue
            old=j["start_index"]
            if i<old:
                job_load[old:old+j["duration"]]-=j["power"]
                job_load[i:i+j["duration"]]+=j["power"]
                j["start_index"]=i
            essential_jobs.add(name)
            emergency.append(name)
        def job_power(j):return job_power_overrides.get((i,j["name"]),j["power"])
        def need():
            active_jobs=[j for j in jobs if j["start_index"]<=i<j["start_index"]+j["duration"]]
            essential_job=sum(job_power(j) for j in active_jobs if j["name"] in essential_jobs)
            # Equipment deltas replace a measured subset of the existing class, not the full campus demand.
            if not equipment_deltas and not job_power_overrides and not essential_jobs:return {"critical":critical[i],"essential":essential[i],"flexible":flexible[i]+job_load[i]}
            base={"critical":critical[i],"essential":essential[i],"flexible":flexible[i]}
            for k in base:
                base[k]+=equipment_deltas.get((i,k),0.)
                if base[k]<-1e-8:raise DataError(f"Equipment adjustment exceeds non-job {k} demand at {r.utc_timestamp}")
                base[k]=max(0.,base[k])
            base["essential"]+=essential_job
            base["flexible"]+=sum(job_power(j) for j in active_jobs if j["name"] not in essential_jobs)
            return base
        # Use only the current observed conditions. Deferral is allowed only for
        # an approved job, before its first interval, and within its deadline.
        for j in jobs:
            if j["name"] in essential_jobs or any(name==j["name"] for _,name in job_power_overrides) or j["decision"]!="approve" or j["start_index"]!=i:continue
            trial=allocate(need(),float(r.solar_kw),coal,lo,hi,grid,deepcopy(b),plan["reserve"])
            if trial["unserved_by_class"]["flexible"]<=1e-8:continue
            later=next((k for k in range(i+1,len(frame)-j["duration"]+1)
                        if hours[k]+j["duration"]<=j["deadline"] and hours[k]>hours[i]
                        and all(hours[k+n]==hours[k]+n for n in range(j["duration"]))),None)
            if later is not None:
                job_load[i:i+j["duration"]]-=j["power"]
                job_load[later:later+j["duration"]]+=j["power"]
                j["start_index"]=later
                delayed.append({"name":j["name"],"from":int(hours[i]),"to":int(hours[later])})
        demands=need()
        a=allocate(demands,float(r.solar_kw),coal,lo,hi,grid,b,plan["reserve"])
        active=[j for j in jobs if j["start_index"]<=i<j["start_index"]+j["duration"]]
        flexible_served=max(0,demands["flexible"]-a["unserved_by_class"]["flexible"])
        essential_served=max(0,demands["essential"]-a["unserved_by_class"]["essential"])
        completed=[]
        # Within flexible demand, serve jobs closest to deadline first.
        for j in sorted(active,key=lambda x:x["deadline"]):
            if j["name"] in essential_jobs:
                served=min(job_power(j),essential_served);essential_served-=served
            else:
                served=min(job_power(j),flexible_served);flexible_served-=served
            completed.append({"name":j["name"],"requested_kwh":job_power(j),"served_kwh":served,"unserved_kwh":job_power(j)-served})
        rows.append({"utc_timestamp":r.utc_timestamp,"time":r.time,"hour":int(r.hour),"solar_kw":float(r.solar_kw),"demand_kw":sum(demands.values()),"demand_by_class":demands,"p10":float(r.p10),"p50":float(r.p50),"p90":float(r.p90),"planned_demand_kw":float(plan["demand"][i]),"coal_scheduled_kw":float(plan["coal"][i]),"battery_kwh":b.soc,"battery_pct":100*b.soc/s.battery_capacity if battery else 0.,"reserve_kwh":plan["reserve"] if b.enabled else 0.,"spare_battery_kwh":max(0,b.maximum-b.soc) if b.enabled else 0.,"weather_missing":bool(r.weather_missing),"coal_ramp_limit":bool(i and not failed and (np.isclose(a["coal_kw"]-previous,s.ramp_up) or np.isclose(previous-a["coal_kw"],s.ramp_down))),"coal_failed":bool(failed),"jobs_delayed":delayed,"job_dispatch":completed,**a})
        if battery_failed:rows[-1].update(battery_available=b.enabled,usable_battery_kwh=max(0,b.soc-b.minimum) if b.enabled else 0.)
        if emergency:rows[-1]["emergency_pumping"]=emergency
        active_essential=[j["name"] for j in active if j["name"] in essential_jobs]
        if active_essential:rows[-1]["essential_pump_jobs"]=active_essential
        previous=a["coal_kw"]
    return rows
def run_plan(frame,s,profile,decisions=None,emergency_events=None):
    planned=make_plan(frame,s,profile,decisions)
    baseline=make_plan(frame,s,profile,decisions,battery=False)
    rows=dispatch(frame,planned,s,emergency_events=emergency_events)
    for job in planned["proposals"]:
        job["actual_served_kwh"]=sum(j["served_kwh"] for r in rows for j in r["job_dispatch"] if j["name"]==job["name"])
        job["actual_deadline_met"]=job["actual_served_kwh"]>=job["power"]*job["duration"]-1e-8
    return {"hours":rows,"baseline":dispatch(frame,baseline,s,battery=False,emergency_events=emergency_events),"jobs":planned["proposals"]}

