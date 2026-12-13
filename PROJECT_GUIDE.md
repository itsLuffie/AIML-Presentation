# Assessment 2 project guide

This is a dataset and planning guide, not a finished submission. The assignment requires students to complete and understand their own data processing, models, results, interpretation, presentation, and individual reflection.

## Recommended project

**Working title:** Predicting NYC Yellow Taxi Base Fares from Trip Characteristics

**Domain:** Urban transport and taxi operations.

**Problem:** Estimate the recorded base fare (`fare_amount`) for a Yellow Taxi trip using trip information available before or during dispatch. A fare estimate can support passenger price transparency and operational planning. The analysis is predictive, not causal, and should not be presented as an official fare quote.

**Why this dataset:** It is public, contains millions of records, and has a continuous fare target plus trip distance, timestamps, zone IDs, passenger counts, and rate codes. The January 2025 file was updated/published within the three-year requirement and is distinct from the Online Retail dataset used for Assessment 1.

## Dataset files

- `data/yellow_tripdata_2025-01.parquet` — January 2025 Yellow Taxi trip records; schema metadata reports **3,475,226 rows** and 20 fields.
- `data/taxi_zone_lookup.csv` — official lookup mapping taxi zone IDs to borough and zone names.
- `data/yellow_trip_data_dictionary.pdf` — official Yellow Taxi field definitions.
- `data/tlc_trip_record_user_guide.pdf` — official overview of TLC trip-record data.

The trip file is Parquet format. This project has added `pyarrow` as a dependency so pandas can read it. The actual row-level data has not been cleaned, transformed, sampled, or used to train models here; students must independently perform and document those assessment tasks.

### Official sources

- NYC Taxi and Limousine Commission, [TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).
- January 2025 Yellow Taxi Parquet file: [yellow_tripdata_2025-01.parquet](https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2025-01.parquet).
- Taxi zone lookup: [taxi_zone_lookup.csv](https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv).
- TLC notes records are supplied by technology providers and that it does not represent that the data are accurate. Check the current NYC/TLC terms for academic use and any licensing conditions; do not assume public availability removes citation or usage obligations.

## Suggested analysis choices

### Target and predictors

- **Target candidate:** `fare_amount`, a continuous numerical variable.
- **Potential predictor candidates to investigate:** `trip_distance`, pickup and drop-off zone IDs, pickup hour/day, trip duration derived from pickup/drop-off timestamps, passenger count, and rate code.
- The zone lookup can make zone IDs interpretable. Students should make and justify their own decision about encoding and grouping.
- **Avoid target leakage:** exclude `total_amount`, tips, taxes, tolls, surcharges, and other post-trip payment fields from the predictors. `total_amount` directly includes the fare. Consider whether each candidate feature would genuinely be available at the time the estimate is intended to be made.

These are ideas to investigate, not an approved final feature set. Inspect missingness, implausible values, outliers, and the precise data dictionary before deciding how to clean the data.

### Model candidates

For at least three meaningfully different regressors, consider:

1. Linear Regression as an interpretable baseline.
2. Random Forest Regressor for nonlinear relationships and interactions.
3. Histogram Gradient Boosting Regressor for an efficient boosted-tree comparison.

Students should explain how each model works and justify their final choices. Apply feature selection (the brief names RFE or another justified method) and tune suitable hyperparameters without using the held-out test data.

### Evaluation plan

- Use RMSE, MAE, and R-squared, explaining what each means in fare units or proportion of variation.
- Use a chronological holdout if the goal is to represent future trips: reserve the latest portion of the month for testing.
- Compare models using cross-validation on the training portion only. A time-aware five-fold splitter (such as an expanding-window split) can reduce leakage between earlier and later trips; check with the module team that this satisfies the brief's k-fold requirement.
- Fit any imputation, encoding, scaling, and feature-selection steps using training folds only.
- Compare errors by trip distance and location group to check if a single overall score hides uneven performance.

### Data and ethics considerations

- TLC states that source data is submitted by technology providers and may not be fully accurate. Validate the fields and report this limitation.
- The public trip records do not include passenger names or street addresses, but time and zone combinations may still reveal travel patterns. Avoid publishing row-level examples or attempting to identify people.
- Report the dataset's one-month temporal scope, possible selection bias, inaccurate or unusual records, and the limits of generalising to other months, vehicle types, or cities.
- A fare estimator could mislead passengers if used as a guaranteed quote. Explain uncertainty and keep any real-world use subject to applicable fare rules and human oversight.
- Verify and cite the current data terms and source documentation. Include an access date in the final references.

## Suggested 15-minute presentation structure

Use this as a timing plan; each student should create and explain their own final slide content.

| Time | Section | Evidence to prepare |
|---|---|---|
| 0:00–2:00 | Problem, domain, and prediction objective | Clear target and why a fare estimate matters |
| 2:00–4:00 | Dataset and provenance | Source, date, fields, size, suitability, and limitations |
| 4:00–6:30 | EDA and data quality | Your own missingness, distributions, outliers, and cleaning decisions |
| 6:30–9:00 | Features and model methods | Model rationale, leakage safeguards, and preprocessing |
| 9:00–12:00 | Validation and comparison | Cross-validation, feature selection, tuning, RMSE/MAE/R-squared |
| 12:00–14:00 | Application, ethics, and limitations | Practical use, privacy, fairness, uncertainty, mitigation |
| 14:00–15:00 | Conclusion | Main finding and a realistic next step |

Every group member must speak. Rehearse transitions and ensure each person can answer questions about the entire project, not only their assigned slide.

## Personal contribution slide

Each student must append a unique slide to their individual Moodle submission. Write this yourself and include:

- your specific contribution, naming concrete tasks or decisions;
- one challenge you encountered and how you addressed it;
- what you learned about the methods or teamwork;
- what you would change with more time.

The main group slide pack should be submitted individually through Moodle. The group must also present in class. Follow the submission deadline and any file-format instructions in the official brief.

## AI-use boundary

The brief allows AI-assisted brainstorming, planning, explanations, debugging suggestions, and feedback on student-written material. It does not permit AI to produce the final code/pipeline, cleaned data, fitted models, results, interpretation, presentation content, or viva answers on the student's behalf. Keep an honest record of any permitted AI support and verify all sources and outputs independently.
