"""Load a transactions CSV into a pandas DataFrame and check its quality.

This is the data-quality layer of Practice 2. It only *reads* the input file:
the original file is never changed, cleaned or overwritten.

Policy: every cell is read as text. pandas does not convert anything on its
own (for example "T001" stays text and "18,50" is not turned into a number),
so the validation rules decide what is valid, not pandas' guesses.
"""

from pathlib import Path

import pandas as pd

from budget_manager.models import FIELDNAMES
from budget_manager.validation import ValidationError, check_header, transaction_errors

ENCODING = "utf-8"


class DataError(Exception):
    """The file cannot be analysed: it is missing, empty or malformed."""


def check_columns(path: Path, columns: list[str]) -> None:
    """Make sure the file has exactly the six schema columns.

    The rule is the same one Practice 1 uses for imports (check_header in
    validation.py), so both practices accept the same files. Spaces around a
    column name are allowed (" amount" counts as "amount").

    Raises:
        DataError: Naming every missing column and every unexpected one.
    """
    try:
        check_header(columns)
    except ValidationError as error:
        raise DataError(f"{path}: {error}") from None


def load_csv(path: Path) -> pd.DataFrame:
    """Read a transactions CSV file as text, without changing the file.

    The result has one row per transaction plus a "row" column with the row
    number a spreadsheet would show (the header is row 1, so the first
    transaction is row 2). pandas skips blank lines, so after a blank line
    the row numbers are one lower than in the file (a known limitation).

    Raises:
        DataError: If the file is missing, unreadable, empty, malformed, or
            does not have exactly the six schema columns.
    """
    try:
        df = pd.read_csv(
            path,
            sep=",",
            encoding=ENCODING,
            dtype=str,  # read every cell as text: nothing is converted silently
            keep_default_na=False,  # an empty cell stays "" instead of NaN
        )
    except FileNotFoundError:
        raise DataError(f"file not found: {path}") from None
    except IsADirectoryError:
        raise DataError(f"{path} is a folder, not a CSV file") from None
    except pd.errors.EmptyDataError:
        raise DataError(f"{path} is empty: it has no header and no transactions") from None
    except pd.errors.ParserError as error:
        raise DataError(f"{path} is not a valid CSV file: {error}") from None
    except UnicodeDecodeError:
        raise DataError(f"{path} is not valid UTF-8 text") from None
    except OSError as error:
        raise DataError(f"cannot read {path}: {error.strerror}") from None

    check_columns(path, list(df.columns))
    df.columns = [name.strip() for name in df.columns]

    # The index should be 0, 1, 2, ... If the first transaction has more
    # values than the header, pandas does not raise an error: it uses the
    # first column (the ids) as the index and moves every other value one
    # column to the left. We refuse the file instead of analysing wrong data.
    if list(df.index) != list(range(len(df))):
        raise DataError(f"{path}: row 2 has more values than the header")

    df["row"] = df.index + 2  # header = row 1

    if len(df) == 0:
        raise DataError(f"{path} has a header but no transactions")
    return df


def row_reasons(df: pd.DataFrame) -> pd.Series:
    """Explain why each row is invalid, using the Practice 1 rules.

    Every row is checked with transaction_errors() from validation.py, so the
    rules and messages are exactly the same as in the add and import commands.

    Returns:
        A text Series aligned with df: "" for a valid row, otherwise every
        problem of that row joined with "; ".
    """
    reasons = []
    for id_text, date_text, kind_text, category_text, amount_text, currency_text in zip(
        df["id"], df["date"], df["kind"], df["category"], df["amount"], df["currency"]
    ):
        errors = transaction_errors(
            id_text, date_text, kind_text, category_text, amount_text, currency_text
        )
        reasons.append("; ".join(errors))
    return pd.Series(reasons, index=df.index, dtype=str)


def duplicate_reasons(df: pd.DataFrame) -> pd.Series:
    """Find the rows whose id is used more than once.

    Policy: when two rows share an id we cannot know which one is right, so
    *every* row with that id is rejected and reported. No row is chosen in
    silence. Ids are compared the way validation stores them (spaces removed,
    upper case), so "t003" and "T003" count as the same id. Empty ids are not
    reported here: their own error ("id must look like T001") already is.

    Returns:
        A text Series aligned with df: "" when the id is unique, otherwise a
        message such as "duplicate id T003 (rows 4, 30)".
    """
    ids = df["id"].str.strip().str.upper()
    is_duplicate = ids.duplicated(keep=False) & (ids != "")

    reasons = pd.Series("", index=df.index, dtype=str)
    for repeated_id in sorted(set(ids.loc[is_duplicate])):
        same_id = ids == repeated_id
        rows = ", ".join(str(number) for number in df.loc[same_id, "row"])
        reasons.loc[same_id] = f"duplicate id {repeated_id} (rows {rows})"
    return reasons


def join_reasons(first: pd.Series, second: pd.Series) -> pd.Series:
    """Combine two Series of reasons row by row, separated by "; "."""
    joined = first + second  # at most one of them has text in most rows
    both = (first != "") & (second != "")
    joined.loc[both] = first.loc[both] + "; " + second.loc[both]
    return joined


def split_rows(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separate the valid rows from the invalid ones.

    A row is invalid if it breaks a field rule (row_reasons) or if its id is
    duplicated (duplicate_reasons). Nothing is corrected or deleted: each
    invalid row is kept, with its row number, its original values and the
    reason it was rejected. The input DataFrame is not modified.

    Returns:
        A tuple (valid, invalid):
        * valid: the rows that pass every rule (columns "row" + the six fields);
        * invalid: columns "row", the six fields as written, and "reason".
    """
    checked = df.copy()
    checked["reason"] = join_reasons(row_reasons(checked), duplicate_reasons(checked))
    is_valid = checked["reason"] == ""

    valid = checked.loc[is_valid, ["row"] + FIELDNAMES].reset_index(drop=True)
    invalid = checked.loc[~is_valid, ["row"] + FIELDNAMES + ["reason"]].reset_index(drop=True)
    return valid, invalid


def prepare(valid: pd.DataFrame) -> pd.DataFrame:
    """Convert the valid rows to proper types and add the derived columns.

    Only rows that passed validation reach this function, so every value can
    be converted without errors. The normalisation is the one documented in
    Practice 1: spaces are removed, kind and category become lower case, id
    and currency upper case. Nothing ambiguous is guessed.

    Derived columns:
        month:   "YYYY-MM" period of the date, so September 2026 and
                 September 2027 are different months.
        income:  the amount if the row is income, otherwise 0.
        expense: the amount if the row is an expense, otherwise 0.

    Returns:
        A new DataFrame; the one passed in is not modified.
    """
    df = valid.copy()
    df["id"] = df["id"].str.strip().str.upper()
    df["date"] = pd.to_datetime(df["date"].str.strip(), format="%Y-%m-%d")
    df["kind"] = df["kind"].str.strip().str.lower()
    df["category"] = df["category"].str.strip().str.lower()
    df["amount"] = df["amount"].str.strip().astype(float)
    df["currency"] = df["currency"].str.strip().str.upper()

    df["month"] = df["date"].dt.to_period("M").astype(str)
    df["income"] = df["amount"] * (df["kind"] == "income").astype(int)
    df["expense"] = df["amount"] * (df["kind"] == "expense").astype(int)
    return df


def load_and_validate(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load a CSV file, check it, and return the data ready for analysis.

    Steps: load_csv (file and columns) -> split_rows (field rules and
    duplicate ids) -> prepare (types and derived columns).

    Returns:
        A tuple (transactions, invalid):
        * transactions: the valid rows, typed, with month/income/expense;
        * invalid: the rejected rows with their row number and reason.
        transactions can be empty if every row is invalid.

    Raises:
        DataError: If the file is missing, empty or has the wrong columns.
    """
    valid, invalid = split_rows(load_csv(path))
    return prepare(valid), invalid
