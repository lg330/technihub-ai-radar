import datetime as dt, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import xhighlights as H
import xextra as E
import xpost as P

U = dt.timezone.utc


class Rotation(unittest.TestCase):
    def setUp(self):
        self.orig = dict(H.MAKERS)
        for k in H.ORDER: H.MAKERS[k] = (lambda k=k: H.H([f"{k} text"], {"k": k, "big": "1", "l": "x", "s": "y"}, [k]))

    def tearDown(self):
        H.MAKERS.clear(); H.MAKERS.update(self.orig)

    def test_rotation_gap_window_daily_cap(self):
        st, t = {}, dt.datetime(2026, 12, 7, 10, 0, tzinfo=U)
        kinds = []
        for h in range(13):
            now = t + dt.timedelta(hours=h)
            p = H.pick(st, now, 2)
            if p: H.done(st, p[0], p[1], now); kinds.append(p[0])
        self.assertEqual(kinds, H.ORDER[:H.HL_PER_DAY])            # one every 2 h, capped at 5 a day, in order
        self.assertIsNone(H.pick({}, t.replace(hour=5), 2))            # outside posting hours (09:00 Dubai)

    def test_unchanged_numbers_are_skipped_but_wording_varies(self):
        st, now = {}, dt.datetime(2026, 12, 7, 12, 0, tzinfo=U)
        p = H.pick(st, now, 1); H.done(st, p[0], p[1], now)
        st["hl"]["next"] = 0; st["hl"]["at"] = ""
        self.assertNotEqual(H.pick(st, now, 1)[0], p[0])

    def test_real_texts_fit_x(self):
        for k in H.ORDER:
            b = H.build(k)
            if b: self.assertLessEqual(P.wlen(P.clip(b[0])), 280, k)


class Extra(unittest.TestCase):
    def test_outage_first_run_baseline_then_alert_and_fixed(self):
        st, orig = {}, E.open_problems
        try:
            E.open_problems = lambda: {"openai|x": ("openai", "ChatGPT", "OpenAI", "x", True, "minor")}
            self.assertEqual(E.outages(st, dt.datetime(2026, 12, 7, tzinfo=U)), ([], []))   # baseline
            E.open_problems = lambda: {"openai|x": ("openai", "ChatGPT", "OpenAI", "x", True, "minor"),
                                       "anthropic|y": ("anthropic", "Claude", "Anthropic", "y", False, "major")}
            new, closed = E.outages(st, dt.datetime(2026, 12, 7, 1, tzinfo=U))
            self.assertEqual([k for k, _ in new], ["anthropic|y"])
            E.open_problems = lambda: {}
            new, closed = E.outages(st, dt.datetime(2026, 12, 7, 2, tzinfo=U))
            self.assertEqual(len(closed), 1)
        finally:
            E.open_problems = orig

    def test_feed_text_and_skip(self):
        self.assertTrue(E.feed_skip("AI services: Provider reports incident - OpenAI: x"))
        self.assertTrue(E.feed_skip("Harm reported: Label updated: x [Reported]"))
        self.assertEqual(P.post_text("Harm reported: Harm report: A chatbot did X [Reported]"), "⚠️ AI harm reported: A chatbot did X")
        self.assertTrue(P.post_text("Breakthrough: Y - UNCONFIRMED, single source so far").startswith("🔬 Unconfirmed: "))

    def test_weighted_length(self):
        self.assertEqual(P.wlen("ab"), 2); self.assertEqual(P.wlen("🏆"), 2); self.assertEqual(P.wlen("– “x”"), 5)
        self.assertEqual(P.wlen("see https://radar.technihub.net/?d=1207"), 4 + 23)

    def test_poll_options_fit(self):
        self.assertTrue(all(len(o) <= 25 for o in E.POLL_OPTS)); self.assertLessEqual(len(E.POLL_OPTS), 4)


if __name__ == "__main__":
    unittest.main()
