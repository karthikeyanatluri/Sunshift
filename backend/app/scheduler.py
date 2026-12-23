"""Day-ahead flexible jobs. Only planned demand and P50 inform proposals."""
import numpy as np
from .profile import season
from .loads import classes
from .data import DataError
from .coal import schedule,bounds
from .battery import Battery
from .allocator import allocate

def job_schedule(frame, settings, decisions=None, peak_hours=(), reserve=0., battery=True, usual_overrides=None):
    month=frame.index[0].tz_convert("Europe/Berlin").month
    jobs=[j for j in settings.jobs if j.season in ("all",season(month))]
    energy=sum(j.power*j.duration for j in jobs)
    c,e,f=classes(frame.planned_demand_kw,settings,energy)
    total=c+e+f
    hours=frame.hour.to_numpy()
    allowed={}
    usual_overrides=usual_overrides or {}
    for j in jobs:
        candidates=[i for i in range(len(frame)-j.duration+1) if
          hours[i]>=j.earliest and hours[i]+j.duration<=j.deadline
          and all(hours[i+k]==hours[i]+k for k in range(j.duration))]
        usual=[i for i in candidates if (i==usual_overrides[j.name] if j.name in usual_overrides else hours[i]==j.usual)]
        if len(usual)>1:raise DataError(f"Job {j.name}: ambiguous usual Berlin hour; choose an unambiguous hour")
        if not usual: raise DataError(f"Job {j.name}: usual time is unavailable in selected UTC day")
        allowed[j.name]=(candidates,usual[0])
        total[usual[0]:usual[0]+j.duration]+=j.power
    proposed=[]; assigned=np.zeros(len(frame))
    def score(x):
        planned=schedule(x,frame.p50,hours,settings,peak_hours,reserve,battery)
        b=Battery(settings,battery)
        previous=float(planned[0]);backup=0.
        unserved={k:0. for k in ('critical','essential','flexible')}
        reserve_shortfall=0.;waste=0.
        for i,forecast in enumerate(frame.p50):
            low,high=bounds(settings,previous)
            coal=float(np.clip(planned[i],low,high))
            b.reset()
            result=allocate({"critical":c[i],"essential":e[i],"flexible":max(0,x[i]-c[i]-e[i])},float(forecast),coal,low,high,settings.grid_limit if settings.grid_enabled else 0.,b,reserve)
            backup+=result["coal_kw"]+result["grid_kw"]
            for k in unserved:unserved[k]+=result["unserved_by_class"][k]
            if battery:reserve_shortfall+=max(0,b.minimum+reserve-b.soc)
            waste+=result["curtailed_kwh"]
            previous=result["coal_kw"]
        return tuple(round(v,8) for v in (*unserved.values(),reserve_shortfall,backup,waste))
    for j in jobs:
        candidates,usual=allowed[j.name]
        original=score(total)
        total[usual:usual+j.duration]-=j.power
        def cost(i):
            candidate=total.copy();candidate[i:i+j.duration]+=j.power
            return score(candidate)
        best=min(candidates,key=lambda i:(cost(i),i!=usual,i))
        best_score=cost(best)
        improvement=original[4]-best_score[4]
        approved=(decisions or {}).get(j.name)=="approve"
        chosen=best if approved else usual
        total[chosen:chosen+j.duration]+=j.power
        assigned[chosen:chosen+j.duration]+=j.power
        proposed.append({"name":j.name,"usual":j.usual,"proposed":int(hours[best]),"proposed_start_index":int(best),"proposed_utc_timestamp":str(frame.iloc[best].utc_timestamp),"selected":int(hours[chosen]),"selected_utc_timestamp":str(frame.iloc[chosen].utc_timestamp),"start_index":int(chosen),"duration":j.duration,"power":j.power,"deadline":j.deadline,"expected_backup_reduction_kwh":improvement,"reason":"Prioritize critical, essential and flexible service, then reserve, backup and curtailed solar under P50; usual time wins ties","decision":(decisions or {}).get(j.name,"pending"),"deadline_met":int(hours[chosen])+j.duration<=j.deadline})
    return total,assigned,energy,proposed


