# Next valid lap time | pace-v1

## Reproduce

From the repository root using the pinned requirements, run these commands in order. Each training invocation replaces the two files under its output directory. Choose a fresh --out to preserve another run.

```powershell
python -m pip install -r requirements.txt
python -m irps --sessions 9472 9480 9488 9496 9673 9507 9515 9523 9531 9539 --include stints pit
python -m irps.pace --train 9472 9480 9488 9496 9673 9507 9515 9523 --original-only --out artifacts/pace-v1
python -m irps.pace --train 9472 9480 9488 9496 9673 9507 9515 9523 9531 9539
python -m irps.pace --predict 9539 1 10
python -m irps.pace --predict 9539 1 10 --model relative_linear
python -m unittest discover -s tests -v
```

The default directory is artifacts/pace-v1-ten. The joblib bundle stores all fitted pipelines and the selected predictor. Load only locally generated trusted files. The adjacent metrics.json includes feature schemas, library versions, random seed, source hashes, chronological partitions, group sizes, signed bias, absolute error percentiles and comparisons to the baseline. Check source hashes if OpenF1 revises a response.

## Forecast contract

Pass completed normalized records for one car in one session, ordered by lap, to irps.pace.predict(bundle, completed). Load the bundle with irps.pace.load(path). The CLI enforces an inclusive lap cutoff via SQL. The last record must be eligible. The target is the next eligible recorded lap in seconds, potentially several lap numbers later. A driver with no further eligible lap contributes no label for the last origin. This is conditional on a subsequent valid lap and does not predict retirements.

Eligibility excludes lap one, pit entries and exits, missing pit flags, null, nonfinite or nonpositive times, and sector sum discrepancies over 10 ms when available. Missing sectors alone do not invalidate a recorded duration. Slower laps remain in the sample including potential neutralisations. This is an operational timing filter, not an official sporting validity check.

The baseline takes the driver's median over up to three eligible laps in this race. All regressors learn a correction in seconds. Inputs include the last completed lap number, driver, team, last observed compound, starting tyre age on that lap, stint, history length, last deviation from median, first-to-last change and range. The original models also see the median itself. Relative variants use it only to reconstruct the final time. Unknown age and stint use -1. Missing categories use unknown and unseen categories are ignored by the training vocabulary.

Target compound is only an evaluation group. No target sectors, lap number, pit outcomes, actual horizon, remaining stint length or final race statistics enter features. The forecast can span a tyre change. Earlier observations from held-out races enter the rolling history as they become available, without refitting. Archived timing can include later corrections, so this backtest cannot establish live publication timing.

## Experiments

Session date determines ordering. Each complete race belongs to one split per run. Selection uses pooled validation MAE, with no retraining on validation or test. Fixed seed 42. Metrics in seconds, weighted by forecast count. Adjacent forecasts overlap, so individual errors are not independent.

The first run trained on Bahrain, Saudi Arabia, Australia and Japan (3,490 examples), validated on China and Miami (1,924), then tested on Imola and Monaco (2,316). Median won validation MAE at 3.732 s. On test the median scored 0.595 MAE and 1.003 RMSE. Linear, forest, gradient boosting and XGBoost test MAEs were 4.507, 3.502, 4.885 and 3.541.

The follow-up tested whether removing the absolute median from regression inputs improves transfer. The first six races became training (5,414), Imola and Monaco became validation (2,316), and two new events, Montreal and Barcelona, became the independent test (2,329). Do not pool test scores across runs.

| Predictor | Validation MAE | Test MAE | Test RMSE |
|---|---:|---:|---:|
| Rolling median | 0.595 | 2.765 | 7.582 |
| Linear | 3.831 | 5.362 | 7.296 |
| Relative linear | 1.350 | 3.099 | 6.731 |
| Random forest | 4.165 | 4.877 | 9.226 |
| Relative forest | 3.015 | 4.030 | 8.259 |
| Gradient boosting | 2.913 | 4.334 | 9.395 |
| Relative boosting | 4.006 | 5.216 | 11.138 |
| XGBoost | 3.639 | 4.760 | 9.800 |
| Relative XGBoost | 3.181 | 4.479 | 9.936 |

The default median's absolute errors at percentiles 50, 90, 95 and 99 were 0.602, 3.813, 17.509 and 40.510 s. Bias was +0.173 s. Montreal MAE was 5.106 versus 0.509 in Barcelona. Compound MAEs were 0.474 soft, 3.272 medium, 2.165 hard, 4.053 intermediate and 1.140 wet (only 13 wet labels). Driver MAEs ranged from 1.262 to 3.646. Exposure to conditions and retirements differs, so these are diagnostics, not performance rankings.

The validation winner remains the default. No learned model beat it on test MAE. Relative linear regression reduced RMSE. Only two final test events and one season were evaluated. Next, align race-control and weather observations at forecast time, audit delayed corrections and evaluate on additional untouched races with separate neutralisation and tyre-transition diagnostics.
