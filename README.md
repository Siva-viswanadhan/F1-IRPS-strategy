# F1 Intelligent Race Strategy and Prediction System

Historical data engine for race analysis. The first working release imports [OpenF1](https://openf1.org/docs/) session data into SQLite and exports typed lap records to Parquet. The [pace experiment](PACE.md) fits and evaluates next-valid-lap forecasts in historical replay. Strategy advice remains out of scope.

## Run from the repository root

Use a Python environment with the dependencies below. Local verification used Python 3.9.0 on Windows. The commands work in a VS Code terminal.

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m irps --year 2024
python -m irps --sessions 9472 --include stints pit weather race_control session_result position intervals
python -m irps --sessions 9472
```

Season discovery lists session IDs, UTC starts as supplied, locations and session names. Pass space-separated IDs for sequential backfills. Each session commits separately. A failure stops the batch. Rerun to reuse cached responses. Add --refresh to request new data, or --data PATH to isolate an experiment. Run one writer per data directory.

## Data contract

- **Raw** — data/raw contains response bytes by SHA-256 and the latest retrieval metadata per query. HTTP timeouts, bounded retries, rate-limit backoff and a 16 MiB response cap apply. Empty feeds fail explicitly. Choose only feeds available for the session.
- **Database** — data/processed/history.sqlite3 contains laps keyed by session, driver number and lap. Sources records URLs, retrieval times, hashes and counts. Observations holds distinct supporting records as JSON. Previously included feeds remain enabled on subsequent imports.
- **Analytics** — data/processed/laps-9472.parquet is the Bahrain example. Durations use seconds. Timestamps are UTC strings. Tyre age counts laps before this lap, derived from initial age plus distance through the stint. Missing inputs remain null. Pit entry is inferred from the reported pit lap. Lane duration is neither stationary time nor net loss.
- **Recovery** — SQLite is authoritative. If Parquet replacement fails after database commit, close readers and rerun. Invalid cached source records may require --refresh. Generated data stays local.
- **Scope** — Historical joins use final records and may contain corrections. Do not use them as live features. Availability timestamps, feed-specific validation beyond core timing and identity checks, and completeness checks against official classifications remain open.

## Verified example

Bahrain 2024, session 9472. The local snapshot contains 20 drivers, 1,129 laps, 63 stints and 43 pit visits. All lap times are present. The 1,127 complete sector sums agree with lap times to the nearest microsecond. Two laps lack full splits. Car 11 stopped on laps 12 and 36, consistent with the [FIA summary](https://www.fia.com/sites/default/files/2024_01_brn_f1_r0_timing_racepitstopsummary_v01.pdf). The providers report different duration precision. No values were substituted.

The cached reimport reproduced all SQLite rows in Parquet. The pace study extends coverage to the first ten races of 2024. Official classification reconciliation remains open.

[Active engineering instructions](DEVELOPMENT.md) · [System specification](SPECIFICATION.md) · [Historical curriculum](ROADMAP.md) · [Pit timing example](01-race-decisions.md)

## System design

Pre-race starts from a frozen snapshot at a declared cutoff. Live mode advances the same state through timestamped observations. Historical replay will exercise both paths. Store occurrence time and first availability separately. A corrected result published later cannot enter an earlier snapshot.

1. Validate source, units, event identity, completeness and freshness. Preserve originals and revisions.
2. Estimate current state and predict distributions of future pace, degradation, competitor behaviour and disruptions. Record model version and applicable conditions.
3. Filter candidate plans against the dated rule set, known tyre inventory and operational constraints. Flag unknown feasibility.
4. Simulate each feasible plan from the same snapshot under matched scenario draws. Track elapsed time, order, tyre history and retirements.
5. Optimize for an explicit objective. Keep time, position, victory probability and downside visible separately. Report when plausible assumptions reverse the ranking.
6. Show the strategist the timestamp, alternatives, evidence, uncertainty, invalidation conditions and changes since the previous decision. Withhold advice when essential inputs are missing or stale.

Each data field carries its source, unit, timestamp, transformation and evidence class. Use public observation, derived quantity, engineering estimate, ML prediction or unavailable. Keep hypothetical examples separate from observations. Public timing cannot identify exact tyre wear, fuel load or team intent.

## Evidence required for release

Compare with simple baselines on later, untouched races. Publish per-event errors and uncertainty, including failures. Check observed strategies before exploring alternatives. A replay can check actual outcomes. It cannot reveal the true outcome of a strategy never run. Require replay and shadow operation before any live advisory use.

## Project history

Browse the [commit history](https://github.com/Siva-viswanadhan/F1-IRPS-strategy/commits/main/) to see what changed. Select a commit to see the exact edits. Open any file on GitHub and choose **History** to follow that file alone.

A commit saves a local snapshot. A push sends saved commits to GitHub. Unsaved edits and ignored files stay out of that history.

To check your local copy in PowerShell from the project folder, run these read-only commands.

```powershell
git status -sb
git log --oneline -10
```

The first command lists pending changes and branch status. The second shows the ten most recent commits, newest first.

## Context-aware pace experiments

See [Pace v2](PACE_V2.md) for replay instructions, input availability and the two-season comparison, and [v1 error analysis](PACE_ERRORS.md) for the original failure cases.

## Tyre intelligence

[Tyre v1](TYRE.md) estimates short-horizon competitive pace loss from observed stints. The experimental threshold-crossing estimates have limited coverage and are unsuitable for pit decisions.

[Tyre v2](TYRE_V2.md) estimates the chance of a competitive pace-loss crossing over one to six laps. It records early stops and interruptions as censored observations and reports forecast coverage.

The [frozen tyre evaluation](TYRE_V2.md#evaluate-later-races-with-the-frozen-model) scores later races without refitting and reports race-level uncertainty. The seven-race check scored 1,661 dry observations. Wet conditions remain unvalidated.

## Pit window and competitor forecasts

[Pit v1](PIT.md) estimates the chance and conditional timing of a tyre-change visit. Its separate undercut and overcut calculations require explicit scenario assumptions. These experimental outputs do not select a strategy.

[Frozen pit evaluation](PIT.md#frozen-evaluation-and-distinct-stops) reports calibration by race and subgroup alongside distinct tyre-change alerts. The [independent validation](PIT_INDEPENDENT_VALIDATION.md) covers seven later events. Four passed the strict event and timing checks. Low distinct-stop recall and frequent false alerts limit simulation use.

[Pit v2](PIT_V2.md) audits event evidence and race rules, compares phase and competitor forecasts, and evaluates safety-car responses at deployment. The combined model detected 8 of 106 eligible changes at its validation cutoff. Keep v1 as the benchmark. Both remain experimental.

[Pit v3](PIT_V3.md) audits 38 races and tests frozen forecasts and validation-only calibration on four new 2026 races. At their original cutoffs v1 detected 72 of 180 eligible stops and v2 detected 15. No adjusted policy transferred reliably. Keep both benchmarks experimental.
