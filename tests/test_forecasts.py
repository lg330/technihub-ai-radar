import datetime as dt, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import pages

SAMPLE = {"status": "draft", "title": "T", "intro": "I", "method": "M", "edition": 1, "checked": "2026-12-06",
          "team": [{"name": "Metaculus", "what": "w", "method": "m", "src": "https://www.metaculus.com/"}],
          "milestones": [["2029", "Human-level AI", "Ray Kurzweil", "https://example.org/k"]],
          "fields": [{"id": "control", "group": "risk", "top": True, "title": "Losing control <x>", "question": "Q",
                      "likelihood": {"2027": "1–3%", "2030": "4–10%", "2035": "8–18%"}, "lk_kind": "rAIdar", "working": "W",
                      "published": [["c", "5%", "AI Impacts", "https://arxiv.org/abs/2401.02843"]],
                      "scen": {y: {"exp": ["e", 60], "opt": ["o", 30], "pes": ["p", 10]} for y in ("2027", "2030", "2035")}}],
          "ledger": [{"by": "rAIdar", "claim": "c", "due": "2027", "made": "2026-12-06", "status": "open", "src": ""}]}

class Forecasts(unittest.TestCase):
    def run_with(self, data, preview=False):
        with tempfile.TemporaryDirectory() as t:
            site = Path(t); (site / "data").mkdir()
            (site / "data" / "forecasts.json").write_text(json.dumps(data))
            old = pages.SITE, pages.DATA
            pages.SITE, pages.DATA = site, site / "data"
            try:
                urls = pages.forecasts_page(dt.datetime(2026, 12, 6, tzinfo=dt.timezone.utc), preview=preview)
                html = (site / "ai-forecasts" / "index.html").read_text() if urls else ""
            finally: pages.SITE, pages.DATA = old
            return urls, html

    def test_draft_not_published(self):
        self.assertEqual(self.run_with(SAMPLE)[0], [])

    def test_preview_and_published(self):
        urls, html = self.run_with(SAMPLE, preview=True)
        self.assertTrue(urls and "DRAFT" in html and "&lt;x&gt;" in html and "1–3%" in html and "rAIdar forecast (superforecasting method)" in html)
        urls, html = self.run_with(dict(SAMPLE, status="published"))
        self.assertTrue(urls and "DRAFT" not in html and "Timeline" in html and "about 60% chance" in html)

    def test_real_draft_chances_add_up(self):
        p = Path(__file__).resolve().parent.parent / "site" / "data" / "forecasts.json"
        if not p.exists(): self.skipTest("no forecasts yet")
        for f in json.loads(p.read_text())["fields"]:
            for y, sc in f["scen"].items(): self.assertEqual(sum(v[1] for v in sc.values()), 100, (f["id"], y))

if __name__ == "__main__": unittest.main()
