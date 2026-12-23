import numpy as np
def schedule(demand,p50,hours,s,peak_hours,reserve,battery=True):
    need=np.clip(np.asarray(demand)-np.asarray(p50),s.coal_min,s.coal_max)
    peak=[i for i,h in enumerate(hours) if h in peak_hours]
    if battery and peak:
        usable=max(0,(s.battery_capacity*(s.battery_start-s.battery_min)/100-reserve)*s.discharge_eff/100)
        for j,i in enumerate(peak):
            take=min(usable/(len(peak)-j),s.discharge_power,max(0,need[i]-s.coal_min))
            need[i]-=take;usable-=take
    for i in range(len(need)-2,-1,-1):need[i]=max(need[i],need[i+1]-s.ramp_up)
    for i in range(1,len(need)):need[i]=max(need[i],need[i-1]-s.ramp_down)
    return need
def bounds(s,previous,failed=False,ramp=None):
    if failed:return 0.,0.
    up=s.ramp_up if ramp is None else min(s.ramp_up,ramp)
    down=s.ramp_down if ramp is None else min(s.ramp_down,ramp)
    hi=min(s.coal_max,previous+up)
    lo=max(0 if previous<s.coal_min else s.coal_min,previous-down)
    return min(lo,hi),hi
