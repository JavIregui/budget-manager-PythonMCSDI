"""Persistence: load, save, import and back up transaction files.

There are two ways of reading, on purpose:

* load_ledger() reads the program's own data file. Only this program writes
  that file, so a bad row means the file is corrupted: loading stops with a
  StorageError instead of continuing with partial data.
* import_csv() reads an external file that a person may have typed. Valid
  rows are kept and every invalid row is reported as "Row N: ...".

Saving is safe: write a temporary file, flush it, then replace the real file.
The file on disk is always the complete old state or the complete new state,
never a half-written mix.
"""

import csv
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from budget_manager.models import FIELDNAMES, Transaction
from budget_manager.validation import ValidationError, check_header, transaction_from_row

logger = logging.getLogger(__name__)

ENCODING = "utf-8"


class StorageError(Exception):
    """The data file cannot be read or written safely."""


@dataclass(frozen=True)
class ImportResult:
    """What was found when reading a CSV file."""

    transactions: list[Transaction]
    errors: list[str]

    @property
    def ok(self) -> bool:
        """True when every row was valid."""
        return len(self.errors) == 0


def read_rows(path: Path) -> ImportResult:
    """Read a CSV file row by row, keeping valid transactions and collecting errors.

    Row numbers match what a spreadsheet shows: the header is row 1, so the
    first transaction is row 2.

    Raises:
        StorageError: If the file is missing, unreadable or has a bad header.
    """
    transactions = []
    errors = []
    first_row_of_id = {}
    try:
        with path.open("r", encoding=ENCODING, newline="") as file:
            reader = csv.DictReader(file)
            try:
                check_header(list(reader.fieldnames or []))
            except ValidationError as error:
                raise StorageError(f"{path}: {error}") from None

            for row_number, row in enumerate(reader, start=2):
                if None in row:  # DictReader stores extra cells under the key None
                    errors.append(f"Row {row_number}: too many values")
                    continue
                if all((value or "").strip() == "" for value in row.values()):
                    continue  # blank lines are allowed
                try:
                    tx = transaction_from_row(row)
                except ValidationError as error:
                    for message in error.errors:
                        errors.append(f"Row {row_number}: {message}")
                    continue
                if tx.id in first_row_of_id:
                    errors.append(
                        f"Row {row_number}: duplicate id {tx.id} "
                        f"(first used in row {first_row_of_id[tx.id]})"
                    )
                    continue
                first_row_of_id[tx.id] = row_number
                transactions.append(tx)
    except FileNotFoundError:
        raise StorageError(f"file not found: {path}") from None
    except UnicodeDecodeError:
        raise StorageError(f"{path} is not valid UTF-8 text") from None
    except OSError as error:
        raise StorageError(f"cannot read {path}: {error.strerror}") from None

    return ImportResult(transactions=transactions, errors=errors)


def import_csv(path: Path) -> ImportResult:
    """Read an external CSV file, keeping valid rows and reporting invalid ones."""
    result = read_rows(path)
    logger.info(
        "Read %s: %d valid row(s), %d error(s)", path, len(result.transactions), len(result.errors)
    )
    return result


def load_ledger(path: Path) -> list[Transaction]:
    """Load the program's data file. If the file does not exist yet, the ledger is empty.

    Raises:
        StorageError: If the file exists but contains any invalid row.
    """
    if not path.exists():
        logger.debug("No data file at %s yet; starting with an empty ledger", path)
        return []
    result = read_rows(path)
    if not result.ok:
        details = "\n  ".join(result.errors)
        raise StorageError(
            f"data file {path} is corrupted; fix it or restore a backup:\n  {details}"
        )
    logger.debug("Loaded %d transaction(s) from %s", len(result.transactions), path)
    return result.transactions


def save_ledger(path: Path, transactions: list[Transaction]) -> None:
    """Save all transactions (ordered by id) safely to path.

    Raises:
        StorageError: If the file cannot be written. The previous file is kept.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(path.name + ".tmp")
    ordered = sorted(transactions, key=lambda tx: tx.number)
    try:
        with temp_path.open("w", encoding=ENCODING, newline="") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
            writer.writeheader()
            for tx in ordered:
                writer.writerow(tx.to_dict())
            file.flush()
        temp_path.replace(path)  # atomic on most operating systems
    except OSError as error:
        if temp_path.is_file():  # remove the half-written temporary file
            temp_path.unlink()
        raise StorageError(f"cannot write {path}: {error.strerror}") from None
    logger.info("Saved %d transaction(s) to %s", len(ordered), path)


def backup_ledger(path: Path) -> Path:
    """Copy the data file to backups/<name>-YYYYMMDD-HHMMSS.csv and check the copy.

    Returns:
        The path of the new backup file.

    Raises:
        StorageError: If there is nothing to back up or the copy is wrong.
    """
    if not path.exists():
        raise StorageError(f"nothing to back up: {path} does not exist")
    backup_dir = path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup_path = backup_dir / f"{path.stem}-{stamp}{path.suffix}"

    content = path.read_text(encoding=ENCODING)
    backup_path.write_text(content, encoding=ENCODING)
    if backup_path.read_text(encoding=ENCODING) != content:  # verify after copying
        raise StorageError(f"backup {backup_path} does not match {path}")

    logger.info("Backed up %s to %s", path, backup_path)
    return backup_path
