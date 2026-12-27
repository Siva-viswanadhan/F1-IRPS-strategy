# Pit Prediction v3 | Calibration and decision reliability

**Decision. Keep the frozen benchmarks. No warning policy is dependable enough for deployment.** The original v1 cutoff found 72 of 180 eligible tyre changes with 98 false alerts on the new test. V2 found 15 with 11 false alerts. The pooled historical forecast had the lowest test Brier score yet assigned the same probability to every driver. Neither the fitted probability adjustments nor new operating cutoffs transferred reliably.

## What changed

Started on clean main at a8c368de8db55bd0153215e0ff6c095089cc95e1, matching GitHub. Audited the local database and benchmark folders before downloading. The inventory is limited to the accessible stores. Original training sets, independent outputs and v2 models are unchanged. The v1 collector now delegates its existing loop to a shared function after its original chronology guard. V3 supplies an independently checked race plan to that loop. There is no new predictor.

The local [OpenF1](https://openf1.org/docs/) archive grew through a separate SQLite, Parquet and raw response store. All nine requested sessions completed with sessions, drivers, laps, stints, pit, weather, race control, results, position and intervals. coverage.json includes endpoint URLs, collection timestamps, response hashes, counts and event evidence for each race.

| Inventory | Races | Laps | Visits | Confirmed changes | Inferred visits | Uncertain visits | Dated controls | Controls and ≥1 confirmed change |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Original | 29 | 31,992 | 921 | 742 | 132 | 47 | 20 races | 18 |
| Added | 9 | 10,968 | 368 | 309 | 51 | 8 | 9 races | 8 |
| Combined | 38 | 42,960 | 1,289 | 1,051 | 183 | 55 | 29 races | 26 |

### Data quality

- The [v2 event contract](PIT_V2.md) checks car identity, consecutive entry and exit laps, stint increment, compounds and the timing-line offset. Confirmation means concordant archive evidence. Exact physical entry, service and exit timestamps cannot be reconstructed from the reported pit date, lane duration and out-lap start alone. There is no cross-session set identifier or complete physical set history. Inferred visits are excluded from confirmed counts. The original censoring rules remain in force, and suspect positives lose the disputed step.
- No new invalid lap numbers, driver roster mismatches, lap gaps or unsafe buffered origins were found. Ingestion rejects duplicate lap identities and overlapping stints. Missing lap time or tyre context still reduces eligibility. The control audit checks missing dates and offsets outside 90 minutes before scheduled start through one hour after scheduled end. Barcelona's earlier temperature bulletin is recorded separately. These checks do not establish real-time arrival latency or message completeness.
- São Paulo 2024 has 19 confirmed changes and 16 inferred red-flag changes. Qatar 2024 has 60 confirmed changes and three SC messages. Monaco 2025 has 35 inferred entry-aligned visits and five with no set evidence. These three races add reconstruction and control evidence only. They precede the frozen models' validation date. No retrospective prediction result is claimed for them.
- Mexico City car 81 lap 47 had a 63.97 s pit-date offset, above the v2 tolerance. Barcelona and Hungary each had one visit without new-set evidence. These three disputed visits are censored. No new race was removed on the basis of model scores.
- The old Melbourne and Canada 2026 label issues remain. Suzuka 2026 still has three unsafe timestamps for car 30. The nine older races without control messages are priority backfills, especially 2024 Monaco and Canada. Official stop sheets, clock-synchronized pit-loop crossings and set allocations are higher priorities than adding another model.

## Chronology and protocol

The 12 earlier prior races are Bahrain, Saudi Arabia, Australia, Japan, China, Miami, Emilia-Romagna, Monaco, Canada and Spain 2024 plus China and Japan 2025. They supply historical context only. Frozen model fitting used Bahrain, Spain, Britain and Hungary 2025. Original hazard calibration used the Netherlands and Italy. Baku originally informed v1/v2 selection. In v3 it is the **only** additional calibration race. Original test races Singapore, São Paulo and Las Vegas 2025 are preserved archival results. Singapore predates the new validation races and is excluded from the forward v3 comparison.

- New policy validation uses [Austin, 56 laps](https://www.formula1.com/en/racing/2025/united-states) then [Mexico City, 71](https://www.formula1.com/en/racing/2025/mexico). Austin to Mexico City is the forward transfer check. The two individual fits measure stability. Pooled validation fixes final policies.
- Previously examined independent races are Qatar and Abu Dhabi 2025, China and Miami 2026. They were used only for comparison. Replay reproduced the published v1 and v2 Brier scores and distinct hit counts.
- First-use test races are [Barcelona, 66](https://www.formula1.com/en/racing/2026/barcelona-catalunya), [Austria, 71](https://www.formula1.com/en/racing/2026/austria), [Britain, 52](https://www.formula1.com/en/racing/2026/great-britain) and [Hungary, 70](https://www.formula1.com/en/racing/2026/hungary) in 2026. Only availability and quality were audited before the validation lock. No test performance informed fitting, thresholds or default selection. These races are now examined and cannot serve as future blind tests.
- The split table below reports confirmed-labelling counts under v2. Positive windows overlap. The 4,179 known test labels include 1,072 positives. Of 4,618 eligible origins, 439 were censored at six laps. Three confirmed stops lacked eligible warnings. Known follow-up can be informative, particularly at the finish. Drivers share race shocks, so 4,179 windows are far from 4,179 independent trials.

## Probability and decision results

The frozen historical survival curve is a simple reference. V1 uses age and compound. V2 uses the combined F pipeline. The adjusted versions fit a single intercept on conditional hazard logits over observed Baku risk steps, with slopes fixed and censored steps omitted. The shifts were +0.0740 for v1 and −0.5057 for v2. Recombining conditional hazards preserves nondecreasing horizon probabilities. This small adjustment tests global bias without adding feature complexity.

| Six-lap sample | Known | Positives | V1 Brier | V1 adjusted | V2 Brier | V2 adjusted | Pooled |
|---|---:|---:|---:|---:|---:|---:|---:|
| Validation | 1,952 | 275 | .1391 | .1457 | .1095 | .1101 | .1312 |
| Previous review | 3,426 | 615 | .1329 | .1315 | .1353 | .1441 | .1512 |
| New test | 4,179 | 1,072 | .2004 | .1984 | .1924 | .2105 | .1909 |

The event fraction moved from 14.1% on validation to 25.7% on test. V2 mean forecast fell from 20.1% to 14.0%, and adjusted v2 from 12.8% to 8.8%. V1 adjustment slightly improved test probability loss but worsened validation. The pooled 24.2% rate happened to match test prevalence closely. It offers no ranking power. ECE is a count-weighted absolute difference over five equal probability bins. The figure in artifacts/pit-v3/calibration.png shows bin means sized by frequency and exact rolling precision–recall curves. A single point represents the pooled forecast. Bin counts are in metrics.json.

### Operating policies

A false warning costs one unit. One missed distinct stop costs eight for high recall, three for balanced and half a unit for high confidence. These are explicit sensitivity assumptions, not measured team preferences. Search cutoffs .025 to 1 in .025 steps using total validation cost, then fewer false alerts, then higher cutoff. The high-confidence policy may choose silence, which has undefined precision. A name describes the cost preference and does not guarantee achieved recall or precision.

Repeated warnings are suppressed through expiry or a new visit. Truncate at scheduled distance. Unresolved alerts are censored. Counts per race are arithmetic averages. Rolling precision, recall and F1 in the horizon tables use the validation-balanced cutoff for all horizons. Distinct tables use deduplicated warnings and also show original cutoffs. Full threshold sweeps are in metrics.json.

- V1 balanced cutoff moved from .475 in Austin to .650 in Mexico. On Mexico's 25 eligible stops, Austin's cutoff caught 16 with 45 false alerts. Mexico's own fit caught 14 with 17 false alerts, an in-sample comparison only.
- V2 moved from .300 to .250. Austin's cutoff caught seven in Mexico with five false alerts. Mexico's own fit caught 16 with 16 false alerts. Recalibrating v2 still gave seven hits and five false alerts in forward transfer. V1 adjustment did not change the forward count either.
- Pooled-validation v2 balanced recall dropped from 27/46 to 18/180. The high-recall v2 policy caught 27/180 with 44 false alerts on test. The v1 high-confidence policy emitted no warnings. Separate condition thresholds are unjustified. Only two ordinary test SC windows and two positive ordinary VSC windows were available. Test compound and phase results below do not justify new test-specific cutoffs.

## Race-control timing

The ordinary rolling target can miss an entire reaction before a new eligible lap. The table compares the same two-step target among known eligible driver-message pairs. Pre-announcement uses the last eligible completed timing lap, at most 150 seconds old. At announcement the existing response classifier refreshes control and recent exits. The current-lap sensitivity refreshes only timestamped positions and intervals available by that instant. No target-lap duration or later sector is supplied. Traffic feed latency remains unknown. No full current-lap telemetry predictor was fitted.

| SC sample | Known | Positive | First step | Pre v1 mean / Brier | Pre v2 mean / Brier | Announcement mean / Brier | Refreshed traffic mean / Brier |
|---|---:|---:|---:|---|---|---|---|
| Prior three messages | 53 | 28 | 25 | .0179 / .5068 | .0565 / .4717 | .1390 / .3918 | .1425 / .3879 |
| New two messages | 38 | 17 | 11 | .0380 / .4277 | .0181 / .4208 | .9172 / .4702 | .9150 / .4651 |

Both new SC messages came from Silverstone. The first yielded 17/19 responses against a .913 mean. After an “in this lap” message another deployment arrived without intervening track clearance. That group had 0/19 against .921. Two messages here are not two independent interventions. A generic upward adjustment for the old underprediction would exacerbate this failure. Frozen v2 training involved only four SC deployments. Late-race distance and prior response history differ sharply from the early Qatar and China cases.

The first timing-line step accounted for 25/28 old and 11/17 new responses. A timing line within 15 seconds of announcement is ambiguous and excluded. A later crossing cannot establish when the decision was made. Separately, after the next eligible completed lap with a post-announcement buffered cutoff, just one target step remains. Old SC survivors had 2/22 positives, mean .0257, Brier .0862. New survivors had 2/22, mean .0042, Brier .0863. These conditional scores cannot be compared directly to the two-step forecast.

Validation had one VSC response among 35 known cases from two messages. The new test had 23/116 across seven messages, 19 on the first step. The trained response component had one historical positive from one eligible deployment, so its VSC output remains unknown. No red response is supported. A separate event-triggered task is warranted for research. Distinguish initial deployment from continuation or redeployment and record pit commitment time, exposure and already-serviced drivers before fitting.

## Reproduction and next work

Use the existing trusted pit-v1, independent validation and pit-v2 artifacts and original SQLite store. The following commands create or reuse the separate v3 archive, set development parameters, evaluate without refitting, render static results and run the suite. Rendering uses Matplotlib 3.9.4. No benchmark training command is required.

```powershell
python -m irps --data artifacts/pit-v3/archive --sessions 9888 9877 11307 11315 11326 11342 9655 9636 9979 --include stints pit weather race_control session_result position intervals
python -m irps.pit_v3_eval
python -m irps.pit_v3_eval --evaluate
python -m irps.pit_v3_report
python -m unittest discover -s tests -v
```

All 86 tests passed. A complete repeat produced byte-identical lock, metrics and timing files. The 21 prior artifact hashes were unchanged. Generated v3 outputs remain local. coverage.json contains the race ledger, frozen.json the 21 protected file hashes, lock.json the offsets, costs, policy grid and thresholds, splits.json the historical partition counts, metrics.json the scored partitions, timing.json the separated message-level records, tables.md the appendix and calibration.png the figure. Replaying a later provider revision can produce different data. Preserve raw snapshots and compare source hashes.

**Next milestone.** Reconcile pit commitment and race-control timestamps against independent official evidence. Collect distinct neutralization episodes across earlier seasons, including failed and repeated deployments. Validate on multiple forward blocks with costs fixed in advance, then reserve fresh weekends. Keep predictions experimental.

## Detailed tables

RC counts timestamped control messages. SC and VSC count deployment announcements. Unsafe counts origins failing the buffered timestamp check. Missing tyre includes unknown age, stint or compound. Counts of confirmed, inferred and uncertain visits refer to pit records only. Insufficient means fewer than 30 known labels or fewer than five examples of either class. Dashes indicate undefined metrics.

### Race coverage

| Year | Key | Circuit | Store | Laps | Missing-tyre | Stints | Visits | Confirmed | Inferred | Uncertain | RC | SC | VSC | Unsafe |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2024 | 9472 | Sakhir | old | 1129 | 0 | 63 | 43 | 43 | 0 | 0 | 71 | 0 | 0 | 0 |
| 2024 | 9480 | Jeddah | old | 902 | 2 | 39 | 19 | 19 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2024 | 9488 | Melbourne | old | 998 | 3 | 55 | 36 | 0 | 36 | 0 | 0 | 0 | 0 | 0 |
| 2024 | 9496 | Suzuka | old | 908 | 1 | 74 | 54 | 36 | 0 | 18 | 0 | 0 | 0 | 0 |
| 2024 | 9673 | Shanghai | old | 1033 | 3 | 60 | 40 | 40 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2024 | 9507 | Miami | old | 1112 | 2 | 48 | 28 | 28 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2024 | 9515 | Imola | old | 1239 | 1 | 47 | 27 | 27 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2024 | 9523 | Monte Carlo | old | 1237 | 0 | 43 | 23 | 0 | 7 | 16 | 0 | 0 | 0 | 0 |
| 2024 | 9531 | Montreal | old | 1272 | 5 | 62 | 42 | 1 | 41 | 0 | 0 | 0 | 0 | 0 |
| 2024 | 9539 | Catalunya | old | 1310 | 0 | 62 | 42 | 42 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2024 | 9636 | Interlagos | new | 1137 | 2 | 54 | 35 | 19 | 16 | 0 | 111 | 2 | 1 | 0 |
| 2024 | 9655 | Lusail | new | 944 | 3 | 82 | 60 | 60 | 0 | 0 | 112 | 3 | 1 | 0 |
| 2025 | 9998 | Shanghai | old | 1066 | 1 | 45 | 25 | 25 | 0 | 0 | 58 | 0 | 0 | 0 |
| 2025 | 10006 | Suzuka | old | 1059 | 0 | 41 | 21 | 21 | 0 | 0 | 25 | 0 | 0 | 0 |
| 2025 | 10014 | Sakhir | old | 1129 | 1 | 62 | 42 | 42 | 0 | 0 | 93 | 1 | 0 | 0 |
| 2025 | 9979 | Monte Carlo | new | 1425 | 2 | 59 | 40 | 0 | 35 | 5 | 198 | 0 | 1 | 0 |
| 2025 | 9971 | Catalunya | old | 1204 | 2 | 73 | 54 | 53 | 0 | 1 | 102 | 1 | 0 | 0 |
| 2025 | 9947 | Silverstone | old | 827 | 3 | 55 | 35 | 35 | 0 | 0 | 158 | 2 | 2 | 0 |
| 2025 | 9928 | Hungaroring | old | 1369 | 1 | 49 | 29 | 29 | 0 | 0 | 95 | 0 | 0 | 0 |
| 2025 | 9920 | Zandvoort | old | 1365 | 2 | 60 | 40 | 40 | 0 | 0 | 110 | 3 | 1 | 0 |
| 2025 | 9912 | Monza | old | 976 | 1 | 39 | 19 | 19 | 0 | 0 | 73 | 0 | 0 | 0 |
| 2025 | 9904 | Baku | old | 968 | 0 | 41 | 21 | 21 | 0 | 0 | 73 | 1 | 0 | 0 |
| 2025 | 9896 | Singapore | old | 1229 | 0 | 43 | 23 | 23 | 0 | 0 | 121 | 0 | 0 | 0 |
| 2025 | 9888 | Austin | new | 1067 | 1 | 41 | 21 | 21 | 0 | 0 | 81 | 0 | 1 | 0 |
| 2025 | 9877 | Mexico City | new | 1266 | 4 | 47 | 27 | 26 | 0 | 1 | 78 | 0 | 1 | 0 |
| 2025 | 9869 | Interlagos | old | 1252 | 2 | 57 | 37 | 37 | 0 | 0 | 58 | 1 | 1 | 0 |
| 2025 | 9858 | Las Vegas | old | 888 | 2 | 44 | 23 | 23 | 0 | 0 | 63 | 0 | 2 | 0 |
| 2025 | 9850 | Lusail | old | 1070 | 4 | 61 | 41 | 41 | 0 | 0 | 81 | 1 | 0 | 0 |
| 2025 | 9839 | Yas Marina Circuit | old | 1156 | 0 | 47 | 27 | 27 | 0 | 0 | 109 | 0 | 0 | 0 |
| 2026 | 11234 | Melbourne | old | 1008 | 4 | 53 | 26 | 0 | 15 | 11 | 169 | 0 | 3 | 0 |
| 2026 | 11245 | Shanghai | old | 924 | 3 | 41 | 19 | 19 | 0 | 0 | 88 | 1 | 0 | 0 |
| 2026 | 11253 | Suzuka | old | 1108 | 2 | 51 | 29 | 29 | 0 | 0 | 49 | 1 | 0 | 3 |
| 2026 | 11280 | Miami | old | 1042 | 4 | 44 | 22 | 22 | 0 | 0 | 178 | 1 | 0 | 0 |
| 2026 | 11291 | Montreal | old | 1212 | 5 | 56 | 34 | 0 | 33 | 1 | 287 | 0 | 3 | 0 |
| 2026 | 11307 | Catalunya | new | 1241 | 7 | 70 | 48 | 47 | 0 | 1 | 179 | 0 | 2 | 0 |
| 2026 | 11315 | Spielberg | new | 1342 | 4 | 63 | 41 | 41 | 0 | 0 | 213 | 0 | 2 | 0 |
| 2026 | 11326 | Silverstone | new | 1114 | 3 | 73 | 51 | 51 | 0 | 0 | 250 | 2 | 2 | 0 |
| 2026 | 11342 | Hungaroring | new | 1432 | 3 | 67 | 45 | 44 | 0 | 1 | 81 | 0 | 1 | 0 |

### Race partitions

| Purpose | Sessions | Races | Laps | Origins | Known | Positives | Confirmed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Historical train | 10014, 9971, 9947, 9928 | 4 | 4529 | 4064 | 3678 | 924 | 159 |
| Historical calibration | 9920, 9912 | 2 | 2341 | 2149 | 1969 | 340 | 59 |
| Historical validation | 9904 | 1 | 968 | 892 | 795 | 108 | 21 |
| Historical test | 9896, 9869, 9858 | 3 | 3369 | 3101 | 2810 | 449 | 83 |
| Validation | 9888, 9877 | 2 | 2333 | 2165 | 1952 | 275 | 47 |
| Previous review | 9850, 9839, 11245, 11280 | 4 | 4192 | 3837 | 3426 | 615 | 109 |
| New test | 11307, 11315, 11326, 11342 | 4 | 5129 | 4618 | 4179 | 1072 | 183 |

### Validation rolling horizons

| Forecast | Laps | Known | Positive | Brier | Log-loss | ECE | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 age | 1 | 2151 | 46 | 0.0233 | 0.1126 | 0.0364 | — | 0.0000 | 0.0000 |
| V1 age | 2 | 2110 | 92 | 0.0485 | 0.1965 | 0.0683 | — | 0.0000 | 0.0000 |
| V1 age | 3 | 2070 | 138 | 0.0735 | 0.2692 | 0.0965 | 0.0000 | 0.0000 | 0.0000 |
| V1 age | 4 | 2030 | 184 | 0.0971 | 0.3338 | 0.1212 | 0.2917 | 0.0380 | 0.0673 |
| V1 age | 5 | 1991 | 230 | 0.1191 | 0.3918 | 0.1426 | 0.3404 | 0.0696 | 0.1155 |
| V1 age | 6 | 1952 | 275 | 0.1391 | 0.4426 | 0.1622 | 0.4792 | 0.1673 | 0.2480 |
| V2 combined | 1 | 2151 | 46 | 0.0203 | 0.0952 | 0.0102 | — | 0.0000 | 0.0000 |
| V2 combined | 2 | 2110 | 92 | 0.0395 | 0.1643 | 0.0208 | — | 0.0000 | 0.0000 |
| V2 combined | 3 | 2070 | 138 | 0.0579 | 0.2244 | 0.0403 | — | 0.0000 | 0.0000 |
| V2 combined | 4 | 2030 | 184 | 0.0758 | 0.2787 | 0.0911 | 1.0000 | 0.0435 | 0.0833 |
| V2 combined | 5 | 1991 | 230 | 0.0930 | 0.3283 | 0.1145 | 0.8269 | 0.1870 | 0.3050 |
| V2 combined | 6 | 1952 | 275 | 0.1095 | 0.3733 | 0.0628 | 0.6724 | 0.4255 | 0.5212 |
| Pooled | 1 | 2151 | 46 | 0.0212 | 0.1084 | 0.0179 | — | 0.0000 | 0.0000 |
| Pooled | 2 | 2110 | 92 | 0.0430 | 0.1895 | 0.0357 | — | 0.0000 | 0.0000 |
| Pooled | 3 | 2070 | 138 | 0.0651 | 0.2606 | 0.0533 | — | 0.0000 | 0.0000 |
| Pooled | 4 | 2030 | 184 | 0.0873 | 0.3250 | 0.0700 | — | 0.0000 | 0.0000 |
| Pooled | 5 | 1991 | 230 | 0.1095 | 0.3839 | 0.0857 | — | 0.0000 | 0.0000 |
| Pooled | 6 | 1952 | 275 | 0.1312 | 0.4379 | 0.1011 | — | 0.0000 | 0.0000 |
| V1 adjusted | 1 | 2151 | 46 | 0.0239 | 0.1155 | 0.0404 | — | 0.0000 | 0.0000 |
| V1 adjusted | 2 | 2110 | 92 | 0.0502 | 0.2022 | 0.0755 | — | 0.0000 | 0.0000 |
| V1 adjusted | 3 | 2070 | 138 | 0.0764 | 0.2776 | 0.1064 | 0.0000 | 0.0000 | 0.0000 |
| V1 adjusted | 4 | 2030 | 184 | 0.1013 | 0.3449 | 0.1333 | 0.2917 | 0.0380 | 0.0673 |
| V1 adjusted | 5 | 1991 | 230 | 0.1245 | 0.4054 | 0.1566 | 0.3404 | 0.0696 | 0.1155 |
| V1 adjusted | 6 | 1952 | 275 | 0.1457 | 0.4587 | 0.1778 | 0.4792 | 0.1673 | 0.2480 |
| V2 adjusted | 1 | 2151 | 46 | 0.0204 | 0.0934 | 0.0021 | — | 0.0000 | 0.0000 |
| V2 adjusted | 2 | 2110 | 92 | 0.0399 | 0.1606 | 0.0039 | — | 0.0000 | 0.0000 |
| V2 adjusted | 3 | 2070 | 138 | 0.0586 | 0.2187 | 0.0056 | — | 0.0000 | 0.0000 |
| V2 adjusted | 4 | 2030 | 184 | 0.0765 | 0.2712 | 0.0076 | 1.0000 | 0.0054 | 0.0108 |
| V2 adjusted | 5 | 1991 | 230 | 0.0938 | 0.3194 | 0.0102 | 0.9091 | 0.0870 | 0.1587 |
| V2 adjusted | 6 | 1952 | 275 | 0.1101 | 0.3632 | 0.0388 | 0.7802 | 0.2582 | 0.3880 |

### Validation distinct stops

| Forecast | Policy | Cutoff | Hits | Misses | False | Precision | Recall | F1 | False/race | Misses/race |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 age | recall | 0.4750 | 31 | 15 | 69 | 0.3100 | 0.6739 | 0.4247 | 34.5000 | 7.5000 |
| V1 age | balanced | 0.7000 | 14 | 32 | 15 | 0.4828 | 0.3043 | 0.3733 | 7.5000 | 16.0000 |
| V1 age | confidence | 1.0000 | 0 | 46 | 0 | — | 0.0000 | 0.0000 | 0.0000 | 23.0000 |
| V1 age | original | 0.1750 | 35 | 11 | 206 | 0.1452 | 0.7609 | 0.2439 | 103.0000 | 5.5000 |
| V2 combined | recall | 0.2500 | 34 | 12 | 63 | 0.3505 | 0.7391 | 0.4755 | 31.5000 | 6.0000 |
| V2 combined | balanced | 0.2750 | 27 | 19 | 25 | 0.5192 | 0.5870 | 0.5510 | 12.5000 | 9.5000 |
| V2 combined | confidence | 0.3250 | 17 | 29 | 4 | 0.8095 | 0.3696 | 0.5075 | 2.0000 | 14.5000 |
| V2 combined | original | 0.3250 | 17 | 29 | 4 | 0.8095 | 0.3696 | 0.5075 | 2.0000 | 14.5000 |
| Pooled | recall | 0.2250 | 38 | 8 | 278 | 0.1203 | 0.8261 | 0.2099 | 139.0000 | 4.0000 |
| Pooled | balanced | 1.0000 | 0 | 46 | 0 | — | 0.0000 | 0.0000 | 0.0000 | 23.0000 |
| Pooled | confidence | 1.0000 | 0 | 46 | 0 | — | 0.0000 | 0.0000 | 0.0000 | 23.0000 |
| V1 adjusted | recall | 0.5000 | 31 | 15 | 69 | 0.3100 | 0.6739 | 0.4247 | 34.5000 | 7.5000 |
| V1 adjusted | balanced | 0.7250 | 14 | 32 | 15 | 0.4828 | 0.3043 | 0.3733 | 7.5000 | 16.0000 |
| V1 adjusted | confidence | 1.0000 | 0 | 46 | 0 | — | 0.0000 | 0.0000 | 0.0000 | 23.0000 |
| V2 adjusted | recall | 0.1750 | 27 | 19 | 30 | 0.4737 | 0.5870 | 0.5243 | 15.0000 | 9.5000 |
| V2 adjusted | balanced | 0.2000 | 21 | 25 | 11 | 0.6562 | 0.4565 | 0.5385 | 5.5000 | 12.5000 |
| V2 adjusted | confidence | 0.2500 | 8 | 38 | 0 | 1.0000 | 0.1739 | 0.2963 | 0.0000 | 19.0000 |

### Previous review rolling horizons

| Forecast | Laps | Known | Positive | Brier | Log-loss | ECE | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 age | 1 | 3806 | 106 | 0.0266 | 0.1208 | 0.0108 | — | 0.0000 | 0.0000 |
| V1 age | 2 | 3728 | 212 | 0.0519 | 0.2056 | 0.0237 | — | 0.0000 | 0.0000 |
| V1 age | 3 | 3650 | 318 | 0.0757 | 0.2772 | 0.0341 | — | 0.0000 | 0.0000 |
| V1 age | 4 | 3574 | 424 | 0.0981 | 0.3404 | 0.0482 | — | 0.0000 | 0.0000 |
| V1 age | 5 | 3498 | 528 | 0.1185 | 0.3954 | 0.0594 | 1.0000 | 0.0057 | 0.0113 |
| V1 age | 6 | 3426 | 615 | 0.1329 | 0.4295 | 0.0679 | 1.0000 | 0.0098 | 0.0193 |
| V2 combined | 1 | 3806 | 106 | 0.0265 | 0.1174 | 0.0027 | — | 0.0000 | 0.0000 |
| V2 combined | 2 | 3728 | 212 | 0.0517 | 0.2000 | 0.0052 | — | 0.0000 | 0.0000 |
| V2 combined | 3 | 3650 | 318 | 0.0755 | 0.2703 | 0.0079 | — | 0.0000 | 0.0000 |
| V2 combined | 4 | 3574 | 424 | 0.0981 | 0.3329 | 0.0110 | 0.7500 | 0.0071 | 0.0140 |
| V2 combined | 5 | 3498 | 528 | 0.1191 | 0.3881 | 0.0145 | 0.5849 | 0.0587 | 0.1067 |
| V2 combined | 6 | 3426 | 615 | 0.1353 | 0.4290 | 0.0423 | 0.5745 | 0.1317 | 0.2143 |
| Pooled | 1 | 3806 | 106 | 0.0272 | 0.1291 | 0.0114 | — | 0.0000 | 0.0000 |
| Pooled | 2 | 3728 | 212 | 0.0541 | 0.2221 | 0.0225 | — | 0.0000 | 0.0000 |
| Pooled | 3 | 3650 | 318 | 0.0806 | 0.3014 | 0.0328 | — | 0.0000 | 0.0000 |
| Pooled | 4 | 3574 | 424 | 0.1063 | 0.3713 | 0.0420 | — | 0.0000 | 0.0000 |
| Pooled | 5 | 3498 | 528 | 0.1307 | 0.4328 | 0.0502 | — | 0.0000 | 0.0000 |
| Pooled | 6 | 3426 | 615 | 0.1512 | 0.4820 | 0.0624 | — | 0.0000 | 0.0000 |
| V1 adjusted | 1 | 3806 | 106 | 0.0266 | 0.1200 | 0.0095 | — | 0.0000 | 0.0000 |
| V1 adjusted | 2 | 3728 | 212 | 0.0517 | 0.2040 | 0.0215 | — | 0.0000 | 0.0000 |
| V1 adjusted | 3 | 3650 | 318 | 0.0753 | 0.2748 | 0.0306 | — | 0.0000 | 0.0000 |
| V1 adjusted | 4 | 3574 | 424 | 0.0974 | 0.3370 | 0.0440 | — | 0.0000 | 0.0000 |
| V1 adjusted | 5 | 3498 | 528 | 0.1175 | 0.3909 | 0.0536 | 1.0000 | 0.0057 | 0.0113 |
| V1 adjusted | 6 | 3426 | 615 | 0.1315 | 0.4244 | 0.0608 | 1.0000 | 0.0098 | 0.0193 |
| V2 adjusted | 1 | 3806 | 106 | 0.0269 | 0.1215 | 0.0125 | — | 0.0000 | 0.0000 |
| V2 adjusted | 2 | 3728 | 212 | 0.0529 | 0.2082 | 0.0251 | — | 0.0000 | 0.0000 |
| V2 adjusted | 3 | 3650 | 318 | 0.0781 | 0.2830 | 0.0381 | — | 0.0000 | 0.0000 |
| V2 adjusted | 4 | 3574 | 424 | 0.1026 | 0.3505 | 0.0516 | 1.0000 | 0.0024 | 0.0047 |
| V2 adjusted | 5 | 3498 | 528 | 0.1258 | 0.4109 | 0.0654 | 0.6410 | 0.0473 | 0.0882 |
| V2 adjusted | 6 | 3426 | 615 | 0.1441 | 0.4550 | 0.0750 | 0.6207 | 0.0585 | 0.1070 |

### Previous review distinct stops

| Forecast | Policy | Cutoff | Hits | Misses | False | Precision | Recall | F1 | False/race | Misses/race |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 age | recall | 0.4750 | 6 | 100 | 4 | 0.6000 | 0.0566 | 0.1034 | 1.0000 | 25.0000 |
| V1 age | balanced | 0.7000 | 1 | 105 | 0 | 1.0000 | 0.0094 | 0.0187 | 0.0000 | 26.2500 |
| V1 age | confidence | 1.0000 | 0 | 106 | 0 | — | 0.0000 | 0.0000 | 0.0000 | 26.5000 |
| V1 age | original | 0.1750 | 55 | 51 | 101 | 0.3526 | 0.5189 | 0.4198 | 25.2500 | 12.7500 |
| V2 combined | recall | 0.2500 | 23 | 83 | 42 | 0.3538 | 0.2170 | 0.2690 | 10.5000 | 20.7500 |
| V2 combined | balanced | 0.2750 | 21 | 85 | 24 | 0.4667 | 0.1981 | 0.2781 | 6.0000 | 21.2500 |
| V2 combined | confidence | 0.3250 | 8 | 98 | 5 | 0.6154 | 0.0755 | 0.1345 | 1.2500 | 24.5000 |
| V2 combined | original | 0.3250 | 8 | 98 | 5 | 0.6154 | 0.0755 | 0.1345 | 1.2500 | 24.5000 |
| Pooled | recall | 0.2250 | 94 | 12 | 480 | 0.1638 | 0.8868 | 0.2765 | 120.0000 | 3.0000 |
| Pooled | balanced | 1.0000 | 0 | 106 | 0 | — | 0.0000 | 0.0000 | 0.0000 | 26.5000 |
| Pooled | confidence | 1.0000 | 0 | 106 | 0 | — | 0.0000 | 0.0000 | 0.0000 | 26.5000 |
| V1 adjusted | recall | 0.5000 | 6 | 100 | 4 | 0.6000 | 0.0566 | 0.1034 | 1.0000 | 25.0000 |
| V1 adjusted | balanced | 0.7250 | 1 | 105 | 0 | 1.0000 | 0.0094 | 0.0187 | 0.0000 | 26.2500 |
| V1 adjusted | confidence | 1.0000 | 0 | 106 | 0 | — | 0.0000 | 0.0000 | 0.0000 | 26.5000 |
| V2 adjusted | recall | 0.1750 | 23 | 83 | 29 | 0.4423 | 0.2170 | 0.2911 | 7.2500 | 20.7500 |
| V2 adjusted | balanced | 0.2000 | 8 | 98 | 6 | 0.5714 | 0.0755 | 0.1333 | 1.5000 | 24.5000 |
| V2 adjusted | confidence | 0.2500 | 4 | 102 | 2 | 0.6667 | 0.0377 | 0.0714 | 0.5000 | 25.5000 |

### New test rolling horizons

| Forecast | Laps | Known | Positive | Brier | Log-loss | ECE | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 age | 1 | 4565 | 180 | 0.0381 | 0.1730 | 0.0235 | — | 0.0000 | 0.0000 |
| V1 age | 2 | 4478 | 360 | 0.0749 | 0.2949 | 0.0539 | — | 0.0000 | 0.0000 |
| V1 age | 3 | 4392 | 540 | 0.1100 | 0.3978 | 0.0784 | — | 0.0000 | 0.0000 |
| V1 age | 4 | 4312 | 718 | 0.1426 | 0.4864 | 0.1054 | 1.0000 | 0.0111 | 0.0220 |
| V1 age | 5 | 4244 | 895 | 0.1727 | 0.5637 | 0.1367 | 0.5714 | 0.0134 | 0.0262 |
| V1 age | 6 | 4179 | 1072 | 0.2004 | 0.6325 | 0.1614 | 0.4615 | 0.0168 | 0.0324 |
| V2 combined | 1 | 4565 | 180 | 0.0376 | 0.1621 | 0.0179 | — | 0.0000 | 0.0000 |
| V2 combined | 2 | 4478 | 360 | 0.0733 | 0.2738 | 0.0364 | 0.0000 | 0.0000 | 0.0000 |
| V2 combined | 3 | 4392 | 540 | 0.1068 | 0.3666 | 0.0555 | 0.0000 | 0.0000 | 0.0000 |
| V2 combined | 4 | 4312 | 718 | 0.1379 | 0.4462 | 0.0753 | 0.5556 | 0.0070 | 0.0138 |
| V2 combined | 5 | 4244 | 895 | 0.1663 | 0.5146 | 0.0956 | 0.6552 | 0.0425 | 0.0797 |
| V2 combined | 6 | 4179 | 1072 | 0.1924 | 0.5747 | 0.1168 | 0.6555 | 0.0728 | 0.1310 |
| Pooled | 1 | 4565 | 180 | 0.0379 | 0.1661 | 0.0002 | — | 0.0000 | 0.0000 |
| Pooled | 2 | 4478 | 360 | 0.0739 | 0.2797 | 0.0011 | — | 0.0000 | 0.0000 |
| Pooled | 3 | 4392 | 540 | 0.1078 | 0.3728 | 0.0030 | — | 0.0000 | 0.0000 |
| Pooled | 4 | 4312 | 718 | 0.1388 | 0.4504 | 0.0059 | — | 0.0000 | 0.0000 |
| Pooled | 5 | 4244 | 895 | 0.1665 | 0.5154 | 0.0097 | — | 0.0000 | 0.0000 |
| Pooled | 6 | 4179 | 1072 | 0.1909 | 0.5700 | 0.0146 | — | 0.0000 | 0.0000 |
| V1 adjusted | 1 | 4565 | 180 | 0.0381 | 0.1715 | 0.0225 | — | 0.0000 | 0.0000 |
| V1 adjusted | 2 | 4478 | 360 | 0.0748 | 0.2916 | 0.0523 | — | 0.0000 | 0.0000 |
| V1 adjusted | 3 | 4392 | 540 | 0.1096 | 0.3928 | 0.0756 | — | 0.0000 | 0.0000 |
| V1 adjusted | 4 | 4312 | 718 | 0.1418 | 0.4795 | 0.1032 | 1.0000 | 0.0111 | 0.0220 |
| V1 adjusted | 5 | 4244 | 895 | 0.1713 | 0.5549 | 0.1325 | 0.5714 | 0.0134 | 0.0262 |
| V1 adjusted | 6 | 4179 | 1072 | 0.1984 | 0.6217 | 0.1541 | 0.4615 | 0.0168 | 0.0324 |
| V2 adjusted | 1 | 4565 | 180 | 0.0382 | 0.1734 | 0.0263 | — | 0.0000 | 0.0000 |
| V2 adjusted | 2 | 4478 | 360 | 0.0754 | 0.2971 | 0.0534 | 0.0000 | 0.0000 | 0.0000 |
| V2 adjusted | 3 | 4392 | 540 | 0.1116 | 0.4025 | 0.0814 | 0.0000 | 0.0000 | 0.0000 |
| V2 adjusted | 4 | 4312 | 718 | 0.1463 | 0.4953 | 0.1099 | 0.5000 | 0.0028 | 0.0055 |
| V2 adjusted | 5 | 4244 | 895 | 0.1792 | 0.5776 | 0.1389 | 0.7059 | 0.0134 | 0.0263 |
| V2 adjusted | 6 | 4179 | 1072 | 0.2105 | 0.6523 | 0.1687 | 0.7356 | 0.0597 | 0.1104 |

### New test distinct stops

| Forecast | Policy | Cutoff | Hits | Misses | False | Precision | Recall | F1 | False/race | Misses/race |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 age | recall | 0.4750 | 10 | 170 | 17 | 0.3704 | 0.0556 | 0.0966 | 4.2500 | 42.5000 |
| V1 age | balanced | 0.7000 | 4 | 176 | 6 | 0.4000 | 0.0222 | 0.0421 | 1.5000 | 44.0000 |
| V1 age | confidence | 1.0000 | 0 | 180 | 0 | — | 0.0000 | 0.0000 | 0.0000 | 45.0000 |
| V1 age | original | 0.1750 | 72 | 108 | 98 | 0.4235 | 0.4000 | 0.4114 | 24.5000 | 27.0000 |
| V2 combined | recall | 0.2500 | 27 | 153 | 44 | 0.3803 | 0.1500 | 0.2151 | 11.0000 | 38.2500 |
| V2 combined | balanced | 0.2750 | 18 | 162 | 19 | 0.4865 | 0.1000 | 0.1659 | 4.7500 | 40.5000 |
| V2 combined | confidence | 0.3250 | 15 | 165 | 11 | 0.5769 | 0.0833 | 0.1456 | 2.7500 | 41.2500 |
| V2 combined | original | 0.3250 | 15 | 165 | 11 | 0.5769 | 0.0833 | 0.1456 | 2.7500 | 41.2500 |
| Pooled | recall | 0.2250 | 159 | 21 | 545 | 0.2259 | 0.8833 | 0.3597 | 136.2500 | 5.2500 |
| Pooled | balanced | 1.0000 | 0 | 180 | 0 | — | 0.0000 | 0.0000 | 0.0000 | 45.0000 |
| Pooled | confidence | 1.0000 | 0 | 180 | 0 | — | 0.0000 | 0.0000 | 0.0000 | 45.0000 |
| V1 adjusted | recall | 0.5000 | 10 | 170 | 16 | 0.3846 | 0.0556 | 0.0971 | 4.0000 | 42.5000 |
| V1 adjusted | balanced | 0.7250 | 4 | 176 | 6 | 0.4000 | 0.0222 | 0.0421 | 1.5000 | 44.0000 |
| V1 adjusted | confidence | 1.0000 | 0 | 180 | 0 | — | 0.0000 | 0.0000 | 0.0000 | 45.0000 |
| V2 adjusted | recall | 0.1750 | 19 | 161 | 23 | 0.4524 | 0.1056 | 0.1712 | 5.7500 | 40.2500 |
| V2 adjusted | balanced | 0.2000 | 17 | 163 | 13 | 0.5667 | 0.0944 | 0.1619 | 3.2500 | 40.7500 |
| V2 adjusted | confidence | 0.2500 | 4 | 176 | 4 | 0.5000 | 0.0222 | 0.0426 | 1.0000 | 44.0000 |

### Balanced threshold transfer to Mexico City

| Forecast | Selected-on | Cutoff | Hits | Misses | False |
| --- | --- | --- | --- | --- | --- |
| V1 age | Austin | 0.4750 | 16 | 9 | 45 |
| V1 age | Mexico | 0.6500 | 14 | 11 | 17 |
| V1 age | both | 0.7000 | 12 | 13 | 13 |
| V2 combined | Austin | 0.3000 | 7 | 18 | 5 |
| V2 combined | Mexico | 0.2500 | 16 | 9 | 16 |
| V2 combined | both | 0.2750 | 12 | 13 | 7 |
| Pooled | Austin | 1.0000 | 0 | 25 | 0 |
| Pooled | Mexico | 1.0000 | 0 | 25 | 0 |
| Pooled | both | 1.0000 | 0 | 25 | 0 |
| V1 adjusted | Austin | 0.5000 | 16 | 9 | 45 |
| V1 adjusted | Mexico | 0.6750 | 14 | 11 | 17 |
| V1 adjusted | both | 0.7250 | 12 | 13 | 13 |
| V2 adjusted | Austin | 0.2000 | 7 | 18 | 5 |
| V2 adjusted | Mexico | 0.1750 | 13 | 12 | 9 |
| V2 adjusted | both | 0.2000 | 7 | 18 | 5 |

### Previous review calibration by group

| Group | Known | Positive | V1-ECE | V2-ECE | Adjusted-V1-ECE | Adjusted-V2-ECE | Support |
| --- | --- | --- | --- | --- | --- | --- | --- |
| compound / MEDIUM | 1499 | 451 | 0.1526 | 0.1348 | 0.1437 | 0.1960 | descriptive |
| compound / HARD | 1831 | 124 | 0.0207 | 0.0958 | 0.0221 | 0.0474 | descriptive |
| compound / SOFT | 96 | 40 | 0.1747 | 0.2224 | 0.1540 | 0.2934 | descriptive |
| compound / WET | 0 | 0 | — | — | — | — | insufficient |
| compound / INTERMEDIATE | 0 | 0 | — | — | — | — | insufficient |
| phase / early | 958 | 250 | 0.1865 | 0.0944 | 0.1812 | 0.1560 | descriptive |
| phase / middle | 1729 | 347 | 0.0818 | 0.0797 | 0.0747 | 0.0856 | descriptive |
| phase / late | 739 | 18 | 0.1184 | 0.1027 | 0.1277 | 0.0550 | descriptive |
| condition / green | 3263 | 611 | 0.0736 | 0.0404 | 0.0664 | 0.0817 | descriptive |
| condition / sc | 148 | 2 | 0.0566 | 0.1125 | 0.0617 | 0.0652 | insufficient |
| condition / yellow | 15 | 2 | 0.0597 | 0.0849 | 0.0543 | 0.0266 | insufficient |
| condition / vsc | 0 | 0 | — | — | — | — | insufficient |
| condition / red | 0 | 0 | — | — | — | — | insufficient |
| season / 2025 | 1815 | 385 | 0.1109 | 0.0582 | 0.1032 | 0.1152 | descriptive |
| season / 2026 | 1611 | 230 | 0.0253 | 0.0524 | 0.0303 | 0.0296 | descriptive |
| circuit / Lusail | 853 | 224 | 0.1513 | 0.1271 | 0.1447 | 0.1778 | descriptive |
| circuit / Yas Marina Circuit | 962 | 161 | 0.0774 | 0.1247 | 0.0711 | 0.0597 | descriptive |
| circuit / Shanghai | 762 | 108 | 0.0858 | 0.0444 | 0.0881 | 0.0236 | descriptive |
| circuit / Miami | 849 | 122 | 0.0570 | 0.1075 | 0.0564 | 0.0349 | descriptive |

### New test calibration by group

| Group | Known | Positive | V1-ECE | V2-ECE | Adjusted-V1-ECE | Adjusted-V2-ECE | Support |
| --- | --- | --- | --- | --- | --- | --- | --- |
| compound / MEDIUM | 1569 | 492 | 0.1733 | 0.1520 | 0.1647 | 0.2116 | descriptive |
| compound / HARD | 2126 | 457 | 0.1792 | 0.1002 | 0.1763 | 0.1436 | descriptive |
| compound / SOFT | 484 | 123 | 0.1310 | 0.0775 | 0.1305 | 0.1424 | descriptive |
| compound / WET | 0 | 0 | — | — | — | — | insufficient |
| compound / INTERMEDIATE | 0 | 0 | — | — | — | — | insufficient |
| phase / early | 1129 | 269 | 0.1221 | 0.0819 | 0.1142 | 0.1399 | descriptive |
| phase / middle | 1800 | 546 | 0.2094 | 0.1525 | 0.2055 | 0.2083 | descriptive |
| phase / late | 1250 | 257 | 0.1562 | 0.0984 | 0.1567 | 0.1379 | descriptive |
| condition / green | 4077 | 1056 | 0.1624 | 0.1197 | 0.1550 | 0.1715 | descriptive |
| condition / vsc | 80 | 2 | 0.0550 | 0.1331 | 0.0569 | 0.0752 | insufficient |
| condition / yellow | 20 | 12 | 0.5318 | 0.4455 | 0.5269 | 0.5007 | insufficient |
| condition / sc | 2 | 2 | 0.8891 | 0.8403 | 0.8812 | 0.8995 | insufficient |
| condition / red | 0 | 0 | — | — | — | — | insufficient |
| season / 2026 | 4179 | 1072 | 0.1614 | 0.1168 | 0.1541 | 0.1687 | descriptive |
| circuit / Catalunya | 983 | 279 | 0.2187 | 0.1623 | 0.2125 | 0.2082 | descriptive |
| circuit / Spielberg | 1110 | 246 | 0.1187 | 0.1041 | 0.1119 | 0.1484 | descriptive |
| circuit / Silverstone | 902 | 283 | 0.2072 | 0.1181 | 0.2002 | 0.1891 | descriptive |
| circuit / Hungaroring | 1184 | 264 | 0.1373 | 0.0899 | 0.1337 | 0.1395 | descriptive |
