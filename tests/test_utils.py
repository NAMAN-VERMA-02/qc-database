"""Tests for shared qc-database utilities."""

import pytest

from qc_database.utils import normalize_and_casefold_string


@pytest.mark.parametrize(
    "first, second, expected",
    [
        pytest.param(
            "\u0399\u0308\u0301",
            "\u03b9\u0308\u0301",
            "\u03b9\u0308\u0301",
            id="uppercase iota vs lowercase iota (both with diaeresis and acute)",
        ),
        # Case folding turns the iota subscript (U+0345) into a letter, so reorder the marks first.
        pytest.param(
            "\u03b1\u0345\u0301",
            "\u03b1\u0301\u0345",
            "\u03b1\u0301\u03b9",
            id="alpha + subscript + acute vs alpha + acute + subscript",
        ),
    ],
)
def test_normalize_and_casefold_string(first, second, expected):
    """Equivalent spellings produce the same decomposed, case-folded string."""
    assert normalize_and_casefold_string(first) == expected
    assert normalize_and_casefold_string(second) == expected
