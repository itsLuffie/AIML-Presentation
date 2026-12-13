# Predicting NYC yellow-taxi fares from pre-trip information

LDS7003M Artificial Intelligence and Machine Learning: group presentation repository.

Group: Pawan Kumar Tharu Chaudhary, Hari Om Pandey, Utsav Koirala, Mohammad Anas Shayed.

## The question

Can the metered fare of a New York yellow-taxi trip be predicted **before the trip starts**, from the
pickup and drop-off zones, the route distance, the pickup time, the rate code and the passenger count?

The target, `fare_amount`, is continuous (US dollars), so this is a supervised **regression** problem.
A model is only useful if it beats the published meter tariff ($3 + $3.50 per mile, $70 flat for JFK).

## Repository contents

| File | Purpose |
| --- | --- |
| `fare_prediction.ipynb` | The full analysis, run top to bottom (sections 1 to 13 below) |
| `download_data.py` | Downloads the two data files into `data/` |
| `requirements.txt` | Python packages |
| `outputs/figures/` | Figures 1 to 13 used in the slides (PNG) |
| `outputs/tables/` | Tables t00 to t16 (CSV), including the cleaning log and all CV and test results |
| `outputs/summary.json` | Machine-readable summary of the run |

The data is not committed: it is large and freely downloadable.

## How to run

Requirements: Python 3.11 or later, about 16 GB of RAM, and about 2 GB of free disk space (mostly the Python packages).

```bash
# 1. Create an environment and install the packages
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Download the data (about 60 MB) into ./data
python download_data.py

# 3. Run the notebook
jupyter lab fare_prediction.ipynb  # then Run > Run All Cells
# or, without opening a browser:
jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=5400 fare_prediction.ipynb
```

A full run takes about 15 minutes on a 4-core laptop; most of the time is spent on feature selection,
the grid searches and the Random Forest. All randomness uses a fixed seed (`RANDOM_STATE = 42`), so the
numbers are repeatable. The notebook also looks for the data in `../data` if `./data` does not exist.

## Data

* **NYC Taxi & Limousine Commission (TLC) trip records**, yellow taxi, January 2025
  (`yellow_tripdata_2025-01.parquet`, 3,475,226 trips, 19 columns).
* **Taxi Zone Lookup** (`taxi_zone_lookup.csv`): taxi-zone ID to borough and service zone.
* Source: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page, downloaded on 6 December 2026.
  The data dictionary explains every field and code. The records contain no names or exact coordinates:
  locations are given as one of 265 taxi zones.

## What the notebook does

1. **Setup**: imports, paths, plotting style.
2. **Loading and audit**: loads 10 of the 19 columns and counts missing, zero, negative and out-of-range values (t01).
3. **Cleaning**: eight documented rules, from 3,475,226 to 2,710,672 trips (t02, Figure 1).
4. **Feature engineering**: 22 pre-trip features (distance, time of day as sine and cosine, rush-hour and night flags,
   zones, boroughs, airport flags, rate code, passengers, vendor). Duration, tips, tolls, surcharges and
   total amount are excluded because they are only known after the trip (target leakage).
5. **Exploratory analysis**: fare distribution, fare against distance, hour and rate-code effects, correlations (Figures 2 to 5).
6. **Chronological split**: train on 1 to 24 January, test on 25 to 31 January (Figure 6). A 100,000-trip sample of the
   training period is used for cross-validation and tuning; the final model is refitted on 250,000 trips.
7. **Preprocessing pipeline**: imputation, scaling, one-hot encoding and cross-fitted target encoding of the zones, all
   inside a scikit-learn `Pipeline`, so nothing is fitted on validation or test data.
8. **Model comparison**: mean and tariff baselines, Ridge regression, Random Forest and histogram Gradient Boosting,
   5-fold cross-validation (t07, Figure 7).
9. **Feature selection**: recursive feature elimination with cross-validation (RFECV); the smallest set within 1% of the
   best CV error is kept (t08, t09, Figure 8).
10. **Hyperparameter tuning**: `GridSearchCV`, 5-fold, for each model (t10, t11, Figure 9).
11. **Final test**: tuned models refitted and scored once on the unseen test week, with bootstrap 95% confidence
    intervals (t12, Figure 10).
12. **Error analysis**: predicted against actual, errors by distance, zone, time and payment, permutation importance, and
    an upper-bound check that adds the true duration (t13 to t16, Figures 11 to 13).
13. **Export**: `summary.json` and the headline table `t00_headline_results.csv`.

## Results (test week, 25 to 31 January 2025)

Models trained on a 250,000-trip sample of 1 to 24 January, tuned by 5-fold cross-validation, using the 9 inputs
kept by RFECV. 639,055 test trips; 95% bootstrap confidence intervals in brackets.

| Model | RMSE (USD) | MAE (USD) | R² |
| --- | --- | --- | --- |
| **Gradient Boosting (tuned)** | **2.20** (2.18 to 2.24) | **1.45** | **0.976** |
| Random Forest (tuned) | 2.21 (2.18 to 2.24) | 1.46 | 0.976 |
| Ridge regression (tuned) | 3.14 (3.11 to 3.17) | 2.05 | 0.952 |
| Baseline: tariff formula | 4.72 (4.71 to 4.74) | 3.56 | 0.891 |
| Baseline: mean fare | 14.32 | 9.48 | -0.001 |

* Gradient Boosting cuts the tariff formula's RMSE by 53%. Refitted on all 2,071,617 training trips it reaches RMSE $2.15, MAE $1.41.
* The most important inputs are trip distance and rate code, followed by hour of day, pickup and drop-off zone and day of week (t15, Figure 13).
* Errors are largest for long trips, midday traffic and the rare Nassau/Westchester tariff (t14, Figure 12).
* Adding the actual trip duration, which is not known before the trip, would cut RMSE to $0.88 (t16): most of the remaining
  error is time spent in traffic.
* Headline numbers are in `outputs/tables/t00_headline_results.csv`.

## Licence and use

The TLC data is published as open data by the City of New York. This repository is coursework and is shared for
assessment only.
