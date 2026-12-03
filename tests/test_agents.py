"""Offline tests for the MCP-registry agent-tools counter (no network)."""
import datetime as dt, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import agents  # noqa: E402

NOW = dt.datetime(2026, 12, 3, 9, 0, tzinfo=dt.timezone.utc)
def item(name, remote=True, status="active", updated="2026-12-01T00:00:00Z"):
    return {"server": {"name": name, "remotes": [{"type": "streamable-http", "url": "https://x"}] if remote else []},
            "_meta": {agents.OFFICIAL: {"status": status, "publishedAt": "2026-01-01T00:00:00Z", "updatedAt": updated, "isLatest": True}}}
PAGES = {None: {"servers": [item("a"), item("b", remote=False), item("c", status="deprecated", updated="2026-01-01T00:00:00Z")],
                "metadata": {"nextCursor": "c:1", "count": 3}},
         "c:1": {"servers": [item("c"), item("d")], "metadata": {"count": 2}}}  # "c" repeated: counted once

class Count(unittest.TestCase):
    def test_pages_dedup_and_breakdown(self):
        t, pages, partial = agents.count(lambda c: PAGES[c], NOW, pause=0)
        self.assertEqual((t["servers"], t["remote"], t["local_only"], pages, partial), (4, 3, 1, 2, False))
        self.assertEqual(t["by_status"], {"active": 3, "deprecated": 1})
        self.assertEqual(t["updated_7d"], 3)
    def test_safety_stop_marks_partial(self):
        loop = lambda c: {"servers": [item(f"s{c}")], "metadata": {"nextCursor": f"{(c or 0) + 1}"}}
        old = agents.MAX_PAGES; agents.MAX_PAGES = 5
        try: t, pages, partial = agents.count(lambda c: loop(int(c) if c else None), NOW, pause=0)
        finally: agents.MAX_PAGES = old
        self.assertTrue(partial); self.assertEqual(pages, 5)

class History(unittest.TestCase):
    T = {"servers": 100, "remote": 60, "by_status": {"active": 99}}
    def test_one_point_per_day_and_changes(self):
        h = agents.add_history([{"d": "2026-11-03", "servers": 70}, {"d": "2026-11-26", "servers": 90}, {"d": "2026-12-03", "servers": 1}], "2026-12-03", self.T)
        self.assertEqual([p["d"] for p in h], ["2026-11-03", "2026-11-26", "2026-12-03"])
        self.assertEqual(h[-1]["servers"], 100)
        self.assertEqual((agents.change_vs(h, 7), agents.change_vs(h, 30)), (10, 30))
        self.assertIsNone(agents.change_vs(h[-1:], 7))
    def test_partial_run_not_added_to_history(self):
        with tempfile.TemporaryDirectory() as d:
            agents.DATA = Path(d)
            old = agents.MAX_PAGES; agents.MAX_PAGES = 1
            try: agents.main(fetch=lambda c: PAGES[c])
            finally: agents.MAX_PAGES = old
            out = json.loads((Path(d) / "agents.json").read_text())
            self.assertTrue(out["partial"]); self.assertEqual(out["history"], [])
            self.assertIn("not a count of running agents", out["caveat"])

if __name__ == "__main__":
    unittest.main()
