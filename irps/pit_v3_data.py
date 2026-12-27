"""Read-only audit of both stores. Keep acquisition separate from benchmark replay."""
import hashlib
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

from . import pit_v2_eval as study
from . import pit_validation as audit
from .context import stamp
from .pace_data import valid
from .pit_eval import read

OUT = Path("artifacts/pit-v3")
NEW = OUT/"archive/processed/history.sqlite3"
EXTRA = (9655, 9636, 9979)
DISTANCE = {9888: 56, 9877: 71, 11307: 66, 11315: 71, 11326: 52, 11342: 70}
V2_HASH = "95df1e58155ab780cd7c5e05e5bf7d7d2916062f2285e5f25819018fe3decee0"


def database(path):
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return closing(db)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def guard():
    audit.verify()
    if digest(study.OUT/"model.joblib") != V2_HASH:
        raise ValueError("Pit v2 model changed")
    for name, expected in study.INDEPENDENT.items():
        if digest(audit.ROOT/name) != expected:
            raise ValueError("Independent archive changed")
    return {str(p): digest(p) for folder in (study.old.OUT, audit.ROOT, study.OUT)
            for p in folder.rglob("*") if p.is_file()}


def inspect(db, key, added):
    meta, control, streams, events = study.source(db, key)
    laps = [r for stream in streams.values() for r in stream]
    roster = {r["driver_number"] for r in read(db, key, "drivers")}
    sources = [dict(r) for r in db.execute("SELECT * FROM sources WHERE session_key=?", (key,))]
    pits = read(db, key, "pit")
    stints = read(db, key, "stints")
    bad_ids = {r.get("driver_number") for r in laps+pits+stints}-roster
    invalid = sum(r["lap_number"] <= 0 or not r.get("driver") for r in laps)
    gaps = sum(b["lap_number"] != a["lap_number"]+1 for stream in streams.values()
               for a, b in zip(stream, stream[1:]))
    unsafe = [(a["driver_number"], a["lap_number"]) for stream in streams.values()
              for a, b in zip(stream, stream[1:]) if valid(a) and a["start_utc"] and b["start_utc"]
              and stamp(a["start_utc"])+(a["lap_s"]-15 if a["sector_residual_s"] is not None else 0)
              >= stamp(b["start_utc"])]
    start, end = stamp(meta["date_start"]), stamp(meta["date_end"])
    missing = len(read(db, key, "race_control"))-len(control.times)
    early_weather = sum(t < start-5400 and r["message"].startswith("AIR TEMPERATURE")
                        for t, r in zip(control.times, control.rows))
    outside = sum(not start-5400 <= t <= end+3600 for t in control.times)-early_weather
    triggers = Counter(study.v2.TRIGGERS[r["message"]] for r in control.rows
                       if r["message"] in study.v2.TRIGGERS)
    raw = [v for v in events if "entry" in v or "raw" in v]
    quality = Counter(v["quality"] for v in raw)
    confirmed = sum(v["kind"] == "change" and v["quality"] == "confirmed" for v in raw)
    if len(raw) != len(pits):
        raise ValueError(f"Missing pit ledger entries {key}")
    return dict(key=key, added=added, start=meta["date_start"], circuit=meta["circuit_short_name"],
                season=meta["year"], laps=len(laps), cars=len(streams), gaps=gaps,
                bad_ids=list(bad_ids), invalid=invalid, unsafe=unsafe, stints=len(stints),
                tyre_missing=sum(r["compound"] is None or r["stint"] is None or
                                 r["tyre_age_start_laps"] is None for r in laps),
                time_missing=sum(not r["start_utc"] or not r["lap_s"] for r in laps),
                pits=len(pits), confirmed=confirmed, inferred=quality["inferred"],
                uncertain=quality["uncertain"], kinds=Counter(v["kind"] for v in events),
                control=len(control.times), missing=missing, outside=outside, triggers=triggers,
                early_weather=early_weather,
                control_ok=bool(control.times) and not (missing or outside),
                sources=sources, evidence=events)


def coverage():
    report = {}
    for path in (audit.DB, NEW):
        if not path.exists():
            continue
        with database(path) as db:
            for key, in db.execute("SELECT DISTINCT session_key FROM laps"):
                if key in report:
                    raise ValueError("Duplicate race across stores")
                report[key] = inspect(db, key, path == NEW)
    OUT.mkdir(parents=True, exist_ok=True)
    audit.dump(OUT/"coverage.json", report)
    return report


if __name__ == "__main__":
    guard()
    for k, r in coverage().items():
        print(k, r["pits"], r["confirmed"], r["inferred"], r["uncertain"],
              r["control"], r["outside"], r["unsafe"][:3], r["triggers"])
