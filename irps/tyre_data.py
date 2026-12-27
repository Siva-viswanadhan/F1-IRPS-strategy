"""Tyre-specific lap and stint views. Preserve source ages and excluded rows."""

import sqlite3
from collections import defaultdict
from contextlib import closing
from statistics import median

from .context import Context, FEEDS, STATES, stamp
from .pace_data import dataset, valid
from .pace_v2 import KEYS
from .source import OpenF1

COMPOUNDS = {"HARD", "MEDIUM", "SOFT", "WET", "INTERMEDIATE"}


def issue(row, prev=None, within_set=False):
    """Check observed boundaries without shifting ages to fit pit records."""
    if row.get("compound") not in COMPOUNDS:
        return "unknown compound"
    for col, minimum in (("stint", 1), ("tyre_age_start_laps", 0)):
        if type(row.get(col)) is not int or row[col] < minimum:
            return "invalid " + col
    if prev is None:
        return "" if within_set or row["lap_number"] == 1 else "incomplete start"
    if row["lap_number"] != prev["lap_number"] + 1:
        return "lap gap"
    if prev.get("stint") != row["stint"]:
        if prev.get("stint") is None or row["stint"] != prev["stint"] + 1:
            return "stint discontinuity"
        if not (prev.get("pit_in") and row.get("pit_out")):
            return "pit timing offset" if row.get("pit_in") else "unconfirmed change"
    elif (prev.get("compound") != row["compound"] or
          prev.get("tyre_age_start_laps") != row["tyre_age_start_laps"] - 1):
        return "set inconsistency"
    elif row.get("pit_out") and not (prev.get("pit_in") and prev.get("warning") == "pit timing offset"):
        return "unconfirmed pit exit"
    return ""


def decorate(rows, ctx):
    """Build a trailing field reference from rivals finished before lap start."""
    finishes = []
    for r in rows:
        start = stamp(r["start_utc"])
        r["usable"] = valid(r) and start is not None
        r["condition"] = "unknown"
        if not r["usable"]:
            continue
        w, flags, traffic, audit = ctx.at(r)
        modes = {k for k in STATES if flags["during_"+k] or flags["flag_"+k]}
        r.update({**w, **traffic}, context_cutoff=audit["cutoff"], weather_time=audit["weather"],
                 condition=next(m for m in STATES if m in modes))
        if r["condition"] == "green":
            finishes.append((start + r["lap_s"], r["driver_number"], r["lap_s"]))
    finishes.sort()
    latest = {}
    i = 0
    for r in sorted((r for r in rows if r["usable"]), key=lambda r: r["start_utc"]):
        start = stamp(r["start_utc"])
        while i < len(finishes) and finishes[i][0] <= start - 5:
            end, car, time = finishes[i]
            latest[car] = (end, time)
            i += 1
        peers = [time for car, (end, time) in latest.items()
                 if car != r["driver_number"] and start - end <= 180]
        r["peer_count"] = len(peers)
        if len(peers) >= 5:
            r["field_s"] = median(peers)
            r["adjusted_s"] = r["lap_s"] - r["field_s"]


def build(root):
    """Read the existing SQLite and OpenF1 cache. Return laps and provenance."""
    db_path = root / "processed/history.sqlite3"
    races = dataset(db_path, KEYS)
    source = OpenF1(root)
    result = []
    with closing(sqlite3.connect(db_path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for race in races:
            key = race["key"]
            race.pop("samples")
            feeds = {}
            for name in FEEDS:
                feeds[name], meta = source.get(name, session_key=key)
                race["hashes"][name] = meta["sha256"]
            rows = [dict(r, circuit=race["circuit"], season=int(race["start"][:4]))
                    for r in db.execute("SELECT * FROM laps WHERE session_key=? "
                                        "ORDER BY driver_number,lap_number", (key,))]
            prev = None
            for r in rows:
                if prev and prev["driver_number"] != r["driver_number"]:
                    prev = None
                r["warning"] = issue(r, prev)
                r["phase"] = "early" if r["lap_number"] <= 15 else "middle" if r["lap_number"] <= 40 else "late"
                prev = r
            decorate(rows, Context(key, feeds, [r for r in rows if valid(r)]))
            result.extend(rows)
    if [r["key"] for r in races] != KEYS:
        raise ValueError("Race order changed")
    return result, races


def stints(rows):
    """Group supplied set IDs within each driver-session. Never infer a missing ID."""
    groups = defaultdict(list)
    for r in rows:
        if r.get("stint") is not None:
            groups[r["session_key"], r["driver_number"], r["stint"]].append(r)
    return list(groups.values())
