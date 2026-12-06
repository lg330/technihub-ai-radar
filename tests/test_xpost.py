import base64, datetime as dt, hashlib, os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import xpost

NOW = dt.datetime(2026, 12, 6, 12, 30, tzinfo=dt.timezone.utc)


def item(g, title, hours_ago):
    return {"guid": g, "title": title, "when": NOW - dt.timedelta(hours=hours_ago)}


class XPost(unittest.TestCase):
    def test_labels_move_to_front_and_text_is_clipped(self):
        self.assertEqual(xpost.post_text("Trending: Big claim - UNCONFIRMED, single source so far"), "🗞️ Unconfirmed: Big claim")
        self.assertEqual(xpost.post_text("Trending: X - DISPUTED, sources disagree"), "🗞️ Disputed: X")
        self.assertLessEqual(xpost.wlen(xpost.post_text("New model: " + "word " * 100)), 280)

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
        self.assertIn("👇", t)                                  # the link goes in the first reply (6 Dec 20:07)
        self.assertLessEqual(xpost.wlen(t), 280)
        self.assertIsNone(xpost.digest_text([], NOW))

    def test_feed_parsing(self):
        xml = ('<rss><channel><item><title>AI services: OpenAI &amp; co</title><guid isPermaLink="false">radar-1</guid>'
               '<pubDate>Sat, 05 Dec 2026 20:45:55 +0000</pubDate></item></channel></rss>')
        it = xpost.feed_items(xml)
        self.assertEqual(it[0]["title"], "AI services: OpenAI & co"); self.assertEqual(it[0]["guid"], "radar-1")


class XAuth(unittest.TestCase):
    def test_pkce_and_link(self):
        import xauth
        v = xauth.verifier("st", "secret")
        self.assertEqual(v, xauth.verifier("st", "secret")); self.assertNotEqual(v, xauth.verifier("st2", "secret"))
        self.assertTrue(43 <= len(v) <= 128)
        link = xauth.auth_link("st", "cid", "secret")
        self.assertIn("code_challenge=" + xauth.challenge(v), link); self.assertIn("offline.access", link.replace("%20", " "))

    def test_token_encryption_round_trip(self):
        import xauth
        with tempfile.TemporaryDirectory() as d:
            old = xauth.TOKEN_FILE; xauth.TOKEN_FILE = Path(d) / "t.enc"
            try:
                xauth.save({"refresh_token": "r1"}, "secret")
                self.assertNotIn(b"r1", xauth.TOKEN_FILE.read_bytes())
                self.assertEqual(xauth._crypt(xauth.TOKEN_FILE.read_bytes(), "secret", decrypt=True), b'{"refresh_token": "r1"}')
            finally:
                xauth.TOKEN_FILE = old


if __name__ == "__main__":
    unittest.main()
