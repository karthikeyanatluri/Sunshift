"""Load the specified Open Power System Data releases without imputing targets."""
from pathlib import Path

import pandas as pd

from . import config

TIMESTAMP = "utc_timestamp"
SOLAR = "DE_solar_generation_actual"
ACTUAL_LOAD = "DE_load_actual_entsoe_transparency"
PLANNED_LOAD = "DE_load_forecast_entsoe_transparency"
TEMPERATURE = "DE_temperature"
DIRECT = "DE_radiation_direct_horizontal"
DIFFUSE = "DE_radiation_diffuse_horizontal"
TIME_SERIES_COLUMNS = [TIMESTAMP, SOLAR, ACTUAL_LOAD, PLANNED_LOAD]
WEATHER_COLUMNS = [TIMESTAMP, TEMPERATURE, DIRECT, DIFFUSE]


class DataError(ValueError):
    """Plain-language error for missing or unusable input data."""


def _read(path: Path, required: list[str]) -> tuple[pd.DataFrame, dict]:
    headers = pd.read_csv(path, nrows=0).columns
    missing = [column for column in required if column not in headers]
    if missing:
        raise DataError(f"Missing columns in {path.name}: {', '.join(missing)}")
    frame = pd.read_csv(path, usecols=required)
    timestamps = pd.to_datetime(frame.pop(TIMESTAMP), utc=True, errors="coerce")
    if timestamps.isna().any():
        raise DataError(f"Invalid UTC timestamps in {path.name}: {int(timestamps.isna().sum())}")
    if (timestamps != timestamps.dt.floor("h")).any():
        raise DataError(f"Non-hourly timestamps in {path.name}")
    frame.index = pd.DatetimeIndex(timestamps, name=TIMESTAMP)
    for col in frame.columns:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    negatives = {col: int((frame[col] < 0).sum()) for col in frame.columns}
    # Negative temperatures are valid in Celsius; physical power and radiation are not.
    for col in frame.columns:
        if col != TEMPERATURE:
            frame[col] = frame[col].mask(frame[col] < 0)
    duplicate_rows = int(frame.index.duplicated(keep="first").sum())
    # Retain the first observed row, never average or fill an actual target.
    frame = frame.loc[~frame.index.duplicated(keep="first")].sort_index()
    if frame.empty:
        raise DataError(f"No observations in {path.name}")
    missing_hours = int(len(pd.date_range(frame.index.min(), frame.index.max(), freq="h")) - len(frame))
    report = {
        "file": path.name,
        "duplicate_rows": duplicate_rows,
        "missing_hours": missing_hours,
        "negative_values": negatives,
        "missing_values": {col: int(frame[col].isna().sum()) for col in frame.columns},
    }
    return frame, report


def load_data(
    time_series_path: Path = config.TIME_SERIES_FILE,
    weather_path: Path = config.WEATHER_FILE,
) -> tuple[pd.DataFrame, dict]:
    """Return an hourly UTC frame and observations-only data quality report."""
    missing = [str(path) for path in (time_series_path, weather_path) if not path.is_file()]
    if missing:
        raise DataError("Missing required OPSD files: " + "; ".join(missing))
    power, power_report = _read(time_series_path, TIME_SERIES_COLUMNS)
    weather, weather_report = _read(weather_path, WEATHER_COLUMNS)
    frame = power.join(weather, how="outer")
    index = pd.date_range(frame.index.min(), frame.index.max(), freq="h", name=TIMESTAMP)
    joined_gaps = int(len(index) - len(frame))
    frame = frame.reindex(index)
    before_2019 = frame.loc[frame.index < pd.Timestamp(config.TEST_START, tz="UTC")]
    solar_divisor = float(before_2019[SOLAR].max())
    load_divisor = float(before_2019[ACTUAL_LOAD].max())
    if pd.isna(solar_divisor) or solar_divisor <= 0:
        raise DataError(f"No positive pre-2019 scale divisor for {SOLAR}")
    if pd.isna(load_divisor) or load_divisor <= 0:
        raise DataError(f"No positive pre-2019 scale divisor for {ACTUAL_LOAD}")
    frame["solar_kw"] = frame[SOLAR]
    frame["demand_kw"] = frame[ACTUAL_LOAD]
    frame["planned_demand_kw"] = frame[PLANNED_LOAD]
    report = {
        "sources": [power_report, weather_report],
        "joined_missing_hours": joined_gaps,
        "hourly_rows": len(frame),
        "missing_values_after_reindex": {col: int(frame[col].isna().sum()) for col in frame.columns},
        "scale_divisors": {SOLAR: solar_divisor, ACTUAL_LOAD: load_divisor},
        "timezone": "UTC",
        "display_timezone": config.DISPLAY_TIMEZONE,
    }
    return frame, report


if __name__ == "__main__":
    import json
    try:
        _, quality = load_data()
    except DataError as exc:
        raise SystemExit(str(exc)) from exc
    print(json.dumps(quality, indent=2))

