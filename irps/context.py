"""Session-local backward joins. Timestamps are UTC epoch seconds."""

import math
from bisect import bisect_right
from collections import defaultdict
from datetime import datetime

from .normalize import utc

FEEDS = ("weather", "race_control", "position", "intervals")
WEATHER = ("air_temperature", "track_temperature", "humidity", "pressure",
           "wind_speed", "wind_direction", "rainfall")
BUFFER = 5
STATES = ("red", "sc", "vsc", "yellow", "green", "unknown")


def stamp(value):
    """Convert offset-aware source timestamps to seconds."""
    return datetime.fromisoformat(utc(value)).timestamp() if value else None


def numeric(value):
    return type(value) in (int, float) and math.isfinite(value)


class Timeline:
    """Index dated observations without interpolating through a future record."""

    def __init__(self, rows):
        pairs = sorted(((stamp(r["date"]), r) for r in rows if r.get("date")),
                       key=lambda pair: pair[0])
        self.times = [p[0] for p in pairs]
        self.rows = [p[1] for p in pairs]

    def latest(self, t, ttl):
        i = bisect_right(self.times, t) - 1
        if i >= 0 and t - self.times[i] <= ttl:
            return self.rows[i], self.times[i]
        return {}, None


class Control(Timeline):
    """Finite race-control states, with separate local yellow clearances."""

    def state(self, t):
        mode, ending, sectors = None, False, {}
        expires = None
        for i in range(bisect_right(self.times, t)):
            row, when = self.rows[i], self.times[i]
            msg = (row.get("message") or "").upper().strip()
            flag, sector = row.get("flag"), row.get("sector")
            if msg in ("VIRTUAL SAFETY CAR DEPLOYED", "SAFETY CAR DEPLOYED", "RED FLAG"):
                mode = {"VIRTUAL SAFETY CAR DEPLOYED": "vsc", "SAFETY CAR DEPLOYED": "sc",
                        "RED FLAG": "red"}[msg]
                expires = when + {"vsc": 600, "sc": 1800, "red": 3600}[mode]
                ending = False
            elif msg in ("SAFETY CAR IN THIS LAP", "VIRTUAL SAFETY CAR ENDING"):
                ending = True
            elif msg in ("TRACK CLEAR", "GREEN FLAG", "RACE RESUMED"):
                mode, ending, sectors = "green", False, {}
            elif row.get("scope") in ("Sector", "Track"):
                if flag in ("DOUBLE YELLOW", "YELLOW"):
                    sectors[sector] = when
                elif flag in ("GREEN", "CLEAR") and sector is not None:
                    sectors.pop(sector, None)
        if mode in ("sc", "vsc", "red"):
            return (mode, ending) if t < expires else ("unknown", False)
        if any(t - start < 180 for start in sectors.values()):
            return "yellow", False
        return ("green" if bisect_right(self.times, t) else "unknown"), False

    def overlap(self, start, end):
        """Modes observed in [start,end). Never use target overlap as input."""
        if start is None or end <= start:
            return {"unknown"}
        times = self.times[bisect_right(self.times, start):bisect_right(self.times, end)]
        return {self.state(t)[0] for t in [start, *times] if t < end}


def weather(timeline, t):
    """Latest report within two minutes, plus five-minute changes."""
    row, when = timeline.latest(t, 120)
    past, _ = timeline.latest(t - 300, 120)
    result = {"weather_missing": int(when is None)}
    for key in WEATHER:
        value = row.get(key)
        if numeric(value) or (key == "rainfall" and isinstance(value, bool)):
            result[key] = float(value)
            if numeric(past.get(key)) and key in ("track_temperature", "air_temperature", "rainfall"):
                result[key + "_change"] = value - past[key]
        else:
            result[key + "_missing"] = 1
    return result, when


class Context:
    """Build one index per event. Never share competitor state across races."""

    def __init__(self, key, feeds, laps, *, buffer=BUFFER):
        if not numeric(buffer) or buffer < 0:
            raise ValueError("Invalid timing buffer")
        self.buffer = buffer
        self.key = key
        for rows in feeds.values():
            if any(r["session_key"] != key for r in rows):
                raise ValueError("Cross-session context")
        self.control = Control(feeds.get("race_control", []))
        self.weather = Timeline(feeds.get("weather", []))
        self.by_car = {}
        for name in ("position", "intervals"):
            groups = defaultdict(list)
            for r in feeds.get(name, []):
                groups[r["driver_number"]].append(r)
            self.by_car[name] = {car: Timeline(rows) for car, rows in groups.items()}
        self.pace = defaultdict(list)
        for r in laps:
            if r["session_key"] != key:
                raise ValueError("Cross-session pace")
            start = stamp(r.get("start_utc"))
            if start is not None:
                self.pace[r["driver_number"]].append((start + r["lap_s"], r["lap_s"]))

    def traffic(self, car, t, lap_start, lap_s):
        """Position is change-based. Intervals are short-lived snapshots."""
        positions = {n: line.latest(t, 180) for n, line in self.by_car["position"].items()}
        current, pos_time = positions.get(car, ({}, None))
        pos = current.get("position")
        result, audit = {}, {"position": pos_time}

        def gap(n, label):
            line = self.by_car["intervals"].get(n)
            if line is None:
                return
            row, when = line.latest(t, 12)
            delta = row.get("interval")
            if numeric(delta) and delta > 0:
                result[label + "_s"] = delta
                result[label + "_near"] = int(delta <= 1.0)
                audit[label] = when

        if numeric(pos):
            result["position"] = pos
            old, _ = self.by_car["position"][car].latest(lap_start, 180)
            if numeric(old.get("position")):
                result["places_gained"] = old["position"] - pos
            if pos > 1:
                gap(car, "ahead")
            for offset in (-1, 1):
                matches = [n for n, (r, _) in positions.items() if r.get("position") == pos + offset]
                if len(matches) != 1:
                    continue
                other = matches[0]
                if offset == 1:
                    gap(other, "behind")
                else:
                    prior = [pair for pair in self.pace.get(other, []) if t-180 <= pair[0] <= t]
                    if prior:
                        finish, duration = max(prior)
                        result["relative_to_ahead_s"] = lap_s - duration
                        audit["rival_finish"] = finish
        else:
            gap(car, "ahead")
        result["gap_missing"] = int("ahead_s" not in result)
        if "ahead_s" in result:
            result["open_ahead_proxy"] = int(result["ahead_s"] > 3)
        return result, audit

    def at(self, row):
        """Return weather, control, traffic and timestamp audit for a completed lap."""
        if row["session_key"] != self.key:
            raise ValueError("Cross-session origin")
        start = stamp(row.get("start_utc"))
        if start is None or row["lap_s"] <= self.buffer:
            return ({"weather_missing": 1}, {"flag_unknown": 1}, {"gap_missing": 1}, {})
        # Incomplete timing around restarts can make the inferred finish unreliable.
        cutoff = start if row.get("sector_residual_s") is None else start + row["lap_s"] - self.buffer
        w, when = weather(self.weather, cutoff)
        status, ending = self.control.state(cutoff)
        observed = self.control.overlap(start, cutoff)
        flags = {"flag_" + k: int(status == k) for k in STATES}
        flags.update({"during_" + k: int(k in observed) for k in STATES})
        flags.update(ending=int(ending), changed=int(len(observed | {status}) > 1),
                     messages_60s=bisect_right(self.control.times, cutoff)
                     - bisect_right(self.control.times, cutoff - 60))
        traffic, audit = self.traffic(row["driver_number"], cutoff, start, row["lap_s"])
        audit.update(cutoff=cutoff, weather=when,
                     control=self.control.latest(cutoff, float("inf"))[1])
        return w, flags, traffic, audit
