"""Operator alerts using campus settings, merged across consecutive hours."""
def collect_alerts(hours,s,jobs=()):
    rules=[
        ("Critical","Critical load unserved",lambda r:r["unserved_by_class"]["critical"]>1e-8,"Restore supply to critical loads immediately."),
        ("Critical","Unserved demand",lambda r:r["unserved_kwh"]>1e-8,"Review unmet demand and available backup."),
        ("Warning","Low battery",lambda r:r["battery_pct"]<s.low_battery,"Preserve stored energy."),
        ("Warning","Reserve reached",lambda r:r["battery_kwh"]<=s.battery_capacity*s.battery_min/100+r["reserve_kwh"]+1e-8,"Preserve emergency reserve."),
        ("Warning","Forecast shortfall",lambda r:r["p50"]>0 and r["solar_kw"]<r["p50"]*(1-s.forecast_shortfall/100),"Review weather and backup supply."),
        ("Warning","Coal at ramp limit",lambda r:r["coal_ramp_limit"],"Allow time for backup output to adjust."),
        ("Warning","Weather missing",lambda r:r["weather_missing"],"Use the fallback forecast cautiously."),
        ("Info","Solar curtailed",lambda r:r["curtailed_kwh"]>1e-8,"Consider shifting flexible demand.")]
    for j in jobs:
        rules.append(("Warning",f"Job near deadline: {j['name']}",lambda r,j=j:0<j["deadline"]-r["hour"]<=s.deadline_warning and r["hour"]<j["selected"]+j["duration"],"Check job completion and available supply."))
    alerts=[]
    for i,row in enumerate(hours):
        for name in row.get("emergency_pumping",()):
            alerts.append({"time":row["time"],"end_time":row["time"],"start_hour":i,"end_hour":i,"severity":"Critical","cause":f"Low water: {name}","action":"Existing pumping job moved to essential demand in the historical simulation only."})
    for severity,cause,test,action in rules:
        active=None
        for i,row in enumerate(hours):
            if test(row):
                if active is None:active={"time":row["time"],"end_time":row["time"],"start_hour":i,"end_hour":i,"severity":severity,"cause":cause,"action":action}
                else:active.update(end_time=row["time"],end_hour=i)
            elif active is not None:alerts.append(active);active=None
        if active is not None:alerts.append(active)
    return sorted(alerts,key=lambda a:(a["start_hour"],["Critical","Warning","Info"].index(a["severity"])))
