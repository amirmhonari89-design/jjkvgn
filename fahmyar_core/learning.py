"""Stateless, exact-answer practice engine for a small audited skill set.

The practice layer is deliberately separate from the mathematics solver registry.
It creates synthetic exercises only, stores no student data, and exposes hints
one at a time. A challenge is reproducible from (skill_id, seed, index).
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from .math_workbench import MathInputError, as_fraction, fraction_text

MAX_SEED = (1 << 32) - 1
MAX_CHALLENGES = 5

_SKILL_IDS = {
    "linear_equation": 0x13579BDF,
    "fraction_addition": 0x2468ACE1,
    "percentage_of": 0x10293847,
    "arithmetic_sequence": 0x56473829,
    "quadratic_roots": 0x7F4A7C15,
}

SKILLS: tuple[dict[str, str], ...] = (
    {
        "skill_id": "linear_equation",
        "title_fa": "معادلهٔ خطی یک‌مجهولی",
        "description_fa": "مجهول را با انجام عملیات یکسان روی دو طرف جدا کن.",
        "answer_format_fa": "یک عدد یا کسر دقیق؛ مانند ۳ یا ۵/۲",
    },
    {
        "skill_id": "fraction_addition",
        "title_fa": "جمع کسرها",
        "description_fa": "مخرج مشترک پیدا کن و سپس صورت‌ها را جمع کن.",
        "answer_format_fa": "یک عدد یا کسر دقیق؛ مانند ۷/۱۲",
    },
    {
        "skill_id": "percentage_of",
        "title_fa": "درصدِ یک مقدار",
        "description_fa": "درصد را به کسرِ صدتایی تبدیل کن.",
        "answer_format_fa": "یک عدد یا کسر دقیق",
    },
    {
        "skill_id": "arithmetic_sequence",
        "title_fa": "جملهٔ nام دنبالهٔ حسابی",
        "description_fa": "از جملهٔ اول و قدر نسبتِ تفاضلی استفاده کن.",
        "answer_format_fa": "یک عدد صحیح یا کسر دقیق",
    },
    {
        "skill_id": "quadratic_roots",
        "title_fa": "ریشه‌های معادلهٔ درجهٔ دوِ تجزیه‌پذیر",
        "description_fa": "ریشه‌ها را از دو عامل خطی استخراج کن.",
        "answer_format_fa": "دو ریشه با ویرگول؛ مانند ۲، ۳",
    },
)


class LearningInputError(ValueError):
    """Safe input error for the learning API."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class _XorShift32:
    """Tiny deterministic PRNG for reproducible synthetic exercises, not security."""

    def __init__(self, seed: int):
        self.state = seed & 0xFFFFFFFF or 0xA341316C

    def next_u32(self) -> int:
        x = self.state
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= (x >> 17) & 0xFFFFFFFF
        x ^= (x << 5) & 0xFFFFFFFF
        self.state = x & 0xFFFFFFFF
        return self.state

    def randint(self, lower: int, upper: int) -> int:
        if lower > upper:
            raise ValueError("invalid random range")
        span = upper - lower + 1
        # Rejection sampling removes modulo bias for the small bounded domains.
        limit = (1 << 32) - ((1 << 32) % span)
        while True:
            value = self.next_u32()
            if value < limit:
                return lower + (value % span)

    def choice(self, values: tuple[int, ...]) -> int:
        return values[self.randint(0, len(values) - 1)]


def list_skills() -> dict[str, Any]:
    return {
        "status": "ready",
        "persistence": "disabled",
        "synthetic_only": True,
        "skills": [dict(item) for item in SKILLS],
    }


def _validate_coordinates(skill_id: Any, seed: Any, index: Any) -> tuple[str, int, int]:
    if not isinstance(skill_id, str) or skill_id not in _SKILL_IDS:
        raise LearningInputError("unsupported_skill", "مهارت انتخاب‌شده در فهرست محدود تمرین‌ها نیست.")
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= MAX_SEED:
        raise LearningInputError("invalid_seed", "seed باید عدد صحیح ۳۲بیتیِ نامنفی باشد.")
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < MAX_CHALLENGES:
        raise LearningInputError("invalid_index", "شمارهٔ تمرین باید بین صفر تا چهار باشد.")
    return skill_id, seed, index


def _challenge(skill_id: str, seed: int, index: int) -> dict[str, Any]:
    skill_id, seed, index = _validate_coordinates(skill_id, seed, index)
    mixed = (seed ^ _SKILL_IDS[skill_id] ^ ((index + 1) * 0x9E3779B9)) & 0xFFFFFFFF
    rng = _XorShift32(mixed)
    challenge_id = f"{skill_id}:{seed}:{index}"

    if skill_id == "linear_equation":
        a = rng.choice((-9, -7, -5, -3, -2, -1, 1, 2, 3, 5, 7, 9))
        x = rng.randint(-9, 9)
        b = rng.randint(-12, 12)
        c = a * x + b
        return {
            "challenge_id": challenge_id,
            "skill_id": skill_id,
            "question_fa": f"معادلهٔ زیر را حل کن:  {a}x {'+' if b >= 0 else '−'} {abs(b)} = {c}",
            "expected": as_fraction(x),
            "answer_kind": "fraction",
            "hints": [
                f"جملهٔ ثابت {b} را با انجام عمل معکوس از هر دو طرف حذف کن.",
                f"پس از ساده‌سازی، ضریب x برابر {a} است.",
                "برای جداکردن x، هر دو طرف را بر ضریب آن تقسیم کن.",
            ],
            "solution_steps": [
                f"{a}x = {c - b}",
                f"x = ({c - b}) / ({a})",
                f"x = {fraction_text(as_fraction(x))}",
                "با جایگذاری مقدار به‌دست‌آمده، دو طرف معادله برابر می‌شوند.",
            ],
        }

    if skill_id == "fraction_addition":
        n1, n2 = rng.randint(-8, 9), rng.randint(-8, 9)
        d1, d2 = rng.randint(2, 12), rng.randint(2, 12)
        if n1 == 0 and n2 == 0:
            n2 = 1
        from fractions import Fraction
        left, right = Fraction(n1, d1), Fraction(n2, d2)
        answer = left + right
        return {
            "challenge_id": challenge_id,
            "skill_id": skill_id,
            "question_fa": f"حاصل را به‌صورت کسرِ ساده‌شده بنویس:  {n1}/{d1} + {n2}/{d2}",
            "expected": answer,
            "answer_kind": "fraction",
            "hints": [
                "مخرج مشترکِ دو کسر را پیدا کن.",
                "صورت هر کسر را متناسب با مخرج مشترک تغییر بده.",
                "صورت‌های جدید را جمع و کسر نهایی را ساده کن.",
            ],
            "solution_steps": [
                f"مخرج مشترک کوچک‌تر یا مساوی حاصل‌ضرب دو مخرج است: {d1 * d2}.",
                f"جمع دقیق دو کسر برابر {fraction_text(answer)} است.",
                "صورت و مخرج را بر بزرگ‌ترین مقسوم‌علیه مشترک تقسیم کن.",
            ],
        }

    if skill_id == "percentage_of":
        percent = rng.randint(5, 95)
        value = rng.randint(20, 400)
        from fractions import Fraction
        answer = Fraction(percent * value, 100)
        return {
            "challenge_id": challenge_id,
            "skill_id": skill_id,
            "question_fa": f"{percent} درصدِ {value} چقدر است؟",
            "expected": answer,
            "answer_kind": "fraction",
            "hints": [
                f"{percent} درصد یعنی {percent}/100.",
                f"کسرِ درصد را در مقدار {value} ضرب کن.",
                "کسر حاصل را در صورت نیاز ساده کن.",
            ],
            "solution_steps": [
                f"{percent}% = {percent}/100",
                f"({percent}/{100}) × {value} = {fraction_text(answer)}",
            ],
        }

    if skill_id == "arithmetic_sequence":
        first = rng.randint(-12, 20)
        difference = rng.randint(-7, 9)
        if difference == 0:
            difference = 3
        n = rng.randint(4, 14)
        answer = first + (n - 1) * difference
        return {
            "challenge_id": challenge_id,
            "skill_id": skill_id,
            "question_fa": f"در دنبالهٔ حسابی با جملهٔ اول {first} و اختلاف مشترک {difference}، جملهٔ {n}ام را پیدا کن.",
            "expected": as_fraction(answer),
            "answer_kind": "fraction",
            "hints": [
                "اختلاف مشترک یعنی برای رفتن از هر جمله به جملهٔ بعدی چه مقداری اضافه می‌شود.",
                f"از جملهٔ اول تا جملهٔ {n}ام، {n - 1} بار اختلاف مشترک اعمال می‌شود.",
                f"جملهٔ اول را با {n - 1} برابر اختلاف مشترک جمع کن.",
            ],
            "solution_steps": [
                f"a_n = a_1 + (n−1)d",
                f"a_{n} = {first} + ({n}−1)×({difference})",
                f"a_{n} = {answer}",
            ],
        }

    if skill_id == "quadratic_roots":
        r1 = rng.randint(-8, 8)
        r2 = rng.randint(-8, 8)
        while r2 == r1:
            r2 = rng.randint(-8, 8)
        b = -(r1 + r2)
        c = r1 * r2
        roots = tuple(sorted((as_fraction(r1), as_fraction(r2))))
        sign_b = "+" if b >= 0 else "−"
        sign_c = "+" if c >= 0 else "−"
        return {
            "challenge_id": challenge_id,
            "skill_id": skill_id,
            "question_fa": f"ریشه‌های معادله را پیدا کن:  x² {sign_b} {abs(b)}x {sign_c} {abs(c)} = 0",
            "expected": roots,
            "answer_kind": "root_pair",
            "hints": [
                "دو عدد پیدا کن که حاصل‌ضربشان جملهٔ ثابت و حاصل‌جمعشان ضریب x باشد.",
                f"مجموع ریشه‌ها باید {-b} و حاصل‌ضربشان {c} باشد.",
                "معادله را به حاصل‌ضرب دو عامل خطی تجزیه کن.",
            ],
            "solution_steps": [
                f"x² {sign_b} {abs(b)}x {sign_c} {abs(c)} = (x−({r1}))(x−({r2}))",
                f"از صفرشدن هر عامل: x = {r1} یا x = {r2}.",
            ],
        }

    raise LearningInputError("unsupported_skill", "مهارت انتخاب‌شده پشتیبانی نمی‌شود.")


def _parse_root_pair(answer: str) -> tuple[Any, Any]:
    normalized = answer.translate(str.maketrans({
        **{chr(0x06F0 + i): str(i) for i in range(10)},
        **{chr(0x0660 + i): str(i) for i in range(10)},
        "٫": ".", "−": "-", "ي": "ی", "ك": "ک",
    })).strip()
    parts = re.split(r"[,،;]", normalized)
    if len(parts) != 2:
        raise LearningInputError("invalid_answer_format", "برای این تمرین دقیقاً دو ریشه را با ویرگول جدا کن.")
    parsed = []
    for part in parts:
        part = re.sub(r"(?i)^\s*x\s*=\s*", "", part.strip())
        try:
            parsed.append(as_fraction(part, "root"))
        except MathInputError as exc:
            raise LearningInputError("invalid_answer_format", "هر ریشه باید یک عدد یا کسر دقیق باشد.") from exc
    return tuple(sorted(parsed))


def generate_practice(skill_id: str, seed: int, count: int = 1) -> dict[str, Any]:
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= MAX_CHALLENGES:
        raise LearningInputError("invalid_count", "تعداد تمرین باید بین یک تا پنج باشد.")
    if skill_id not in _SKILL_IDS:
        raise LearningInputError("unsupported_skill", "مهارت انتخاب‌شده در فهرست محدود تمرین‌ها نیست.")
    _validate_coordinates(skill_id, seed, 0)
    items = []
    for index in range(count):
        challenge = _challenge(skill_id, seed, index)
        items.append({
            "challenge_id": challenge["challenge_id"],
            "index": index,
            "question_fa": challenge["question_fa"],
            "hint_count": len(challenge["hints"]),
            "answer_format": next(item["answer_format_fa"] for item in SKILLS if item["skill_id"] == skill_id),
        })
    return {
        "status": "ready",
        "skill_id": skill_id,
        "seed": seed,
        "count": count,
        "items": items,
        "persistence": "disabled",
        "synthetic_only": True,
    }


def get_hint(challenge_id: str, hint_index: int) -> dict[str, Any]:
    skill_id, seed, index = parse_challenge_id(challenge_id)
    challenge = _challenge(skill_id, seed, index)
    if isinstance(hint_index, bool) or not isinstance(hint_index, int) or not 0 <= hint_index < len(challenge["hints"]):
        raise LearningInputError("invalid_hint_index", "شمارهٔ راهنمای درخواستی در دسترس نیست.")
    return {
        "status": "hint",
        "challenge_id": challenge_id,
        "hint_index": hint_index,
        "hint": challenge["hints"][hint_index],
        "has_more": hint_index + 1 < len(challenge["hints"]),
    }


def parse_challenge_id(value: str) -> tuple[str, int, int]:
    if not isinstance(value, str) or len(value) > 80:
        raise LearningInputError("invalid_challenge_id", "شناسهٔ تمرین معتبر نیست.")
    match = re.fullmatch(r"([a-z_]+):(0|[1-9][0-9]{0,9}):(0|[1-4])", value)
    if not match:
        raise LearningInputError("invalid_challenge_id", "شناسهٔ تمرین معتبر نیست.")
    skill_id, seed_text, index_text = match.groups()
    return _validate_coordinates(skill_id, int(seed_text), int(index_text))


def check_answer(challenge_id: str, answer: str) -> dict[str, Any]:
    skill_id, seed, index = parse_challenge_id(challenge_id)
    if not isinstance(answer, str) or not 1 <= len(answer.strip()) <= 120:
        raise LearningInputError("invalid_answer", "پاسخ باید بین یک تا ۱۲۰ نویسه باشد.")
    challenge = _challenge(skill_id, seed, index)
    try:
        if challenge["answer_kind"] == "fraction":
            actual = as_fraction(answer, "answer")
            correct = actual == challenge["expected"]
        else:
            actual = _parse_root_pair(answer)
            correct = actual == challenge["expected"]
    except (MathInputError, LearningInputError) as exc:
        return {
            "status": "invalid_answer",
            "correct": False,
            "feedback_fa": getattr(exc, "message", "قالب پاسخ معتبر نیست."),
            "solution_revealed": False,
        }

    if correct:
        expected = challenge["expected"]
        if challenge["answer_kind"] == "fraction":
            answer_text = fraction_text(expected)
        else:
            answer_text = "، ".join(fraction_text(value) for value in expected)
        return {
            "status": "correct",
            "correct": True,
            "feedback_fa": "درست است. محاسبه را با دقت انجام دادی.",
            "answer": answer_text,
            "solution_steps_fa": challenge["solution_steps"],
            "solution_revealed": True,
        }
    return {
        "status": "incorrect",
        "correct": False,
        "feedback_fa": "این پاسخ با نتیجهٔ دقیق سازگار نیست. یک گام را دوباره بررسی کن یا راهنمای بعدی را ببین.",
        "solution_revealed": False,
    }
