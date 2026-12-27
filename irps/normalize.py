"""Normalize historical race records without imputing missing observations."""

import math
from datetime import datetime, timezone
from typing import Optional

SECTORS = [f"duration_sector_{i}" for i in range(1, 4)]


def integer(value: object, minimum: int = 1) -> int:
    """Reject booleans and fractional identifiers."""
    if type(value) is not int or value < minimum:
        raise ValueError(f"Expected integer >= {minimum}, got {value!r}")
    return value


def seconds(value: object) -> Optional[float]:
    """Accept missing or finite positive seconds."""
    if value is None:
        return None
    if type(value) not in (float, int) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"Invalid duration in seconds: {value!r}")
    return float(value)


def utc(value: Optional[str]) -> Optional[str]:
    """Preserve null timestamps and require offsets on all others."""
    if value is None:
        return None
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Missing UTC offset")
    return stamp.astimezone(timezone.utc).isoformat(timespec="microseconds")


def normalize(key: int, feeds: dict) -> list:
    """Join retrospective lap, driver, stint and pit records by session and car."""
    integer(key)
    if len(feeds["sessions"]) != 1:
        raise ValueError("Expected one session")
    meeting = integer(feeds["sessions"][0]["meeting_key"])
    for endpoint, rows in feeds.items():
        for row in rows:
            if integer(row["session_key"]) != key or integer(row["meeting_key"]) != meeting:
                raise ValueError(f"Cross-session record in {endpoint}")
            for field in ("date", "date_start", "date_end"):
                if field in row:
                    row[field] = utc(row[field])

    drivers = {integer(r["driver_number"]): r for r in feeds["drivers"]}
    if len(drivers) != len(feeds["drivers"]):
        raise ValueError("Duplicate driver")
    tyres = {}
    for stint in feeds.get("stints", []):
        number = integer(stint["driver_number"])
        start = integer(stint["lap_start"])
        # Monaco 2024 has opening sets with no completed laps. Keep the
        # source observation but assign no tyre state to the empty interval.
        if start == 1 and integer(stint["lap_end"], 0) == 0:
            continue
        end = integer(stint["lap_end"], start)
        if end > 1000:
            raise ValueError("Invalid stint boundary")
        initial = stint.get("tyre_age_at_start")
        for lap in range(start, end + 1):
            if (number, lap) in tyres:
                raise ValueError("Overlapping stints")
            age = None if initial is None else integer(initial, 0) + lap - start
            tyres[number, lap] = (integer(stint["stint_number"]), stint.get("compound"), age)

    pits = {}
    for pit in feeds.get("pit", []):
        index = integer(pit["driver_number"]), integer(pit["lap_number"])
        if index in pits:
            raise ValueError("Ambiguous pit visit")
        pits[index] = seconds(pit.get("lane_duration"))

    result = {}
    for row in feeds["laps"]:
        car, lap = integer(row["driver_number"]), integer(row["lap_number"])
        index = car, lap
        if car not in drivers or index in result:
            raise ValueError(f"Unknown driver or duplicate lap {index}")
        duration = seconds(row["lap_duration"])
        sectors = [seconds(row.get(field)) for field in SECTORS]
        residual = None
        if duration is not None and None not in sectors:
            residual = round(duration - sum(sectors), 6)
        stint, compound, age = tyres.get(index, (None, None, None))
        out = row.get("is_pit_out_lap")
        if out is not None and type(out) is not bool:
            raise ValueError("Invalid pit-out flag")
        result[index] = dict(
            session_key=key, driver_number=car, lap_number=lap,
            driver=drivers[car].get("name_acronym"), team=drivers[car].get("team_name"),
            start_utc=row.get("date_start"), lap_s=duration,
            sector1_s=sectors[0], sector2_s=sectors[1], sector3_s=sectors[2],
            sector_residual_s=residual, stint=stint, compound=compound,
            tyre_age_start_laps=age, pit_out=out,
            pit_in=index in pits if "pit" in feeds else None, lane_s=pits.get(index),
        )
    if not result:
        raise ValueError("No laps")
    return [result[k] for k in sorted(result)]
