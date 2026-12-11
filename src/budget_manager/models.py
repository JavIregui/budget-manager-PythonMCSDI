"""Transaction schema: the record structure every layer depends on.

This module only describes the data: the field names, the allowed values and
the Transaction record. The rules that check raw input live in validation.py.
Every Transaction in the program is created by validation.build_transaction(),
so no unchecked record can enter the ledger.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

# Allowed kinds (a tuple, because this list never changes).
EXPENSE = "expense"
INCOME = "income"
KINDS = (EXPENSE, INCOME)

# Controlled vocabulary: each kind has its own set of categories, so an
# *income* of category *food* is rejected.
CATEGORIES = {
    EXPENSE: {
        "food",
        "transport",
        "housing",
        "utilities",
        "health",
        "entertainment",
        "shopping",
        "other",
    },
    INCOME: {"salary", "gift", "investment", "other"},
}

# ISO currency codes supported in this release. Totals never mix currencies.
CURRENCIES = {"EUR", "USD", "GBP"}
DEFAULT_CURRENCY = "EUR"

# Column order in the CSV file. Every field is always present.
FIELDNAMES = ["id", "date", "kind", "category", "amount", "currency"]


@dataclass(frozen=True)
class Transaction:
    """One validated money movement.

    frozen=True makes the record immutable: once it has passed validation,
    nobody can change it by accident.
    """

    id: str
    date: date
    kind: str
    category: str
    amount: Decimal
    currency: str

    @property
    def number(self) -> int:
        """Numeric part of the id (T012 -> 12), used to order transactions."""
        return int(self.id[1:])

    @property
    def signed_amount(self) -> Decimal:
        """Positive for income, negative for expenses."""
        if self.kind == INCOME:
            return self.amount
        return -self.amount

    def to_dict(self) -> dict[str, str]:
        """Convert to the text-only dictionary that is written to the CSV file."""
        return {
            "id": self.id,
            "date": self.date.isoformat(),
            "kind": self.kind,
            "category": self.category,
            "amount": f"{self.amount:.2f}",
            "currency": self.currency,
        }
