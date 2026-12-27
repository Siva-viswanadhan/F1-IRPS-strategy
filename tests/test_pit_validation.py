"""Independent benchmark guards with no network, SQLite or production artifacts."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from irps import pit_validation as check
from irps.pit import event, follow, inputs


def sample(n, positive):
    return dict(session=9850, season=2025, lap=12, car=4, event=positive, n=n,
                x=dict(age=3, remaining=40, compound="HARD", condition="green"))


class IndependentTests(unittest.TestCase):
    def test_hash_guard(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder)/"model.joblib"
            f.write_bytes(b"fixture")
            with patch.object(check, "HASHES", {f.name: hashlib.sha256(b"fixture").hexdigest()}):
                check.verify(f.parent)
                f.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    check.verify(f.parent)

    def test_separation(self):
        self.assertFalse(set(check.RACES).intersection(check.pit.DISTANCE))
        self.assertFalse(set(check.RACES).intersection(check.pit.KEYS))
        self.assertTrue(check.STRICT < set(check.RACES))
        with self.assertRaisesRegex(ValueError, "diagnostic"):
            check.pit.collect(Path("."), {}, exclude_cars={9850: {4}})
        with self.assertRaisesRegex(ValueError, "unseen"):
            check.pit.collect(Path("."), {}, history={}, distances={9858: 50})

    def test_horizons(self):
        rows = [sample(3, True), sample(2, False), sample(6, False)]
        p = np.tile(np.arange(1, 7)*.1, (3, 1))
        for h in range(1, 7):
            s = check.summarize(rows, p, .25, h)
            self.assertEqual(s["positive"], int(h >= 3))
            self.assertEqual(s["n"], 3 if h <= 2 else 2)
            if h == 3:
                self.assertAlmostEqual(s["log_loss"], -np.log(.3*.7)/2)
                self.assertAlmostEqual(s["brier"], .29)
                self.assertAlmostEqual(s["ece"], .2)
        self.assertEqual(check.summarize([rows[1]], p[:1], .25, 3)["status"], "insufficient")

    def test_event_boundary(self):
        r = [dict(stint=1, lap_number=i, pit_in=False, pit_out=False, compound="SOFT")
             for i in range(1, 4)]
        r[1]["pit_in"] = r[2]["pit_out"] = True
        self.assertEqual(event(r, 1), "no_set_evidence")
        self.assertEqual(follow(r, 0, "session_end"), (0, "no_set_evidence"))
        r[2]["stint"] = 2
        self.assertEqual(follow(r, 0, "session_end"), (1, "change"))
        r[1]["red"] = True
        self.assertEqual(follow(r, 0, "session_end"), (0, "red"))

    def test_input_isolation(self):
        r = sample(3, True)
        original = inputs(r["x"], 2, "competitor")
        r.update(n=6, event=False, reason="session_end", next_compound="SOFT")
        self.assertEqual(original, inputs(r["x"], 2, "competitor"))
        self.assertNotIn("life_p", check.restrict([dict(r, x=dict(r["x"], life_p=.8))],
                                                   check.SUBSETS["D"])[0]["x"])

    def test_reproducible_and_unsupported(self):
        rows = [sample(3, True)]
        p = np.array([[.1,.2,.3,.4,.5,.6]])
        v = [dict(session=9850, car=4, lap=15, kind="change")]
        a = check.diagnostics(rows, p, .3, v)
        self.assertEqual(a, check.diagnostics(rows, p, .3, v))
        self.assertEqual(a["compound"]["WET"]["n"], 0)
        self.assertEqual(a["condition"]["green"]["status"], "insufficient")
        self.assertEqual(a["stops"]["hits"], 1)
        with self.assertRaises(ValueError):
            check.diagnostics(rows, p[:, ::-1], .3, v)
        with self.assertRaises(ValueError):
            check.diagnostics(rows, p*np.nan, .3, v)
