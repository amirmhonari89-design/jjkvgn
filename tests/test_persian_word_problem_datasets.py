import json
import unittest
from pathlib import Path

from fahmyar_core.persian_word_problems import parse_persian_word_problem

FIXTURES = Path(__file__).parent / "fixtures" / "persian_word_problems"


class PersianWordProblemDatasetEvaluationTests(unittest.TestCase):
    def _evaluate(self, split):
        data = json.loads((FIXTURES / f"{split}.json").read_text(encoding="utf-8"))
        self.assertEqual(data["split"], split)
        self.assertTrue(data["synthetic_only"])
        results = []
        for case in data["cases"]:
            actual = parse_persian_word_problem(case["text"])
            self.assertEqual(actual["status"], case["expected_status"], case["id"])
            if case["template"] is not None:
                self.assertEqual(actual["matched_template"], case["template"], case["id"])
            if actual["status"] == "candidate_ready":
                self.assertFalse(actual["execution_performed"], case["id"])
                self.assertFalse(actual["ir"]["raw_text_present"], case["id"])
                self.assertEqual(actual["persistence"], "disabled", case["id"])
                serialized = json.dumps(actual["ir"], ensure_ascii=False)
                self.assertNotIn(case["text"], serialized, case["id"])
            results.append((case["id"], actual["status"]))
        return len(results)

    def test_development_split(self):
        self.assertEqual(self._evaluate("development"), 12)

    def test_holdout_split_is_evaluation_only(self):
        self.assertEqual(self._evaluate("holdout"), 10)


if __name__ == "__main__":
    unittest.main()
