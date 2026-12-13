import unittest

from fahmyar_core.conversation import propose_chat_turn


class PersianWordProblemConversationIntegrationTests(unittest.TestCase):
    def test_bounded_word_problem_returns_structured_candidate_not_execution(self):
        result = propose_chat_turn("مجموع ۳ و ۵ چیست؟")
        self.assertEqual(result["status"], "candidate_ready")
        self.assertEqual(result["matched_template"], "sum_two_quantities")
        self.assertTrue(result["requires_confirmation"])
        self.assertFalse(result["execution_performed"])
        self.assertEqual(result["persistence"], "disabled")
        self.assertFalse(result["ir"]["raw_text_present"])
        self.assertNotIn("مجموع ۳ و ۵ چیست؟", str(result["ir"]))

    def test_ratio_phrase_in_derivative_request_is_not_misclassified(self):
        result = propose_chat_turn("مشتق x^2 را نسبت به x حساب کن")
        self.assertEqual(result["status"], "proposal_ready")
        self.assertEqual(result["operation"], "calculus.derivative")


if __name__ == "__main__":
    unittest.main()
