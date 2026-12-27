# Independent pit validation v1

**Decision: keep these forecasts experimental.** The age model improved probability scoring in aggregate but caught only 55 of 106 eligible tyre changes while issuing 101 false alerts. The competitor model caught 25 and issued 63 false alerts. Neither provides reliable decision events for strategy simulation.

## Audit and separation

The clean main checkout moved by fast-forward from 312d7c42b5f6ee55a606f16b4973d3ac93040546 to 7e656d6e87ed7fd505b14ddbadc6c2f8da535b31. The latter added the frozen evaluator and distinct-stop scoring. No changes were taken from the older work branch. Reviewed the repository instructions, specification, development brief, README, both pace and tyre reports, PIT.md, saved pipelines, collection, feature generation and tests.

Verified pit-v1/model.joblib SHA-256 `81317a14b8c7305f2d8583a7957bdab382e3fd5f5b6e8444747c4a63c430459e`. All five original artifact hashes were unchanged after evaluation. The runner pins the model, metrics and origins hashes. Rebuilding 10,206 development origins reproduced every feature dictionary, label, prior and all five original validation and test summaries exactly. It uses the existing DictVectorizer, scaler, logistic hazards, sigmoid recalibration, tyre models, historical priors and cutoffs. No primary fitting or cutoff changes.

- Fit: Bahrain, Spain, Britain and Hungary 2025. Calibration: Netherlands and Italy. Selection: Azerbaijan by validation Brier for driver arm and validation F1 for six-lap cutoffs. Original test: Singapore, São Paulo and Las Vegas. Earlier pilot test races were subsequently reused for calibration/selection, so the pilot is not independent evidence. All seven new races postdate these stages.
- Inputs use driver prefixes through the completed lap, scheduled distance, and context buffered 15 seconds before inferred finish or at origin start for incomplete sectors. Historical priors are from 12 earlier races. Actual stop duration, next compound and results stay out of predictors. The next start is used only for a safety check. The model cannot prove real-time availability of later-corrected archives. Code and saved metadata support validation-only selection but cannot reconstruct every human decision.
- Arm cutoffs: historical .225, age .175, context .275, life .250 and competitor .250. Shorter horizons retain these thresholds for diagnostics. They were not optimized separately. The historical baseline pools time to stop across observed training risk sets. Competitor predictions use each car's own observed state plus identity and historical priors. No separate attack/defence outcome is labelled.

## Data audit and exceptions

[OpenF1](https://openf1.org/docs/) supplied all seven sets of lap, weather, position, interval, control, result, driver, pit and stint records. Scheduled distances were locked from the linked Formula 1 event pages. The first five races were specified before collection. Two additional races were added after source failures and before interpreting model performance. Seven events are not seven independent usable tests.

| Event | Key | Scheduled laps | Raw laps | Pit records | Treatment |
|---|---:|---:|---:|---:|---|
| [Qatar 2025](https://www.formula1.com/en/racing/2025/qatar) | 9850 | 57 | 1070 | 41 | Primary |
| [Abu Dhabi 2025](https://www.formula1.com/en/racing/2025/united-arab-emirates) | 9839 | 58 | 1156 | 27 | Primary |
| [Australia 2026](https://www.formula1.com/en/racing/2026/australia) | 11234 | 58 | 1008 | 26 | Quarantined |
| [China 2026](https://www.formula1.com/en/racing/2026/china) | 11245 | 56 | 924 | 19 | Primary |
| [Japan 2026](https://www.formula1.com/en/racing/2026/japan) | 11253 | 53 | 1108 | 29 | Sensitivity only |
| [Miami 2026](https://www.formula1.com/en/racing/2026/miami) | 11280 | 57 | 1042 | 22 | Primary |
| [Canada 2026](https://www.formula1.com/en/racing/2026/canada) | 11291 | 70 | 1212 | 34 | Entry-aligned sensitivity only |

The unmodified collector stopped on Japanese car 30, lap 17. Laps 17, 36 and 46 had calculated cutoffs later than the next recorded lap start. Kept the guard. The optional holdout-only filter removes this driver's 53 rows and position/interval feeds before forming context. Adding the remaining 28 changes to the four races yields age Brier .1282, 72/129 eligible stops detected, 107 false alerts. Competitor Brier .1312, 30/129 detected, 63 false alerts. This is a different sample.

In Melbourne only 25 visits linked to lap rows. Seventeen retained the reported set across entry and exit and eight lacked the required exit. Car 1's entry label was lap 46 although reported new sets started on laps 11 and 34. No reliable positive sample survived. The original four-race output is preserved but its Melbourne negatives are not defensible for scoring.

In Canada all 34 exits retained the entry stint. The new ID was already assigned on entry in 33 cases. The longest observed race record was 68 laps against the scheduled 70. The diagnostic changes only the retrospective outcome when the preceding lap, entry and consecutive exit establish an increment and matching entry/exit compound. It leaves predictors and reported ages unchanged. For the 28 eligible inferred stops, age caught 17 with 97 false alerts, competitor caught five with one false alert. Do not pool these with standard labels.

In the four intact races all 109 recorded visits matched the required exit and increment. Five lacked stationary time. Neither service duration nor physical tyre state is a label. Of 4,192 laps, 3,837 yielded origins. Thirteen durations and eleven stint IDs were missing. There were 3,426 known six-lap outcomes, including 615 positive windows. The other 411 origins were censored by session end (367) or retirement (44). Rolling scores condition on known follow-up. Near-finish alerts instead truncate at scheduled distance. Censoring can be informative.

## Interpretation

Six-lap distinct-stop scoring suppresses repeat warnings through the expiry lap and resets after a pit entry. Three changes had no eligible forecast. The driver model had 35.3% precision, 51.9% recall and two laps median lead. The competitor model had 28.4% precision, 23.6% recall and two laps median lead. The baseline detected 94 but issued 480 false alerts. Neither alerts nor overlapping origins are independent trials.

The driver conditional median missed by 1.473 laps versus 1.486 for the historical baseline. Its preferred P25–P75 interval covered 68.8% of positive windows and averaged 4.00 laps wide. Competitor figures were 1.449 laps, 68.6% and 4.00 laps wide. Conditional timing is scored even if the model issued no alert. At one lap, zero timing error follows mechanically from conditioning on the only possible step.

Five-bin calibration shows underprediction. In 2,837 low-probability driver windows, the mean forecast was 7.3% and the event rate 12.5%. The competitor model's lowest bin was closer (12.8% vs 12.9% across 2,721); the next bin averaged 26.0% versus 36.8% observed across 696. Low pooled calibration error does not guarantee stop detection. Without a supported tyre-life input the competitor model scored .138 Brier and .323 F1 on 2,446 windows, compared to .131 and .225 on 980 with one. It does not use the life probability directly. The groups have different underlying event rates.

## Failure cases

- Qatar lap 7 had 16 stops. Across the 80 positive origins for these visits, only one car received any above-threshold age forecast and none received one from the competitor model. The age forecast for ALB and COL after lap 6 was 1.64% on age-five hards, when the origin still read green. The later safety car cannot be supplied retroactively. Another 15 cars stopped on lap 32. The competitor model flagged none in the preceding six laps. [Pirelli's Qatar prescription](https://press.pirelli.com/a-maximum-of-25-laps-per-tyre-set-in-qatar/) limited sets to 25 laps. The model lacks this race-specific constraint.
- China lap 10 had eight changes. Neither model alerted in the 48 preceding positive origins. In the full sample 192 SC origins contained only two positives. Neither was detected. Those counts are insufficient to estimate SC reliability. Many reaction stops originate before the control flag changes.
- Miami lap 34, ALO on 33-lap mediums, age forecast 68.8%. His stop was on lap 41, one lap beyond the forecast. The competitor model also raised a false alarm for VER on lap 48 at 45.9% under yellow. No team intent can be inferred.
- Early phase age alerts caught 18 of 250 positive windows; late phase produced 235 false positives for 14 hits. With a single usable recent lap, both models missed all 23 positive windows. At gaps up to one second competitor recall was 16/171, compared with 110/400 at larger numeric gaps. Missing gaps were retained separately. Traffic associations are confounded by race and phase.
- All primary scored origins were dry. No red or VSC origins, wet or intermediate samples qualified. The restart proxy is a green origin with an SC/VSC/red record in the preceding two driver rows. Its 106 windows contained no positives. Weather-change bins use an absolute five-minute track-temperature change of at least 1 °C. No rain-transition or red-restart generalization is established.

## Secondary research contrasts

After the frozen pass, reused historical A and age B. For a controlled diagnostic only, C–F use separate logistic pipelines fitted on original fit races, calibrated on the original calibration races and thresholded on Baku by the existing rule. C adds stint, progress, recent pace and available degradation/loss to age. D adds weather/control to C. E adds gaps and traffic to C instead. F adds both and supported life probability. F corresponds to the original full life design. Competitor identity and priors are evaluated separately. No contrast replaces the selected bundle.

C improved Brier over B by .0046 and remained ahead in each leave-one-race-out comparison (advantage .0010–.0104). It also reduced F1. Additional context did not consistently improve probability scores. Neither aggregate nor leave-one-out differences establish a causal benefit. Four races with repeated drivers and overlapping windows do not support precise confidence claims.

## Reproduction

Use the original trusted local pit-v1 artifacts and original sessions, including the Las Vegas anchors. Generated artifacts are intentionally absent from Git. A checkout alone cannot reproduce this exact model without the matching local files. Run from the repository root.

```powershell
python -m irps --sessions 9850 9839 11234 11245 11253 11280 11291 --include stints pit weather race_control session_result position intervals
python -m irps.pit_validation
python -m irps.pit_validation --contrasts
python -m unittest discover -s tests -v
```

The runner validates trusted input hashes before loading. Use --out with both commands for a separate run. Under artifacts/pit-independent-validation, frozen.json includes audit, primary and sensitivity results. contrasts.json includes all contrasts and leave-one-out differences. origins.jsonl and visits.jsonl retain the replay and raw label linkage, errors.json contains individual rolling mistakes, manifest.json includes session hashes. Original incident evidence is retained locally in audit-before.txt, original-four.json and pre-audit-including-canada.json. No original artifact was rewritten.

Next independently reconcile the OpenF1 pit chronology with official stop sheets, then evaluate race-specific tyre limits and reactions to newly deployed safety cars on additional untouched weekends. Keep pit v1 out of autonomous simulation logic pending that validation.

## Primary results by horizon

Each row counts rolling forecasts with known outcomes. Coverage is the fraction of all origins with known outcomes. MAE and interval width are in laps. Interval coverage conditions on a stop. Dashes denote unavailable values. ECE uses five probability bins. The six-lap threshold is held fixed across horizons.

### Driver forecasts

| Model/laps | Known | Positive | Coverage | Brier | Log-loss | Precision | Recall | F1 | ECE | MAE | Width | Interval-coverage |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline 1 | 3806 | 106 | 0.9919 | 0.0272 | 0.1291 | -- | 0.0000 | 0.0000 | 0.0114 | 0.0000 | 1.0000 | 1.0000 |
| baseline 2 | 3728 | 212 | 0.9716 | 0.0541 | 0.2221 | -- | 0.0000 | 0.0000 | 0.0225 | 0.5000 | 2.0000 | 1.0000 |
| baseline 3 | 3650 | 318 | 0.9513 | 0.0806 | 0.3014 | -- | 0.0000 | 0.0000 | 0.0328 | 0.6667 | 3.0000 | 1.0000 |
| baseline 4 | 3574 | 424 | 0.9315 | 0.1063 | 0.3713 | -- | 0.0000 | 0.0000 | 0.0420 | 1.0000 | 3.0000 | 0.7500 |
| baseline 5 | 3498 | 528 | 0.9116 | 0.1307 | 0.4328 | -- | 0.0000 | 0.0000 | 0.0502 | 1.1970 | 3.0000 | 0.6023 |
| baseline 6 | 3426 | 615 | 0.8929 | 0.1512 | 0.4820 | 0.1795 | 1.0000 | 0.3044 | 0.0624 | 1.4862 | 4.0000 | 0.6862 |
| age 1 | 3806 | 106 | 0.9919 | 0.0266 | 0.1208 | 0.3333 | 0.0094 | 0.0183 | 0.0108 | 0.0000 | 1.0000 | 1.0000 |
| age 2 | 3728 | 212 | 0.9716 | 0.0519 | 0.2056 | 0.2069 | 0.0283 | 0.0498 | 0.0237 | 0.5000 | 2.0000 | 1.0000 |
| age 3 | 3650 | 318 | 0.9513 | 0.0757 | 0.2772 | 0.2897 | 0.1321 | 0.1814 | 0.0341 | 0.6667 | 3.0000 | 1.0000 |
| age 4 | 3574 | 424 | 0.9315 | 0.0981 | 0.3404 | 0.4273 | 0.3467 | 0.3828 | 0.0482 | 0.9976 | 2.9906 | 0.7500 |
| age 5 | 3498 | 528 | 0.9116 | 0.1185 | 0.3954 | 0.3855 | 0.3920 | 0.3887 | 0.0594 | 1.1951 | 3.0417 | 0.6117 |
| age 6 | 3426 | 615 | 0.8929 | 0.1329 | 0.4295 | 0.3986 | 0.4569 | 0.4258 | 0.0679 | 1.4732 | 3.9951 | 0.6878 |
| context 1 | 3806 | 106 | 0.9919 | 0.0266 | 0.1191 | -- | 0.0000 | 0.0000 | 0.0018 | 0.0000 | 1.0000 | 1.0000 |
| context 2 | 3728 | 212 | 0.9716 | 0.0518 | 0.2025 | -- | 0.0000 | 0.0000 | 0.0048 | 0.4811 | 2.0000 | 1.0000 |
| context 3 | 3650 | 318 | 0.9513 | 0.0758 | 0.2727 | -- | 0.0000 | 0.0000 | 0.0089 | 0.6667 | 3.0000 | 1.0000 |
| context 4 | 3574 | 424 | 0.9315 | 0.0983 | 0.3345 | 0.5294 | 0.0212 | 0.0408 | 0.0144 | 0.9811 | 2.9811 | 0.7594 |
| context 5 | 3498 | 528 | 0.9116 | 0.1193 | 0.3899 | 0.6279 | 0.1023 | 0.1759 | 0.0204 | 1.1970 | 3.0000 | 0.6023 |
| context 6 | 3426 | 615 | 0.8929 | 0.1350 | 0.4291 | 0.4896 | 0.1919 | 0.2757 | 0.0283 | 1.4553 | 4.0000 | 0.6862 |
| life 1 | 3806 | 106 | 0.9919 | 0.0266 | 0.1191 | -- | 0.0000 | 0.0000 | 0.0019 | 0.0000 | 1.0000 | 1.0000 |
| life 2 | 3728 | 212 | 0.9716 | 0.0519 | 0.2026 | -- | 0.0000 | 0.0000 | 0.0050 | 0.4858 | 2.0000 | 1.0000 |
| life 3 | 3650 | 318 | 0.9513 | 0.0758 | 0.2729 | 1.0000 | 0.0063 | 0.0125 | 0.0092 | 0.6667 | 3.0000 | 1.0000 |
| life 4 | 3574 | 424 | 0.9315 | 0.0984 | 0.3349 | 0.7059 | 0.0566 | 0.1048 | 0.0148 | 0.9811 | 2.9882 | 0.7665 |
| life 5 | 3498 | 528 | 0.9116 | 0.1193 | 0.3901 | 0.5256 | 0.1553 | 0.2398 | 0.0209 | 1.1970 | 3.0000 | 0.6023 |
| life 6 | 3426 | 615 | 0.8929 | 0.1350 | 0.4291 | 0.4345 | 0.2537 | 0.3203 | 0.0302 | 1.4634 | 4.0000 | 0.6862 |

### Driver forecasts by distinct stop

| Model | Eligible | Hits | Misses | False | Censored | Suppressed | Precision | Recall | Median-lead |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 106 | 94 | 12 | 480 | 8 | 2903 | 0.1638 | 0.8868 | 4.0000 |
| age | 106 | 55 | 51 | 101 | 7 | 648 | 0.3526 | 0.5189 | 2 |
| context | 106 | 24 | 82 | 39 | 3 | 180 | 0.3810 | 0.2264 | 4.0000 |
| life | 106 | 26 | 80 | 59 | 3 | 278 | 0.3059 | 0.2453 | 3.0000 |

### Competitor forecasts

| Model/laps | Known | Positive | Coverage | Brier | Log-loss | Precision | Recall | F1 | ECE | MAE | Width | Interval-coverage |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| competitor 1 | 3806 | 106 | 0.9919 | 0.0266 | 0.1196 | -- | 0.0000 | 0.0000 | 0.0018 | 0.0000 | 1.0000 | 1.0000 |
| competitor 2 | 3728 | 212 | 0.9716 | 0.0520 | 0.2036 | -- | 0.0000 | 0.0000 | 0.0050 | 0.4906 | 2.0000 | 1.0000 |
| competitor 3 | 3650 | 318 | 0.9513 | 0.0760 | 0.2743 | 0.5000 | 0.0031 | 0.0063 | 0.0093 | 0.6667 | 3.0000 | 1.0000 |
| competitor 4 | 3574 | 424 | 0.9315 | 0.0988 | 0.3367 | 0.5000 | 0.0519 | 0.0940 | 0.0150 | 0.9788 | 2.9670 | 0.7642 |
| competitor 5 | 3498 | 528 | 0.9116 | 0.1200 | 0.3925 | 0.5157 | 0.1553 | 0.2387 | 0.0213 | 1.1970 | 3.0000 | 0.6023 |
| competitor 6 | 3426 | 615 | 0.8929 | 0.1360 | 0.4323 | 0.4143 | 0.2358 | 0.3005 | 0.0237 | 1.4488 | 4.0000 | 0.6862 |

### Competitor forecasts by distinct stop

| Model | Eligible | Hits | Misses | False | Censored | Suppressed | Precision | Recall | Median-lead |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| competitor | 106 | 25 | 81 | 63 | 3 | 269 | 0.2841 | 0.2358 | 2 |

### Secondary six-lap contrasts

| Model/laps | Known | Positive | Coverage | Brier | Log-loss | Precision | Recall | F1 | ECE | MAE | Width | Interval-coverage |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A (cutoff 0.225) | 3426 | 615 | 0.8929 | 0.1512 | 0.4820 | 0.1795 | 1.0000 | 0.3044 | 0.0624 | 1.4862 | 4.0000 | 0.6862 |
| B (cutoff 0.175) | 3426 | 615 | 0.8929 | 0.1329 | 0.4295 | 0.3986 | 0.4569 | 0.4258 | 0.0679 | 1.4732 | 3.9951 | 0.6878 |
| C (cutoff 0.325) | 3426 | 615 | 0.8929 | 0.1283 | 0.4054 | 0.7545 | 0.1350 | 0.2290 | 0.0536 | 1.4650 | 4.0000 | 0.6862 |
| D (cutoff 0.275) | 3426 | 615 | 0.8929 | 0.1351 | 0.4291 | 0.5147 | 0.1707 | 0.2564 | 0.0351 | 1.4504 | 4.0000 | 0.6862 |
| E (cutoff 0.3) | 3426 | 615 | 0.8929 | 0.1294 | 0.4090 | 0.5979 | 0.1886 | 0.2868 | 0.0444 | 1.4553 | 4.0000 | 0.6862 |
| F (cutoff 0.25) | 3426 | 615 | 0.8929 | 0.1350 | 0.4291 | 0.4345 | 0.2537 | 0.3203 | 0.0302 | 1.4634 | 4.0000 | 0.6862 |

## Six-lap subgroups

Rates are descriptive. For fewer than 30 known outcomes or fewer than five examples of either class, only counts are shown. The JSON retains all computed values.

### Driver age and compound

| Group | Known | Positive | Hits | False | Missed | Brier | Precision | Recall | F1 | ECE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| season / 2025 | 1815 | 385 | 159 | 158 | 226 | 0.1577 | 0.5016 | 0.4130 | 0.4530 | 0.1109 |
| season / 2026 | 1611 | 230 | 122 | 266 | 108 | 0.1049 | 0.3144 | 0.5304 | 0.3948 | 0.0253 |
| circuit / Lusail | 853 | 224 | 116 | 82 | 108 | 0.1888 | 0.5859 | 0.5179 | 0.5498 | 0.1513 |
| circuit / Yas Marina Circuit | 962 | 161 | 43 | 76 | 118 | 0.1301 | 0.3613 | 0.2671 | 0.3071 | 0.0774 |
| circuit / Shanghai | 762 | 108 | 18 | 116 | 90 | 0.1264 | 0.1343 | 0.1667 | 0.1488 | 0.0858 |
| circuit / Miami | 849 | 122 | 104 | 150 | 18 | 0.0857 | 0.4094 | 0.8525 | 0.5532 | 0.0570 |
| compound / MEDIUM | 1499 | 451 | 224 | 199 | 227 | 0.2091 | 0.5296 | 0.4967 | 0.5126 | 0.1526 |
| compound / HARD | 1831 | 124 | 29 | 183 | 95 | 0.0627 | 0.1368 | 0.2339 | 0.1726 | 0.0207 |
| compound / SOFT | 96 | 40 | 28 | 42 | 12 | 0.2819 | 0.4000 | 0.7000 | 0.5091 | 0.1747 |
| compound / WET | 0 | 0 | 0 | 0 | 0 | -- | -- | -- | -- | -- |
| compound / INTERMEDIATE | 0 | 0 | 0 | 0 | 0 | -- | -- | -- | -- | -- |
| condition / green | 3147 | 605 | 278 | 409 | 327 | 0.1415 | 0.4047 | 0.4595 | 0.4303 | 0.0776 |
| condition / sc | 192 | 2 | 0 | 1 | 2 | -- | -- | -- | -- | -- |
| condition / yellow | 87 | 8 | 3 | 14 | 5 | 0.0809 | 0.1765 | 0.3750 | 0.2400 | 0.0087 |
| condition / vsc | 0 | 0 | 0 | 0 | 0 | -- | -- | -- | -- | -- |
| condition / red | 0 | 0 | 0 | 0 | 0 | -- | -- | -- | -- | -- |
| phase / early | 958 | 250 | 18 | 5 | 232 | 0.2186 | 0.7826 | 0.0720 | 0.1319 | 0.1865 |
| phase / middle | 1729 | 347 | 249 | 184 | 98 | 0.1232 | 0.5751 | 0.7176 | 0.6385 | 0.0818 |
| phase / late | 739 | 18 | 14 | 235 | 4 | 0.0443 | 0.0562 | 0.7778 | 0.1049 | 0.1184 |
| availability / missing | 2446 | 445 | 228 | 374 | 217 | 0.1345 | 0.3787 | 0.5124 | 0.4355 | 0.0611 |
| availability / available | 980 | 170 | 53 | 50 | 117 | 0.1289 | 0.5146 | 0.3118 | 0.3883 | 0.0848 |
| weather / dry | 3426 | 615 | 281 | 424 | 334 | 0.1329 | 0.3986 | 0.4569 | 0.4258 | 0.0679 |
| weather / rain | 0 | 0 | 0 | 0 | 0 | -- | -- | -- | -- | -- |
| weather / missing | 0 | 0 | 0 | 0 | 0 | -- | -- | -- | -- | -- |
| traffic / other | 2208 | 400 | 212 | 335 | 188 | 0.1291 | 0.3876 | 0.5300 | 0.4477 | 0.0580 |
| traffic / near | 1008 | 171 | 36 | 67 | 135 | 0.1411 | 0.3495 | 0.2105 | 0.2628 | 0.0863 |
| traffic / missing | 210 | 44 | 33 | 22 | 11 | 0.1333 | 0.6000 | 0.7500 | 0.6667 | 0.0940 |
| history / 1 | 178 | 23 | 0 | 2 | 23 | 0.1164 | 0.0000 | 0.0000 | 0.0000 | 0.0880 |
| history / 2 | 178 | 28 | 1 | 1 | 27 | 0.1393 | 0.5000 | 0.0357 | 0.0667 | 0.1119 |
| history / 3 | 3070 | 564 | 280 | 421 | 284 | 0.1335 | 0.3994 | 0.4965 | 0.4427 | 0.0642 |
| weather_change / steady | 3068 | 570 | 237 | 337 | 333 | 0.1388 | 0.4129 | 0.4158 | 0.4143 | 0.0784 |
| weather_change / change | 358 | 45 | 44 | 87 | 1 | 0.0824 | 0.3359 | 0.9778 | 0.5000 | 0.0651 |
| restart / other | 3320 | 615 | 281 | 422 | 334 | 0.1369 | 0.3997 | 0.4569 | 0.4264 | 0.0725 |
| restart / proxy | 106 | 0 | 0 | 2 | 0 | -- | -- | -- | -- | -- |
| driver / VER | 179 | 27 | 18 | 20 | 9 | 0.1146 | 0.4737 | 0.6667 | 0.5538 | 0.0757 |
| driver / NOR | 141 | 30 | 15 | 8 | 15 | 0.1422 | 0.6522 | 0.5000 | 0.5660 | 0.1139 |
| driver / BOR | 142 | 23 | 12 | 35 | 11 | 0.1224 | 0.2553 | 0.5217 | 0.3429 | 0.0450 |
| driver / HAD | 138 | 23 | 6 | 20 | 17 | 0.1429 | 0.2308 | 0.2609 | 0.2449 | 0.0681 |
| driver / GAS | 138 | 29 | 0 | 13 | 29 | 0.1871 | 0.0000 | 0.0000 | 0.0000 | 0.1678 |
| driver / ANT | 190 | 29 | 13 | 22 | 16 | 0.1142 | 0.3714 | 0.4483 | 0.4062 | 0.0506 |
| driver / ALO | 171 | 29 | 13 | 34 | 16 | 0.1261 | 0.2766 | 0.4483 | 0.3421 | 0.0748 |
| driver / LEC | 188 | 35 | 11 | 14 | 24 | 0.1472 | 0.4400 | 0.3143 | 0.3667 | 0.0929 |
| driver / STR | 139 | 35 | 24 | 26 | 11 | 0.1581 | 0.4800 | 0.6857 | 0.5647 | 0.0947 |
| driver / TSU | 95 | 17 | 7 | 8 | 10 | 0.1316 | 0.4667 | 0.4118 | 0.4375 | 0.0832 |
| driver / ALB | 141 | 29 | 15 | 16 | 14 | 0.1487 | 0.4839 | 0.5172 | 0.5000 | 0.0923 |
| driver / HUL | 93 | 17 | 10 | 0 | 7 | 0.1258 | 1.0000 | 0.5882 | 0.7407 | 0.0980 |
| driver / LAW | 141 | 23 | 11 | 14 | 12 | 0.1272 | 0.4400 | 0.4783 | 0.4583 | 0.0678 |
| driver / OCO | 184 | 36 | 16 | 15 | 20 | 0.1339 | 0.5161 | 0.4444 | 0.4776 | 0.0900 |
| driver / COL | 185 | 35 | 13 | 17 | 22 | 0.1375 | 0.4333 | 0.3714 | 0.4000 | 0.0820 |
| driver / HAM | 188 | 35 | 17 | 28 | 18 | 0.1378 | 0.3778 | 0.4857 | 0.4250 | 0.0682 |
| driver / SAI | 189 | 29 | 14 | 23 | 15 | 0.1123 | 0.3784 | 0.4828 | 0.4242 | 0.0482 |
| driver / RUS | 190 | 29 | 10 | 22 | 19 | 0.1226 | 0.3125 | 0.3448 | 0.3279 | 0.0543 |
| driver / PIA | 143 | 24 | 20 | 12 | 4 | 0.0957 | 0.6250 | 0.8333 | 0.7143 | 0.1027 |
| driver / BEA | 177 | 35 | 12 | 25 | 23 | 0.1585 | 0.3243 | 0.3429 | 0.3333 | 0.0892 |
| driver / PER | 93 | 12 | 6 | 15 | 6 | 0.0907 | 0.2857 | 0.5000 | 0.3636 | 0.0414 |
| driver / LIN | 93 | 12 | 12 | 11 | 0 | 0.0631 | 0.5217 | 1.0000 | 0.6857 | 0.1133 |
| driver / BOT | 88 | 22 | 6 | 26 | 16 | 0.2184 | 0.1875 | 0.2727 | 0.2222 | 0.1548 |
| team / Red Bull Racing | 320 | 50 | 25 | 38 | 25 | 0.1243 | 0.3968 | 0.5000 | 0.4425 | 0.0664 |
| team / McLaren | 284 | 54 | 35 | 20 | 19 | 0.1188 | 0.6364 | 0.6481 | 0.6422 | 0.0826 |
| team / Kick Sauber | 142 | 28 | 12 | 25 | 16 | 0.1578 | 0.3243 | 0.4286 | 0.3692 | 0.1007 |
| team / Racing Bulls | 326 | 52 | 29 | 35 | 23 | 0.1128 | 0.4531 | 0.5577 | 0.5000 | 0.0540 |
| team / Alpine | 323 | 64 | 13 | 30 | 51 | 0.1587 | 0.3023 | 0.2031 | 0.2430 | 0.1094 |
| team / Mercedes | 380 | 58 | 23 | 44 | 35 | 0.1184 | 0.3433 | 0.3966 | 0.3680 | 0.0524 |
| team / Aston Martin | 310 | 64 | 37 | 60 | 27 | 0.1405 | 0.3814 | 0.5781 | 0.4596 | 0.0572 |
| team / Ferrari | 376 | 70 | 28 | 42 | 42 | 0.1425 | 0.4000 | 0.4000 | 0.4000 | 0.0806 |
| team / Williams | 330 | 58 | 29 | 39 | 29 | 0.1279 | 0.4265 | 0.5000 | 0.4603 | 0.0671 |
| team / Haas F1 Team | 361 | 71 | 28 | 40 | 43 | 0.1460 | 0.4118 | 0.3944 | 0.4029 | 0.0896 |
| team / Cadillac | 181 | 34 | 12 | 41 | 22 | 0.1528 | 0.2264 | 0.3529 | 0.2759 | 0.0815 |
| team / Audi | 93 | 12 | 10 | 10 | 2 | 0.0718 | 0.5000 | 0.8333 | 0.6250 | 0.0587 |

### Competitor model

| Group | Known | Positive | Hits | False | Missed | Brier | Precision | Recall | F1 | ECE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| season / 2025 | 1815 | 385 | 40 | 45 | 345 | 0.1580 | 0.4706 | 0.1039 | 0.1702 | 0.0663 |
| season / 2026 | 1611 | 230 | 105 | 160 | 125 | 0.1114 | 0.3962 | 0.4565 | 0.4242 | 0.0423 |
| circuit / Lusail | 853 | 224 | 1 | 0 | 223 | 0.1964 | 1.0000 | 0.0045 | 0.0089 | 0.1414 |
| circuit / Yas Marina Circuit | 962 | 161 | 39 | 45 | 122 | 0.1239 | 0.4643 | 0.2422 | 0.3184 | 0.0788 |
| circuit / Shanghai | 762 | 108 | 7 | 5 | 101 | 0.1172 | 0.5833 | 0.0648 | 0.1167 | 0.0163 |
| circuit / Miami | 849 | 122 | 98 | 155 | 24 | 0.1061 | 0.3874 | 0.8033 | 0.5227 | 0.0763 |
| compound / MEDIUM | 1499 | 451 | 115 | 137 | 336 | 0.2137 | 0.4563 | 0.2550 | 0.3272 | 0.1274 |
| compound / HARD | 1831 | 124 | 30 | 68 | 94 | 0.0643 | 0.3061 | 0.2419 | 0.2703 | 0.0741 |
| compound / SOFT | 96 | 40 | 0 | 0 | 40 | 0.2920 | -- | 0.0000 | 0.0000 | 0.2691 |
| compound / WET | 0 | 0 | 0 | 0 | 0 | -- | -- | -- | -- | -- |
| compound / INTERMEDIATE | 0 | 0 | 0 | 0 | 0 | -- | -- | -- | -- | -- |
| condition / green | 3147 | 605 | 139 | 171 | 466 | 0.1438 | 0.4484 | 0.2298 | 0.3038 | 0.0368 |
| condition / sc | 192 | 2 | 0 | 9 | 2 | -- | -- | -- | -- | -- |
| condition / yellow | 87 | 8 | 6 | 25 | 2 | 0.0920 | 0.1935 | 0.7500 | 0.3077 | 0.1267 |
| condition / vsc | 0 | 0 | 0 | 0 | 0 | -- | -- | -- | -- | -- |
| condition / red | 0 | 0 | 0 | 0 | 0 | -- | -- | -- | -- | -- |
| phase / early | 958 | 250 | 13 | 49 | 237 | 0.2027 | 0.2097 | 0.0520 | 0.0833 | 0.1105 |
| phase / middle | 1729 | 347 | 130 | 124 | 217 | 0.1386 | 0.5118 | 0.3746 | 0.4326 | 0.0684 |
| phase / late | 739 | 18 | 2 | 32 | 16 | 0.0436 | 0.0588 | 0.1111 | 0.0769 | 0.1285 |
| availability / missing | 2446 | 445 | 120 | 178 | 325 | 0.1381 | 0.4027 | 0.2697 | 0.3230 | 0.0243 |
| availability / available | 980 | 170 | 25 | 27 | 145 | 0.1308 | 0.4808 | 0.1471 | 0.2252 | 0.0603 |
| weather / dry | 3426 | 615 | 145 | 205 | 470 | 0.1360 | 0.4143 | 0.2358 | 0.3005 | 0.0237 |
| weather / rain | 0 | 0 | 0 | 0 | 0 | -- | -- | -- | -- | -- |
| weather / missing | 0 | 0 | 0 | 0 | 0 | -- | -- | -- | -- | -- |
| traffic / other | 2208 | 400 | 110 | 147 | 290 | 0.1348 | 0.4280 | 0.2750 | 0.3349 | 0.0365 |
| traffic / near | 1008 | 171 | 16 | 33 | 155 | 0.1358 | 0.3265 | 0.0936 | 0.1455 | 0.0299 |
| traffic / missing | 210 | 44 | 19 | 25 | 25 | 0.1496 | 0.4318 | 0.4318 | 0.4318 | 0.0517 |
| history / 1 | 178 | 23 | 0 | 0 | 23 | 0.1081 | -- | 0.0000 | 0.0000 | 0.0441 |
| history / 2 | 178 | 28 | 0 | 0 | 28 | 0.1289 | -- | 0.0000 | 0.0000 | 0.0581 |
| history / 3 | 3070 | 564 | 145 | 205 | 419 | 0.1381 | 0.4143 | 0.2571 | 0.3173 | 0.0299 |
| weather_change / steady | 3068 | 570 | 106 | 115 | 464 | 0.1400 | 0.4796 | 0.1860 | 0.2680 | 0.0362 |
| weather_change / change | 358 | 45 | 39 | 90 | 6 | 0.1019 | 0.3023 | 0.8667 | 0.4483 | 0.0832 |
| restart / other | 3320 | 615 | 145 | 190 | 470 | 0.1395 | 0.4328 | 0.2358 | 0.3053 | 0.0292 |
| restart / proxy | 106 | 0 | 0 | 15 | 0 | -- | -- | -- | -- | -- |
| driver / VER | 179 | 27 | 7 | 25 | 20 | 0.1252 | 0.2188 | 0.2593 | 0.2373 | 0.0304 |
| driver / NOR | 141 | 30 | 6 | 7 | 24 | 0.1522 | 0.4615 | 0.2000 | 0.2791 | 0.0636 |
| driver / BOR | 142 | 23 | 6 | 10 | 17 | 0.1244 | 0.3750 | 0.2609 | 0.3077 | 0.0225 |
| driver / HAD | 138 | 23 | 0 | 1 | 23 | 0.1359 | 0.0000 | 0.0000 | 0.0000 | 0.0465 |
| driver / GAS | 138 | 29 | 0 | 0 | 29 | 0.1575 | -- | 0.0000 | 0.0000 | 0.0796 |
| driver / ANT | 190 | 29 | 11 | 6 | 18 | 0.1168 | 0.6471 | 0.3793 | 0.4783 | 0.0340 |
| driver / ALO | 171 | 29 | 6 | 20 | 23 | 0.1299 | 0.2308 | 0.2069 | 0.2182 | 0.0448 |
| driver / LEC | 188 | 35 | 7 | 6 | 28 | 0.1384 | 0.5385 | 0.2000 | 0.2917 | 0.0352 |
| driver / STR | 139 | 35 | 12 | 14 | 23 | 0.1829 | 0.4615 | 0.3429 | 0.3934 | 0.0783 |
| driver / TSU | 95 | 17 | 6 | 6 | 11 | 0.1309 | 0.5000 | 0.3529 | 0.4138 | 0.0509 |
| driver / ALB | 141 | 29 | 6 | 9 | 23 | 0.1507 | 0.4000 | 0.2069 | 0.2727 | 0.0427 |
| driver / HUL | 93 | 17 | 2 | 1 | 15 | 0.1299 | 0.6667 | 0.1176 | 0.2000 | 0.1357 |
| driver / LAW | 141 | 23 | 0 | 0 | 23 | 0.1310 | -- | 0.0000 | 0.0000 | 0.0524 |
| driver / OCO | 184 | 36 | 7 | 6 | 29 | 0.1487 | 0.5385 | 0.1944 | 0.2857 | 0.0643 |
| driver / COL | 185 | 35 | 11 | 15 | 24 | 0.1336 | 0.4231 | 0.3143 | 0.3607 | 0.1213 |
| driver / HAM | 188 | 35 | 6 | 4 | 29 | 0.1422 | 0.6000 | 0.1714 | 0.2667 | 0.0538 |
| driver / SAI | 189 | 29 | 10 | 12 | 19 | 0.1175 | 0.4545 | 0.3448 | 0.3922 | 0.0513 |
| driver / RUS | 190 | 29 | 6 | 8 | 23 | 0.1208 | 0.4286 | 0.2069 | 0.2791 | 0.0386 |
| driver / PIA | 143 | 24 | 13 | 18 | 11 | 0.1188 | 0.4194 | 0.5417 | 0.4727 | 0.0783 |
| driver / BEA | 177 | 35 | 6 | 9 | 29 | 0.1580 | 0.4000 | 0.1714 | 0.2400 | 0.0363 |
| driver / PER | 93 | 12 | 6 | 12 | 6 | 0.1030 | 0.3333 | 0.5000 | 0.4000 | 0.0504 |
| driver / LIN | 93 | 12 | 10 | 12 | 2 | 0.0928 | 0.4545 | 0.8333 | 0.5882 | 0.1171 |
| driver / BOT | 88 | 22 | 1 | 4 | 21 | 0.1911 | 0.2000 | 0.0455 | 0.0741 | 0.0942 |
| team / Red Bull Racing | 320 | 50 | 13 | 31 | 37 | 0.1259 | 0.2955 | 0.2600 | 0.2766 | 0.0149 |
| team / McLaren | 284 | 54 | 19 | 25 | 35 | 0.1354 | 0.4318 | 0.3519 | 0.3878 | 0.0710 |
| team / Kick Sauber | 142 | 28 | 0 | 0 | 28 | 0.1510 | -- | 0.0000 | 0.0000 | 0.0701 |
| team / Racing Bulls | 326 | 52 | 10 | 13 | 42 | 0.1240 | 0.4348 | 0.1923 | 0.2667 | 0.0251 |
| team / Alpine | 323 | 64 | 11 | 15 | 53 | 0.1438 | 0.4231 | 0.1719 | 0.2444 | 0.0679 |
| team / Mercedes | 380 | 58 | 17 | 14 | 41 | 0.1188 | 0.5484 | 0.2931 | 0.3820 | 0.0363 |
| team / Aston Martin | 310 | 64 | 18 | 34 | 46 | 0.1537 | 0.3462 | 0.2812 | 0.3103 | 0.0395 |
| team / Ferrari | 376 | 70 | 13 | 10 | 57 | 0.1403 | 0.5652 | 0.1857 | 0.2796 | 0.0441 |
| team / Williams | 330 | 58 | 16 | 21 | 42 | 0.1317 | 0.4324 | 0.2759 | 0.3368 | 0.0376 |
| team / Haas F1 Team | 361 | 71 | 13 | 15 | 58 | 0.1533 | 0.4643 | 0.1831 | 0.2626 | 0.0506 |
| team / Cadillac | 181 | 34 | 7 | 16 | 27 | 0.1458 | 0.3043 | 0.2059 | 0.2456 | 0.0199 |
| team / Audi | 93 | 12 | 8 | 11 | 4 | 0.0893 | 0.4211 | 0.6667 | 0.5161 | 0.1280 |
