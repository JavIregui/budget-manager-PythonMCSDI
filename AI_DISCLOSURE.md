# AI Disclosure

**Tool used:** Claude (Anthropic), through Claude Code in VS Code.

## How AI was used

| Area | What the AI did | What I did |
|---|---|---|
| **Feature ideas** | Helped me brainstorm features and edge cases, for example which rules a transaction needs, what to do with unknown categories, and how undo can survive a restart. | Chose which ideas went into Release 1 and set the final rules (see the acceptance criteria in `README.md`). |
| **Code review** | Checked that my code was on the right track: layer separation, validation at the boundaries, and safe saves. It pointed out problems and possible improvements. | Wrote the code in `src/budget_manager/` and the tests, and decided which suggestions to apply. |
| **Questions** | Answered specific questions about Python, for example `Decimal` versus `float`, `argparse`, `csv`, atomic file writes and `pytest`. | Applied the answers and checked them with tests. |
| **README** | Wrote `README.md` from the project's actual behaviour. | Reviewed it and checked that the commands and outputs match what the program really does. |
| **Sample data** | Generated `data/sample_transactions.csv`, with valid rows and invalid rows that break the validation rules on purpose. | Checked that each invalid row fails for the expected reason (`tests/test_storage.py` checks 17 valid rows and 15 invalid rows). |

## Why I used it

- **Ideas and review:** to get a second opinion early and catch design mistakes before they reached the core, following the practice's "build the engine before the dashboard" advice.
- **Questions:** to unblock specific doubts quickly without losing focus during the sprint.
- **README and sample data:** these take time but add little learning value. AI generated them faster, and I spent the saved time on the code and the tests.

## Verification

Everything the AI produced or suggested was reviewed by me. The final behaviour is checked by the test suite (`uv run pytest`) and the linter (`uv run ruff check .`). I understand all the code in this project and can explain it.
