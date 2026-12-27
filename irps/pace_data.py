"""As-of features and labels from the existing SQLite lap store."""

import json
import math
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from statistics import median

from .normalize import utc


def valid(row: dict) -> bool:
    """Eligibility for the pace series, independent of later lap times."""
    time = row.get("lap_s")
    return (row["lap_number"] > 1 and row.get("pit_in") == 0 and row.get("pit_out") == 0
            and type(time) in (int, float) and math.isfinite(time) and time > 0
            and abs(row.get("sector_residual_s") or 0) <= 0.01)


def features(history: list) -> dict:
    """Use the last three eligible observations through the forecast origin."""
    if not history:
        raise ValueError("No eligible completed lap")
    recent = history[-3:]
    last = recent[-1]
    times = [r["lap_s"] for r in recent]
    center = median(times)
    return dict(
        driver=last.get("driver") or "unknown", team=last.get("team") or "unknown",
        compound=last.get("compound") or "unknown",
        age=last.get("tyre_age_start_laps") if last.get("tyre_age_start_laps") is not None else -1,
        stint=last.get("stint") or -1, completed_lap=last["lap_number"],
        history_size=len(times), median_s=center, last_delta_s=times[-1] - center,
        trend_s=times[-1] - times[0], spread_s=max(times) - min(times),
    )


def series(rows: list) -> list:
    """Validate a single ordered driver stream and remove ineligible laps."""
    if len({(r["session_key"], r["driver_number"]) for r in rows}) > 1:
        raise ValueError("Mixed driver or session")
    if any(a["lap_number"] >= b["lap_number"] for a, b in zip(rows, rows[1:])):
        raise ValueError("Laps must be strictly increasing")
    return [r for r in rows if valid(r)]


def examples(rows: list, circuit: str) -> list:
    """Pair each forecast origin with the next eligible time, even across stops."""
    eligible = series(rows)
    samples = []
    for i, target in enumerate(eligible[1:], 1):
        x = features(eligible[max(0, i-3):i])
        samples.append(dict(x=x, y=target["lap_s"], circuit=circuit,
                            session=target["session_key"], driver=x["driver"],
                            compound=target.get("compound") or "unknown",
                            horizon=target["lap_number"] - x["completed_lap"]))
    return samples


def dataset(path: Path, keys: list) -> list:
    """Return race partitions ordered by start time, never by numeric session ID."""
    if len(set(keys)) != len(keys) or len(keys) < 3:
        raise ValueError("Provide at least three distinct races")
    races = []
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for key in keys:
            meta = db.execute("SELECT payload FROM observations WHERE session_key=? "
                              "AND endpoint='sessions'", (key,)).fetchall()
            if len(meta) != 1:
                raise ValueError(f"Missing or ambiguous session {key}")
            event = json.loads(meta[0][0])
            if event["session_name"] != "Race" or event.get("is_cancelled"):
                raise ValueError(f"Expected a Grand Prix race for {key}")
            hashes = dict(db.execute("SELECT endpoint,sha256 FROM sources WHERE session_key=?",
                                     (key,)).fetchall())
            if "pit" not in hashes:
                raise ValueError(f"Reimport {key} with --include pit stints")
            drivers = defaultdict(list)
            for row in db.execute("SELECT * FROM laps WHERE session_key=? "
                                  "ORDER BY driver_number,lap_number", (key,)):
                drivers[row["driver_number"]].append(dict(row))
            circuit = event["circuit_short_name"]
            samples = [s for rows in drivers.values() for s in examples(rows, circuit)]
            start = utc(event["date_start"])
            if not start or not samples:
                raise ValueError(f"Missing start or usable samples for {key}")
            races.append(dict(key=key, start=start, circuit=circuit, hashes=hashes,
                              count=len(samples), samples=samples))
    if len({r["start"] for r in races}) != len(races):
        raise ValueError("Ambiguous race chronology")
    return sorted(races, key=lambda r: r["start"])

def relative_inputs(inputs: list) -> list:
    """Keep the rolling median for reconstruction only, outside the regressor."""
    return [{k: v for k, v in row.items() if k != "median_s"} for row in inputs]
