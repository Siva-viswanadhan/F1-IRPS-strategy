"""Offline timing boundaries and controlled ablation checks."""

import unittest
from datetime import datetime, timezone

from irps import pace
from irps.context import Context, Control, Timeline, weather
from irps.pace_data import examples
from irps.pace_v2 import ARMS, design, enrich, predict, score


def event(t, **kwargs):
    return dict(date=datetime.fromtimestamp(t, timezone.utc).isoformat(), session_key=1, **kwargs)


def lap(n, car=1):
    return dict(session_key=1, driver_number=car, lap_number=n, lap_s=90.,
                start_utc=event(n*90)["date"], pit_in=False, pit_out=False,
                sector_residual_s=0., sector1_s=30.)


class ContextTests(unittest.TestCase):
    def test_weather(self):
        rows = [event(301, rainfall=1), event(300, track_temperature=26, rainfall=0),
                event(0, track_temperature=20)]
        line = Timeline(rows)
        x, when = weather(line, 300)
        self.assertEqual((when, x["rainfall"], x["track_temperature_change"]), (300, 0, 6))
        self.assertEqual(weather(line, 421)[1], 301)
        self.assertIsNone(weather(line, 422)[1])
        self.assertEqual(weather(Timeline([]), 300)[0]["weather_missing"], 1)

    def test_control(self):
        c = Control([event(10, message="VIRTUAL SAFETY CAR DEPLOYED"),
                     event(20, message="VIRTUAL SAFETY CAR ENDING"),
                     event(30, message="SAFETY CAR DEPLOYED"),
                     event(40, message="SAFETY CAR IN THIS LAP"),
                     event(50, message="TRACK CLEAR"),
                     event(60, message="RED FLAG")])
        self.assertEqual(c.state(9)[0], "unknown")
        self.assertEqual(c.state(20), ("vsc", True))
        self.assertEqual(c.overlap(10, 30), {"vsc"})
        self.assertEqual(c.overlap(29, 31), {"vsc", "sc"})
        self.assertEqual(c.state(40), ("sc", True))
        self.assertEqual(c.state(50)[0], "green")
        self.assertEqual(c.state(60)[0], "red")
        self.assertEqual(c.state(3661)[0], "unknown")

    def test_sector_scope(self):
        c = Control([event(1, scope="Sector", sector=2, flag="YELLOW"),
                     event(2, scope="Sector", sector=3, flag="CLEAR"),
                     event(3, scope="Sector", sector=2, flag="CLEAR")])
        self.assertEqual(c.state(2)[0], "yellow")
        self.assertEqual(c.state(3)[0], "green")

    def test_traffic(self):
        feeds = {"position": [event(170, driver_number=1, position=3),
                              event(250, driver_number=1, position=2),
                              event(250, driver_number=2, position=1),
                              event(250, driver_number=3, position=3)],
                 "intervals": [event(264, driver_number=1, interval=.6),
                               event(265, driver_number=3, interval=3.1),
                               event(266, driver_number=1, interval=42)]}
        c = Context(1, feeds, [dict(lap(2, 2), lap_s=83.), lap(3, 2)])
        _, _, x, audit = c.at(lap(2))
        self.assertEqual(audit["cutoff"], 265)
        self.assertEqual((x["ahead_s"], x["behind_s"], x["places_gained"]), (.6, 3.1, 1))
        self.assertEqual(x["relative_to_ahead_s"], 7)
        self.assertEqual(x["ahead_near"], 1)
        self.assertEqual(c.at(lap(3))[2]["gap_missing"], 1)

    def test_missing_and_cross_session(self):
        c = Context(1, {}, [])
        self.assertEqual(c.at(dict(lap(2), start_utc=None))[3], {})
        self.assertEqual(c.at(dict(lap(2), sector_residual_s=None))[3]["cutoff"], 180)
        with self.assertRaises(ValueError):
            Context(2, {"weather": [event(1)]}, [])
        with self.assertRaises(ValueError):
            enrich(examples([lap(2), lap(3)], "A")[0], lap(2),
                   dict(lap(3), start_utc=event(260)["date"]), c, 2024)

    def test_no_future_context(self):
        def build(feeds):
            s = examples([lap(2), lap(3)], "A")[0]
            return enrich(s, lap(2), lap(3), Context(1, feeds, []), 2024)
        before = build({})
        after = build({"weather": [event(280, rainfall=1)],
                       "race_control": [event(280, message="SAFETY CAR DEPLOYED")],
                       "intervals": [event(280, interval=.1, driver_number=1)]})
        self.assertEqual(after["condition"], "sc")
        for arm in ARMS:
            self.assertEqual(design([before], arm)[0]["x"], design([after], arm)[0]["x"])

    def test_reproducibility_and_replay(self):
        laps = [dict(lap(i), lap_s=90. + i % 3) for i in range(2, 27)]
        c = Context(1, {}, [])
        samples = [enrich(s, a, b, c, 2024) for s, a, b in
                   zip(examples(laps, "A"), laps, laps[1:])]
        rows = design(samples, "E")
        models = pace.fit(rows)
        self.assertEqual(score(models, rows, []), score(pace.fit(rows), rows, []))
        for name, model in models.items():
            bundle = dict(models=models, arm="E", selected=name)
            self.assertAlmostEqual(predict(bundle, laps[:4], c, 2024, "A"),
                                   pace.forecast(model, [rows[3]["x"]])[0])


if __name__ == "__main__":
    unittest.main()
