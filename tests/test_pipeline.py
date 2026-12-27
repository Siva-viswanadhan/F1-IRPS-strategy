"""Offline regression tests using synthetic inputs and temporary storage."""

import sqlite3
import unittest
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock

import pyarrow.parquet as pq
import requests

from irps.normalize import normalize, utc
from irps.source import OpenF1
from irps.storage import ingest


class PipelineTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = OpenF1(self.root)
        self.source.http.get = MagicMock()
        base = dict(session_key=7, meeting_key=2, driver_number=11)
        self.feeds = {
            "sessions": [dict(session_key=7, meeting_key=2)],
            "drivers": [dict(base, name_acronym="ABC")],
            "laps": [dict(base, lap_number=2, lap_duration=91.0)],
            "stints": [dict(base, lap_start=1, lap_end=3, stint_number=1,
                            compound="HARD", tyre_age_at_start=3)],
        }

    def test_missing_fields_and_age(self):
        row = normalize(7, self.feeds)[0]
        self.assertEqual(row["tyre_age_start_laps"], 4)
        self.assertIsNone(row["pit_in"])
        self.assertIsNone(row["sector_residual_s"])
        self.feeds["laps"][0]["lap_duration"] = None
        self.assertIsNone(normalize(7, self.feeds)[0]["lap_s"])

    def test_durations(self):
        for value in (-1, 0, True, float("nan"), float("inf"), "91"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.feeds["laps"][0]["lap_duration"] = value
                normalize(7, self.feeds)

    def test_offsets(self):
        self.assertEqual(utc("2024-01-01T01:00:00+01:00"), utc("2024-01-01T00:00:00Z"))
        with self.assertRaises(ValueError):
            utc("2024-01-01T00:00:00")

    def test_duplicate_or_overlapping_records(self):
        for feed in ("laps", "drivers", "stints"):
            data = deepcopy(self.feeds)
            data[feed] *= 2
            with self.assertRaises(ValueError):
                normalize(7, data)

    def test_cross_session(self):
        self.feeds["laps"][0]["session_key"] = 8
        with self.assertRaises(ValueError):
            normalize(7, self.feeds)

    def test_cache_and_corruption(self):
        response = self.source.http.get.return_value.__enter__.return_value
        response.iter_content.return_value = [b'[{"session_key":7}]']
        first = self.source.get("sessions", session_key=7)
        self.assertEqual(first, self.source.get("sessions", session_key=7))
        self.source.http.get.assert_called_once()
        next(self.root.rglob(first[1]["sha256"] + ".json")).write_bytes(b"[]")
        with self.assertRaises(ValueError):
            self.source.get("sessions", session_key=7)

    def test_failed_request_not_cached(self):
        self.source.http.get.side_effect = requests.Timeout()
        with self.assertRaises(requests.Timeout):
            self.source.get("laps", session_key=7)
        self.assertFalse(list(self.root.rglob("latest.json")))

    def test_invalid_response(self):
        response = self.source.http.get.return_value.__enter__.return_value
        response.iter_content.return_value = [b'{"error":"no data"}']
        with self.assertRaises(ValueError):
            self.source.get("laps", session_key=7)

    def test_repeat_import_and_failed_update(self):
        meta = dict(url="test", retrieved="test", sha256="test")
        self.source.get = lambda name, **kw: (deepcopy(self.feeds[name]), meta)
        ingest(self.source, self.root, 7, ("stints",))
        result = ingest(self.source, self.root, 7)
        self.feeds["laps"][0]["lap_duration"] = -1
        with self.assertRaises(ValueError):
            ingest(self.source, self.root, 7)
        rows = pq.read_table(result["parquet"]).to_pylist()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["compound"], "HARD")
        with closing(sqlite3.connect(self.root / "processed/history.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT * FROM laps").fetchall(), [tuple(rows[0].values())])


if __name__ == "__main__":
    unittest.main()
