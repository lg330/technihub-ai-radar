import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import aa_index as aa

M = lambda name, maker, sc, open_=False: {"name": name, "model_creator": {"name": maker},
    "evaluations": {"artificial_analysis_intelligence_index": sc}, "licensing": {"is_open_weights": open_}}


class AAIndex(unittest.TestCase):
    def test_best_setting_per_model_and_open_list(self):
        ms = [M("Model A (high)", "Lab1", 60.4), M("Model A (max, Default Fallback)", "Lab1", 64.6), M("Model B", "Lab2", 62),
              M("Open C (high)", "Lab3", 40, True), M("Open D", "Lab4", 35, True), M("No score", "Lab5", None)]
        top = aa.ranking(ms)
        self.assertEqual(top[0], ["Model A", "Lab1", 65, "Max"])
        self.assertEqual([r[0] for r in top], ["Model A", "Model B", "Open C", "Open D"])
        self.assertEqual([r[0] for r in aa.ranking(ms, open_only=True)], ["Open C", "Open D"])

    def test_apply_keeps_other_fields(self):
        ed = {"leader": {"note": "keep me", "top": []}, "topics": [1]}
        ms = [M("X", "L", 50), M("Y", "L", 40), M("Z (low)", "L", 30, True)]
        aa.apply(ed, ms, "2026-12-05")
        self.assertEqual(ed["leader"]["note"], "keep me")
        self.assertEqual(ed["leader"]["checked"], "2026-12-05")
        self.assertEqual(ed["leader_open"]["top"][0][:3], ["Z", "L", 30])
        self.assertEqual(ed["topics"], [1])
        with self.assertRaises(ValueError): aa.apply({}, [M("X", "L", 1)], "2026-12-05")


if __name__ == "__main__":
    unittest.main()
