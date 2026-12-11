"""Personal Budget Manager.

This file is the program's entry point. pyproject.toml says that the command
`uv run budget-manager` runs the start() function below, which calls main()
in cli.py and passes its exit code (0 = OK, 1 = error) to the terminal.
"""

import sys

from budget_manager import cli


def start() -> None:
    sys.exit(cli.main())
