"""Offline tests for agent tool hosting and agent traffic parsing."""
import datetime as dt, ipaddress, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import agent_hosting as ah, agent_traffic as at  # noqa: E402

NOW = dt.datetime(2026, 12, 3, tzinfo=dt.timezone.utc)
ip = lambda s: int(ipaddress.ip_address(s))
COUNTRY = "16777216,16777471,AU\n134744064,134744319,US\n3254779904,3254780159,DE\n"
ASN = "16777216,16777471,13335,Cloudflare Inc.\n134744064,134744319,15169,Google LLC\n3254779904,3254780159,24940,Hetzner Online GmbH\n"

class Hosting(unittest.TestCase):
    def test_lookup_and_edge_split(self):
        c, a = ah.load_table(COUNTRY, [2]), ah.load_table(ASN, [2, 3])
        self.assertEqual(c.get(ip("8.8.8.8")), "US"); self.assertIsNone(c.get(ip("9.9.9.9")))
        out = ah.summarise([ip("1.0.0.1"), ip("8.8.8.8"), ip("8.8.8.9"), ip("194.0.0.1"), ip("9.9.9.9")], c, a, {"US": [1, 2], "DE": [3, 4]}, NOW)
        self.assertEqual(out["edge_networks"], 1)            # Cloudflare counted separately, not mapped
        self.assertEqual([(x["cc"], x["n"]) for x in out["by_country"]], [("US", 2), ("DE", 1)])
        self.assertEqual(out["unknown"], 1)
        self.assertIn("not where agents", out["caveat"])
    def test_sample_is_deterministic_and_capped(self):
        hosts = [f"h{i}.example" for i in range(10000)]
        s1, s2 = ah.sample(hosts, 100), ah.sample(list(reversed(hosts)), 100)
        self.assertEqual(len(s1), 100); self.assertEqual(s1, s2)

class Traffic(unittest.TestCase):
    def test_build_hotspots_and_traces(self):
        top = at.parse_top_locations({"top_0": [{"clientCountryAlpha2": "US", "clientCountryName": "United States", "value": "40.1"},
                                                {"clientCountryAlpha2": "IE", "clientCountryName": "Ireland", "value": "8.0"}]})
        per = {"US": at.parse_operators({"summary_0": {"OpenAI": "30", "Unknown Corp": "20", "Google": "10"}})}
        out = at.build(top, per, {"US": [39.5, -98.35], "IE": [53.4, -8.2]}, NOW)
        self.assertEqual([h["cc"] for h in out["hotspots"]], ["US", "IE"])
        self.assertEqual([(t["operator"], t["weight"]) for t in out["traces"]], [("OpenAI", 12.03), ("Google", 4.01)])
        self.assertIn("not counts of agents", out["caveat"])

if __name__ == "__main__":
    unittest.main()
