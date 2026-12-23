"""Decompose demand without double counting job energy."""
import numpy as np
from .data import DataError

def classes(demand,settings,job_energy):
    demand=np.asarray(demand,dtype=float)
    if not np.isfinite(demand).all() or (demand<0).any(): raise DataError("Missing or invalid demand observations")
    critical=demand*settings.critical/100
    essential=demand*settings.essential/100
    flexible=demand*settings.flexible/100
    total=flexible.sum()
    if job_energy>total+1e-8:
        raise DataError(f"Job energy exceeds flexible share by {job_energy-total:.2f} kWh; correct job settings or demand")
    return critical,essential,flexible*(max(0,total-job_energy)/total if total else 0)
