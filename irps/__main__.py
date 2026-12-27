"""Command-line entry point for historical session imports."""

import argparse
import json
from pathlib import Path

from .normalize import integer
from .source import OpenF1
from .storage import EXTRA, ingest


def main() -> None:
    """Discover historical sessions or import one or more known session IDs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--refresh", action="store_true")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--year", type=int)
    modes.add_argument("--sessions", nargs="+", type=int)
    parser.add_argument("--include", nargs="+", choices=EXTRA, default=[])
    args = parser.parse_args()
    source = OpenF1(args.data, args.refresh)
    if args.year is not None:
        rows, _ = source.get("sessions", year=integer(args.year))
        for row in sorted(rows, key=lambda r: r["date_start"]):
            print(row["session_key"], row["date_start"], row["location"], row["session_name"])
    else:
        for key in dict.fromkeys(args.sessions):
            print(json.dumps(ingest(source, args.data, integer(key), tuple(args.include))))


if __name__ == "__main__":
    main()
