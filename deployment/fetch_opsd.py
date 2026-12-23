"""Download the original public OPSD releases and retain only used columns."""
import csv
import io
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1] / "backend" / "data"
SOURCES = (
    ("https://data.open-power-system-data.org/time_series/2020-10-06/time_series_60min_singleindex.csv",
     "time_series_60min_singleindex.csv", ("utc_timestamp", "DE_solar_generation_actual",
     "DE_load_actual_entsoe_transparency", "DE_load_forecast_entsoe_transparency")),
    ("https://data.open-power-system-data.org/weather_data/2020-09-16/weather_data.csv",
     "weather_data.csv", ("utc_timestamp", "DE_temperature",
     "DE_radiation_direct_horizontal", "DE_radiation_diffuse_horizontal")),
)

def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    for url, filename, columns in SOURCES:
        target = ROOT / filename
        if target.exists():
            raise SystemExit(f"Refusing to overwrite {target}")
        tmp = target.with_suffix(".tmp")
        with urlopen(url, timeout=120) as response, io.TextIOWrapper(response, encoding="utf-8-sig", newline="") as stream, tmp.open("w", encoding="utf-8", newline="") as out:
            reader = csv.reader(stream)
            header = next(reader)
            indexes = [header.index(c) for c in columns]
            writer = csv.writer(out)
            writer.writerow(columns)
            for row in reader:
                writer.writerow([row[i] for i in indexes])
        tmp.replace(target)

if __name__ == "__main__":
    main()
