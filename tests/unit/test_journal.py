from decimal import Decimal

import pytest

from src.app.domain.accounting.chart import ACCOUNT_TYPES, normal_balance_for
from src.app.domain.accounting.journal import (
    JournalError,
    VOUCHER_TYPES,
    format_voucher_number,
    make_line,
    reverse_lines,
    validate_balanced,
)


def test_line_needs_exactly_one_side():
    with pytest.raises(JournalError):
        make_line(1, "10", "10")
    with pytest.raises(JournalError):
        make_line(1, "0", "0")


def test_line_rejects_negative_and_float():
    with pytest.raises(JournalError):
        make_line(1, "-5", "0")
    with pytest.raises(TypeError):
        make_line(1, 10.5, "0")


def test_balanced_voucher_returns_total():
    lines = [make_line(1, "100.00", "0"), make_line(2, "0", "100.00")]
    assert validate_balanced(lines) == Decimal("100.00")


def test_unbalanced_voucher_is_rejected():
    lines = [make_line(1, "100", "0"), make_line(2, "0", "99.99")]
    with pytest.raises(JournalError):
        validate_balanced(lines)


def test_single_line_voucher_is_rejected():
    with pytest.raises(JournalError):
        validate_balanced([make_line(1, "100", "0")])


def test_reverse_swaps_sides_and_stays_balanced():
    lines = [make_line(1, "75", "0"), make_line(2, "0", "75")]
    reversed_ = reverse_lines(lines)
    assert reversed_[0].credit == Decimal("75.00") and reversed_[0].debit == 0
    assert validate_balanced(reversed_) == Decimal("75.00")


def test_normal_balance_by_type():
    assert normal_balance_for("Asset") == "D"
    assert normal_balance_for("Income") == "C"
    assert set(ACCOUNT_TYPES) == {"Asset", "Liability", "Equity", "Income", "Expense"}
    with pytest.raises(ValueError):
        normal_balance_for("Other")


def test_supported_voucher_types_and_number_format():
    assert VOUCHER_TYPES == ("RV", "PV", "JV", "CV")
    assert format_voucher_number("RV", 2026, 1) == "RV-2026-00001"
    assert format_voucher_number("PV", 2026, 42) == "PV-2026-00042"
    assert format_voucher_number("JV", 2026, 100) == "JV-2026-00100"
    assert format_voucher_number("CV", 2026, 999) == "CV-2026-00999"
    with pytest.raises(JournalError):
        format_voucher_number("XX", 2026, 1)
        