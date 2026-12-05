import datetime as dt, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import reliability as rl

L = [json.dumps({"t": "2026-12-04T10:00:00+00:00", "s": {"a": ["up", 100, "ok"], "b": ["degraded", 50, "ok"], "c": ["unknown", None]}}),
     json.dumps({"t": "2026-12-04T10:15:00+00:00", "s": {"a": ["down", None, "fail"], "b": ["up", 60, "ok"]}}),
     json.dumps({"t": "2026-12-05T10:00:00+00:00", "s": {"a": ["up", 120, "ok"], "b": ["up", 70, "ok"]}})]

class Reliability(unittest.TestCase):
    def test_daily_and_rank(self):
        with tempfile.TemporaryDirectory() as d:
            rl.merge(L, Path(d), dt.date(2026, 12, 5))
            m = json.loads((Path(d) / "2026-12.json").read_text())
            self.assertEqual(m["2026-12-04"]["a"], {"checks": 2, "answered": 1, "down": 1, "trouble": 1, "median_ms": 100, "ms_n": 1})
            self.assertNotIn("c", m["2026-12-04"])   # unknown readings are left out
            r = rl.rank(m)
            self.assertEqual([x["id"] for x in r], ["b", "a"])   # b answered every check
            self.assertEqual((r[1]["answered_pct"], r[1]["down_checks"], r[0]["trouble_pct"]), (66.67, 1, 33.3))
    def test_old_days_kept_when_history_moves_on(self):
        with tempfile.TemporaryDirectory() as d:
            rl.merge(L, Path(d), dt.date(2026, 12, 5)); rl.merge(L[2:], Path(d), dt.date(2026, 12, 5))
            self.assertIn("2026-12-04", json.loads((Path(d) / "2026-12.json").read_text()))
    def test_reported_problems_do_not_change_rank(self):
        days = {"x": {"open": {"checks": 10, "answered": 10, "down": 0, "trouble": 9, "median_ms": 50},
                      "quiet": {"checks": 10, "answered": 10, "down": 0, "trouble": 0, "median_ms": 90}}}
        self.assertEqual([r["id"] for r in rl.rank(days)], ["open", "quiet"])

if __name__ == "__main__": unittest.main()
