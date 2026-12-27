"""Train and evaluate tyre-v1 from the local historical cache."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import joblib
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .pace import metrics
from .tyre import VERSION, STEP, LIMIT, crossing, estimate, load, rates, window
from .tyre_data import build, stints


def examples(groups):
    """Construct three-lap targets separately from prefix inputs."""
    samples, excluded = [], Counter()
    for rows in groups:
        states = []
        for i in range(len(rows)):
            state, reason = window(rows[:i+1])
            states.append(state)
            if not state:
                excluded[reason] += 1
        for i, state in enumerate(states):
            if not state:
                continue
            future = []
            interrupted = state["interrupted"]
            for nxt in states[i+1:i+LIMIT+1]:
                if nxt is None:
                    break
                future.append(nxt["x"]["loss"])
                if len(future) <= STEP:
                    interrupted |= nxt["interrupted"]
            if len(future) < STEP:
                excluded["no contiguous three-lap label"] += 1
                continue
            x = state["x"]
            samples.append(dict(x=x, future=future, session=rows[i]["session_key"],
                                rate=(future[STEP-1]-x["loss"])/STEP,
                                condition="interrupted" if interrupted else "green",
                                age_bin=str(x["age"]//10*10)+"s",
                                clean_horizon=next((k for k, s in enumerate(states[i+1:i+1+len(future)])
                                                    if s["interrupted"]), len(future))))
    return samples, excluded


def fit(rows):
    """Fit an interpretable regularized linear rate and compound baselines."""
    visits = defaultdict(list)
    for r in rows:
        visits[r["x"]["compound"]].append(r)
    ridge = make_pipeline(DictVectorizer(sparse=False), StandardScaler(), Ridge(alpha=500.))
    ridge.fit([r["x"] for r in rows], [r["rate"] for r in rows])
    return dict(version=VERSION, ridge=ridge,
                circuits=sorted({r["x"]["circuit"] for r in rows}),
                rates={k: median(r["rate"] for r in v) for k, v in visits.items()},
                support={k: int(np.percentile([r["x"]["age"]+STEP for r in v], 95))
                         for k, v in visits.items() if len(v) >= 30})


def supported(bundle, row):
    x = row["x"]
    return x["age"]+STEP <= bundle["support"].get(x["compound"], -1)


def evaluate(bundle, rows, model, threshold):
    """Censored stops never become observed threshold crossings."""
    groups = defaultdict(list)
    life_errors, counts = [], Counter()
    for r in rows:
        x = r["x"]
        rate = rates(bundle, x)[model]
        error = rate-r["rate"]
        groups["all"].append(error)
        groups[r["condition"]].append(error)
        if not supported(bundle, r) or r["condition"] != "green":
            continue
        groups["supported"].append(error)
        for key in ("compound", "circuit", "driver", "team"):
            groups[key+":"+x[key]].append(error)
        groups["age:"+r["age_bin"]].append(error)
        if x["loss"] >= threshold:
            counts["already_above"] += 1
            continue
        horizon = min(LIMIT, bundle["support"][x["compound"]]-x["age"])
        observed = r["future"][:min(horizon, r["clean_horizon"])]
        actual = next((n for n, loss in enumerate(observed, 1) if loss >= threshold), None)
        pred = crossing(x["loss"], rate, threshold, horizon)
        if actual is None and len(observed) < horizon:
            counts["censored"] += 1
        elif actual is None:
            counts["false_alarm" if pred else "no_crossing"] += 1
        elif pred is None:
            counts["miss"] += 1
        else:
            counts["hit"] += 1
            life_errors.append(pred-actual)
    stats = {}
    for key, errors in groups.items():
        e = np.array(errors)
        stats[key] = dict(rate=metrics(e), loss=metrics(e*STEP),
                          within_band=float(np.mean(abs(e) <= bundle.get("q90_rate", 0))),
                          small=len(e) < 30)
    return dict(groups=stats, life=counts,
                matched_life=metrics(np.array(life_errors)) if life_errors else None)


def train(out, threshold):
    """Preserve all underlying laps alongside model diagnostics."""
    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("Invalid threshold")
    laps, races = build(Path("data"))
    groups = stints(laps)
    samples, excluded = examples(groups)
    splits = {}
    for name, events in zip(("train", "validation", "test", "future"),
                            (races[:6], races[6:8], races[8:10], races[10:])):
        keys = {r["key"] for r in events}
        splits[name] = [r for r in samples if r["session"] in keys]
    bundle = fit([r for r in splits["train"] if r["condition"] == "green"])
    validation = [r for r in splits["validation"] if supported(bundle, r)
                  and r["condition"] == "green"]
    errors = defaultdict(list)
    for row in validation:
        for model, pred in rates(bundle, row["x"]).items():
            errors[model].append(abs(pred-row["rate"]))
    selected = min(errors, key=lambda k: np.mean(errors[k]))
    bundle.update(selected=selected, q90_rate=float(np.percentile(errors[selected], 90)))
    report = dict(version=VERSION, races=races, threshold=threshold, laps=len(laps),
                  stints=len(groups), warnings=Counter(r["warning"] for r in laps),
                  excluded=excluded, selected=selected, support=bundle["support"],
                  q90_rate=bundle["q90_rate"], results={})
    for name, rows in splits.items():
        report["results"][name] = {m: evaluate(bundle, rows, m, threshold) for m in errors}
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, out / "model.joblib")
    for rows, name in [(laps, "laps"), ([dict(session_key=g[0]["session_key"],
            driver_number=g[0]["driver_number"], stint=g[0]["stint"], compound=g[0]["compound"],
            first=g[0]["lap_number"], last=g[-1]["lap_number"], observed=len(g),
            warnings=sum(bool(r["warning"]) for r in g),
            ended_in_pit=bool(g[-1]["pit_in"])) for g in groups], "stints")]:
        # Union keys before Arrow inference so pit-only first rows cannot hide fields.
        columns = sorted(set().union(*(r.keys() for r in rows)))
        pq.write_table(pa.table({k: [r.get(k) for r in rows] for k in columns}), out/(name+".parquet"))
    (out/"metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print(selected, bundle["support"], report["warnings"], excluded)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--train", action="store_true")
    mode.add_argument("--predict", nargs=3, type=int, metavar=("SESSION", "CAR", "LAP"))
    parser.add_argument("--threshold", type=float, default=1.)
    parser.add_argument("--age", type=int)
    parser.add_argument("--out", type=Path, default=Path("artifacts/tyre-v1"))
    args = parser.parse_args()
    if args.train:
        train(args.out, args.threshold)
    else:
        key, car, lap = args.predict
        rows = pq.read_table(args.out/"laps.parquet", filters=[
            ("session_key", "=", key), ("driver_number", "=", car), ("lap_number", "<=", lap)]).to_pylist()
        if not rows or rows[-1]["lap_number"] != lap:
            parser.error("Missing origin")
        prefix = [r for r in rows if r["stint"] == rows[-1]["stint"]]
        print(json.dumps(estimate(load(args.out/"model.joblib"), prefix, args.threshold, args.age)))


if __name__ == "__main__":
    main()
