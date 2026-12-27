# Pace v2 | Historical context experiment

[Original benchmark](PACE.md) · [Error investigation](PACE_ERRORS.md) · [OpenF1 field definitions](https://openf1.org/docs/)

## Reproduce from the repository root

Use requirements.txt. The v1 ten-race database can be reused. The first two commands below prepare a fresh checkout. The experiment reads SQLite without writes and uses the existing OpenF1 cache for context. Missing cache entries require network access. No external API is used by the tests.

```powershell
python -m irps --sessions 9472 9480 9488 9496 9673 9507 9515 9523 9531 9539 --include pit stints
python -m irps --sessions 9998 10006 --include pit stints weather race_control position intervals
python -m unittest discover -s tests -v
python -m irps.pace_v2
```

The final command replaces only artifacts/pace-v2 outputs. To preserve earlier runs, call irps.pace_v2.run(out=Path("artifacts/another-run")). The five joblib files contain the estimators and the validation-selected name. Load trusted local files only. metrics.json records source hashes, coverage, validation and held-out results, subgroup diagnostics and extreme errors. audit.jsonl holds one row per origin with UTC epoch-second cutoffs, source timestamps, derived inputs and separate retrospective labels. Keep it out of direct training. Use design() to apply the input whitelist.

For replay, pass a trusted joblib bundle, a single driver's ordered completed rows, a session Context, season and circuit to irps.pace_v2.predict. Context accepts session-keyed weather, race_control, position and intervals lists plus eligible competitor lap rows. For an incomplete feed pass an empty list. The benchmark requires all four endpoints. A failed request aborts the run rather than dropping a race.

## Timing and interpretation

All v1 eligibility rules, feature definitions and samples remain unchanged. The forecast origin is a completed eligible lap. The next eligible lap may follow a stop. Context uses the origin start plus duration minus 5 s to absorb clock discrepancies. When sector reconciliation is unavailable, context stops at origin start. Missing clock data yields missing features. One Suzuka 2024 lap for car 18 had an implied finish about 98 s later than the next recorded start and lacked complete sectors. The conservative fallback handles that case without looking ahead. Target starts are checked after construction and a conflicting join aborts the experiment. Archived feeds lack publication history, so this is an event-time simulation with no guarantee of live availability.

- **Weather** uses the latest dated observation at or before cutoff, maximum age 120 s. Air and track temperatures use °C, humidity percent, pressure mbar, wind speed m/s, direction degrees and rainfall a binary indication. No unit rescaling. Changes compare with the same backward lookup five minutes earlier. No interpolation or invented intensity. Missing fields have indicators and absent numeric keys encode as zero in DictVectorizer.
- **Control** uses timestamped deployments, red flags, ending notices and clearance messages. The last deployment supersedes the previous mode. An ending notice keeps the mode active until track clear, green flag or race resumed. SC, VSC and red expire to unknown after 30, 10 and 60 minutes respectively. Sector yellows clear locally or expire after 180 s. Any yellow is a track-wide caution proxy, not proof of a driver slowdown. Green means no known active restriction after messages begin. Missing history means unknown. Origin features include current and overlapping states, changes, ending notices and message count over 60 s. Overlap checks the lap start and message times before the end. Target overlap uses priority red, SC, VSC, yellow, green, unknown for diagnostics only. Flags are inferred and cannot recover unreported events or exact restart instants.
- **Traffic** uses positive numeric intervals no older than 12 s. Lap strings, zero and absent gaps remain unknown. The trailing car's interval estimates the gap behind when position identifies a unique neighbour. Positions expire after 180 s, intentionally conservative for a change-driven feed. Position change compares origin start with cutoff. A gap at most 1 s means near and above 3 s is an open-ahead proxy. Neither measures physical air flow. Relative pace subtracts the nearest preceding eligible lap duration of the car ranked ahead, completed within 180 s. Identities and completion clocks may be stale. Missing values are not exact zero gaps.
- **Combined** adds all three groups, circuit, season and completed sector fractions. Thus E also changes the feature set beyond the union of B through D. Training uses only 2024, so season effects cannot be learned. DictVectorizer ignores unseen categories.

## Evaluation

Train on the first six 2024 GPs (5,414). Choose the lowest pooled MAE within each arm using Imola and Monaco (2,316). Compare on Montreal and Barcelona (2,329), previously examined in v1. The later-season evaluation uses Shanghai and Suzuka 2025 (976 and 977) without refitting. Each arm fits the original median, linear, forest, gradient boosting and XGBoost candidates including relative variants with the same seed and settings. All nine A test summaries matched saved v1. Units below are seconds. Delta is test MAE minus the default median.

| Arm and validation choice | Val MAE | Test MAE | Delta | RMSE | Bias | Median absolute | P95 absolute | 2025 MAE | 2025 RMSE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A original median | .595 | 2.765 | 0 | 7.582 | .173 | .602 | 17.509 | .361 | 1.091 |
| B weather, boosting | .557 | 2.642 | -.123 | 7.372 | .172 | .554 | 17.290 | 4.673 | 6.473 |
| C control, boosting | .546 | 1.875 | -.890 | 5.236 | .533 | .469 | 10.498 | .367 | 1.309 |
| D traffic, boosting | .543 | 2.453 | -.312 | 7.204 | -.136 | .459 | 16.465 | .319 | 1.064 |
| E combined, XGBoost | .548 | 1.957 | -.808 | 5.202 | .523 | .494 | 10.905 | 1.159 | 1.841 |

D won validation. C was strongest on 2024 test MAE, especially during SC overlap (18.576 to 10.847), but worsened yellow MAE (1.653 to 2.134). Weather boosting reached 9.030 MAE at Shanghai. Six training races cannot disentangle circuit, weather and event patterns. For a fixed estimator, original boosting scored 4.334 on 2024 test and .319 on 2025. D therefore gives practically no 2025 gain over that same estimator without traffic. Keep v1 independently available and unchanged. Treat D as a candidate for more replay, without switching the operational default.

All 12,012 forecasts had a weather and control timestamp. On the original test, 2,153 had forward gaps, 755 fresh positions, 596 trailing gaps and 504 nearby pace comparisons. The 2025 check had 1,833 forward gaps but only 401 fresh positions. All 1,953 later labels were inferred green or yellow. They do not independently test SC performance.

## Transfer limitations

Australia 2025 (9693) failed source validation with five reversed stint ranges for cars 30, 5 and 87. It remains outside the experiment. No guessed boundaries were substituted. The later races use different cars and lineups even within the same broad regulatory era. [Formula 1's rule summary](https://www.formula1.com/en/latest/article/7-rule-changes-you-need-to-know-for-the-2025-f1-season.pgdSMDnDyv1aJUgtcKPp6) describes the removal of the fastest-lap bonus and changes to rear-wing constraints. [Pirelli's Suzuka notes](https://press.pirelli.com/to-suzuka-for-something-new-and-something-old/) discuss C1–C3 and resurfacing. Compound labels do not establish equivalent tyre behaviour across events. The experiment has no private car parameters, exact fuel loads or physical wear.

Next, freeze D and C before a rolling evaluation with more eventful races and matched estimator controls. Report race-weighted uncertainty across events. The current sample cannot support a general claim of superiority.
