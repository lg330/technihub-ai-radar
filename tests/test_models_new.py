import datetime as dt, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import models_new as mn

def M(i, name, day, pin, pout, ctx=128000, open_=False):
    return {"id": i, "name": name, "created": int(dt.datetime(2026, 12, day, tzinfo=dt.timezone.utc).timestamp()),
            "pricing": {"prompt": pin, "completion": pout}, "context_length": ctx, "is_open_weight": open_,
            "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}}

RAW = [M("qwen/qwen4-35b-a3b", "Qwen: Qwen4 35B A3B", 3, "0.00000006", "0.00000036", 1048576, True),
       M("qwen/qwen4-35b-a3b:free", "Qwen: Qwen4 35B A3B (free)", 3, "0", "0"),
       M("~google/gemini-neon-latest", "Google: Gemini Neon Latest", 2, "0.000003", "0.000015"),
       M("recursive/flint-v1.1:free", "Recursive: Flint 1.1 (free)", 4, "0", "0"),
       M("openrouter/auto", "Auto Router", 1, "-1", "-1"),
       M("openai/gpt-old", "OpenAI: GPT Old", 1, "0.000002", "0.000008")]

class Models(unittest.TestCase):
    def test_clean_drops_aliases_twins_and_routers(self):
        ids = [m["id"] for m in mn.clean(RAW)]
        self.assertEqual(sorted(ids), ["openai/gpt-old", "qwen/qwen4-35b-a3b", "recursive/flint-v1.1:free"])
    def test_prices_per_million_and_names(self):
        q = next(m for m in mn.clean(RAW) if m["id"].startswith("qwen"))
        self.assertEqual((q["in"], q["out"], q["name"], q["maker"], q["open"]), (0.06, 0.36, "Qwen4 35B A3B", "Qwen", True))
    def test_build(self):
        b = mn.build(RAW, dt.date(2026, 12, 5))
        self.assertEqual(b["new"][0]["id"], "recursive/flint-v1.1:free")
        self.assertEqual(b["free_models"], 1)
        self.assertEqual([m["company"] for m in b["newest_by_company"]], ["OpenAI", "Alibaba (Qwen)"])
        self.assertEqual(b["cheapest_1m_context"][0]["id"], "qwen/qwen4-35b-a3b")

if __name__ == "__main__": unittest.main()

import arena, tempfile
from pathlib import Path as _P
class Snapshot(unittest.TestCase):
    def test_once_per_day_monthly_file(self):
        with tempfile.TemporaryDirectory() as d:
            now = dt.datetime(2026, 12, 5, 8, tzinfo=dt.timezone.utc)
            m = mn.clean(RAW)
            self.assertTrue(mn.snapshot(m, now, _P(d))); self.assertFalse(mn.snapshot(m, now, _P(d)))
            j = __import__("json").loads((_P(d) / "2026-12.json").read_text())
            self.assertEqual(j["2026-12-05"]["qwen/qwen4-35b-a3b"], [0.06, 0.36])

class Arena(unittest.TestCase):
    def test_top_overall_only_and_sorted(self):
        rows = [{"model_name": "B", "organization": "openai", "license": "Proprietary", "rating": 1500.4, "rating_lower": 1490, "rating_upper": 1510, "vote_count": 900.0, "rank": 2, "category": "overall", "leaderboard_publish_date": "2026-11-09"},
                {"model_name": "A", "organization": "google", "license": "Apache 2.0", "rating": 1520, "rank": 1, "category": "overall", "leaderboard_publish_date": "2026-11-09"},
                {"model_name": "C", "organization": "x", "rating": 1600, "rank": 1, "category": "coding"}]
        t, pub = arena.top(rows)
        self.assertEqual([r["model"] for r in t], ["A", "B"]); self.assertEqual(pub, "2026-11-09")
        self.assertEqual((t[0]["org"], t[0]["open"], t[1]["votes"], t[1]["low"]), ("Google", True, 900, 1490))
    def test_score_boards(self):
        rows = [{"model_name": "X", "organization": "anthropic", "license": "Proprietary", "score": 0.2094, "score_ci_lower": 0.1879, "score_ci_upper": 0.2309,
                 "session_count": 13584.0, "rank": 1, "category": "overall", "leaderboard_publish_date": "2026-10-28"}] * 3
        t, _ = arena.top(rows)
        self.assertEqual((t[0]["rating"], t[0]["low"], t[0]["votes"]), (0.209, 0.188, 13584))
