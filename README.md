# Personal Budget Manager — Release 1

A command-line budget manager that records income and expenses in a validated
CSV ledger. You can add, list, report, import and undo transactions, using
subcommands or an interactive menu.

Release 1 goal: **a reliable core**. Every input is validated where it enters
the program, every rule has a test, and the file on disk always holds the
current true state.

---

## 1. Setup

Requirements: [uv](https://docs.astral.sh/uv/). It installs the right Python version (3.14) for you.

```bash
cd budget-manager
uv sync            # creates .venv and installs the project + dev tools (pytest, ruff)
```

## 2. Run

```bash
uv run budget-manager                 # interactive menu (no command)
uv run budget-manager --help          # all commands
```

How it starts: `pyproject.toml` links the `budget-manager` command to
`start()` in `src/budget_manager/__init__.py`. `start()` calls `main()` in
`cli.py` and passes its exit code to the terminal.

| Command | What it does |
|---|---|
| `add KIND CATEGORY AMOUNT [--date YYYY-MM-DD] [--currency EUR]` | Add a transaction (date defaults to today) |
| `list [--kind] [--category] [--month YYYY-MM] [--from] [--to]` | List transactions, sorted by date |
| `summary` with the same filters | Income, expenses, balance and category breakdown per currency |
| `import FILE [--skip-invalid]` | Import a CSV. All-or-nothing unless `--skip-invalid` |
| `validate FILE` | Check a CSV without importing it |
| `undo` | Remove the last added transaction and save the file |
| `backup` | Copy the ledger to `data/backups/` with a timestamp, then check the copy |
| `categories` | Show the allowed kinds, categories and currencies |

The ledger is `data/transactions.csv` by default. Use `--data path.csv` to
choose another file, and `-v` to see debug logs. Logs and errors go to stderr;
results go to stdout.

**Exit codes:** `0` success · `1` invalid input or data problem · `2` usage error (from argparse).

## 3. Example

```text
$ uv run budget-manager validate data/sample_transactions.csv
  ✗ Row 19: amount must be > 0 (got '-12.00'); use kind to mark expenses
  ✗ Row 20: amount must be > 0 (got '0')
  ✗ Row 21: category 'gym' is not valid for expense; choose one of: entertainment, food, ...
  ✗ Row 22: date '2026-02-30' does not exist in the calendar
  ...
data/sample_transactions.csv: 17 valid row(s), 15 error(s).

$ uv run budget-manager import data/sample_transactions.csv --skip-invalid
Imported 17 transaction(s) into data/transactions.csv.

$ uv run budget-manager add expense food 12.40 --date 2026-10-06
Added T018 2026-10-06 expense food 12.40 EUR

$ uv run budget-manager summary --month 2026-09
== EUR (12 transaction(s)) ==
  Income:        2800.00
  Expenses:      1320.06
  Balance:      +1479.94
  Expenses by category:
    housing             950.00  ( 72.0%)
    other               120.00  (  9.1%)
    ...

$ uv run budget-manager undo
Undone: T018 2026-10-06 expense food 12.40 EUR

$ uv run budget-manager add expense gym -5
Invalid input:
  ✗ category 'gym' is not valid for expense; choose one of: entertainment, food, ...
  ✗ amount must be > 0 (got '-5'); use kind to mark expenses
```

## 4. Test

```bash
uv run pytest          # 51 tests: normal cases, boundaries, malformed input, persistence
uv run ruff check .    # lint
```

| Test file | What it checks |
|---|---|
| `tests/test_validation.py` | Field rules and boundaries: `0.01` and `1000000.00` accepted; `0`, `-12` and `1000000.01` rejected; `2026-02-30` rejected; the category must match the kind; exact error messages |
| `tests/test_services.py` | Adding, filtering, totals per currency, exact `Decimal` sums (`0.10 + 0.20 == 0.30`), undo order |
| `tests/test_storage.py` | Save → load round trip; a corrupted file is refused; a failed save keeps the old file; the sample file has 17 valid and 15 invalid rows |
| `tests/test_cli.py` | Full journeys, exit codes, import all-or-nothing, undo after a restart, the menu asks again after an invalid answer |

## Acceptance criteria (Release 1)

| # | Requirement | Observable behaviour |
|---|---|---|
| R1 | Schema | Every record has `id, date, kind, category, amount, currency`. No optional columns. |
| R2 | Amount | Must be a number > 0 and ≤ 1,000,000.00, with at most 2 decimals and a dot separator. `18,50`, `12.345`, `-5` and `0` are rejected. Stored as `Decimal`, so sums are exact. |
| R3 | Date | Strict `YYYY-MM-DD` that exists in the calendar. `04/09/2026` and `2026-02-30` are rejected. |
| R4 | Kind | `expense` or `income` only. |
| R5 | Category | Controlled vocabulary per kind. Expense categories: `food, transport, housing, utilities, health, entertainment, shopping, other`. Income categories: `salary, gift, investment, other`. **Unknown categories are rejected** and never changed to `other` silently. `income/food` is rejected. |
| R6 | Currency | `EUR`, `USD`, `GBP`. Totals are reported per currency and never added across currencies. |
| R7 | Normalisation | Spaces around values are removed. Kind, category and currency ignore upper/lower case. Nothing ambiguous is guessed. |
| R8 | Errors | Each error names its row and field, e.g. `Row 19: amount must be > 0 (got '-12.00')`. All the problems in a row are reported together. |
| R9 | Import | All-or-nothing by default. `--skip-invalid` imports only the valid rows. Duplicate ids inside the file are rejected, and ids already in the ledger are skipped, so importing the same file twice adds nothing the second time. |
| R10 | Persistence | Saving writes a temporary file and then replaces the real one, so a crash leaves either the old file or the new one. A corrupted ledger is refused, not overwritten. |
| R11 | Undo | Removes the last *added* transaction (highest id) and saves the file. It works after a restart, because the state is always read from the file. |

## Project layout

```text
budget-manager/
├── README.md               # this file
├── DESIGN.md               # design rationale
├── AI_DISCLOSURE.md        # AI usage disclosure
├── pyproject.toml / uv.lock
├── data/sample_transactions.csv
├── src/budget_manager/
│   ├── __init__.py         # entry point: start() calls cli.main()
│   ├── models.py           # Transaction schema (frozen dataclass) and allowed values
│   ├── validation.py       # all input rules + error messages
│   ├── services.py         # pure business logic: add, filter, summarise, undo
│   ├── storage.py          # CSV load/save/import, safe writes, backups
│   └── cli.py              # argparse subcommands, interactive menu, main()
└── tests/
```

## Known limitations

- Single user, local CSV file. If two copies of the program write at the same time, one of the changes can be lost (there is no lock file).
- Only three currencies and no conversion. A summary with several currencies shows one block per currency.
- Undo removes one transaction at a time. There is no redo, and an undone transaction is not kept anywhere. Run `backup` first if you need a copy.
- After an undo, the next transaction reuses the freed id (ids are `highest + 1`).
- Transactions cannot be edited. To fix one, undo it (if it was the last one), or edit the CSV by hand and run `validate`.
- Categories are fixed in `models.py`. Users cannot add their own in Release 1.
- Future dates are accepted, to allow planned expenses.

## Debrief (exit ticket)

- **What I verified:** a failed save leaves the previous file unchanged (`test_failed_save_keeps_the_previous_file`), and undo still works after a restart (`test_undo_works_after_a_restart_and_is_saved`).
- **Boundary that changed the design:** "undo after a crash". Keeping the undo history in memory would lose it on restart, so every command reads from the file and saves safely, and the file is the only source of truth.
- **Next refactor (Release 2):** add a lock file and a change log, so undo can go back more than one step and keep a history.
