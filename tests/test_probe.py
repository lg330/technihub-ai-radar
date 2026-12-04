import unittest
"""Offline self-tests for the AI Radar probe (stdlib unittest; no network, no keys).
Run: python3 -m unittest discover -s tests -v   (from products/ai_radar)"""
import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import probe  # noqa: E402

OK = {"state": "ok", "http": 200, "latency_ms": 300, "error": None}
SLOW = {"state": "ok", "http": 200, "latency_ms": 4200, "error": None}
FAIL = probe.classify_api(503, 900, b"")
SP = lambda ind: {"indicator": ind, "description": "", "incidents": []}

class Classify(unittest.TestCase):
    def test_own_key_or_quota_errors_are_probe_issues(self):
        for code in (400, 401, 403, 404, 429):
            self.assertEqual(probe.classify_api(code, 100, b"")["state"], "probe_issue")
    def test_server_errors_and_timeouts_are_failures(self):
        self.assertEqual(FAIL["state"], "fail")
        t = probe.classify_api(None, None, "TimeoutError")
        self.assertEqual((t["state"], t["error"]), ("fail", "TimeoutError"))

class Overall(unittest.TestCase):
    def test_provider_major_is_red(self):
        self.assertEqual(probe.overall(SP("major"), OK)[0], "down")
    def test_single_failed_check_is_only_amber(self):
        self.assertEqual(probe.overall(SP("none"), FAIL, prev_api_state="ok"), ("degraded", "our measurement, unconfirmed (one failed check)"))
    def test_two_failed_checks_in_a_row_are_red(self):
        self.assertEqual(probe.overall(None, FAIL, prev_api_state="fail")[0], "down")
    def test_probe_issue_never_turns_red(self):
        self.assertEqual(probe.overall(SP("none"), probe.classify_api(401, 1, b""), "fail")[0], "up")
        self.assertEqual(probe.overall(None, probe.classify_api(429, 1, b""), "fail")[0], "unknown")
    def test_slow_and_minor_are_amber(self):
        self.assertEqual(probe.overall(None, SLOW)[0], "degraded")
        self.assertEqual(probe.overall(SP("minor"), OK)[0], "degraded")
    def test_up_and_unknown(self):
        self.assertEqual(probe.overall(SP("none"), None), ("up", "provider statement"))
        self.assertEqual(probe.overall(None, OK), ("up", "our measurement"))
        self.assertEqual(probe.overall(None, None), ("unknown", "no data"))

class Parsers(unittest.TestCase):
    def test_statuspage_without_incidents_key(self):  # OpenAI's feed has no "incidents" key (checked 3 Dec 2026)
        r = probe.parse_statuspage(json.dumps({"status": {"indicator": "none", "description": "All Systems Operational"}}))
        self.assertEqual((r["indicator"], r["incidents"]), ("none", []))
    def test_gcp_filter_and_amber_cap(self):
        body = json.dumps([
            {"external_desc": "Vertex AI Gemini API errors", "severity": "high", "end": None, "affected_products": [{"title": "Vertex Gemini API"}]},
            {"external_desc": "Cloud SQL latency", "severity": "high", "end": None, "affected_products": []},
            {"external_desc": "Gemini resolved", "severity": "high", "end": "2026-12-01T00:00:00Z"}])
        r = probe.parse_gcp(body, ["Gemini", "Vertex AI"])
        self.assertEqual((r["indicator"], len(r["incidents"])), ("minor", 1))
        self.assertEqual(probe.parse_gcp("[]", ["Gemini"])["indicator"], "none")

class History(unittest.TestCase):
    def test_reads_old_and_new_rows(self):
        old = json.dumps({"t": "x", "s": {"openai": ["unknown", None]}})
        new = json.dumps({"t": "x", "s": {"openai": ["degraded", None, "fail"]}})
        self.assertEqual(probe.last_api_states([old]), {"openai": None})
        self.assertEqual(probe.last_api_states([old, new]), {"openai": "fail"})
        self.assertEqual(probe.last_api_states([]), {})
    def test_offline_run_writes_files_and_trims(self):
        with tempfile.TemporaryDirectory() as d:
            probe.DATA = Path(d)
            (Path(d) / "history.jsonl").write_text(json.dumps({"t": "2020-01-01T00:00:00+00:00", "s": {}}) + "\n")
            probe.main(offline=True)
            latest = json.loads((Path(d) / "latest.json").read_text())
            self.assertEqual(len(latest["providers"]), len(probe.CFG["providers"]))
            self.assertTrue(all(p["status"] == "unknown" and p["basis"] == "no data" for p in latest["providers"]))
            rows = (Path(d) / "history.jsonl").read_text().splitlines()
            self.assertEqual(len(rows), 1)  # 2020 row trimmed, new row kept


class Keyless(unittest.TestCase):
    def test_refusal_means_up(self):
        a = probe.classify_keyless(401, 120, b"")
        self.assertEqual(a["state"], "ok")
        self.assertEqual(probe.overall(None, a), ("up", "our measurement (API answered; no key used)"))
    def test_server_error_is_failure(self):
        self.assertEqual(probe.classify_keyless(503, 1, b"")["state"], "fail")
        self.assertEqual(probe.classify_keyless(None, None, "TimeoutError")["state"], "fail")
    def test_rate_limit_is_ours(self):
        self.assertEqual(probe.classify_keyless(429, 1, b"")["state"], "probe_issue")

