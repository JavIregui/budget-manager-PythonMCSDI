"""Budget logic: add, filter, summarise, undo.

Every function here is pure: it receives transactions and returns new values.
No input(), no print(), no files. That keeps the rules testable on their own,
and the CLI and storage layers can change without touching them.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from budget_manager.models import DEFAULT_CURRENCY, INCOME, Transaction
from budget_manager.validation import ValidationError, build_transaction, parse_kind, parse_month

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class CurrencySummary:
    """Totals for one currency. Amounts in different currencies are never added."""

    currency: str
    income: Decimal
    expenses: Decimal
    count: int
    expenses_by_category: dict[str, Decimal] = field(default_factory=dict)
    income_by_category: dict[str, Decimal] = field(default_factory=dict)

    @property
    def balance(self) -> Decimal:
        """Income minus expenses."""
        return self.income - self.expenses


def next_id(transactions: list[Transaction]) -> str:
    """Return the id after the highest one (T001 for an empty ledger)."""
    highest = max([tx.number for tx in transactions], default=0)
    return f"T{highest + 1:03d}"


def add_transaction(
    transactions: list[Transaction],
    date_text: str,
    kind_text: str,
    category_text: str,
    amount_text: str,
    currency_text: str = DEFAULT_CURRENCY,
) -> tuple[list[Transaction], Transaction]:
    """Validate the user's text and add a new transaction.

    Args:
        transactions: The current ledger (it is not modified).
        date_text: ISO date, e.g. "2026-09-04".
        kind_text: "expense" or "income".
        category_text: A category that is valid for that kind.
        amount_text: Positive amount, e.g. "18.50".
        currency_text: Supported ISO code; EUR by default.

    Returns:
        A tuple (new_ledger, created_transaction).

    Raises:
        ValidationError: With one message per invalid field.
    """
    created = build_transaction(
        next_id(transactions), date_text, kind_text, category_text, amount_text, currency_text
    )
    return transactions + [created], created


def merge_imported(
    existing: list[Transaction], incoming: list[Transaction]
) -> tuple[list[Transaction], list[str]]:
    """Add imported transactions, skipping ids that are already in the ledger.

    Policy: a repeated id means the row was probably imported before, so it
    is skipped and reported. It is never renumbered or overwritten.

    Returns:
        A tuple (new_ledger, messages_for_skipped_rows).
    """
    known_ids = {tx.id for tx in existing}
    accepted = []
    skipped = []
    for tx in incoming:
        if tx.id in known_ids:
            skipped.append(f"{tx.id}: id already exists in the ledger, skipped")
        else:
            known_ids.add(tx.id)
            accepted.append(tx)
    return existing + accepted, skipped


def filter_transactions(
    transactions: list[Transaction],
    kind: str | None = None,
    category: str | None = None,
    month: str | None = None,
    start: date | None = None,
    end: date | None = None,
) -> list[Transaction]:
    """Return the transactions that match every given filter, sorted by date and id.

    Args:
        kind: "expense" or "income".
        category: Exact category name.
        month: "YYYY-MM".
        start: First date included.
        end: Last date included.

    Raises:
        ValidationError: If kind or month is malformed, or start is after end.
    """
    wanted_kind = parse_kind(kind) if kind else None
    wanted_category = category.strip().lower() if category else None
    wanted_month = parse_month(month) if month else None
    if start and end and start > end:
        raise ValidationError(f"start date {start} is after end date {end}")

    selected = [
        tx
        for tx in transactions
        if (wanted_kind is None or tx.kind == wanted_kind)
        and (wanted_category is None or tx.category == wanted_category)
        and (wanted_month is None or (tx.date.year, tx.date.month) == wanted_month)
        and (start is None or tx.date >= start)
        and (end is None or tx.date <= end)
    ]
    return sorted(selected, key=lambda tx: (tx.date, tx.number))


def summarize(transactions: list[Transaction]) -> list[CurrencySummary]:
    """Add up income, expenses and category totals for each currency.

    Returns:
        One CurrencySummary per currency, sorted by currency code.
        An empty ledger returns an empty list.
    """
    by_currency: dict[str, list[Transaction]] = {}
    for tx in transactions:
        if tx.currency not in by_currency:
            by_currency[tx.currency] = []
        by_currency[tx.currency].append(tx)

    return [summarize_currency(code, by_currency[code]) for code in sorted(by_currency)]


def summarize_currency(currency: str, transactions: list[Transaction]) -> CurrencySummary:
    """Build the summary for transactions that all use the same currency."""
    expenses: dict[str, Decimal] = {}
    income: dict[str, Decimal] = {}
    for tx in transactions:
        totals = income if tx.kind == INCOME else expenses
        totals[tx.category] = totals.get(tx.category, ZERO) + tx.amount

    return CurrencySummary(
        currency=currency,
        income=sum(income.values(), ZERO),
        expenses=sum(expenses.values(), ZERO),
        count=len(transactions),
        expenses_by_category=sort_by_total(expenses),
        income_by_category=sort_by_total(income),
    )


def sort_by_total(totals: dict[str, Decimal]) -> dict[str, Decimal]:
    """Order the categories from the largest total to the smallest."""
    ordered = sorted(totals.items(), key=lambda item: item[1], reverse=True)
    return dict(ordered)


def undo_last(transactions: list[Transaction]) -> tuple[list[Transaction], Transaction]:
    """Remove the transaction that was added last (the one with the highest id).

    "Last" means last *added*, not latest *date*: an entry with an old date
    added a minute ago is still the one the user expects to undo.

    Raises:
        ValidationError: If the ledger is empty.
    """
    if not transactions:
        raise ValidationError("nothing to undo: the ledger is empty")
    last = max(transactions, key=lambda tx: tx.number)
    remaining = [tx for tx in transactions if tx.id != last.id]
    return remaining, last
