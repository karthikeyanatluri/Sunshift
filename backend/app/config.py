from pathlib import Path
BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR / "data"
MODELS_DIR = BACKEND_DIR / "models"
TIME_SERIES_FILE = DATA_DIR / "time_series_60min_singleindex.csv"
WEATHER_FILE = DATA_DIR / "weather_data.csv"
DISPLAY_TIMEZONE = "Europe/Berlin"
TRAIN_START = "2015-01-01"
TEST_START = "2019-01-01"
TEST_END = "2020-01-01"
SETTINGS_FILE = DATA_DIR / "campus_settings.json"
PROFILE_FILE = DATA_DIR / "data_profile.json"
