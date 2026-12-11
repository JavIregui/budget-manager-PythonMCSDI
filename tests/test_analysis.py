"""pandas analysis (analysis.py), with expected results written by hand.

The expected totals of data/sample_transactions.csv were calculated with
Decimal, outside pandas, before writing the analysis code.
"""

import pandas as pd
import pytest

from budget_manager import analysis
from budget_manager.dataset import load_and_validate, prepare
from budget_manager.models import FIELDNAMES
from budget_manager.validation import ValidationError


def make_transactions(*rows: str) -> pd.DataFrame:
    """Build prepared transactions from CSV-like lines, e.g. "T001,2026-09-01,...".

    Small hand-made tables keep each test's expected result easy to check.
    """
    table = pd.DataFrame([row.split(",") for row in rows], columns=FIELDNAMES, dtype=str)
    table["row"] = list(range(2, len(rows) + 2))
    return prepare(table)


def rows_of(table):
    """Each row of a table as a list of values, e.g. ["EUR", 20, 7250.0, ...]."""
    return [list(table.loc[index]) for index in table.index]


@pytest.fixture
def sample(valid_csv):
    """The 24 valid transactions of data/sample_transactions.csv."""
    transactions, _ = load_and_validate(valid_csv)
    return transactions


# --------------------------------------------------------------------------
# overview
# --------------------------------------------------------------------------


def test_overview_of_the_sample_has_one_row_per_currency(sample):
    result = analysis.overview(sample)
    assert list(result.columns) == ["currency", "transactions", "income", "expenses", "balance"]
    assert result.to_dict("records") == [
        {
            "currency": "EUR",
            "transactions": 20,
            "income": 7250.00,
            "expenses": 3446.50,
            "balance": 3803.50,
        },
        {
            "currency": "USD",
            "transactions": 4,
            "income": 320.00,
            "expenses": 135.49,
            "balance": 184.51,
        },
    ]


def test_overview_never_adds_different_currencies():
    transactions = make_transactions(
        "T001,2026-09-01,expense,food,10.00,EUR",
        "T002,2026-09-01,expense,food,10.00,USD",
        "T003,2026-09-01,expense,food,10.00,GBP",
    )
    result = analysis.overview(transactions)
    assert list(result["currency"]) == ["EUR", "GBP", "USD"]
    assert list(result["expenses"]) == [10.00, 10.00, 10.00]  # never 30.00


def test_overview_rounds_away_float_noise():
    # As floats, 0.10 + 0.20 is 0.30000000000000004.
    transactions = make_transactions(
        "T001,2026-09-01,expense,food,0.10,EUR",
        "T002,2026-09-01,expense,food,0.20,EUR",
    )
    result = analysis.overview(transactions)
    assert result.loc[0, "expenses"] == 0.30
    assert result.loc[0, "balance"] == -0.30


def test_overview_with_only_income_has_zero_expenses():
    transactions = make_transactions("T001,2026-09-01,income,salary,100.00,EUR")
    result = analysis.overview(transactions)
    assert result.to_dict("records") == [
        {"currency": "EUR", "transactions": 1, "income": 100.0, "expenses": 0.0, "balance": 100.0}
    ]


def test_overview_of_no_transactions_is_an_empty_table():
    empty = make_transactions()
    result = analysis.overview(empty)
    assert len(result) == 0
    assert list(result.columns) == ["currency", "transactions", "income", "expenses", "balance"]


# --------------------------------------------------------------------------
# monthly summary
# --------------------------------------------------------------------------

MONTHLY_COLUMNS = ["currency", "month", "transactions", "income", "expenses", "balance"]


def test_monthly_summary_of_the_sample(sample):
    result = analysis.monthly_summary(sample)
    assert list(result.columns) == MONTHLY_COLUMNS
    rows = rows_of(result)
    assert rows == [
        ["EUR", "2026-09", 7, 2400.00, 1170.05, 1229.95],
        ["EUR", "2026-10", 7, 2450.00, 1146.70, 1303.30],
        ["EUR", "2026-11", 6, 2400.00, 1129.75, 1270.25],
        ["USD", "2026-09", 1, 0.00, 89.99, -89.99],
        ["USD", "2026-10", 2, 120.00, 45.50, 74.50],
        ["USD", "2026-11", 1, 200.00, 0.00, 200.00],
    ]


def test_monthly_totals_add_up_to_the_overview(sample):
    monthly = analysis.monthly_summary(sample)
    totals = analysis.overview(sample)
    for currency in ["EUR", "USD"]:
        months = monthly.loc[monthly["currency"] == currency]
        overall = totals.loc[totals["currency"] == currency].iloc[0]
        assert months["transactions"].sum() == overall["transactions"]
        assert round(months["income"].sum(), 2) == overall["income"]
        assert round(months["expenses"].sum(), 2) == overall["expenses"]


def test_last_and_first_day_of_a_month_go_to_different_months():
    transactions = make_transactions(
        "T001,2026-09-30,expense,food,10.00,EUR",
        "T002,2026-10-01,expense,food,20.00,EUR",
    )
    result = analysis.monthly_summary(transactions)
    assert list(result["month"]) == ["2026-09", "2026-10"]
    assert list(result["expenses"]) == [10.00, 20.00]


def test_the_same_month_of_two_years_is_not_merged():
    transactions = make_transactions(
        "T001,2026-01-15,expense,food,10.00,EUR",
        "T002,2027-01-15,expense,food,20.00,EUR",
    )
    result = analysis.monthly_summary(transactions)
    assert list(result["month"]) == ["2026-01", "2027-01"]
    assert list(result["expenses"]) == [10.00, 20.00]


def test_months_are_in_calendar_order_not_file_order():
    transactions = make_transactions(
        "T001,2026-11-01,income,salary,1.00,EUR",
        "T002,2026-02-01,income,salary,1.00,EUR",
        "T003,2026-10-01,income,salary,1.00,EUR",
    )
    assert list(analysis.monthly_summary(transactions)["month"]) == [
        "2026-02",
        "2026-10",
        "2026-11",
    ]


# --------------------------------------------------------------------------
# expense ranking
# --------------------------------------------------------------------------


def test_expense_ranking_of_the_sample(sample):
    result = analysis.expense_ranking(sample)
    assert list(result.columns) == ["currency", "category", "transactions", "total_expenses"]
    rows = rows_of(result)
    assert rows == [
        ["EUR", "housing", 3, 2850.00],
        ["EUR", "food", 5, 240.25],
        ["EUR", "utilities", 2, 141.25],
        ["EUR", "entertainment", 2, 85.00],  # tie with transport: ordered by name
        ["EUR", "transport", 2, 85.00],
        ["EUR", "health", 1, 30.00],
        ["EUR", "other", 1, 15.00],
        ["USD", "shopping", 2, 135.49],
    ]


def test_expense_ranking_ignores_income():
    transactions = make_transactions(
        "T001,2026-09-01,income,other,500.00,EUR",
        "T002,2026-09-02,expense,other,5.00,EUR",
        "T003,2026-09-03,expense,food,7.00,EUR",
    )
    result = analysis.expense_ranking(transactions)
    assert list(result["category"]) == ["food", "other"]
    assert list(result["total_expenses"]) == [7.00, 5.00]  # income "other" not added


def test_expense_ranking_keeps_currencies_apart():
    transactions = make_transactions(
        "T001,2026-09-01,expense,food,10.00,EUR",
        "T002,2026-09-02,expense,food,99.00,USD",
        "T003,2026-09-03,expense,transport,20.00,EUR",
    )
    rows = rows_of(analysis.expense_ranking(transactions))
    assert rows == [
        ["EUR", "transport", 1, 20.00],
        ["EUR", "food", 1, 10.00],
        ["USD", "food", 1, 99.00],
    ]


def test_expense_ranking_with_only_income_is_empty():
    transactions = make_transactions("T001,2026-09-01,income,salary,100.00,EUR")
    result = analysis.expense_ranking(transactions)
    assert len(result) == 0
    assert list(result.columns) == ["currency", "category", "transactions", "total_expenses"]


# --------------------------------------------------------------------------
# category percentage
# --------------------------------------------------------------------------


def shares(result, currency):
    """{category: share_pct} for one currency of a category_share() result."""
    part = result.loc[result["currency"] == currency]
    return dict(zip(part["category"], part["share_pct"]))


def test_category_share_of_the_sample(sample):
    result = analysis.category_share(sample)
    assert list(result.columns) == analysis.SHARE_COLUMNS
    assert shares(result, "EUR") == {
        "housing": 82.69,  # 2850.00 / 3446.50
        "food": 6.97,  # 240.25 / 3446.50
        "utilities": 4.10,
        "entertainment": 2.47,
        "transport": 2.47,
        "health": 0.87,
        "other": 0.44,
    }
    assert shares(result, "USD") == {"shopping": 100.00}


def test_the_denominator_is_each_currencys_total_expenses(sample):
    result = analysis.category_share(sample)
    eur = result.loc[result["currency"] == "EUR", "currency_total_expenses"]
    usd = result.loc[result["currency"] == "USD", "currency_total_expenses"]
    assert set(eur) == {3446.50}
    assert set(usd) == {135.49}


def test_shares_of_each_currency_add_up_to_100(sample):
    result = analysis.category_share(sample)
    for currency in ["EUR", "USD"]:
        total = result.loc[result["currency"] == currency, "share_pct"].sum()
        # Each share is rounded to 2 decimals, so allow 0.01 per category.
        # (EUR: 7 categories, the rounded shares add up to 100.01.)
        assert abs(total - 100) <= 0.01 * len(shares(result, currency))


def test_a_single_expense_is_100_percent():
    transactions = make_transactions("T001,2026-09-01,expense,food,12.34,EUR")
    assert shares(analysis.category_share(transactions), "EUR") == {"food": 100.0}


def test_zero_expenses_gives_n_a_instead_of_dividing_by_zero():
    transactions = make_transactions(
        "T001,2026-09-01,income,salary,100.00,EUR",
        "T002,2026-09-01,expense,food,10.00,USD",
    )
    result = analysis.category_share(transactions)
    eur = result.loc[result["currency"] == "EUR"].iloc[0]
    assert eur["category"] == "(no expenses)"
    assert eur["currency_total_expenses"] == 0.0
    assert pd.isna(eur["share_pct"])  # shown as N/A in reports
    assert shares(result, "USD") == {"food": 100.0}  # the other currency is unaffected


def test_usd_in_november_has_no_expenses_so_its_share_is_n_a(sample):
    november = sample.loc[sample["month"] == "2026-11"]
    result = analysis.category_share(november)
    usd = result.loc[result["currency"] == "USD"]
    assert len(usd) == 1
    assert pd.isna(usd["share_pct"].iloc[0])
    # The EUR denominator is November's expenses only: 1129.75.
    assert set(result.loc[result["currency"] == "EUR", "currency_total_expenses"]) == {1129.75}


def test_category_share_of_no_transactions_is_empty():
    result = analysis.category_share(make_transactions())
    assert len(result) == 0
    assert list(result.columns) == analysis.SHARE_COLUMNS


# --------------------------------------------------------------------------
# filtered view
# --------------------------------------------------------------------------


def test_filter_by_month_keeps_only_that_month(sample):
    result = analysis.filter_transactions(sample, month="2026-10")
    assert list(result["id"]) == [
        "T009",
        "T010",
        "T011",
        "T012",
        "T013",
        "T014",
        "T015",
        "T016",
        "T017",
    ]


def test_filter_by_category_keeps_only_that_category(sample):
    result = analysis.filter_transactions(sample, category="food")
    assert list(result["id"]) == ["T003", "T008", "T011", "T020", "T024"]


def test_filter_by_month_and_category_needs_both(sample):
    result = analysis.filter_transactions(sample, month="2026-09", category="food")
    assert list(result["id"]) == ["T003", "T008"]
    assert list(analysis.overview(result)["expenses"]) == [82.70]  # 64.20 + 18.50


def test_no_filter_keeps_everything(sample):
    assert len(analysis.filter_transactions(sample)) == 24


def test_filter_ignores_case_and_spaces(sample):
    result = analysis.filter_transactions(sample, month=" 2026-10 ", category=" Food ")
    assert list(result["id"]) == ["T011"]


def test_filter_with_no_matches_is_empty_not_an_error(sample):
    result = analysis.filter_transactions(sample, month="2025-01")
    assert len(result) == 0


def test_percentages_after_a_filter_use_the_filtered_total(sample):
    october = analysis.filter_transactions(sample, month="2026-10")
    result = analysis.category_share(october)
    eur = result.loc[result["currency"] == "EUR"]
    assert set(eur["currency_total_expenses"]) == {1146.70}  # October, not 3446.50
    assert shares(result, "EUR")["housing"] == 82.85  # 950.00 / 1146.70


def test_filter_rejects_a_malformed_month(sample):
    with pytest.raises(ValidationError, match="month must use format YYYY-MM"):
        analysis.filter_transactions(sample, month="10/2026")


def test_filter_rejects_an_unknown_category(sample):
    with pytest.raises(ValidationError, match="category 'gym' is unknown"):
        analysis.filter_transactions(sample, category="gym")


def test_filter_does_not_change_the_original_table(sample):
    before = sample.copy()
    analysis.filter_transactions(sample, month="2026-10", category="food")
    assert rows_of(sample) == rows_of(before)


# --------------------------------------------------------------------------
# Whole pipeline and general guarantees
# --------------------------------------------------------------------------


def test_invalid_rows_and_both_copies_of_a_duplicate_id_are_left_out_of_the_totals(invalid_csv):
    # The 16 valid rows of sample_invalid.csv, added by hand with Decimal:
    # EUR income 2400 + 350 + 50 + 2400 = 5200.00
    # EUR expenses 950 + 40 + 72.35 + 25 + 64.20 + 30 + 120 + 0.01 + 950 + 22.10 + 45 = 2318.66
    # (with the first T003 row, 18.50, the expenses would be 2337.16)
    transactions, _ = load_and_validate(invalid_csv)
    rows = rows_of(analysis.overview(transactions))
    assert rows == [
        ["EUR", 15, 5200.00, 2318.66, 2881.34],
        ["USD", 1, 0.00, 89.99, -89.99],
    ]


def test_monthly_summary_keeps_currencies_of_the_same_month_apart():
    transactions = make_transactions(
        "T001,2026-09-01,expense,food,10.00,EUR",
        "T002,2026-09-02,expense,food,20.00,USD",
    )
    rows = rows_of(analysis.monthly_summary(transactions))
    assert rows == [
        ["EUR", "2026-09", 1, 0.00, 10.00, -10.00],
        ["USD", "2026-09", 1, 0.00, 20.00, -20.00],
    ]


def test_another_currency_never_changes_a_percentage():
    eur_only = make_transactions(
        "T001,2026-09-01,expense,food,25.00,EUR",
        "T002,2026-09-02,expense,housing,75.00,EUR",
    )
    with_usd = make_transactions(
        "T001,2026-09-01,expense,food,25.00,EUR",
        "T002,2026-09-02,expense,housing,75.00,EUR",
        "T003,2026-09-03,expense,food,1000.00,USD",
    )
    assert shares(analysis.category_share(eur_only), "EUR") == {"housing": 75.0, "food": 25.0}
    assert shares(analysis.category_share(with_usd), "EUR") == {"housing": 75.0, "food": 25.0}


def test_analysis_functions_do_not_change_their_input(sample):
    before = sample.copy()
    analysis.overview(sample)
    analysis.monthly_summary(sample)
    analysis.expense_ranking(sample)
    analysis.category_share(sample)
    assert rows_of(sample) == rows_of(before)
