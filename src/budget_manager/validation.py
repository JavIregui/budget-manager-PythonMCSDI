"""Boundary checks with clear, actionable error messages.

All the input rules live in this module. Each field has two functions:

* <field>_error(raw) returns an error message, or None if the text is valid;
* parse_<field>(raw) converts valid text to its Python type, or raises
  ValidationError.

build_transaction() is the only way the program creates a Transaction. It
checks every field first, reports all the problems together, and only then
converts the values.

Normalisation policy (documented, never silent guessing):
    * spaces around every field are removed;
    * kind, category and currency ignore upper/lower case (Food -> food);
    * anything ambiguous, such as 18,50 or 04/09/2026, is rejected.
"""

from datetime import date
from decimal import Decimal

from budget_manager.models import CATEGORIES, CURRENCIES, FIELDNAMES, KINDS, Transaction

# Money uses Decimal, not float: Decimal("0.10") + Decimal("0.20") is exactly 0.30.
MAX_AMOUNT = Decimal("1000000.00")
DIGITS = "0123456789"


class ValidationError(ValueError):
    """Input that breaks the transaction rules.

    Attributes:
        errors: One human-readable message per problem found.
    """

    def __init__(self, errors: str | list[str]) -> None:
        if isinstance(errors, str):
            errors = [errors]
        self.errors = errors
        super().__init__("; ".join(errors))


def _only_digits(text: str) -> bool:
    """True if text is not empty and every character is 0-9."""
    return text != "" and all(char in DIGITS for char in text)


def _raise_if_error(message: str | None) -> None:
    if message is not None:
        raise ValidationError(message)


# --------------------------------------------------------------------------
# id
# --------------------------------------------------------------------------


def id_error(raw: str) -> str | None:
    """An id is a T followed by at least three digits, e.g. T001."""
    text = raw.strip().upper()
    if len(text) >= 4 and text[0] == "T" and _only_digits(text[1:]):
        return None
    return f"id must look like T001 (got '{raw}')"


def parse_id(raw: str) -> str:
    _raise_if_error(id_error(raw))
    return raw.strip().upper()


# --------------------------------------------------------------------------
# date
# --------------------------------------------------------------------------


def date_error(raw: str) -> str | None:
    """A date must use the strict ISO format YYYY-MM-DD and exist."""
    text = raw.strip()
    looks_iso = len(text) == 10 and text[4] == "-" and text[7] == "-"
    if not looks_iso or not _only_digits(text.replace("-", "")):
        return f"date must use ISO format YYYY-MM-DD (got '{raw}')"
    try:
        date.fromisoformat(text)
    except ValueError:
        return f"date '{raw}' does not exist in the calendar"
    return None


def parse_date(raw: str) -> date:
    _raise_if_error(date_error(raw))
    return date.fromisoformat(raw.strip())


def parse_month(raw: str) -> tuple[int, int]:
    """Convert YYYY-MM to a (year, month) tuple."""
    first_day_text = raw.strip() + "-01"
    if date_error(first_day_text) is not None:
        raise ValidationError(f"month must use format YYYY-MM (got '{raw}')")
    first_day = date.fromisoformat(first_day_text)
    return first_day.year, first_day.month


# --------------------------------------------------------------------------
# kind and category
# --------------------------------------------------------------------------


def kind_error(raw: str) -> str | None:
    if raw.strip().lower() in KINDS:
        return None
    return f"kind must be {' | '.join(KINDS)} (got '{raw}')"


def parse_kind(raw: str) -> str:
    _raise_if_error(kind_error(raw))
    return raw.strip().lower()


def category_error(raw: str, kind_raw: str) -> str | None:
    """The category must belong to the vocabulary of its kind.

    Policy: unknown categories are rejected. They are never changed to
    "other" automatically; the user must choose "other" on purpose.
    """
    kind = kind_raw.strip().lower()
    if kind not in KINDS:
        return None  # the kind error is already reported
    allowed = CATEGORIES[kind]
    if raw.strip().lower() in allowed:
        return None
    return f"category '{raw}' is not valid for {kind}; choose one of: {', '.join(sorted(allowed))}"


def parse_category(raw: str, kind: str) -> str:
    _raise_if_error(category_error(raw, kind))
    return raw.strip().lower()


# --------------------------------------------------------------------------
# amount
# --------------------------------------------------------------------------


def amount_error(raw: str) -> str | None:
    """An amount is a number > 0 and <= 1,000,000 with up to 2 decimals."""
    text = raw.strip()
    if text == "":
        return "amount is required"
    if text.startswith("-"):
        return f"amount must be > 0 (got '{raw}'); use kind to mark expenses"
    whole, dot, decimals = text.partition(".")
    if not _only_digits(whole) or (dot and not _only_digits(decimals)):
        return f"amount must be a number with a dot as decimal separator, e.g. 18.50 (got '{raw}')"
    if len(decimals) > 2:
        return f"amount must have at most 2 decimals (got '{raw}')"
    amount = Decimal(text)
    if amount <= 0:
        return f"amount must be > 0 (got '{raw}')"
    if amount > MAX_AMOUNT:
        return f"amount must be <= {MAX_AMOUNT} (got '{raw}')"
    return None


def parse_amount(raw: str) -> Decimal:
    _raise_if_error(amount_error(raw))
    return Decimal(raw.strip())


# --------------------------------------------------------------------------
# currency
# --------------------------------------------------------------------------


def currency_error(raw: str) -> str | None:
    if raw.strip().upper() in CURRENCIES:
        return None
    return f"currency must be one of {', '.join(sorted(CURRENCIES))} (got '{raw}')"


def parse_currency(raw: str) -> str:
    _raise_if_error(currency_error(raw))
    return raw.strip().upper()


# --------------------------------------------------------------------------
# Whole records
# --------------------------------------------------------------------------


def check_header(fieldnames: list[str]) -> None:
    """Make sure a CSV header has exactly the schema's columns."""
    found = [name.strip() for name in fieldnames]
    missing = [name for name in FIELDNAMES if name not in found]
    unexpected = [name for name in found if name not in FIELDNAMES]
    problems = []
    if missing:
        problems.append(f"missing column(s): {', '.join(missing)}")
    if unexpected:
        problems.append(f"unexpected column(s): {', '.join(unexpected)}")
    if problems:
        expected = ",".join(FIELDNAMES)
        raise ValidationError(f"header has {'; '.join(problems)} (expected: {expected})")


def transaction_errors(
    id_text: str,
    date_text: str,
    kind_text: str,
    category_text: str,
    amount_text: str,
    currency_text: str,
) -> list[str]:
    """Check every field of one transaction and return all the problems found.

    Returns:
        One message per invalid field; an empty list if the record is valid.
    """
    problems = [
        id_error(id_text),
        date_error(date_text),
        kind_error(kind_text),
        category_error(category_text, kind_text),
        amount_error(amount_text),
        currency_error(currency_text),
    ]
    return [message for message in problems if message is not None]


def build_transaction(
    id_text: str,
    date_text: str,
    kind_text: str,
    category_text: str,
    amount_text: str,
    currency_text: str,
) -> Transaction:
    """Create a Transaction from raw text, reporting every invalid field.

    Raises:
        ValidationError: With one message per invalid field.
    """
    errors = transaction_errors(
        id_text, date_text, kind_text, category_text, amount_text, currency_text
    )
    if errors:
        raise ValidationError(errors)

    return Transaction(
        id=parse_id(id_text),
        date=parse_date(date_text),
        kind=parse_kind(kind_text),
        category=parse_category(category_text, kind_text),
        amount=parse_amount(amount_text),
        currency=parse_currency(currency_text),
    )


def transaction_from_row(row: dict[str, str]) -> Transaction:
    """Create a Transaction from one CSV row (a dict of column -> text)."""
    id_text, date_text, kind_text, category_text, amount_text, currency_text = [
        row.get(name) or "" for name in FIELDNAMES
    ]
    return build_transaction(
        id_text, date_text, kind_text, category_text, amount_text, currency_text
    )
