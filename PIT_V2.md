# Pit Prediction v2

**Keep v1 as the benchmark. Do not integrate v2 into a simulator.** The combined model caught eight of 106 eligible changes. Only five false alerts came at the cost of 98 misses. The independent probability scores also failed to beat the age model. The useful deliverables here are the event audit, deployment replay, controlled comparisons and better evidence about failure modes.

## Evidence and design

Started on clean main at 2ecaace6a7d0a7611803f200fae55f7f845c4bd3, matching GitHub. Used the existing local OpenF1 SQLite archive and frozen v1 inputs. No additional races were collected. The [earlier investigation](PIT_INDEPENDENT_VALIDATION.md) informed this design, so these races are independent of fitting but already known to developers. There is no new blind test. No replacement was selected. Repeated replay checks verified the same independent scores. All 75 unit tests passed, including 15 new cases.

- Twelve earlier races from Bahrain 2024 through Japan 2025 supply partially pooled timing and historical lane duration. Only supported visit evidence contributes. Group means are shrunk toward pooled median race progress with 12 pseudo-observations, an assumption. Historical progress uses the observed maximum lap in each **past** event. Incomplete earlier control and classification feeds restrict cost estimates and retirement verification.
- Fit on Bahrain, Spain, Britain and Hungary 2025. Recalibrate conditional hazard logits on the Netherlands and Italy. Pick one cutoff per arm on Azerbaijan by distinct-stop F1, breaking ties by fewer false alerts then higher cutoff. V1 used rolling F1. These policies differ, so the same-cutoff check below matters. No test-based fitting, calibration or choice of cutoff.
- Original test on Singapore, Brazil and Las Vegas 2025. Final comparison on Qatar and Abu Dhabi 2025, China and Miami 2026, fixed by the prior audit. The 4,192 laps yielded 3,837 origins and 3,426 known outcomes at six laps, including 615 positives. The other 411 are censored. Three of 109 changes lack an eligible origin. These overlapping windows and drivers share race shocks. Treat differences as descriptive.
- At each eligible completed lap use the v1 origin, a separate control snapshot at its buffered cutoff and only completed prefix history. Rival exits must finish at least five seconds before that cutoff. Position and gaps are backward joins. No future service durations, next set, race outcome, future flag or count of actual future opportunities enters the model. Archive revisions and source latency cannot be ruled out.
- The current-state flag in B–F differs from A's worst flag during the lap. This changes condition subgroup membership, not pooled outcomes. A retains its original groups. The restart group in B–F is a clearance within 180 seconds following a neutralized state. It can include a brief return to yellow. Zero observations or fewer than five positives or negatives are insufficient for subgroup conclusions.

## Event audit and causes

The event ledger joins the raw pit feed to normalized timing, stint, tyre, pit-out, control and classification evidence per session and car. It retains date, timing-line offset, exit-lap evidence, stationary and lane time where available. A timing line or out-lap start is not an exact physical entry or exit timestamp. Stops labelled under a flag establish temporal association only.

A confirmed change needs consistent driver identity, one linked entry, consecutive exit, known compounds, a one-step stint increment and timing evidence. Same compound can mean a fresh set. Confirmation is operational, not independent proof of physical tyre identity. Missing date or incomplete timing weakens evidence. The date relative to entry-lap completion must lie between −10 seconds and the larger of 60 seconds or lane duration plus ten seconds. This is an audit tolerance, not a regulation. Duplicate same-lap records, unlinked records, conflicting identity, orphan exits and gaps remain visible. A zero service time with an unchanged stint is at most a possible drive-through. A terminal visit is distinct from a classified DNF. A set change spanning a suspension is inferred separately. Ambiguous evidence censors follow-up, never creates a new positive. Reuse of v1 origins also means the audit cannot recover starts or pit laps v1 omitted.

- **Source and event identification.** Spain car 22 lap 8 had a 299.95-second offset. The fit set loses that confirmation. Melbourne 2026 has ten conflicts, one unlinked record and 15 inferred entry-aligned visits. Canada has 33 inferred entry-aligned visits and one with no set evidence. Japan has 29 supported changes but the earlier unsafe car 30 timing remains unresolved. All three races remain outside scores. In the four primary races every recorded visit passed. B matches A, so reconstruction does not explain those misses.
- **Phase and model form.** The frozen age model missed 232 early positive windows and generated 235 late false alarms. Age alone cannot distinguish a forced short first stint from running to the finish. V2 includes completed laps, end-of-lap age, observed entry/exit pairs, previous stint length, distance, progress, age interaction, compound by phase, reciprocal remaining distance, complete six-lap blocks remaining, dry specification deficit and clipped recent pace trend. The opportunity count is a distance proxy. No phase is silenced. F still failed to alert early or late. Its early/middle/late ECE was .0944/.0797/.1027 versus .1865/.0818/.1184 for A.
- **Competitors.** V1 missed 237 early windows. E and F use pooled driver and team stop timing instead of raw identity, plus gaps, position, relative pace where available, recent field exits and a close-gap indicator with exits. Circuit and compound history enter C onward. Field exits do not identify the adjacent rival's strategy. No team intent or required-stop probability is inferred. E scored .1351 versus .1360 for v1 competitor, but detected six stops versus 25. At the original competitor threshold E detected 23 and issued 44 false alerts versus 25 and 63. No consistent advantage is established.
- **Evaluation.** Rolling F1 counts repeated alerts. Distinct scoring suppresses repeat alerts until expiration or a visit, truncates at scheduled finish, and excludes censored alerts from precision. At v1 age cutoff .175, F caught 77 with 188 false alerts versus 55 and 101. At competitor cutoff .25, F caught 23 with 42 false alerts. At its Baku cutoff .325, F caught eight with five false alerts. The large swing indicates poor threshold transfer. The conditional median timing MAE of 1.44 laps is computed even without an alert. The middle 50% interval averaged four laps wide and covered 68.6% of positives.

## Constraints

The configurable tables in irps/pit_events.py separate rule checks from forecasts. They cover the reviewed editions and ordinary full-distance finishes only.

- [FIA 2025 sporting regulations, issue 4, p. 38](https://www.fia.com/system/files/documents/fia_2025_formula_1_sporting_regulations_-_issue_4_-_2025-02-26.pdf#page=38) and [FIA 2026 Section B, issue 05, p. 57](https://api.fia.com/system/files/documents/fia_2026_f1_regulations_-_section_b_sporting_-_iss_05_-_2026-02-27.pdf#page=57) support the two dry specifications check unless intermediates or wets were used. The requirement to include a nominated race specification needs event nominations absent here. Zero deficit is not certification. Monaco 2025 additionally requires three sets, including in wet conditions. Stint count provides only a lower bound on outstanding sets. Monaco 2026 is withheld pending event-specific verification. No GP dry rule is projected onto sprints or other years.
- [Pirelli's Lusail 2025 prescription](https://press.pirelli.com/a-maximum-of-25-laps-per-tyre-set-in-qatar/) caps cumulative counted use at 25 laps per physical set across sessions, including neutralization. Grid, formation and post-finish running are excluded. At 57 scheduled laps even fresh starting tyres require at least two changes under ordinary conditions. The checker flags proposed use above the remaining allowance only with supplied counted usage. No per-set weekend ledger exists here, so race age is never substituted. The baseline missed coordinated Qatar stops, including the lap 32 cluster. The rule can reject infeasible assumptions but cannot locate a team's stop. F still missed all 224 positive Qatar windows.

## Announcement response

Ordinary six-step hazards and the deployment classifier have different origins and targets. Control messages normalize both VSC spellings. Track clearance, ending messages, red and restarts remain separate. At deployment take the last completed eligible lap no older than 150 seconds, refresh only race control and recent exit context, then ask whether a supported change occurs within two lap steps. Timing-line proxies within 15 seconds after the announcement are ambiguous and censored. This cannot tell whether a car had already committed to the pit lane.

The separate regularized logistic model uses F features with announcement state. Gross historical lane seconds per remaining lap is a cost proxy. Training contained 28 positives in 64 known SC examples across four deployments, but only one in 17 VSC examples from one deployment. Require five positives and two deployments per mode before emitting even a low-confidence response. Red returns unknown. No independent deployment calibration is claimed.

Three primary SC announcements yielded 57 origins, 53 known, 28 positive. Qatar had 17/19, China 9/14, Miami 2/20. Forecast mean .139 vs observed .528, Brier .3918, log loss 1.0836, ECE .3893. A fixed .5 alert caught none. By comparison a constant training SC rate of 28/64 scores .2574 Brier. Team counts range from McLaren 0/4 to Red Bull 4/4, too sparse to infer stable policy. Driver and constructor histories are in development.json and metrics.json. Only two positives appeared among the 148 ordinary current-SC windows. Neither was caught. The primary races had no usable VSC or red sample. The original test had five positives in 35 known VSC deployment cases, all withheld. Missing controls, timing resolution and highly correlated events limit interpretation.

## Experimental crossover

pit_v2.crossover retains the v1 conditional one-lap offset calculation. Supply comparable old and fresh pace, warm-up penalties, separate net pit costs and rejoin traffic, starting gap, race state, remaining distance and uncertainty. It returns scenario gap ranges plus the rival's first- and second-step probability masses and probability outside the pair. These are timing weights, never success probabilities. Require green conditions and three remaining laps. The earlier green in/out pair excess above neighboring two-lap medians was 24.14 s in Sakhir (30 pairs), 22.81 s in Shanghai (24) and 23.30 s in Suzuka (21). This proxy includes service, warm-up and traffic, so it must not be added unadjusted to separate warm-up and traffic costs. No measured counterfactual, validated fresh-tyre rejoin estimate or success claim.

## Reproduce

Use trusted local artifacts only. The historical database, pit-v1 benchmark and independent replay from the previous study are prerequisites. No network download occurs. From the repository root run

```powershell
python -m irps.pit_v2_eval
python -m irps.pit_v2_eval --evaluate
python -m unittest discover -s tests -v
```

The first command fits C–F and the deployment model. The second loads them without fitting, verifies source hashes, chronology and v1 baseline agreement and writes the audit. Generated files remain local under artifacts/pit-v2/. model.joblib includes the fitted pipelines, shrinkage history, thresholds, support and splits. development.json records feature columns and history. metrics.json includes model hash, horizon and subgroup diagnostics, calibration bins and threshold checks. events.json and deployments.json retain individual evidence. Use pit_v2.context on a completed prefix with a buffered cutoff and v1 snapshot x, then predict for ordinary timing or reaction at an announcement. Do not load untrusted joblib files.

**Next milestone.** Reconcile official entry, exit, physical-set and deployment times. Expand historical control coverage and validate trigger calibration and alert cost across multiple chronological validation races before a fresh locked test. Do not use these four races to tune the next cutoff.

## Results tables

A is frozen age, A_rival is frozen competitor. B and B_rival hold the models fixed with revised labels. C adds phase and pooled circuit/compound timing. D adds control and traffic to C. E adds competitor history and traffic to C. F combines both. Each horizon uses the six-step cutoff. Lower Brier, log loss, ECE and timing MAE are better. Timing and lead are in laps. Empty metrics are unavailable. Counts labelled insufficient are displayed for transparency.

### Original test at six laps

| Arm | Cutoff | Known | Coverage | Brier | Log-loss | ECE | Precision | Recall | F1 | MAE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 0.1750 | 2810 | 0.9062 | 0.1242 | 0.4027 | 0.0340 | 0.3105 | 0.7261 | 0.4350 | 1.4677 |
| A_rival | 0.2500 | 2810 | 0.9062 | 0.1259 | 0.4104 | 0.0094 | 0.3994 | 0.2962 | 0.3402 | 1.4833 |
| B | 0.1750 | 2810 | 0.9062 | 0.1242 | 0.4027 | 0.0340 | 0.3105 | 0.7261 | 0.4350 | 1.4677 |
| B_rival | 0.2500 | 2810 | 0.9062 | 0.1259 | 0.4104 | 0.0094 | 0.3994 | 0.2962 | 0.3402 | 1.4833 |
| C | 0.3750 | 2810 | 0.9062 | 0.1208 | 0.3945 | 0.0647 | 0.5800 | 0.0646 | 0.1162 | 1.4410 |
| D | 0.3500 | 2810 | 0.9062 | 0.1217 | 0.3983 | 0.0712 | 0.5000 | 0.0624 | 0.1109 | 1.4254 |
| E | 0.3750 | 2810 | 0.9062 | 0.1206 | 0.3944 | 0.0665 | 0.5652 | 0.0579 | 0.1051 | 1.4477 |
| F | 0.3250 | 2810 | 0.9062 | 0.1218 | 0.3988 | 0.0713 | 0.4524 | 0.0846 | 0.1426 | 1.4365 |

### Original test by distinct change

| Arm | Eligible | Hits | Missed | False | Censored | Precision | Recall | Median-lead |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 75 | 53 | 22 | 152 | 6 | 0.2585 | 0.7067 | 3 |
| A_rival | 75 | 28 | 47 | 52 | 2 | 0.3500 | 0.3733 | 4.0000 |
| B | 75 | 53 | 22 | 152 | 6 | 0.2585 | 0.7067 | 3 |
| B_rival | 75 | 28 | 47 | 52 | 2 | 0.3500 | 0.3733 | 4.0000 |
| C | 75 | 5 | 70 | 4 | 0 | 0.5556 | 0.0667 | 5 |
| D | 75 | 4 | 71 | 9 | 0 | 0.3077 | 0.0533 | 5.0000 |
| E | 75 | 4 | 71 | 4 | 0 | 0.5000 | 0.0533 | 4.5000 |
| F | 75 | 10 | 65 | 15 | 0 | 0.4000 | 0.1333 | 2.0000 |

### Independent comparison at six laps

| Arm | Cutoff | Known | Coverage | Brier | Log-loss | ECE | Precision | Recall | F1 | MAE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 0.1750 | 3426 | 0.8929 | 0.1329 | 0.4295 | 0.0679 | 0.3986 | 0.4569 | 0.4258 | 1.4732 |
| A_rival | 0.2500 | 3426 | 0.8929 | 0.1360 | 0.4323 | 0.0237 | 0.4143 | 0.2358 | 0.3005 | 1.4488 |
| B | 0.1750 | 3426 | 0.8929 | 0.1329 | 0.4295 | 0.0679 | 0.3986 | 0.4569 | 0.4258 | 1.4732 |
| B_rival | 0.2500 | 3426 | 0.8929 | 0.1360 | 0.4323 | 0.0237 | 0.4143 | 0.2358 | 0.3005 | 1.4488 |
| C | 0.3750 | 3426 | 0.8929 | 0.1348 | 0.4273 | 0.0383 | 0.8800 | 0.0358 | 0.0688 | 1.4472 |
| D | 0.3500 | 3426 | 0.8929 | 0.1349 | 0.4277 | 0.0487 | 0.7273 | 0.0390 | 0.0741 | 1.4211 |
| E | 0.3750 | 3426 | 0.8929 | 0.1351 | 0.4289 | 0.0324 | 0.7576 | 0.0407 | 0.0772 | 1.4488 |
| F | 0.3250 | 3426 | 0.8929 | 0.1353 | 0.4290 | 0.0423 | 0.6604 | 0.0569 | 0.1048 | 1.4407 |

### Independent comparison by distinct change

| Arm | Eligible | Hits | Missed | False | Censored | Precision | Recall | Median-lead |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 106 | 55 | 51 | 101 | 7 | 0.3526 | 0.5189 | 2 |
| A_rival | 106 | 25 | 81 | 63 | 3 | 0.2841 | 0.2358 | 2 |
| B | 106 | 55 | 51 | 101 | 7 | 0.3526 | 0.5189 | 2 |
| B_rival | 106 | 25 | 81 | 63 | 3 | 0.2841 | 0.2358 | 2 |
| C | 106 | 1 | 105 | 3 | 0 | 0.2500 | 0.0094 | 6 |
| D | 106 | 3 | 103 | 4 | 0 | 0.4286 | 0.0283 | 4 |
| E | 106 | 6 | 100 | 3 | 0 | 0.6667 | 0.0566 | 1.5000 |
| F | 106 | 8 | 98 | 5 | 0 | 0.6154 | 0.0755 | 2.5000 |

### Independent rolling horizons

| Arm/laps | Known | Positives | Coverage | Brier | Log-loss | ECE | Precision | Recall | F1 | MAE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A / 1 | 3806 | 106 | 0.9919 | 0.0266 | 0.1208 | 0.0108 | 0.3333 | 0.0094 | 0.0183 | 0.0000 |
| A / 2 | 3728 | 212 | 0.9716 | 0.0519 | 0.2056 | 0.0237 | 0.2069 | 0.0283 | 0.0498 | 0.5000 |
| A / 3 | 3650 | 318 | 0.9513 | 0.0757 | 0.2772 | 0.0341 | 0.2897 | 0.1321 | 0.1814 | 0.6667 |
| A / 4 | 3574 | 424 | 0.9315 | 0.0981 | 0.3404 | 0.0482 | 0.4273 | 0.3467 | 0.3828 | 0.9976 |
| A / 5 | 3498 | 528 | 0.9116 | 0.1185 | 0.3954 | 0.0594 | 0.3855 | 0.3920 | 0.3887 | 1.1951 |
| A / 6 | 3426 | 615 | 0.8929 | 0.1329 | 0.4295 | 0.0679 | 0.3986 | 0.4569 | 0.4258 | 1.4732 |
| A_rival / 1 | 3806 | 106 | 0.9919 | 0.0266 | 0.1196 | 0.0018 | -- | 0.0000 | 0.0000 | 0.0000 |
| A_rival / 2 | 3728 | 212 | 0.9716 | 0.0520 | 0.2036 | 0.0050 | -- | 0.0000 | 0.0000 | 0.4906 |
| A_rival / 3 | 3650 | 318 | 0.9513 | 0.0760 | 0.2743 | 0.0093 | 0.5000 | 0.0031 | 0.0063 | 0.6667 |
| A_rival / 4 | 3574 | 424 | 0.9315 | 0.0988 | 0.3367 | 0.0150 | 0.5000 | 0.0519 | 0.0940 | 0.9788 |
| A_rival / 5 | 3498 | 528 | 0.9116 | 0.1200 | 0.3925 | 0.0213 | 0.5157 | 0.1553 | 0.2387 | 1.1970 |
| A_rival / 6 | 3426 | 615 | 0.8929 | 0.1360 | 0.4323 | 0.0237 | 0.4143 | 0.2358 | 0.3005 | 1.4488 |
| C / 1 | 3806 | 106 | 0.9919 | 0.0265 | 0.1169 | 0.0027 | -- | 0.0000 | 0.0000 | 0.0000 |
| C / 2 | 3728 | 212 | 0.9716 | 0.0515 | 0.1987 | 0.0053 | -- | 0.0000 | 0.0000 | 0.4953 |
| C / 3 | 3650 | 318 | 0.9513 | 0.0751 | 0.2683 | 0.0080 | -- | 0.0000 | 0.0000 | 0.6667 |
| C / 4 | 3574 | 424 | 0.9315 | 0.0976 | 0.3306 | 0.0112 | -- | 0.0000 | 0.0000 | 0.9953 |
| C / 5 | 3498 | 528 | 0.9116 | 0.1186 | 0.3863 | 0.0147 | 1.0000 | 0.0019 | 0.0038 | 1.1970 |
| C / 6 | 3426 | 615 | 0.8929 | 0.1348 | 0.4273 | 0.0383 | 0.8800 | 0.0358 | 0.0688 | 1.4472 |
| D / 1 | 3806 | 106 | 0.9919 | 0.0265 | 0.1169 | 0.0025 | -- | 0.0000 | 0.0000 | 0.0000 |
| D / 2 | 3728 | 212 | 0.9716 | 0.0516 | 0.1990 | 0.0048 | -- | 0.0000 | 0.0000 | 0.4906 |
| D / 3 | 3650 | 318 | 0.9513 | 0.0752 | 0.2688 | 0.0074 | -- | 0.0000 | 0.0000 | 0.6667 |
| D / 4 | 3574 | 424 | 0.9315 | 0.0978 | 0.3312 | 0.0105 | -- | 0.0000 | 0.0000 | 0.9741 |
| D / 5 | 3498 | 528 | 0.9116 | 0.1188 | 0.3867 | 0.0139 | 1.0000 | 0.0019 | 0.0038 | 1.1970 |
| D / 6 | 3426 | 615 | 0.8929 | 0.1349 | 0.4277 | 0.0487 | 0.7273 | 0.0390 | 0.0741 | 1.4211 |
| E / 1 | 3806 | 106 | 0.9919 | 0.0265 | 0.1173 | 0.0026 | -- | 0.0000 | 0.0000 | 0.0000 |
| E / 2 | 3728 | 212 | 0.9716 | 0.0516 | 0.1997 | 0.0050 | -- | 0.0000 | 0.0000 | 0.4906 |
| E / 3 | 3650 | 318 | 0.9513 | 0.0754 | 0.2698 | 0.0076 | -- | 0.0000 | 0.0000 | 0.6667 |
| E / 4 | 3574 | 424 | 0.9315 | 0.0979 | 0.3324 | 0.0106 | -- | 0.0000 | 0.0000 | 0.9906 |
| E / 5 | 3498 | 528 | 0.9116 | 0.1189 | 0.3879 | 0.0140 | 1.0000 | 0.0019 | 0.0038 | 1.1970 |
| E / 6 | 3426 | 615 | 0.8929 | 0.1351 | 0.4289 | 0.0324 | 0.7576 | 0.0407 | 0.0772 | 1.4488 |
| F / 1 | 3806 | 106 | 0.9919 | 0.0265 | 0.1174 | 0.0027 | -- | 0.0000 | 0.0000 | 0.0000 |
| F / 2 | 3728 | 212 | 0.9716 | 0.0517 | 0.2000 | 0.0052 | -- | 0.0000 | 0.0000 | 0.5094 |
| F / 3 | 3650 | 318 | 0.9513 | 0.0755 | 0.2703 | 0.0079 | -- | 0.0000 | 0.0000 | 0.6667 |
| F / 4 | 3574 | 424 | 0.9315 | 0.0981 | 0.3329 | 0.0110 | -- | 0.0000 | 0.0000 | 0.9811 |
| F / 5 | 3498 | 528 | 0.9116 | 0.1191 | 0.3881 | 0.0145 | 0.8462 | 0.0208 | 0.0407 | 1.1970 |
| F / 6 | 3426 | 615 | 0.8929 | 0.1353 | 0.4290 | 0.0423 | 0.6604 | 0.0569 | 0.1048 | 1.4407 |

### F independent six-lap groups

| Group | Known | Positive | Hits | False | Missed | Brier | ECE | Precision | Recall | F1 | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| compound / MEDIUM | 1499 | 451 | 17 | 7 | 434 | 0.2116 | 0.1348 | 0.7083 | 0.0377 | 0.0716 | descriptive |
| compound / HARD | 1831 | 124 | 18 | 11 | 106 | 0.0651 | 0.0958 | 0.6207 | 0.1452 | 0.2353 | descriptive |
| compound / SOFT | 96 | 40 | 0 | 0 | 40 | 0.2821 | 0.2224 | -- | 0.0000 | 0.0000 | descriptive |
| compound / WET | 0 | 0 | -- | -- | -- | -- | -- | -- | -- | -- | insufficient |
| compound / INTERMEDIATE | 0 | 0 | -- | -- | -- | -- | -- | -- | -- | -- | insufficient |
| phase / early | 958 | 250 | 0 | 0 | 250 | 0.1996 | 0.0944 | -- | 0.0000 | 0.0000 | descriptive |
| phase / middle | 1729 | 347 | 35 | 18 | 312 | 0.1432 | 0.0797 | 0.6604 | 0.1009 | 0.1750 | descriptive |
| phase / late | 739 | 18 | 0 | 0 | 18 | 0.0333 | 0.1027 | -- | 0.0000 | 0.0000 | descriptive |
| condition / green | 3263 | 611 | 35 | 17 | 576 | 0.1402 | 0.0404 | 0.6731 | 0.0573 | 0.1056 | descriptive |
| condition / sc | 148 | 2 | 0 | 0 | 2 | 0.0265 | 0.1125 | -- | 0.0000 | 0.0000 | insufficient |
| condition / yellow | 15 | 2 | 0 | 1 | 2 | 0.1286 | 0.0849 | 0.0000 | 0.0000 | 0.0000 | insufficient |
| condition / vsc | 0 | 0 | -- | -- | -- | -- | -- | -- | -- | -- | insufficient |
| condition / red | 0 | 0 | -- | -- | -- | -- | -- | -- | -- | -- | insufficient |
| restart / ongoing | 3285 | 613 | 35 | 18 | 578 | 0.1391 | 0.0437 | 0.6604 | 0.0571 | 0.1051 | descriptive |
| restart / restart | 113 | 0 | 0 | 0 | 0 | 0.0373 | 0.1875 | -- | -- | 0.0000 | insufficient |
| restart / deployment | 28 | 2 | 0 | 0 | 2 | 0.0759 | 0.0990 | -- | 0.0000 | 0.0000 | insufficient |
| circuit / Lusail | 853 | 224 | 0 | 0 | 224 | 0.1926 | 0.1271 | -- | 0.0000 | 0.0000 | descriptive |
| circuit / Yas Marina Circuit | 962 | 161 | 11 | 5 | 150 | 0.1237 | 0.1247 | 0.6875 | 0.0683 | 0.1243 | descriptive |
| circuit / Shanghai | 762 | 108 | 7 | 6 | 101 | 0.1204 | 0.0444 | 0.5385 | 0.0648 | 0.1157 | descriptive |
| circuit / Miami | 849 | 122 | 17 | 7 | 105 | 0.1041 | 0.1075 | 0.7083 | 0.1393 | 0.2329 | descriptive |
| season / 2025 | 1815 | 385 | 11 | 5 | 374 | 0.1561 | 0.0582 | 0.6875 | 0.0286 | 0.0549 | descriptive |
| season / 2026 | 1611 | 230 | 24 | 13 | 206 | 0.1118 | 0.0524 | 0.6486 | 0.1043 | 0.1798 | descriptive |
| driver / VER | 179 | 27 | 0 | 0 | 27 | 0.1240 | 0.0268 | -- | 0.0000 | 0.0000 | descriptive |
| driver / NOR | 141 | 30 | 0 | 0 | 30 | 0.1481 | 0.1286 | -- | 0.0000 | 0.0000 | descriptive |
| driver / BOR | 142 | 23 | 4 | 0 | 19 | 0.1219 | 0.0411 | 1.0000 | 0.1739 | 0.2963 | descriptive |
| driver / HAD | 138 | 23 | 0 | 0 | 23 | 0.1312 | 0.0222 | -- | 0.0000 | 0.0000 | descriptive |
| driver / GAS | 138 | 29 | 0 | 0 | 29 | 0.1580 | 0.0703 | -- | 0.0000 | 0.0000 | descriptive |
| driver / ANT | 190 | 29 | 0 | 0 | 29 | 0.1193 | 0.0316 | -- | 0.0000 | 0.0000 | descriptive |
| driver / ALO | 171 | 29 | 6 | 7 | 23 | 0.1255 | 0.0496 | 0.4615 | 0.2069 | 0.2857 | descriptive |
| driver / LEC | 188 | 35 | 0 | 0 | 35 | 0.1415 | 0.0344 | -- | 0.0000 | 0.0000 | descriptive |
| driver / STR | 139 | 35 | 5 | 3 | 30 | 0.1843 | 0.0614 | 0.6250 | 0.1429 | 0.2326 | descriptive |
| driver / TSU | 95 | 17 | 0 | 0 | 17 | 0.1338 | 0.0189 | -- | 0.0000 | 0.0000 | descriptive |
| driver / ALB | 141 | 29 | 0 | 0 | 29 | 0.1472 | 0.1028 | -- | 0.0000 | 0.0000 | descriptive |
| driver / HUL | 93 | 17 | 2 | 0 | 15 | 0.1293 | 0.0770 | 1.0000 | 0.1176 | 0.2105 | descriptive |
| driver / LAW | 141 | 23 | 0 | 0 | 23 | 0.1307 | 0.0091 | -- | 0.0000 | 0.0000 | descriptive |
| driver / OCO | 184 | 36 | 3 | 0 | 33 | 0.1400 | 0.0521 | 1.0000 | 0.0833 | 0.1538 | descriptive |
| driver / COL | 185 | 35 | 3 | 0 | 32 | 0.1320 | 0.1551 | 1.0000 | 0.0857 | 0.1579 | descriptive |
| driver / HAM | 188 | 35 | 0 | 0 | 35 | 0.1397 | 0.0397 | -- | 0.0000 | 0.0000 | descriptive |
| driver / SAI | 189 | 29 | 0 | 0 | 29 | 0.1196 | 0.0496 | -- | 0.0000 | 0.0000 | descriptive |
| driver / RUS | 190 | 29 | 0 | 0 | 29 | 0.1234 | 0.0082 | -- | 0.0000 | 0.0000 | descriptive |
| driver / PIA | 143 | 24 | 6 | 2 | 18 | 0.1200 | 0.0584 | 0.7500 | 0.2500 | 0.3750 | descriptive |
| driver / BEA | 177 | 35 | 0 | 0 | 35 | 0.1562 | 0.0340 | -- | 0.0000 | 0.0000 | descriptive |
| driver / PER | 93 | 12 | 1 | 0 | 11 | 0.1017 | 0.0681 | 1.0000 | 0.0833 | 0.1538 | descriptive |
| driver / LIN | 93 | 12 | 5 | 6 | 7 | 0.0955 | 0.0809 | 0.4545 | 0.4167 | 0.4348 | descriptive |
| driver / BOT | 88 | 22 | 0 | 0 | 22 | 0.1958 | 0.0803 | -- | 0.0000 | 0.0000 | descriptive |
| team / Red Bull Racing | 320 | 50 | 0 | 0 | 50 | 0.1246 | 0.0137 | -- | 0.0000 | 0.0000 | descriptive |
| team / McLaren | 284 | 54 | 6 | 2 | 48 | 0.1340 | 0.0933 | 0.7500 | 0.1111 | 0.1935 | descriptive |
| team / Kick Sauber | 142 | 28 | 0 | 0 | 28 | 0.1490 | 0.0310 | -- | 0.0000 | 0.0000 | descriptive |
| team / Racing Bulls | 326 | 52 | 5 | 6 | 47 | 0.1241 | 0.0191 | 0.4545 | 0.0962 | 0.1587 | descriptive |
| team / Alpine | 323 | 64 | 3 | 0 | 61 | 0.1431 | 0.1189 | 1.0000 | 0.0469 | 0.0896 | descriptive |
| team / Mercedes | 380 | 58 | 0 | 0 | 58 | 0.1213 | 0.0199 | -- | 0.0000 | 0.0000 | descriptive |
| team / Aston Martin | 310 | 64 | 11 | 10 | 53 | 0.1519 | 0.0198 | 0.5238 | 0.1719 | 0.2588 | descriptive |
| team / Ferrari | 376 | 70 | 0 | 0 | 70 | 0.1406 | 0.0354 | -- | 0.0000 | 0.0000 | descriptive |
| team / Williams | 330 | 58 | 0 | 0 | 58 | 0.1314 | 0.0723 | -- | 0.0000 | 0.0000 | descriptive |
| team / Haas F1 Team | 361 | 71 | 3 | 0 | 68 | 0.1479 | 0.0345 | 1.0000 | 0.0423 | 0.0811 | descriptive |
| team / Cadillac | 181 | 34 | 1 | 0 | 33 | 0.1475 | 0.0172 | 1.0000 | 0.0294 | 0.0571 | descriptive |
| team / Audi | 93 | 12 | 6 | 0 | 6 | 0.0880 | 0.0979 | 1.0000 | 0.5000 | 0.6667 | descriptive |

### E independent six-lap groups

| Group | Known | Positive | Hits | False | Missed | Brier | ECE | Precision | Recall | F1 | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| compound / MEDIUM | 1499 | 451 | 8 | 3 | 443 | 0.2119 | 0.1332 | 0.7273 | 0.0177 | 0.0346 | descriptive |
| compound / HARD | 1831 | 124 | 17 | 5 | 107 | 0.0648 | 0.1005 | 0.7727 | 0.1371 | 0.2329 | descriptive |
| compound / SOFT | 96 | 40 | 0 | 0 | 40 | 0.2790 | 0.2190 | -- | 0.0000 | 0.0000 | descriptive |
| compound / WET | 0 | 0 | -- | -- | -- | -- | -- | -- | -- | -- | insufficient |
| compound / INTERMEDIATE | 0 | 0 | -- | -- | -- | -- | -- | -- | -- | -- | insufficient |
| phase / early | 958 | 250 | 0 | 0 | 250 | 0.2016 | 0.0864 | -- | 0.0000 | 0.0000 | descriptive |
| phase / middle | 1729 | 347 | 25 | 8 | 322 | 0.1420 | 0.0682 | 0.7576 | 0.0720 | 0.1316 | descriptive |
| phase / late | 739 | 18 | 0 | 0 | 18 | 0.0330 | 0.1000 | -- | 0.0000 | 0.0000 | descriptive |
| condition / green | 3263 | 611 | 25 | 8 | 586 | 0.1394 | 0.0325 | 0.7576 | 0.0409 | 0.0776 | descriptive |
| condition / sc | 148 | 2 | 0 | 0 | 2 | 0.0436 | 0.1715 | -- | 0.0000 | 0.0000 | insufficient |
| condition / yellow | 15 | 2 | 0 | 0 | 2 | 0.1227 | 0.0577 | -- | 0.0000 | 0.0000 | insufficient |
| condition / vsc | 0 | 0 | -- | -- | -- | -- | -- | -- | -- | -- | insufficient |
| condition / red | 0 | 0 | -- | -- | -- | -- | -- | -- | -- | -- | insufficient |
| restart / ongoing | 3285 | 613 | 25 | 8 | 588 | 0.1392 | 0.0341 | 0.7576 | 0.0408 | 0.0774 | descriptive |
| restart / restart | 113 | 0 | 0 | 0 | 0 | 0.0309 | 0.1694 | -- | -- | 0.0000 | insufficient |
| restart / deployment | 28 | 2 | 0 | 0 | 2 | 0.0837 | 0.1309 | -- | 0.0000 | 0.0000 | insufficient |
| circuit / Lusail | 853 | 224 | 0 | 0 | 224 | 0.1927 | 0.1329 | -- | 0.0000 | 0.0000 | descriptive |
| circuit / Yas Marina Circuit | 962 | 161 | 11 | 2 | 150 | 0.1228 | 0.1140 | 0.8462 | 0.0683 | 0.1264 | descriptive |
| circuit / Shanghai | 762 | 108 | 6 | 3 | 102 | 0.1209 | 0.0525 | 0.6667 | 0.0556 | 0.1026 | descriptive |
| circuit / Miami | 849 | 122 | 8 | 3 | 114 | 0.1041 | 0.0966 | 0.7273 | 0.0656 | 0.1203 | descriptive |
| season / 2025 | 1815 | 385 | 11 | 2 | 374 | 0.1557 | 0.0612 | 0.8462 | 0.0286 | 0.0553 | descriptive |
| season / 2026 | 1611 | 230 | 14 | 6 | 216 | 0.1120 | 0.0451 | 0.7000 | 0.0609 | 0.1120 | descriptive |
| driver / VER | 179 | 27 | 0 | 0 | 27 | 0.1248 | 0.0233 | -- | 0.0000 | 0.0000 | descriptive |
| driver / NOR | 141 | 30 | 0 | 0 | 30 | 0.1476 | 0.1216 | -- | 0.0000 | 0.0000 | descriptive |
| driver / BOR | 142 | 23 | 0 | 0 | 23 | 0.1214 | 0.0310 | -- | 0.0000 | 0.0000 | descriptive |
| driver / HAD | 138 | 23 | 0 | 0 | 23 | 0.1300 | 0.0262 | -- | 0.0000 | 0.0000 | descriptive |
| driver / GAS | 138 | 29 | 0 | 0 | 29 | 0.1576 | 0.0596 | -- | 0.0000 | 0.0000 | descriptive |
| driver / ANT | 190 | 29 | 0 | 0 | 29 | 0.1192 | 0.0280 | -- | 0.0000 | 0.0000 | descriptive |
| driver / ALO | 171 | 29 | 6 | 3 | 23 | 0.1256 | 0.0444 | 0.6667 | 0.2069 | 0.3158 | descriptive |
| driver / LEC | 188 | 35 | 0 | 0 | 35 | 0.1414 | 0.0355 | -- | 0.0000 | 0.0000 | descriptive |
| driver / STR | 139 | 35 | 5 | 2 | 30 | 0.1847 | 0.0634 | 0.7143 | 0.1429 | 0.2381 | descriptive |
| driver / TSU | 95 | 17 | 0 | 0 | 17 | 0.1334 | 0.0211 | -- | 0.0000 | 0.0000 | descriptive |
| driver / ALB | 141 | 29 | 0 | 0 | 29 | 0.1456 | 0.0921 | -- | 0.0000 | 0.0000 | descriptive |
| driver / HUL | 93 | 17 | 1 | 0 | 16 | 0.1292 | 0.0427 | 1.0000 | 0.0588 | 0.1111 | descriptive |
| driver / LAW | 141 | 23 | 0 | 0 | 23 | 0.1314 | 0.0159 | -- | 0.0000 | 0.0000 | descriptive |
| driver / OCO | 184 | 36 | 1 | 0 | 35 | 0.1392 | 0.0352 | 1.0000 | 0.0278 | 0.0541 | descriptive |
| driver / COL | 185 | 35 | 1 | 0 | 34 | 0.1309 | 0.1353 | 1.0000 | 0.0286 | 0.0556 | descriptive |
| driver / HAM | 188 | 35 | 0 | 0 | 35 | 0.1390 | 0.0491 | -- | 0.0000 | 0.0000 | descriptive |
| driver / SAI | 189 | 29 | 0 | 0 | 29 | 0.1199 | 0.0330 | -- | 0.0000 | 0.0000 | descriptive |
| driver / RUS | 190 | 29 | 0 | 0 | 29 | 0.1234 | 0.0049 | -- | 0.0000 | 0.0000 | descriptive |
| driver / PIA | 143 | 24 | 6 | 0 | 18 | 0.1198 | 0.0477 | 1.0000 | 0.2500 | 0.4000 | descriptive |
| driver / BEA | 177 | 35 | 0 | 0 | 35 | 0.1577 | 0.0344 | -- | 0.0000 | 0.0000 | descriptive |
| driver / PER | 93 | 12 | 0 | 0 | 12 | 0.1016 | 0.0466 | -- | 0.0000 | 0.0000 | descriptive |
| driver / LIN | 93 | 12 | 5 | 3 | 7 | 0.0960 | 0.1115 | 0.6250 | 0.4167 | 0.5000 | descriptive |
| driver / BOT | 88 | 22 | 0 | 0 | 22 | 0.1971 | 0.0782 | -- | 0.0000 | 0.0000 | descriptive |
| team / Red Bull Racing | 320 | 50 | 0 | 0 | 50 | 0.1245 | 0.0084 | -- | 0.0000 | 0.0000 | descriptive |
| team / McLaren | 284 | 54 | 6 | 0 | 48 | 0.1336 | 0.0844 | 1.0000 | 0.1111 | 0.2000 | descriptive |
| team / Kick Sauber | 142 | 28 | 0 | 0 | 28 | 0.1481 | 0.0338 | -- | 0.0000 | 0.0000 | descriptive |
| team / Racing Bulls | 326 | 52 | 5 | 3 | 47 | 0.1244 | 0.0150 | 0.6250 | 0.0962 | 0.1667 | descriptive |
| team / Alpine | 323 | 64 | 1 | 0 | 63 | 0.1423 | 0.1030 | 1.0000 | 0.0156 | 0.0308 | descriptive |
| team / Mercedes | 380 | 58 | 0 | 0 | 58 | 0.1213 | 0.0164 | -- | 0.0000 | 0.0000 | descriptive |
| team / Aston Martin | 310 | 64 | 11 | 5 | 53 | 0.1521 | 0.0205 | 0.6875 | 0.1719 | 0.2750 | descriptive |
| team / Ferrari | 376 | 70 | 0 | 0 | 70 | 0.1402 | 0.0413 | -- | 0.0000 | 0.0000 | descriptive |
| team / Williams | 330 | 58 | 0 | 0 | 58 | 0.1309 | 0.0582 | -- | 0.0000 | 0.0000 | descriptive |
| team / Haas F1 Team | 361 | 71 | 1 | 0 | 70 | 0.1483 | 0.0348 | 1.0000 | 0.0141 | 0.0278 | descriptive |
| team / Cadillac | 181 | 34 | 0 | 0 | 34 | 0.1480 | 0.0140 | -- | 0.0000 | 0.0000 | descriptive |
| team / Audi | 93 | 12 | 1 | 0 | 11 | 0.0885 | 0.0718 | 1.0000 | 0.0833 | 0.1538 | descriptive |
