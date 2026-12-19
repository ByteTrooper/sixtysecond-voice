"""The rubric is the product, so it gets tested: the bands, the arithmetic, and the built page."""
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rubric


class TestBands(unittest.TestCase):
    def test_pace_bands(self):
        self.assertEqual(rubric.pace(120, 60)[0], 5.0)      # 120 wpm
        self.assertEqual(rubric.pace(110, 60)[0], 5.0)      # lower edge
        self.assertEqual(rubric.pace(170, 60)[0], 5.0)      # upper edge
        self.assertEqual(rubric.pace(100, 60)[0], 3.5)      # slow
        self.assertEqual(rubric.pace(180, 60)[0], 3.5)      # fast
        self.assertEqual(rubric.pace(60, 60)[0], 1.5)       # far too slow
        self.assertEqual(rubric.pace(240, 60)[0], 1.5)      # far too fast

    def test_specificity_counts_numbers(self):
        self.assertEqual(rubric.specificity("we made it better"), 0.0)
        self.assertEqual(rubric.specificity("we cut it to 1.1 seconds"), 2.0)
        self.assertEqual(rubric.specificity("2.13 to 0.87 over 212 turns"), 5.0)

    def test_structure_needs_a_cause_or_result(self):
        self.assertEqual(rubric.structure("First we did this. Then we did that."), 3.5)
        self.assertEqual(rubric.structure("The problem was the lookup. So I moved it off the path."), 5.0)

    def test_length_band(self):
        self.assertEqual(rubric.length(" ".join(["word"] * 80)), 5.0)
        self.assertEqual(rubric.length(" ".join(["word"] * 300)), 1.0)

    def test_coverage_is_keyword_share(self):
        kw = ["latency", "token", "retrieval", "cache"]
        self.assertEqual(rubric.coverage("latency and token and retrieval and cached", kw), 5.0)
        self.assertEqual(rubric.coverage("nothing relevant here", kw), 0.0)

    def test_weights_sum_to_one(self):
        self.assertAlmostEqual(sum(rubric.WEIGHTS.values()), 1.0, places=6)

    def test_filler_rate(self):
        self.assertEqual(rubric.filler_rate("um so like it was kind of slow"), 25.0)  # "um" and "kind of"


class TestBuiltPage(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "docs" / "data" / "takes.json").read_text())
        self.page = (ROOT / "docs" / "index.html").read_text()

    def test_every_take_scores_between_0_and_5(self):
        for t in self.data["takes"]:
            for k, v in t["rubric"]["criteria"].items():
                self.assertGreaterEqual(v, 0.0, k)
                self.assertLessEqual(v, 5.0, k)

    def test_every_word_is_inside_the_audio(self):
        for t in self.data["takes"]:
            for w in t["words"]:
                self.assertGreaterEqual(w["s"], 0.0)
                self.assertLessEqual(w["e"], t["audio_seconds"] + 0.5, t["id"])
                self.assertLessEqual(w["s"], w["e"])

    def test_audio_files_exist(self):
        for t in self.data["takes"]:
            self.assertTrue((ROOT / "docs" / t["audio"]).exists(), t["audio"])

    def test_page_carries_no_key_and_makes_no_network_calls(self):
        for bad in ("xi-api-key", "api.elevenlabs.io", "sk_"):
            self.assertNotIn(bad, self.page)
        self.assertNotIn("fetch(", self.page)
        self.assertNotIn("XMLHttpRequest", self.page)

    def test_page_inlines_the_same_takes_as_the_data(self):
        m = re.search(r"const DATA = (\{.*?\});\n", self.page, re.S)
        self.assertIsNotNone(m, "the page does not inline DATA")
        inlined = json.loads(m.group(1))
        self.assertEqual([t["id"] for t in inlined["takes"]], [t["id"] for t in self.data["takes"]])
        self.assertEqual([t["score"] for t in inlined["takes"]],
                         [t["rubric"]["score_100"] for t in self.data["takes"]])

    def test_every_audio_file_referenced_on_the_page_exists(self):
        for ref in set(re.findall(r'"(audio/[^"]+\.mp3)"', self.page)):
            self.assertTrue((ROOT / "docs" / ref).exists(), ref)


if __name__ == "__main__":
    unittest.main()
