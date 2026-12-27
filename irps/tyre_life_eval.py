"""Reproducible six-lap tyre-life benchmark."""

import argparse
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

import joblib
import numpy as np
import pyarrow.parquet as pq

from .context import Context, FEEDS
from .pace_data import dataset, valid
from .pace_v2 import KEYS
from .source import OpenF1
from .tyre import LIMIT, crossing, load
from .tyre_data import decorate, issue, stints
from .tyre_life import VERSION, curves, fit, landmarks, predict, quantile

EXTRA = [10014, 9971, 9947]
SPLITS = dict(train=KEYS[6:10], validation=KEYS[10:], test=EXTRA)
V1 = Path("artifacts/tyre-v1")


def termination(group, last, result, following=None):
    """Retirement is determined only from the final result of a driver's last set."""
    r = group[-1]
    if r["pit_in"]:
        return "pit"
    if following is not None and following.get("pit_in"):
        return "pit"
    if r["lap_number"] < last:
        return "set_change" if following and following["lap_number"] == r["lap_number"]+1 else "data_end"
    if result.get("dnf") is True:
        return "retirement"
    if result.get("dnf") is False and result.get("number_of_laps") == last:
        return "session_end"
    return "data_end"


def collect(root, v1, threshold, holdout=None):
    """Reuse v1 views and decorate only newly imported sessions."""
    source = OpenF1(root)
    db_path = root/"processed/history.sqlite3"
    if holdout is None:
        races = dataset(db_path, KEYS + EXTRA)
        if [r["key"] for r in races] != KEYS + EXTRA:
            raise ValueError("Unexpected race order")
        previous = pq.read_table(V1/"laps.parquet").to_pylist()
    else:
        if not holdout or set(holdout).intersection(KEYS + EXTRA):
            raise ValueError("Provide new races outside all original splits")
        # Include the original test races as chronological anchors only.
        ordered = dataset(db_path, EXTRA + list(holdout))
        if [r["key"] for r in ordered[:len(EXTRA)]] != EXTRA:
            raise ValueError("Holdout races must follow the original test period")
        races = ordered[len(EXTRA):]
    labels, audit, replay = [], {}, []
    with closing(sqlite3.connect(db_path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for race in races:
            key = race["key"]
            results, meta = source.get("session_result", session_key=key)
            result = {r["driver_number"]: r for r in results}
            if holdout is not None or key in EXTRA:
                rows = [dict(r, circuit=race["circuit"], season=int(race["start"][:4])) for r in db.execute(
                    "SELECT * FROM laps WHERE session_key=? ORDER BY driver_number,lap_number", (key,))]
                prev = {}
                for r in rows:
                    car = r["driver_number"]
                    r["phase"] = "early" if r["lap_number"] <= 15 else "middle" if r["lap_number"] <= 40 else "late"
                    r["warning"] = issue(r, prev.get(car))
                    prev[car] = r
                feeds = {f: source.get(f, session_key=key)[0] for f in FEEDS}
                decorate(rows, Context(key, feeds, [r for r in rows if valid(r)]))
            else:
                rows = [r for r in previous if r["session_key"] == key]
            replay.extend(rows)
            groups = stints(rows)
            ends, exclusions, reasons = Counter(), Counter(), Counter()
            known = [r for r in rows if r["stint"] is not None]
            last = {r["driver_number"]: r["lap_number"] for r in known}
            lookup = {(r["driver_number"], r["lap_number"]): r for r in known}
            messages = source.get("race_control", session_key=key)[0]
            reds = sum(r.get("message") == "RED FLAG" for r in messages)
            for g in groups:
                car = g[0]["driver_number"]
                end = termination(g, last[car], result.get(car, {}), lookup.get((car, g[-1]["lap_number"]+1)))
                ends[end] += 1
                if key in KEYS[:6]:
                    continue
                sample, rejected = landmarks(g, v1, threshold, end)
                labels.extend(sample)
                exclusions.update(rejected)
                reasons.update(s["reason"] for s in sample)
            audit[key] = dict(red_flags=reds, laps=len(rows), sets=len(groups), circuit=race["circuit"],
                              result_hash=meta["sha256"], sources=race["hashes"],
                              compounds=Counter(str(r["compound"]) for r in rows),
                              conditions=Counter(r["condition"] for r in rows),
                              missing_set=sum(r["stint"] is None for r in rows),
                              endings=ends, rejected=exclusions, outcomes=reasons)
    return labels, audit, replay


def calibration(y, p):
    """Complete-case reliability bins; no censored outcome is treated as negative."""
    bins, ece = [], 0.
    for i in range(5):
        mask = np.minimum((p*5).astype(int), 4) == i
        if mask.any():
            mean, freq = float(p[mask].mean()), float(y[mask].mean())
            bins.append(dict(n=int(mask.sum()), predicted=mean, observed=freq))
            ece += mask.mean()*abs(mean-freq)
    return dict(brier=float(np.mean((p-y)**2)), ece=float(ece), bins=bins)


def stats(rows, predictions, cutoff):
    known = [(r, p) for r, p in zip(rows, predictions) if r["event"] or r["n"] == LIMIT]
    if not known:
        return dict(n=0, censored=len(rows))
    y = np.array([r["event"] for r, _ in known], dtype=int)
    p = np.array([c[-1] for _, c in known], dtype=float)
    alarm = p >= cutoff
    tp, fp = int(y[alarm].sum()), int((1-y[alarm]).sum())
    fn = int(y.sum())-tp
    timing = [abs(quantile(c, cutoff)-r["n"]) for r, c in known if r["event"] and c[-1] >= cutoff]
    return dict(n=len(y), censored=len(rows)-len(y), hits=tp, false=fp, missed=fn,
                precision=tp/(tp+fp) if tp+fp else None, recall=tp/(tp+fn) if tp+fn else None,
                f1=2*tp/max(1, 2*tp+fp+fn), timing_mae=float(np.mean(timing)) if timing else None,
                **calibration(y, p))


def benchmark(rows, model, arm, cutoff=None):
    if arm == "A":
        pred = [[int(crossing(-r["x"]["margin"], r["x"]["rate"], 0, i) is not None)
                 for i in range(1, LIMIT+1)] for r in rows]
    else:
        pred = curves(model, arm, rows)
    grid = [.5] if arm == "A" else [i/20 for i in range(1, 20)]
    trade = {q: stats(rows, pred, q) for q in grid}
    if cutoff is None:
        cutoff = max(grid, key=lambda q: (trade[q]["f1"], -trade[q]["false"], q))
    report = dict(cutoff=cutoff, overall=trade[cutoff], tradeoff=trade)
    for field in ("compound", "circuit", "weather", "track"):
        indices = defaultdict(list)
        for i, r in enumerate(rows):
            indices[r[field]].append(i)
        report[field] = {k: stats([rows[i] for i in ids], [pred[i] for i in ids], cutoff)
                         for k, ids in indices.items()}
    return report


def train(out, threshold):
    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("Use a positive finite pace-loss threshold")
    v1 = load(V1/"model.joblib")
    labels, audit, replay = collect(Path("data"), v1, threshold)
    data = {k: [r for r in labels if r["session"] in ids] for k, ids in SPLITS.items()}
    counts = Counter(r["compound"] for r in data["train"] if r["n"])
    compounds = sorted(k for k, n in counts.items() if n >= 30)
    data = {k: [r for r in rows if r["compound"] in compounds] for k, rows in data.items()}
    models = {a: fit(data["train"], a) for a in "BCD"}
    validation = {a: benchmark(data["validation"], models.get(a), a) for a in "ABCD"}
    cutoffs = {a: validation[a]["cutoff"] for a in validation}
    selected = min(models, key=lambda a: validation[a]["overall"]["brier"])
    test = {a: benchmark(data["test"], models.get(a), a, cutoffs[a]) for a in validation}
    report = dict(version=VERSION, audit=audit, splits=SPLITS, counts=counts, compounds=compounds,
                  threshold=threshold, validation=validation, selected=selected, test=test)
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump(dict(version=VERSION, selected=selected, models=models, cutoffs=cutoffs,
                     compounds=compounds, threshold=threshold, v1=v1), out/"model.joblib")
    (out/"metrics.json").write_text(json.dumps(report, allow_nan=False, indent=2))
    for filename, records in (("landmarks", labels), ("replay", replay)):
        with (out/(filename+".jsonl")).open("w", encoding="utf8") as stream:
            for r in records:
                stream.write(json.dumps(r, allow_nan=False)+"\n")
    print(selected, counts, cutoffs)


def frozen_report(bundle, labels, audit):
    """Evaluate only the saved arm and cutoff, retaining zero-coverage races."""
    arm = bundle["selected"]
    cutoff = bundle["cutoffs"][arm]
    rows = [r for r in labels if r["compound"] in bundle["compounds"]]
    pred = curves(bundle["models"][arm], arm, rows) if rows else []

    def summarize(pairs):
        group = [r for r, _ in pairs]
        return dict(origins=len(group), outcomes=Counter(r["reason"] for r in group),
                    **stats(group, [p for _, p in pairs], cutoff))

    report = dict(version=VERSION, selected=arm, cutoff=cutoff, threshold=bundle["threshold"],
                  unsupported=Counter(r["compound"] for r in labels
                                      if r["compound"] not in bundle["compounds"]),
                  audit=audit, overall=summarize(list(zip(rows, pred))))
    for field in ("session", "compound", "weather"):
        groups = defaultdict(list)
        if field == "session":
            groups.update({key: [] for key in audit})
        for r, p in zip(rows, pred):
            groups[r[field]].append((r, p))
        report[field] = {k: summarize(v) for k, v in groups.items()}

    # Resample entire races to preserve overlapping windows and shared conditions.
    scored = [v for v in report["session"].values() if v["n"]]
    report["scored_races"] = len(scored)
    report["brier_interval_95"] = None
    if len(scored) >= 3:
        weights = np.array([v["n"] for v in scored])
        losses = weights * np.array([v["brier"] for v in scored])
        draws = np.random.default_rng(42).integers(len(scored), size=(2000, len(scored)))
        scores = losses[draws].sum(axis=1) / weights[draws].sum(axis=1)
        report["brier_interval_95"] = np.quantile(scores, [.025, .975]).tolist()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--evaluate", nargs="+", type=int, metavar="SESSION")
    mode.add_argument("--train", action="store_true")
    mode.add_argument("--predict", nargs=3, type=int, metavar=("SESSION", "CAR", "LAP"))
    parser.add_argument("--threshold", type=float)
    parser.add_argument("--horizon", type=int, default=LIMIT)
    parser.add_argument("--out", type=Path, default=Path("artifacts/tyre-v2"))
    args = parser.parse_args()
    if args.out.resolve() == V1.resolve():
        parser.error("Choose a separate v2 output directory")
    if args.train:
        train(args.out, 1. if args.threshold is None else args.threshold)
    else:
        if args.threshold is not None:
            parser.error("Threshold changes require retraining in a separate directory")
        if args.evaluate:
            bundle = joblib.load(args.out/"model.joblib")
            if bundle["version"] != VERSION:
                parser.error("Incompatible tyre model version")
            labels, audit, _ = collect(Path("data"), bundle["v1"], bundle["threshold"], args.evaluate)
            print(json.dumps(frozen_report(bundle, labels, audit), allow_nan=False, indent=2))
            return
        key, car, lap = args.predict
        with (args.out/"replay.jsonl").open(encoding="utf8") as f:
            rows = [r for r in map(json.loads, f) if r["session_key"] == key
                    and r["driver_number"] == car and r["lap_number"] <= lap]
        if not rows or rows[-1]["lap_number"] != lap:
            parser.error("Unknown origin")
        prefix = [r for r in rows if r["stint"] == rows[-1]["stint"]]
        print(json.dumps(predict(joblib.load(args.out/"model.joblib"), prefix, args.horizon)))


if __name__ == "__main__":
    main()
