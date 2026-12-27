# F1-IRPS

F1 Intelligent Race Strategy and Prediction System

Read the [original specification](SPECIFICATION.md), [18-phase plan](ROADMAP.md) and [first engineering lesson](01-race-decisions.md).

## Project record

Phase 1 is open. Lesson 1 covers decision timing and pit loss. Next, review the learner's decision sheet, then work through weekend formats, grid formation and classification. No software, fitted models, live feeds or validated recommendations yet.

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
