import datetime as dt, json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import social as so

NOW = dt.datetime(2026, 12, 4, 7, 0, tzinfo=dt.timezone.utc)


class Keys(unittest.TestCase):
    def test_strong_names_and_pairs(self):
        self.assertEqual(so.keys_in("ChatGPT is down again, outage on the API"), {"openai", "openai+outage"})
        self.assertIn("anthropic+leak", so.keys_in("Anthropic system prompt leaked"))

    def test_weak_names_need_ai_context(self):
        self.assertEqual(so.keys_in("Claude Monet painting sold at auction"), set())
        self.assertEqual(so.keys_in("Gemini horoscope for today"), set())
        self.assertIn("anthropic", so.keys_in("Claude keeps refusing my coding prompts"))
        self.assertIn("google", so.keys_in("Gemini app now in Google Docs"))

    def test_label(self):
        self.assertEqual(so.label("openai+outage"), "OpenAI / ChatGPT · outage reports")


class Spikes(unittest.TestCase):
    def test_daily_spike_needs_volume_and_lift(self):
        base = [{"openai": 4, "deepseek": 1}] * 7
        sp = so.spikes_daily({"openai": 6, "deepseek": 8, "qwen": 2, "openai+outage": 3}, base, min_now=6, min_pair=3)
        self.assertIn("deepseek", sp)            # 8 vs 1 a day
        self.assertNotIn("openai", sp)           # 6 vs 4 a day: normal
        self.assertNotIn("qwen", sp)             # too few
        self.assertIn("openai+outage", sp)       # 3 vs 0 a day
        self.assertEqual(sp["deepseek"][:2], (8, 1.0))

    def test_bluesky_waits_for_baseline(self):
        smp = {"seconds": 120, "posts": 3000, "counts": {"anthropic": 20, "anthropic+outage": 12}}
        self.assertFalse(so.bluesky_spikes(smp, [])["baseline_ready"])
        self.assertEqual(so.bluesky_spikes(smp, [])["spikes"], {})
        hist = [{"src": "bluesky", "seconds": 120, "counts": {"anthropic": 4}} for _ in range(12)]
        r = so.bluesky_spikes(smp, hist)
        self.assertTrue(r["baseline_ready"])
        self.assertIn("anthropic+outage", r["spikes"])
        self.assertEqual(r["spikes"]["anthropic+outage"]["now"], 360)   # 12 in 2 minutes = 360 an hour


class Combine(unittest.TestCase):
    def test_urgent_rules_and_dedupe(self):
        hn = {"spikes": {"openai+outage": {"lift": 3.5}, "openai": {"lift": 2.6}, "deepseek+launch": {"lift": 6}}}
        bs = {"spikes": {"openai+outage": {"lift": 4}}}
        r = {i["key"]: i for i in so.combine({"hacker_news": hn, "bluesky": bs})}
        self.assertTrue(r["openai+outage"]["urgent"])          # serious, two platforms
        self.assertFalse(r["deepseek+launch"]["urgent"])       # not a serious word, one platform
        self.assertNotIn("openai", r)                          # explained by its own outage pair
        self.assertEqual(r["openai+outage"]["status"], "Rising chatter, not confirmed")
        self.assertEqual(so.combine({"hacker_news": hn, "bluesky": bs})[0]["key"], "openai+outage")


class Arxiv(unittest.TestCase):
    def test_rising_terms(self):
        old = [(f"A study of graph methods {i}", "u", NOW - dt.timedelta(days=4)) for i in range(80)]
        new = [(f"Diffusion policies for robots {i}", f"https://arxiv.org/abs/{i}", NOW - dt.timedelta(hours=5)) for i in range(60)]
        r = so.arxiv_rising(old + new, NOW)
        self.assertTrue(r)
        self.assertTrue(any("diffusion" in x["term"] for x in r))
        self.assertFalse(any("graph" in x["term"] for x in r))


class Main(unittest.TestCase):
    def test_failed_sources_keep_previous_and_never_crash(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d)
            (data / "social.json").write_text(json.dumps({"generated_at": "2026-12-04T06:00:00+00:00",
                "sources": {"bluesky": {"ok": True, "most_mentioned": [["Nvidia", 30]], "spikes": {"nvidia": {"lift": 9}}}},
                "arxiv": {"ok": True, "fetched_at": "2026-12-04T01:00:00+00:00", "rising": [{"term": "x"}]}}))
            boom = mock.Mock(side_effect=OSError("offline"))
            with mock.patch.object(so, "DATA", data), mock.patch.object(so, "hacker_news", boom), \
                 mock.patch.object(so, "bluesky_sample", boom), mock.patch.object(so, "github_new", boom), mock.patch.object(so, "arxiv", boom):
                out = so.main(NOW)
            self.assertFalse(out["sources"]["bluesky"]["ok"])
            self.assertEqual(out["sources"]["bluesky"]["spikes"], {})       # no alerts from old data
            self.assertEqual(out["arxiv"]["rising"], [{"term": "x"}])        # fetched 6 hours ago: kept, not refetched
            self.assertEqual(out["rising"], [])
            self.assertIn("bluesky", out["errors"])
            json.loads((data / "social.json").read_text())


if __name__ == "__main__":
    unittest.main()


class XCounts(unittest.TestCase):
    def test_off_without_token(self):
        with mock.patch.dict(so.os.environ, {}, clear=True):
            self.assertEqual(so.x_run(NOW, {}, None), (None, None))

    def test_spike_uses_last_full_hour(self):
        week = [10] * 160
        self.assertIsNone(so.x_spike(week + [12, 5], 50))
        sp = so.x_spike(week + [90, 7], 50)                 # 90 in the last full hour vs usual 10
        self.assertEqual((sp["now"], sp["usual"]), (90, 10))

    def test_cap_and_spacing_and_failure_accounting(self):
        calls = []
        def fake(q, token, now):
            calls.append(q); return [10] * 160 + [100, 3] if "outage" in q else [10] * 162
        hist = {}
        with mock.patch.dict(so.os.environ, {"X_BEARER_TOKEN": "t", "X_MAX_REQUESTS_PER_DAY": "11"}), mock.patch.object(so, "x_counts", fake):
            b, _ = so.x_run(NOW, hist, None)
            self.assertEqual(len(calls), 11)                   # cap respected: 1 "AI is down" query + 5 companies x 2
            self.assertEqual(len(b["down_chatter"]["hourly"]), 162)
            self.assertIn("openai+trouble", b["spikes"])
            self.assertEqual(hist["x_requests"][NOW.date().isoformat()], 11)
            again, _ = so.x_run(NOW + dt.timedelta(minutes=30), hist, b)
            self.assertIs(again, b)                            # not due yet: no new requests
            self.assertEqual(len(calls), 11)
            later, _ = so.x_run(NOW + dt.timedelta(hours=5), hist, b)
            self.assertFalse(later["ok"])                      # today's cap used up
        boom = mock.Mock(side_effect=[[10] * 162, OSError("x down")])
        hist2 = {}
        with mock.patch.dict(so.os.environ, {"X_BEARER_TOKEN": "t"}), mock.patch.object(so, "x_counts", boom):
            with self.assertRaises(OSError): so.x_run(NOW, hist2, None)
        self.assertEqual(hist2["x_requests"][NOW.date().isoformat()], 2)   # both requests counted


class XDayAndBuzz(unittest.TestCase):
    def test_x_day_and_buzz_part(self):
        self.assertIsNone(so.x_day([5] * 50))                          # under 3 days of history
        h = [10] * 144 + [20] * 24 + [3]                               # 6 usual days, a loud last day, partial hour
        now_n, usual = so.x_day(h)
        self.assertEqual((now_n, round(usual)), (480, 240))
        import buzz
        p = buzz.x_part({"x": {"ok": True, "mentions_24h": 480, "mentions_usual_day": 240}})
        self.assertEqual((p["ready"], p["ratio"]), (True, 2.0))
        self.assertFalse(buzz.x_part({})["ready"])

    def test_talked_about_list(self):
        from unittest import mock
        loud, quiet = [10] * 144 + [20] * 24 + [3], [1] * 169
        def fake(q, token, now): return loud if "Nvidia" in q and "outage" not in q else quiet
        with mock.patch.object(so, "x_counts", side_effect=fake):
            out = so.x_signals("t", None, 150, {"used": 0})
        ta = out["talked_about"]
        self.assertEqual(ta[0], {"name": so.label("nvidia"), "h24": 480, "usual": 240})
        self.assertLessEqual(len(ta), 8)
        self.assertTrue(all(a["h24"] >= b["h24"] for a, b in zip(ta, ta[1:])))
