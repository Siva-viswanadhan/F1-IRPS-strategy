# V1 error investigation | Canada and Spain 2024

The saved v1 bundle reproduced all nine test summaries before development. The same series() filter and ordered observations feed every regressor. No arm removes difficult labels. Both races have 42 three-lap horizons. Pit in and out laps are excluded as targets, but forecasts spanning those stops remain. All reported times are seconds. Recorded sector sums where available showed no discrepancies above 10 ms across these ten races. No indication of a seconds versus milliseconds mix was found. Timing and missing sector issues remain possible.

## Distribution of predicted minus actual time

| Circuit | N | MAE | Bias | RMSE | Median absolute | P95 absolute | P99 absolute | Absolute over 10 s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Montreal | 1,143 | 5.106 | +.357 | 10.791 | 1.418 | 29.054 | 43.359 | 174 |
| Barcelona | 1,186 | .509 | -.004 | .827 | .280 | 1.892 | 2.820 | 0 |

Montreal control records show deployments at 18:40:26 and 19:23:59 UTC with track clear at 18:49:05 and 19:33:06. Of the 174 extreme errors, 112 overlap SC, 60 are inferred green and two yellow. Twenty span stops. On lap 55 VER took 130.789 s and the median forecast was 52.88 s too fast. By lap 59 VER took 78.361 s and the median was 45.63 s too slow. The median lags sharp slowdowns and restarts. Barcelona's largest miss was ALB on lap 58 at approximately -9.41 s.

SC labels had -17.23 s bias and 18.58 s MAE across 141 examples. Green labels had +1.35 s bias and 1.75 s MAE. Rain indicated at cutoff coincided with 4.06 s MAE over 323 samples versus 2.56 s elsewhere. Event overlap, transitions, weather and circuit differ together. These summaries cannot establish weather as the cause. No VSC or red target overlap was identified on the test races. The original eligibility filter excludes some interrupted observations including long Suzuka pit-out laps. Raw records remain available.

## Other slices

- Horizon one had 2.58 s MAE across 2,245 samples. Horizon three had 7.71 s across 84. The next-valid-lap definition deliberately includes uncertain gaps over stops.
- Target laps through 15, 16–40 and later had 1.22, 2.99 and 3.37 s MAE. Extreme counts peaked on lap 30 (18). The second cluster covered laps 53–60.
- Origin tyre ages 0–9, 10–19 and 20+ had 3.24, 2.30 and 2.70 s MAE. Origin stints 1–5 scored 2.06, 2.95, 2.82, 4.99 and 8.94 s. Only 14 samples came from stint 5.
- Target compounds scored .47 soft, 2.16 hard, 3.27 medium, 4.05 intermediate and 1.14 wet. Wet had just 13 samples.
- Driver MAE ranged from SAR 1.26 to VER 3.65. Constructor MAE ranged from Ferrari 1.51 to McLaren 3.63. Event exposure and retirement patterns confound those comparisons.
- The full per-driver, constructor, lap, age, stint and condition distributions are under errors in artifacts/pace-v2/metrics.json. Signed extremes are under extremes. Condition labels are retrospective and never part of the input matrix.

The controlled comparison in [PACE_V2.md](PACE_V2.md) supports event context as a useful input for this benchmark. The small number of events, changing forecast horizons and transfer failures limit any broader conclusion.
