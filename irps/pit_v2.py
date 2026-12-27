"""Causal pit-v2 features and experimental inference."""
from collections import defaultdict
from statistics import median

import numpy as np

from .pit import H, bounds, curves, opportunity
from .pit_events import constraints, finish

VERSION = "pit-v2"
TRIGGERS = {"SAFETY CAR DEPLOYED": "sc", "VIRTUAL SAFETY CAR DEPLOYED": "vsc",
            "RED FLAG": "red"}


def history(samples):
    """Shrink group timing toward global progress. Only pre-fit races are supplied."""
    groups = defaultdict(list)
    for row in samples:
        for field in ("driver", "team", "circuit", "compound"):
            groups[field, row[field]].append(row["progress"])
    center = median(r["progress"] for r in samples)
    return dict(center=center, timing={k: (sum(v)+12*center)/(len(v)+12)
                                      for k, v in groups.items()},
                lane=median(r["lane"] for r in samples if r.get("lane")))


def transition(control, when):
    mode, ending = control.state(when)
    for t, msg in zip(reversed(control.times), reversed(control.rows)):
        if t > when:
            continue
        if when-t > 180:
            break
        message = msg.get("message")
        if message in TRIGGERS and mode == TRIGGERS[message]:
            return mode, "deployment", int(ending)
        if message in ("TRACK CLEAR", "GREEN FLAG", "RACE RESUMED") and (
                control.state(t-.001)[0] in ("sc", "vsc", "red")):
            return mode, "restart", int(ending)
    return mode, "ongoing", int(ending)


def context(x, stream, circuit, year, control, prior, peers, at=None):
    """Supply only the subject's completed prefix and timestamped rival observations."""
    lap = x["completed_lap"]
    last = stream[-1]
    if lap != last["lap_number"] or any(r["lap_number"] > lap or
            (r["session_key"], r["driver_number"]) != (last["session_key"], last["driver_number"])
            for r in stream):
        raise ValueError("Invalid prefix")
    cutoff = at if at is not None else last["cutoff"]
    if at is not None and (not finish(last) or finish(last) > at):
        raise ValueError("Lap unavailable at announcement")
    mode, state, ending = transition(control, cutoff)
    rules = constraints(year, circuit, "Race", stream, x["remaining"])
    completed = sum(bool(a.get("pit_in") and b.get("pit_out") and
                         b["lap_number"] == a["lap_number"]+1) for a, b in zip(stream, stream[1:]))
    progress = x["progress"]
    phase = dict(compound=x["compound"], age=x["age"]+1, completed=lap, stops=completed,
                 remaining=x["remaining"], progress=progress, phase=x["phase"],
                 stint=x["stint"], last_stint=x["previous_length"],
                 closing=1/(1+x["remaining"]), opportunities=x["remaining"]//H,
                 dry_needed=rules["dry_needed"] if rules["dry_needed"] is not None else -1,
                 mature=(x["age"]+1)*progress, compound_phase=x["compound"]+"_"+x["phase"],
                 trend=np.clip(x["trend_s"], -5, 5).item())
    for field, value in (("compound", x["compound"]), ("circuit", circuit)):
        phase[field+"_timing"] = progress-prior["timing"].get((field, value), prior["center"])
    traffic = {k: x[k] for k in ("ahead_s", "behind_s", "position", "gap_missing",
                                  "relative_to_ahead_s") if k in x}
    # Historical lane duration is only a cost proxy. No observed future visit costs.
    response = dict(traffic, mode=mode, transition=state, ending=ending,
                    neutral_age=(x["age"]+1)*int(mode in ("sc", "vsc")),
                    lane_fraction=prior["lane"]/max(1, x["remaining"]))
    rival = dict(traffic)
    for field in ("driver", "team"):
        rival[field+"_timing"] = progress-prior["timing"].get((field, x[field]), prior["center"])
    recent = [r for r in peers if r["session_key"] == last["session_key"]
              and r["driver_number"] != last["driver_number"] and finish(r)
              and cutoff-180 <= finish(r) <= cutoff-5 and r.get("pit_out")]
    rival["recent_exits"] = len({r["driver_number"] for r in recent})
    if x.get("ahead_s") is not None:
        rival["close_exit"] = int(x["ahead_s"] <= 2 and bool(recent))
    return dict(phase=phase, response=response, rival=rival, rules=rules)


def design(features, arm):
    if arm not in ("C", "D", "E", "F"):
        raise ValueError("Invalid arm")
    x = features["phase"].copy()
    if arm in ("D", "F"):
        x.update(features["response"])
    if arm in ("E", "F"):
        x.update(features["rival"])
    return x


def predict(bundle, features, arm="F", horizon=H):
    if bundle["version"] != VERSION or type(horizon) != int or not 1 <= horizon <= H:
        raise ValueError("Invalid version or horizon")
    x = design(features, arm)
    if features["response"]["mode"] in ("unknown", "red") or x["remaining"] < 1:
        return dict(confidence="unknown", probability=None)
    p = curves(bundle["models"][arm], "context", [{"x": x}])[0][:min(horizon, x["remaining"])]
    return dict(confidence="low", probability=float(p[-1]), cumulative=p.tolist(),
                window=bounds(p, x["completed"]), constraints=features["rules"])


def reaction(bundle, features):
    """Two-lap response at announcement. No causal attribution."""
    mode = features["response"]["mode"]
    counts = bundle["support"].get(mode, {})
    model = bundle["reaction"]
    if (mode not in ("sc", "vsc") or features["response"]["transition"] != "deployment"
            or not model or counts.get("positive", 0) < 5 or counts.get("deployments", 0) < 2):
        return dict(confidence="unknown", probability=None, support=counts)
    p = model.predict_proba([design(features, "F")])[0, 1]
    return dict(confidence="low", probability=float(p), support=counts)


def crossover(rival, own_net, rival_net, own_traffic, rival_traffic, **assumptions):
    """Return conditional one-lap scenarios with rival stop-time mass, never win odds."""
    p = rival.get("cumulative") or []
    required = {"gap", "own_old", "rival_old", "own_fresh", "rival_fresh", "own_warmup",
                "rival_warmup", "uncertainty", "remaining", "condition"}
    if set(assumptions) != required:
        return {"status": "unknown"}
    costs = (own_net, rival_net, own_traffic, rival_traffic)
    if (len(p) < 2 or not all(isinstance(v, (int, float)) and np.isfinite(v) for v in costs)
            or not all(isinstance(v, (int, float)) and np.isfinite(v) for v in p) or not 0 <= p[0] <= p[1] <= 1
            or rival.get("confidence") == "unknown"):
        return {"status": "unknown"}
    out = opportunity(pit_delta=own_net-rival_net, traffic_delta=own_traffic-rival_traffic,
                      **assumptions)
    if out["status"] == "conditional":
        out["undercut"]["rival_step_mass"] = p[1]-p[0]
        out["overcut"]["rival_step_mass"] = p[0]
        out["outside_two_laps"] = 1-p[1]
    return out


def pit_cost(stream, lap, control):
    """Historical green in/out pair excess relative to adjacent flying laps, in seconds."""
    rows = {r["lap_number"]: r for r in stream}
    block = [rows.get(i) for i in range(lap-2, lap+4)]
    if any(not r or not finish(r) for r in block):
        return None
    before, entry, exit_lap, after = block[:2], block[2], block[3], block[4:]
    if not entry["pit_in"] or not exit_lap["pit_out"] or any(
            r["pit_in"] or r["pit_out"] for r in before+after):
        return None
    from .context import stamp
    if control.overlap(stamp(block[0]["start_utc"]), finish(block[-1])) != {"green"}:
        return None
    excess = entry["lap_s"]+exit_lap["lap_s"]-median(r["lap_s"] for r in before)-median(
        r["lap_s"] for r in after)
    return excess if excess > 0 else None
