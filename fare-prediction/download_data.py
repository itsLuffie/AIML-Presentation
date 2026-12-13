"""Download the NYC TLC data used by fare_prediction.ipynb into ./data.

Usage:
    python download_data.py

Files (official NYC Taxi & Limousine Commission sources):
  * yellow_tripdata_2025-01.parquet  (about 59 MB, 3,475,226 trips)
  * taxi_zone_lookup.csv             (taxi-zone ID to borough / zone / service zone)
"""

from pathlib import Path
from urllib.request import urlretrieve

FILES = {
    "yellow_tripdata_2025-01.parquet": "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2025-01.parquet",
    "taxi_zone_lookup.csv": "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv",
}


def main():
    data_dir = Path(__file__).resolve().parent / "data"
    data_dir.mkdir(exist_ok=True)
    for name, url in FILES.items():
        target = data_dir / name
        if target.exists():
            print(f"already present: {target}")
            continue
        print(f"downloading {url}")
        urlretrieve(url, target)
        print(f"  saved {target} ({target.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
