"""Controlled historical pace experiments. Run with python -m irps.pace_v2."""

import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path

import joblib
import numpy as np

from . import pace
from .context import Context, FEEDS, STATES, stamp
from .pace_data import dataset, features, series
from .source import OpenF1

KEYS = [9472, 9480, 9488, 9496, 9673, 9507, 9515, 9523, 9531, 9539, 9998, 10006]
ARMS = {"A": (), "B": ("weather",), "C": ("control",), "D": ("traffic",),
        "E": ("weather", "control", "traffic", "extra")}
GROUPS = ("circuit", "driver", "team", "compound", "age", "stint", "lap", "phase",
          "condition", "rain", "horizon", "transition")


def extra_features(origin, season, circuit):
    """Completed sector shares, season and circuit for the combined arm."""
    extra = {"season": str(season), "circuit": circuit}
    for i in range(1, 4):
        sector = origin.get(f"sector{i}_s")
        if sector:
            extra[f"sector{i}_fraction"] = sector / origin["lap_s"]
    return extra


def predict(bundle, completed, context, season, circuit):
    """Predict from one driver prefix with the selected arm, without a target."""
    eligible = series(completed)
    if not eligible or eligible[-1] is not completed[-1]:
        raise ValueError("Require an eligible forecast origin")
    origin = eligible[-1]
    w, flags, traffic, _ = context.at(origin)
    row = dict(x=features(eligible), weather=w, control=flags, traffic=traffic,
               extra=extra_features(origin, season, circuit))
    model = bundle["models"][bundle["selected"]]
    return float(pace.forecast(model, [design([row], bundle["arm"])[0]["x"]])[0])


def enrich(sample, origin, target, context, season):
    """Keep retrospective diagnostics outside the model feature dictionaries."""
    w, flags, traffic, audit = context.at(origin)
    start = stamp(target["start_utc"])
    if start is not None and audit and audit["cutoff"] >= start:
        raise ValueError(f"Unsafe forecast timestamp: {origin}")
    if any(v is not None and v > audit["cutoff"] for v in audit.values()):
        raise ValueError("Future observation")
    modes = context.control.overlap(start, start + target["lap_s"] if start else None)
    condition = next(k for k in STATES if k in modes)
    extra = extra_features(origin, season, sample["circuit"])
    lap = target["lap_number"]
    x = sample["x"]
    return dict(sample, weather=w, control=flags, traffic=traffic, extra=extra, audit=audit,
                condition=condition, team=x["team"], age=x["age"], stint=x["stint"],
                phase="early" if lap <= 15 else "middle" if lap <= 40 else "late",
                lap=lap, rain=w.get("rainfall", "missing"), car=origin["driver_number"],
                transition=int(flags.get("flag_" + condition, 0) == 0))


def prepare(root, keys, source):
    """Reuse v1 samples without changing their order or the SQLite benchmark."""
    path = root / "processed/history.sqlite3"
    races = dataset(path, keys)
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for race in races:
            key = race["key"]
            feeds = {}
            for name in FEEDS:
                feeds[name], meta = source.get(name, session_key=key)
                race["hashes"][name] = meta["sha256"]
            drivers = defaultdict(list)
            for row in db.execute("SELECT * FROM laps WHERE session_key=? "
                                  "ORDER BY driver_number,lap_number", (key,)):
                drivers[row["driver_number"]].append(dict(row))
            streams = [series(rows) for rows in drivers.values()]
            context = Context(key, feeds, [r for stream in streams for r in stream])
            pairs = [(a, b) for stream in streams for a, b in zip(stream, stream[1:])]
            if len(pairs) != race["count"]:
                raise ValueError("Unmatched v1 sample count")
            enriched = []
            for sample, (origin, target) in zip(race["samples"], pairs):
                if (sample["y"] != target["lap_s"] or sample["driver"] != origin["driver"]
                        or sample["x"]["completed_lap"] != origin["lap_number"]):
                    raise ValueError("Mismatched v1 sample")
                enriched.append(enrich(sample, origin, target, context, race["start"][:4]))
            race["samples"] = enriched
            print(key, len(enriched), flush=True)
    return races


def design(rows, arm):
    """Use identical origins and targets in every ablation."""
    return [dict(s, x={**s["x"], **{k: v for g in ARMS[arm] for k, v in s[g].items()}})
            for s in rows]


def diagnostic(errors, rows, groups):
    result = {"overall": pace.metrics(errors)}
    for field in groups:
        indices = defaultdict(list)
        for i, row in enumerate(rows):
            indices[str(row[field])].append(i)
        result[field] = {k: pace.metrics(errors[ii]) for k, ii in indices.items()}
    return result


def score(models, rows, groups):
    x = [s["x"] for s in rows]
    y = np.array([s["y"] for s in rows])
    results = {}
    for name, model in models.items():
        errors = pace.forecast(model, x) - y
        results[name] = diagnostic(errors, rows, groups)
    for result in results.values():
        result["delta_mae"] = result["overall"]["mae"] - results["median"]["overall"]["mae"]
    return results


def run(root=Path("data"), out=Path("artifacts/pace-v2")):
    """Freeze each arm by validation MAE and evaluate without refitting."""
    races = prepare(root, KEYS, OpenF1(root))
    if [r["key"] for r in races] != KEYS:
        raise ValueError("Unexpected chronology")
    out.mkdir(parents=True, exist_ok=True)
    splits = {"train": races[:6], "validation": races[6:8], "test": races[8:10],
              "future": races[10:]}
    data = {k: [s for r in rs for s in r["samples"]] for k, rs in splits.items()}
    report = {"races": [{k: v for k, v in r.items() if k != "samples"} for r in races],
              "coverage": {}, "arms": {}}
    with (out / "audit.jsonl").open("w", encoding="utf8") as log:
        for split, rows in data.items():
            report["coverage"][split] = {k: sum(k in s["audit"] and s["audit"][k] is not None
                                                for s in rows)
                                         for k in ("cutoff", "weather", "control", "ahead",
                                                   "behind", "position", "rival_finish")}
            for s in rows:
                log.write(json.dumps(dict(split=split, **s)) + "\n")
    baseline = np.array([s["x"]["median_s"]-s["y"] for s in data["test"]])
    report["errors"] = diagnostic(baseline, data["test"], GROUPS)
    report["extremes"] = [dict(data["test"][i], signed_s=baseline[i])
                          for i in np.argsort(abs(baseline))[-20:]]
    for arm in ARMS:
        rows = {k: design(v, arm) for k, v in data.items()}
        models = pace.fit(rows["train"])
        val = score(models, rows["validation"], ("circuit", "condition"))
        winner = min(val, key=lambda k: val[k]["overall"]["mae"])
        record = {"selected": winner, "validation": val}
        for split in ("test", "future"):
            record[split] = score(models, rows[split], ("circuit", "condition", "driver", "compound"))
        report["arms"][arm] = record
        joblib.dump(dict(models=models, selected=winner, arm=arm), out / (arm + ".joblib"))
        (out / "metrics.json").write_text(json.dumps(report, allow_nan=False, indent=2))
        print(arm, winner, flush=True)
    return report


if __name__ == "__main__":
    run()
