from __future__ import annotations

import hashlib
import json
import unittest

from fahmyar_core.conversation import execute_chat_proposal, propose_chat_turn
from fahmyar_core.natural_language_math import parse_natural_arithmetic
from fahmyar_core.verification import verify_math_result
from fahmyar_core.math_workbench import solve_math_request


class NaturalLanguageArithmeticTests(unittest.TestCase):
    def test_core_persian_phrases(self):
        cases = {
            "یک منهای دو": "(1)-(2)",
            "پنج به توان ده": "(5)^10",
            "5 به توان 10": "(5)^10",
            "۲ ضربدر ۳": "(2)*(3)",
            "هشت تقسیم بر دو": "(8)/(2)",
            "بیست و سه منهای سه": "(23)-(3)",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                parsed = parse_natural_arithmetic(source)
                self.assertIsNotNone(parsed)
                self.assertEqual(parsed["expression"], expected)

    def test_prefix_and_suffix_wrappers(self):
        self.assertEqual(parse_natural_arithmetic("حاصل پنج به توان ده چند می‌شود?")["expression"], "(5)^10")
        self.assertEqual(parse_natural_arithmetic("لطفاً 5 به توان 10 را حساب کن")["expression"], "(5)^10")

    def test_precedence_and_parentheses(self):
        self.assertEqual(parse_natural_arithmetic("دو به علاوه سه ضربدر چهار")["expression"], "(2)+((3)*(4))")
        self.assertEqual(parse_natural_arithmetic("(دو به علاوه سه) ضربدر چهار")["expression"], "((2)+(3))*(4)")

    def test_unsupported_or_ambiguous_text_abstains(self):
        for source in ("بهترین روش یادگیری ریاضی چیست؟", "یک و دو", "پنج به توان صد", "دو تقسیم بر صفر"):
            with self.subTest(source=source):
                self.assertIsNone(parse_natural_arithmetic(source))

    def _execute(self, source: str):
        proposal = propose_chat_turn(source)
        self.assertEqual(proposal["status"], "proposal_ready")
        self.assertEqual(proposal["operation"], "arithmetic.evaluate")
        self.assertTrue(proposal["requires_confirmation"])
        self.assertFalse(proposal["execution_performed"])
        payload = {key: proposal[key] for key in ("proposal_id", "operation", "data", "ir")}
        payload["confirmed"] = True
        return proposal, execute_chat_proposal(payload)

    def test_end_to_end_persian_subtraction_verified(self):
        _, result = self._execute("یک منهای دو")
        self.assertEqual(result["pipeline_status"], "verified")
        self.assertEqual(result["answer"]["exact"], "-1")

    def test_end_to_end_persian_power_verified(self):
        _, result = self._execute("پنج به توان ده")
        self.assertEqual(result["pipeline_status"], "verified")
        self.assertEqual(result["answer"]["exact"], "9765625")

    def test_end_to_end_mixed_digit_power_verified(self):
        _, result = self._execute("5 به توان 10")
        self.assertEqual(result["pipeline_status"], "verified")
        self.assertEqual(result["answer"]["exact"], "9765625")

    def test_verifier_rejects_forged_arithmetic_result(self):
        data = {"expression": "5^10"}
        output = solve_math_request({"operation": "arithmetic.evaluate", "data": data})
        output["result"]["exact"] = "9765624"
        check = verify_math_result("arithmetic.evaluate", data, output)
        self.assertEqual(check.status, "fail")

    def test_ir_is_expression_and_has_no_raw_text(self):
        proposal = propose_chat_turn("یک منهای دو")
        self.assertEqual(proposal["ir"]["intent"], "evaluate_arithmetic")
        self.assertFalse(proposal["ir"]["raw_text_present"])
        self.assertEqual(proposal["ir"]["constraints"][0]["expression"], "(1)-(2)")

    def test_proposal_still_requires_confirmation(self):
        proposal = propose_chat_turn("یک منهای دو")
        payload = {key: proposal[key] for key in ("proposal_id", "operation", "data", "ir")}
        payload["confirmed"] = False
        with self.assertRaises(Exception):
            execute_chat_proposal(payload)


if __name__ == "__main__":
    unittest.main()
