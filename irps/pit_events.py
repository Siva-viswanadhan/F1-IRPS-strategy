"""Race rules, prefix constraints and retrospective evidence. Never feed outcomes to a model."""
from collections import Counter
from math import ceil

from .context import stamp
from .tyre_data import COMPOUNDS

# Applicability and primary sources in PIT_V2.md. No extrapolation across years.
RULES = {
    (2025, "Race"): {"dry": 2, "source": "FIA 2025 issue 4"},
    (2026, "Race"): {"dry": 2, "source": "FIA 2026 B issue 05"},
}
SPECIAL = {
    (2025, "Monaco", "Race"): {"sets": 3},
    (2025, "Monte Carlo", "Race"): {"sets": 3},
    (2025, "Lusail", "Race"): {"limit": 25},
    (2025, "Lusail", "Sprint"): {"limit": 25},
}


def constraints(year, circuit, session, prefix, remaining, counted=None, proposed=None):
    """Lower bounds assuming a full-distance finish with no later wet exemption."""
    rule = {**RULES.get((year, session), {}), **SPECIAL.get((year, circuit, session), {})}
    if year == 2026 and circuit in ("Monaco", "Monte Carlo"):
        rule = {}  # Special case not verified for the event.
    compounds = {r.get("compound") for r in prefix}
    clean = bool(prefix) and compounds <= set(COMPOUNDS) and all(
        r["lap_number"] == i and r.get("stint") is not None for i, r in enumerate(prefix, 1))
    need = sets = capacity = None
    if clean and "dry" in rule:
        need = 0 if compounds & {"WET", "INTERMEDIATE"} else max(0, rule["dry"]-len(compounds))
    if clean and "sets" in rule:
        # Different stint numbers alone cannot identify refitted physical sets.
        sets = max(0, rule["sets"]-len({r["stint"] for r in prefix}))
    if "limit" in rule and counted is not None:
        if type(counted) is not int or counted < 0:
            raise ValueError("Invalid cumulative set usage")
        capacity = rule["limit"]-counted
    extra = None if capacity is None else ceil(max(0, remaining-capacity)/rule["limit"])
    return dict(rule=rule, dry_needed=need, sets_lower_bound=sets, extra_sets=extra,
                capacity=capacity, exceeds_limit=None if proposed is None or capacity is None
                else proposed > capacity)


def finish(r):
    start = stamp(r.get("start_utc"))
    return start+r["lap_s"] if start and (r.get("lap_s") or 0) > 0 else None


def reconstruct(key, stream, pits, result, control):
    """One ordered car stream. Preserve raw multiplicity, expose time conflicts."""
    car = stream[0]["driver_number"]
    by = {r["lap_number"]: r for r in stream}
    if len(by) != len(stream) or any((r["session_key"], r["driver_number"]) != (key, car)
                                     for r in stream):
        raise ValueError("Duplicate lap or mixed stream")
    identity = len({r.get("driver") for r in stream if r.get("driver")}) == 1
    counts = Counter(p.get("lap_number") for p in pits)
    events = []

    def add(lap, kind, quality="uncertain", **evidence):
        events.append(dict(session=key, car=car, lap=lap, kind=kind, quality=quality, **evidence))

    for p in sorted(pits, key=lambda x: x.get("date") or ""):
        lap = p.get("lap_number")
        if not isinstance(lap, int) or lap not in by or p.get("driver_number") != car or (
                p.get("session_key") != key):
            add(lap, "unlinked", raw=p)
            continue
        a, b, c = by.get(lap-1, {}), by[lap], by.get(lap+1, {})
        t, end = stamp(p.get("date")), finish(b)
        out = stamp(c.get("start_utc"))
        lane = p.get("lane_duration")
        delta = t-end if t and end else None
        # OpenF1 date can fall on either side of the timing line. Never infer exact entry.
        conflict = (delta is not None and not -10 <= delta <= max(60, (lane or 0)+10)
                    or out and end and out < stamp(b["start_utc"]))
        mode = control.state(end)[0] if end else "unknown"
        evidence = dict(date=p.get("date"), offset_s=delta, entry=bool(b.get("pit_in")),
                        exit_lap=lap+1 if c.get("pit_out") else None, exit_lap_start=c.get("start_utc"),
                        condition=mode, service_s=p.get("stop_duration"), lane_s=lane)
        kind, quality = "unresolved", "uncertain"
        if counts[lap] > 1:
            kind = "multiple"
        elif not identity or not b.get("driver") or conflict or not b.get("pit_in"):
            kind = "conflict"
        elif not c.get("pit_out"):
            kind = "terminal" if not c else "missing_exit"
        elif b.get("stint") is not None and c.get("compound") in COMPOUNDS:
            if c.get("stint") == b["stint"]+1:
                kind = "red_change" if mode == "red" else "change"
                quality = "confirmed" if (t and end and out and b.get("compound") in COMPOUNDS
                                          and mode != "red") else "inferred"
            elif c.get("stint") == b["stint"] and c["compound"] == b.get("compound"):
                if a.get("stint") == b["stint"]-1:
                    kind, quality = "entry_aligned", "inferred"
                elif p.get("stop_duration") == 0:
                    kind, quality = "possible_drive_through", "inferred"
                else:
                    kind = "no_set_evidence"
        add(lap, kind, quality, **evidence)
    for lap, r in by.items():
        prev = by.get(lap-1, {})
        if r.get("pit_in") and not counts[lap]:
            add(lap, "missing_record")
        if r.get("pit_out") and not counts[lap-1]:
            add(lap, "orphan_exit")
        if prev and not counts[lap-1] and not counts[lap] and (
                prev.get("stint") != r.get("stint") or prev.get("compound") != r.get("compound")):
            t, u = stamp(prev.get("start_utc")), finish(r)
            if t and u and "red" in control.overlap(t, u) and r.get("compound") in COMPOUNDS and (
                    prev.get("stint") is not None and r.get("stint") == prev["stint"]+1):
                add(lap, "red_change", "inferred")
            else:
                add(lap, "boundary")
    if result.get("dnf"):
        add(max(by), "retirement", "confirmed")
    elif result.get("number_of_laps") != max(by):
        add(max(by), "incomplete")
    return events


def relabel(row, events):
    """Preserve v1 censoring. Downgrade suspect positives and censor earlier conflicts."""
    n = row["n"]
    reason = row["reason"]
    if row["event"]:
        at = events.get(row["lap"]+n, [])
        if not any(v["kind"] == "change" and v["quality"] == "confirmed" for v in at):
            n, reason = n-1, "unconfirmed"
    for i in range(1, n+1):
        if any(v["kind"] not in ("change", "retirement", "incomplete")
               for v in events.get(row["lap"]+i, [])):
            n, reason = i-1, "uncertain"
            break
    return dict(row, n=n, reason=reason, event=reason == "change")
