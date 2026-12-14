import unittest

from fahmyar_core.persian_word_problems import parse_persian_word_problem


class PersianWordProblemParserTests(unittest.TestCase):
    def test_persian_digit_sum_creates_ir_v2_candidate(self):
        result=parse_persian_word_problem("مجموع ۳ و ۵ چیست؟")
        self.assertEqual(result["status"],"candidate_ready")
        self.assertEqual(result["matched_template"],"sum_two_quantities")
        self.assertFalse(result["execution_performed"])
        self.assertFalse(result["ir"]["raw_text_present"])
        self.assertEqual(result["ir"]["constraints"][0]["expression"],"result = a + b")

    def test_sum_with_units_requires_identical_unit(self):
        good=parse_persian_word_problem("مجموع ۳ متر و ۵ متر چیست")
        self.assertEqual(good["status"],"candidate_ready")
        bad=parse_persian_word_problem("مجموع ۳ متر و ۵ سانتی متر چیست")
        self.assertEqual(bad["status"],"clarification_required")

    def test_difference_direction_is_explicit(self):
        result=parse_persian_word_problem("تفاضل ۳ از ۹ چیست")
        self.assertEqual(result["status"],"candidate_ready")
        self.assertEqual(result["ir"]["constraints"][0]["expression"],"result = b - a")
        self.assertEqual(result["ir"]["quantities"][0]["value"],"3")
        self.assertEqual(result["ir"]["quantities"][1]["value"],"9")

    def test_product_candidate_does_not_execute(self):
        result=parse_persian_word_problem("حاصل ضرب ۴ در ۶ چیست")
        self.assertEqual(result["status"],"candidate_ready")
        self.assertFalse(result["execution_performed"])

    def test_percentage_candidate_models_division_by_100(self):
        result=parse_persian_word_problem("۲۰ درصد از ۵۰ چقدر می‌شود")
        self.assertEqual(result["status"],"candidate_ready")
        self.assertEqual(result["matched_template"],"percentage_of_quantity")
        self.assertIn("percent / 100",result["ir"]["constraints"][0]["expression"])

    def test_ratio_candidate_has_explicit_relation(self):
        result=parse_persian_word_problem("نسبت ۶ به ۹ را ساده کن")
        self.assertEqual(result["status"],"candidate_ready")
        self.assertEqual(result["ir"]["relations"][0]["predicate"],"ratio_of")

    def test_two_unknown_age_problem_produces_two_equations_and_entity_links(self):
        result = parse_persian_word_problem(
            "سن علی ۳ سال بیشتر از رضا است و مجموع سن آن ها ۲۱ سال است."
        )
        self.assertEqual(result["status"], "candidate_ready")
        self.assertEqual(result["matched_template"], "age_difference_and_total")
        ir = result["ir"]
        self.assertEqual(len(ir["variables"]), 2)
        self.assertEqual(len(ir["constraints"]), 2)
        self.assertEqual(len(ir["relations"]), 2)
        self.assertEqual(ir["unknowns"], ["v_age_a", "v_age_b"])
        self.assertEqual(ir["variables"][0]["entity_ref"], "e_person_a")
        self.assertEqual(ir["variables"][1]["entity_ref"], "e_person_b")
        self.assertFalse(ir["raw_text_present"])
        self.assertFalse(result["execution_performed"])

    def test_two_entities_are_linked_to_their_quantities(self):
        result=parse_persian_word_problem("علی ۳ سیب دارد و رضا ۲ سیب دارد؛ روی هم چند سیب دارند؟")
        self.assertEqual(result["status"],"candidate_ready")
        self.assertEqual(result["matched_template"],"sum_quantities_of_two_entities")
        self.assertEqual(result["ir"]["entities"][0]["quantity_refs"],["q_a"])

    def test_incomplete_or_ambiguous_statement_requests_clarification(self):
        result=parse_persian_word_problem("مجموع چند مقدار")
        self.assertEqual(result["status"],"clarification_required")

    def test_unrelated_text_abstains(self):
        self.assertEqual(parse_persian_word_problem("بهترین روش مطالعه چیست؟")["status"],"not_interpreted")

    def test_source_spans_do_not_store_source_text(self):
        source="مجموع ۳ و ۵ چیست؟"
        result=parse_persian_word_problem(source)
        serialized=str(result["ir"])
        self.assertNotIn(source,serialized)
        self.assertFalse(result["ir"]["raw_text_present"])


if __name__=="__main__": unittest.main()
