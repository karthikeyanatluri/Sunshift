"""Priority source allocation: each unit is assigned once."""
def allocate(demand,solar,coal,coal_low,coal_high,grid_limit,battery,reserve):
    remaining={k:float(v) for k,v in demand.items()}
    allocations={k:{src:0. for src in ("solar","coal","grid","battery")} for k in remaining}
    available={"solar":float(solar),"coal":float(coal),"grid":float(grid_limit)}
    def use(k,src):
        amount=min(remaining[k],available[src])
        remaining[k]-=amount;available[src]-=amount;allocations[k][src]+=amount
    def storage(k,res):
        amount=battery.discharge(remaining[k],res)
        remaining[k]-=amount;allocations[k]["battery"]+=amount
    extra=min(max(0,remaining["critical"]-available["coal"]),coal_high-coal)
    coal+=extra;available["coal"]+=extra
    use("critical","coal");use("critical","grid");use("critical","solar");storage("critical",0)
    # Essential demand takes precedence across all sources; avoid flexible supply while essential is unserved.
    for k in ("essential","flexible"):
        use(k,"solar");storage(k,reserve);use(k,"coal")
        extra=min(remaining[k],coal_high-coal)
        coal+=extra;available["coal"]+=extra;use(k,"coal");use(k,"grid")
    available["solar"]-=battery.charge(available["solar"])
    replacement=min(available["solar"],allocations["critical"]["coal"],max(0,coal-coal_low))
    allocations["critical"]["coal"]-=replacement;allocations["critical"]["solar"]+=replacement
    available["solar"]-=replacement;coal-=replacement
    available["coal"]-=battery.charge(available["coal"])
    return {"allocation":allocations,"unserved_by_class":remaining,"coal_kw":coal,
      "grid_kw":grid_limit-available["grid"],"curtailed_kwh":available["solar"],"excess_kwh":available["coal"],
      "unserved_kwh":sum(remaining.values()),"charge_kw":battery.charge_kw,"discharge_kw":battery.discharge_kw}
