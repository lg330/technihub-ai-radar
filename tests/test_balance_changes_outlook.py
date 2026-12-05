"""Offline tests: harm/breakthrough parsing, change log, daily outlook (no network)."""
import datetime as dt, json, shutil, sys, tempfile, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "probe"))
import balance, changes, outlook  # noqa: E402

NOW = dt.datetime(2026, 12, 3, 4, 0, tzinfo=dt.timezone.utc)
RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>AI Incident Database RSS Feed</title>
<item><title>Driver killed in robotaxi crash, family sues</title><link>https://news.example/a</link>
<description>Report text. https://incidentdatabase.ai/cite/1901</description><pubDate>Mon, 30 Nov 2026 00:00:00 GMT</pubDate></item>
<item><title>Second report on robotaxi crash</title><link>https://news.example/b</link>
<description>More. https://incidentdatabase.ai/cite/1901</description><pubDate>Tue, 01 Dec 2026 00:00:00 GMT</pubDate></item>
<item><title>Deepfake voice scam targets bank</title><link>https://news.example/c</link>
<description>https://incidentdatabase.ai/cite/1902</description><pubDate>Wed, 02 Dec 2026 00:00:00 GMT</pubDate></item>
<item><title>Old incident</title><link>https://news.example/d</link>
<description>https://incidentdatabase.ai/cite/1000</description><pubDate>Mon, 01 Jun 2026 00:00:00 GMT</pubDate></item>
<item><title>No incident link</title><link>https://news.example/e</link><description>none</description></item>
</channel></rss>"""

class Harm(unittest.TestCase):
    def test_grouping_labels_and_window(self):
        h = balance.parse_aiid(RSS, NOW)
        ids = [i["id"] for i in h["items"]]
        self.assertEqual(ids, [1902, 1901])                 # 1000 outside 30 days, unlinked item dropped
        crash = h["items"][1]
        self.assertEqual((crash["reports"], crash["date"], crash["death_reported"]), (2, "2026-11-30", True))
        self.assertEqual(crash["label"], "Death reported - AI's role not established")
        self.assertEqual(crash["category"], "Autonomous vehicles and robots")
        self.assertEqual(h["items"][0]["category"], "Deepfakes, scams and fraud")
        self.assertEqual(h["items"][0]["label"], "Reported - AI's role not established")
        self.assertEqual(h["counts"]["death_reported"], 1)
    def test_confirmed_only_from_official_list(self):
        h = balance.parse_aiid(RSS, NOW, {"1901": "https://court.example/ruling"})
        crash = [i for i in h["items"] if i["id"] == 1901][0]
        self.assertEqual((crash["label"], crash["confirmed_source"]), ("AI link confirmed by an official finding", "https://court.example/ruling"))
    def test_trending_filter(self):
        models = [{"id": "lab/Model-2", "tags": []}, {"id": "unsloth/Model-2-GGUF", "tags": []},
                  {"id": "x/Model-2-Uncensored-GGUF", "tags": []}, {"id": "y/Other", "tags": ["not-for-all-audiences", "nsfw"]},
                  {"id": "z/Voice", "tags": [], "pipeline_tag": "audio-to-audio"}]
        self.assertEqual([m["id"] for m in balance.parse_trending(models)], ["lab/Model-2", "z/Voice"])

class ChangesAndOutlook(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for mod in (changes, outlook): mod.DATA = self.tmp
        for f in ("graveyard.json", "regulation.json"): shutil.copy(HERE / "site" / "data" / f, self.tmp / f)
        self.write("incident.json", {"active": False})
        self.latest("up")
    def tearDown(self): shutil.rmtree(self.tmp)
    def write(self, name, obj): (self.tmp / name).write_text(json.dumps(obj))
    def latest(self, st, when=NOW):
        self.write("latest.json", {"generated_at": when.isoformat(), "providers": [
            {"id": "openai", "name": "OpenAI", "status": st, "basis": "our measurement", "status_page": None},
            {"id": "anthropic", "name": "Anthropic", "status": "up", "basis": "our measurement", "status_page": None}]})
    def test_baseline_then_only_real_changes(self):
        ev = changes.main(NOW); self.assertEqual([e["kind"] for e in ev], ["system"])
        self.assertEqual(changes.main(NOW), [])                  # nothing changed -> nothing logged
        self.latest("down")
        self.write("harm.json", {"items": [{"id": 1901, "headline": "Crash", "death_reported": True,
                                            "label": "Death reported - AI's role not established", "url": "u"}]})
        ev = changes.main(NOW)
        self.assertEqual(sorted(e["kind"] for e in ev), ["harm", "health"])
        self.assertEqual([e["level"] for e in ev if e["kind"] == "health"], ["alert"])
        self.assertIn("AI's role not established", [e["text"] for e in ev if e["kind"] == "harm"][0])
    def test_weather(self):
        self.assertEqual(outlook.build(NOW)["weather"], "green")
        self.latest("degraded"); self.assertEqual(outlook.build(NOW)["weather"], "amber")
        self.latest("down"); self.assertEqual(outlook.build(NOW)["weather"], "red")
        self.latest("up", NOW - dt.timedelta(hours=5)); self.assertEqual(outlook.build(NOW)["weather"], "grey")
        self.latest("up"); self.write("incident.json", {"active": True, "confirmed_by": "TechniHub management"})
        self.assertEqual(outlook.build(NOW)["weather"], "red")
    def test_outlook_text_is_draft_and_bilingual(self):
        o = outlook.build(NOW)
        self.assertIn("GM approval", o["approval"])
        self.assertIn("AI services today: Clear", o["post_en"])
        self.assertIn("خدمات الذكاء الاصطناعي اليوم", o["post_ar"])
        self.assertIn("Next model retirement", " ".join(o["lines"]))

if __name__ == "__main__":
    unittest.main()

class SafeMessaging(unittest.TestCase):
    def test_suicide_reports_are_shown_without_method_or_pin(self):
        rss = (b'<rss><channel><item><title>Teen died by suicide after chatbot use, family says</title><link>https://x/a</link>'
               b'<description>Report from Texas. https://incidentdatabase.ai/cite/2001</description><pubDate>Tue, 01 Dec 2026 00:00:00 GMT</pubDate></item></channel></rss>')
        h = balance.parse_aiid(rss, NOW)
        it = h["items"][0]
        self.assertTrue(it["sensitive"]); self.assertIsNone(it["where"])
        self.assertEqual(it["label"], "Death reported - AI's role not established")
        tmp = Path(tempfile.mkdtemp()); changes.DATA = tmp
        try:
            (tmp / "harm.json").write_text(json.dumps(h)); (tmp / "incident.json").write_text("{}")
            t = changes.ticker(NOW)["items"]   # owner rule, 5 Dec 2026: never hidden
            self.assertEqual(len(t), 1); self.assertIn("Teen died by suicide after chatbot use", t[0]["text"])
        finally:
            shutil.rmtree(tmp)

class Extras(unittest.TestCase):
    def test_locate(self):
        self.assertEqual(balance.locate("Deepfake scam hits UK bank", "")["name"], "United Kingdom")
        self.assertEqual(balance.locate("Robotaxi crash", "Report from San Francisco and Texas")["name"], "California, US")
        self.assertEqual(balance.locate("Scam targets South Korea users", "")["name"], "South Korea")
        self.assertIsNone(balance.locate("Chatbot gave wrong advice", "no place mentioned; us and them"))
        self.assertIsNone(balance.locate("Michael Jordan deepfake", ""))
    def test_ticker_ranking(self):
        tmp = Path(tempfile.mkdtemp()); changes.DATA = tmp
        try:
            (tmp / "latest.json").write_text(json.dumps({"providers": [
                {"name": "OpenAI", "status": "degraded", "basis": "b"}, {"name": "Anthropic", "status": "down", "basis": "b"}]}))
            (tmp / "harm.json").write_text(json.dumps({"items": [{"headline": "Crash", "label": "Death reported - AI's role not established",
                "death_reported": True, "url": "u", "date": "2026-12-02"}]}))
            (tmp / "incident.json").write_text(json.dumps({"active": False}))
            t = changes.ticker(NOW)
            self.assertEqual([i["kind"] for i in t["items"]], ["health", "harm", "health"])
            self.assertTrue(t["items"][0]["text"].startswith("Anthropic down"))
            self.assertIn("role not established", t["items"][1]["text"])
        finally:
            shutil.rmtree(tmp)

    def test_latest_strip_always_has_news_including_sensitive(self):
        tmp = Path(tempfile.mkdtemp()); changes.DATA = tmp
        try:
            (tmp / "harm.json").write_text(json.dumps({"items": [
                {"headline": "Deepfake", "label": "Reported - AI's role not established", "death_reported": False, "url": "u1", "date": "2026-12-02"},
                {"headline": "Private", "label": "Death reported - AI's role not established", "death_reported": True, "sensitive": True, "url": "u2", "date": "2026-12-02"}]}))
            (tmp / "editorial.json").write_text(json.dumps({"countdowns": [{"title": "Model retires", "date": "2027-01-14", "src": "s"}],
                "leader": {"index": "Index", "checked": "2026-12-03", "src": "s", "top": [["M", "Lab", 65]]}}))
            items = changes.ticker(NOW)["items"]
            texts = " | ".join(i["text"] for i in items)
            self.assertIn("Deepfake (AI's role not established)", texts)
            self.assertIn("Private - Death reported", texts)
            self.assertTrue(any(i["kind"] == "countdown" for i in items))
            self.assertEqual(items[-1]["kind"], "models")
            self.assertTrue(all(i["score"] < 70 for i in items if i["kind"] != "harm"))   # news; a reported death ranks like any other death
        finally:
            shutil.rmtree(tmp)


class HarmHistory(unittest.TestCase):
    def test_feed_shorter_than_30_days_is_labelled_and_history_kept(self):
        now = dt.datetime(2026, 12, 3, tzinfo=dt.timezone.utc)
        item = lambda i, d: {"id": i, "date": d, "category": "Other", "where": None, "death_reported": False, "confirmed_source": None}
        new = {"feed_from": "2026-11-16", "items": [item(3, "2026-12-01")]}
        out = balance.merge_history(dict(new), None, now)
        self.assertEqual((out["coverage_from"], out["full_window"]), ("2026-11-16", False))
        prev = {"coverage_from": "2026-10-20", "items": [item(2, "2026-11-10"), item(1, "2026-10-01"), item(3, "2026-12-01")]}
        out = balance.merge_history(dict(new), prev, now)
        self.assertEqual([i["id"] for i in out["items"]], [3, 2])          # old one dropped, duplicate not doubled
        self.assertEqual((out["coverage_from"], out["full_window"]), ("2026-11-03", True))


class TickerReadable(unittest.TestCase):
    def test_cve_codes_fold_into_plain_lines_and_kinds_are_capped(self):
        mk = lambda s, k, t: {"score": s, "kind": k, "text": t, "link": None, "t": "2026-12-04T10:00:00+00:00"}
        items = [mk(75, "security", "CRITICAL AI-software vulnerability CVE-2026-1 (langchain)")] + \
                [mk(55, "security", f"HIGH AI-software vulnerability CVE-2026-{n} ({w})") for n, w in [(2, "llm"), (3, "llm"), (4, "vllm"), (5, "ollama"), (6, "mcp"), (7, "transformers")]] + \
                [mk(48, "topic", f"Topic {n}") for n in range(4)]
        out = changes.per_kind(sorted(changes.readable(items), key=lambda i: -i["score"]), 2)
        sec = [i for i in out if i["kind"] == "security"]
        self.assertEqual(len(sec), 2)
        self.assertTrue(sec[0]["text"].startswith("Critical flaw in langchain"))
        self.assertLess(sec[0]["score"], 70)                       # not a red alert
        self.assertIn("6 serious flaws", sec[1]["text"]); self.assertIn("and others", sec[1]["text"])
        self.assertEqual(sum(1 for i in out if i["kind"] == "topic"), 2)

class MethodScrub(unittest.TestCase):
    def test_method_details_left_out_of_headline(self):
        rss = (b'<rss><channel><item><title>Man jumped from bridge after chatbot urged suicide</title><link>https://x/a</link>'
               b'<description>https://incidentdatabase.ai/cite/2002</description><pubDate>Tue, 01 Dec 2026 00:00:00 GMT</pubDate></item></channel></rss>')
        it = balance.parse_aiid(rss, NOW)["items"][0]
        self.assertTrue(it["sensitive"]); self.assertNotIn("bridge", it["headline"]); self.assertIn("method details left out", it["headline"])
