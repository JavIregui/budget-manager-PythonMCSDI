"""Complete user journeys through the CLI, using a temporary ledger file."""

import pytest

from budget_manager import cli, storage


def run(data_file, *arguments):
    """Call the CLI as if typing: budget-manager --data <file> <arguments>."""
    return cli.main(["--data", str(data_file), *arguments])


def answers(*replies):
    """Return a function that gives back the replies one by one, like a user typing."""
    remaining = list(replies)

    def ask_user(prompt):
        return remaining.pop(0)

    return ask_user


def test_core_journey_add_list_summary_is_saved(data_file, capsys):
    assert run(data_file, "add", "income", "salary", "2400", "--date", "2026-09-01") == 0
    assert run(data_file, "add", "expense", "food", "18.50", "--date", "2026-09-04") == 0

    # Reading the file again finds both transactions.
    assert [tx.id for tx in storage.load_ledger(data_file)] == ["T001", "T002"]

    assert run(data_file, "list") == 0
    assert run(data_file, "summary") == 0
    output = capsys.readouterr().out
    assert "T002   2026-09-04 expense food" in output
    assert "+2381.50" in output


def test_invalid_add_returns_1_and_does_not_create_the_file(data_file, capsys):
    assert run(data_file, "add", "expense", "food", "-5") == 1
    assert not data_file.exists()
    assert "amount must be > 0" in capsys.readouterr().err


def test_wrong_option_is_a_usage_error_with_code_2(data_file):
    with pytest.raises(SystemExit) as exit_info:
        run(data_file, "list", "--from", "yesterday")
    assert exit_info.value.code == 2


def test_import_is_all_or_nothing_by_default(data_file, invalid_csv, capsys):
    assert run(data_file, "import", str(invalid_csv)) == 1
    assert not data_file.exists()
    assert "Nothing imported" in capsys.readouterr().err


def test_importing_the_same_file_twice_adds_nothing_the_second_time(data_file, invalid_csv, capsys):
    assert run(data_file, "import", str(invalid_csv), "--skip-invalid") == 0
    assert len(storage.load_ledger(data_file)) == 17
    assert run(data_file, "import", str(invalid_csv), "--skip-invalid") == 0
    assert len(storage.load_ledger(data_file)) == 17
    assert "Imported 0 transaction(s)" in capsys.readouterr().out


def test_validate_returns_1_when_there_are_errors(tmp_path, invalid_csv):
    assert cli.main(["validate", str(invalid_csv)]) == 1
    good_file = tmp_path / "good.csv"
    good_file.write_text(
        "id,date,kind,category,amount,currency\nT001,2026-09-01,expense,food,1.00,EUR\n",
        encoding="utf-8",
    )
    assert cli.main(["validate", str(good_file)]) == 0


def test_undo_works_after_a_restart_and_is_saved(data_file, capsys):
    run(data_file, "add", "expense", "food", "10", "--date", "2026-09-01")
    run(data_file, "add", "expense", "transport", "20", "--date", "2026-09-02")
    # Each run() is a new program start: nothing is kept in memory, so undo
    # must work only from what is in the file.
    assert run(data_file, "undo") == 0
    assert [tx.id for tx in storage.load_ledger(data_file)] == ["T001"]
    assert run(data_file, "undo") == 0
    assert run(data_file, "undo") == 1
    assert "nothing to undo" in capsys.readouterr().err


def test_corrupted_ledger_is_reported_and_not_overwritten(data_file, capsys):
    data_file.write_text("id,date\nT001,2026-09-01\n", encoding="utf-8")
    assert run(data_file, "add", "expense", "food", "1") == 1
    assert data_file.read_text(encoding="utf-8") == "id,date\nT001,2026-09-01\n"
    assert "Storage error" in capsys.readouterr().err


def test_menu_asks_again_until_the_answer_is_valid(data_file, capsys):
    ask_user = answers(
        "1",  # add
        "refund",  # invalid kind -> asked again
        "expense",
        "gym",  # invalid category -> asked again
        "food",
        "-3",  # invalid amount -> asked again
        "12.40",
        "2026-09-05",
        "",  # Enter -> default currency EUR
        "9",  # not a menu option
        "q",  # quit
    )
    assert cli.run_interactive(data_file, ask_user) == 0
    output = capsys.readouterr().out
    assert "kind must be expense | income (got 'refund')" in output
    assert "category 'gym' is not valid for expense" in output
    assert "amount must be > 0 (got '-3')" in output
    assert "'9' is not an option" in output
    saved = storage.load_ledger(data_file)
    assert len(saved) == 1
    assert saved[0].to_dict()["amount"] == "12.40"
    assert saved[0].currency == "EUR"


def test_menu_undo_asks_for_confirmation(data_file, capsys):
    run(data_file, "add", "expense", "food", "10", "--date", "2026-09-01")
    cli.run_interactive(data_file, answers("4", "n", "4", "y", "q"))
    assert "Undo cancelled." in capsys.readouterr().out
    assert storage.load_ledger(data_file) == []


def test_menu_ends_cleanly_when_input_runs_out(data_file):
    def no_more_input(prompt):
        raise EOFError

    assert cli.run_interactive(data_file, no_more_input) == 0
