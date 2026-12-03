import datetime as dt, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import trends, exports, monthly

NOW = dt.datetime(2026, 12, 3, 4, 0, tzinfo=dt.timezone.utc)

def seed(d):
    (d / "harm.json").write_text(json.dumps({"items": [
        {"id": 1, "headline": "A", "url": "u1", "date": "2026-12-01", "category": "c", "label": "Reported", "death_reported": False, "sensitive": False},
        {"id": 2, "headline": "B", "url": "u2", "date": "2026-10-01", "category": "c", "label": "Reported", "death_reported": True, "sensitive": False},
        {"id": 3, "headline": "S", "url": "u3", "date": "2026-11-20", "category": "c", "label": "Death reported", "death_reported": True, "sensitive": True}]}))
    (d / "breakthroughs.json").write_text(json.dumps({"curated": [{"date": "2026-11-23", "area": "Security", "title": "T", "basis": "company announcement", "src": "s"}]}))
    (d / "latest.json").write_text(json.dumps({"providers": [{"status": "up"}, {"status": "degraded"}, {"status": "down"}]}))
    (d / "agents.json").write_text(json.dumps({"totals": {"servers": 100}}))
    (d / "history.jsonl").write_text("\n".join([
        json.dumps({"t": "2026-12-02T10:00:00+00:00", "s": {"a": ["up", 1], "b": ["down", None]}}),
        json.dumps({"t": "2026-12-02T10:15:00+00:00", "s": {"a": ["degraded", 1], "b": ["unknown", None]}}),
        json.dumps({"t": "2026-10-01T10:15:00+00:00", "s": {"a": ["down", 1]}}), "not json"]))

class Trends(unittest.TestCase):
    def test_point_availability_and_replace_same_day(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); seed(d); trends.DATA = d
            trends.main(NOW); trends.main(NOW)
            j = json.loads((d / "trends.json").read_text())
            self.assertEqual(len(j["rows"]), 1)
            r = j["rows"][0]
            self.assertEqual((r["harm_30d"], r["deaths_reported_30d"], r["sensitive_reports_30d"], r["breakthroughs_30d"]), (1, 0, 1, 1))
            self.assertEqual((r["services_responding"], r["services_total"], r["agent_tool_servers"]), (2, 3, 100))
            self.assertEqual(j["availability_30d"]["a"], {"checks": 2, "responded_pct": 100.0})   # old check left out
            self.assertEqual(j["availability_30d"]["b"], {"checks": 1, "responded_pct": 0.0})     # unknown not counted

class ExportsAndMonthly(unittest.TestCase):
    def test_csv_leaves_out_sensitive_and_monthly_is_a_draft(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "site" / "data"; d.mkdir(parents=True); seed(d)
            exports.DATA, exports.OUT = d, d / "csv"; exports.main()
            harm_csv = (d / "csv" / "harm.csv").read_text()
            self.assertIn("A", harm_csv); self.assertNotIn(",S,", harm_csv)
            idx = json.loads((d / "downloads.json").read_text())
            self.assertTrue(any(f["file"] == "csv/harm.csv" and f["rows"] == 2 for f in idx["files"]))
            monthly.DATA, monthly.DRAFTS = d, Path(t) / "reports_drafts"
            monthly.main(["monthly.py", "2026-11"])
            html = (Path(t) / "reports_drafts" / "2026-11.html").read_text()
            self.assertIn("DRAFT for review", html)
            self.assertIn("1 report(s) involving suicide or self-harm are counted but not described", html)
            self.assertNotIn(">S<", html)

if __name__ == "__main__":
    unittest.main()


class Rising(unittest.TestCase):
    def test_new_topic_rises_and_overlaps_merge(self):
        import trending
        today = [{"title": t, "url": "u%d" % i} for i, t in enumerate(
            ["AI breakthrough threatens Bitcoin encryption", "Bitcoin encryption fears after AI math proof", "Could AI break Bitcoin encryption?",
             "New chatbot launched for schools", "AI stocks rise"])]
        week = [{"title": "AI stocks rise again", "url": "w"}] * 20 + [{"title": "New chatbot launched", "url": "w2"}] * 5
        r = trending.rising(today, week)
        terms = [x["term"] for x in r]
        self.assertTrue(any("bitcoin" in t for t in terms))
        self.assertFalse(any(t == "stocks" for t in terms))             # common last week, not rising
        self.assertEqual(sum(1 for t in terms if "bitcoin" in t), 1)    # "bitcoin" and "bitcoin encryption" merged
        top = next(x for x in r if "bitcoin" in x["term"])
        self.assertEqual(top["count"], 3); self.assertLessEqual(len(top["examples"]), 3)
