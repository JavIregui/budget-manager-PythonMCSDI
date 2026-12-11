# Personal Budget Manager — Practice 2 (pandas analysis)

A command-line budget manager. Practice 1 records income and expenses in a
validated CSV ledger. Practice 2 adds a **pandas analysis**: it reads a
transactions CSV, checks its quality, calculates summaries per currency and
exports the results as CSV files.

**Assessed version:** commit `TO BE FILLED AT SUBMISSION`

---

## 1. Setup

Requirements: [uv](https://docs.astral.sh/uv/). It installs the right Python version (3.14) for you.

```bash
cd budget-manager
uv sync            # creates .venv and installs pandas + dev tools (pytest, ruff)
```

All commands below are run from the `budget-manager/` folder.

## 2. Practice 2 commands

| Task | Command |
|---|---|
| Analyse a supplied file | `uv run budget-manager analyse data/sample_transactions.csv` |
| Filter by year-month | `uv run budget-manager analyse data/sample_transactions.csv --month 2026-11` |
| Filter by category | `uv run budget-manager analyse data/sample_transactions.csv --category food` |
| Filter by both | `uv run budget-manager analyse data/sample_transactions.csv --month 2026-09 --category food` |
| Export the reports | `uv run budget-manager export data/sample_transactions.csv --out reports` |
| Export a filtered view | `uv run budget-manager export data/sample_transactions.csv --out reports/2026-11 --month 2026-11` |
| Check a file with errors | `uv run budget-manager analyse data/sample_invalid.csv` |

- `analyse` prints a data-quality report and then the four analysis sections:
  overview, monthly summary, expense ranking and category percentage.
  (`analyze` is accepted too.)
- `export` writes three CSV files into the `--out` folder (default `reports`),
  which is created if needed:

  | File | Columns |
  |---|---|
  | `monthly_summary.csv` | `currency, month, transactions, income, expenses, balance` |
  | `category_ranking.csv` | `currency, category, transactions, total_expenses, currency_total_expenses, share_pct` |
  | `invalid_rows.csv` | `row, id, date, kind, category, amount, currency, reason` |

- `--month YYYY-MM` and `--category NAME` can be used alone or together, with
  both commands. Filters are checked before the file is read.
- The same features are in the interactive menu (`uv run budget-manager`,
  options 7 and 8), in addition to these commands.

**Exit codes:** `0` success (also when some rows were invalid and left out) ·
`1` data problem (missing or empty file, missing columns, no valid rows, bad
filter, nothing to export, a report cannot be written) · `2` usage error (from argparse).

## 3. Examples (real output)

### Analysing a supplied file

```text
$ uv run budget-manager analyse data/sample_transactions.csv
== Data quality: data/sample_transactions.csv ==
  24 row(s) read: 24 valid, 0 invalid (invalid rows are left out of the analysis; the file is not changed)

Filters: none

== Overview (per currency) ==
currency  transactions  income  expenses  balance
     EUR            20 7250.00   3446.50  3803.50
     USD             4  320.00    135.49   184.51

== Monthly summary (per currency and year-month) ==
currency   month  transactions  income  expenses  balance
     EUR 2026-09             7 2400.00   1170.05  1229.95
     EUR 2026-10             7 2450.00   1146.70  1303.30
     EUR 2026-11             6 2400.00   1129.75  1270.25
     USD 2026-09             1    0.00     89.99   -89.99
     USD 2026-10             2  120.00     45.50    74.50
     USD 2026-11             1  200.00      0.00   200.00

== Expense ranking and share of expenses (per currency) ==
share_pct denominator: total expenses of the same currency (after filters)
currency      category  transactions  total_expenses  currency_total_expenses share_pct
     EUR       housing             3         2850.00                  3446.50     82.69
     EUR          food             5          240.25                  3446.50      6.97
     EUR     utilities             2          141.25                  3446.50      4.10
     EUR entertainment             2           85.00                  3446.50      2.47
     EUR     transport             2           85.00                  3446.50      2.47
     EUR        health             1           30.00                  3446.50      0.87
     EUR         other             1           15.00                  3446.50      0.44
     USD      shopping             2          135.49                   135.49    100.00
```

### Filtering transactions (and the N/A case)

In November 2026 there are USD transactions but no USD expenses, so the USD
percentage is `N/A` instead of a division by zero. The EUR denominator is
November's EUR expenses only (1129.75).

```text
$ uv run budget-manager analyse data/sample_transactions.csv --month 2026-11
...
Filters: month 2026-11
...
== Expense ranking and share of expenses (per currency) ==
share_pct denominator: total expenses of the same currency (after filters)
currency      category  transactions  total_expenses  currency_total_expenses share_pct
     EUR       housing             1          950.00                  1129.75     84.09
     EUR          food             2          104.75                  1129.75      9.27
     EUR entertainment             1           60.00                  1129.75      5.31
     EUR         other             1           15.00                  1129.75      1.33
     USD (no expenses)             0            0.00                     0.00       N/A
```

### A file with invalid rows

Every invalid row is listed with its spreadsheet row number (the header is row 1)
and the reason. The analysis continues with the valid rows only.

```text
$ uv run budget-manager analyse data/sample_invalid.csv
== Data quality: data/sample_invalid.csv ==
  32 row(s) read: 16 valid, 16 invalid (invalid rows are left out of the analysis; the file is not changed)
  ✗ Row 4: duplicate id T003 (rows 4, 30)
  ✗ Row 19: amount must be > 0 (got '-12.00'); use kind to mark expenses
  ✗ Row 22: date '2026-02-30' does not exist in the calendar
  ✗ Row 23: date must use ISO format YYYY-MM-DD (got '04/09/2026')
  ✗ Row 26: amount must be a number with a dot as decimal separator, e.g. 18.50 (got '18,50')
  ✗ Row 28: amount is required
  ✗ Row 30: duplicate id T003 (rows 4, 30)
  ...
```

### Exporting the reports

```text
$ uv run budget-manager export data/sample_transactions.csv --out reports
== Data quality: data/sample_transactions.csv ==
  24 row(s) read: 24 valid, 0 invalid (invalid rows are left out of the analysis; the file is not changed)

Filters: none
Exported reports/monthly_summary.csv
Exported reports/category_ranking.csv
Exported reports/invalid_rows.csv

$ cat reports/category_ranking.csv
currency,category,transactions,total_expenses,currency_total_expenses,share_pct
EUR,housing,3,2850.00,3446.50,82.69
EUR,food,5,240.25,3446.50,6.97
...
USD,shopping,2,135.49,135.49,100.00
```

### Problems with the file itself

```text
$ uv run budget-manager analyse data/missing.csv
Data error: file not found: data/missing.csv

$ uv run budget-manager analyse empty.csv
Data error: empty.csv is empty: it has no header and no transactions

$ uv run budget-manager analyse no_amount.csv
Data error: no_amount.csv: header has missing column(s): amount (expected: id,date,kind,category,amount,currency)
```

## 4. Data-quality rules

Input data uses the Practice 1 schema: `id, date, kind, category, amount, currency`.

**The original file is never changed.** Practice 2 only reads the input file.
Nothing is corrected, deleted or reordered in it. Reports go to another
folder, and `export` refuses to write a report over the input file.

### Whole file

| Situation | What happens |
|---|---|
| File does not exist | `Data error: file not found: ...` (exit 1) |
| File is completely empty | `... is empty: it has no header and no transactions` (exit 1) |
| Header but no rows | `... has a header but no transactions` (exit 1) |
| Missing columns | Every missing column is named, e.g. `missing column(s): amount, currency` (exit 1) |
| Unexpected columns | Named too, e.g. `unexpected column(s): notes`. The schema has no optional columns (same rule as Practice 1) |
| A row with more values than the header | The file is rejected with the line number. pandas would otherwise shift the values into the wrong columns |
| Not UTF-8, or a folder | A clear message, exit 1 |
| Every row invalid | The invalid rows are listed, then `Nothing to analyse` (exit 1) |

### Each row

The CSV is read with `dtype=str` and `keep_default_na=False`, so pandas does
not convert or guess anything. Each row is then checked with the **same
functions as Practice 1** (`validation.py`), so both practices accept exactly
the same values:

| Field | Rule |
|---|---|
| id | `T` followed by at least three digits, e.g. `T001` |
| date | Strict `YYYY-MM-DD` that exists in the calendar. `04/09/2026` and `2026-02-30` are invalid |
| kind | `expense` or `income` |
| category | Controlled vocabulary per kind. Expense categories: `food, transport, housing, utilities, health, entertainment, shopping, other`. Income categories: `salary, gift, investment, other`. Unknown categories are rejected, never changed to `other` |
| amount | Positive and finite: > 0 and ≤ 1,000,000.00, at most 2 decimals, dot separator. `18,50`, `12.345`, `-5`, `0`, `abc`, `nan`, `1e3` and empty values are invalid |
| currency | `EUR`, `USD`, `GBP` |

Normalisation (documented, not guessing): spaces around values are removed,
and kind, category and currency ignore upper/lower case (` Expense `,
`Food` and `eur` are accepted as `expense`, `food` and `EUR`). An empty cell is
a missing value and is reported for its field (`amount is required`).

All the problems of a row are reported together, e.g.
`Row 2: date '2026-13-01' does not exist in the calendar; category 'gym' is not valid for expense; ...`.

### Duplicate ids

If two or more rows share an id (spaces and case ignored, so `t003` = `T003`),
**every copy is rejected** and reported with all its row numbers:
`duplicate id T003 (rows 4, 30)`. The program cannot know which copy is the
right one, so it does not choose one silently. The user must fix the file.
See [DESIGN.md](DESIGN.md).

## 5. How the analysis works

- **Currencies are never added together.** Every table is grouped by
  `currency` first, so each currency has its own totals and percentages.
- **Overview and monthly summary:** after validation each row gets a `month`
  column (`date.dt.to_period("M")`, e.g. `2026-09`, so the same month in two
  years stays separate) and two columns, `income` and `expense`, that hold the
  amount when the row is of that kind and 0 otherwise. A `groupby` on
  `currency` (or `currency` + `month`) adds them up. `balance = income - expenses`.
- **Expense ranking:** only expenses, grouped by `currency` + `category`,
  sorted by total from highest to lowest. Equal totals are ordered by
  category name (in the sample, `entertainment` and `transport` both total 85.00 EUR).
- **Category percentage:** `share_pct = 100 × category total / currency_total_expenses`.
  **Denominator:** the total expenses of the same currency, in the same
  (filtered) rows. It is shown in the `currency_total_expenses` column. If a
  currency has no expenses, the denominator is 0, so the percentage is `N/A`
  and nothing is divided.
- **Filters** are applied first. All totals and percentages are then
  calculated on the filtered rows only.
- Amounts are floats in pandas, so every money value and percentage is
  rounded to 2 decimals.

## 6. Sample data and exported examples

| File | Content |
|---|---|
| `data/sample_transactions.csv` | 24 valid transactions: Sep–Nov 2026, EUR and USD, income and expenses, 8 expense categories, a month boundary (30 Sep / 1 Oct), a tie in the ranking, and a month without USD expenses (N/A) |
| `data/sample_invalid.csv` | 32 rows: 16 valid and 16 invalid, including a duplicate id (T003), invalid dates (`2026-02-30`, `04/09/2026`) and invalid amounts (`-12.00`, `0`, `18,50`, `12.345`, `abc`, empty, too large) |
| `reports/` | Export of the full sample |
| `reports/2026-11/` | Export filtered by month (`--month 2026-11`), shows `N/A` |
| `reports/food/` | Export filtered by category (`--category food`) |
| `reports/invalid_sample/` | Export of `sample_invalid.csv`, `invalid_rows.csv` lists the 16 rejected rows with their reasons |

The example reports were made with the commands in section 2. A test checks
that they still match a fresh export, so they always match the code.

### Interpretation of the sample data

All figures come from `uv run budget-manager analyse data/sample_transactions.csv`
(and `--month 2026-11`), shown in section 3 and in `reports/`.

1. **Housing takes most of the spending.** In EUR, housing is 2850.00 of
   3446.50 total expenses, **82.69 %**. Food comes next with 240.25 (**6.97 %**).
   No other category reaches 5 %. Rent is the main spending, so reducing small
   categories would change the budget very little.
2. **The EUR balance is positive and stable every month.** The monthly balance
   is +1229.95 (Sep), +1303.30 (Oct) and +1270.25 (Nov), +3803.50 in total.
   That is 3803.50 / 7250.00 = **52.46 %** of the EUR income left over. Monthly
   expenses stay between 1129.75 and 1170.05.

**Limitation.** This is a small, made-up sample: one person, three months,
24 transactions. It was designed to test the program (it has a month boundary,
a tie and a month without USD expenses), so it does not show real spending
habits. USD has only 4 transactions (−89.99 in September, +200.00 in
November). The figures cannot be added to the EUR figures without an exchange
rate, so the program cannot show one overall balance.

## 7. Tests

```bash
uv run pytest          # 149 tests
uv run ruff check .    # lint
```

| Test file | What it checks |
|---|---|
| `tests/test_dataset.py` (31) | Loading: missing, empty, header-only, non-UTF-8 files; missing and unexpected columns; the exact reason for each of the 16 invalid rows of `sample_invalid.csv`; duplicate ids; missing values; types and derived columns; the original file is unchanged |
| `tests/test_analysis.py` (35) | Overview, monthly summary, ranking and percentages of the sample, compared with totals calculated by hand with `Decimal`; currency separation; filters; boundaries; N/A |
| `tests/test_reports_cli.py` (31) | The `analyse` and `export` commands, exit codes, export → `pd.read_csv` read-back, the input file is never overwritten, the menu options, and the delivered `reports/` |
| `tests/test_validation.py`, `test_services.py`, `test_storage.py`, `test_cli.py` (52) | Practice 1 rules and commands |

Tests required by the practice, each with explicit expected values:

| Kind | Test |
|---|---|
| Normal summary | `test_analysis.py::test_overview_of_the_sample_has_one_row_per_currency` (EUR 7250.00 / 3446.50 / 3803.50, USD 320.00 / 135.49 / 184.51) and `test_monthly_summary_of_the_sample` |
| Filter | `test_analysis.py::test_filter_by_month_and_category_needs_both` (September + food = T003 and T008, 82.70 EUR) |
| Boundary | `test_last_and_first_day_of_a_month_go_to_different_months`, `test_zero_expenses_gives_n_a_instead_of_dividing_by_zero`, `test_a_single_expense_is_100_percent` |
| Invalid data | `test_dataset.py::test_invalid_sample_gives_the_exact_reason_for_every_rejected_row` and `test_analysis.py::test_invalid_rows_and_both_copies_of_a_duplicate_id_are_left_out_of_the_totals` (EUR expenses 2318.66, not 2337.16) |
| Export / read-back | `test_reports_cli.py::test_exported_monthly_summary_reads_back_with_the_same_values` |

## 8. Practice 1 commands (still available)

| Command | What it does |
|---|---|
| `add KIND CATEGORY AMOUNT [--date YYYY-MM-DD] [--currency EUR]` | Add a transaction to the ledger |
| `list` / `summary` `[--kind] [--category] [--month YYYY-MM] [--from] [--to]` | List or summarise the ledger |
| `import FILE [--skip-invalid]` | Import a CSV into the ledger (all-or-nothing by default) |
| `validate FILE` | Check a CSV without importing it |
| `undo` / `backup` / `categories` | Remove the last added transaction / back up the ledger / show allowed values |

The ledger is `data/transactions.csv` by default (`--data path.csv` to change it).
The ledger is a CSV with the same schema, so `analyse` and `export` can read it
directly. No adapter is needed.

## Project layout

```text
budget-manager/
├── README.md / DESIGN.md / AI_DISCLOSURE.md
├── pyproject.toml / uv.lock
├── data/
│   ├── sample_transactions.csv   # 24 valid transactions
│   └── sample_invalid.csv        # invalid cases
├── reports/                      # exported examples
├── src/budget_manager/
│   ├── __init__.py               # entry point: start() calls cli.main()
│   ├── models.py                 # Transaction schema and allowed values
│   ├── validation.py             # all field rules + error messages (shared by Practice 1 and 2)
│   ├── services.py               # Practice 1 logic: add, filter, summarise, undo
│   ├── storage.py                # Practice 1 ledger: load/save/import, safe writes, backups
│   ├── dataset.py                # Practice 2: load CSV with pandas, check columns, valid/invalid rows
│   ├── analysis.py               # Practice 2: overview, monthly summary, ranking, percentages, filters
│   ├── report.py                 # Practice 2: text tables and CSV export
│   └── cli.py                    # argparse commands, interactive menu, main()
└── tests/
```

## Known limitations

- **Duplicate ids are handled differently in the two practices.** Practice 1
  `import`/`validate` keeps the first copy and rejects the later ones. Practice 2
  `analyse`/`export` rejects every copy. So `validate data/sample_invalid.csv`
  reports 17 valid rows and `analyse` reports 16.
- Amounts are floats in pandas, not `Decimal` as in Practice 1. Results are
  rounded to 2 decimals. With personal-budget amounts this gives the exact
  cent (checked against `Decimal` totals in the tests), but very large sums
  could show rounding differences.
- No currency conversion: each currency is reported separately, and there is
  no grand total.
- Only three currencies (EUR, USD, GBP) and a fixed list of categories.
- Months without transactions do not appear in the monthly summary.
- Exports replace the previous reports in the chosen `--out` folder.
- A row with more values than the header stops the whole file, instead of
  being reported as one invalid row.
- pandas skips blank lines, so after a blank line in the file the reported
  row numbers are one lower than the real line number.
- Future dates are accepted, to allow planned expenses.
