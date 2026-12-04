import datetime as dt, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import due

U = dt.timezone.utc


class Due(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.p = Path(self.d.name) / "x.json"
    def tearDown(self): self.d.cleanup()
    def put(self, t): self.p.write_text(json.dumps({"generated_at": t}))

    def test_hourly_ignores_the_clock_minute(self):
        self.put("2026-12-04T07:38:00+00:00")
        self.assertFalse(due.due("hourly", self.p, now=dt.datetime(2026, 12, 4, 8, 17, tzinfo=U)))   # 39 min
        self.assertTrue(due.due("hourly", self.p, now=dt.datetime(2026, 12, 4, 8, 38, tzinfo=U)))    # 60 min, at :38
        self.assertTrue(due.due("hourly", Path(self.d.name) / "missing.json"))

    def test_daily_runs_once_after_its_hour(self):
        self.put("2026-12-04T07:46:00+00:00")
        self.assertFalse(due.due("daily", self.p, 3, now=dt.datetime(2026, 12, 5, 2, 50, tzinfo=U)))   # before 03:00
        self.assertTrue(due.due("daily", self.p, 3, now=dt.datetime(2026, 12, 5, 3, 44, tzinfo=U)))    # first run after
        self.put("2026-12-05T03:44:00+00:00")
        self.assertFalse(due.due("daily", self.p, 3, now=dt.datetime(2026, 12, 5, 9, 0, tzinfo=U)))    # already done

    def test_monthly_until_draft_exists(self):
        d = Path(self.d.name)
        self.assertFalse(due.due("monthly", d, 4, now=dt.datetime(2027, 1, 1, 3, 30, tzinfo=U)))
        self.assertTrue(due.due("monthly", d, 4, now=dt.datetime(2027, 1, 1, 5, 10, tzinfo=U)))
        (d / "2026-12.html").write_text("x")
        self.assertFalse(due.due("monthly", d, 4, now=dt.datetime(2027, 1, 2, 5, 10, tzinfo=U)))


if __name__ == "__main__":
    unittest.main()
