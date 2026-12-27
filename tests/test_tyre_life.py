"""Offline survival labels, calibration and persistence tests."""

import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np

from irps.tyre_life import VERSION, curves, fit, follow, inputs, km, landmarks, predict, quantile
from irps.tyre_life_eval import calibration, stats, termination
from irps.tyre_eval import examples, fit as fit_v1


def sample(n, event):
    return dict(n=n, event=event, x=dict(slope=.1, margin=.5, age=12, compound="HARD",
                                          rate=.1, spread=.4, near=0))


def stint():
    return [dict(session_key=1, driver_number=4, lap_number=n, compound="HARD", stint=1,
                 tyre_age_start_laps=n-1, condition="green", adjusted_s=n/10,
                 pit_in=False, pit_out=False, phase="early", circuit="test",
                 driver="T", team="T", field_s=90., lap_s=90.+n/10) for n in range(1, 22)]


class LifeTests(unittest.TestCase):
    def setUp(self):
        self.rows = stint()
        self.states = [dict(x={"loss": .1}, interrupted=False) for _ in self.rows]

    def test_right_censor(self):
        for reason in ("pit", "retirement", "data_end", "session_end", "set_change"):
            self.assertEqual(follow(self.rows, self.states, 18, 1., reason), (2, False, reason))
        self.assertEqual(follow(self.rows, self.states, 0, 1., "pit"), (6, False, "complete"))
        self.assertEqual(follow(self.rows, self.states, 20, 1., "pit"), (0, False, "pit"))

    def test_crossing_before_stop(self):
        self.states[2]["x"]["loss"] = 1.
        self.rows[3]["pit_in"] = True
        self.assertEqual(follow(self.rows, self.states, 0, 1., "pit"), (2, True, "crossed"))
        self.rows[2]["pit_in"] = True
        self.assertEqual(follow(self.rows, self.states, 0, 1., "pit"), (1, False, "pit"))

    def test_interruptions(self):
        for reason in ("sc", "vsc", "yellow", "red", "unknown"):
            self.rows[2]["condition"] = reason
            self.assertEqual(follow(self.rows, self.states, 0, 1., "pit"), (1, False, reason))
        self.rows[2]["lap_number"] = 8
        self.assertEqual(follow(self.rows, self.states, 0, 1., "pit")[2], "data_gap")

    def test_termination(self):
        self.assertEqual(termination(self.rows, 21, {"dnf": True}), "retirement")
        self.assertEqual(termination(self.rows, 21, {}), "data_end")
        self.assertEqual(termination(self.rows, 21, {"dnf": False, "number_of_laps": 21}), "session_end")
        self.assertEqual(termination(self.rows, 30, {}, {"pit_in": True}), "pit")

    def test_km_and_quantiles(self):
        c = km([sample(1, True), sample(1, False), sample(3, True), sample(6, False)])
        np.testing.assert_allclose(c, [.25, .25, .625, .625, .625, .625])
        self.assertEqual(quantile(c, .5), 3)
        self.assertIsNone(quantile(c, .75))

    def test_calibration_no_censored_negatives(self):
        rows = [sample(1, True), sample(3, False), sample(6, False)]
        m = stats(rows, [[.8]*6, [.9]*6, [.2]*6], .5)
        self.assertEqual((m["n"], m["censored"], m["false"]), (2, 1, 0))
        self.assertAlmostEqual(m["brier"], .04)
        self.assertAlmostEqual(calibration(np.array([0, 1]), np.array([.5, .5]))["ece"], 0.)

    def test_reproducible_hazards(self):
        rows = [sample(1, True), sample(2, False), sample(4, True), sample(6, False)]
        for arm in ("C", "D"):
            p = curves(fit(rows, arm), arm, rows)
            self.assertTrue(np.all(np.diff(p, axis=1) >= 0))
            self.assertTrue(np.all((p >= 0) & (p <= 1)))
            np.testing.assert_allclose(p, curves(fit(rows, arm), arm, rows))
        self.assertNotIn("rate", inputs(rows[0]["x"], 1, "C"))

    def test_prefix_and_replay(self):
        v1 = fit_v1(examples([self.rows])[0]*5)
        v1.update(selected="ridge", q90_rate=.1)
        before, _ = landmarks(self.rows, v1, 1., "session_end")
        self.rows[10]["pit_in"] = True
        after, _ = landmarks(self.rows, v1, 1., "pit")
        self.assertEqual(before[0]["x"], after[0]["x"])
        self.assertNotEqual(before[0]["n"], after[0]["n"])
        bundle = dict(version=VERSION, selected="B", models={"B": [.1,.2,.3,.4,.5,.6]},
                      compounds=["HARD"], cutoffs={"B": .5}, threshold=1., v1=v1)
        result = predict(bundle, self.rows[:8])
        self.assertEqual(result["remaining_laps"], 5)
        self.assertEqual(result["quartiles"], [3, None])
        self.assertEqual(predict(bundle, self.rows[:8], 3)["probability"], .3)
        self.assertIsNone(predict(bundle, self.rows[:3])["probability"])
        self.assertIsNone(predict(bundle, [dict(r, compound=None) for r in self.rows[:8]])["probability"])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"bundle.joblib"
            joblib.dump(bundle, path)
            self.assertEqual(predict(joblib.load(path), self.rows[:8]), result)
