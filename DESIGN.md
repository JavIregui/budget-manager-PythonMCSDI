# Design Rationale

## Practice 2

**Cleaning decision: if an id appears more than once, every copy is
rejected.** In `sample_invalid.csv`, `T003` is used twice: 18.50 EUR on
2 September and 9.00 EUR on 21 September. They could be the same expense
typed twice, or two different expenses with a wrong id. The program cannot
know which one is right. If it kept the first copy, it would be correcting the
data without telling anyone. So both rows are left out of the analysis, and
the report says which rows to fix: `duplicate id T003 (rows 4, 30)`. Ids are
compared after removing spaces and ignoring upper/lower case, so `t003` and
`T003` count as the same id. The cost is that a correct transaction may be
missing from the totals until the file is fixed. Practice 1 `import` keeps its
own rule (keep the first copy, skip the others), because there the ledger
needs every id to appear only once. The README lists this difference.

**Architectural choice: the pandas part reuses the Practice 1 rules.** The
rules for ids, dates, categories and amounts already existed in
`validation.py`, with their error messages and their tests. Writing them again
with pandas would give two versions that could disagree, so a value accepted
by `add` could be rejected by `analyse`. Instead, each row of the DataFrame is
checked with the same function. The new code is split by job:

- `dataset.py` reads the CSV, checks the columns, separates valid and invalid rows, and converts the types.
- `analysis.py` calculates the overview, the monthly summary, the ranking, the percentages and the filters.
- `report.py` shows the tables on screen and writes the CSV files.
- `cli.py` only reads the command and calls the other parts.

Like `services.py` in Practice 1, the functions in `analysis.py` never print
anything or touch a file. They receive a table and return a new one, so I can
test each calculation with a small table written by hand. The same functions
are used by the `analyse` and `export` commands and by the menu. The cost is
that rows are checked one by one in a loop, which is slower than pure pandas.
For a personal budget with a few hundred rows this does not matter.

### Other decisions

- **The file is read as text.** pandas does not convert anything by itself,
  so values like `18,50` or `T001` reach the validation exactly as they were
  written. The original file is only read, never changed.
- **Filters are applied first.** Totals and percentages are calculated on the
  filtered rows, so the percentage's denominator is the total expenses of that
  currency in that selection. The reports show this total next to every percentage.
- **No division by zero.** If a currency has no expenses, the percentage is
  shown as `N/A`.

---

## Practice 1

**Main decision: each part of the program has one job, and the CSV file
always holds the real data.** `cli.py` talks to the user, `services.py` does
the budget calculations, and `storage.py` reads and writes the file. Every
action reads the file, does the calculation, saves the file and shows the
result, so what the user sees always matches what is saved. This also makes
undo work after a crash or a restart. To avoid damaging the file, the program
first writes a temporary copy and then replaces the real file.

### Other decisions

- **All the rules are in one place** (`validation.py`), and a transaction
  cannot be changed by accident once it is created (`frozen=True`).
- **Unknown categories are rejected**, never changed to `other`, so typing
  mistakes do not hide in the reports.
- **Money uses `Decimal`** in the ledger, so `0.10 + 0.20` is exactly `0.30`.
- **Each currency has its own totals.** Adding euros and dollars would give a
  meaningless number.
