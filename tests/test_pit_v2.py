"""Synthetic edge cases. Production data are checked separately by the evaluation CLI."""
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np

from irps import pit, pit_eval, pit_v2 as v2
from irps.pit_events import reconstruct, constraints, relabel
from irps.pit_v2_eval import timeline, SPLITS, train_response, response_results
from irps.pit_validation import STRICT


def date(t):
    return datetime.fromtimestamp(1700000000+t, timezone.utc).isoformat()


def lap(i, stint=1):
    return dict(session_key=10, driver_number=5, driver="ABC", lap_number=i, stint=stint,
                compound="HARD", start_utc=date(90*(i-1)), lap_s=90, pit_in=i == 2,
                pit_out=i == 3, cutoff=1700000000+90*i-15)


def control(*messages):
    return timeline([dict(date=date(t), message=m) for t, m in messages])


class Evidence(unittest.TestCase):
    def setUp(self):
        self.stream = [lap(1), lap(2), lap(3, 2)]
        self.pit = dict(driver_number=5, session_key=10, lap_number=2, date=date(201))

    def events(self, raw=None, ctrl=None):
        return reconstruct(10, self.stream, [self.pit] if raw is None else raw,
                           {"number_of_laps": 3}, ctrl or control((0, "TRACK CLEAR")))

    def test_same_compound_set_boundary_and_v1(self):
        self.assertEqual(self.events()[0]["quality"], "confirmed")
        self.assertEqual(pit.event(self.stream, 1), "change")
        self.stream[2]["stint"] = 1
        self.assertEqual(self.events()[0]["kind"], "no_set_evidence")
        self.pit["stop_duration"] = 0
        self.assertEqual(self.events()[0]["kind"], "possible_drive_through")

    def test_entry_alignment_is_inferred(self):
        self.stream[1]["stint"] = 2
        e = self.events()[0]
        self.assertEqual((e["kind"], e["quality"]), ("entry_aligned", "inferred"))
        label = relabel(dict(lap=1, event=True, n=1, reason="change"), {2: [e]})
        self.assertEqual((label["event"], label["n"]), (False, 0))

    def test_duplicate_and_unlinked(self):
        self.assertEqual([e["kind"] for e in self.events([self.pit]*2)], ["multiple"]*2)
        self.assertEqual(self.events([dict(self.pit, driver_number=7)])[0]["kind"], "unlinked")
        self.stream[2]["driver"] = "XYZ"
        self.assertEqual(self.events()[0]["kind"], "conflict")

    def test_timestamp_and_missing_compound(self):
        self.pit["date"] = date(900)
        self.assertEqual(self.events()[0]["kind"], "conflict")
        self.pit["date"] = None
        self.assertEqual(self.events()[0]["quality"], "inferred")
        self.stream[2]["compound"] = None
        self.assertEqual(self.events()[0]["quality"], "uncertain")

    def test_terminal_and_retirement(self):
        events = reconstruct(10, self.stream[:2], [self.pit], {"dnf": True}, control())
        self.assertEqual([e["kind"] for e in events], ["terminal", "retirement"])

    def test_red_change_is_not_a_pit(self):
        self.stream[1]["pit_in"] = self.stream[2]["pit_out"] = False
        self.assertEqual(self.events([], control((140, "RED FLAG")))[0]["kind"], "red_change")

    def test_rules_and_wet_exemption(self):
        self.assertEqual(constraints(2025, "Monaco", "Race", [lap(1)], 77)["sets_lower_bound"], 2)
        self.assertEqual(constraints(2025, "Miami", "Race", [lap(1)], 50)["dry_needed"], 1)
        wet = dict(lap(1), compound="INTERMEDIATE")
        self.assertEqual(constraints(2026, "Miami", "Race", [wet], 50)["dry_needed"], 0)
        self.assertIsNone(constraints(2024, "Miami", "Race", [wet], 50)["dry_needed"])

    def test_weekend_limit_requires_counted_laps(self):
        q = constraints(2025, "Lusail", "Sprint", [lap(1)], 10, counted=24, proposed=2)
        self.assertTrue(q["exceeds_limit"])
        self.assertIsNone(q["dry_needed"])
        self.assertIsNone(constraints(2025, "Lusail", "Race", [lap(1)], 56)["capacity"])
        self.assertNotIn("limit", constraints(2026, "Lusail", "Race", [lap(1)], 56)["rule"])


class Forecast(unittest.TestCase):
    def setUp(self):
        self.x = dict(completed_lap=1, compound="HARD", phase="early", age=0, stint=1,
                      remaining=54, progress=1/55, previous_length=-1, trend_s=0,
                      driver="ABC", team="one")
        self.prior = v2.history([dict(driver="ABC", team="one", compound="HARD", circuit="A",
                                      progress=p, lane=22) for p in (.2, .4, .6)])
        self.ctrl = control((0, "TRACK CLEAR"), (95, "VSC DEPLOYED"), (130, "VSC ENDING"),
                            (150, "TRACK CLEAR"), (180, "SAFETY CAR DEPLOYED"))

    def features(self, peers=(), at=None):
        return v2.context(self.x, [lap(1)], "A", 2025, self.ctrl, self.prior, peers, at)

    def test_control_transitions(self):
        for t, mode, state, ending in [(100, "vsc", "deployment", 0), (131, "vsc", "deployment", 1),
                                        (155, "green", "restart", 0), (181, "sc", "deployment", 0)]:
            r = self.features(at=1700000000+t)["response"]
            self.assertEqual((r["mode"], r["transition"], r["ending"]), (mode, state, ending))

    def test_prefix_and_rival_availability(self):
        future = dict(lap(3), driver_number=8)
        self.assertEqual(self.features([future]), self.features())
        self.assertEqual(self.features()["response"]["mode"], "green")
        with self.assertRaises(ValueError):
            self.features(at=1700000010)
        self.assertEqual(self.features([future], at=1700000280)["rival"]["recent_exits"], 1)

    def test_phase_identity_and_fallback(self):
        self.x["driver"] = "unseen"
        x = v2.design(self.features(), "F")
        self.assertNotIn("driver", x)
        self.assertAlmostEqual(x["driver_timing"], 1/55-.4)
        self.assertEqual((x["age"], x["stops"], x["opportunities"]), (1, 0, 9))
        self.assertNotIn("mode", v2.design(self.features(), "C"))

    def test_unsupported_and_censored(self):
        model, support = train_response([])
        bundle = dict(reaction=model, support=support)
        f = self.features(at=1700000100)
        self.assertIsNone(v2.reaction(bundle, f)["probability"])
        d = response_results(bundle, [dict(session=1, time=3, mode="vsc", y=None, features=f)])
        self.assertEqual(d["vsc"]["known"], 0)

    def test_persistence_calibration_replay(self):
        f = self.features()
        rows = [dict(x=dict(v2.design(f, "F"), age=i), event=i%3 == 0, n=2) for i in range(1, 31)]
        model = pit_eval.calibrate(pit_eval.fit(rows[:18], "context"), rows[18:], "context")
        bundle = dict(version=v2.VERSION, models={"F": model})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"bundle"
            joblib.dump(bundle, path)
            out = v2.predict(joblib.load(path), f)
        self.assertEqual(out, v2.predict(bundle, f))
        self.assertTrue(np.all(np.diff(out["cumulative"]) >= 0))
        self.assertAlmostEqual(out["probability"], pit.curves(model, "context", rows[:1])[0, -1])
        self.assertFalse(STRICT.intersection(sum(SPLITS.values(), [])))

    def test_crossover_timing_is_not_success(self):
        rival = dict(cumulative=[.1, .3])
        self.assertEqual(v2.crossover(rival, 20, 19, 2, 3)["status"], "unknown")
        result = v2.crossover(rival, 20, 19, 2, 3, gap=1, own_old=92, rival_old=93, own_fresh=91,
                              rival_fresh=90, own_warmup=2, rival_warmup=3, uncertainty=3,
                              remaining=6, condition="green")
        self.assertAlmostEqual(result["undercut"]["rival_step_mass"], .2)
        self.assertAlmostEqual(result["outside_two_laps"], .7)


    def test_historical_pair_cost_needs_clean_green_reference(self):
        stream = [dict(lap(i), pit_in=i == 3, pit_out=i == 4, lap_s=110 if i == 4 else 90)
                  for i in range(1, 7)]
        self.assertEqual(v2.pit_cost(stream, 3, control((0, "TRACK CLEAR"))), 20)
        self.assertIsNone(v2.pit_cost(stream, 3, control((0, "TRACK CLEAR"), (120, "VSC DEPLOYED"))))
        self.assertIsNone(v2.pit_cost(stream[:-1], 3, control((0, "TRACK CLEAR"))))
