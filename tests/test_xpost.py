import base64, datetime as dt, hashlib, hmac, sys, unittest, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import xpost

NOW = dt.datetime(2026, 12, 6, 9, 0, tzinfo=dt.timezone.utc)


def item(g, title, hours_ago):
    return {"guid": g, "title": title, "when": NOW - dt.timedelta(hours=hours_ago)}


class XPost(unittest.TestCase):
    def test_oauth_signature_matches_manual(self):
        keys = {"api_key": "ck", "api_secret": "cs&x", "access_token": "at", "access_secret": "as"}
        h = xpost.oauth_header("POST", xpost.API, keys, nonce="n1", ts=1700000000)
        params = "oauth_consumer_key=ck&oauth_nonce=n1&oauth_signature_method=HMAC-SHA1&oauth_timestamp=1700000000&oauth_token=at&oauth_version=1.0"
        q = lambda s: urllib.parse.quote(s, safe="~-._")
        base = "POST&" + q(xpost.API) + "&" + q(params)
        sig = base64.b64encode(hmac.new(b"cs%26x&as", base.encode(), hashlib.sha1).digest()).decode()
        self.assertIn(f'oauth_signature="{q(sig)}"', h)
        self.assertTrue(h.startswith("OAuth "))

    def test_labels_move_to_front_and_text_is_clipped(self):
        self.assertEqual(xpost.post_text("Trending: Big claim - UNCONFIRMED, single source so far"), "Unconfirmed: Trending: Big claim")
        self.assertEqual(xpost.post_text("Trending: X - DISPUTED, sources disagree"), "Disputed: Trending: X")
        self.assertLessEqual(len(xpost.post_text("New model: " + "word " * 100)), xpost.MAX_CHARS)

    def test_plan_limits_and_freshness(self):
        items = [item("a", "A", 1), item("b", "B", 2), item("c", "C", 3), item("old", "Old", 30)]
        todo, digest = xpost.plan(items, {"posted": {}, "days": {}}, NOW)
        self.assertEqual([i["guid"] for i in todo], ["b", "a"])   # 2 per run, newest two, posted oldest first
        self.assertTrue(digest)
        todo, digest = xpost.plan(items, {"posted": {}, "days": {"2026-12-06": 12}}, NOW)
        self.assertEqual(todo, []); self.assertFalse(digest)       # daily cap reached
        todo, _ = xpost.plan(items, {"posted": {"a": "t", "b": "t"}, "days": {}, "digest_day": "2026-12-06"}, NOW)
        self.assertEqual([i["guid"] for i in todo], ["c"])

    def test_digest_has_link_and_fits(self):
        items = [item(str(n), "Kind: " + "long text " * 20, n) for n in range(5)]
        t = xpost.digest_text(items, NOW)
        self.assertIn("https://radar.technihub.net", t)
        self.assertLessEqual(len(t), xpost.MAX_CHARS)

    def test_feed_parsing(self):
        xml = ('<rss><channel><item><title>AI services: OpenAI &amp; co</title><guid isPermaLink="false">radar-1</guid>'
               '<pubDate>Sat, 05 Dec 2026 20:45:55 +0000</pubDate></item></channel></rss>')
        it = xpost.feed_items(xml)
        self.assertEqual(it[0]["title"], "AI services: OpenAI & co"); self.assertEqual(it[0]["guid"], "radar-1")


if __name__ == "__main__":
    unittest.main()
