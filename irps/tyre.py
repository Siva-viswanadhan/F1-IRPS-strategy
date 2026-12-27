"""Short-horizon competitive pace loss. No inference of physical wear."""

import math
from statistics import median

import joblib
import numpy as np

from .pace_data import features, series
from .tyre_data import issue

VERSION = "tyre-v1"
STEP = 3
LIMIT = 6


def load(path):
    """Load a trusted local model."""
    bundle = joblib.load(path)
    if bundle["version"] != VERSION:
        raise ValueError("Unsupported tyre model")
    return bundle


def window(rows):
    """Build causal inputs from a single observed stint prefix."""
    eligible = series(rows)
    if not rows or len({r.get("stint") for r in rows}) != 1:
        return None, "require one current stint"
    for i, r in enumerate(rows):
        warning = issue(r, rows[i-1] if i else None, within_set=True)
        if warning and not (i == 1 and rows[0].get("warning") == "pit timing offset"
                            and warning == "unconfirmed pit exit"):
            return None, warning
        if r.get("warning") and r["warning"] != "pit timing offset":
            return None, r["warning"]
    if not eligible or eligible[-1] is not rows[-1]:
        return None, "invalid or pit lap"
    usable = [r for r in eligible if r.get("adjusted_s") is not None and math.isfinite(r["adjusted_s"])]
    early = [r for r in usable if r["tyre_age_start_laps"] <= 6 and r["condition"] == "green"][:3]
    if len(early) < 3:
        return None, "no early green reference"
    if len(usable) < 6 or usable[-1] is not rows[-1] or usable[-1]["lap_number"]-usable[-6]["lap_number"] != 5:
        return None, "need six consecutive adjusted laps"
    tail = usable[-6:]
    last = tail[-1]
    base = median(r["adjusted_s"] for r in early)
    current = median(r["adjusted_s"] for r in tail[-3:])
    previous = median(r["adjusted_s"] for r in tail[:3])
    x = features(tail)
    x.pop("median_s")
    x.update(loss=current-base, recent=(current-previous)/3, reference=base,
             field_change=last["field_s"]-tail[0]["field_s"],
             circuit=last["circuit"], phase=last["phase"], condition=last["condition"])
    for col in ("sector1_s", "sector2_s", "sector3_s", "track_temperature", "air_temperature"):
        if last.get(col) is not None and tail[0].get(col) is not None:
            x[col+"_change"] = last[col]-tail[0][col]
    for col in ("rainfall", "ahead_near", "position", "relative_to_ahead_s"):
        if last.get(col) is not None:
            x[col] = last[col]
    return dict(x=x, interrupted=any(r["condition"] != "green" for r in tail),
                offset=any(r.get("warning") == "pit timing offset" for r in rows)), ""


def rates(bundle, x):
    """Return model rates in seconds per additional lap."""
    return {"flat": 0., "recent": x["recent"],
            "compound": bundle["rates"].get(x["compound"], 0.),
            "ridge": float(bundle["ridge"].predict([x])[0])}


def crossing(loss, rate, threshold, limit):
    """First integer crossing within supported ages, otherwise unknown."""
    return next((n for n in range(limit+1) if loss+n*rate >= threshold), None)


def estimate(bundle, completed, threshold=1., target_age=None):
    """Accept one driver's completed, context-enriched current stint in lap order."""
    if not math.isfinite(threshold) or threshold <= 0:
        raise ValueError("Threshold must be positive seconds")
    last = completed[-1] if completed else {}
    result = {k: last.get(k) for k in ("session_key", "driver_number", "lap_number",
                                       "compound", "stint", "tyre_age_start_laps")}
    result.update(confidence="unknown", warnings=[], rate_s_per_lap=None, loss_s=None,
                  remaining_laps=None, trend="unknown", threshold_s=threshold)
    state, reason = window(completed)
    if not state:
        result["warnings"].append(reason)
        return result
    x = state["x"]
    cap = bundle["support"].get(x["compound"])
    if cap is None or state["interrupted"]:
        result["warnings"].append("unsupported compound" if cap is None else "recent interruption")
        return result
    age = x["age"]
    limit = min(LIMIT, cap-age)
    if limit < 1:
        result["warnings"].append("outside training age support")
        return result
    ahead = min(STEP, limit) if target_age is None else target_age-age
    if type(ahead) is not int or not 0 <= ahead <= limit:
        result["warnings"].append("requested age outside local support")
        return result
    rate = rates(bundle, x)[bundle["selected"]]
    width = bundle["q90_rate"]
    life = crossing(x["loss"], rate, threshold, limit)
    warnings = result["warnings"]
    if x["circuit"] not in bundle["circuits"]:
        warnings.append("unseen circuit")
    if state["offset"]:
        warnings.append("pit timing offset, age as published")
    if life is None:
        warnings.append("no crossing projected within supported horizon")
    if ahead != STEP:
        warnings.append("only three-lap forecasts calibrated")
    if abs(rate) <= width:
        warnings.append("rate sign unresolved")
    result.update(model=bundle["selected"], age_limit=age+limit, target_age=age+ahead,
                  current_loss_s=x["loss"], rate_s_per_lap=rate,
                  rate_band_s_per_lap=[rate-width, rate+width],
                  loss_s=x["loss"]+ahead*rate, remaining_laps=life,
                  life_sensitivity=[crossing(x["loss"], rate+d, threshold, limit)
                                    for d in (width, -width)],
                  trend="stable" if abs(rate) < .03 else "degrading" if rate > 0 else "improving",
                  confidence="low" if warnings else "moderate")
    return result
