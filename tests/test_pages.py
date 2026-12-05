import datetime as dt, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import pages

NOW = dt.datetime(2026, 12, 5, 8, 0, tzinfo=dt.timezone.utc)

class Pages(unittest.TestCase):
    def test_down_pages_answers_and_sitemap(self):
        with tempfile.TemporaryDirectory() as t:
            site = Path(t); data = site / "data"; data.mkdir()
            pages.SITE, pages.DATA = site, data
            (data / "latest.json").write_text(json.dumps({"generated_at": "2026-12-05T07:58:00+00:00", "vantage": "US cloud probe", "providers": [
                {"id": "openai", "status": "up", "basis": "our measurement", "api": {"state": "ok", "latency_ms": 100}},
                {"id": "anthropic", "status": "down", "basis": "our measurement", "api": {"state": "fail"}},
                {"id": "google", "status": "degraded", "basis": "provider statement", "api": {"state": "ok", "latency_ms": 50},
                 "status_page": {"incidents": [{"name": "Slow answers", "impact": "minor", "status": "investigating", "updated": "2026-12-05"}]}}]}))
            (data / "trends.json").write_text(json.dumps({"availability_30d": {"openai": {"checks": 10, "responded_pct": 100.0}}}))
            pages.main(NOW)
            self.assertIn("No: ChatGPT is working.", (site / "is-chatgpt-down" / "index.html").read_text())
            self.assertIn("Yes: Claude looks down", (site / "is-claude-down" / "index.html").read_text())
            g = (site / "is-gemini-down" / "index.html").read_text()
            self.assertIn("Partly: Gemini is working, but Google reports a problem.", g); self.assertIn("Slow answers", g)
            self.assertIn("<!-- ANALYTICS -->", g); self.assertIn('rel="canonical" href="https://radar.technihub.net/is-gemini-down/"', g)
            sm = (site / "sitemap.xml").read_text()
            self.assertIn("https://radar.technihub.net/is-ai-down/", sm)
            self.assertIn("Sitemap: https://radar.technihub.net/sitemap.xml", (site / "robots.txt").read_text())

    def test_no_script_injection_from_data(self):
        with tempfile.TemporaryDirectory() as t:
            site = Path(t); data = site / "data"; data.mkdir()
            pages.SITE, pages.DATA = site, data
            (data / "editorial.json").write_text(json.dumps({"cases": [{"name": "<script>x</script>", "status": "active", "about": "a", "latest": "b",
                                                                       "src": "javascript:alert(1)"}]}))
            pages.main(NOW)
            h = (site / "ai-court-cases" / "index.html").read_text()
            self.assertNotIn("<script>x", h); self.assertNotIn("javascript:", h)

if __name__ == "__main__": unittest.main()
