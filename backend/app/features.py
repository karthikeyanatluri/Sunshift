import pandas as pd
from .data import TEMPERATURE, DIRECT, DIFFUSE
from .config import DISPLAY_TIMEZONE

HISTORY = ["solar_lag24", "solar_lag48", "solar_lag168", "solar_mean7", "hour", "day_of_year"]
WEATHER = [TEMPERATURE, DIRECT, DIFFUSE]


def make_features(frame):
    """Solar history is available only at least 24h before the forecast hour."""
    result = pd.DataFrame(index=frame.index)
    for lag in (24, 48, 168):
        result[f"solar_lag{lag}"] = frame.solar_kw.shift(lag)
    result["solar_mean7"] = pd.concat([frame.solar_kw.shift(24*i) for i in range(1,8)], axis=1).mean(axis=1)
    local = frame.index.tz_convert(DISPLAY_TIMEZONE)
    result["hour"] = local.hour
    result["day_of_year"] = local.dayofyear
    result[WEATHER] = frame[WEATHER]
    return result
