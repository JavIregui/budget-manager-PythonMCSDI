"""Turn the analysis tables into text for the terminal and into CSV files.

Presentation only: the numbers come from analysis.py and the data-quality
results from dataset.py. Missing percentages (zero denominator) are shown
as "N/A", both on screen and in the exported files.
"""

from pathlib import Path

import pandas as pd

from budget_manager import analysis

NOT_AVAILABLE = "N/A"
ENCODING = "utf-8"

# Names of the exported files, inside the output folder.
MONTHLY_FILE = "monthly_summary.csv"
RANKING_FILE = "category_ranking.csv"
INVALID_FILE = "invalid_rows.csv"


class ExportError(Exception):
    """The reports cannot be written."""


def describe_filters(month: str | None, category: str | None) -> str:
    """Human-readable filters, e.g. "month 2026-10, category food" or "none"."""
    parts = []
    if month is not None:
        parts.append(f"month {month.strip()}")
    if category is not None:
        parts.append(f"category {category.strip().lower()}")
    if not parts:
        return "none"
    return ", ".join(parts)


def format_quality(path: Path, transactions: pd.DataFrame, invalid: pd.DataFrame) -> str:
    """Data-quality report: how many rows were read, kept and rejected, and why."""
    total = len(transactions) + len(invalid)
    lines = [
        f"== Data quality: {path} ==",
        f"  {total} row(s) read: {len(transactions)} valid, {len(invalid)} invalid "
        "(invalid rows are left out of the analysis; the file is not changed)",
    ]
    for row_number, reason in zip(invalid["row"], invalid["reason"]):
        lines.append(f"  ✗ Row {row_number}: {reason}")
    return "\n".join(lines)


def format_table(table: pd.DataFrame) -> str:
    """A DataFrame as aligned text: no index, money with 2 decimals."""
    return table.to_string(index=False, float_format="%.2f")


def share_for_display(shares: pd.DataFrame) -> pd.DataFrame:
    """Copy of a category_share() table with share_pct as text and N/A when missing."""
    shown = shares.copy()
    shown["share_pct"] = [
        NOT_AVAILABLE if pd.isna(value) else f"{value:.2f}" for value in shares["share_pct"]
    ]
    return shown


def format_analysis(transactions: pd.DataFrame, filters: str) -> str:
    """The four analysis sections for transactions that are already filtered."""
    sections = [
        f"Filters: {filters}",
        "== Overview (per currency) ==\n" + format_table(analysis.overview(transactions)),
        "== Monthly summary (per currency and year-month) ==\n"
        + format_table(analysis.monthly_summary(transactions)),
        "== Expense ranking and share of expenses (per currency) ==\n"
        f"share_pct denominator: {analysis.SHARE_DENOMINATOR}\n"
        + format_table(share_for_display(analysis.category_share(transactions))),
    ]
    return "\n\n".join(sections)


def export_reports(
    transactions: pd.DataFrame, invalid: pd.DataFrame, source: Path, out_dir: Path
) -> list[Path]:
    """Write the monthly summary, the category ranking and the invalid rows as CSV.

    Files written in out_dir (the folder is created if needed):
        monthly_summary.csv: currency, month, transactions, income, expenses, balance
        category_ranking.csv: currency, category, transactions, total_expenses,
            currency_total_expenses (the denominator), share_pct ("N/A" if 0)
        invalid_rows.csv: row, id, date, kind, category, amount, currency, reason
            (always written, so an old list never stays behind; it may have
            only the header)

    Safety: the source file is never overwritten. If any output path is the
    source file, nothing is written.

    Returns:
        The paths of the written files.

    Raises:
        ExportError: If an output would replace the source or cannot be written.
    """
    outputs = {
        out_dir / MONTHLY_FILE: analysis.monthly_summary(transactions),
        out_dir / RANKING_FILE: analysis.category_share(transactions),
        out_dir / INVALID_FILE: invalid,
    }
    for path in outputs:
        if path.resolve() == source.resolve():
            raise ExportError(
                f"refusing to overwrite the original file {source}; choose another --out folder"
            )

    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        for path, table in outputs.items():
            table.to_csv(
                path, index=False, float_format="%.2f", na_rep=NOT_AVAILABLE, encoding=ENCODING
            )
    except OSError as error:
        raise ExportError(f"cannot write the reports in {out_dir}: {error.strerror}") from None
    return list(outputs)
