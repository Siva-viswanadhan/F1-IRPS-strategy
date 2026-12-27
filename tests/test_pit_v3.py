"""Protocol checks independent of local raw archives."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

import numpy as np

from irps import pit_v3 as v
from irps.pit_events import relabel
from irps.pit_v3_data import digest


def cases(session):
    rows = [dict(session=session, lap=10, car=i, n=6 if i else 2, event=i == 0,
                 x={"remaining": 18}) for i in range(4)]
    events = [dict(session=session, car=0, lap=12, kind="change")]
    pred = np.tile(np.arange(1, 7)*.05, (4, 1))
    return rows, pred, events


class Protocol(TestCase):
    def test_split_integrity(self):
        groups = [v.CAL, v.VALID, v.REVIEW, v.TEST]
        starts = {k: i for i, k in enumerate(sum(groups, ()))}
        v.isolation(groups, starts)
        for bad in [groups+[v.CAL], groups[::-1]]:
            with self.assertRaises(ValueError):
                v.isolation(bad, starts)

    def test_no_test_calibration(self):
        for key in (*v.VALID, *v.TEST, *v.REVIEW):
            with self.assertRaises(ValueError):
                v.offset(*cases(key)[:2])

    def test_no_test_thresholds(self):
        for key in (*v.CAL, *v.TEST, *v.REVIEW):
            with self.assertRaises(ValueError):
                v.choose(*cases(key))

    def test_observed_steps_and_censoring(self):
        rows, p, _ = cases(v.CAL[0])
        shift = v.offset(rows, p)
        rows.append(dict(n=0, session=v.CAL[0], event=False))
        self.assertAlmostEqual(v.offset(rows, np.vstack([p, p[0]])), shift)
        calibrated = v.apply_offset(p, shift)
        self.assertTrue(np.all(np.diff(calibrated) >= 0))
        np.testing.assert_allclose(v.apply_offset(p, 0.), p)
        self.assertAlmostEqual(v.hazards(calibrated)[0, :2].sum()
                               + v.hazards(calibrated)[1:].sum(), 1.)

    def test_repeated_policy_replay_preserves_forecasts(self):
        rows, p, events = cases(v.VALID[0])
        original = p.copy()
        policy = v.choose(rows, p, events)
        self.assertEqual(policy, v.choose(rows, p, events))
        self.assertEqual(set(policy), set(v.COST))
        np.testing.assert_array_equal(original, p)
        d = v.tally(rows, p, events, .2)
        self.assertEqual((d["hits"], d["false"], d["missed"]), (1, 3, 0))

    def test_missing_or_uncertain_event_censors(self):
        row = dict(cases(v.CAL[0])[0][0], reason="change")
        for evidence in ({}, {12: [dict(kind="change", quality="inferred")]},
                         {12: [dict(kind="conflict", quality="uncertain")]}):
            r = relabel(row, evidence)
            self.assertFalse(r["event"])
            self.assertEqual(r["n"], 1)

    def test_announcement_boundaries(self):
        row = cases(v.VALID[0])[0][0]
        event = dict(lap=10, time=110., mode="sc", y=1)
        self.assertIsNone(v.timing_record(event, row, 100, 110, 150))
        self.assertIsNone(v.timing_record(event, row, 108, 105, 150))
        self.assertIsNone(v.timing_record(event, row, 90, 105, 125)["target_two"])
        d = v.timing_record(event, row, 90, 105, 150)
        self.assertEqual((d["target_two"], d["target_current"]), (1, 0))

    def test_block_future_intervals(self):
        ctx = Mock()
        ctx.traffic.return_value = ({}, {"ahead": 121})
        with self.assertRaises(ValueError):
            v.live_snapshot(ctx, dict(time=120, car=1), dict(start_utc=None, lap_s=80))

    def test_invalid_curve(self):
        for p in (np.zeros((2, 2)), np.full((1, 6), np.nan), np.arange(6)[None, ::-1]):
            with self.assertRaises(ValueError):
                v.hazards(p)

    def test_unsupported_trigger_separate_from_pre_lap(self):
        records = [dict(mode="vsc", session=1, time=1, target_two=1, target_current=1,
                        pre_v1=.2, pre_v2=.1, announcement=None, live_traffic=None)]
        d = v.timing_scores(records)["vsc"]
        self.assertNotIn("announcement", d)
        self.assertAlmostEqual(d["pre_v1"]["brier"], .64)

    def test_snapshot_preservation(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"frozen"
            path.write_bytes(b"original fixture")
            before = digest(path)
            v.choose(*cases(v.VALID[0]))
            self.assertEqual(before, digest(path))
            path.write_bytes(b"changed fixture")
            self.assertNotEqual(before, digest(path))
