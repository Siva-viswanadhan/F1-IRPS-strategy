"""Six-lap forecasts of observed tyre-change visits and conditional time comparisons."""

from math import isfinite
from statistics import median

import numpy as np

from . import tyre, tyre_life
from .pace_data import features, series, valid
from .tyre_data import COMPOUNDS

H = 6
VERSION = "pit-v1"


def event(rows, i):
    """Classify a visit using subsequent evidence for labels only."""
    r = rows[i]
    if not r.get("pit_in"):
        return None
    if i+1 >= len(rows):
        return "terminal_visit"
    after = rows[i+1]
    if (after["lap_number"] != r["lap_number"]+1 or not after.get("pit_out")
            or r.get("stint") is None or after.get("stint") is None
            or after.get("compound") not in COMPOUNDS):
        return "uncertain_visit"
    if after["stint"] == r["stint"]:
        return "no_set_evidence"
    return "change" if after["stint"] == r["stint"]+1 else "uncertain_visit"


def follow(rows, i, end):
    """Observe at most H contiguous steps, stopping at ambiguous records."""
    origin = rows[i]
    for step in range(1, H+1):
        j = i+step
        if j >= len(rows):
            return step-1, end
        r = rows[j]
        if r["lap_number"] != origin["lap_number"]+step:
            return step-1, "gap"
        if r.get("red") or r.get("condition") == "red":
            return step-1, "red"
        visit = event(rows, j)
        if visit:
            return (step if visit == "change" else step-1), visit
        if r.get("pit_in") is None or r.get("pit_out") or r.get("stint") != origin["stint"]:
            if end == "retirement" and r.get("stint") is None and j == len(rows)-1:
                return step-1, end
            return step-1, "uncertain_boundary"
    return H, "complete"


def snapshot(rows, distance, life, history):
    """Create an origin from a single driver's completed, enriched lap prefix."""
    eligible = series(rows)
    if not eligible or eligible[-1] is not rows[-1]:
        raise ValueError("A completed non-pit timing lap is required")
    r = rows[-1]
    if r.get("red") or r.get("condition") in ("red", "unknown", None):
        raise ValueError("Race state unavailable or suspended")
    if r.get("compound") not in COMPOUNDS or r.get("stint") is None:
        raise ValueError("Missing tyre information")
    if type(r.get("tyre_age_start_laps")) is not int or r["tyre_age_start_laps"] < 0:
        raise ValueError("Missing or invalid tyre age")
    lap = r["lap_number"]
    if distance <= lap:
        raise ValueError("No scheduled distance remaining")
    current = [a for a in rows if a.get("stint") == r["stint"]]
    prev = [a for a in rows if a.get("stint") == r["stint"]-1]
    x = features([a for a in current if valid(a)])
    x.pop("median_s")
    x.update(progress=lap/distance, remaining=distance-lap, phase=r["phase"],
             condition=r["condition"], previous_length=len(prev) if prev else -1,
             gap_missing=int(r.get("ahead_s") is None))
    for key in ("position", "places_gained", "ahead_s", "behind_s", "relative_to_ahead_s",
                "air_temperature", "track_temperature", "rainfall", "track_temperature_change"):
        if r.get(key) is not None:
            x[key] = r[key]
    for key in ("driver", "team"):
        if x[key] in history[key]:
            x["prior_"+key] = history[key][x[key]]
    loss = tyre.estimate(life["v1"], current)
    timing = tyre_life.predict(life, current)
    warnings = list(loss["warnings"])
    if x["gap_missing"]:
        warnings.append("gap unavailable")
    if x["compound"] in ("SOFT", "WET", "INTERMEDIATE"):
        warnings.append("tyre-life input withheld for weak or unsupported compound")
    elif timing["probability"] is not None and loss["loss_s"] is not None:
        x.update(life_p=timing["probability"], loss=loss["loss_s"], rate=loss["rate_s_per_lap"])
        warnings.append("experimental low-confidence tyre inputs")
    if "life_p" not in x:
        warnings.append("no supported life probability")
    return dict(x=x, warnings=warnings, loss_s=loss["loss_s"], age_target=loss.get("target_age"),
                pace_s=median(a["lap_s"] for a in eligible[-3:]))


def inputs(x, step, arm):
    """Freeze an origin throughout the discrete hazard horizon."""
    y = dict(x, step=str(step), projected_age=x["age"]+step)
    if arm != "life":
        for key in ("life_p", "loss", "rate"):
            y.pop(key, None)
    if arm != "competitor":
        for key in ("driver", "team", "prior_driver", "prior_team"):
            y.pop(key, None)
    if arm == "age":
        y = {k: y[k] for k in ("compound", "age", "step", "projected_age")}
    return y


def curves(model, arm, samples):
    if arm == "baseline":
        return np.tile(model, (len(samples), 1))
    matrix = [inputs(r["x"], i, arm) for r in samples for i in range(1, H+1)]
    if isinstance(model, tuple):
        raw, calibration = model
        logits = raw.decision_function(matrix).reshape(-1, 1)
        hazard = calibration.predict_proba(logits)[:, 1].reshape(-1, H)
    else:
        hazard = model.predict_proba(matrix)[:, 1].reshape(-1, H)
    return 1-np.cumprod(1-hazard, axis=1)


def bounds(cdf, lap):
    """Conditional P10, P25–P75, P50 and P90 given a stop in the horizon."""
    if not len(cdf) or cdf[-1] <= 0:
        return None
    def q(p):
        return lap+1+int(np.searchsorted(cdf, p*cdf[-1]))
    return dict(earliest=q(.1), preferred=[q(.25), q(.75)], median=q(.5), latest=q(.9))


def predict(bundle, rows, distance, horizon=H, competitor=False):
    """Use only the subject driver's observed prefix; no future follow-up needed."""
    if bundle["version"] != VERSION or type(horizon) is not int or not 1 <= horizon <= H:
        raise ValueError("Incompatible bundle or horizon")
    try:
        state = snapshot(rows, distance, bundle["life"], bundle["history"])
    except ValueError as exc:
        return dict(probability=None, window=None, confidence="unknown", warnings=[str(exc)])
    x = state["x"]
    arm = "competitor" if competitor else bundle["selected"]
    n = min(horizon, x["remaining"])
    cdf = curves(bundle["models"][arm], arm, [state])[0][:n]
    if arm in ("age", "baseline"):
        state["warnings"].append("selected forecast excludes context and tyre-life inputs")
    if x["compound"] == "HARD" or x["condition"] == "sc":
        state["warnings"].append("no positive alerts detected correctly in this test subgroup")
    if x["compound"] in ("INTERMEDIATE", "WET"):
        state["warnings"].append("no held-out wet-compound validation")
    if cdf[-1] < .2:
        state["warnings"].append("low probability of any stop in horizon")
    if n < horizon:
        state["warnings"].append("truncated at scheduled finish")
    return dict(model=arm, confidence="low", probability=float(cdf[-1]), horizon=n,
                pace_s=state["pace_s"], life_probability=x.get("life_p"),
                cumulative=cdf.tolist(), window=bounds(cdf, x["completed_lap"]),
                stint=x["stint"], compound=x["compound"], age=x["age"], condition=x["condition"],
                loss_s=state["loss_s"], loss_age=state["age_target"], warnings=state["warnings"])


def opportunity(gap, own_old, rival_old, own_fresh, rival_fresh, own_warmup, rival_warmup,
                pit_delta, traffic_delta, uncertainty, remaining, condition):
    """Signed gap after both cars stop one lap apart. All time inputs in seconds."""
    values = (gap, own_old, rival_old, own_fresh, rival_fresh, own_warmup, rival_warmup,
              pit_delta, traffic_delta, uncertainty, remaining)
    if (condition != "green" or any(type(v) not in (float, int) or not isfinite(v) for v in values)
            or remaining < 3 or gap < 0 or min(own_old, rival_old, own_fresh, rival_fresh) <= 0
            or uncertainty < 0):
        return {"status": "unknown"}
    common = gap+pit_delta+traffic_delta
    # Three comparable lap equivalents: old, crossover, then fresh.
    base = common + own_old-rival_old + own_fresh-rival_fresh + own_warmup-rival_warmup
    result = {"status": "conditional", "own_out_equivalent": own_fresh+own_warmup,
              "rival_out_equivalent": rival_fresh+rival_warmup}
    for name, delta in (("undercut", own_fresh-rival_old), ("overcut", own_old-rival_fresh)):
        value = base+delta
        result[name] = dict(gap_s=value, range_s=[value-uncertainty, value+uncertainty])
    return result


def compare_rival(own, rival, distance, **assumptions):
    """Combine two synchronized driver prefixes with explicit scenario inputs."""
    if not own or not rival:
        return {"status": "unknown"}
    a, b = own[-1], rival[-1]
    if (a["session_key"] != b["session_key"] or a["driver_number"] == b["driver_number"]
            or a["lap_number"] != b["lap_number"] or not a.get("position")
            or b.get("position") != a["position"]-1 or b.get("condition") != "green"
            or a.get("context_cutoff") is None or b.get("context_cutoff") is None
            or not 0 <= a["context_cutoff"]-b["context_cutoff"] <= 12
            or not valid(a) or not valid(b)):
        return {"status": "unknown"}
    pace_a, pace_b = series(own), series(rival)
    if min(len(pace_a), len(pace_b)) < 3:
        return {"status": "unknown"}
    return opportunity(gap=a.get("ahead_s"), own_old=median(r["lap_s"] for r in pace_a[-3:]),
                       rival_old=median(r["lap_s"] for r in pace_b[-3:]),
                       remaining=distance-a["lap_number"], condition=a["condition"], **assumptions)
