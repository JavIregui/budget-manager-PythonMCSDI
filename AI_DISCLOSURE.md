# AI Disclosure

**Tool used:** Claude (Anthropic), through Claude Code in VS Code.

## How AI was used

| Area | What the AI did | What I did |
|---|---|---|
| **Feature ideas** | Helped me brainstorm features and edge cases, for example which rules a transaction needs, what to do with unknown categories, and how undo can survive a restart. | Chose which ideas went into Release 1 and set the final rules (see the acceptance criteria in `README.md`). |
| **Code review** | Checked that my code was on the right track: layer separation, validation at the boundaries, and safe saves. It pointed out problems and possible improvements including better Python syntax. | Wrote the code in `src/budget_manager/` and the tests, and decided which suggestions to apply. |
| **Questions** | Answered specific questions about Python, for example `Decimal` versus `float`, `argparse`, `csv`, atomic file writes and `pytest`. | Applied the answers and checked them with tests. |
| **Comments and docstrings** | Wrote the comments and docstrings in the code in `src/budget_manager/` and the tests. | Reviewed them and checked that they describe what the code really does. |
| **Design file** | Helped me write `DESIGN.md`. | Made the design decisions and reviewed the final text. |
| **README** | Wrote `README.md` from the project's actual behaviour. | Reviewed it and checked that the commands and outputs match what the program really does. |
| **Sample data** | Generated `data/sample_transactions.csv` (valid transactions) and `data/sample_invalid.csv` (valid rows mixed with rows that break the validation rules on purpose). | Checked that each invalid row fails for the expected reason (`tests/test_storage.py` checks that `sample_transactions.csv` has 24 valid rows and no errors, and that `sample_invalid.csv` has 17 valid rows and 15 invalid rows). |

## Why I used it

- **Ideas and review:** to get a second opinion early and catch design mistakes before they reached the core.
- **Questions:** to unblock specific doubts quickly without losing focus during the sprint.
- **README, design file, comments, docstrings and sample data:** these take time but add little learning value. AI generated them faster, and I spent the saved time on the code and the tests.

## How the analysis works

**Monthly grouping:** Each transaction is labelled with its year and month, for example `2026-09`. Transactions with the same month and currency go together. For each group, the program adds up the income and the expenses, and the balance is income minus expenses.

**Category percentage:** Only expenses count here. The program adds up what was spent in each category and divides it by the total spent in that currency, times 100. Different currencies are never mixed. If there are no expenses, it shows "N/A".

**Invalid-row handling:** Each row is checked with the same rules as a normal transaction. If two rows have the same id, both are rejected. Bad rows are not used in the analysis. They are listed with the reason and saved to `invalid_rows.csv`, and the original file is not changed.

## Verification

Everything the AI produced or suggested was reviewed by me. The final behaviour is checked by the test suite (`uv run pytest`) and the linter (`uv run ruff check .`). I understand all the code in this project and can explain it.
