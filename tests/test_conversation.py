import unittest
from fahmyar_core.conversation import (
    propose_chat_turn, execute_chat_proposal, execute_chat_ir_v2_proposal,
    normalize_math_text, ProposalError,
)
from fahmyar_core.verification import verify_math_result
from fahmyar_core.math_workbench import solve_math_request

class ConversationTests(unittest.TestCase):
    def test_persian_digit_normalization(self):
        self.assertEqual(normalize_math_text("۲x − ۴"), "2x - 4")

    def test_propose_linear_equation(self):
        p = propose_chat_turn("معادله ۲x+۱=۹ را حل کن")
        self.assertEqual(p["status"], "proposal_ready")
        self.assertEqual(p["operation"], "school.solve_equation")
        self.assertTrue(p["requires_confirmation"])
        self.assertFalse(p["execution_performed"])

    def test_two_unknown_age_problem_proposes_ir_v2_system_plan(self):
        proposal = propose_chat_turn(
            "سن علی ۳ سال بیشتر از رضا است و مجموع سن آن ها ۲۱ سال است."
        )
        self.assertEqual(proposal["status"], "proposal_ready")
        self.assertEqual(proposal["operation"], "school.solve_system")
        self.assertEqual(proposal["ir"]["schema_version"], "2.0")
        self.assertEqual(proposal["problem_structure"]["unknown_count"], 2)
        self.assertFalse(proposal["execution_performed"])
        self.assertEqual(proposal["plan"]["status"], "planned")

    def test_ir_v2_chat_execution_requires_confirmation_and_integrity(self):
        proposal = propose_chat_turn(
            "سن علی ۳ سال بیشتر از رضا است و مجموع سن آن ها ۲۱ سال است."
        )
        payload = {
            key: proposal[key]
            for key in ("proposal_id", "operation", "ir", "field_bindings", "constants", "source_lengths")
        }
        payload["confirmed"] = False
        with self.assertRaises(ProposalError):
            execute_chat_ir_v2_proposal(payload)
        payload["confirmed"] = True
        payload["field_bindings"] = {
            "equations": [{"ref": "c_age_difference"}],
            "variables": [{"ref": "v_age_a"}, {"ref": "v_age_b"}],
        }
        with self.assertRaises(ProposalError):
            execute_chat_ir_v2_proposal(payload)

    def test_ir_v2_chat_system_executes_only_verified_result(self):
        proposal = propose_chat_turn(
            "سن علی ۳ سال بیشتر از رضا است و مجموع سن آن ها ۲۱ سال است."
        )
        payload = {
            key: proposal[key]
            for key in ("proposal_id", "operation", "ir", "field_bindings", "constants", "source_lengths")
        }
        payload["confirmed"] = True
        result = execute_chat_ir_v2_proposal(payload)
        self.assertEqual(result["pipeline_status"], "verified")
        self.assertEqual(result["answer"]["solution_count"], 1)
        self.assertEqual(result["answer"][0] if isinstance(result["answer"], list) else result["answer"]["solutions"][0]["a"], "12")

    def test_proposal_has_typed_ir(self):
        p = propose_chat_turn("2*x+1=9 را حل کن")
        self.assertEqual(p["ir"]["schema_version"], "1.0")
        self.assertFalse(p["ir"]["raw_text_present"])
        self.assertEqual(p["ir"]["variables"][0]["symbol"], "x")
        self.assertEqual(p["plan"]["planner_dag"]["status"], "PREVIEW_ONLY")
        self.assertFalse(p["plan"]["planner_dag"]["execution_performed"])
        self.assertEqual(p["plan"]["planner_dag"]["scope"], "single_operation")

    def test_unsupported_text_abstains(self):
        p = propose_chat_turn("بهترین روش برای یادگیری ریاضی چیست؟")
        self.assertEqual(p["status"], "not_interpreted")
        self.assertFalse(p["execution_performed"])

    def test_execution_requires_confirmation(self):
        p = propose_chat_turn("2*x+1=9 را حل کن")
        payload = {k:p[k] for k in ("proposal_id","operation","data","ir")}
        payload["confirmed"] = False
        with self.assertRaises(ProposalError): execute_chat_proposal(payload)

    def test_proposal_integrity(self):
        p = propose_chat_turn("2*x+1=9 را حل کن")
        payload = {k:p[k] for k in ("proposal_id","operation","data","ir")}
        payload["data"] = {"equation":"2*x+1=10","variable":"x"}
        payload["confirmed"] = True
        with self.assertRaises(ProposalError): execute_chat_proposal(payload)

    def test_end_to_end_verified_equation(self):
        p = propose_chat_turn("معادله ۲x+۱=۹ را حل کن")
        payload = {k:p[k] for k in ("proposal_id","operation","data","ir")}
        payload["confirmed"] = True
        r = execute_chat_proposal(payload)
        self.assertEqual(r["pipeline_status"], "verified")
        self.assertEqual(r["answer"]["solutions"], ["4"])

    def test_quadratic_verified(self):
        p = propose_chat_turn("x^2-9=0 را حل کن")
        payload = {k:p[k] for k in ("proposal_id","operation","data","ir")}
        payload["confirmed"] = True
        r = execute_chat_proposal(payload)
        self.assertEqual(r["pipeline_status"], "verified")
        self.assertEqual(set(r["answer"]["solutions"]), {"-3", "3"})

    def test_symbolic_simplify_verified(self):
        p = propose_chat_turn("2*x+3*x را ساده کن")
        self.assertEqual(p["status"], "proposal_ready")
        payload = {k:p[k] for k in ("proposal_id","operation","data","ir")}
        payload["confirmed"] = True
        r = execute_chat_proposal(payload)
        self.assertEqual(r["pipeline_status"], "verified")

    def test_derivative_verified(self):
        p = propose_chat_turn("مشتق x^2 را نسبت به x حساب کن")
        self.assertEqual(p["status"], "proposal_ready")
        payload = {k:p[k] for k in ("proposal_id","operation","data","ir")}
        payload["confirmed"] = True
        r = execute_chat_proposal(payload)
        self.assertEqual(r["pipeline_status"], "verified")

    def test_integral_verified(self):
        p = propose_chat_turn("انتگرال 2*x را نسبت به x حساب کن")
        self.assertEqual(p["status"], "proposal_ready")
        payload = {k:p[k] for k in ("proposal_id","operation","data","ir")}
        payload["confirmed"] = True
        r = execute_chat_proposal(payload)
        self.assertEqual(r["pipeline_status"], "verified")

    def test_ir_must_match_solver_payload(self):
        p = propose_chat_turn("2*x+1=9 را حل کن")
        payload = {k:p[k] for k in ("proposal_id","operation","data","ir")}
        payload["confirmed"] = True
        payload["ir"]["constraints"][0]["expression"] = "2*x+1=10"
        import hashlib, json
        canonical = json.dumps({"operation":payload["operation"],"data":payload["data"],"ir":payload["ir"]},
            sort_keys=True, ensure_ascii=False, separators=(",",":"), default=str)
        payload["proposal_id"] = hashlib.sha256(canonical.encode()).hexdigest()
        with self.assertRaises(ProposalError): execute_chat_proposal(payload)

    def test_rational_simplification_verifies_only_with_original_domain_guard(self):
        data = {"expression":"x/x"}
        output = solve_math_request({"operation":"symbolic.cancel","data":data})
        self.assertEqual(output["result"]["domain_constraints"], ["x != 0"])
        result = verify_math_result("symbolic.cancel", data, output)
        self.assertEqual(result.status, "pass")
        self.assertEqual(result.evidence["equivalence_scope"], "all_points_in_original_domain")

    def test_rational_chat_answer_includes_domain_guard(self):
        p = propose_chat_turn("x/x را ساده کن")
        payload = {k:p[k] for k in ("proposal_id", "operation", "data", "ir")}
        payload["confirmed"] = True
        result = execute_chat_proposal(payload)
        self.assertEqual(result["pipeline_status"], "verified")
        self.assertIn("x != 0", " ".join(result["explanation"]))

    def test_verifier_refuses_fake_candidate(self):
        out = solve_math_request({"operation":"school.solve_equation","data":{"equation":"2*x+1=9","variable":"x"}})
        out["result"]["solutions"] = ["5"]
        v = verify_math_result("school.solve_equation", {"equation":"2*x+1=9","variable":"x"}, out)
        self.assertEqual(v.status, "fail")

    def test_unverified_answer_is_suppressed(self):
        from unittest.mock import patch
        p = propose_chat_turn("2*x+1=9 را حل کن")
        payload = {k:p[k] for k in ("proposal_id","operation","data","ir")}
        payload["confirmed"] = True
        solver_output = solve_math_request({"operation": payload["operation"], "data": payload["data"]})
        with patch("fahmyar_core.math_isolation.execute_isolated_math_request") as mock:
            mock.return_value = (solver_output, {"status":"unknown", "verifier_id":"test-unknown"},
                                 {"memory_enforced":True, "peak_rss_bytes":1, "cpu_used_seconds":0})
            r = execute_chat_proposal(payload)
        self.assertEqual(r["pipeline_status"], "verification_unknown")
        self.assertIsNone(r["answer"])

    def test_template_confidence_is_not_fabricated(self):
        proposal = propose_chat_turn("معادله ۲x+۱=۹ را حل کن")
        self.assertIsNone(proposal["ir"]["confidence"])

    def test_provider_destination_requires_https_prefix(self):
        from fahmyar_core.provider_gateway import ProviderConsent, authorize_provider_call
        consent = ProviderConsent("gemini", "notreallyhttps://example.invalid", "math parsing",
            ("typed_math_ir",), True, True, True, True, True)
        result = authorize_provider_call(consent)
        self.assertIn("destination_not_verified_https", result.reasons)

    def test_constant_derivative_can_be_verified(self):
        data = {"expression":"0", "variable":"x", "order":1}
        out = solve_math_request({"operation":"calculus.derivative", "data":data})
        result = verify_math_result("calculus.derivative", data, out)
        self.assertEqual(result.status, "pass")

    def test_zero_integral_can_be_verified(self):
        data = {"expression":"0", "variable":"x"}
        out = solve_math_request({"operation":"calculus.integral", "data":data})
        result = verify_math_result("calculus.integral", data, out)
        self.assertEqual(result.status, "pass")

    def test_external_provider_is_disabled_by_default(self):
        from fahmyar_core.provider_gateway import provider_status, ProviderConsent, authorize_provider_call
        self.assertEqual(provider_status()["status"], "disabled")
        consent = ProviderConsent("gemini", "https://example.invalid", "math parsing",
            ("typed_math_ir",), True, True, True, True, True)
        self.assertEqual(authorize_provider_call(consent).status, "BLOCKED")

if __name__ == "__main__": unittest.main()
