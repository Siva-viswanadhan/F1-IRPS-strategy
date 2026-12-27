"""Frozen pit evaluation with synthetic driver histories."""

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import numpy as np

from irps import pit_eval as pit


def origin(lap, n, event=True, car=4, session=10, remaining=12):
    return dict(session=session, car=car, lap=lap, n=n, event=event, circuit="A",
                availability="missing", x=dict(remaining=remaining, driver="A", team="T",
                compound="HARD", phase="middle", condition="sc", rainfall=1, age=lap))


def visit(lap, car=4):
    return dict(session=10, car=car, lap=lap, kind="change")


class PitHoldoutTests(unittest.TestCase):
    def test_overlapping_alerts_and_new_stint(self):
        rows = [origin(8, 1), origin(4, 1), origin(2, 3), origin(2, 3, car=5)]
        visits = [visit(5), visit(9), visit(5, 5), visit(1)]
        pred = np.ones((4, 6))
        pred[3] = 0
        result = pit.stop_metrics(rows, pred, .5, visits)
        self.assertEqual(result["hits"], 2)
        self.assertEqual(result["suppressed"], 1)
        self.assertEqual(result["median_lead_laps"], 2)
        self.assertEqual(result["uncovered"], 1)
        self.assertEqual(result["missed"], 1)
        self.assertEqual(result["recall"], 2/3)

    def test_false_expiry_censoring_and_finish(self):
        rows = [origin(2, 6, False), origin(8, 1, False), origin(9, 1, False),
                origin(9, 1, False, session=11, remaining=1)]
        pred = np.ones((4, 6))
        pred[-1, 0] = .1
        result = pit.stop_metrics(rows, pred, .5, [])
        self.assertEqual((result["false"], result["suppressed"], result["censored"]), (1, 1, 1))
        self.assertIsNone(result["recall"])
        self.assertIsNone(result["median_lead_laps"])

    def test_chronology(self):
        with self.assertRaisesRegex(ValueError, "unseen"):
            pit.collect(Path("."), {}, distances={9858: 50}, history={})
        with patch.object(pit, "dataset", return_value=[{"key": k} for k in (9869, 10, 9858)]):
            with self.assertRaisesRegex(ValueError, "follow"):
                pit.collect(Path("."), {}, distances={10: 50}, history={})

    def test_cli_frozen_models(self):
        rows = [origin(2, 3), origin(3, 6, False, car=5)]
        models = {a: pit.fit(rows, a) for a in pit.ARMS}
        bundle = dict(version=pit.VERSION, life={}, history={}, selected="age", models=models,
                      cutoffs={a: .01 for a in pit.ARMS})
        output = io.StringIO()
        with patch.object(pit.joblib, "load", return_value=bundle), \
                patch.object(pit, "collect", return_value=({}, rows, [visit(5)], [], {})) as collect, \
                patch.object(pit, "fit", side_effect=AssertionError), \
                patch("sys.argv", ["pit_eval", "--evaluate", "10", "60"]), redirect_stdout(output):
            pit.main()
        self.assertIs(collect.call_args.kwargs["history"], bundle["history"])
        results = json.loads(output.getvalue())["results"]
        self.assertEqual(set(results), set(pit.ARMS))
        for report in results.values():
            self.assertEqual(report["weather"]["rain"]["n"], 2)
            self.assertEqual(report["compound"]["HARD"]["n"], 2)
            self.assertEqual(report["stops"]["hits"], 1)
            self.assertEqual(report["cutoff"], .01)
