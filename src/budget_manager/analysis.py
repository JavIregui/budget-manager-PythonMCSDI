"""Budget analysis with pandas: overview, monthly summary, ranking, percentages.

Every function receives the valid transactions prepared by dataset.py
(columns id, date, kind, category, amount, currency, month, income, expense)
and returns a new DataFrame. Nothing here prints, asks or touches files, so
the calculations can be tested on their own (like services.py in Practice 1).

Currency rule: every result is grouped by "currency" first. Amounts in
different currencies are never added together.

Amounts are floats in pandas, so every money column is rounded to 2 decimals
before it is returned.
"""

import pandas as pd

from budget_manager.models import CATEGORIES
from budget_manager.validation import ValidationError, parse_month

MONEY_DECIMALS = 2

# What the category percentage is a share *of*: stated in every report.
SHARE_DENOMINATOR = "total expenses of the same currency (after filters)"

# Category shown for a currency that has income but no expenses.
NO_EXPENSES = "(no expenses)"

SHARE_COLUMNS = [
    "currency",
    "category",
    "transactions",
    "total_expenses",
    "currency_total_expenses",
    "share_pct",
]


def check_filters(
    month: str | None = None, category: str | None = None
) -> tuple[str | None, str | None]:
    """Validate the filters and return them normalised, e.g. ("2026-10", "food").

    Call it before loading a file, so a typo in a filter is reported first.

    Raises:
        ValidationError: If the month is not YYYY-MM or the category is unknown.
    """
    month_key = None
    if month is not None:
        year, month_number = parse_month(month)
        month_key = f"{year:04d}-{month_number:02d}"

    wanted = None
    if category is not None:
        wanted = category.strip().lower()
        known = sorted(CATEGORIES["expense"] | CATEGORIES["income"])
        if wanted not in known:
            raise ValidationError(
                f"category '{category}' is unknown; choose one of: {', '.join(known)}"
            )
    return month_key, wanted


def filter_transactions(
    transactions: pd.DataFrame, month: str | None = None, category: str | None = None
) -> pd.DataFrame:
    """Keep the transactions of one year-month and/or one category.

    Both filters are optional; when both are given a row must match both.
    Run the analysis functions on the result: totals and percentages are
    then calculated on the filtered rows only (the denominator follows the
    filter).

    Args:
        month: "YYYY-MM", e.g. "2026-10".
        category: Any known category, e.g. "food". Case and spaces are
            ignored. "other" exists for both kinds, so it keeps both.

    Returns:
        A new DataFrame with the matching rows (possibly empty).

    Raises:
        ValidationError: If the month is malformed or the category unknown.
    """
    month_key, wanted = check_filters(month, category)
    keep = pd.Series(True, index=transactions.index)
    if month_key is not None:
        keep = keep & (transactions["month"] == month_key)
    if wanted is not None:
        keep = keep & (transactions["category"] == wanted)
    return transactions.loc[keep].copy()


def totals_by(transactions: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Count, income, expenses and balance for each group of the given keys.

    keys always starts with "currency", so different currencies are never
    added together. Used by overview() and monthly_summary().
    """
    summary = transactions.groupby(keys, as_index=False).agg(
        transactions=("id", "count"),
        income=("income", "sum"),
        expenses=("expense", "sum"),
    )
    summary["balance"] = summary["income"] - summary["expenses"]
    summary = summary.sort_values(keys).reset_index(drop=True)
    return round_money(summary, ["income", "expenses", "balance"])


def overview(transactions: pd.DataFrame) -> pd.DataFrame:
    """Number of transactions, total income, total expenses and balance per currency.

    Returns:
        One row per currency, sorted by currency code, with the columns
        currency, transactions, income, expenses, balance.
        An empty input gives an empty table with the same columns.
    """
    return totals_by(transactions, ["currency"])


def monthly_summary(transactions: pd.DataFrame) -> pd.DataFrame:
    """Income, expenses and balance for each currency and year-month.

    "month" is the year-month period built in dataset.prepare() ("2026-09"),
    so the same month of two different years is never merged.

    Returns:
        One row per (currency, month), sorted by currency and then by month,
        with the columns currency, month, transactions, income, expenses,
        balance. Months without transactions do not appear.
    """
    return totals_by(transactions, ["currency", "month"])


def expense_ranking(transactions: pd.DataFrame) -> pd.DataFrame:
    """Total spending per category, from highest to lowest, for each currency.

    Only expenses are used. Categories with the same total are ordered by
    name, so the order is always the same (in the sample, entertainment and
    transport both total 85.00 EUR).

    Returns:
        Columns currency, category, transactions, total_expenses; sorted by
        currency, then total_expenses (highest first), then category.
        No expenses gives an empty table with the same columns.
    """
    expenses = transactions.loc[transactions["kind"] == "expense"]
    ranking = expenses.groupby(["currency", "category"], as_index=False).agg(
        transactions=("id", "count"),
        total_expenses=("amount", "sum"),
    )
    ranking = ranking.sort_values(
        ["currency", "total_expenses", "category"], ascending=[True, False, True]
    ).reset_index(drop=True)
    return round_money(ranking, ["total_expenses"])


def category_share(transactions: pd.DataFrame) -> pd.DataFrame:
    """Each category's percentage of the total expenses, per currency.

    Denominator: the total expenses of the same currency, in the same
    transactions (so after any filter). It is returned in the column
    currency_total_expenses, so every percentage states what it is a share of.

    The currencies are handled one at a time, like in class: filter the
    currency first, then compute the whole, then each part / whole.

    Zero denominator: a currency with income but no expenses gets one row
    with category "(no expenses)" and share_pct missing (NaN), which reports
    show as "N/A". Nothing is ever divided by zero.

    Returns:
        The expense ranking plus currency_total_expenses and share_pct
        (rounded to 2 decimals), in the same order as expense_ranking().
    """
    ranking = expense_ranking(transactions)
    pieces = []
    for currency in sorted(set(transactions["currency"])):
        part = ranking.loc[ranking["currency"] == currency].copy()
        whole = round(part["total_expenses"].sum(), MONEY_DECIMALS)
        if whole == 0:
            part = pd.DataFrame(
                {
                    "currency": [currency],
                    "category": [NO_EXPENSES],
                    "transactions": [0],
                    "total_expenses": [0.0],
                }
            )
            part["share_pct"] = float("nan")  # N/A: no division by zero
        else:
            part["share_pct"] = (100 * part["total_expenses"] / whole).round(MONEY_DECIMALS)
        part["currency_total_expenses"] = whole
        pieces.append(part)

    if not pieces:  # no transactions at all
        return pd.DataFrame(columns=SHARE_COLUMNS)
    return pd.concat(pieces, ignore_index=True)[SHARE_COLUMNS]


def round_money(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Round the given money columns to 2 decimals (on a copy)."""
    rounded = table.copy()
    for column in columns:
        rounded[column] = rounded[column].round(MONEY_DECIMALS)
    return rounded
