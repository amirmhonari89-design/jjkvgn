#!/usr/bin/env python3
"""Independent text-derived arithmetic oracle for the stateless practice layer.

The oracle parses the human-readable question and calculates the answer using
Fraction and elementary formulae, without using the challenge's internal
`expected` value. It then checks the returned answer-verification contract.
"""
from __future__ import annotations

from fractions import Fraction
from math import isqrt
import hashlib
import json
import re
from pathlib import Path
from typing import Any
import sys

# Make the repository root importable when this script is run by file path.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fahmyar_core.learning import check_answer, generate_practice

SEEDS = range(200)
COUNT_PER_SEED = 5
SKILLS = (
    "linear_equation", "fraction_addition", "percentage_of",
    "arithmetic_sequence", "quadratic_roots",
)


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def fraction_string(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def independent_answer(skill: str, question: str) -> str:
    if skill == "linear_equation":
        m = re.fullmatch(r"معادلهٔ زیر را حل کن:  (-?\d+)x ([+−]) (\d+) = (-?\d+)", question)
        if not m:
            raise ValueError(f"unrecognized linear prompt: {question}")
        a, sign, b_abs, c = m.groups()
        b = int(b_abs) * (1 if sign == "+" else -1)
        return fraction_string(Fraction(int(c) - b, int(a)))

    if skill == "fraction_addition":
        m = re.fullmatch(r"حاصل را به‌صورت کسرِ ساده‌شده بنویس:  (-?\d+)/(\d+) \+ (-?\d+)/(\d+)", question)
        if not m:
            raise ValueError(f"unrecognized fraction prompt: {question}")
        n1, d1, n2, d2 = map(int, m.groups())
        return fraction_string(Fraction(n1, d1) + Fraction(n2, d2))

    if skill == "percentage_of":
        m = re.fullmatch(r"(\d+) درصدِ (\d+) چقدر است؟", question)
        if not m:
            raise ValueError(f"unrecognized percentage prompt: {question}")
        percent, value = map(int, m.groups())
        return fraction_string(Fraction(percent * value, 100))

    if skill == "arithmetic_sequence":
        m = re.fullmatch(r"در دنبالهٔ حسابی با جملهٔ اول (-?\d+) و اختلاف مشترک (-?\d+)، جملهٔ (\d+)ام را پیدا کن\.", question)
        if not m:
            raise ValueError(f"unrecognized sequence prompt: {question}")
        first, difference, n = map(int, m.groups())
        return str(first + (n - 1) * difference)

    if skill == "quadratic_roots":
        m = re.fullmatch(r"ریشه‌های معادله را پیدا کن:  x² ([+−]) (\d+)x ([+−]) (\d+) = 0", question)
        if not m:
            raise ValueError(f"unrecognized quadratic prompt: {question}")
        sign_b, b_abs, sign_c, c_abs = m.groups()
        b = int(b_abs) * (1 if sign_b == "+" else -1)
        c = int(c_abs) * (1 if sign_c == "+" else -1)
        discriminant = b * b - 4 * c
        root_d = isqrt(discriminant)
        if root_d * root_d != discriminant:
            raise ValueError("generated quadratic did not have an integer discriminant square")
        roots = sorted((Fraction(-b - root_d, 2), Fraction(-b + root_d, 2)))
        return ",".join(fraction_string(root) for root in roots)

    raise ValueError(f"unsupported audit skill: {skill}")


def run_audit() -> dict[str, Any]:
    mismatches: list[dict[str, Any]] = []
    per_skill: dict[str, dict[str, int]] = {}
    fingerprint_count = 0
    for skill in SKILLS:
        skill_checks = 0
        skill_mismatches = 0
        for seed in SEEDS:
            generated = generate_practice(skill, seed, COUNT_PER_SEED)
            for item in generated["items"]:
                expected = independent_answer(skill, item["question_fa"])
                checked = check_answer(item["challenge_id"], expected)
                input_record = {
                    "skill_id": skill,
                    "challenge_id": item["challenge_id"],
                    "question_fa": item["question_fa"],
                    "independent_expected": expected,
                }
                observation_record = {
                    "status": checked.get("status"),
                    "correct": checked.get("correct"),
                    "solution_revealed": checked.get("solution_revealed"),
                }
                input_hash = sha(input_record)
                observed_hash = sha(observation_record)
                fingerprint_count += 2
                skill_checks += 1
                if not (checked.get("status") == "correct" and checked.get("correct") is True):
                    skill_mismatches += 1
                    mismatches.append({
                        "skill_id": skill,
                        "challenge_id": item["challenge_id"],
                        "input_sha256": input_hash,
                        "observation_sha256": observed_hash,
                        "observed_status": checked.get("status"),
                    })
        per_skill[skill] = {"checks": skill_checks, "mismatches": skill_mismatches}

    total = sum(item["checks"] for item in per_skill.values())
    return {
        "audit_id": "FAHMYAR-PHASE-F-LEARNING-ORACLE-0.6.0-alpha",
        "method": "independent_question_text_parsing_plus_fraction_formulae",
        "generator": "stateless_bounded_xorshift32; seeds 0..199; 5 items per seed and skill",
        "checks": total,
        "fingerprints": fingerprint_count,
        "mismatch_count": len(mismatches),
        "per_skill": per_skill,
        "mismatches": mismatches,
        "status": "PASS_WITHIN_AUDITED_SCOPE" if not mismatches else "FAIL",
        "limitations": [
            "Oracle independently parses prompts and computes answers, but the prompt generator itself is the system under test.",
            "This synthetic practice audit does not test teaching outcomes, blind generalization, or real student work.",
            "SHA-256 fingerprints identify canonical records; they do not prove universal correctness or authorship.",
        ],
    }


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run_audit()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("status", "checks", "fingerprints", "mismatch_count", "per_skill")}, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS_WITHIN_AUDITED_SCOPE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
