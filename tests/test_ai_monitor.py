"""Tests for the all-services watch, incident history, reliability analysis and harm trends (7 Dec 2026)."""
import datetime as dt, json, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import watch, incidents, ai_reliability, harm_trends, aicheck, os

NOW = dt.datetime(2026, 12, 7, 12, 0, tzinfo=dt.timezone.utc)

class WatchTest(unittest.TestCase):
    def test_config_ids_unique_and_categories_known(self):
        ids = [p["id"] for p in watch.CFG["providers"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(p["cat"] in watch.CFG["categories"] for p in watch.CFG["providers"]))
        self.assertGreaterEqual(len(ids), 40)

    def test_daily_counts_down_only_after_two_failures_and_unreported(self):
        t = lambda m: (NOW + dt.timedelta(minutes=15 * m)).isoformat()
        rows = [json.dumps({"t": t(0), "s": {"x": ["u", 100, "o", "n"]}}),
                json.dumps({"t": t(1), "s": {"x": ["d", None, "f", "n"]}}),
                json.dumps({"t": t(2), "s": {"x": ["x", None, "f", "n"]}}),
                json.dumps({"t": t(3), "s": {"x": ["x", None, "f", "M"]}}),
                json.dumps({"t": t(4), "s": {"x": ["u", 120, "o", "n"]}})]
        d = watch.daily(rows)[NOW.date().isoformat()]["x"]
        self.assertEqual((d["checks"], d["answered"], d["failed"], d["unreported"], d["trouble"]), (5, 2, 2, 1, 1))

    def test_compact_cell(self):
        self.assertEqual(watch.compact("up", {"state": "ok", "latency_ms": 80}, {"indicator": "none"}), ["u", 80, "o", "n", "door"])
        self.assertEqual(watch.compact("unknown", None, None), ["?", None, "-", "-", "door"])
        self.assertEqual(watch.compact("up", {"state": "ok", "latency_ms": 300, "ai": True}, None)[4], "ai")

class AiCheckTest(unittest.TestCase):
    def test_no_key_means_no_ai_check(self):
        os.environ.pop("XAI_API_KEY", None)
        self.assertIsNone(aicheck.check("xai", "2026-12-07", {}))
        self.assertIsNone(aicheck.check("unknown-service", "2026-12-07", {}))

    def test_rank_prefers_small_text_models(self):
        self.assertEqual(aicheck.rank(["gpt-5", "o4-mini", "gpt-4o-mini", "text-embedding-3", "gpt-4o-mini-tts"], "oai"), "gpt-4o-mini")
        self.assertEqual(aicheck.rank(["gemini-3-pro", "gemini-3.5-flash-lite", "gemini-3.5-flash"], "gemini"), "gemini-3.5-flash-lite")
        self.assertEqual(aicheck.rank(["claude-opus-5", "claude-haiku-5"], "anthropic"), "claude-haiku-5")
        self.assertTrue(aicheck.rank(["a/big", "b/small:free"], "openrouter_free").endswith(":free"))

class IncidentsTest(unittest.TestCase):
    def test_read_impact(self):
        self.assertEqual(incidents.read_impact("Scheduled maintenance"), "maintenance")
        self.assertEqual(incidents.read_impact("API outage"), "major")
        self.assertEqual(incidents.read_impact("Elevated errors on chat"), "minor")

    def test_merge_keeps_end_found_later(self):
        a = [{"id": "1", "title": "x", "start": "2026-12-01T00:00:00+00:00", "end": None, "minutes": None}]
        b = [{"id": "1", "title": "x", "start": "2026-12-01T00:00:00+00:00", "end": "2026-12-01T01:00:00+00:00", "minutes": 60}]
        m = incidents.merge(incidents.merge([], a, NOW), b, NOW)
        self.assertEqual(m[0]["minutes"], 60)
        c = incidents.merge(m, a, NOW)   # a later reading without an end does not erase it
        self.assertEqual(c[0]["minutes"], 60)

class ReliabilityTest(unittest.TestCase):
    def test_reported_window_and_since(self):
        items = [{"impact": "minor", "start": (NOW - dt.timedelta(days=d)).isoformat(), "minutes": 30, "approx": False} for d in (1, 5, 20)]
        items.append({"impact": "maintenance", "start": (NOW - dt.timedelta(days=2)).isoformat(), "minutes": 600})
        r = ai_reliability.reported(items, NOW, 90)
        self.assertEqual(r["incidents"], 3)
        self.assertIsNotNone(r["since"])          # the feed only goes back 20 days
        self.assertAlmostEqual(r["per_30d"], 4.5, places=1)
        self.assertEqual(r["median_fix_min"], 30)
        self.assertEqual(ai_reliability.reported([], NOW, 90)["incidents"], 0)

class HarmTrendsTest(unittest.TestCase):
    def test_norm_names(self):
        self.assertEqual(harm_trends.norm_names('["openai", "microsoft"]'), ["OpenAI", "Microsoft"])
        self.assertEqual(harm_trends.norm_names("unknown"), [])

    def test_rising_compares_same_months_a_year_earlier(self):
        today = dt.date(2026, 12, 7)
        inc = [{"d": dt.date(2026, 10, 3), "cat": "Deepfakes, scams and fraud", "dev": [], "dep": [], "sector": [], "country": [], "risk": ""}] * 9
        inc += [{"d": dt.date(2025, 10, 3), "cat": "Deepfakes, scams and fraud", "dev": [], "dep": [], "sector": [], "country": [], "risk": ""}] * 3
        res = harm_trends.analyse(inc, today)
        self.assertEqual(res["rising_window"]["recent"], ["2026-09", "2026-10", "2026-11"])
        self.assertEqual(res["rising"][0]["ratio"], 3.0)
        self.assertEqual(len(res["months"]), 24)

    def test_parse_reads_export_header(self):
        rows = [["AI Incident Database"], ["GROUPS"], ["Incident ID", "date", "year", "title", "description", "deployer", "developer", "harmed", "Sector of Deployment", "Country Code"],
                ["1", "2026-11-02", "2026", "Deepfake scam call", "voice clone fraud", "unknown", "openai", "x", "finance", "US"]]
        out = harm_trends.parse(rows)
        self.assertEqual(out[0]["cat"], "Deepfakes, scams and fraud")
        self.assertEqual(out[0]["dev"], ["OpenAI"])
        self.assertEqual(out[0]["country"], ["US"])

if __name__ == "__main__":
    unittest.main()

class PeopleDownTest(unittest.TestCase):
    def test_spike_matched_with_open_incident(self):
        from unittest import mock
        start = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)
        h = [5] * 160; h[154] = 200; h[100] = 150
        with mock.patch.object(ai_reliability, "load", lambda p, d=None: {"x": {"down_chatter": {"start": start.isoformat(), "hourly": h}}} if str(p).endswith("social.json") else d):
            r = ai_reliability.people_down([("ChatGPT", [{"impact": "minor", "start": "2026-12-07T10:10:00+00:00", "end": "2026-12-07T11:00:00+00:00"}])])
        self.assertEqual([x["open_incidents"] for x in r["spikes"]], [[], ["ChatGPT"]])

class AiFallbackTest(unittest.TestCase):
    def test_next_model_after_404_and_billing_note(self):
        from unittest import mock
        calls = []
        def fake_req(url, key, kind, body=None):
            if url.endswith("/models"): return 200, 5, json.dumps({"data": [{"id": "a-mini"}, {"id": "b-small"}]}).encode()
            calls.append(body["model"])
            return (404, 5, b"") if body["model"] == "a-mini" else (200, 7, json.dumps({"choices": [{"message": {"content": "OK"}}]}).encode())
        with mock.patch.dict(os.environ, {"XAI_API_KEY": "k"}), mock.patch.object(aicheck, "_req", fake_req):
            models = {}
            r = aicheck.check("xai", "2026-12-07", models)
        self.assertEqual((r["state"], r["model"]), ("ok", "b-small"))
        self.assertEqual(models["xai"]["bad"], ["a-mini"])
        with mock.patch.dict(os.environ, {"XAI_API_KEY": "k"}), mock.patch.object(aicheck, "_req", lambda u, k, kd, b=None: (200, 1, json.dumps({"data": [{"id": "m"}]}).encode()) if u.endswith("/models") else (402, 1, b"")):
            r = aicheck.check("xai", "2026-12-07", {})
        self.assertEqual(r["state"], "probe_issue"); self.assertIn("402", r["note"])
