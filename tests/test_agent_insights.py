import datetime as dt, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import agent_insights as ai


class AgentInsights(unittest.TestCase):
    def test_parse_summary_sorts_and_keeps_other_last(self):
        rows = ai.parse_summary({"summary_0": {"Other": "3.1", "OpenAI": "40.5", "Meta": "22", "bad": "x"}})
        self.assertEqual(rows, [["OpenAI", 40.5], ["Meta", 22.0], ["Other", 3.1]])

    def test_infinite_ratio_becomes_none_and_sorts_first(self):
        rows = ai.parse_summary({"summary_0": {"OpenAI": "1374.2", "Mistral": "Infinity", "Odd": "NaN"}})
        self.assertEqual(rows, [["Mistral", None], ["OpenAI", 1374.2]])

    def test_compare_and_flags(self):
        rows = ai.compare([["Meta", 30.0], ["OpenAI", 25.0], ["NewCo", 6.0], ["Tiny", 1.0]], [["Meta", 12.0], ["OpenAI", 24.0], ["Tiny", 0.2]])
        self.assertEqual(rows[0], ["Meta", 30.0, 12.0, 18.0])
        f = ai.flags("operators", rows, "AI bot traffic by company")
        names = [x["name"] for x in f]
        self.assertIn("Meta", names)          # +18 points and 2.5x
        self.assertIn("NewCo", names)         # new, 6%
        self.assertNotIn("OpenAI", names)     # +1 point only
        self.assertNotIn("Tiny", names)       # below 2% both weeks
        self.assertIn("rose from 12% to 30%", f[0]["text"])

    def test_windows_are_full_days(self):
        w = ai.windows(dt.datetime(2026, 12, 4, 6, 30, tzinfo=dt.timezone.utc))
        self.assertEqual(w["cur"], {"dateStart": "2026-11-27T00:00:00Z", "dateEnd": "2026-12-04T00:00:00Z"})
        self.assertEqual(w["prev"]["dateStart"], "2026-11-20T00:00:00Z")

    def test_build_skips_missing_blocks(self):
        now = dt.datetime(2026, 12, 4, tzinfo=dt.timezone.utc)
        out = ai.build({"operators_cur": [["Meta", 30.0]], "industry": [["Retail", 20.0]]}, ["agents_cur: HTTPError"], ai.windows(now), now)
        self.assertEqual(set(out["blocks"]), {"operators", "industry"})
        self.assertEqual(out["missing"], ["agents_cur: HTTPError"])


if __name__ == "__main__":
    unittest.main()
