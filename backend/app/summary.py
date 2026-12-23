"""Energy and forecast summaries from the hourly results."""
from .forecast import metrics

def energy_summary(rows):
    def total(key):return float(sum(r[key] for r in rows))
    return {"solar_kwh":total('solar_kw'),"coal_kwh":total('coal_kw'),"grid_kwh":total('grid_kw'),"battery_discharge_kwh":total('discharge_kw'),"battery_charge_kwh":total('charge_kw'),"demand_kwh":total('demand_kw'),"peak_demand_kw":max(r['demand_kw'] for r in rows),"excess_kwh":total('excess_kwh'),"critical_unserved_kwh":sum(r["unserved_by_class"]["critical"] for r in rows),"curtailed_kwh":total('curtailed_kwh'),"unserved_kwh":total('unserved_kwh'),"reserve_needed_kwh":max(r['reserve_kwh'] for r in rows),"spare_battery_kwh":rows[-1]['spare_battery_kwh']}


def daily_summary(frame,day,plan):
    return {"metrics":metrics(frame,day),"energy":energy_summary(plan['hours']),"baseline":energy_summary(plan['baseline']),"hours":plan['hours']}

