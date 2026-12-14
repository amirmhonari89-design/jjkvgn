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


def test_two_unknowns_are_linked_to_two_explicit_relations_without_execution():
    source = "عدد اول ۳ واحد بیشتر از عدد دوم است و مجموع آن ها ۱۱ است. دو عدد چیست؟"
    result = parse_persian_word_problem(source)
    assert result["status"] == "candidate_ready"
    assert result["matched_template"] == "two_unknowns_difference_and_sum"
    ir = result["ir"]
    assert ir["unknowns"] == ["v_first", "v_second"]
    assert len(ir["constraints"]) == 2
    assert {item["predicate"] for item in ir["relations"]} == {"difference_of", "sum_of"}
    assert ir["constraints"][0]["expression"] == "x - y = 3"
    assert ir["constraints"][1]["expression"] == "x + y = 11"
    assert result["execution_performed"] is False
    assert result["persistence"] == "disabled"
    assert source not in str(ir)


def test_two_unknowns_reverse_subtraction_only_when_direction_is_explicit():
    result = parse_persian_word_problem(
        "عدد اول ۳ واحد کمتر از عدد دوم است و مجموع آن ها ۱۱ است."
    )
    assert result["status"] == "candidate_ready"
    assert result["ir"]["constraints"][0]["expression"] == "y - x = 3"


def test_ambiguous_absolute_difference_is_not_promoted_to_two_unknowns():
    result = parse_persian_word_problem("مجموع دو عدد ۱۱ و اختلافشان ۳ است.")
    assert result["status"] == "clarification_required"
    assert result["execution_performed"] is False
    assert result["persistence"] == "disabled"



def test_two_unknowns_support_sum_then_explicitly_directed_difference():
    source = "مجموع دو عدد ۱۱ است و عدد اول ۳ واحد بیشتر از عدد دوم است."
    result = parse_persian_word_problem(source)
    assert result["status"] == "candidate_ready"
    assert result["matched_template"] == "two_unknowns_sum_then_difference"
    ir = result["ir"]
    assert ir["unknowns"] == ["v_first", "v_second"]
    assert [item["expression"] for item in ir["constraints"]] == ["x + y = 11", "x - y = 3"]
    assert {item["predicate"] for item in ir["relations"]} == {"sum_of", "difference_of"}
    assert result["execution_performed"] is False
    assert result["persistence"] == "disabled"
    assert source not in str(ir)


def test_two_unknowns_sum_then_reverse_difference_keeps_direction_explicit():
    result = parse_persian_word_problem(
        "جمع دو عدد ۱۱ است و عدد اول ۳ واحد کمتر از عدد دوم است."
    )
    assert result["status"] == "candidate_ready"
    assert result["ir"]["constraints"][0]["expression"] == "x + y = 11"
    assert result["ir"]["constraints"][1]["expression"] == "y - x = 3"
    assert result["ir"]["relations"][1]["object_refs"] == ["e_second", "e_first"]


def test_ambiguous_sum_then_absolute_difference_still_requests_clarification():
    result = parse_persian_word_problem("مجموع دو عدد ۱۱ و اختلافشان ۳ است.")
    assert result["status"] == "clarification_required"
    assert result["execution_performed"] is False
    assert result["persistence"] == "disabled"
