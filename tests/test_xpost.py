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
        imp, rest, digest = xpost.plan(items, {"posted": {}, "days": {}}, NOW)
        self.assertEqual(imp, []); self.assertEqual([i["guid"] for i in rest], ["a", "b", "c"])   # newest first, old dropped
        self.assertTrue(digest)
        _, _, digest = xpost.plan(items, {"posted": {}, "days": {"2026-12-06": 9}}, NOW)
        self.assertFalse(digest)                                   # the last 3 places are kept for breaking news
        _, rest, _ = xpost.plan(items, {"posted": {"a": "t", "b": "t"}, "days": {}, "digest_day": "2026-12-06"}, NOW)
        self.assertEqual([i["guid"] for i in rest], ["c"])

    def test_breaking_news_goes_first(self):
        items = [item("r", "Countdown: 38 days", 1), item("t", "Trending: hackers hit an AI cloud", 2),
                 item("g", "⚠ Cloud: GitHub: major incident", 1), item("s", "Cloud: GitHub cloud status: none → major", 1)]
        imp, rest, _ = xpost.plan(items, {"posted": {}, "days": {}}, NOW)
        self.assertEqual([i["guid"] for i in imp], ["t"])          # big cloud outages go out as alerts instead
        self.assertEqual([i["guid"] for i in rest], ["r"])

    def test_big_outages_elsewhere_get_alerts(self):
        import json, xextra
        with tempfile.TemporaryDirectory() as d:
            old = xextra.DATA; xextra.DATA = Path(d)
            try:
                (Path(d) / "infra.json").write_text(json.dumps({"cloud": [{"id": "github", "name": "GitHub", "incidents": [
                    {"name": "Disruption with GitHub Actions", "impact": "critical", "status": "investigating"},
                    {"name": "Small thing", "impact": "minor", "status": "investigating"}]}]}))
                (Path(d) / "watch_latest.json").write_text(json.dumps({"services": [{"id": "cursor", "name": "Cursor (AI code editor)",
                    "incidents": [{"name": "Cursor is down", "impact": "major", "status": "investigating"}]}]}))
                cur = xextra.open_problems()
            finally:
                xextra.DATA = old
        self.assertEqual(sorted(cur), ["cloud:github|Disruption with GitHub Actions", "watch:cursor|Cursor is down"])
        t = xextra.outage_text(cur["cloud:github|Disruption with GitHub Actions"], NOW)
        self.assertTrue(t.startswith("🚨 GitHub outage: “Disruption with GitHub Actions”. GitHub rates it critical"))
        self.assertIsNone(xextra.outage_link(cur["watch:cursor|Cursor is down"]))
        self.assertIn("Cursor marks", xextra.fixed_text(cur["watch:cursor|Cursor is down"], NOW.isoformat(), NOW + dt.timedelta(minutes=40)))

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
