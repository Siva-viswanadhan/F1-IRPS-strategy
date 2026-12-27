# Tyre v1 | Short-horizon competitive pace loss

## Run and inspect

From the repository root with the [pace v2 dataset](PACE_V2.md) and pinned requirements, run the following. Training uses the existing OpenF1 cache and may fetch missing feeds. It replaces only the selected output directory's tyre files. The default is artifacts/tyre-v1. Use --out with another directory to retain multiple runs.

```powershell
python -m irps.tyre_eval --train --threshold 1.0
python -m irps.tyre_eval --predict 9539 4 58 --age 16 --threshold 1.0
python -m unittest discover -s tests -v
```

The replay arguments are session, car and last completed lap. Age is the target lap's starting age. The second command estimates +0.061 s/lap for car 4 in Barcelona, stint 3, soft, age 13. Estimated loss increases from 0.640 to 0.823 s at age 16. The point forecast reaches 1 s in six laps. The error band spans improving and degrading pace. Its two endpoints imply a crossing in one lap or none within six. Confidence is low.

Use irps.tyre.load on a trusted local model.joblib and pass the bundle plus a single ordered, completed stint prefix to irps.tyre.estimate. Supply threshold in seconds and optional target_age. Use tyre_data.decorate with a session Context and normalized field rows for the same derived features as training. Keep the resulting rows in driver and lap order. The shared lap schema remains usable by pace.predict. Do not add this loss directly to race-pace forecasts, which already capture some tyre effects.

laps.parquet retains all records including excluded ones. stints.parquet summarizes observed identifiers and endpoints, without inferring a cause for the final observation. metrics.json includes source hashes, split metrics, subgroup sizes, exclusion counts and calibration. The four artifacts are local and ignored by Git.

## Audit before modelling

Rebuilt the original v1 labels and features from SQLite, checked them against the v2 audit and reproduced every stored test and future-season score across arms A–E using the saved pipelines. Both periods used seconds, identical filters, the next eligible lap, median of up to three eligible driver laps and the same pooled error functions. No scoring or split leak was identified. Archived observations can still include corrections unavailable at the original time.

| Diagnostic | Canada and Spain 2024 | China and Japan 2025 |
|---|---:|---:|
| Labels | 2,329 | 1,953 |
| Three-lap gaps | 84 | 45 |
| Median / 95th percentile time, s | 81.540 / 100.488 | 95.487 / 99.229 |
| Times over 110 s | 82 | 1 |
| SC / yellow overlaps | 141 / 109 | 0 / 38 |
| Rain at buffered cutoff | 323 | 0 |
| Rolling median MAE, s | 2.765 | 0.361 |

Montreal alone contributed 82 long laps and had 5.106 s MAE compared with 0.509 in Barcelona, 0.424 in Shanghai and 0.299 in Suzuka. Two relatively steady events at circuits already seen in 2024 training cannot establish season-wide improvement. The quoted 2025 range omitted weather boosting at 4.673 s. No pace scores were adjusted.

## Data and boundaries

The same twelve public OpenF1 sessions provided 13,265 laps and 623 driver-session-stint groups. Stint ID is a source proxy for a continuous set. Physical serial numbers are unavailable. Starting age is the source age at stint start plus completed laps in its reported interval. Ages are checked for unit increments. Missing identifiers on 18 laps stay in the lap view only. Pit entries, exits, first laps, invalid duration and sector mismatch filters follow pace v1.

In Melbourne, Monte Carlo and Montreal some reported set transitions occur on the pit-in lap. Flagged 84 offsets and kept reported ages, even where the age may differ from actual completed use. The affected pit laps cannot become model origins. Sixteen unconfirmed exits invalidate that set's subsequent prefixes. Missing laps, compound changes within a set, inconsistent ages and unknown compounds also block prediction. No post-retirement or post-stop lap is imputed.

Of 13,247 grouped laps, 3,060 lacked an early reference, 1,647 lacked enough consecutive history, 1,331 lacked a contiguous three-lap label, 1,038 were blocked by unconfirmed exits and 987 were invalid or pit laps. There were 5,184 labelled origins. Replaying all prefixes separately produced 5,427 non-null forecasts including short horizons, 5,284 at three laps. These counts include training and endpoints without subsequent labels. Montreal produced eight forecasts and zero supported green evaluation labels.

## Estimand and inputs

For each valid lap, subtract the median of rivals' last eligible green laps. Require at least five different rivals whose estimated finishes fall 5–180 s before the driver's lap start. This shared benchmark partially controls for track evolution and fuel burn. It also varies with rival strategy, traffic and field composition. Lap number and phase proxy race progression. No exact fuel loads or wear are known.

Loss is the last three adjusted laps' median minus the same driver's first three green adjusted laps on this set at starting ages up to six. The early window is an observed reference, potentially on used tyres. Require six consecutive adjusted observations. Rate is the change in that loss over the next three laps divided by three. Both labels are proxies for competitive pace, not isolated tyre physics. Negative loss is possible.

Inputs include driver, constructor, circuit, compound, stint, age, early relative pace, current loss, recent slope, pace variation, sector changes, field change, weather, position and traffic proxies. Missing optional numeric inputs are omitted and thus zero in DictVectorizer. Context uses [v2 time rules](PACE_V2.md) with the last five seconds buffered or an origin-start fallback for incomplete sectors. Green is inferred from control messages. Any non-green state in the trailing window blocks issuance. Interrupted examples are retained for diagnostics.

Compare flat loss, continuation of the recent three-versus-three median slope, training median rate per compound and standardized ridge regression with fixed penalty 500. Fit on 1,793 green training windows, select by supported validation rate MAE. Only compounds with at least 30 training labels qualify. Target age is capped at the training 95th percentile, 37 hard, 31 medium and 19 soft. No wet or intermediate forecast. Local projections stop after six laps. Only three-lap targets were calibrated. The point trend is stable below 0.03 s/lap in magnitude, otherwise improving or degrading by sign.

## Evaluation

Chronological splits are the same as pace v2. The primary retrospective subset requires green history and follow-up, age support and continued use of the set. Those future conditions determine scoring eligibility only. Predictions cannot know them. Overlapping windows are dependent. The table reports three-lap loss MAE in seconds.

| Split | Supported / labelled | Flat | Recent | Compound | Ridge |
|---|---:|---:|---:|---:|---:|
| Training | 1713 / 2064 | .390 | .615 | .383 | .345 |
| Validation | 787 / 893 | .505 | .804 | .494 | .461 |
| 2024 test | 632 / 975 | .433 | .663 | .421 | .390 |
| 2025 check | 1177 / 1252 | .283 | .465 | .282 | .320 |

Ridge rate MAE / RMSE was .130 / .180 s per lap on 2024 test and .107 / .135 in 2025. Loss errors are three times rate errors by definition. All supported 2024 test samples were in Barcelona. Shanghai and Suzuka loss MAEs were .361 and .285. The selected model did not beat the simpler baselines in 2025.

| Ridge loss MAE | Hard | Medium | Soft | Ages 0–9 | 10–19 | 20–29 | 30+ |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2024 test | .452 | .355 | .346 | .438 | .354 | .460 | .316 |
| 2025 check | .336 | .276 | .285 | .310 | .302 | .339 | .433 |

Only seven 2024 samples at ages 30+ and 26 soft samples in 2025. Groups below 30 are marked small. Among larger groups, driver MAE ranged .203–.871 in 2024 and .180–.467 in 2025. Constructor ranges were .228–.665 and .228–.425. Exposure differs. Including all ages and compounds, forced diagnostic forecasts on interrupted versus green windows yielded 1.812 versus .447 s in 2024 and .596 versus .327 s in 2025.

The selected model's validation 90th percentile absolute rate error was .318 s/lap. The symmetric band covered 93% and 97% on supported later windows. It is a pooled sensitivity band with no independent calibration set or conditional guarantee. Low confidence indicates sign ambiguity, an unseen circuit, pit offset, off-horizon projection or no observed projected crossing. Missing support returns unknown.

## Remaining competitive life

Use the first nonnegative integer step at which current loss plus step times local predicted rate reaches a configurable threshold. The example uses 1 s. Zero means already above. Null means insufficient evidence or no projected crossing before the horizon. The sensitivity endpoints are scenarios, not survival probabilities. Pits and retirements are censored observations, never tyre failure labels.

| Supported set | Already above | Censored | Both cross | Miss | False alarm | Neither | Matched timing MAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2024 test | 214 | 42 | 33 | 95 | 21 | 227 | 1.58 laps |
| 2025 check | 151 | 132 | 94 | 48 | 182 | 570 | 1.74 laps |

A hit requires both paths to cross within the supported horizon, regardless of timing. A censored case ends before a complete non-crossing can be established. Errors on matched crossings exclude misses and false alarms. This is insufficient evidence for pit decisions. Next evaluate a censoring-aware crossing model on more independent races, including disrupted and wet conditions, against the compound baseline.
