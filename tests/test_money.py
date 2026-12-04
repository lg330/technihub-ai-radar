import datetime as dt, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import money

class Money(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(money.classify("Anthropic raises $13 billion in Series G funding"), "funding")
        self.assertEqual(money.classify("Nvidia to acquire AI startup for $900m"), "acquisition")
        self.assertEqual(money.classify("xAI files for IPO"), "listing")
        for t in ["AI raises security risks", "'You sold out your country': Nvidia CEO hearing", "Best AI laptop deals: 30% off",
                  "Raising the stakes for enterprise networks with AI", "Startup raises $10m for coffee machines"]:
            self.assertIsNone(money.classify(t), t)
    def test_amount_and_build(self):
        self.assertEqual(money.amount("OpenAI valued at $500bn"), 5e11)
        now = dt.datetime(2026, 12, 5, tzinfo=dt.timezone.utc)
        h = {"u1": ["OpenAI to buy chip startup for $2 billion", "2026-12-04T10:00:00+00:00", "CNBC"],
             "u2": ["OpenAI to buy chip startup for $2 billion", "2026-12-04T11:00:00+00:00", "The Verge"],
             "u3": ["Old AI acquisition of X", "2026-11-01T10:00:00+00:00", "CNBC"]}
        b = money.build(h, now)
        self.assertEqual(len(b), 1); self.assertEqual(b[0]["usd"], 2e9)

if __name__ == "__main__": unittest.main()
