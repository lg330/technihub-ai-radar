import datetime as dt, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import xhighlights as H


class Rotation(unittest.TestCase):
    def setUp(self):
        self.orig = dict(H.MAKERS)
        for k in H.ORDER: H.MAKERS[k] = (lambda k=k: f"{k} text")

    def tearDown(self):
        H.MAKERS.clear(); H.MAKERS.update(self.orig)

    def test_rotation_gap_daily_cap_and_no_repeat(self):
        st, t = {}, dt.datetime(2026, 12, 7, 6, 0, tzinfo=dt.timezone.utc)
        kinds = []
        for h in range(14):
            now = t + dt.timedelta(hours=h)
            p = H.pick(st, now, 2)
            if p: H.done(st, p[0], p[1], now); kinds.append(p[0])
        self.assertEqual(kinds, H.ORDER[:H.HL_PER_DAY])            # one every 2 h, capped at 5 a day, in order
        self.assertIsNone(H.pick(st, t.replace(hour=3), 2))            # outside posting hours

    def test_unchanged_content_is_skipped(self):
        st, now = {}, dt.datetime(2026, 12, 7, 6, 0, tzinfo=dt.timezone.utc)
        p = H.pick(st, now, 1); H.done(st, p[0], p[1], now)
        st["hl"]["next"] = 0; st["hl"]["at"] = ""
        self.assertNotEqual(H.pick(st, now, 1)[0], p[0])

    def test_real_texts_fit(self):
        for k in H.ORDER:
            t = self.orig[k]()
            if t: self.assertLess(len(t + H.SIGN), 400)


if __name__ == "__main__":
    unittest.main()
