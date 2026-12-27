"""Landmark survival for the next competitive-loss crossing on the current set."""

from collections import Counter

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .tyre import LIMIT, rates, window

VERSION = "tyre-v2"
BREAKS = {"yellow", "sc", "vsc", "red", "unknown"}


def follow(rows, states, i, threshold, end):
    """Return observed at-risk steps, event flag and reason; no imputed endpoint."""
    for step in range(1, LIMIT + 1):
        j = i + step
        if j == len(rows):
            return step-1, False, end
        r = rows[j]
        if r["lap_number"] != rows[i]["lap_number"] + step:
            return step-1, False, "data_gap"
        if r.get("pit_in") or r.get("pit_out"):
            return step-1, False, "pit"
        if r.get("condition") in BREAKS:
            return step-1, False, r["condition"]
        if not states[j] or states[j]["interrupted"]:
            return step-1, False, "data_gap"
        if states[j]["x"]["loss"] >= threshold:
            return step, True, "crossed"
    return LIMIT, False, "complete"


def origin(v1, state, threshold, horizon):
    """Use only the current v1 state and frozen training support."""
    x = state["x"]
    if state["interrupted"]:
        return None, "interrupted_or_restart"
    if x["compound"] not in v1["support"]:
        return None, "unsupported_compound"
    if x["loss"] >= threshold:
        return None, "already_above"
    if x["age"] + horizon > v1["support"][x["compound"]]:
        return None, "age_limit"
    return dict(margin=threshold-x["loss"], age=x["age"], compound=x["compound"],
                slope=x["recent"], rate=rates(v1, x)[v1["selected"]],
                spread=x["spread_s"], near=x.get("ahead_near", -1),
                rain=x.get("rainfall", -1), track_delta=x.get("track_temperature_change", 0)), ""


def landmarks(rows, v1, threshold, end):
    """Each eligible below-threshold prefix starts a new risk interval."""
    windows = [window(rows[:i+1]) for i in range(len(rows))]
    states = [w[0] for w in windows]
    labels, exclusions = [], Counter()
    prior = False
    for i, (state, reason) in enumerate(windows):
        if not state:
            exclusions[reason] += 1
            continue
        x, reason = origin(v1, state, threshold, LIMIT)
        if not x:
            if reason == "already_above" and not prior:
                reason = "left_uncertain"
            exclusions[reason] += 1
            prior |= reason in ("already_above", "left_uncertain")
            continue
        prior = True
        n, event, why = follow(rows, states, i, threshold, end)
        r = rows[i]
        labels.append(dict(x=x, n=n, event=event, reason=why, session=r["session_key"],
                           driver=r["driver_number"], lap=r["lap_number"], stint=r["stint"],
                           circuit=r["circuit"], compound=x["compound"],
                           weather={0: "dry", 1: "rain"}.get(x["rain"], "missing"),
                           track="changing" if abs(x["track_delta"]) >= 1 else "steady_or_missing"))
    return labels, exclusions


def km(rows):
    """Product-limit CDF with right-censoring after the last observable step."""
    survival, curve = 1., []
    for step in range(1, LIMIT+1):
        risk = sum(r["n"] >= step for r in rows)
        events = sum(r["event"] and r["n"] == step for r in rows)
        if not risk:
            raise ValueError("No observations at risk for this horizon")
        survival *= 1-events/risk
        curve.append(1-survival)
    return curve


def inputs(x, step, arm):
    """Step and origin variables only. Follow-up length is never an input."""
    row = dict(step=str(step), margin=x["margin"], age=x["age"], compound=x["compound"],
               slope=x["slope"], spread=x["spread"], near=x["near"])
    if arm == "D":
        row.update(rate=x["rate"], projected_margin=x["margin"]-step*x["rate"])
    return row


def fit(rows, arm):
    """Pool observed person-laps in a discrete-time conditional hazard model."""
    if arm == "B":
        return km(rows)
    X, y = [], []
    for r in rows:
        for step in range(1, r["n"]+1):
            X.append(inputs(r["x"], step, arm))
            y.append(int(r["event"] and r["n"] == step))
    if len(set(y)) < 2:
        raise ValueError("Need both observed events and event-free steps")
    return make_pipeline(DictVectorizer(sparse=False), StandardScaler(),
                         LogisticRegression(C=.05, max_iter=500, random_state=42)).fit(X, y)


def curves(model, arm, rows):
    """Return cumulative event probabilities for steps one through six."""
    if arm == "B":
        return np.tile(model, (len(rows), 1))
    X = [inputs(r["x"], step, arm) for r in rows for step in range(1, LIMIT+1)]
    hazards = model.predict_proba(X)[:, 1].reshape(-1, LIMIT)
    return 1-np.cumprod(1-hazards, axis=1)


def quantile(curve, q):
    return next((i for i, p in enumerate(curve, 1) if p >= q), None)


def predict(bundle, completed, horizon=LIMIT):
    """Return a probability curve conditional on continued green running."""
    if bundle["version"] != VERSION or type(horizon) is not int or not 1 <= horizon <= LIMIT:
        raise ValueError("Incompatible version or horizon")
    state, why = window(completed)
    x = None
    if state:
        x, why = origin(bundle["v1"], state, bundle["threshold"], LIMIT)
    if x is None or x["compound"] not in bundle["compounds"]:
        return dict(confidence="unknown", reason=why or "insufficient compound support",
                    probability=None, remaining_laps=None)
    arm = bundle["selected"]
    curve = curves(bundle["models"][arm], arm, [{"x": x}])[0][:horizon]
    return dict(confidence="low", model=arm, threshold=bundle["threshold"], horizon=horizon,
                probability=float(curve[-1]), cumulative=curve.tolist(),
                remaining_laps=quantile(curve, .5),
                quartiles=[quantile(curve, q) for q in (.25, .75)],
                alarm=bool(curve[-1] >= bundle["cutoffs"][arm]) if horizon == LIMIT else None,
                rate_s_per_lap=x["rate"], offset=state["offset"])
