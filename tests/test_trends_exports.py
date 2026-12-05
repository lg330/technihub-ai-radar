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
            self.assertEqual((r["harm_30d"], r["deaths_reported_30d"], r["sensitive_reports_30d"], r["breakthroughs_30d"]), (2, 1, 1, 1))   # all reports count
            self.assertEqual((r["services_responding"], r["services_total"], r["agent_tool_servers"]), (2, 3, 100))
            self.assertEqual(j["availability_30d"]["a"], {"checks": 2, "responded_pct": 100.0})   # old check left out
            self.assertEqual(j["availability_30d"]["b"], {"checks": 1, "responded_pct": 0.0})     # unknown not counted

class ExportsAndMonthly(unittest.TestCase):
    def test_csv_includes_all_reports_and_monthly_is_a_draft(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "site" / "data"; d.mkdir(parents=True); seed(d)
            exports.DATA, exports.OUT = d, d / "csv"; exports.main()
            harm_csv = (d / "csv" / "harm.csv").read_text()
            self.assertIn("A", harm_csv); self.assertIn(",S,", harm_csv)
            idx = json.loads((d / "downloads.json").read_text())
            self.assertTrue(any(f["file"] == "csv/harm.csv" and f["rows"] == 3 for f in idx["files"]))
            monthly.DATA, monthly.DRAFTS = d, Path(t) / "reports_drafts"
            monthly.main(["monthly.py", "2026-11"])
            html = (Path(t) / "reports_drafts" / "2026-11.html").read_text()
            self.assertIn("DRAFT for review", html)
            self.assertIn(">S<", html)   # every report is described (owner rule, 5 Dec 2026)
            self.assertNotIn("counted but not described", html)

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


class NewsFeeds(unittest.TestCase):
    RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>T</title>
      <item><title>OpenAI unveils new model</title><link>https://ex.com/a</link><pubDate>Fri, 04 Dec 2026 06:00:00 GMT</pubDate></item>
      <item><title>Phone prices rise</title><link>https://ex.com/b</link><pubDate>Fri, 04 Dec 2026 05:00:00 +0000</pubDate></item>
      <item><title>No date here</title><link>https://ex.com/c</link></item></channel></rss>"""
    ATOM = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title>R</title>
      <entry><title>Chatbot  outage hits users</title><link rel="alternate" href="https://ex.org/x"/><updated>2026-12-03T22:10:00Z</updated></entry></feed>"""

    def setUp(self):
        import trending; self.t = trending
        self.now = __import__("datetime").datetime(2026, 12, 4, 7, 0, tzinfo=__import__("datetime").timezone.utc)

    def test_parse_rss_and_atom(self):
        r = self.t.parse_feed(self.RSS)
        self.assertEqual([x[0] for x in r], ["OpenAI unveils new model", "Phone prices rise"])   # undated item skipped
        a = self.t.parse_feed(self.ATOM)
        self.assertEqual(a[0][:2], ("Chatbot outage hits users", "https://ex.org/x"))
        self.assertEqual(a[0][2].hour, 22)

    def test_collect_filters_general_feeds_and_survives_failures(self):
        from unittest import mock
        feeds = [("Gen", "https://gen", False), ("AIfeed", "https://ai", True), ("Down", "https://down", True)]
        def fake(url, timeout=30):
            if url == "https://down": raise OSError("refused")
            return self.RSS
        with mock.patch.object(self.t, "fetch", fake), mock.patch.object(self.t.time, "sleep"):
            got, status = self.t.collect(self.now, feeds)
        self.assertEqual(set(got), {"https://ex.com/a", "https://ex.com/b"})       # AI feed keeps both, general keeps AI only
        self.assertEqual([s["ok"] for s in status], [True, True, False])
        self.assertEqual(status[0]["items"], 1)

    def test_merge_prunes_and_split_dedupes(self):
        old = {"u-old": ["Old AI story", "2026-11-20T00:00:00+00:00", "X"], "u1": ["AI wins prize", "2026-12-01T00:00:00+00:00", "X"]}
        new = {"u2": ["AI wins prize", "2026-12-04T05:00:00+00:00", "Y"], "u3": ["AI wins prize!", "2026-12-04T06:00:00+00:00", "Z"]}
        h = self.t.merge(old, new, self.now)
        self.assertNotIn("u-old", h)
        today, week = self.t.split(h, self.now)
        self.assertEqual(len(today), 1)       # syndicated copy counted once
        self.assertEqual(len(week), 1)

    def test_main_keeps_previous_file_when_every_feed_fails(self):
        import tempfile, json
        from pathlib import Path
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "trending.json").write_text('{"keep": 1}')
            with mock.patch.object(self.t, "DATA", Path(d)), mock.patch.object(self.t, "collect", return_value=({}, [{"outlet": "A", "ok": False}])):
                self.t.main(self.now)
            self.assertEqual(json.loads((Path(d) / "trending.json").read_text()), {"keep": 1})


class RisingMerge(unittest.TestCase):
    def test_words_from_the_same_headlines_merge(self):
        import trending
        today = [{"title": f"Jensen Huang warns senators story {i}", "url": str(i)} for i in range(5)] + \
                [{"title": f"Quantum chip record claim {i}", "url": "q%d" % i} for i in range(4)]
        terms = [x["term"] for x in trending.rising(today, [{"title": "unrelated", "url": "w"}] * 30)]
        self.assertEqual(sum(1 for t in terms if "jensen" in t or "huang" in t or "senators" in t or "warns" in t), 1)
        self.assertTrue(any("quantum" in t or "chip" in t or "record" in t for t in terms))
