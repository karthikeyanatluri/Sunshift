"""Training-only campus-independent profiles."""
import json
import pandas as pd
from .config import PROFILE_FILE, TEST_START, DISPLAY_TIMEZONE, TRAIN_START
from .data import SOLAR, ACTUAL_LOAD, DataError

def season(month):
    return "winter" if month in (11,12,1,2) else "summer" if month in (5,6,7,8) else "other"

def profile(frame):
    if frame.empty or (frame.index>=pd.Timestamp(TEST_START,tz="UTC")).any():
        raise DataError("profile.py accepts only pre-2019 data")
    local=frame.index.tz_convert(DISPLAY_TIMEZONE)
    d=frame.assign(hour=local.hour,month=local.month,weekend=local.dayofweek>=5,season=[season(m) for m in local.month])
    divisor=float(d[ACTUAL_LOAD].max()); solar_max=float(d[SOLAR].max())
    seasonal={}
    for s,g in d.groupby("season"):
        solar=g.groupby("hour")[SOLAR].median()
        demand=g.groupby("hour")[ACTUAL_LOAD].median()
        seasonal[s]={"solar_hours":[int(i) for i,v in solar.items() if v>solar_max*.05],
         "peak_hours":[int(i) for i,v in demand.items() if v>=demand.quantile(.75)],
         "low_hours":[int(i) for i,v in demand.items() if v<=demand.quantile(.25)]}
    hourly=[{"month":int(m),"weekend":bool(w),"hour":int(h),"demand_fraction":float(v/divisor)}
            for (m,w,h),v in d.groupby(["month","weekend","hour"])[ACTUAL_LOAD].median().dropna().items()]
    return {"date_range":[str(frame.index.min()),str(frame.index.max())],"source":"calculated from dataset",
            "scaling":{"solar_mw":solar_max,"demand_mw":divisor},"seasons":seasonal,"demand_profiles":hourly}

def get_profile(frame):
    training=frame.loc[(frame.index>=pd.Timestamp(TRAIN_START,tz="UTC"))&(frame.index<pd.Timestamp(TEST_START,tz="UTC"))]
    info=profile(training)
    if PROFILE_FILE.exists():
        saved=json.loads(PROFILE_FILE.read_text(encoding="utf-8"))
        if saved.get("date_range")==info["date_range"] and saved.get("scaling")==info["scaling"]:
            info["suggested_reserve_fraction"]=saved.get("suggested_reserve_fraction")
    PROFILE_FILE.write_text(json.dumps(info,indent=2),encoding="utf-8")
    return info
