"""Shared fixtures: pytest gives them to any test that names them as a parameter."""

from pathlib import Path

import pytest

from budget_manager.validation import build_transaction


@pytest.fixture
def ledger():
    """Five valid transactions: two currencies, two months, both kinds."""
    return [
        build_transaction("T001", "2026-09-01", "income", "salary", "2400.00", "EUR"),
        build_transaction("T002", "2026-09-02", "expense", "housing", "950.00", "EUR"),
        build_transaction("T003", "2026-09-04", "expense", "food", "18.50", "EUR"),
        build_transaction("T004", "2026-10-02", "expense", "food", "21.50", "EUR"),
        build_transaction("T005", "2026-09-10", "expense", "shopping", "89.99", "USD"),
    ]


@pytest.fixture
def data_file(tmp_path):
    """A ledger path inside a temporary folder that pytest deletes afterwards."""
    return tmp_path / "transactions.csv"


@pytest.fixture
def sample_csv():
    """The sample file delivered with the project."""
    return Path(__file__).parent.parent / "data" / "sample_transactions.csv"
