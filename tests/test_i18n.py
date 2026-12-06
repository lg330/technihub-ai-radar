import json, re, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import i18n


class Dictionary(unittest.TestCase):
    def test_placeholders_match(self):
        bad = []
        for k, v in i18n.dictionary().items():
            for t in v:
                for ph in ("{n}", "{m}"):
                    if k.count(ph) != t.count(ph): bad.append((k, t))
        self.assertEqual(bad, [])

    def test_three_languages_each(self):
        self.assertTrue(all(len(v) == 3 and all(v) for v in i18n.dictionary().values()))

    def test_pages_get_base_and_lang(self):
        i18n.build_dicts(); i18n.build_pages()
        h = (i18n.SITE / "ar" / "index.html").read_text()
        self.assertIn('<html lang="ar" dir="rtl">', h); self.assertIn('<base href="../">', h); self.assertIn('RAIDAR_LANG="ar"', h)
        self.assertIn('tag.js', h)   # B's Agent Radar tag stays in every page


if __name__ == "__main__":
    unittest.main()
