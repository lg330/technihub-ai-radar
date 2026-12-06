import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import translate

class Translate(unittest.TestCase):
    def test_detects_foreign_not_english(self):
        self.assertTrue(translate.foreign("Il Garante della privacy ha multato il chatbot per carenze nel sistema"))
        self.assertTrue(translate.foreign("投稿記事削除請求事件"))
        self.assertFalse(translate.foreign("Rignol v. Yale University et al. — Memorandum & Order (Docket 89)"))
        self.assertFalse(translate.foreign("Waymo pauses robotaxi service amid San Francisco storms"))

    def test_apply_keeps_original_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); old = translate.DATA, translate.TFILE
            translate.DATA, translate.TFILE = d, d / "translations.json"
            try:
                (d / "translations.json").write_text(json.dumps({"items": {"Hola mundo de la IA": "Hello AI world"}}))
                (d / "harm.json").write_text(json.dumps({"items": [{"headline": "Hola mundo de la IA"}]}))
                (d / "changes.json").write_text(json.dumps({"items": [{"text": "Harm report: Hola mundo de la IA [Reported]"}]}))
                translate.apply(); translate.apply()
                h = json.loads((d / "harm.json").read_text())["items"][0]
                self.assertEqual((h["headline"], h["headline_orig"]), ("Hello AI world", "Hola mundo de la IA"))
                self.assertIn("Hello AI world", (d / "changes.json").read_text())
            finally: translate.DATA, translate.TFILE = old

if __name__ == "__main__": unittest.main()
