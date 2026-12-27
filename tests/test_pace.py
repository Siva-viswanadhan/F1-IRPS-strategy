"""Regression tests for chronological training and as-of prediction."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from irps.pace import forecast, load, predict, train
from irps.pace_data import dataset, examples, features, series, valid
from irps.storage import ingest


def lap(n):
    return dict(session_key=10, driver_number=1, lap_number=n, lap_s=90.0 + n / 10,
                pit_in=False, pit_out=False)


class PaceTests(unittest.TestCase):
    def test_ineligible(self):
        for value in (None, True, 0, -10, float("nan"), float("inf"), "90"):
            self.assertFalse(valid(dict(lap(2), lap_s=value)))
        self.assertFalse(valid(lap(1)))
        self.assertFalse(valid(dict(lap(2), pit_in=None)))
        self.assertFalse(valid(dict(lap(2), sector_residual_s=.5)))

    def test_history_and_missing(self):
        x = features([lap(n) for n in range(2, 6)])
        self.assertEqual(x["median_s"], 90.4)
        self.assertEqual(x["compound"], "unknown")
        self.assertEqual(x["age"], -1)

    def test_future_mutations(self):
        rows = [lap(i) for i in range(2, 7)]
        original = examples(rows, "A")[1]
        rows[2].update(lap_s=111., compound="FUTURE", tyre_age_start_laps=88, sector1_s=45)
        changed = examples(rows, "A")[1]
        self.assertEqual(original["x"], changed["x"])
        self.assertNotEqual(original["y"], changed["y"])
        rows[2]["pit_in"] = True
        rows[3]["pit_out"] = True
        skipped = examples(rows, "A")[1]
        self.assertEqual(skipped["x"], original["x"])
        self.assertEqual(skipped["horizon"], 3)
        self.assertEqual(skipped["y"], rows[4]["lap_s"])

    def test_stream_boundaries(self):
        for bad in (lap(2), lap(1), dict(lap(3), driver_number=2), dict(lap(3), session_key=4)):
            with self.assertRaises(ValueError):
                series([lap(2), bad])
        with self.assertRaises(ValueError):
            predict({}, [lap(2), dict(lap(3), pit_out=True)])

    def test_split_guards(self):
        with self.assertRaises(ValueError):
            dataset(Path("unused"), [1, 1, 2])
        with self.assertRaises(ValueError):
            train(Path("unused"), [1, 2, 3], Path("unused"))

    def test_training_reload_and_unseen_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "processed/history.sqlite3"
            for month, key in enumerate([20, 5, 10], 1):
                source = Mock()
                base = dict(meeting_key=key, session_key=key, driver_number=1)
                feeds = {
                    "sessions": [dict(base, session_name="Race", circuit_short_name=str(key),
                                      date_start=f"2024-0{month}-01T00:00:00Z")],
                    "drivers": [dict(base, name_acronym=f"D{key}")],
                    "laps": [dict(base, lap_number=i, lap_duration=lap(i)["lap_s"],
                                  is_pit_out_lap=False) for i in range(1, 22)],
                    "pit": [dict(base, lap_number=1)],
                    "stints": [dict(base, lap_start=1, lap_end=0, stint_number=1)],
                }
                source.get.side_effect = lambda name, **kw: (
                    feeds[name], dict(sha256="hash", retrieved="date", url="test"))
                ingest(source, root, key, ("pit", "stints"))
            report = train(db, [10, 20, 5], root, 1, 1)
            self.assertEqual([r[0]["key"] for r in report["splits"].values()], [20, 5, 10])
            self.assertNotIn("driver=D10", report["encoded_features"]["linear"])
            self.assertNotIn("median_s", report["encoded_features"]["relative_linear"])
            bundle = load(root / "models.joblib")
            self.assertEqual(len(bundle["models"]), 9)
            rows = [dict(lap(i), driver="D10") for i in range(2, 22)]
            samples = examples(rows, "10")
            for name, model in bundle["models"].items():
                with self.subTest(model=name):
                    values = forecast(model, [s["x"] for s in samples])
                    self.assertAlmostEqual(predict(bundle, rows[:3], name), values[2], places=5)
                    mae = sum(abs(v-s["y"]) for v, s in zip(values, samples)) / len(samples)
                    self.assertAlmostEqual(mae, report["test"][name]["overall"]["mae"])


if __name__ == "__main__":
    unittest.main()
