"""Command-line interface: read arguments, ask questions, print results.

There are no business rules here. Every command follows the same steps:
load the ledger from disk, call a function from services.py, save the result
safely, and print what happened. The file is read again on every command, so
it is always the only source of truth. That is what makes undo work after a
crash or restart.

Exit codes:
    0  success
    1  invalid input or a problem with the data (message on stderr)
    2  wrong command-line usage (argparse does this automatically)

main() is called from __init__.py when you run: uv run budget-manager
"""

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

from budget_manager import analysis, dataset, report, services, storage
from budget_manager.dataset import DataError
from budget_manager.models import (
    CATEGORIES,
    CURRENCIES,
    DEFAULT_CURRENCY,
    KINDS,
    Transaction,
)
from budget_manager.report import ExportError
from budget_manager.services import CurrencySummary
from budget_manager.storage import StorageError
from budget_manager.validation import (
    ValidationError,
    parse_amount,
    parse_category,
    parse_currency,
    parse_date,
    parse_kind,
)

EXIT_OK = 0
EXIT_ERROR = 1

DEFAULT_DATA_FILE = Path("data") / "transactions.csv"
DEFAULT_REPORTS_DIR = Path("reports")


# --------------------------------------------------------------------------
# Argument parsing
# --------------------------------------------------------------------------


def iso_date(raw: str) -> date:
    """Used as argparse type= so --from/--to follow the same date rule."""
    try:
        return parse_date(raw)
    except ValidationError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def add_filter_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--kind", help="expense | income")
    parser.add_argument("--category")
    parser.add_argument("--month", help="YYYY-MM")
    parser.add_argument("--from", dest="start", type=iso_date, help="YYYY-MM-DD (included)")
    parser.add_argument("--to", dest="end", type=iso_date, help="YYYY-MM-DD (included)")


def add_analysis_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("file", type=Path, help="transactions CSV file to analyse")
    parser.add_argument("--month", help="only this year-month, YYYY-MM")
    parser.add_argument("--category", help="only this category, e.g. food")


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser with all the subcommands."""
    parser = argparse.ArgumentParser(
        prog="budget-manager",
        description="Track income and expenses in a validated CSV ledger, and analyse "
        "transaction files with pandas (analyse, export). "
        "Run it without a command to open the interactive menu.",
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA_FILE,
        help=f"ledger CSV file (default: {DEFAULT_DATA_FILE})",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="show debug logs")

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    add = subparsers.add_parser("add", help="add a transaction")
    add.add_argument("kind", help="expense | income")
    add.add_argument("category", help="e.g. food, transport, salary")
    add.add_argument("amount", help="positive amount, e.g. 18.50")
    add.add_argument("--date", help="YYYY-MM-DD (default: today)")
    add.add_argument(
        "--currency", default=DEFAULT_CURRENCY, help=f"ISO code (default: {DEFAULT_CURRENCY})"
    )

    list_parser = subparsers.add_parser("list", help="list transactions")
    add_filter_arguments(list_parser)

    summary = subparsers.add_parser("summary", help="totals by currency and category")
    add_filter_arguments(summary)

    import_parser = subparsers.add_parser("import", help="import transactions from a CSV file")
    import_parser.add_argument("file", type=Path)
    import_parser.add_argument(
        "--skip-invalid",
        action="store_true",
        help="import the valid rows even if some rows are invalid",
    )

    validate = subparsers.add_parser("validate", help="check a CSV file without importing it")
    validate.add_argument("file", type=Path)

    analyse = subparsers.add_parser(
        "analyse",
        aliases=["analyze"],
        help="check a CSV file and analyse it with pandas (the file is not changed)",
    )
    add_analysis_arguments(analyse)

    export = subparsers.add_parser(
        "export", help="write the monthly summary and category ranking as CSV files"
    )
    add_analysis_arguments(export)
    export.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_REPORTS_DIR,
        help=f"folder for the CSV reports (default: {DEFAULT_REPORTS_DIR})",
    )

    subparsers.add_parser("undo", help="remove the last added transaction")
    subparsers.add_parser("backup", help="copy the ledger to data/backups/")
    subparsers.add_parser("categories", help="show the allowed kinds, categories and currencies")
    subparsers.add_parser("interactive", help="open the interactive menu")
    return parser


# --------------------------------------------------------------------------
# Commands: load -> service -> save -> print
# --------------------------------------------------------------------------


def command_add(args: argparse.Namespace) -> int:
    ledger = storage.load_ledger(args.data)
    date_text = args.date or date.today().isoformat()
    ledger, created = services.add_transaction(
        ledger, date_text, args.kind, args.category, args.amount, args.currency
    )
    storage.save_ledger(args.data, ledger)
    print(f"Added {format_transaction(created)}")
    return EXIT_OK


def command_list(args: argparse.Namespace) -> int:
    print(format_table(filtered_transactions(args)))
    return EXIT_OK


def command_summary(args: argparse.Namespace) -> int:
    print(format_summaries(services.summarize(filtered_transactions(args))))
    return EXIT_OK


def command_import(args: argparse.Namespace) -> int:
    result = storage.import_csv(args.file)
    print_errors(result.errors)
    if not result.ok and not args.skip_invalid:
        print_error(
            f"Nothing imported: {len(result.errors)} problem(s) in {args.file}. "
            "Fix them, or run again with --skip-invalid to import only the valid rows."
        )
        return EXIT_ERROR

    ledger, skipped = services.merge_imported(storage.load_ledger(args.data), result.transactions)
    print_errors(skipped)
    imported = len(result.transactions) - len(skipped)
    if imported > 0:
        storage.save_ledger(args.data, ledger)
    print(f"Imported {imported} transaction(s) into {args.data}.")
    return EXIT_OK


def command_validate(args: argparse.Namespace) -> int:
    result = storage.import_csv(args.file)
    print_errors(result.errors)
    print(f"{args.file}: {len(result.transactions)} valid row(s), {len(result.errors)} error(s).")
    if result.ok:
        return EXIT_OK
    return EXIT_ERROR


def command_analyse(args: argparse.Namespace) -> int:
    return analyse_file(args.file, args.month, args.category)


def command_export(args: argparse.Namespace) -> int:
    return export_file(args.file, args.month, args.category, args.out)


def analyse_file(path: Path, month: str | None, category: str | None) -> int:
    """Check the file, report invalid rows, then analyse the valid ones.

    Used by the analyse command and by the interactive menu.
    """
    analysis.check_filters(month, category)  # report filter typos first
    transactions = load_for_analysis(path)
    if transactions is None:
        return EXIT_ERROR

    filtered = analysis.filter_transactions(transactions, month, category)
    filters = report.describe_filters(month, category)
    if len(filtered) == 0:
        print(f"\nNo valid transactions match the filters ({filters}).")
        return EXIT_OK
    print()
    print(report.format_analysis(filtered, filters))
    return EXIT_OK


def export_file(path: Path, month: str | None, category: str | None, out_dir: Path) -> int:
    """Check the file, then write the reports of the valid (and filtered) rows.

    Used by the export command and by the interactive menu.
    """
    analysis.check_filters(month, category)
    transactions, invalid = dataset.load_and_validate(path)
    print(report.format_quality(path, transactions, invalid))
    filtered = analysis.filter_transactions(transactions, month, category)
    filters = report.describe_filters(month, category)
    if len(filtered) == 0:
        print_error(f"Nothing exported: no valid transactions match the filters ({filters}).")
        return EXIT_ERROR

    written = report.export_reports(filtered, invalid, path, out_dir)
    print(f"\nFilters: {filters}")
    for written_path in written:
        print(f"Exported {written_path}")
    return EXIT_OK


def load_for_analysis(path: Path):
    """Load and validate a CSV file and print its data-quality report.

    Returns:
        The valid transactions, or None if there are none to analyse
        (the reason is printed on stderr).
    """
    transactions, invalid = dataset.load_and_validate(path)
    print(report.format_quality(path, transactions, invalid))
    if len(transactions) == 0:
        print_error(f"Nothing to analyse: {path} has no valid transactions. Fix the rows above.")
        return None
    return transactions


def command_undo(args: argparse.Namespace) -> int:
    ledger, removed = services.undo_last(storage.load_ledger(args.data))
    storage.save_ledger(args.data, ledger)
    print(f"Undone: {format_transaction(removed)}")
    return EXIT_OK


def command_backup(args: argparse.Namespace) -> int:
    backup_path = storage.backup_ledger(args.data)
    print(f"Backup written to {backup_path}")
    return EXIT_OK


def command_categories(args: argparse.Namespace) -> int:
    print(format_vocabulary())
    return EXIT_OK


def command_interactive(args: argparse.Namespace) -> int:
    return run_interactive(args.data)


# Dispatch table: command name -> function that runs it.
COMMANDS = {
    "add": command_add,
    "list": command_list,
    "summary": command_summary,
    "import": command_import,
    "validate": command_validate,
    "analyse": command_analyse,
    "analyze": command_analyse,
    "export": command_export,
    "undo": command_undo,
    "backup": command_backup,
    "categories": command_categories,
    "interactive": command_interactive,
}


def filtered_transactions(args: argparse.Namespace) -> list[Transaction]:
    return services.filter_transactions(
        storage.load_ledger(args.data),
        kind=args.kind,
        category=args.category,
        month=args.month,
        start=args.start,
        end=args.end,
    )


# --------------------------------------------------------------------------
# Interactive menu
# --------------------------------------------------------------------------

MENU = """
=== Personal Budget Manager ===
  1) Add transaction
  2) List transactions
  3) Summary report
  4) Undo last transaction
  5) Import CSV file
  6) Show categories
  7) Analyse a CSV file (pandas)
  8) Export reports to CSV files
  q) Quit"""


def run_interactive(data: Path, ask_user=input) -> int:
    """Menu loop. Like the subcommands, each option loads and saves the file.

    Args:
        data: Path of the ledger CSV file.
        ask_user: Function used to read the user's answers. It is input() by
            default; the tests pass a function that returns prepared answers.
    """
    # Dispatch table: menu choice -> function that handles it.
    actions = {
        "1": menu_add,
        "2": menu_list,
        "3": menu_summary,
        "4": menu_undo,
        "5": menu_import,
        "6": menu_categories,
        "7": menu_analyse,
        "8": menu_export,
    }
    print(f"Ledger: {data}")
    while True:
        print(MENU)
        try:
            choice = ask_user("Choose an option: ").strip().lower()
        except EOFError:  # Ctrl+D or no more input
            print()
            return EXIT_OK
        if choice == "q":
            print("Goodbye.")
            return EXIT_OK
        if choice not in actions:
            print(f"'{choice}' is not an option. Type a number from 1 to 8, or q to quit.")
            continue
        try:
            actions[choice](data, ask_user)
        except (ValidationError, StorageError, DataError, ExportError) as error:
            print(f"Error: {error}")
        except EOFError:
            print()
            return EXIT_OK


def ask_until_valid(ask_user, prompt: str, parse, default: str = ""):
    """Ask again and again until parse() accepts the answer.

    Args:
        ask_user: Function that reads one answer (input() by default).
        prompt: Question shown to the user.
        parse: Validation function, e.g. parse_amount. It raises ValidationError.
        default: Value used when the user just presses Enter.
    """
    if default:
        prompt = f"{prompt} [{default}]"
    while True:
        answer = ask_user(f"{prompt}: ").strip() or default
        try:
            return parse(answer)
        except ValidationError as error:
            print(f"  ✗ {error}")


def menu_add(data: Path, ask_user) -> None:
    kind = ask_until_valid(ask_user, "Kind (expense/income)", parse_kind)
    options = ", ".join(sorted(CATEGORIES[kind]))
    category = ask_until_valid(
        ask_user, f"Category ({options})", lambda raw: parse_category(raw, kind)
    )
    amount = ask_until_valid(ask_user, "Amount (e.g. 18.50)", parse_amount)
    tx_date = ask_until_valid(
        ask_user, "Date (YYYY-MM-DD)", parse_date, default=date.today().isoformat()
    )
    currency = ask_until_valid(ask_user, "Currency", parse_currency, default=DEFAULT_CURRENCY)

    ledger, created = services.add_transaction(
        storage.load_ledger(data),
        tx_date.isoformat(),
        kind,
        category,
        f"{amount:.2f}",
        currency,
    )
    storage.save_ledger(data, ledger)
    print(f"Added {format_transaction(created)}")


def menu_list(data: Path, ask_user) -> None:
    print(format_table(services.filter_transactions(storage.load_ledger(data))))


def menu_summary(data: Path, ask_user) -> None:
    print(format_summaries(services.summarize(storage.load_ledger(data))))


def menu_undo(data: Path, ask_user) -> None:
    remaining, last = services.undo_last(storage.load_ledger(data))
    answer = ask_user(f"Remove {format_transaction(last)}? [y/N]: ").strip().lower()
    if answer != "y":
        print("Undo cancelled.")
        return
    storage.save_ledger(data, remaining)
    print(f"Undone: {format_transaction(last)}")


def menu_import(data: Path, ask_user) -> None:
    path = Path(ask_user("CSV file to import: ").strip())
    result = storage.import_csv(path)
    for message in result.errors:
        print(f"  ✗ {message}")
    if not result.ok:
        answer = ask_user(
            f"{len(result.errors)} problem(s) found. Import the "
            f"{len(result.transactions)} valid row(s) anyway? [y/N]: "
        )
        if answer.strip().lower() != "y":
            print("Nothing imported.")
            return
    ledger, skipped = services.merge_imported(storage.load_ledger(data), result.transactions)
    for message in skipped:
        print(f"  ✗ {message}")
    imported = len(result.transactions) - len(skipped)
    if imported > 0:
        storage.save_ledger(data, ledger)
    print(f"Imported {imported} transaction(s).")


def menu_categories(data: Path, ask_user) -> None:
    print(format_vocabulary())


def ask_analysis_options(data: Path, ask_user) -> tuple[Path, str | None, str | None]:
    """Ask for the file and the optional filters (Enter = default / no filter)."""
    path = Path(ask_user(f"CSV file to analyse [{data}]: ").strip() or str(data))
    month = ask_until_valid(
        ask_user,
        "Month YYYY-MM (Enter = all months)",
        lambda raw: analysis.check_filters(month=raw or None)[0],
    )
    category = ask_until_valid(
        ask_user,
        "Category (Enter = all categories)",
        lambda raw: analysis.check_filters(category=raw or None)[1],
    )
    return path, month, category


def menu_analyse(data: Path, ask_user) -> None:
    path, month, category = ask_analysis_options(data, ask_user)
    analyse_file(path, month, category)


def menu_export(data: Path, ask_user) -> None:
    path, month, category = ask_analysis_options(data, ask_user)
    answer = ask_user(f"Folder for the reports [{DEFAULT_REPORTS_DIR}]: ").strip()
    export_file(path, month, category, Path(answer or DEFAULT_REPORTS_DIR))


# --------------------------------------------------------------------------
# Formatting (presentation only)
# --------------------------------------------------------------------------


def format_transaction(tx: Transaction) -> str:
    """One line, e.g. 'T003 2026-09-04 expense food 18.50 EUR'."""
    return f"{tx.id} {tx.date} {tx.kind} {tx.category} {tx.amount:.2f} {tx.currency}"


def format_table(transactions: list[Transaction]) -> str:
    """Show transactions as an aligned text table."""
    if not transactions:
        return "No transactions found."
    header = f"{'ID':<6} {'DATE':<10} {'KIND':<7} {'CATEGORY':<13} {'AMOUNT':>12} CUR"
    lines = [header, "-" * len(header)]
    for tx in transactions:
        lines.append(
            f"{tx.id:<6} {tx.date.isoformat():<10} {tx.kind:<7} {tx.category:<13} "
            f"{tx.signed_amount:>+12.2f} {tx.currency}"
        )
    lines.append(f"{len(transactions)} transaction(s)")
    return "\n".join(lines)


def format_summaries(summaries: list[CurrencySummary]) -> str:
    """Show one block per currency with totals and a breakdown by category."""
    if not summaries:
        return "No transactions to summarise."
    blocks = []
    for summary in summaries:
        lines = [
            f"== {summary.currency} ({summary.count} transaction(s)) ==",
            f"  Income:   {summary.income:>12.2f}",
            f"  Expenses: {summary.expenses:>12.2f}",
            f"  Balance:  {summary.balance:>+12.2f}",
        ]
        if summary.expenses_by_category:
            lines.append("  Expenses by category:")
            for category, total in summary.expenses_by_category.items():
                share = total / summary.expenses * 100
                lines.append(f"    {category:<13} {total:>12.2f}  ({share:5.1f}%)")
        if summary.income_by_category:
            lines.append("  Income by category:")
            for category, total in summary.income_by_category.items():
                lines.append(f"    {category:<13} {total:>12.2f}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def format_vocabulary() -> str:
    """List the allowed kinds, categories and currencies."""
    lines = [f"{kind}: {', '.join(sorted(CATEGORIES[kind]))}" for kind in KINDS]
    lines.append(f"currencies: {', '.join(sorted(CURRENCIES))}")
    return "\n".join(lines)


def print_error(message: str) -> None:
    """Errors go to stderr; results go to stdout."""
    print(message, file=sys.stderr)


def print_errors(messages: list[str]) -> None:
    for message in messages:
        print_error(f"  ✗ {message}")


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return the exit code (tests call it with a list of arguments)."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.verbose:
        logging.basicConfig(level=logging.DEBUG, format="%(levelname)s: %(message)s")
    else:
        logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")

    command = COMMANDS[args.command or "interactive"]
    try:
        return command(args)
    except ValidationError as error:
        print_error("Invalid input:")
        print_errors(error.errors)
        return EXIT_ERROR
    except StorageError as error:
        print_error(f"Storage error: {error}")
        return EXIT_ERROR
    except DataError as error:
        print_error(f"Data error: {error}")
        return EXIT_ERROR
    except ExportError as error:
        print_error(f"Export error: {error}")
        return EXIT_ERROR
    except KeyboardInterrupt:
        print_error("\nInterrupted.")
        return EXIT_ERROR
