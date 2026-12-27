"""Frozen forecast calibration and operational costs. No estimator selection on holdouts."""
import numpy as np
from scipy.special import expit, logit
from sklearn.metrics import precision_recall_curve

from . import pit_eval as old
from .context import Context, stamp
from .pit_v3_data import DISTANCE, audit, study

CAL = (9904,)
VALID = (9888, 9877)
TEST = tuple(k for k in DISTANCE if k not in VALID)
REVIEW = tuple(k for k in audit.RACES if k in audit.STRICT)
GRID = tuple(i/40 for i in range(1, 41))
COST = {"recall": 8, "balanced": 3, "confidence": .5}


def isolation(groups, starts):
    flat = [k for group in groups for k in group]
    if len(flat) != len(set(flat)) or any(starts[a] >= starts[b] for a, b in zip(flat, flat[1:])):
        raise ValueError("Repeated or out-of-order race")


def only(rows, allowed):
    keys = {r["session"] for r in rows}
    if not keys or not keys <= set(allowed):
        raise ValueError("Unauthorized race for fitting")
    return keys


def hazards(p):
    p = np.asarray(p, dtype=float)
    if (p.ndim != 2 or p.shape[1] != old.H or not np.isfinite(p).all()
            or np.any((p < 0) | (p > 1)) or (np.diff(p) < 0).any()):
        raise ValueError("Invalid cumulative forecast")
    prev = np.column_stack((np.zeros(len(p)), p[:, :-1]))
    return np.clip((p-prev)/np.maximum(1-prev, 1e-12), 1e-9, 1-1e-9)


def offset(rows, p):
    """One log-odds shift shared across steps. Only observed risk intervals contribute."""
    only(rows, CAL)
    steps = np.arange(1, old.H+1)
    known = steps <= np.array([r["n"] for r in rows])[:, None]
    logits = logit(hazards(p)[known])
    positives = sum(r["event"] for r in rows)
    if not 0 < positives < len(logits):
        raise ValueError("Insufficient calibration outcomes")
    low, high = -30., 30.
    for _ in range(50):
        mid = (low+high)/2
        if expit(logits+mid).sum() < positives:
            low = mid
        else:
            high = mid
    return mid


def apply_offset(p, shift):
    return 1-np.cumprod(1-expit(logit(hazards(p))+shift), axis=1)


def tally(rows, p, events, threshold):
    keys = {r["session"] for r in rows}
    visits = [v for v in events if v["session"] in keys]
    d = old.stop_metrics(rows, p, threshold, visits)
    d.update(threshold=threshold, races=len(keys), false_per_race=d["false"]/len(keys),
             missed_per_race=d["missed"]/len(keys),
             f1=2*d["hits"]/max(1, 2*d["hits"]+d["false"]+d["missed"]))
    return d


def choose(rows, p, events):
    only(rows, VALID)
    scores = [tally(rows, p, events, q) for q in GRID]
    result = {}
    for policy, weight in COST.items():
        best = min(scores, key=lambda d: (weight*d["missed"]+d["false"], d["false"], -d["threshold"]))
        result[policy] = best["threshold"]
    return result


def scores(rows, p, events, policies):
    result = audit.diagnostics(rows, p, policies["balanced"], events)
    known = [i for i, r in enumerate(rows) if r["event"] or r["n"] >= old.H]
    precision, recall, thresholds = precision_recall_curve(
        [int(rows[i]["event"]) for i in known], p[known, -1])
    result["rolling_pr"] = dict(precision=precision.tolist(), recall=recall.tolist(),
                                thresholds=thresholds.tolist())
    result["policies"] = {k: tally(rows, p, events, t) for k, t in policies.items()}
    result["thresholds"] = [tally(rows, p, events, t) for t in GRID]
    return result


def forecasts(rows, v1, v2):
    return {"v1": old.curves(v1["models"]["age"], "age", rows),
            "v2": old.curves(v2["models"]["F"], "context", study.matrix(rows, "F")),
            "pooled": old.curves(v1["models"]["baseline"], "baseline", rows)}


def with_offsets(pred, shifts):
    return {**pred, **{k+"_cal": apply_offset(pred[k], s) for k, s in shifts.items()}}


def timing_record(trigger, row, cutoff, completed, stop_time):
    """Compare two distinct targets. A pit lap timing line is only a response proxy."""
    t = trigger["time"]
    if not cutoff <= completed < t or trigger["lap"] != row["lap"]:
        return None
    y = trigger["y"]
    if y and (not stop_time or stop_time <= t+15):
        y = None
    return dict(session=row["session"], car=row["car"], lap=row["lap"], mode=trigger["mode"],
                time=t, lead_seconds=t-completed, target_two=y,
                target_current=None if y is None else int(y and row["n"] == 1),
                seconds_to_line=stop_time-t if y and stop_time else None)


def live_snapshot(ctx, trigger, lap):
    """Refresh only backward-joined traffic. Never use the unfinished lap's sectors or time."""
    t = trigger["time"]
    traffic, times = ctx.traffic(trigger["car"], t, stamp(lap["start_utc"]), lap["lap_s"])
    if any(x is not None and x > t for x in times.values()):
        raise ValueError("Future traffic observation")
    features = trigger["features"].copy()
    for name in ("response", "rival"):
        part = features[name].copy()
        for key in ("position", "ahead_s", "behind_s", "gap_missing", "close_exit"):
            part.pop(key, None)
            if key in traffic:
                part[key] = traffic[key]
        if name == "rival" and "ahead_s" in traffic:
            part["close_exit"] = int(traffic["ahead_s"] <= 2 and bool(part["recent_exits"]))
        features[name] = part
    return features, times


def reactions(db, rows, triggers, v2, pred):
    index = {(r["session"], r["car"], r["lap"]): i for i, r in enumerate(rows)}
    laps = {(r["session_key"], r["driver_number"], r["lap_number"]): dict(r)
            for key in {r["session"] for r in rows}
            for r in db.execute("SELECT * FROM laps WHERE session_key=?", (key,))}
    records, contexts = [], {}
    for trigger in triggers:
        key = trigger["session"], trigger["car"], trigger["lap"]
        i = index[key]
        r, lap = rows[i], laps[key]
        completed = study.finish(lap)
        stop = study.finish(laps.get((*key[:2], key[2]+r["n"]), {})) if r["event"] else None
        cutoff = completed-15 if lap["sector_residual_s"] is not None else study.stamp(lap["start_utc"])
        record = timing_record(trigger, r, cutoff, completed, stop)
        if record:
            if key[0] not in contexts:
                feeds = {name: old.read(db, key[0], name) for name in old.FEEDS}
                contexts[key[0]] = Context(key[0], feeds, [])
            live, times = live_snapshot(contexts[key[0]], trigger, lap)
            record.update(live_traffic=study.v2.reaction(v2, live)["probability"], stamps=times)
            # At the next completed lap only one step of the original target remains.
            following = (*key[:2], key[2]+1)
            j = index.get(following)
            if j is not None and record["target_current"] == 0:
                nxt = laps[following]
                end = study.finish(nxt)
                buffered = end-15 if nxt["sector_residual_s"] is not None else stamp(nxt["start_utc"])
                if buffered >= trigger["time"]:
                    record["post_lap_v2"] = float(pred["v2"][j, 0])
            record.update(pre_v1=float(pred["v1"][i, 1]), pre_v2=float(pred["v2"][i, 1]),
                          announcement=study.v2.reaction(v2, trigger["features"])["probability"])
            records.append(record)
    return records


def timing_scores(records):
    report = {}
    for mode in ("sc", "vsc", "red"):
        subset = [r for r in records if r["mode"] == mode]
        known = [r for r in subset if r["target_two"] is not None]
        item = dict(origins=len(subset), n=len(known), events=len({(r["session"], r["time"]) for r in subset}),
                    positive=sum(r["target_two"] for r in known),
                    current=sum(r["target_current"] for r in known))
        for field in ("pre_v1", "pre_v2", "announcement", "live_traffic"):
            pairs = [(r["target_two"], r[field]) for r in known if r[field] is not None]
            if pairs:
                y, p = np.array(pairs).T
                item[field] = dict(n=len(p), mean=float(p.mean()), **old.calibration(y, p))
        later = [(r["target_two"], r["post_lap_v2"]) for r in known if "post_lap_v2" in r]
        if later:
            y, p = np.array(later).T
            item["post_lap_v2"] = dict(n=len(p), positive=int(y.sum()), mean=float(p.mean()),
                                       **old.calibration(y, p))
        report[mode] = item
    return report
