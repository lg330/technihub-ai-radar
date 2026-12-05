import datetime as dt, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import buzz

NOW = dt.datetime(2026, 12, 12, 12, 0, tzinfo=dt.timezone.utc)

class Buzz(unittest.TestCase):
    def test_news_needs_full_days(self):
        h = {f"u{i}": ["AI x", f"2026-12-{4 + i // 10:02d}T10:00:00+00:00", "BBC"] for i in range(80)}   # 10 a day, 4-11 Dec
        h.update({f"n{i}": ["AI y", "2026-12-12T09:00:00+00:00", "BBC"] for i in range(15)})
        p = buzz.news_part(h, NOW)
        self.assertTrue(p["ready"]); self.assertEqual((p["now"], p["usual"], p["ratio"]), (15, 10, 1.5))
        self.assertFalse(buzz.news_part({"a": ["AI", "2026-12-12T09:00:00+00:00", "x"]}, NOW)["ready"])
    def test_hn_and_score(self):
        p = buzz.hn_part({"hacker_news": {"ok": True, "stories_24h": 140, "stories_7d": 700}})
        self.assertEqual(p["ratio"], 1.4)
        self.assertEqual(buzz.score({"hn": p, "news": {"ready": False}}), 140)
        self.assertIsNone(buzz.score({"news": {"ready": False}}))
    def test_bluesky_rate_ignores_pair_keys(self):
        s = [{"src": "bluesky", "t": (NOW - dt.timedelta(hours=h)).isoformat(), "posts": 1000, "counts": {"openai": 5 if h < 24 else 2, "openai+legal": 9}}
             for h in range(1, 120, 3)]
        p = buzz.bsky_part(s, NOW)
        self.assertTrue(p["ready"]); self.assertEqual((p["now"], p["usual"], p["ratio"]), (5.0, 2.0, 2.5))

if __name__ == "__main__": unittest.main()
