# 01 | Should we stop one lap earlier?

## 1. The decision

Imagine following another car. You can stop first and try to use fresher tyres to pass while the other car makes its stop. That attempt is an **undercut**. Staying out longer to gain time while a rival struggles on cold tyres or in traffic is an **overcut**. Either can fail.

## 2. What matters at the pit wall

A strategist needs the expected order after both cars have stopped. A performance engineer needs to estimate the pace each can actually achieve. A fast fresh tyre offers little immediate benefit behind a slower car on a section where passing is difficult.

A stint is a continuous run on a tyre set. The in-lap leads into the pits and the out-lap takes the car back onto the circuit. A gap to the leader and an interval to the car ahead answer different questions. If two cars cross the same line on the same lap 8.2 and 9.6 seconds behind the leader, the trailing car needs to recover 1.4 seconds to draw level.

## 3. Define the clock before doing arithmetic

Stationary service time covers the stopped car. Pit-lane transit also includes moving through the lane. Net pit loss compares elapsed time on the stopping route with estimated elapsed time on the normal route between common reference points. Choose endpoints upstream of entry and downstream of exit. Include braking and acceleration consistently. A wider window may include tyre warm-up. Document that choice so it is counted once.

The normal-route time for the same car at that instant is unobserved. Estimate it from comparable laps or cars, allowing for pace, traffic and track status. Even perfect timing of the stop leaves uncertainty in that comparison.

## 4. A two-car calculation

Use a common start line before either stop and an end line after both stops, with equal distance completed. Call the trailing car A and the leader of this pair B. Let g be the initial interval. Let T_A and T_B be their respective elapsed times over the window.

    final interval = g + T_A - T_B

This follows by subtracting B's arrival time from A's. A negative result puts A ahead. A zero result gives no margin. For a simplified decomposition, define gain as B's non-stop baseline time minus A's, including the different tyre phases. Define extra loss as A's net pit loss minus B's. Keep traffic separate only if excluded elsewhere.

    final interval = g - gain + extra loss + extra traffic delay for A

## 5. Worked scenario | hypothetical seconds

A starts 1.4 s behind. Its earlier tyre change saves 2.0 s over the comparison window. A loses 21.4 s to its stop and B loses 21.1 s. Assume no other differences.

    1.4 - 2.0 + (21.4 - 21.1) = -0.3 s

A projects to emerge 0.3 s ahead. Add 0.8 s of rejoin traffic and A ends up 0.5 s behind. Break-even traffic delay is 0.3 s. This is a sensitivity threshold. There is no probability attached without evidence about the distribution of delay.

## 6. Read a real timing record

In the [FIA Bahrain 2024 race pit stop summary](https://www.fia.com/sites/default/files/2024_01_brn_f1_r0_timing_racepitstopsummary_v01.pdf), check car 11, Sergio Perez.

| Evidence | Value | Classification |
|---|---|---|
| Stop laps and reported durations | Lap 12, 24.516 s and lap 36, 24.563 s | Public timing record |
| Difference between reported durations | Second longer by 0.047 s | Derived |
| Laps between stop labels | 36 minus 12 gives 24 | Derived |
| Net time lost versus staying on track | Needs a matched baseline and timing boundaries | Engineering estimate pending |
| Future stop forecast at lap 11 | No fitted model | ML prediction unavailable |
| Exact fuel load and physical tyre wear | Absent from this record | Unavailable |

Check the sum against the published cumulative 49.079 s. The arithmetic reconciles. It cannot tell us whether the second crew service was slower, whether the tyres had reached a performance threshold, or whether lap 12 was optimal. The lap 36 row is future information at lap 11.

## 7. Check feasibility first

For this historical exercise use [FIA 2024 Sporting Regulations, Issue 5, 28 February, pp. 36–37, item l](https://api.fia.com/sites/default/files/fia_2024_formula_1_sporting_regulations_-_issue_5_-_2024-02-28.pdf#page=36). A driver who used neither intermediates nor wets during the race had to run two or more distinct dry specifications, including a designated mandatory race specification. The rule separately addresses a suspended race that cannot restart. Check that provision before assessing noncompliance.

Two stops alone do not establish compliance. Obtain tyre-use records and event nominations. For another event verify the applicable issue, amendments and event instructions before reusing any constraint.

## 8. Present the decision

Suggested briefing for the hypothetical case, assuming B stops next lap and both plans are feasible:

> If we stop first, we project a 0.3 s lead after both stops in clean air. More than 0.3 s of extra traffic erases it. Check the projected rejoin gap before committing. Recalculate if B stays out or track status changes.

This comparison only measures local position. An earlier stop also lengthens the following stint if the next stop is fixed. Winning this exchange could cost time later.

## 9. How this becomes software

First record a timestamped snapshot of intervals, tyre histories, usable sets, track status and projected traffic. Prediction supplies plausible lap times and rival responses. Simulation advances both cars for each response. Optimization compares legal actions through the finish. Record the range of outcomes and any assumption that changes the preferred action. Test equal times, reversed loss differences and missing inputs by hand first.

## 10. Independent exercise

Use invented practice inputs. A trails by 1.1 s. The early stop gains 1.8 s in tyre pace. A's net loss is 22.0 s and B's is 21.6 s. Compare clean air with 0.6 s extra traffic. Then suppose cold tyres reduce the gain to 1.2 s.

1. Calculate all four signed intervals and the original break-even delay.
2. Explain why the Bahrain stop summary cannot supply the two net losses.
3. State which additional observations would help and what remains unknowable.
4. Write a two-sentence briefing conditional on B stopping next lap. Identify one reason to revisit it.

## 11. Readiness check

You should be able to derive the sign convention, separate service time from net loss, identify a future-data leak, check the historical tyre constraint and explain why a local pass does not establish the best race strategy.

## 12. Deliverable

Save a decision sheet with the decision lap, information cutoff, objective, evidence classes, rule source, rival assumption, four calculations, reversal threshold, missing evidence and briefing. Review it before the next lesson.

<details>
<summary>Check your arithmetic after attempting the exercise</summary>

At 1.8 s gain, A is 0.3 s ahead in clean air and 0.3 s behind with traffic. Break-even delay is 0.3 s. At 1.2 s gain, A is 0.3 s behind even in clean air and 0.9 s behind with traffic. A negative break-even delay means A would need another advantage.

</details>
