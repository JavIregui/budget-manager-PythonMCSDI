"""Input rules: what is accepted, what is rejected, and the message shown."""

from decimal import Decimal

import pytest

from budget_manager.validation import (
    ValidationError,
    amount_error,
    build_transaction,
    category_error,
    check_header,
    currency_error,
    date_error,
    kind_error,
    parse_amount,
    parse_date,
    transaction_from_row,
)

VALID_ROW = {
    "id": "T001",
    "date": "2026-09-04",
    "kind": "expense",
    "category": "food",
    "amount": "18.50",
    "currency": "EUR",
}


# ---- normal case ---------------------------------------------------------


def test_valid_row_becomes_a_transaction():
    tx = transaction_from_row(VALID_ROW)
    assert tx.id == "T001"
    assert tx.date.isoformat() == "2026-09-04"
    assert tx.kind == "expense"
    assert tx.amount == Decimal("18.50")
    assert tx.to_dict() == VALID_ROW


def test_spaces_and_upper_case_are_normalised():
    row = dict(VALID_ROW)
    row["kind"] = "  Expense "
    row["category"] = "FOOD"
    row["currency"] = "eur"
    tx = transaction_from_row(row)
    assert tx.kind == "expense"
    assert tx.category == "food"
    assert tx.currency == "EUR"


# ---- amount boundaries ---------------------------------------------------


def test_amount_accepts_the_boundary_values():
    assert parse_amount("0.01") == Decimal("0.01")
    assert parse_amount("18.5") == Decimal("18.50")
    assert parse_amount("1000000.00") == Decimal("1000000.00")


def test_amount_rejects_zero_and_negative():
    assert amount_error("0") == "amount must be > 0 (got '0')"
    assert amount_error("0.00") == "amount must be > 0 (got '0.00')"
    assert amount_error("-12.00") == (
        "amount must be > 0 (got '-12.00'); use kind to mark expenses"
    )


def test_amount_rejects_more_than_the_maximum():
    assert amount_error("1000000.01") == "amount must be <= 1000000.00 (got '1000000.01')"


def test_amount_rejects_malformed_text():
    assert amount_error("") == "amount is required"
    assert amount_error("12.345") == "amount must have at most 2 decimals (got '12.345')"
    for text in ["18,50", "1e3", "abc", "nan", "1.2.3", "."]:
        assert amount_error(text) == (
            f"amount must be a number with a dot as decimal separator, e.g. 18.50 (got '{text}')"
        ), text


# ---- other fields --------------------------------------------------------


def test_date_rejects_wrong_format():
    for text in ["04/09/2026", "20260904", "2026-9-4", ""]:
        assert date_error(text) == f"date must use ISO format YYYY-MM-DD (got '{text}')"


def test_date_rejects_days_that_do_not_exist():
    assert date_error("2026-02-30") == "date '2026-02-30' does not exist in the calendar"
    assert date_error("2026-13-01") == "date '2026-13-01' does not exist in the calendar"


def test_leap_day_is_accepted_only_in_leap_years():
    assert parse_date("2028-02-29").isoformat() == "2028-02-29"
    assert date_error("2026-02-29") == "date '2026-02-29' does not exist in the calendar"


def test_unknown_kind_is_rejected():
    assert kind_error("refund") == "kind must be expense | income (got 'refund')"


def test_unknown_category_is_rejected_not_changed_to_other():
    assert category_error("gym", "expense") == (
        "category 'gym' is not valid for expense; choose one of: entertainment, food, "
        "health, housing, other, shopping, transport, utilities"
    )


def test_category_must_match_the_kind():
    assert category_error("food", "income") == (
        "category 'food' is not valid for income; choose one of: gift, investment, other, salary"
    )


def test_removed_categories_are_no_longer_valid():
    assert category_error("education", "expense") == (
        "category 'education' is not valid for expense; choose one of: entertainment, food, "
        "health, housing, other, shopping, transport, utilities"
    )
    assert category_error("freelance", "income") == (
        "category 'freelance' is not valid for income; choose one of: gift, investment, "
        "other, salary"
    )


def test_unsupported_currency_is_rejected():
    assert currency_error("BTC") == "currency must be one of EUR, GBP, USD (got 'BTC')"


# ---- whole records -------------------------------------------------------


def test_every_invalid_field_is_reported_at_once():
    with pytest.raises(ValidationError) as error_info:
        build_transaction("X1", "2026-09-04", "expense", "food", "-5", "BTC")
    assert len(error_info.value.errors) == 3


def test_transaction_cannot_be_changed_after_creation():
    tx = transaction_from_row(VALID_ROW)
    with pytest.raises(AttributeError):
        tx.amount = Decimal("1.00")


def test_header_with_a_missing_column_is_reported():
    with pytest.raises(ValidationError) as error_info:
        check_header(["id", "date", "kind", "category", "amount"])
    assert "missing column(s): currency" in str(error_info.value)
