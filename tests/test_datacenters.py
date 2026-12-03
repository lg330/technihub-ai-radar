"""Offline tests for the data-centre layer."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import datacenters  # noqa: E402

CSV = ('Name,Current H100 equivalents,Current power (MW),Current total capital cost (2025 USD billions),Owner,Users,Selected Sources,'
       'Calculations sheet,Project,Current chip types,All chip types,Investors,Construction companies,Energy companies,Country,Address\n'
       'Colossus 2,1475000,1246,35.8,SpaceXAI,"Anthropic, Cursor",x,x,x,x,x,x,x,x,United States,"5420 Tulane Rd, Memphis"\n'
       'Unknown Site,1000,"1,500",1,,,x,x,x,x,x,x,x,x,China,\n'
       'No Power,,,,,,x,x,x,x,x,x,x,x,France,\n'
       'DayOne Kempas,481000,421.7,10,,,x,x,x,x,x,x,x,x,Malaysia,Johor\n')

class DC(unittest.TestCase):
    def test_parse_sort_locations(self):
        out = datacenters.build(CSV)
        names = [r["name"] for r in out["operating"]]
        self.assertEqual(names, ["Unknown Site", "Colossus 2", "DayOne Kempas"])   # sorted by power, empty rows dropped
        self.assertEqual(out["operating"][0]["power_mw"], 1500)
        self.assertEqual(out["operating"][0]["owner"], "not stated")
        self.assertEqual(out["unplaced"], ["Unknown Site"])                          # no map position yet
        self.assertEqual(out["operating"][1]["ll"], [35.03, -90.02])
        self.assertEqual(out["tracked_sites"], 3)
        self.assertTrue(all(p["src"].startswith("https://") for p in out["projects"]))
        self.assertIn("CC BY", out["operating_source"])

if __name__ == "__main__":
    unittest.main()
