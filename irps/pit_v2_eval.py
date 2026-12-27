"""Reproducible pit-v2 study. Fit first, then run the frozen comparison."""
import argparse
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

import joblib
import numpy as np

from . import pit_eval as old, pit_validation as audit, pit_v2 as v2
from .context import Control, stamp
from .pit import curves
from .pit_events import finish, reconstruct, relabel

OUT = Path("artifacts/pit-v2")
KEYS = list(old.DISTANCE)
SPLITS = dict(train=KEYS[:4], calibration=KEYS[4:6], validation=KEYS[6:7], test=KEYS[7:])
INDEPENDENT = {
    "origins.jsonl": "69eb8fcf7bbc7103d1547d620c170a81af82a831bd2520ef418e67b0eb77d5a9",
    "visits.jsonl": "c7ecbe3002dd738bb7e80f821e4814302d929f18efbff9a2811faad51b39f5b3",
    "frozen.json": "a7b5666b683b8dcfdd8c178eccf99cf2d4a684791633515d01ffdfc4ba63a1a1",
}
ALIASES = {"VSC DEPLOYED": "VIRTUAL SAFETY CAR DEPLOYED", "VSC ENDING": "VIRTUAL SAFETY CAR ENDING"}


def timeline(rows):
    return Control([dict(r, message=ALIASES.get(r["message"], r["message"])) for r in rows])


def source(db, key):
    meta = old.read(db, key, "sessions")[0]
    if meta["session_name"] != "Race":
        raise ValueError("Expected Grand Prix")
    control = timeline(old.read(db, key, "race_control"))
    streams, pits = defaultdict(list), defaultdict(list)
    for row in db.execute("SELECT * FROM laps WHERE session_key=? ORDER BY driver_number,lap_number", (key,)):
        streams[row["driver_number"]].append(dict(row))
    for p in old.read(db, key, "pit"):
        pits[p.get("driver_number")].append(p)
    results = {r["driver_number"]: r for r in old.read(db, key, "session_result")}
    events = []
    for car, stream in streams.items():
        events.extend(reconstruct(key, stream, pits[car], results.get(car, {}), control))
    for car in pits.keys()-streams.keys():
        for p in pits[car]:
            events.append(dict(session=key, car=car, lap=p.get("lap_number"), kind="unlinked",
                               quality="uncertain", raw=p))
    return meta, control, streams, events


def prior_data(db):
    records = []
    costs = defaultdict(list)
    for key in old.KEYS:
        meta, control, streams, events = source(db, key)
        length = max(r["lap_number"] for s in streams.values() for r in s)
        for e in events:
            if e["kind"] == "change" and e["quality"] == "confirmed":
                r = next(r for r in streams[e["car"]] if r["lap_number"] == e["lap"])
                excess = v2.pit_cost(streams[e["car"]], e["lap"], control)
                if excess is not None:
                    costs[meta["circuit_short_name"]].append(excess)
                records.append(dict(driver=r["driver"], team=r["team"], compound=r["compound"],
                                    circuit=meta["circuit_short_name"], progress=e["lap"]/length,
                                    lane=e["lane_s"]))
    prior = v2.history(records)
    prior["green_pair_cost"] = {
        circuit: dict(n=len(values), p25_p50_p75=np.percentile(values, [25, 50, 75]).tolist()
                      if len(values) >= 5 else None) for circuit, values in costs.items()}
    return prior


def prepare(db, keys, saved, prior):
    rows, visits, reactions = [], [], []
    for key in keys:
        meta, control, streams, events = source(db, key)
        visits.extend(events)
        by = defaultdict(lambda: defaultdict(list))
        for e in events:
            by[e["car"]][e["lap"]].append(e)
        exits = [r for s in streams.values() for r in s if r["pit_out"] and finish(r)]
        origins = {(r["car"], r["lap"]): r for r in saved if r["session"] == key}
        for car, stream in streams.items():
            aligned = {}
            for i, lap in enumerate(stream):
                number = lap["lap_number"]
                r = origins.get((car, number))
                if not r:
                    continue
                if r["x"]["driver"] != (lap["driver"] or "unknown") or r["x"]["stint"] != lap["stint"]:
                    raise ValueError("Origin identity mismatch")
                lap["cutoff"] = (finish(lap)-15 if lap["sector_residual_s"] is not None
                                 else stamp(lap["start_utc"]))
                prefix = stream[:i+1]
                args = (r["x"], prefix, r["circuit"], meta["year"], control, prior, exits)
                f = v2.context(*args)
                revised = relabel(r, by[car])
                revised.update(features=f, original=r, season=meta["year"],
                               restart=f["response"]["transition"], condition=f["response"]["mode"],
                               weather={0: "dry", 1: "rain"}.get(r["x"].get("rainfall"), "missing"))
                rows.append(revised)
                aligned[number] = revised, args
            # Reissue only from the most recent completed timing lap at deployment.
            for time, message in zip(control.times, control.rows):
                mode = v2.TRIGGERS.get(message["message"])
                if not mode:
                    continue
                previous = [r for r in stream if finish(r) and finish(r) <= time]
                if not previous:
                    continue
                last = previous[-1]
                entry = aligned.get(last["lap_number"])
                if not entry or time-finish(last) > 150:
                    continue
                r, args = entry
                positive = r["event"] and r["n"] <= 2
                y = int(positive) if positive or r["n"] >= 2 else None
                # Timing-line completion is a proxy. Exclude ambiguous near-simultaneous stops.
                if positive:
                    target = next(a for a in stream if a["lap_number"] == r["lap"]+r["n"])
                    if not finish(target) or finish(target)-time <= 15:
                        y = None
                reactions.append(dict(session=key, car=car, lap=r["lap"], time=time, mode=mode,
                                      y=y, driver=r["x"]["driver"], team=r["x"]["team"],
                                      features=v2.context(*args, at=time)))
    return rows, visits, reactions


def matrix(rows, arm):
    return [dict(r, x=v2.design(r["features"], arm)) for r in rows]


def response_history(rows):
    counts = {}
    for field in ("driver", "team", "session"):
        groups = defaultdict(Counter)
        for r in rows:
            groups[str(r[field])][r["mode"] + "_" + str(r["y"])] += 1
        counts[field] = groups
    return counts


def train_response(rows):
    support = {}
    for mode in ("sc", "vsc", "red"):
        group = [r for r in rows if r["mode"] == mode and r["y"] is not None]
        support[mode] = dict(n=len(group), positive=sum(r["y"] for r in group),
                             deployments=len({(r["session"], r["time"]) for r in group}))
    valid = [r for r in rows if r["y"] is not None and r["mode"] in ("sc", "vsc")]
    if len({r["y"] for r in valid}) < 2:
        return None, support
    model = old.make_pipeline(old.DictVectorizer(sparse=False), old.StandardScaler(),
                              old.LogisticRegression(C=.02, max_iter=500, random_state=42))
    model.fit([v2.design(r["features"], "F") for r in valid], [r["y"] for r in valid])
    return model, support


def confirmed(visits):
    return [v if v["quality"] == "confirmed" else dict(v, kind="uncertain")
            for v in visits if v.get("entry")]


def choose(rows, p, visits):
    def objective(t):
        d = old.stop_metrics(rows, p, t, visits)
        return (2*d["hits"]/max(1, 2*d["hits"]+d["missed"]+d["false"]), -d["false"], t)
    return max((i/40 for i in range(1, 40)), key=objective)


def fit(db):
    prior = prior_data(db)
    saved = audit.records(old.OUT/"origins.jsonl")
    parts = [prepare(db, SPLITS[s], saved, prior) for s in ("train", "calibration", "validation")]
    (train, _, triggers), (cal, _, _), (val, visits, _) = parts
    response, support = train_response(triggers)
    bundle = dict(version=v2.VERSION, prior=prior, models={}, cutoffs={}, reaction=response,
                  support=support, splits=SPLITS, hashes=audit.HASHES)
    for arm in "CDEF":
        model = old.calibrate(old.fit(matrix(train, arm), "context"), matrix(cal, arm), "context")
        pred = curves(model, "context", matrix(val, arm))
        bundle["models"][arm] = model
        bundle["cutoffs"][arm] = choose(val, pred, confirmed(visits))
    joblib.dump(bundle, OUT/"model.joblib")
    audit.dump(OUT/"development.json", dict(
               response_history=response_history(triggers), green_pair_cost=prior["green_pair_cost"],
               splits=SPLITS, support=support, cutoffs=bundle["cutoffs"],
               features={a: list(m[0][0].get_feature_names_out()) for a, m in bundle["models"].items()},
               audit=[dict(Counter(v["kind"] for v in vs)) for _, vs, _ in parts]))


def check_order(db):
    ids = [*old.KEYS, *sum(SPLITS.values(), []), *audit.RACES]
    starts = [stamp(old.read(db, k, "sessions")[0]["date_start"]) for k in ids]
    if any(a >= b for a, b in zip(starts, starts[1:])) or len(ids) != len(set(ids)):
        raise ValueError("Overlapping or unordered sessions")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluate", action="store_true")
    args = parser.parse_args()
    audit.verify()
    if SPLITS != json.loads((old.OUT/"metrics.json").read_text())["splits"]:
        raise ValueError("Split disagreement")
    OUT.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(audit.DB.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        check_order(db)
        if args.evaluate:
            evaluate(db)
        else:
            fit(db)
    audit.verify()


def response_results(bundle, reactions):
    report = {}
    for mode in ("sc", "vsc", "red"):
        group = [r for r in reactions if r["mode"] == mode]
        for r in group:
            r.update(v2.reaction(bundle, r["features"]))
        known = [r for r in group if r["y"] is not None]
        scored = [r for r in known if r["probability"] is not None]
        result = dict(origins=len(group), known=len(known), positive=sum(r["y"] for r in known),
                      scored=len(scored), deployments=len({(r["session"], r["time"]) for r in group}))
        if scored:
            y = np.array([r["y"] for r in scored])
            p = np.array([r["probability"] for r in scored])
            result.update(old.calibration(y, p), mean=float(p.mean()),
                          log_loss=float(np.mean(
                              -np.log(np.maximum(1e-15, np.where(y, p, 1-p))))),
                          hits=int(y[p >= .5].sum()), false=int((1-y[p >= .5]).sum()))
        report[mode] = result
    return report


def compare(bundle, frozen, rows, events, visits):
    scores = {}
    original = [r["original"] for r in rows]
    for name, arm in (("A", "age"), ("A_rival", "competitor"), ("B", "age"),
                      ("B_rival", "competitor")):
        p = curves(frozen["models"][arm], arm, original)
        unchanged = name.startswith("A")
        scores[name] = audit.diagnostics(original if unchanged else rows, p, frozen["cutoffs"][arm],
                                         visits if unchanged else confirmed(events))
    for arm in "CDEF":
        p = curves(bundle["models"][arm], "context", matrix(rows, arm))
        scores[arm] = audit.diagnostics(rows, p, bundle["cutoffs"][arm], confirmed(events))
        # Isolate the change in alert policy from changes in probability scoring.
        for reference in ("age", "competitor"):
            scores[arm]["at_"+reference] = old.stop_metrics(rows, p, frozen["cutoffs"][reference],
                                                            confirmed(events))
    return scores


def evaluate(db):
    for name, digest in INDEPENDENT.items():
        if hashlib.sha256((audit.ROOT/name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed independent source {name}")
    bundle = joblib.load(OUT/"model.joblib")
    frozen = joblib.load(old.OUT/"model.joblib")
    if bundle["splits"] != SPLITS or bundle["hashes"] != audit.HASHES:
        raise ValueError("Split or benchmark mismatch")
    report = dict(model_sha256=hashlib.sha256((OUT/"model.joblib").read_bytes()).hexdigest(),
                  audit={}, support=bundle["support"])
    ledger, forecasts = [], []
    for name, folder, keys in (("test", old.OUT, SPLITS["test"]),
                               ("independent", audit.ROOT, [k for k in audit.RACES if k in audit.STRICT])):
        saved = audit.records(folder/"origins.jsonl")
        if name == "test":
            audit.tag(saved, audit.records(old.OUT/"replay.jsonl"))
        visits = [v for v in audit.records(folder/"visits.jsonl") if v["session"] in keys]
        rows, events, reactions = prepare(db, keys, saved, bundle["prior"])
        result = compare(bundle, frozen, rows, events, visits)
        if name == "independent":
            previous = json.loads((folder/"frozen.json").read_text())["results"]
            for label, arm in (("A", "age"), ("A_rival", "competitor")):
                if result[label]["stops"] != previous[arm]["stops"] or not np.isclose(
                        result[label]["horizons"][6]["brier"], previous[arm]["horizons"]["6"]["brier"]):
                    raise ValueError("Independent baseline drift")
        report[name] = result
        report[name+"_deployment"] = response_results(bundle, reactions)
        report[name+"_history"] = response_history(reactions)
        forecasts.extend(reactions)
        ledger.extend(events)
    for key in [*sum(list(SPLITS.values())[:3], []), *sorted(audit.RACES.keys()-audit.STRICT)]:
        ledger.extend(source(db, key)[3])
    for key in [*old.DISTANCE, *audit.RACES]:
        subset = [e for e in ledger if e["session"] == key]
        report["audit"][key] = Counter(e["kind"]+"/"+e["quality"] for e in subset)
    audit.dump(OUT/"metrics.json", report)
    audit.dump(OUT/"events.json", ledger)
    audit.dump(OUT/"deployments.json", forecasts)


if __name__ == "__main__":
    main()
