import joblib
from .app import config
from .app.data import load_data
from .app.features import make_features
from .app.forecast import train_models, MODEL_FILE, ForecastService, metrics


def main():
    frame, _ = load_data()
    models = train_models(frame, make_features(frame))
    config.MODELS_DIR.mkdir(exist_ok=True)
    joblib.dump(models, MODEL_FILE)
    service = ForecastService()
    print(metrics(service.frame, service.forecasts))


if __name__ == "__main__":
    main()
