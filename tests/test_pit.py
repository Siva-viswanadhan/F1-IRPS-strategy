"""Offline pit-event, survival, prefix and scenario regression tests."""

import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np

from irps.context import Context
from irps.pit import VERSION, bounds, curves, event, follow, inputs, opportunity, predict, snapshot
from irps.pit_eval import calibrate, fit, metrics


def lap(n, **changes):
    return dict(dict(driver_number=4, session_key=10, lap_number=n, stint=1, lap_s=90.,
                     driver="A", team="T", compound="SOFT", tyre_age_start_laps=n-1,
                     condition="green", phase="early", pit_in=False, pit_out=False), **changes)


def prefix():
    return [lap(i) for i in range(1, 5)]


HISTORY = dict(driver={}, team={})
LIFE = dict(version="tyre-v2", v1={}, threshold=1., compounds=[])


class PitTests(unittest.TestCase):
    def test_change_and_drive_through(self):
        rows = [lap(2), lap(3, pit_in=True), lap(4, pit_out=True, stint=2)]
        self.assertEqual(event(rows, 1), "change")
        self.assertEqual(follow(rows, 0, "session_end"), (1, "change"))
        rows[-1]["stint"] = 1
        self.assertEqual(event(rows, 1), "no_set_evidence")
        self.assertEqual(follow(rows, 0, "session_end"), (0, "no_set_evidence"))
        self.assertEqual(event(rows[:2], 1), "terminal_visit")

    def test_interruptions_and_retirement(self):
        for end in ("session_end", "retirement", "data_end"):
            self.assertEqual(follow(prefix(), 1, end), (2, end))
        self.assertEqual(follow([lap(2), lap(3, red=True, pit_in=True)], 0, "data_end"), (0, "red"))
        self.assertEqual(follow([lap(2), lap(5)], 0, "retirement"), (0, "gap"))
        rows = [lap(2), lap(3, condition="vsc", pit_in=True), lap(4, pit_out=True, stint=2)]
        self.assertEqual(follow(rows, 0, "retirement"), (1, "change"))

    def test_no_future_labels(self):
        rows = prefix()+[lap(5), lap(6)]
        before = snapshot(rows[:4], 60, LIFE, HISTORY)
        rows[4]["pit_in"] = True
        rows[5].update(compound="HARD", stint=2, pit_out=True)
        self.assertEqual(before, snapshot(rows[:4], 60, LIFE, HISTORY))
        self.assertNotIn("lane_s", before["x"])
        self.assertNotIn("life_p", before["x"])
        self.assertTrue(before["warnings"])
        self.assertNotIn("loss", inputs(dict(before["x"], loss=5), 1, "context"))

    def test_window(self):
        w = bounds([.01, .1, .3, .4], 10)
        self.assertEqual((w["earliest"], w["median"], w["latest"]), (12, 13, 14))
        self.assertIsNone(bounds([0, 0], 10))

    def test_probabilities_and_replay(self):
        state = snapshot(prefix(), 60, LIFE, HISTORY)
        rows = [dict(state, n=n, event=positive) for n, positive in
                [(1, True), (3, True), (2, False), (6, False)]]
        model = calibrate(fit(rows, "competitor"), rows, "competitor")
        curve = curves(model, "competitor", rows)
        self.assertTrue(np.all(np.diff(curve) >= 0))
        self.assertTrue(np.all((curve >= 0) & (curve <= 1)))
        again = calibrate(fit(rows, "competitor"), rows, "competitor")
        np.testing.assert_allclose(curve, curves(again, "competitor", rows))
        bundle = dict(version=VERSION, history=HISTORY, life=LIFE,
                      models={"competitor": model}, selected="competitor")
        pred = predict(bundle, prefix(), 60, 3, True)
        self.assertAlmostEqual(pred["probability"], curve[0, 2])
        self.assertEqual(predict(bundle, prefix(), 6)["horizon"], 2)
        self.assertIsNone(predict(bundle, [], 60, competitor=True)["probability"])
        self.assertIsNone(predict(bundle, [lap(2, red=True)], 60)["probability"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"models.joblib"
            joblib.dump(bundle, path)
            self.assertEqual(predict(joblib.load(path), prefix(), 60, 3, True), pred)

    def test_censored_metric(self):
        rows = [dict(n=1, event=False), dict(n=3, event=True), dict(n=6, event=False)]
        p = np.tile(np.arange(1, 7)*.1, (3, 1))
        result = metrics(rows, p, .5)
        self.assertEqual((result["n"], result["censored"], result["hits"]), (2, 1, 1))
        self.assertEqual(metrics(rows, p, .5, 1)["n"], 3)

    def test_scenarios(self):
        args = dict(gap=1., own_old=92., rival_old=92., own_fresh=90., rival_fresh=90.,
                    own_warmup=1., rival_warmup=1., pit_delta=.2, traffic_delta=.3,
                    uncertainty=1., remaining=10, condition="green")
        result = opportunity(**args)
        self.assertEqual(result["undercut"]["gap_s"], -.5)
        self.assertEqual(result["overcut"]["gap_s"], 3.5)
        self.assertEqual(result["undercut"]["range_s"], [-1.5, .5])
        for changes in (dict(gap=None), dict(condition="sc"), dict(remaining=2)):
            self.assertEqual(opportunity(**dict(args, **changes))["status"], "unknown")

    def test_timing_buffer(self):
        self.assertEqual(Context(1, {}, []).buffer, 5)
        self.assertEqual(Context(1, {}, [], buffer=15).buffer, 15)
        with self.assertRaises(ValueError):
            Context(1, {}, [], buffer=-1)

    def test_paired_replay(self):
        from irps.pit import compare_rival
        a = [dict(r, position=2, context_cutoff=100, ahead_s=1.) for r in prefix()]
        b = [dict(r, driver_number=1, position=1, context_cutoff=99) for r in a]
        scenario = dict(own_fresh=89., rival_fresh=89., own_warmup=1., rival_warmup=1.,
                        pit_delta=.1, traffic_delta=.2, uncertainty=.7)
        result = compare_rival(a, b, 60, **scenario)
        self.assertAlmostEqual(result["undercut"]["gap_s"], .3)
        b[-1]["context_cutoff"] = 101
        self.assertEqual(compare_rival(a, b, 60, **scenario)["status"], "unknown")
        self.assertEqual(compare_rival(a, [], 60)["status"], "unknown")
