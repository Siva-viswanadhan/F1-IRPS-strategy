"""Transactional SQLite session replacement and analytical Parquet snapshots."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from .normalize import normalize

CORE = ("sessions", "drivers", "laps")
EXTRA = ("stints", "pit", "weather", "race_control", "session_result", "position", "intervals")
SCHEMA = pa.schema([
    ("session_key", pa.int64()), ("driver_number", pa.int64()), ("lap_number", pa.int64()),
    ("driver", pa.string()), ("team", pa.string()), ("start_utc", pa.string()),
    ("lap_s", pa.float64()), ("sector1_s", pa.float64()), ("sector2_s", pa.float64()),
    ("sector3_s", pa.float64()), ("sector_residual_s", pa.float64()),
    ("stint", pa.int64()), ("compound", pa.string()), ("tyre_age_start_laps", pa.int64()),
    ("pit_out", pa.bool_()), ("pit_in", pa.bool_()), ("lane_s", pa.float64()),
])


def ingest(source, root: Path, key: int, extras: tuple = ()) -> dict:
    """Replace a session atomically in SQLite. Retain previously requested feeds."""
    folder = root / "processed"
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(folder / "history.sqlite3")) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS sources(
              session_key INTEGER, endpoint TEXT, url TEXT, sha256 TEXT,
              retrieved TEXT, row_count INTEGER, PRIMARY KEY(session_key, endpoint));
            CREATE TABLE IF NOT EXISTS observations(
              session_key INTEGER, endpoint TEXT, payload TEXT,
              PRIMARY KEY(session_key, endpoint, payload));
            CREATE TABLE IF NOT EXISTS laps(
              session_key INTEGER, driver_number INTEGER, lap_number INTEGER,
              driver TEXT, team TEXT, start_utc TEXT, lap_s REAL,
              sector1_s REAL, sector2_s REAL, sector3_s REAL, sector_residual_s REAL,
              stint INTEGER, compound TEXT, tyre_age_start_laps INTEGER,
              pit_out INTEGER, pit_in INTEGER, lane_s REAL,
              PRIMARY KEY(session_key, driver_number, lap_number));
        """)
        previous = db.execute("SELECT endpoint FROM sources WHERE session_key=?", (key,))
        requested = set(extras).union(r[0] for r in previous)
        feeds, provenance = {}, {}
        for name in CORE + tuple(n for n in EXTRA if n in requested):
            feeds[name], provenance[name] = source.get(name, session_key=key)
        rows = normalize(key, feeds)
        table = pa.Table.from_pylist(rows, schema=SCHEMA)
        target = folder / f"laps-{key}.parquet"
        temp = target.with_suffix(".tmp")
        pq.write_table(table, temp)
        with db:
            for name in ("sources", "observations", "laps"):
                db.execute(f"DELETE FROM {name} WHERE session_key=?", (key,))
            for name, records in feeds.items():
                meta = provenance[name]
                db.execute("INSERT INTO sources VALUES (?,?,?,?,?,?)",
                           (key, name, meta["url"], meta["sha256"], meta["retrieved"], len(records)))
                if name != "laps":
                    db.executemany("INSERT OR IGNORE INTO observations VALUES (?,?,?)",
                                   ((key, name, json.dumps(r, sort_keys=True)) for r in records))
            fields = ",".join(":" + col for col in SCHEMA.names)
            db.executemany(f"INSERT INTO laps VALUES ({fields})", rows)
        temp.replace(target)
    return dict(session=key, counts={k: len(v) for k, v in feeds.items()},
                missing_times=sum(r["lap_s"] is None for r in rows),
                missing_tyre_age=sum(r["tyre_age_start_laps"] is None for r in rows),
                unchecked_sector_sums=sum(r["sector_residual_s"] is None for r in rows),
                sector_delta_over_10ms=sum(abs(r["sector_residual_s"] or 0) > .01 for r in rows),
                parquet=str(target))
