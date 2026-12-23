from functools import lru_cache
import joblib
import numpy as np
import pandas as pd
import lightgbm as lgb
from . import config
from .data import load_data, DataError, DIRECT, DIFFUSE
from .features import HISTORY, WEATHER, make_features

QUANTILES = (0.1, 0.5, 0.9)
PREDICTIONS = ["p10", "p50", "p90"]
MODEL_FILE = config.MODELS_DIR / "quantiles-national.joblib"
NOTICE = "Uses recorded weather, not a weather forecast. Real day-ahead error would be higher."


def ordered(values):
    return np.sort(np.maximum(np.asarray(values, dtype=float), 0), axis=1)


def train_models(frame, features):
    mask = (frame.index >= pd.Timestamp(config.TRAIN_START, tz="UTC")) & (frame.index < pd.Timestamp(config.TEST_START, tz="UTC")) & frame.solar_kw.notna()
    models = {}
    for mode, cols in (("weather", HISTORY + WEATHER), ("fallback", HISTORY)):
        eligible = mask & features[WEATHER].notna().all(axis=1) if mode == "weather" else mask
        if not eligible.any():
            raise DataError(f"No valid training rows for {mode} model")
        models[mode] = []
        for q in QUANTILES:
            model = lgb.LGBMRegressor(objective="quantile", alpha=q, n_estimators=400, learning_rate=0.05, num_leaves=63, random_state=42, deterministic=True, force_col_wise=True, n_jobs=4, verbosity=-1)
            model.fit(features.loc[eligible, cols], frame.loc[eligible, "solar_kw"])
            models[mode].append(model)
            print(f"Trained {mode} P{int(q*100)} on {int(eligible.sum())} rows", flush=True)
    return models


def predict_raw(models, features, force_fallback=False):
    missing = features[WEATHER].isna().any(axis=1) | force_fallback
    result = pd.DataFrame(index=features.index, columns=PREDICTIONS, dtype=float)
    for mode, mask, cols in (("weather", ~missing, HISTORY + WEATHER), ("fallback", missing, HISTORY)):
        if mask.any():
            result.loc[mask, PREDICTIONS] = ordered(np.column_stack([m.predict(features.loc[mask, cols]) for m in models[mode]]))
    result["weather_missing"] = missing
    return result


def daylight(frame):
    radiation = frame[DIRECT] + frame[DIFFUSE]
    return (radiation.gt(0) | (radiation.isna() & frame.solar_kw.gt(0))) & frame.solar_kw.notna()


def calibration(raw, frame):
    actual = frame.solar_kw.reindex(raw.index)
    score = pd.Series(np.maximum(raw.p10 - actual, actual - raw.p90), index=raw.index)
    score = score.where(daylight(frame).reindex(raw.index))
    # Only completed test observations, at least 24h old; no training residuals.
    adjustment = score.shift(24).rolling("30D", min_periods=1).quantile(0.8)
    return adjustment


def calibrated(raw, adjustment):
    p = raw.copy()
    delta = adjustment.fillna(0)
    p["p10"] = np.minimum(p.p50, np.maximum(0, p.p10 - delta))
    p["p90"] = np.maximum(p.p50, p.p90 + delta)
    return p


def metrics(frame, forecast):
    selected = daylight(frame).reindex(forecast.index) & forecast.p50.notna()
    y = frame.solar_kw.reindex(forecast.index)[selected]
    p = forecast.loc[selected]
    if y.empty:
        return {"hours": 0, "mae": None, "rmse": None, "pinball": None, "coverage": None, "baseline_mae": None}
    error = y - p.p50
    loss = {}
    for q, col in zip(QUANTILES, PREDICTIONS):
        e = y - p[col]
        loss[col] = float(np.maximum(q*e, (q-1)*e).mean())
    yesterday = frame.solar_kw.shift(24).reindex(y.index)
    baseline = (y-yesterday).abs().dropna()
    return {"hours": len(y), "mae": float(error.abs().mean()), "rmse": float(np.sqrt((error**2).mean())), "pinball": loss, "coverage": float(((y >= p.p10) & (y <= p.p90)).mean()*100), "baseline_mae": float(baseline.mean()) if len(baseline) else None}


class ForecastService:
    def __init__(self):
        self.frame, self.quality = load_data()
        if not MODEL_FILE.is_file():
            raise DataError(f"Missing trained model: {MODEL_FILE.name}. Run python -m backend.train.")
        self.models = joblib.load(MODEL_FILE)
        features = make_features(self.frame)
        self.features = features.loc[(features.index >= pd.Timestamp(config.TEST_START, tz="UTC")) & (features.index < pd.Timestamp(config.TEST_END, tz="UTC"))]
        raw = predict_raw(self.models, self.features)
        self.adjustment = calibration(raw, self.frame)
        self.forecasts = calibrated(raw, self.adjustment)
        fallback = predict_raw(self.models, self.features, True)
        self.fallback_forecasts = calibrated(fallback, calibration(fallback, self.frame))

    def day(self, date, weather_missing=False):
        try:
            start = pd.Timestamp(date, tz="UTC")
        except (ValueError, TypeError) as exc:
            raise DataError("Date must be YYYY-MM-DD in 2019") from exc
        if start.year != 2019 or start.strftime("%Y-%m-%d") != date:
            raise DataError("Date must be YYYY-MM-DD in 2019")
        index = pd.date_range(start, periods=24, freq="h")
        source = self.fallback_forecasts if weather_missing else self.forecasts
        result = source.reindex(index).join(self.frame[["solar_kw", "demand_kw", "planned_demand_kw"]])
        if result.p50.isna().any():
            raise DataError(f"Forecast unavailable for {date}")
        result["hour"] = result.index.tz_convert(config.DISPLAY_TIMEZONE).hour
        result["time"] = result.index.tz_convert(config.DISPLAY_TIMEZONE).strftime("%d %b %H:%M %Z")
        result["utc_timestamp"] = result.index.strftime("%Y-%m-%dT%H:%M:%SZ")
        return result


@lru_cache(maxsize=1)
def service():
    return ForecastService()


def records(frame):
    return frame.astype(object).where(frame.notna(), None).to_dict("records")


