"""Build auditable pit records, evaluate frozen models and replay driver prefixes."""

import argparse
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from statistics import median

import joblib
import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .context import Context, FEEDS, stamp
from .pace_data import dataset, valid
from .pace_v2 import KEYS
from .pit import H, VERSION, bounds, curves, event, follow, inputs, predict, snapshot
from .tyre_data import decorate, issue
from .tyre_life import km
from .tyre_life_eval import calibration

DISTANCE = {10014: 57, 9971: 66, 9947: 52, 9928: 70, 9920: 72, 9912: 53, 9904: 51,
            9896: 62, 9869: 71, 9858: 50}
ARMS = ("baseline", "age", "context", "life", "competitor")
OUT = Path("artifacts/pit-v1")


def priors(db):
    """Freeze driver and team stop-lap medians from earlier events only."""
    result = {}
    for col in ("driver", "team"):
        groups = defaultdict(list)
        for r in db.execute("SELECT * FROM laps WHERE pit_in=1"):
            if r["session_key"] in KEYS and r[col]:
                groups[r[col]].append(r["lap_number"])
        result[col] = {k: median(v) for k, v in groups.items() if len(v) >= 3}
    return result


def read(db, key, name):
    return [json.loads(r[0]) for r in db.execute(
        "SELECT payload FROM observations WHERE session_key=? AND endpoint=?", (key, name))]


def collect(path, life, *, distances=None, history=None, exclude_cars=None):
    """Construct origin-only predictors and separate retrospective visit records."""
    if exclude_cars and distances is None:
        raise ValueError("Exclusions are for diagnostic holdouts only")
    if distances is None:
        distances = DISTANCE
        races = dataset(path, list(distances))
        if [r["key"] for r in races] != list(distances):
            raise ValueError("Check session chronology")
    else:
        if history is None or not distances or set(distances).intersection([*KEYS, *DISTANCE]):
            raise ValueError("Require frozen history and unseen sessions")
        anchors = list(DISTANCE)[-2:]
        ordered = dataset(path, anchors + list(distances))
        if [r["key"] for r in ordered[:2]] != anchors:
            raise ValueError("Evaluation must follow the final pit test race")
        races = ordered[2:]
    return _collect_races(path, life, distances, history, races, exclude_cars)


def _collect_races(path, life, distances, history, races, exclude_cars=None):
    """Shared replay after the caller validates its own chronological protocol."""
    visits, samples, replay, audit = [], [], [], {}
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        if history is None:
            history = priors(db)
        for race in races:
            k = race["key"]
            distance = distances[k]
            rows = [dict(r, season=int(race["start"][:4]), circuit=race["circuit"]) for r in db.execute(
                "SELECT * FROM laps WHERE session_key=? ORDER BY driver_number,lap_number", (k,))]
            groups = defaultdict(list)
            omit = (exclude_cars or {}).get(k, ())
            rows = [r for r in rows if r["driver_number"] not in omit]
            feeds = {f: [r for r in read(db, k, f) if f not in ("position", "intervals")
                         or r["driver_number"] not in omit] for f in FEEDS}
            if not all(feeds.values()):
                raise ValueError(f"Incomplete context for {k}")
            ctx = Context(k, feeds, [r for r in rows if valid(r)], buffer=15)
            pits = {(r["driver_number"], r["lap_number"]): r for r in read(db, k, "pit")}
            results = {r["driver_number"]: r for r in read(db, k, "session_result")}
            for r in rows:
                stream = groups[r["driver_number"]]
                r["warning"] = issue(r, stream[-1] if stream else None)
                r["phase"] = "early" if r["lap_number"] <= 15 else "middle" if r["lap_number"] <= 40 else "late"
                stream.append(r)
            decorate(rows, ctx)
            replay.extend(rows)
            rejected, outcomes, quality = Counter(), Counter(), Counter()
            for car, stream in groups.items():
                result = results.get(car, {})
                end = "retirement" if result.get("dnf") else (
                    "session_end" if result.get("number_of_laps") == stream[-1]["lap_number"] else "data_end")
                for i, r in enumerate(stream):
                    start = stamp(r["start_utc"])
                    r["red"] = bool(start and "red" in ctx.control.overlap(
                        start, r.get("context_cutoff") or start+(r["lap_s"] or 0)))
                for i, r in enumerate(stream):
                    lap = r["lap_number"]
                    if r["pit_in"]:
                        kind = event(stream, i)
                        after = stream[i+1] if i+1 < len(stream) else {}
                        raw = pits[car, lap]
                        quality[kind] += 1
                        visits.append(dict(session=k, circuit=race["circuit"], car=car, lap=lap,
                                           kind=kind, compound=r["compound"], stint=r["stint"],
                                           date=raw["date"], lane_s=r["lane_s"],
                                           service_s=raw.get("stop_duration"),
                                           next_compound=after.get("compound"), next_stint=after.get("stint"),
                                           out_lap_s=after.get("lap_s")))
                    if not valid(r) or lap >= distance:
                        rejected["invalid_pit_or_finish"] += 1
                        continue
                    if i+1 < len(stream):
                        next_start = stamp(stream[i+1]["start_utc"])
                        if next_start and r.get("context_cutoff", 0) >= next_start:
                            raise ValueError(f"Unsafe timestamp {k}/{car}/{lap}")
                    try:
                        state = snapshot(stream[:i+1], distance, life, history)
                    except ValueError as exc:
                        rejected[str(exc)] += 1
                        continue
                    n, reason = follow(stream, i, end)
                    outcomes[reason] += 1
                    samples.append(dict(state, session=k, car=car, lap=lap, circuit=race["circuit"],
                                        n=n, event=reason == "change", reason=reason,
                                        availability="available" if "life_p" in state["x"] else "missing"))
            audit[k] = dict(laps=len(rows), visits=quality, rejected=rejected, outcomes=outcomes,
                            raw_visits=len(pits), sources=race["hashes"], start=race["start"])
            print(k, quality, outcomes, flush=True, file=sys.stderr)
    return history, samples, visits, replay, audit


def fit(rows, arm):
    """Fit conditional stop hazards from observed steps, including partial follow-up."""
    if arm == "baseline":
        return km(rows)
    X, y = [], []
    for r in rows:
        for step in range(1, r["n"]+1):
            X.append(inputs(r["x"], step, arm))
            y.append(int(r["event"] and step == r["n"]))
    return make_pipeline(DictVectorizer(sparse=False), StandardScaler(),
                         LogisticRegression(C=.05, max_iter=500, random_state=42)).fit(X, y)


def calibrate(raw, rows, arm):
    """Fit a sigmoid to conditional hazards using disjoint calibration races."""
    if arm == "baseline":
        return raw
    steps = [(r, i) for r in rows for i in range(1, r["n"]+1)]
    matrix = [inputs(r["x"], i, arm) for r, i in steps]
    y = [int(r["event"] and i == r["n"]) for r, i in steps]
    logits = raw.decision_function(matrix).reshape(-1, 1)
    return raw, LogisticRegression(random_state=42).fit(logits, y)


def metrics(rows, pred, cutoff, horizon=H):
    known = [(r, p[:horizon]) for r, p in zip(rows, pred) if r["event"] or r["n"] >= horizon]
    if not known:
        return dict(n=0, censored=len(rows))
    y = np.array([int(r["event"] and r["n"] <= horizon) for r, _ in known])
    p = np.array([c[-1] for _, c in known])
    alert = p >= cutoff
    tp, fp, fn = int(y[alert].sum()), int((1-y[alert]).sum()), int(y[~alert].sum())
    errors, inside = [], []
    for (r, c), positive in zip(known, y):
        if positive:
            w = bounds(c, 0)
            errors.append(abs(w["median"]-r["n"]))
            inside.append(w["earliest"] <= r["n"] <= w["latest"])
    return dict(n=len(y), censored=len(rows)-len(y), hits=tp, false=fp, missed=fn,
                precision=tp/(tp+fp) if tp+fp else None, recall=tp/(tp+fn) if tp+fn else None,
                f1=2*tp/max(1, 2*tp+fp+fn), timing_mae=float(np.mean(errors)) if errors else None,
                inside=float(np.mean(inside)) if inside else None, **calibration(y, p))


def score(rows, pred, cutoff):
    result = {"overall": metrics(rows, pred, cutoff)}
    fields = ["driver", "team", "condition", "compound", "phase", "availability", "circuit", "session"]
    if rows and "weather" in rows[0]:
        fields.append("weather")
    for field in fields:
        groups = defaultdict(list)
        for i, r in enumerate(rows):
            groups[r[field] if field in r else r["x"][field]].append(i)
        result[field] = {k: metrics([rows[i] for i in ii], pred[ii], cutoff) for k, ii in groups.items()}
    return result


def stop_metrics(rows, pred, cutoff, visits):
    """Issue one alert per window per car, resetting after a recorded visit."""
    changes = {(v["session"], v["car"], v["lap"]) for v in visits if v["kind"] == "change"}
    last_visit = defaultdict(list)
    for v in visits:
        last_visit[v["session"], v["car"]].append(v["lap"])
    eligible, hits, expiry = set(), {}, {}
    false = censored = suppressed = 0
    for r, curve in sorted(zip(rows, pred), key=lambda pair: pair[0]["lap"]):
        car = r["session"], r["car"]
        lap = r["lap"]
        horizon = min(H, r["x"]["remaining"])
        positive = r["event"] and r["n"] <= horizon
        if positive:
            stop = (*car, lap+r["n"])
            if stop not in changes:
                raise ValueError("Positive origin without confirmed visit")
            eligible.add(stop)
        if curve[horizon-1] < cutoff:
            continue
        previous = expiry.get(car)
        if previous and lap <= previous[1] and not any(
                previous[0] < visit <= lap for visit in last_visit[car]):
            suppressed += 1
            continue
        expiry[car] = lap, lap+horizon
        if positive:
            hits.setdefault(stop, r["n"])
        elif r["n"] >= horizon:
            false += 1
        else:
            censored += 1
    n = len(hits)
    return dict(changes=len(changes), eligible=len(eligible), uncovered=len(changes-eligible),
                hits=n, missed=len(eligible)-n, false=false, censored=censored, suppressed=suppressed,
                precision=n/(n+false) if n+false else None, recall=n/len(eligible) if eligible else None,
                median_lead_laps=median(hits.values()) if hits else None)


def evaluate(bundle, distances):
    """Use saved models, calibration, cutoffs and priors without any fitting."""
    if bundle["version"] != VERSION:
        raise ValueError("Incompatible pit bundle")
    _, rows, visits, _, audit = collect(Path("data/processed/history.sqlite3"), bundle["life"],
                                        distances=distances, history=bundle["history"])
    for r in rows:
        r["weather"] = {0: "dry", 1: "rain"}.get(r["x"].get("rainfall"), "missing")
    results = {}
    for arm in ARMS:
        cutoff = bundle["cutoffs"][arm]
        pred = curves(bundle["models"][arm], arm, rows) if rows else np.empty((0, H))
        result = score(rows, pred, cutoff)
        result.update(cutoff=cutoff, stops=stop_metrics(rows, pred, cutoff, visits))
        results[arm] = result
    return dict(version=VERSION, selected=bundle["selected"], distances=distances,
                audit=audit, results=results)


def train():
    life = joblib.load("artifacts/tyre-v2/model.joblib")
    history, samples, visits, replay, audit = collect(Path("data/processed/history.sqlite3"), life)
    keys = list(DISTANCE)
    splits = dict(train=keys[:4], calibration=keys[4:6], validation=keys[6:7], test=keys[7:])
    train_rows, cal, val, test = [[r for r in samples if r["session"] in ids] for ids in splits.values()]
    models, validation, cutoffs = {}, {}, {}
    for arm in ARMS:
        models[arm] = calibrate(fit(train_rows, arm), cal, arm)
        p = curves(models[arm], arm, val)
        grid = {i/40: metrics(val, p, i/40) for i in range(1, 40)}
        q = max(grid, key=lambda t: (grid[t]["f1"], -grid[t]["false"], t))
        validation[arm], cutoffs[arm] = grid[q], q
    selected = min(("age", "context", "life"), key=lambda a: validation[a]["brier"])
    results = {}
    for arm in ARMS:
        p = curves(models[arm], arm, test)
        results[arm] = score(test, p, cutoffs[arm])
        if arm != "baseline":
            raw = curves(models[arm][0], arm, test)
            results[arm]["uncalibrated"] = metrics(test, raw, cutoffs[arm])
        for h in (1, 3):
            results[arm][str(h)] = metrics(test, p, cutoffs[arm], h)
    OUT.mkdir(exist_ok=True, parents=True)
    bundle = dict(version=VERSION, life=life, history=history, selected=selected,
                  cutoffs=cutoffs, models=models)
    joblib.dump(bundle, OUT/"model.joblib")
    report = dict(version=VERSION, splits=splits, audit=audit, validation=validation,
                  test=results, selected=selected, cutoffs=cutoffs)
    (OUT/"metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    for name, records in (("origins", samples), ("visits", visits), ("replay", replay)):
        with (OUT/(name+".jsonl")).open("w", encoding="utf8") as f:
            for item in records:
                f.write(json.dumps(item, allow_nan=False)+"\n")
    print(selected, cutoffs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--evaluate", nargs=2, type=int, action="append", metavar=("SESSION", "LAPS"))
    mode.add_argument("--train", action="store_true")
    mode.add_argument("--predict", type=int, nargs=3, metavar=("SESSION", "CAR", "LAP"))
    parser.add_argument("--competitor", action="store_true")
    parser.add_argument("--horizon", type=int, default=H)
    args = parser.parse_args()
    if args.evaluate:
        distances = dict(args.evaluate)
        if len(distances) != len(args.evaluate) or any(k <= 0 or d <= 0 for k, d in args.evaluate):
            parser.error("Use distinct sessions and positive scheduled lap counts")
        if args.competitor or args.horizon != H:
            parser.error("Evaluation scores all models at six laps")
        print(json.dumps(evaluate(joblib.load(OUT/"model.joblib"), distances), indent=2, allow_nan=False))
    elif args.train:
        train()
    else:
        key, car, lap = args.predict
        with (OUT/"replay.jsonl").open(encoding="utf8") as f:
            rows = [r for r in map(json.loads, f) if r["session_key"] == key
                    and r["driver_number"] == car and r["lap_number"] <= lap]
        if not rows or rows[-1]["lap_number"] != lap:
            parser.error("Missing race origin")
        print(json.dumps(predict(joblib.load(OUT/"model.joblib"), rows, DISTANCE[key],
                                 args.horizon, args.competitor)))


if __name__ == "__main__":
    main()
