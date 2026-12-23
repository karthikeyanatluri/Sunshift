"""Read-only, paired historical benchmark. Does not train or change dispatch."""
import numpy as np
import pandas as pd
from .forecast import daylight


def paired_benchmark(frame, primary, fallback):
    index = primary.index
    actual = frame.solar_kw.reindex(index)
    yesterday = frame.solar_kw.shift(24).reindex(index)
    fallback = fallback.reindex(index)
    # Every method must be scored on exactly the same observed daylight hours.
    paired = pd.concat([actual.rename("actual"), yesterday.rename("yesterday"),
                        primary.p50.rename("primary"), fallback.p50.rename("fallback"),
                        primary.p10.rename("p10"), primary.p90.rename("p90"),
                        fallback.p10.rename("f10"), fallback.p90.rename("f90")], axis=1)
    valid = daylight(frame).reindex(index, fill_value=False) & np.isfinite(paired).all(axis=1)
    paired = paired.loc[valid]

    def score(name, lower=None, upper=None):
        if paired.empty:
            return {"mae": None, "rmse": None, "coverage": None}
        e = paired.actual - paired[name]
        return {"mae": float(e.abs().mean()), "rmse": float(np.sqrt((e**2).mean())),
                "coverage": float(((paired.actual >= paired[lower]) & (paired.actual <= paired[upper])).mean()*100) if lower else None}

    results = {"primary": score("primary", "p10", "p90"),
               "fallback": score("fallback", "f10", "f90"), "yesterday": score("yesterday")}
    base = results["yesterday"]["mae"]
    improvement = None if base is None or base == 0 else 100*(base-results["primary"]["mae"])/base
    return {"hours": len(paired), "methods": results, "mae_reduction_pct": improvement,
            "fallback_hours_in_primary": int(primary.loc[paired.index, "weather_missing"].sum())}
