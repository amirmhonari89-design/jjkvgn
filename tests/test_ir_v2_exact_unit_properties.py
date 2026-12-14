from __future__ import annotations

from fractions import Fraction

import pytest
from hypothesis import given, settings, strategies as st

from fahmyar_core.typed_ir_v2 import (
    convert_exact_quantity,
    format_exact_number,
    parse_exact_number,
)


_EXACT_UNIT_PAIRS = [
    ("m", "cm"),
    ("km", "mi"),
    ("kg", "lb"),
    ("h", "min"),
    ("L", "mL"),
    ("kWh", "J"),
    ("degC", "degF"),
    ("K", "degF"),
    ("item", "items"),
    ("person", "people"),
    ("%", "1"),
]


@given(
    numerator=st.integers(min_value=-10**9, max_value=10**9),
    denominator=st.integers(min_value=1, max_value=10**6),
    pair=st.sampled_from(_EXACT_UNIT_PAIRS),
)
@settings(max_examples=250, deadline=None)
def test_exact_unit_conversion_round_trip_never_loses_rational_value(
    numerator: int, denominator: int, pair: tuple[str, str]
) -> None:
    value = Fraction(numerator, denominator)
    source_unit, target_unit = pair

    converted = convert_exact_quantity(value, source_unit, target_unit)
    restored = convert_exact_quantity(converted, target_unit, source_unit)

    parsed = parse_exact_number(restored)
    assert parsed == value
    assert format_exact_number(parsed) == restored


@given(
    numerator=st.integers(min_value=-10**7, max_value=10**7),
    denominator=st.integers(min_value=1, max_value=10**5),
)
@settings(max_examples=200, deadline=None)
def test_exact_quantity_string_round_trip_is_canonical(
    numerator: int, denominator: int
) -> None:
    value = Fraction(numerator, denominator)
    canonical = format_exact_number(value)
    parsed = parse_exact_number(canonical)

    assert parsed == value
    assert format_exact_number(parsed) == canonical


@pytest.mark.parametrize("value", [0.1, 1.0, -3.25, True, False])
def test_unit_conversion_rejects_binary_float_and_boolean(value: object) -> None:
    with pytest.raises(TypeError):
        convert_exact_quantity(value, "m", "cm")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("source", "target", "error"),
    [
        ("m", "s", "conversion_dimension_mismatch"),
        ("item", "person", "conversion_semantic_mismatch"),
        ("rad", "deg", "conversion_not_explicitly_supported"),
        ("unregistered-unit", "m", "conversion_unit_unknown"),
    ],
)
def test_unit_conversion_fails_closed_for_unsupported_pairs(
    source: str, target: str, error: str
) -> None:
    with pytest.raises(ValueError, match=error):
        convert_exact_quantity("3/7", source, target)
