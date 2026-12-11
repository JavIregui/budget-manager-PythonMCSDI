"""Budget rules, tested without files or prompts."""

from datetime import date
from decimal import Decimal

import pytest

from budget_manager import services
from budget_manager.validation import ValidationError, build_transaction


def test_add_gives_the_next_id_and_does_not_change_the_old_list(ledger):
    new_ledger, created = services.add_transaction(
        ledger, "2026-10-05", "expense", "transport", "40"
    )
    assert created.id == "T006"
    assert created.amount == Decimal("40")
    assert created.currency == "EUR"
    assert len(new_ledger) == 6
    assert len(ledger) == 5


def test_first_id_of_an_empty_ledger_is_t001():
    assert services.next_id([]) == "T001"


def test_add_rejects_invalid_input_and_lists_every_problem(ledger):
    with pytest.raises(ValidationError) as error_info:
        services.add_transaction(ledger, "2026-02-30", "expense", "gym", "-5")
    assert len(error_info.value.errors) == 3


def test_summary_keeps_currencies_apart_and_computes_the_balance(ledger):
    eur, usd = services.summarize(ledger)
    assert eur.currency == "EUR"
    assert eur.income == Decimal("2400.00")
    assert eur.expenses == Decimal("990.00")
    assert eur.balance == Decimal("1410.00")
    assert eur.expenses_by_category == {"housing": Decimal("950.00"), "food": Decimal("40.00")}
    assert usd.expenses == Decimal("89.99")
    assert usd.balance == Decimal("-89.99")


def test_summary_of_an_empty_ledger_is_empty():
    assert services.summarize([]) == []


def test_decimal_totals_are_exact():
    # With float, 0.10 + 0.20 would be 0.30000000000000004. With Decimal it is 0.30.
    txs = [
        build_transaction("T001", "2026-09-01", "expense", "food", "0.10", "EUR"),
        build_transaction("T002", "2026-09-01", "expense", "food", "0.20", "EUR"),
    ]
    summary = services.summarize(txs)[0]
    assert summary.expenses == Decimal("0.30")


def test_filter_by_month_and_kind(ledger):
    result = services.filter_transactions(ledger, kind="expense", month="2026-09")
    assert [tx.id for tx in result] == ["T002", "T003", "T005"]


def test_date_range_includes_both_ends(ledger):
    result = services.filter_transactions(ledger, start=date(2026, 9, 2), end=date(2026, 9, 4))
    assert [tx.id for tx in result] == ["T002", "T003"]


def test_filter_rejects_inverted_range_and_bad_month(ledger):
    with pytest.raises(ValidationError):
        services.filter_transactions(ledger, start=date(2026, 10, 1), end=date(2026, 9, 1))
    with pytest.raises(ValidationError):
        services.filter_transactions(ledger, month="2026-13")


def test_undo_removes_the_last_added_not_the_latest_date(ledger):
    # T005 has an earlier date than T004, but it was added last.
    remaining, removed = services.undo_last(ledger)
    assert removed.id == "T005"
    assert [tx.id for tx in remaining] == ["T001", "T002", "T003", "T004"]


def test_undo_on_an_empty_ledger_is_an_error():
    with pytest.raises(ValidationError):
        services.undo_last([])


def test_import_skips_ids_that_already_exist(ledger):
    incoming = [
        build_transaction("T003", "2026-09-04", "expense", "food", "18.50", "EUR"),
        build_transaction("T010", "2026-09-05", "expense", "food", "5.00", "EUR"),
    ]
    merged, skipped = services.merge_imported(ledger, incoming)
    assert len(merged) == 6
    assert merged[-1].id == "T010"
    assert skipped == ["T003: id already exists in the ledger, skipped"]
