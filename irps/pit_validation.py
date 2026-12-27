"""Independent replay. Run the frozen pass before optional research contrasts."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import joblib
import numpy as np

from . import pit_eval as pit
from .pit import H, bounds, curves

ROOT = Path("artifacts/pit-independent-validation")
DB = Path("data/processed/history.sqlite3")
RACES = {9850: 57, 9839: 58, 11234: 58, 11245: 56, 11253: 53, 11280: 57, 11291: 70}
HASHES = {
    "model.joblib": "81317a14b8c7305f2d8583a7957bdab382e3fd5f5b6e8444747c4a63c430459e",
    "origins.jsonl": "9b0b52b26e5b5e60439cfd93f8633fd3030fb14a786ce42d8602b81a602bc64b",
    "metrics.json": "7761677295b187626c55cfed0693d273245dd15ef47aaa8795bb9d7f9c74eaa0",
}
FIELDS = ("season", "circuit", "compound", "condition", "phase", "driver", "team",
          "availability", "weather", "traffic", "history", "weather_change", "restart")


def verify(folder=pit.OUT):
    """Fail before deserialization if a benchmark input has changed."""
    for name, expected in HASHES.items():
        if hashlib.sha256((folder/name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Unexpected benchmark file: {name}")


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False), encoding="utf8")


def records(path):
    with path.open(encoding="utf8") as f:
        return list(map(json.loads, f))


def summarize(rows, p, cutoff, h):
    """Score known labels only. Shorter horizons reuse the six-lap cutoff."""
    result = pit.metrics(rows, p, cutoff, h)
    known = [(r, c) for r, c in zip(rows, p) if r["event"] or r["n"] >= h]
    result["coverage"] = len(known)/len(rows) if rows else 0.
    result["status"] = "insufficient"
    if not known:
        return result
    y = np.array([r["event"] and r["n"] <= h for r, _ in known])
    probs = np.clip([c[h-1] for _, c in known], 1e-15, 1-1e-15)
    result["log_loss"] = float(-np.mean(np.where(y, np.log(probs), np.log1p(-probs))))
    result["positive"] = int(y.sum())
    if len(y) >= 30 and min(y.sum(), (~y).sum()) >= 5:
        result["status"] = "descriptive"
    widths, inside = [], []
    for positive, (r, curve) in zip(y, known):
        if positive:
            w = bounds(curve[:h], 0)
            if w:
                lo, hi = w["preferred"]
                widths.append(hi-lo+1)
                inside.append(lo <= r["n"] <= hi)
    result["preferred_coverage"] = float(np.mean(inside)) if inside else None
    result["preferred_width"] = float(np.mean(widths)) if widths else None
    return result


def diagnostics(rows, p, cutoff, visits):
    if p.shape != (len(rows), H) or not np.isfinite(p).all() or np.any(
            (p < 0) | (p > 1)) or np.any(np.diff(p, axis=1) < 0):
        raise ValueError("Invalid prediction matrix")
    output = {"horizons": {h: summarize(rows, p, cutoff, h) for h in range(1, H+1)},
              "stops": pit.stop_metrics(rows, p, cutoff, visits), "cutoff": cutoff}
    for field in FIELDS:
        groups = defaultdict(list)
        for i, row in enumerate(rows):
            groups[row.get(field, row["x"].get(field, "missing"))].append(i)
        output[field] = {name: summarize([rows[i] for i in ii], p[ii], cutoff, H)
                         for name, ii in groups.items()}
    for field, categories in {"compound": ("WET", "INTERMEDIATE", "SOFT", "MEDIUM", "HARD"),
                              "condition": ("green", "yellow", "sc", "vsc", "red"),
                              "weather": ("dry", "rain", "missing")}.items():
        for name in categories:
            output[field].setdefault(name, {"n": 0, "status": "insufficient"})
    return output


def tag(rows, replay):
    """Attach diagnostic fields outside x. Model inputs never include these labels."""
    past = defaultdict(list)
    index = {}
    for lap in replay:
        key = lap["session_key"], lap["driver_number"]
        recent = past[key][-2:]
        index[key + (lap["lap_number"],)] = any(r["red"] or r["condition"] in ("sc", "vsc")
                                                for r in recent)
        past[key].append(lap)
    for r in rows:
        x = r["x"]
        gap = x.get("ahead_s")
        r.update(season=2025 if r["session"] < 11000 else 2026,
                 traffic="missing" if gap is None else "near" if gap <= 1 else "other",
                 weather={0: "dry", 1: "rain"}.get(x.get("rainfall"), "missing"),
                 weather_change=("missing" if "track_temperature_change" not in x else
                                 "change" if abs(x["track_temperature_change"]) >= 1 else "steady"),
                 history=x["history_size"], restart="proxy" if x["condition"] == "green"
                 and index[r["session"], r["car"], r["lap"]] else "other")


def replay_check(bundle):
    """Reconstruct development features and check saved results without fitting."""
    prior, samples, _, _, _ = pit.collect(DB, bundle["life"])
    saved = records(pit.OUT/"origins.jsonl")
    meta = json.loads((pit.OUT/"metrics.json").read_text())
    if prior != bundle["history"] or len(saved) != len(samples):
        raise ValueError("Benchmark inputs changed")
    for r, s in zip(samples, saved):
        if any(r[k] != s[k] for k in ("session", "car", "lap", "x", "n", "event")):
            raise ValueError("Benchmark row changed")
    for split in ("validation", "test"):
        data = [r for r in samples if r["session"] in meta["splits"][split]]
        for arm in pit.ARMS:
            p = curves(bundle["models"][arm], arm, data)
            expected = meta[split][arm] if split == "validation" else meta[split][arm]["overall"]
            if pit.metrics(data, p, bundle["cutoffs"][arm]) != expected:
                raise ValueError(f"Replay mismatch {arm}/{split}")
    return len(samples)


def frozen(out):
    verify()
    bundle = joblib.load(pit.OUT/"model.joblib")
    n = replay_check(bundle)
    _, rows, visits, replay, audit = pit.collect(
        DB, bundle["life"], distances=RACES, history=bundle["history"], exclude_cars={11253: {30}})
    tag(rows, replay)
    out.mkdir(parents=True, exist_ok=True)
    report = dict(hashes=HASHES, replayed=n, distances=RACES, audit=audit,
                  selected=bundle["selected"], results={})
    for key in audit:
        laps = [r for r in replay if r["session_key"] == key]
        audit[key]["quality"] = {f: sum(r.get(f) is None for r in laps)
                                 for f in ("lap_s", "stint", "compound", "start_utc")}
        audit[key]["warnings"] = Counter(r["warning"] for r in laps)
    for arm in pit.ARMS:
        pred = curves(bundle["models"][arm], arm, rows)
        for r, p in zip(rows, pred):
            r.setdefault("predictions", {})[arm] = p.tolist()
    verify()
    for name, data in (("origins", rows), ("visits", visits)):
        with (out/(name+".jsonl")).open("w", encoding="utf8") as stream:
            for r in data:
                stream.write(json.dumps(r, allow_nan=False)+"\n")
    dump(out/"manifest.json", report)
    summarize_frozen(out)

STRICT = {9850, 9839, 11245, 11280}


def canada(rows, visits):
    """Alternative event alignment. Change labels only where three laps agree."""
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(DB.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        valid = set(db.execute("""
          SELECT b.driver_number,b.lap_number FROM laps b
          JOIN laps a ON a.session_key=b.session_key AND a.driver_number=b.driver_number
           AND a.lap_number=b.lap_number-1
          JOIN laps c ON c.session_key=b.session_key AND c.driver_number=b.driver_number
           AND c.lap_number=b.lap_number+1
          WHERE b.session_key=11291 AND b.pit_in AND c.pit_out
           AND b.stint=a.stint+1 AND c.stint=b.stint AND c.compound=b.compound
        """))
    aligned = [dict(v, kind="change") if (v["car"], v["lap"]) in valid else v for v in visits]
    revised = []
    for r in rows:
        if r["reason"] == "no_set_evidence" and (r["car"], r["lap"]+r["n"]+1) in valid:
            r = dict(r, reason="change", event=True, n=r["n"]+1)
        revised.append(r)
    return revised, aligned


def summarize_frozen(out):
    """Predefined complete events, plus two isolated sensitivity analyses."""
    verify()
    bundle = joblib.load(pit.OUT/"model.joblib")
    report = json.loads((out/"manifest.json").read_text())
    rows, visits = records(out/"origins.jsonl"), records(out/"visits.jsonl")
    for name, ids in (("results", STRICT), ("with_japan", STRICT | {11253}),
                      ("canada_entry", {11291})):
        cohort = [r for r in rows if r["session"] in ids]
        events = [v for v in visits if v["session"] in ids]
        if name == "canada_entry":
            cohort, events = canada(cohort, events)
        report[name] = {}
        for arm in pit.ARMS:
            p = np.array([r["predictions"][arm] for r in cohort])
            report[name][arm] = diagnostics(cohort, p, bundle["cutoffs"][arm], events)
    primary = [r for r in rows if r["session"] in STRICT]
    errors = []
    for arm in pit.ARMS:
        cutoff = bundle["cutoffs"][arm]
        for r in primary:
            if not r["event"] and r["n"] < H:
                continue
            p = r["predictions"][arm][-1]
            if (p >= cutoff) != r["event"]:
                errors.append(dict(arm=arm, probability=p, cutoff=cutoff, session=r["session"],
                                   car=r["car"], lap=r["lap"], inputs=r["x"],
                                   outcome="miss" if r["event"] else "false",
                                   pit_lap=r["lap"]+r["n"] if r["event"] else None))
    dump(out/"errors.json", errors)
    dump(out/"frozen.json", report)


PACE = {"age", "compound", "history_size", "last_delta_s", "trend_s", "spread_s",
        "rate", "loss", "stint", "previous_length", "progress", "phase", "remaining",
        "completed_lap"}
CONTROL = {"air_temperature", "track_temperature", "track_temperature_change",
           "condition", "rainfall"}
TRAFFIC = {"gap_missing", "position", "places_gained", "ahead_s", "behind_s",
           "relative_to_ahead_s"}
SUBSETS = {"C": PACE, "D": PACE | CONTROL, "E": PACE | TRAFFIC,
           "F": PACE | CONTROL | TRAFFIC | {"life_p"}}


def restrict(rows, fields):
    return [dict(r, x={k: v for k, v in r["x"].items() if k in fields}) for r in rows]


def research(out):
    """Secondary comparisons only. Never modify a frozen model or select on holdout."""
    verify()
    fixed = json.loads((out/"frozen.json").read_text())["results"]
    splits = json.loads((pit.OUT/"metrics.json").read_text())["splits"]
    prior = records(pit.OUT/"origins.jsonl")
    rows = [r for r in records(out/"origins.jsonl") if r["session"] in STRICT]
    visits = [v for v in records(out/"visits.jsonl") if v["session"] in STRICT]
    report = {"A": fixed["baseline"], "B": fixed["age"]}
    for label, fields in SUBSETS.items():
        train, calibration, validation = [
            restrict([r for r in prior if r["session"] in splits[s]], fields)
            for s in ("train", "calibration", "validation")]
        model = pit.calibrate(pit.fit(train, "life"), calibration, "life")
        pred = curves(model, "life", validation)
        grid = {i/40: pit.metrics(validation, pred, i/40) for i in range(1, 40)}
        q = max(grid, key=lambda t: (grid[t]["f1"], -grid[t]["false"], t))
        p = curves(model, "life", restrict(rows, fields))
        report[label] = diagnostics(rows, p, q, visits)
        report[label]["fields"] = sorted(fields)
    # Paired robustness check. Dropping one race changes the mix but never the fits.
    for label, result in report.items():
        result["leave_one_out"] = {}
        for key in STRICT:
            included = [s for s in STRICT if s != key]
            def pooled(arm):
                cells = [report[arm]["circuit"][r] for r in {v["circuit"] for v in rows
                                                             if v["session"] in included}]
                return sum(c["n"]*c["brier"] for c in cells)/sum(c["n"] for c in cells)
            result["leave_one_out"][key] = pooled(label) - pooled("B")
    dump(out/"contrasts.json", report)
    verify()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contrasts", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT)
    args = parser.parse_args()
    if args.out.resolve() == pit.OUT.resolve():
        parser.error("Use a separate validation directory")
    (research if args.contrasts else frozen)(args.out)
