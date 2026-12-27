# Tyre v2 | Probability of competitive pace loss

Estimate whether the next crossing of a pace-loss threshold will occur in the next one to six laps, assuming continued green running on the same set. This experimental model has low confidence. It cannot measure wear, predict failure or establish an optimal stop.

## Reproduce

Prepare [tyre v1](TYRE.md) first, including its local artifacts. From the repository root run the commands below. The existing [OpenF1](https://openf1.org/docs/) cache supplies race data. Training requests missing session results and race-control records. Replaying a saved run is offline.

```powershell
python -m irps --sessions 10014 9971 9947 --include pit stints weather race_control position intervals session_result
python -m irps.tyre_life_eval --train --threshold 1
python -m irps.tyre_life_eval --predict 9971 4 9 --horizon 6
python -m unittest discover -s tests -v
```

The output directory artifacts/tyre-v2 contains model.joblib, metrics.json, landmarks.jsonl and replay.jsonl. Only load trusted local bundles. Use --out to preserve alternative experiments. Changing the threshold in seconds requires retraining. The Python entry point irps.tyre_life.predict(bundle, completed, horizon) accepts the same enriched single-stint prefix as v1. It requires age support for all six laps even for shorter queries. Only six-lap alerts have tuned cutoffs.

In Barcelona 2025, car 4 after lap 9 returned cumulative chances of 6.1%, 12.5%, 18.3%, 23.5%, 27.8% and 32.1%. The 25th percentile was five laps. The median and upper quartile were beyond the horizon. Null denotes an unreached quantile or unavailable forecast, never infinite life. The quantiles describe estimated event timing, not parameter confidence intervals.

## V1 diagnosis

Recomputed the saved v1 test and later-season summaries exactly. Of 95 misses on the original 2024 test, 43 had a nonpositive predicted slope and 52 a positive slope too shallow to trigger. In 32 misses the observed loss was back below threshold by the last observable step. On the original 2025 check, 121 of 182 false alarms extrapolated beyond the three-lap training horizon. In 107 false alarms observed loss actually fell relative to the origin. These categories overlap. In addition, v1 required three subsequent valid laps to enter evaluation. That omitted short follow-ups. The new experiment scores v1 again on common prospective origins, so its counts differ from the old table.

## Labels and eligibility

- Each completed green origin with a valid v1 reference, loss below threshold and six laps of supported age starts a forecast. A recovered tyre may re-enter. These are repeated forecasts within stints, not independent tyre samples. Wet and intermediate compounds lack v1 age support. At least 30 positive-follow-up training origins per compound are required.
- An event is the first subsequent observed three-lap smoothed field-relative loss at or above threshold. Six observed steps without a crossing are a known negative only for this horizon. A first usable observation already above threshold has uncertain onset and is excluded. Subsequent already-above states also receive no new alert.
- Earlier pit entry, set change, retirement, race end, missing observations, lap gaps or interruptions right-censor at the last clean observation. A pit flag at the next set boundary counts as pit termination. The final known set uses OpenF1 DNF status or a matching classified lap count, otherwise data end. Results are used only for termination labels. An event before termination remains observed. Zero observed steps contribute no risk exposure.
- Yellow, SC, VSC, red and unknown status stop follow-up. The six-lap v1 history also blocks recent interruptions and restarts. Invalid pit or restart records may mask exact flag boundaries. Two red-flag notices existed across the archive, with no supported red-flag target. There is no independent validation of red-flag or restart forecasts.
- The risk model uses only origin margin, age, compound, recent slope, spread, proximity and forecast step. D adds the frozen v1 rate and projected margin. Circuit and weather are monitoring groups, not fitted effects. The training set is too small for stable circuit-specific estimates. See [v1](TYRE.md) for time buffers, early reference and age rules.

## Chronology and experiments

The first six 2024 races used for v1 fitting are excluded from v2 hazard fitting. The frozen ridge pipeline was selected in the earlier 2024 work. V2 trains on Imola, Monaco, Montreal and Barcelona 2024 (1,041 origins, 1,000 with follow-up). Validation uses Shanghai and Suzuka 2025 (1,123 origins, 866 known). Testing uses newly imported Bahrain, Barcelona and Silverstone 2025 (531 origins, 364 known). Never split individual laps across partitions.

A replays the v1 deterministic line. B estimates a pooled Kaplan–Meier curve using observed risk sets. C fits regularized logistic discrete hazards using observed person-laps only, including event-free steps of censored origins. D tests the additional v1 degradation features. Convert hazards to cumulative probability by subtracting the product of conditional survival probabilities from one. Discrete steps allow tied events and changing baseline hazard. Proportional hazards were not established. Four fitting races and overlapping histories offer little support for a survival forest or a circuit-stratified Cox model.

Within each arm, maximize validation F1 on a 0.05 grid, breaking ties toward fewer false alarms and then higher thresholds. Select the probabilistic arm by validation Brier score. C won at .1483 versus .1684 for B and .1683 for D. Validation ECE for C was .1692. No tuning used the new test races.

| Test method | Cutoff | Hits | False | Miss | Precision | Recall | F1 | Brier | ECE | Matched MAE laps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A deterministic | .50 | 32 | 8 | 102 | .800 | .239 | .368 | .302 | .302 | 2.16 |
| B Kaplan–Meier | .30 | 134 | 230 | 0 | .368 | 1 | .538 | .233 | .026 | 2.28 |
| C discrete hazard | .50 | 53 | 15 | 81 | .779 | .396 | .525 | .188 | .059 | 2.75 |
| D hazard plus rate | .55 | 48 | 14 | 86 | .774 | .358 | .490 | .187 | .023 | 2.85 |

B alerts every time. A uses binary scores rather than calibrated probabilities. D narrowly improved test Brier but did not improve validation Brier. C at .40 would produce 44 false alarms and 55 misses, at .60 five false alarms and 101 misses. These are retrospective sensitivities. Timing uses the first step exceeding or meeting the chosen cutoff, only when both forecast and event are positive. Matched sets differ by arm.

The five reliability bins for C contain 99, 142, 85, 33 and 5 observations. Mean predicted versus observed rates were .137/.182, .300/.261, .483/.541, .676/.848 and .828/1.000. ECE weights absolute bin differences by count. Calibration and classification are complete-case estimates. Informative stops may bias both them and the hazard fit. No inverse-censor weighting or independent calibration set was used.

## Coverage and failure modes

The full archive contains 16,425 laps and 813 identified sets. Endings include 515 pits, 30 retirements, 263 session ends and five unresolved data ends. The three added races contributed 3,160 laps and 190 sets. The 531 test origins represent 16.8% of those laps. Of 167 censored forecasts, 127 encountered pits, 22 session end, 12 SC and six yellow. The other 364 include 134 crossings and 230 complete negatives.

| C subgroup | Known | Censored | False | Miss | F1 |
|---|---:|---:|---:|---:|---:|
| Hard | 51 | 18 | 3 | 7 | .706 |
| Medium | 253 | 113 | 12 | 48 | .571 |
| Soft | 60 | 36 | 0 | 26 | .071 |
| Bahrain | 129 | 108 | 6 | 18 | .714 |
| Barcelona | 234 | 55 | 9 | 63 | .379 |
| Silverstone | 1 | 4 | 0 | 0 | insufficient |
| Track temperature change at least 1 °C over five minutes | 91 | 15 | 2 | 27 | .408 |
| Smaller change or missing | 273 | 152 | 13 | 54 | .562 |

All 364 scored origins were dry. Test lap coverage included 607 intermediate laps, 277 SC and 93 VSC observations. No wet, VSC or restart performance can be inferred from this. The archive contains only 17 full-wet laps. Per-session exclusions, wet counts and race-control status are in metrics.json.

Next freeze the selected model and test additional independent events with enough soft and mixed-weather exposure. Estimate competing stop risk and race-level uncertainty before treating any threshold as actionable.

## Evaluate later races with the frozen model

Keep the three original test races in the history database for date checks.
Import new Grand Prix sessions after Silverstone 2025 with the feeds shown
above. For example, in PowerShell, set `$sessions` to an array of new session
keys and run the following commands with a trusted local v2 bundle.

```powershell
python -m irps --sessions @sessions --include pit stints weather race_control position intervals session_result
python -m irps.tyre_life_eval --evaluate @sessions > holdout.json
```

The evaluator uses the saved model, compounds, loss threshold and alert cutoff.
It rejects reused sessions and earlier dates. It may fetch missing feeds.
The JSON separates unsupported landmarks from supported origins and records
pit interruptions as censored outcomes. Session, weather and compound scores
use only known six-lap outcomes. Weather describes the forecast origin.

With at least three scored races, the report includes a 95% percentile
interval for pooled Brier score from 2,000 whole-race bootstrap draws
(seed 42). Small race samples give unstable intervals. Resampling preserves
overlapping laps within each race but cannot correct informative censoring.
Pit counts do not estimate competing stop risk. Independent soft and wet
validation still requires new data.

### Seven later races in 2025

The saved C model used the original 1 s loss threshold and 0.50 alert cutoff. Reproduce with the sessions imported for [pit v1](PIT.md).

```powershell
python -m irps.tyre_life_eval --evaluate 9928 9920 9912 9904 9896 9869 9858
```

Hungary, Zandvoort, Monza, Baku, Singapore, Interlagos and Las Vegas contributed 2,229 supported origins. Of these, 568 were censored, including 210 pit interruptions. The 1,661 known outcomes yielded 247 hits, 130 false alarms and 271 misses. Precision was 65.5%, recall 47.7% and F1 0.552. Matched timing MAE was 2.40 laps. Brier score was 0.174 with a whole-race bootstrap interval of 0.131–0.208. Five-bin calibration error was 0.060.

All scored observations were dry. Soft F1 was 0.410 on 57 observations, medium 0.585 on 729 and hard 0.530 on 875. The small soft sample and overlapping forecast windows limit interpretation. These races are later than the tyre development splits and also appear in the separate pit model experiments.
