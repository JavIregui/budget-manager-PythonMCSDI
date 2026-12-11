"""Files: save/load round trip, corrupted files, safe writes, backups."""

import pytest

from budget_manager import storage
from budget_manager.storage import StorageError

HEADER = "id,date,kind,category,amount,currency\n"


def test_save_then_load_gives_back_the_same_transactions(ledger, data_file):
    storage.save_ledger(data_file, ledger)
    assert storage.load_ledger(data_file) == ledger


def test_saved_file_has_header_and_two_decimal_amounts(ledger, data_file):
    storage.save_ledger(data_file, ledger)
    lines = data_file.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "id,date,kind,category,amount,currency"
    assert lines[1] == "T001,2026-09-01,income,salary,2400.00,EUR"


def test_missing_data_file_means_an_empty_ledger(data_file):
    assert storage.load_ledger(data_file) == []


def test_corrupted_data_file_is_refused(data_file):
    data_file.write_text(HEADER + "T001,2026-09-01,expense,food,-1,EUR\n", encoding="utf-8")
    with pytest.raises(StorageError) as error_info:
        storage.load_ledger(data_file)
    assert "Row 2: amount must be > 0" in str(error_info.value)


def test_save_leaves_no_temporary_file(ledger, data_file):
    storage.save_ledger(data_file, ledger)
    names = [path.name for path in data_file.parent.iterdir()]
    assert names == ["transactions.csv"]


def test_failed_save_keeps_the_previous_file(ledger, data_file):
    storage.save_ledger(data_file, ledger)
    before = data_file.read_text(encoding="utf-8")
    # A folder with the temporary file's name makes the next write fail.
    (data_file.parent / "transactions.csv.tmp").mkdir()
    with pytest.raises(StorageError):
        storage.save_ledger(data_file, ledger[:1])
    assert data_file.read_text(encoding="utf-8") == before


def test_valid_sample_has_24_valid_rows_and_no_errors(valid_csv):
    result = storage.import_csv(valid_csv)
    assert len(result.transactions) == 24
    assert result.errors == []


def test_invalid_sample_has_17_valid_and_15_invalid_rows(invalid_csv):
    result = storage.import_csv(invalid_csv)
    assert len(result.transactions) == 17
    assert len(result.errors) == 15
    assert "Row 19: amount must be > 0 (got '-12.00'); use kind to mark expenses" in result.errors
    assert "Row 30: duplicate id T003 (first used in row 4)" in result.errors


def test_import_reports_a_bad_header(tmp_path):
    bad_file = tmp_path / "bad.csv"
    bad_file.write_text("id,date,amount\nT001,2026-09-01,10\n", encoding="utf-8")
    with pytest.raises(StorageError) as error_info:
        storage.import_csv(bad_file)
    assert "missing column" in str(error_info.value)


def test_import_reports_extra_cells_and_skips_blank_lines(tmp_path):
    csv_file = tmp_path / "extra.csv"
    csv_file.write_text(
        HEADER
        + "T001,2026-09-01,expense,food,1.00,EUR,surprise\n"
        + "\n"
        + "T002,2026-09-01,expense,food,2.00,EUR\n",
        encoding="utf-8",
    )
    result = storage.import_csv(csv_file)
    assert result.errors == ["Row 2: too many values"]
    assert [tx.id for tx in result.transactions] == ["T002"]


def test_import_of_a_missing_file(tmp_path):
    with pytest.raises(StorageError):
        storage.import_csv(tmp_path / "nope.csv")


def test_backup_is_an_exact_copy(ledger, data_file):
    storage.save_ledger(data_file, ledger)
    backup_path = storage.backup_ledger(data_file)
    assert backup_path.parent.name == "backups"
    assert backup_path.read_text(encoding="utf-8") == data_file.read_text(encoding="utf-8")
