import datetime as dt, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import feed, digest

class Feed(unittest.TestCase):
    def test_first_seen_kept_and_old_dropped(self):
        now = dt.datetime(2026, 12, 5, tzinfo=dt.timezone.utc)
        feed.items_now = lambda: [{"kind": "harm", "text": "A", "link": "https://x", "red": True},
                                  {"kind": "harm", "text": "A", "link": "https://x", "red": True},
                                  {"kind": "topic", "text": "B", "link": None, "red": False}]
        g = feed.guid("harm", "A")
        items, seen = feed.build(now, {g: "2026-12-01T00:00:00+00:00", "old": "2026-10-01T00:00:00+00:00"})
        self.assertEqual([i["text"] for i in items], ["B", "A"])
        self.assertEqual(items[1]["first"], "2026-12-01T00:00:00+00:00"); self.assertNotIn("old", seen)
        x = feed.rss(items, now)
        self.assertIn("⚠ Harm reported: A", x); self.assertIn("<link>https://radar.technihub.net/</link>", x)

class Digest(unittest.TestCase):
    def test_week_bounds(self):
        k, s, e = digest.week_of(dt.date(2026, 12, 5))
        self.assertEqual((k, s.isoformat(), e.isoformat()), ("2026-W49", "2026-11-30", "2026-12-06"))
        self.assertTrue(digest.in_week("2026-12-06T23:00:00+00:00", s, e)); self.assertFalse(digest.in_week("2026-12-07", s, e))

if __name__ == "__main__": unittest.main()
