"""Offline synthetic fixtures for competitive pace-loss forecasts."""

import tempfile
import unittest
from pathlib import Path

import joblib

from irps.pace import predict
from irps.tyre import crossing, estimate, load, window
from irps.tyre_data import issue, stints
from irps.tyre_eval import examples, fit


def history():
    return [dict(session_key=1, driver_number=1, lap_number=n, lap_s=90+n/10,
                 adjusted_s=n/10, field_s=90., stint=1, compound="HARD",
                 tyre_age_start_laps=n-1, pit_in=False, pit_out=False, phase="early",
                 driver="A", team="T", condition="green", circuit="track")
            for n in range(1, 19)]


class TyreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples, _ = examples([history()])
        cls.model = fit(cls.samples*5)
        cls.model.update(selected="ridge", q90_rate=.03)

    def test_boundary_and_age(self):
        a, b = history()[:2]
        self.assertEqual(issue(b, a), "")
        self.assertTrue(issue(dict(b, tyre_age_start_laps=5), a))
        b.update(stint=2, pit_out=True, tyre_age_start_laps=0)
        self.assertTrue(issue(b, a))
        a["pit_in"] = True
        self.assertFalse(issue(b, a))
        self.assertEqual(len(stints([a, b])), 2)
        self.assertTrue(window([a, b])[1])

    def test_pits_and_invalid(self):
        for changes in (dict(pit_in=True), dict(pit_out=True), dict(lap_s=None),
                        dict(lap_s=-1), dict(lap_s=float("nan")), dict(adjusted_s=None),
                        dict(compound=None), dict(compound="BAD"), dict(stint=None)):
            rows = history()[:8]
            rows[-1].update(changes)
            self.assertIsNone(estimate(self.model, rows)["rate_s_per_lap"])

    def test_unknowns(self):
        self.assertIsNone(estimate(self.model, [])["remaining_laps"])
        self.assertIsNone(estimate(self.model, history()[:5])["loss_s"])
        rows = history()[:8]
        rows[-1]["condition"] = "sc"
        self.assertEqual(estimate(self.model, rows)["confidence"], "unknown")
        wet = [dict(r, compound="WET") for r in history()[:8]]
        self.assertEqual(estimate(self.model, wet)["warnings"], ["unsupported compound"])

    def test_prefix_only(self):
        rows = history()
        before, _ = examples([rows])
        rows[9].update(adjusted_s=100., lap_s=190.)
        rows[10].update(adjusted_s=101., lap_s=191.)
        after, _ = examples([rows])
        self.assertEqual(before[1]["x"], after[1]["x"])
        self.assertNotEqual(before[1]["rate"], after[1]["rate"])
        self.assertEqual(window(rows[:8])[0]["x"], before[1]["x"])

    def test_threshold(self):
        self.assertEqual(crossing(1., -.2, 1., 6), 0)
        self.assertEqual(crossing(.5, .25, 1., 6), 2)
        self.assertIsNone(crossing(.5, .01, 1., 6))
        self.assertIsNone(crossing(.5, -.1, 1., 6))
        with self.assertRaises(ValueError):
            estimate(self.model, history(), 0)

    def test_known_rate_and_limit(self):
        rows = history()[:8]
        result = estimate(self.model, rows, threshold=.75)
        self.assertAlmostEqual(result["rate_s_per_lap"], .1)
        self.assertAlmostEqual(result["loss_s"], .7)
        self.assertEqual(result["remaining_laps"], 4)
        self.assertEqual(result["trend"], "degrading")
        self.assertIsNone(estimate(self.model, rows, target_age=40)["loss_s"])
        self.assertIsNone(estimate(self.model, history())["loss_s"])

    def test_replay_and_pace(self):
        rows = [dict(r, circuit="new") for r in history()[:8]]
        before = estimate(self.model, rows)
        self.assertIn("unseen circuit", before["warnings"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.joblib"
            joblib.dump(self.model, path)
            self.assertEqual(estimate(load(path), rows), before)
        self.assertAlmostEqual(predict(dict(models={"median": None}, selected="median"), rows), 90.7)

    def test_future_rival_excluded(self):
        from irps.tyre_data import decorate
        from irps.context import Context
        from datetime import datetime, timezone

        def ts(t):
            return datetime.fromtimestamp(t, timezone.utc).isoformat()

        def compute(future):
            rows = [dict(history()[1], driver_number=i, lap_s=87.+i, start_utc=ts(100 if i else 210),
                         sector_residual_s=0.) for i in range(6)]
            rows.append(dict(rows[1], start_utc=ts(170), lap_s=future))
            feeds = {"race_control": [dict(session_key=1, date=ts(50), message="TRACK CLEAR")]}
            decorate(rows, Context(1, feeds, rows))
            return rows[0]["field_s"]

        self.assertEqual(compute(80.), compute(130.))
        self.assertAlmostEqual(compute(80.), 90.)
