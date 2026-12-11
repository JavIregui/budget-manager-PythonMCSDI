"""Practice 2 commands: analyse (and export), run through cli.main()."""

from pathlib import Path

import pandas as pd
import pytest

from budget_manager import cli

HEADER = "id,date,kind,category,amount,currency\n"


# --------------------------------------------------------------------------
# analyse
# --------------------------------------------------------------------------


def test_analyse_prints_every_section_with_the_expected_totals(valid_csv, capsys):
    assert cli.main(["analyse", str(valid_csv)]) == 0
    out = capsys.readouterr().out
    assert "24 row(s) read: 24 valid, 0 invalid" in out
    assert "Filters: none" in out
    assert "== Overview (per currency) ==" in out
    assert "EUR            20 7250.00   3446.50  3803.50" in out
    assert "== Monthly summary (per currency and year-month) ==" in out
    assert "EUR 2026-10             7 2450.00   1146.70  1303.30" in out
    assert "share_pct denominator: total expenses of the same currency (after filters)" in out
    assert (
        "EUR       housing             3         2850.00                  3446.50     82.69" in out
    )


def test_analyse_lists_each_invalid_row_with_its_reason(invalid_csv, capsys):
    assert cli.main(["analyse", str(invalid_csv)]) == 0
    out = capsys.readouterr().out
    assert "32 row(s) read: 16 valid, 16 invalid" in out
    assert "✗ Row 4: duplicate id T003 (rows 4, 30)" in out
    assert "✗ Row 22: date '2026-02-30' does not exist in the calendar" in out
    assert "✗ Row 33: amount must be a number with a dot as decimal separator" in out


def test_analyse_with_a_month_filter_shows_n_a_for_a_currency_without_expenses(valid_csv, capsys):
    assert cli.main(["analyse", str(valid_csv), "--month", "2026-11"]) == 0
    out = capsys.readouterr().out
    assert "Filters: month 2026-11" in out
    assert "2026-10" not in out
    assert (
        "USD (no expenses)             0            0.00                     0.00       N/A" in out
    )


def test_analyse_with_month_and_category(valid_csv, capsys):
    assert cli.main(["analyse", str(valid_csv), "--month", "2026-09", "--category", "food"]) == 0
    out = capsys.readouterr().out
    assert "Filters: month 2026-09, category food" in out
    assert "EUR             2    0.00     82.70   -82.70" in out  # T003 + T008


def test_analyse_when_nothing_matches_says_so(valid_csv, capsys):
    assert cli.main(["analyse", str(valid_csv), "--month", "2025-01"]) == 0
    assert "No valid transactions match the filters (month 2025-01)." in capsys.readouterr().out


def test_analyse_rejects_a_bad_filter_before_reading_the_file(valid_csv, capsys):
    assert cli.main(["analyse", str(valid_csv), "--category", "gym"]) == 1
    captured = capsys.readouterr()
    assert "category 'gym' is unknown" in captured.err
    assert captured.out == ""  # nothing analysed


def test_analyse_missing_file_exits_with_1(tmp_path, capsys):
    assert cli.main(["analyse", str(tmp_path / "nope.csv")]) == 1
    assert "Data error: file not found" in capsys.readouterr().err


def test_analyse_empty_file_exits_with_1(tmp_path, capsys):
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    assert cli.main(["analyse", str(empty)]) == 1
    assert "is empty" in capsys.readouterr().err


def test_analyse_missing_column_exits_with_1(tmp_path, capsys):
    csv_file = tmp_path / "no_amount.csv"
    csv_file.write_text("id,date,kind,category,currency\nT001,2026-09-01,expense,food,EUR\n")
    assert cli.main(["analyse", str(csv_file)]) == 1
    assert "missing column(s): amount" in capsys.readouterr().err


def test_analyse_with_no_valid_rows_exits_with_1(tmp_path, capsys):
    csv_file = tmp_path / "all_bad.csv"
    csv_file.write_text(HEADER + "T001,2026-02-30,expense,food,1.00,EUR\n", encoding="utf-8")
    assert cli.main(["analyse", str(csv_file)]) == 1
    captured = capsys.readouterr()
    assert "✗ Row 2: date '2026-02-30' does not exist in the calendar" in captured.out
    assert "Nothing to analyse" in captured.err


def test_analyse_never_changes_the_file(invalid_csv):
    before = invalid_csv.read_bytes()
    assert cli.main(["analyse", str(invalid_csv), "--month", "2026-09"]) == 0
    assert invalid_csv.read_bytes() == before


def test_help_lists_the_practice_2_commands(capsys):
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    out = capsys.readouterr().out
    assert "analyse (analyze)  check a CSV file and analyse it with pandas" in out
    assert "export             write the monthly summary and category ranking as CSV" in out


def test_analyze_spelling_also_works(valid_csv):
    assert cli.main(["analyze", str(valid_csv)]) == 0


# --------------------------------------------------------------------------
# export: write the reports, read them back
# --------------------------------------------------------------------------


def export(source, out_dir, *filters):
    return cli.main(["export", str(source), "--out", str(out_dir), *filters])


def test_export_writes_three_csv_files(valid_csv, tmp_path, capsys):
    out_dir = tmp_path / "reports"  # does not exist yet: it is created
    assert export(valid_csv, out_dir) == 0
    assert sorted(path.name for path in out_dir.iterdir()) == [
        "category_ranking.csv",
        "invalid_rows.csv",
        "monthly_summary.csv",
    ]
    assert f"Exported {out_dir / 'monthly_summary.csv'}" in capsys.readouterr().out


def test_exported_monthly_summary_reads_back_with_the_same_values(valid_csv, tmp_path):
    assert export(valid_csv, tmp_path) == 0
    monthly = pd.read_csv(tmp_path / "monthly_summary.csv")
    assert list(monthly.columns) == [
        "currency",
        "month",
        "transactions",
        "income",
        "expenses",
        "balance",
    ]
    rows = [list(monthly.loc[index]) for index in monthly.index]
    assert rows == [
        ["EUR", "2026-09", 7, 2400.00, 1170.05, 1229.95],
        ["EUR", "2026-10", 7, 2450.00, 1146.70, 1303.30],
        ["EUR", "2026-11", 6, 2400.00, 1129.75, 1270.25],
        ["USD", "2026-09", 1, 0.00, 89.99, -89.99],
        ["USD", "2026-10", 2, 120.00, 45.50, 74.50],
        ["USD", "2026-11", 1, 200.00, 0.00, 200.00],
    ]


def test_exported_category_ranking_reads_back_in_order_with_its_denominator(valid_csv, tmp_path):
    assert export(valid_csv, tmp_path) == 0
    ranking = pd.read_csv(tmp_path / "category_ranking.csv")
    assert list(ranking.columns) == [
        "currency",
        "category",
        "transactions",
        "total_expenses",
        "currency_total_expenses",
        "share_pct",
    ]
    assert list(ranking["category"]) == [
        "housing",
        "food",
        "utilities",
        "entertainment",
        "transport",
        "health",
        "other",
        "shopping",
    ]
    first = ranking.iloc[0]
    assert (first["total_expenses"], first["currency_total_expenses"], first["share_pct"]) == (
        2850.00,
        3446.50,
        82.69,
    )


def test_exported_n_a_is_written_as_text_and_read_back_as_missing(valid_csv, tmp_path):
    assert export(valid_csv, tmp_path, "--month", "2026-11") == 0
    text = (tmp_path / "category_ranking.csv").read_text(encoding="utf-8")
    assert "USD,(no expenses),0,0.00,0.00,N/A" in text
    ranking = pd.read_csv(tmp_path / "category_ranking.csv")
    assert ranking["share_pct"].isna().sum() == 1  # pandas reads "N/A" as missing


def test_export_with_a_filter_only_contains_the_filtered_rows(valid_csv, tmp_path):
    assert export(valid_csv, tmp_path, "--category", "food") == 0
    ranking = pd.read_csv(tmp_path / "category_ranking.csv")
    assert list(ranking["category"]) == ["food"]
    assert list(ranking["share_pct"]) == [100.0]


def test_exported_invalid_rows_keep_row_number_value_and_reason(invalid_csv, tmp_path):
    assert export(invalid_csv, tmp_path) == 0
    invalid = pd.read_csv(tmp_path / "invalid_rows.csv", dtype=str, keep_default_na=False)
    assert len(invalid) == 16
    row_26 = invalid.loc[invalid["row"] == "26"].iloc[0]
    assert row_26["amount"] == "18,50"
    assert row_26["reason"] == (
        "amount must be a number with a dot as decimal separator, e.g. 18.50 (got '18,50')"
    )


def test_export_never_changes_the_original_file(invalid_csv, tmp_path):
    before = invalid_csv.read_bytes()
    assert export(invalid_csv, tmp_path) == 0
    assert invalid_csv.read_bytes() == before


def test_export_refuses_to_overwrite_the_original_file(valid_csv, tmp_path, capsys):
    source = tmp_path / "monthly_summary.csv"  # same name as an exported report
    source.write_bytes(valid_csv.read_bytes())
    assert export(source, tmp_path) == 1
    assert "refusing to overwrite the original file" in capsys.readouterr().err
    assert source.read_bytes() == valid_csv.read_bytes()
    assert not (tmp_path / "category_ranking.csv").exists()  # nothing was written


def test_export_with_no_matching_rows_writes_nothing(valid_csv, tmp_path, capsys):
    out_dir = tmp_path / "reports"
    assert export(valid_csv, out_dir, "--month", "2025-01") == 1
    assert "Nothing exported" in capsys.readouterr().err
    assert not out_dir.exists()


def test_exported_files_have_no_unnamed_index_column(valid_csv, tmp_path):
    assert export(valid_csv, tmp_path) == 0
    for name in ["monthly_summary.csv", "category_ranking.csv", "invalid_rows.csv"]:
        columns = pd.read_csv(tmp_path / name).columns
        assert not any(column.startswith("Unnamed") for column in columns), name


def test_export_to_a_path_that_is_a_file_exits_with_1(valid_csv, tmp_path, capsys):
    not_a_folder = tmp_path / "a_file.txt"
    not_a_folder.write_text("not a folder", encoding="utf-8")
    assert export(valid_csv, not_a_folder) == 1
    assert "Export error: cannot write the reports" in capsys.readouterr().err
    assert not_a_folder.read_text(encoding="utf-8") == "not a folder"


def test_export_rejects_a_bad_filter_and_writes_nothing(valid_csv, tmp_path, capsys):
    out_dir = tmp_path / "reports"
    assert export(valid_csv, out_dir, "--month", "2026-13") == 1
    assert "month must use format YYYY-MM (got '2026-13')" in capsys.readouterr().err
    assert not out_dir.exists()


def test_export_missing_file_exits_with_1(tmp_path, capsys):
    assert export(tmp_path / "nope.csv", tmp_path / "reports") == 1
    assert "Data error: file not found" in capsys.readouterr().err


# --------------------------------------------------------------------------
# Interactive menu: options 7 (analyse) and 8 (export)
# --------------------------------------------------------------------------


def answers(*replies):
    """A fake input() that returns the prepared replies one by one."""
    queue = list(replies)
    return lambda prompt: queue.pop(0)


def test_menu_analyse_asks_again_for_bad_filters(valid_csv, tmp_path, capsys):
    ask_user = answers(
        "7",
        str(valid_csv),
        "10/2026",  # bad month -> asked again
        "2026-10",
        "gym",  # unknown category -> asked again
        " Food ",
        "q",
    )
    assert cli.run_interactive(tmp_path / "ledger.csv", ask_user) == 0
    out = capsys.readouterr().out
    assert "month must use format YYYY-MM (got '10/2026')" in out
    assert "category 'gym' is unknown" in out
    assert "Filters: month 2026-10, category food" in out
    assert "EUR             1    0.00     52.80   -52.80" in out  # T011 only


def test_menu_analyse_with_enter_uses_no_filters(valid_csv, tmp_path, capsys):
    cli.run_interactive(tmp_path / "ledger.csv", answers("7", str(valid_csv), "", "", "q"))
    out = capsys.readouterr().out
    assert "Filters: none" in out
    assert "EUR            20 7250.00   3446.50  3803.50" in out


def test_menu_export_writes_the_reports(valid_csv, tmp_path, capsys):
    out_dir = tmp_path / "menu_reports"
    ask_user = answers("8", str(valid_csv), "2026-11", "", str(out_dir), "q")
    assert cli.run_interactive(tmp_path / "ledger.csv", ask_user) == 0
    ranking = pd.read_csv(out_dir / "category_ranking.csv")
    assert set(ranking["currency_total_expenses"]) == {1129.75, 0.0}


def test_menu_shows_data_errors_and_keeps_running(tmp_path, capsys):
    ask_user = answers("7", str(tmp_path / "nope.csv"), "", "", "q")
    assert cli.run_interactive(tmp_path / "ledger.csv", ask_user) == 0
    out = capsys.readouterr().out
    assert "Error: file not found" in out
    assert "Goodbye." in out


# --------------------------------------------------------------------------
# The example reports delivered in reports/ are up to date
# --------------------------------------------------------------------------

PROJECT = Path(__file__).parent.parent

# (folder inside reports/, source file, filters): the commands in the README.
EXAMPLE_EXPORTS = [
    ("", "sample_transactions.csv", []),
    ("2026-11", "sample_transactions.csv", ["--month", "2026-11"]),
    ("food", "sample_transactions.csv", ["--category", "food"]),
    ("invalid_sample", "sample_invalid.csv", []),
]


def test_example_reports_match_a_fresh_export(tmp_path):
    for folder, source, filters in EXAMPLE_EXPORTS:
        fresh = tmp_path / (folder or "all")
        assert export(PROJECT / "data" / source, fresh, *filters) == 0
        delivered = PROJECT / "reports" / folder
        for name in ["monthly_summary.csv", "category_ranking.csv", "invalid_rows.csv"]:
            assert (fresh / name).read_text() == (delivered / name).read_text(), (folder, name)
