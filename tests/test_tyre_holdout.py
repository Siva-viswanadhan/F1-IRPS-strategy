import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import joblib

from irps import tyre_life_eval as replay


class HoldoutTests(unittest.TestCase):
    def setUp(self):
        self.bundle = dict(version=replay.VERSION, selected="B", models={"B": [.25]*6},
                           cutoffs={"B": .2}, compounds=["SOFT"], threshold=1., v1={})
        self.row = dict(session=1, compound="SOFT", weather="rain", n=2,
                        reason="crossed", event=True)

    def test_cli_saved_cutoff_and_censoring(self):
        rows = [self.row, dict(self.row, reason="pit", event=False),
                dict(self.row, session=2, compound="WET")]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"model.joblib"
            joblib.dump(self.bundle, path)
            original = path.read_bytes()
            output = io.StringIO()
            with patch("sys.argv", ["eval", "--out", folder, "--evaluate", "1", "2"]), \
                    patch.object(replay, "collect", return_value=(rows, {1: {}, 2: {}}, [])) as collect, \
                    redirect_stdout(output):
                replay.main()
            collect.assert_called_once_with(Path("data"), {}, 1., [1, 2])
            self.assertEqual(original, path.read_bytes())
        report = json.loads(output.getvalue())
        self.assertEqual(report["overall"]["hits"], 1)
        self.assertEqual(report["weather"]["rain"]["censored"], 1)
        self.assertEqual(report["overall"]["brier"], .75**2)
        self.assertEqual(report["unsupported"], {"WET": 1})
        self.assertEqual(report["session"]["2"]["origins"], 0)
        self.assertIsNone(report["brier_interval_95"])

    def test_bootstrap_and_no_support(self):
        rows = [dict(self.row, session=i) for i in range(3)]
        audit = {i: {} for i in range(3)}
        report = replay.frozen_report(self.bundle, rows, audit)
        self.assertEqual(report["brier_interval_95"], [.75**2]*2)
        self.bundle["compounds"] = []
        empty = replay.frozen_report(self.bundle, rows, audit)
        self.assertEqual(empty["overall"]["n"], 0)
        self.assertIsNone(empty["brier_interval_95"])

    def test_reject_reuse_and_earlier_races(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "original splits"):
                replay.collect(Path(folder), {}, 1., [replay.KEYS[0]])
            races = [dict(key=k) for k in [1] + replay.EXTRA]
            with patch.object(replay, "dataset", return_value=races):
                with self.assertRaisesRegex(ValueError, "test period"):
                    replay.collect(Path(folder), {}, 1., [1])
