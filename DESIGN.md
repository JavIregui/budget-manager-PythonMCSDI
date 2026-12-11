# Design Rationale

**Main decision: each part of the program has one job, and the CSV file
always holds the real data.** The code is split into layers. `cli.py` talks
to the user, `services.py` does the budget calculations, and `storage.py`
reads and writes the file. Every action follows the same four steps: read the
file, do the calculation, save the file, and show the result. Because the
calculations never ask the user anything and never touch the file, I can test
them on their own with a simple list of transactions. For the user, this means
that what they see on screen always matches what is saved. It also makes undo
simple: the program does not remember anything between commands, so even
after a crash or a restart, `undo` opens the file and removes the last
transaction that was added. To avoid damaging the file if the program stops in
the middle of saving, it first writes a temporary copy and then replaces the
real file. The file is therefore always either the old version or the new
one, never a broken mix. The cost is that the file is read again on every
command, which does not matter for a personal budget.

---

### Other decisions

- **All the rules are in one place.** Every check (amount, date, category,
  etc.) and its error message is in `validation.py`. Every transaction is
  created there, whether it is typed in the terminal or imported from a CSV,
  so the rules are the same everywhere. Once created, a transaction cannot be
  changed by accident (`frozen=True`).
- **Unknown categories are rejected.** If someone writes `gym`, the program
  does not quietly change it to `other`, because that would hide typing
  mistakes in the reports. It shows the error and lists the valid categories.
- **Money uses `Decimal`, not `float`.** With `float`, `0.10 + 0.20` gives
  `0.30000000000000004`. With `Decimal` it gives exactly `0.30`, which is what
  a budget needs.
- **The program's own file and external files are treated differently.** Only
  the program writes its own file, so if that file has a bad row, something
  went wrong and the program stops instead of showing wrong totals. External
  CSV files are typed by people, so the program lists every bad row with its
  row number. By default, it imports nothing until the file is fixed.
- **Each currency has its own totals.** Adding euros and dollars together
  would give a meaningless number, so each currency gets its own summary.
