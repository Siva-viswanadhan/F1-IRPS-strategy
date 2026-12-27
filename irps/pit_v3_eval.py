"""Fit only development offsets and policies, then replay locked holdouts separately."""
import argparse
import json

import joblib
import numpy as np

from . import pit_v3 as v
from .pit_v3_data import OUT, NEW, audit, study, database, coverage, guard
from .pit_eval import _collect_races, OUT as ORIGINAL
from .pit import H


def partition(keys, cover, v1, v2):
    new = keys[0] in v.DISTANCE
    path = NEW if new else audit.DB
    if new:
        races = []
        for key in keys:
            r = cover[key]
            if (r["unsafe"] or r["invalid"] or r["bad_ids"] or not r["control_ok"]
                    or not r["confirmed"] or r["kinds"].get("unlinked")):
                raise ValueError(f"Review {key} before replay")
            races.append(dict(key=key, start=r["start"], circuit=r["circuit"],
                              hashes={s["endpoint"]: s["sha256"] for s in r["sources"]}))
        _, saved, _, _, _ = _collect_races(path, v1["life"], v.DISTANCE, v1["history"], races)
    else:
        folder = audit.ROOT if keys == v.REVIEW else ORIGINAL
        saved = audit.records(folder/"origins.jsonl")
    with database(path) as db:
        rows, events, triggers = study.prepare(db, keys, saved, v2["prior"])
        pred = v.forecasts(rows, v1, v2)
        timed = v.reactions(db, rows, triggers, v2, pred)
    if {r["session"] for r in rows} != set(keys):
        raise ValueError("Incomplete split")
    return rows, study.confirmed(events), pred, timed


def counts(keys, rows, cover):
    return dict(keys=keys, races=len(keys), laps=sum(cover[k]["laps"] for k in keys),
                opportunities=len(rows), known=sum(r["event"] or r["n"] >= H for r in rows),
                positive=sum(r["event"] for r in rows), confirmed=sum(cover[k]["confirmed"] for k in keys))


def group(rows, pred, keys):
    idx = [i for i, r in enumerate(rows) if r["session"] in keys]
    return [rows[i] for i in idx], {k: p[idx] for k, p in pred.items()}


def develop(cover, v1, v2):
    cal, _, raw, _ = partition(v.CAL, cover, v1, v2)
    shifts = {a: v.offset(cal, raw[a]) for a in ("v1", "v2")}
    rows, visits, raw, _ = partition(v.VALID, cover, v1, v2)
    pred = v.with_offsets(raw, shifts)
    lock = dict(shifts=shifts, policies={}, costs=v.COST, calibration=v.CAL, validation=v.VALID,
                held_out=v.TEST, training=study.SPLITS["train"], grid=v.GRID)
    for name, keys in (("Austin", v.VALID[:1]), ("Mexico", v.VALID[1:]), ("both", v.VALID)):
        subset, p = group(rows, pred, keys)
        lock["policies"][name] = {arm: v.choose(subset, probs, visits) for arm, probs in p.items()}
    lock["sources"] = {str(k): [s["sha256"] for s in cover[k]["sources"]] for k in v.CAL+v.VALID}
    audit.dump(OUT/"lock.json", lock)


def score(keys, cover, v1, v2, lock):
    rows, events, raw, timed = partition(keys, cover, v1, v2)
    pred = v.with_offsets(raw, lock["shifts"])
    result = dict(counts=counts(keys, rows, cover), models={}, timing=v.timing_scores(timed))
    for arm, p in pred.items():
        d = v.scores(rows, p, events, lock["policies"]["both"][arm])
        if arm in ("v1", "v2"):
            cutoff = v1["cutoffs"]["age"] if arm == "v1" else v2["cutoffs"]["F"]
            d["original"] = v.tally(rows, p, events, cutoff)
        d["transfer"] = {}
        for key in keys:
            part, one = group(rows, {arm: p}, [key])
            d["transfer"][key] = {name: {policy: v.tally(part, one[arm], events, t)
                                        for policy, t in spec[arm].items()}
                                  for name, spec in lock["policies"].items()}
        result["models"][arm] = d
    return result, timed


def evaluate(cover, v1, v2):
    lock = json.loads((OUT/"lock.json").read_text())
    if (lock["calibration"] != list(v.CAL) or lock["validation"] != list(v.VALID)
            or lock["held_out"] != list(v.TEST) or lock["costs"] != v.COST
            or any(lock["sources"][str(k)] != [s["sha256"] for s in cover[k]["sources"]]
                   for k in v.CAL+v.VALID)):
        raise ValueError("Stale protocol")
    report, timings = {}, {}
    for name, keys in (("validation", v.VALID), ("review", v.REVIEW), ("test", v.TEST)):
        report[name], timings[name] = score(keys, cover, v1, v2, lock)
    benchmark = json.loads((study.OUT/"metrics.json").read_text())["independent"]
    for arm, ref in (("v1", "B"), ("v2", "F")):
        d = report["review"]["models"][arm]
        if (not np.isclose(d["horizons"][6]["brier"], benchmark[ref]["horizons"]["6"]["brier"])
                or d["original"]["hits"] != benchmark[ref]["stops"]["hits"]):
            raise ValueError("Frozen comparison drift")
    splits = {}
    saved = audit.records(ORIGINAL/"origins.jsonl")
    for name, keys in study.SPLITS.items():
        with database(audit.DB) as db:
            rows = study.prepare(db, keys, saved, v2["prior"])[0]
        splits[name] = counts(keys, rows, cover)
    audit.dump(OUT/"splits.json", splits)
    audit.dump(OUT/"metrics.json", report)
    audit.dump(OUT/"timing.json", timings)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluate", action="store_true")
    args = parser.parse_args()
    hashes = guard()
    cover = coverage()
    v.isolation([study.SPLITS["train"], study.SPLITS["calibration"], v.CAL, v.VALID,
                 v.REVIEW, v.TEST], {k: study.stamp(d["start"]) for k, d in cover.items()})
    v1 = joblib.load(ORIGINAL/"model.joblib")
    v2 = joblib.load(study.OUT/"model.joblib")
    (evaluate if args.evaluate else develop)(cover, v1, v2)
    if guard() != hashes:
        raise ValueError("Benchmark files changed")
    audit.dump(OUT/"frozen.json", hashes)


if __name__ == "__main__":
    main()
