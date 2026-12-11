"""Loading and checking a transactions CSV with pandas (dataset.py)."""

import pytest

from budget_manager.dataset import DataError, load_and_validate, load_csv, split_rows

HEADER = "id,date,kind,category,amount,currency\n"


def rows_of(table):
    """Each row of a table as a list of values, e.g. ["EUR", 20, 7250.0, ...]."""
    return [list(table.loc[index]) for index in table.index]


# --------------------------------------------------------------------------
# load_csv: reading the file
# --------------------------------------------------------------------------


def test_load_reads_every_cell_as_text_and_adds_row_numbers(valid_csv):
    df = load_csv(valid_csv)
    assert df.shape == (24, 7)  # 24 transactions, 6 columns + "row"
    assert df.loc[0, "id"] == "T001"
    assert df.loc[0, "amount"] == "2400.00"  # text, not 2400.0
    assert list(df["row"].head(3)) == [2, 3, 4]


def test_load_keeps_ambiguous_values_as_they_are(invalid_csv):
    df = load_csv(invalid_csv)
    assert df.shape == (32, 7)
    assert df.loc[df["id"] == "T025", "amount"].iloc[0] == "18,50"  # not changed to 18.5
    assert df.loc[df["id"] == "T027", "amount"].iloc[0] == ""  # empty cell, not NaN


def test_load_missing_file_gives_a_clear_message(tmp_path):
    with pytest.raises(DataError, match="file not found"):
        load_csv(tmp_path / "nope.csv")


def test_load_completely_empty_file_gives_a_clear_message(tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(DataError, match="is empty"):
        load_csv(empty)


def test_load_header_without_rows_gives_a_clear_message(tmp_path):
    header_only = tmp_path / "header.csv"
    header_only.write_text(HEADER, encoding="utf-8")
    with pytest.raises(DataError, match="has a header but no transactions"):
        load_csv(header_only)


def test_load_a_folder_gives_a_clear_message(tmp_path):
    with pytest.raises(DataError, match="is a folder, not a CSV file"):
        load_csv(tmp_path)


def test_load_a_file_that_is_not_utf8_gives_a_clear_message(tmp_path):
    latin1 = tmp_path / "latin1.csv"
    latin1.write_bytes((HEADER + "T001,2026-09-01,expense,food,1.00,EUR\n").encode() + b"\xff\n")
    with pytest.raises(DataError, match="is not valid UTF-8 text"):
        load_csv(latin1)


def test_load_skips_blank_lines_known_limitation_row_numbers_shift(tmp_path):
    csv_file = tmp_path / "blanks.csv"
    csv_file.write_text(
        HEADER
        + "T001,2026-09-01,expense,food,1.00,EUR\n"
        + "\n"
        + "T002,2026-09-02,expense,food,2.00,EUR\n",
        encoding="utf-8",
    )
    df = load_csv(csv_file)
    assert list(df["id"]) == ["T001", "T002"]
    # T002 is on line 4 of the file, but pandas skips the blank line, so it
    # is reported as row 3. Documented in the README known limitations.
    assert list(df["row"]) == [2, 3]


def test_load_rejects_a_first_row_with_too_many_values(tmp_path):
    csv_file = tmp_path / "extra.csv"
    csv_file.write_text(HEADER + "T001,2026-09-01,expense,food,1.00,EUR,surprise\n", "utf-8")
    with pytest.raises(DataError, match="row 2 has more values than the header"):
        load_csv(csv_file)


def test_load_rejects_a_later_row_with_too_many_values(tmp_path):
    csv_file = tmp_path / "extra.csv"
    csv_file.write_text(
        HEADER
        + "T001,2026-09-01,expense,food,1.00,EUR\n"
        + "T002,2026-09-01,expense,food,1.00,EUR,surprise\n",
        encoding="utf-8",
    )
    with pytest.raises(DataError, match="Expected 6 fields in line 3, saw 7"):
        load_csv(csv_file)


def test_load_does_not_change_the_original_file(invalid_csv):
    before = invalid_csv.read_bytes()
    load_csv(invalid_csv)
    assert invalid_csv.read_bytes() == before


# --------------------------------------------------------------------------
# check_columns: the six schema columns
# --------------------------------------------------------------------------


def test_missing_columns_are_named_in_the_error(tmp_path):
    csv_file = tmp_path / "no_currency.csv"
    csv_file.write_text("id,date,kind,category\nT001,2026-09-01,expense,food\n", encoding="utf-8")
    with pytest.raises(DataError) as error_info:
        load_csv(csv_file)
    message = str(error_info.value)
    assert "missing column(s): amount, currency" in message
    assert "expected: id,date,kind,category,amount,currency" in message


def test_unexpected_columns_are_named_in_the_error(tmp_path):
    csv_file = tmp_path / "extra_column.csv"
    csv_file.write_text(
        "id,date,kind,category,amount,currency,notes\n"
        "T001,2026-09-01,expense,food,1.00,EUR,lunch\n",
        encoding="utf-8",
    )
    with pytest.raises(DataError, match="unexpected column\\(s\\): notes"):
        load_csv(csv_file)


def test_header_only_with_missing_columns_reports_the_columns_first(tmp_path):
    csv_file = tmp_path / "header_only.csv"
    csv_file.write_text("id,date,amount\n", encoding="utf-8")
    with pytest.raises(DataError, match="missing column\\(s\\): kind, category, currency"):
        load_csv(csv_file)


def test_spaces_around_column_names_are_allowed(tmp_path):
    csv_file = tmp_path / "spaces.csv"
    csv_file.write_text(
        "id, date ,kind,category, amount,currency\nT001,2026-09-01,expense,food,1.00,EUR\n",
        encoding="utf-8",
    )
    df = load_csv(csv_file)
    assert list(df.columns) == ["id", "date", "kind", "category", "amount", "currency", "row"]


# --------------------------------------------------------------------------
# split_rows: valid and invalid rows, with a reason for each invalid one
# --------------------------------------------------------------------------


def reason_of(invalid, row_number):
    """The reason given for one row number of the invalid table."""
    return invalid.loc[invalid["row"] == row_number, "reason"].iloc[0]


def test_valid_sample_has_no_invalid_rows(valid_csv):
    valid, invalid = split_rows(load_csv(valid_csv))
    assert len(valid) == 24
    assert len(invalid) == 0


def test_invalid_sample_explains_each_invalid_row(invalid_csv):
    valid, invalid = split_rows(load_csv(invalid_csv))
    assert len(valid) == 16
    assert len(invalid) == 16
    assert list(invalid["row"]) == [4, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33]
    assert reason_of(invalid, 19) == (
        "amount must be > 0 (got '-12.00'); use kind to mark expenses"
    )
    assert reason_of(invalid, 22) == "date '2026-02-30' does not exist in the calendar"
    assert reason_of(invalid, 23) == "date must use ISO format YYYY-MM-DD (got '04/09/2026')"
    assert reason_of(invalid, 26) == (
        "amount must be a number with a dot as decimal separator, e.g. 18.50 (got '18,50')"
    )
    assert reason_of(invalid, 28) == "amount is required"


EXPECTED_INVALID_ROWS = {
    4: "duplicate id T003 (rows 4, 30)",
    19: "amount must be > 0 (got '-12.00'); use kind to mark expenses",
    20: "amount must be > 0 (got '0')",
    21: "category 'gym' is not valid for expense; choose one of: entertainment, food, "
    "health, housing, other, shopping, transport, utilities",
    22: "date '2026-02-30' does not exist in the calendar",
    23: "date must use ISO format YYYY-MM-DD (got '04/09/2026')",
    24: "kind must be expense | income (got 'refund')",
    25: "category 'food' is not valid for income; choose one of: gift, investment, other, salary",
    26: "amount must be a number with a dot as decimal separator, e.g. 18.50 (got '18,50')",
    27: "amount must have at most 2 decimals (got '12.345')",
    28: "amount is required",
    29: "currency must be one of EUR, GBP, USD (got 'BTC')",
    30: "duplicate id T003 (rows 4, 30)",
    31: "id must look like T001 (got 'X29')",
    32: "amount must be <= 1000000.00 (got '1000000.01')",
    33: "amount must be a number with a dot as decimal separator, e.g. 18.50 (got 'abc')",
}


def test_invalid_sample_gives_the_exact_reason_for_every_rejected_row(invalid_csv):
    _, invalid = split_rows(load_csv(invalid_csv))
    found = dict(zip(invalid["row"], invalid["reason"]))
    assert found == EXPECTED_INVALID_ROWS


def test_a_missing_value_is_reported_for_its_field(tmp_path):
    csv_file = tmp_path / "missing.csv"
    csv_file.write_text(HEADER + "T001,,expense,food,1.00,\n", encoding="utf-8")
    _, invalid = split_rows(load_csv(csv_file))
    assert reason_of(invalid, 2) == (
        "date must use ISO format YYYY-MM-DD (got ''); "
        "currency must be one of EUR, GBP, USD (got '')"
    )


def test_invalid_rows_keep_their_original_values(invalid_csv):
    _, invalid = split_rows(load_csv(invalid_csv))
    row = invalid.loc[invalid["row"] == 26].iloc[0]
    assert row["id"] == "T025"
    assert row["amount"] == "18,50"  # shown as written, not "corrected"


def test_every_problem_of_a_row_is_reported_together(tmp_path):
    csv_file = tmp_path / "two_problems.csv"
    csv_file.write_text(HEADER + "T001,2026-13-01,expense,gym,5,EUR\n", encoding="utf-8")
    _, invalid = split_rows(load_csv(csv_file))
    assert reason_of(invalid, 2) == (
        "date '2026-13-01' does not exist in the calendar; "
        "category 'gym' is not valid for expense; choose one of: entertainment, food, "
        "health, housing, other, shopping, transport, utilities"
    )


def test_split_rows_does_not_change_the_loaded_table(invalid_csv):
    df = load_csv(invalid_csv)
    before = df.copy()
    split_rows(df)
    assert list(df.columns) == list(before.columns)
    assert rows_of(df) == rows_of(before)


# --------------------------------------------------------------------------
# Duplicate ids: every copy is rejected, none is chosen in silence
# --------------------------------------------------------------------------


def test_every_copy_of_a_duplicate_id_is_rejected(invalid_csv):
    valid, invalid = split_rows(load_csv(invalid_csv))
    assert "T003" not in list(valid["id"])
    assert reason_of(invalid, 4) == "duplicate id T003 (rows 4, 30)"
    assert reason_of(invalid, 30) == "duplicate id T003 (rows 4, 30)"


def test_duplicate_ids_ignore_case_and_spaces(tmp_path):
    csv_file = tmp_path / "dupes.csv"
    csv_file.write_text(
        HEADER
        + "T001,2026-09-01,expense,food,1.00,EUR\n"
        + " t001 ,2026-09-02,expense,food,2.00,EUR\n"
        + "T002,2026-09-03,expense,food,3.00,EUR\n",
        encoding="utf-8",
    )
    valid, invalid = split_rows(load_csv(csv_file))
    assert list(valid["id"]) == ["T002"]
    assert list(invalid["reason"]) == ["duplicate id T001 (rows 2, 3)"] * 2


def test_a_duplicate_with_another_problem_reports_both(tmp_path):
    csv_file = tmp_path / "dupes.csv"
    csv_file.write_text(
        HEADER
        + "T001,2026-09-01,expense,food,1.00,EUR\n"
        + "T001,2026-09-02,expense,food,-2.00,EUR\n"
        + "T001,2026-09-03,expense,food,3.00,EUR\n",
        encoding="utf-8",
    )
    valid, invalid = split_rows(load_csv(csv_file))
    assert len(valid) == 0
    assert reason_of(invalid, 2) == "duplicate id T001 (rows 2, 3, 4)"
    assert reason_of(invalid, 3) == (
        "amount must be > 0 (got '-2.00'); use kind to mark expenses; "
        "duplicate id T001 (rows 2, 3, 4)"
    )


# --------------------------------------------------------------------------
# prepare / load_and_validate: types and derived columns
# --------------------------------------------------------------------------


def test_valid_rows_get_proper_types(valid_csv):
    transactions, _ = load_and_validate(valid_csv)
    assert str(transactions["date"].dtype).startswith("datetime64")
    assert transactions["amount"].dtype == "float64"
    assert transactions.loc[0, "amount"] == 2400.0


def test_month_is_year_and_month_and_respects_the_month_boundary(valid_csv):
    transactions, _ = load_and_validate(valid_csv)
    month_of = dict(zip(transactions["id"], transactions["month"]))
    assert month_of["T008"] == "2026-09"  # 2026-09-30
    assert month_of["T009"] == "2026-10"  # 2026-10-01
    assert set(transactions["month"]) == {"2026-09", "2026-10", "2026-11"}


def test_income_and_expense_columns_split_the_amount_by_kind(valid_csv):
    transactions, _ = load_and_validate(valid_csv)
    salary = transactions.loc[transactions["id"] == "T001"].iloc[0]
    housing = transactions.loc[transactions["id"] == "T002"].iloc[0]
    assert (salary["income"], salary["expense"]) == (2400.0, 0.0)
    assert (housing["income"], housing["expense"]) == (0.0, 950.0)


def test_documented_normalisation_is_applied(invalid_csv):
    # Row 17 is written as "T016,2026-10-03,  Expense ,Food,22.10,eur".
    transactions, _ = load_and_validate(invalid_csv)
    row = transactions.loc[transactions["row"] == 17].iloc[0]
    assert (row["kind"], row["category"], row["currency"]) == ("expense", "food", "EUR")


def test_load_and_validate_keeps_16_rows_and_never_changes_the_file(invalid_csv):
    before = invalid_csv.read_bytes()
    transactions, invalid = load_and_validate(invalid_csv)
    assert len(transactions) == 16
    assert len(invalid) == 16
    assert invalid_csv.read_bytes() == before  # nothing deleted or corrected on disk


def test_a_file_where_every_row_is_invalid_gives_an_empty_table(tmp_path):
    csv_file = tmp_path / "all_bad.csv"
    csv_file.write_text(HEADER + "T001,2026-02-30,expense,food,abc,EUR\n", encoding="utf-8")
    transactions, invalid = load_and_validate(csv_file)
    assert len(transactions) == 0
    assert len(invalid) == 1
