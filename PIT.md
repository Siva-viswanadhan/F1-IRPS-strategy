# Pit window v1 | Historical behaviour forecasts

The question is whether a driver will enter the pits for an inferred tyre change in the next one to six laps. A window describes likely timing **conditional on a change inside that horizon**. It is not a strategy recommendation. All predictions carry low confidence.

## Reproduce

Prepare [tyre v2](TYRE_V2.md) and its prerequisites first, including the earlier 12 races used for competitor history. The following commands use [OpenF1](https://openf1.org/docs/) and the existing cached importer. Keep one writer per data directory.

```powershell
python -m irps --sessions 10014 9971 9947 9928 9920 9912 9904 9896 9869 9858 --include pit stints weather race_control position intervals session_result
python -m irps.pit_eval --train
python -m irps.pit_eval --predict 9896 4 20
python -m irps.pit_eval --predict 9896 4 20 --competitor --horizon 3
python -m unittest discover -s tests
```

Training replaces the main artifacts/pit-v1 files. model.joblib contains fitted pipelines, calibration, validation cutoffs, competitor priors and frozen tyre models. metrics.json records chronological splits, source hashes, quality counts and subgroup scores. replay.jsonl stores enriched lap rows. origins.jsonl separates predictive x from follow-up length n, event indicator and termination reason. visits.jsonl records the visit and subsequent set. Join using session, car and lap. For positive origins the pit lap equals origin lap plus n. Never train on subsequent set or timing fields.

Load only trusted local bundles. Call irps.pit.predict(bundle, rows, distance, horizon=6, competitor=False) with an ordered single-driver prefix of normalized rows enriched by tyre_data.decorate and Context(..., buffer=15). Supply scheduled distance, never retrospectively observed finishing distance. Predictions end at scheduled finish. Missing driver data, invalid origins and suspensions return unknown. The model returns a CDF and conditional P10, interquartile window, median and P90. These quantiles summarize model mass, not a guarantee of coverage.

## Timing contract and coverage

Race distances use the [2025 calendar in the FIA-hosted media guide](https://www.fia.com/sites/default/files/dossier_media_2025_gb_-_bat2.pdf#page=51), with [Formula 1's event-specific 62 laps for Singapore](https://www.formula1.com/en/racing/2025/singapore). No driver finishing distance enters the design matrix.

The ten 2025 races contain 11,207 lap records, 10,206 forecast origins and 323 pit visits. All visits had a consecutive pit-out with the next stint ID and a known next compound. 66 changes kept the same compound label. All had lane duration and 306 had stationary time. These are source-supported inferences. Physical set identity and strategic intent remain unknown. No negative service-only example occurred in this sample. Tests exercise missing exits and same-set visits.

Origins exclude lap one, invalid timing, pit entries/exits, missing tyre states, red flags and scheduled finish. Follow-up stops at unconfirmed visits or set transitions, gaps, red flags, retirement, session end or incomplete data. Results determine censoring only. Pit entry plus a confirmed set transition defines the positive label. Safety car and VSC remain in scope. Unobserved future steps do not become negative training examples.

Silverstone timestamps showed discrepancies up to about 12 seconds on laps with complete sector splits. The pit context uses a 15-second pre-finish buffer across sessions and checks against the following start where available. Incomplete sectors use the origin start. Existing pace and tyre runs retain their five-second default. Archived feeds cannot guarantee live release times.

## Controlled experiments

The preliminary run trained on Bahrain, Spain and Britain, tuned on Hungary and exposed severe overprediction in the contextual models on the Netherlands, Italy and Azerbaijan. That pilot is retained locally. The final run moves those previously inspected races into development and reserves three new races for testing.

- Fit on Bahrain, Barcelona, Silverstone and Hungary. All races follow the frozen tyre models' training and selection races.
- Fit logistic recalibration of conditional hazard logits on Zandvoort and Monza.
- Choose alert thresholds by six-lap F1 and driver model by validation Brier score in Baku. The competitor model is a separate fitted pipeline.
- Test on Singapore, São Paulo and Las Vegas. Of 3,101 origins, 2,810 had known six-lap outcomes, including 449 positive origins. There were 83 distinct visits. Overlapping forecasts are correlated. The 291 censored cases comprised 273 session ends, eight retirements and ten data ends. Censoring can depend on strategy.

The pooled historical baseline estimates Kaplan–Meier event probability. Logistic discrete-time models estimate the conditional chance at each observed step. Cumulative probability is one minus the product of survival probabilities. The age model uses compound, age, step and projected age. Context adds stint, previous observed stint length, recent pace changes, race progress, remaining distance, weather, traffic and control status. The life model adds v1 rate and loss and v2 probability only when supported on medium or hard tyres. The competitor model instead adds driver, constructor and prior median pit laps from the twelve earlier races, requiring three visits per identity. The prior is not circuit adjusted. Unseen categories are ignored. Missing optional numeric variables encode as zero. Gap availability has its own flag.

| Six-lap model | Validation Brier | Test Brier | ECE | Precision | Recall | F1 | Timing MAE, laps |
|---|---:|---:|---:|---:|---:|---:|---:|
| Historical | .1286 | .1410 | .0821 | .160 | 1.000 | .276 | 1.499 |
| Age and compound | .0879 | .1242 | .0340 | .310 | .726 | .435 | 1.468 |
| Context | .0973 | .1258 | .0074 | .394 | .207 | .272 | 1.481 |
| Context plus life | .0976 | .1256 | .0087 | .354 | .269 | .306 | 1.481 |
| Competitor | .0974 | .1259 | .0094 | .399 | .296 | .340 | 1.483 |

Timing MAE compares the conditional median with the observed step on every positive origin. The age P10–P90 window included 99.3% of labelled positives, often spanning nearly the whole horizon. The selected age model used a .175 cutoff with 326 hits, 724 false alarms and 123 misses. The competitor cutoff .25 gave 133 hits, 200 false alarms and 316 misses. The baseline alerted everywhere. ECE uses five probability bins. Recalibration changed age Brier from .1299 to .1242 and competitor from .1853 to .1259. One- and three-lap Brier scores were .0242 and .0697 for age and .0234 and .0675 for competitor. Six-lap cutoffs are not separately optimized at shorter horizons.

| Subgroup | Known | Age F1 | Competitor F1 |
|---|---:|---:|---:|
| Singapore | 1043 | .412 | .493 |
| Interlagos | 1046 | .448 | .100 |
| Las Vegas | 721 | .448 | .218 |
| Soft | 370 | .471 | .384 |
| Medium | 1475 | .494 | .413 |
| Hard | 965 | 0 | 0 |
| Green | 2593 | .447 | .340 |
| Yellow | 56 | .240 | .231 |
| SC | 68 | 0 | 0 |
| VSC | 93 | .414 | .632 |

Both models missed all 89 hard positives and all eight SC positives. There were no held-out wet or intermediate examples. With soft life inputs withheld, soft Brier was .202 for the life arm versus .176 for age. This cannot isolate a causal effect of soft tyre-life errors. Only 661 known origins had supported life inputs. Competitor Brier was .139 on the other 2,149. The life arm's marginal pooled change versus context does not establish a transferable benefit.

Of 3,101 test origins, 1,009 had recent position, 2,905 forward intervals and 877 trailing intervals. Competitor Brier across 20 drivers ranged .096–.198 and across ten teams .107–.154. Early, middle and late phase scores were .106, .151 and .104. Full counts and scores are in metrics.json. Small event counts and correlated windows limit interpretation.

## Replay and scenario analysis

Singapore car 4 after lap 20 had a six-lap probability of .265 from age and .279 from competitor. Conditional windows were laps 21–26, with middle halves 22–25. Median laps were 24 and 23. The reported visit was on lap 26. The tyre model estimated .971 s of relative pace loss at age 22 with uncertain rate sign. No supported life probability was available.

irps.pit.compare_rival accepts two aligned driver prefixes plus explicit scenario assumptions. It checks adjacent position, same lap, timestamps and recent timing. It uses the trailing car's measured interval and both drivers' three-lap medians. irps.pit.opportunity accepts explicit pace inputs when a caller has separate estimates. Both withhold results for non-green conditions, insufficient distance or missing required inputs.

The comparison spans three lap equivalents. Each car uses one old and one fresh lap plus one warm-up penalty. The crossover lap uses fresh versus old for the undercut and old versus fresh for the overcut. Add the original gap and own-minus-rival net pit and traffic costs. Negative final gap means ahead in that scenario. The caller supplies fresh pace, warm-up seconds, differential costs and a symmetric uncertainty allowance. Lane time alone cannot establish net pit loss. No measured rejoin forecast, passing model or empirically calibrated counterfactual success probability is available. These calculations were unit tested only.

## Frozen evaluation and distinct stops

Use a trusted pit-v1 bundle and keep São Paulo (9869) and Las Vegas (9858)
in SQLite as chronological anchors. Import later races with the same feeds
as above. Supply each session key and its scheduled lap count before
examining results. For example, with PowerShell variables set for two races,

```powershell
python -m irps --sessions $race1 $race2 --include pit stints weather race_control position intervals session_result
python -m irps.pit_eval --evaluate $race1 $laps1 --evaluate $race2 $laps2 > pit-holdout.json
```

The command rejects repeated keys, earlier development sessions and races
through Las Vegas. It reads the saved priors, tyre models, five pit models,
calibrators and alert cutoffs without refitting or replacing artifacts.
Progress goes to stderr. The JSON includes source hashes and counts per race.
Rolling six-lap metrics retain the original complete-case scoring rules.
Compare calibration bins, Brier scores and counts by phase, compound, race,
control condition and rainfall at the origin. Rainfall alone cannot identify
a wet transition.

Each model's `stops` section uses the first alert per car and race. A warning
covers the next six laps or the remaining scheduled distance, whichever is
shorter. Further warnings are suppressed through the last covered lap.
A recorded pit entry resets suppression for subsequent origins. A confirmed
change within the window counts once by session, car and pit lap. Median lead
uses the first warning. Fully observed windows without a change count as false
alerts. Interrupted windows are censored and excluded from precision.

Recall uses distinct changes with at least one eligible forecast origin.
Uncovered changes are reported separately. Changes are inferred from stints,
so physical tyre identity remains uncertain. These alert rules have synthetic
test coverage only. Next measure performance on independent later races,
especially hard stints, wet transitions and neutralisations.
