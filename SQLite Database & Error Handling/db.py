"""SQLite storage and CSV import for the expense tracker."""

import csv
from contextlib import closing
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
from typing import Any


DB_PATH = Path(__file__).with_name("expenses.db")
REQUIRED_CSV_COLUMNS = {"date", "category", "amount"}


def connect_db(db_path: str | Path = DB_PATH) -> sqlite3.Connection:
    """Open the database and ensure the expenses table exists."""
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL CHECK (amount > 0),
            description TEXT NOT NULL DEFAULT '',
            import_key TEXT UNIQUE
        )
        """
    )
    connection.commit()
    return connection


def _clean_expense(
    expense_date: str, category: str, amount: Any, description: str = ""
) -> tuple[str, str, float, str]:
    cleaned_date = str(expense_date).strip()
    try:
        parsed_date = date.fromisoformat(cleaned_date)
    except ValueError as exc:
        raise ValueError("date must use YYYY-MM-DD format") from exc
    if parsed_date.isoformat() != cleaned_date:
        raise ValueError("date must use YYYY-MM-DD format")

    cleaned_category = str(category).strip()
    if not cleaned_category:
        raise ValueError("category cannot be empty")

    amount_text = str(amount).strip().replace("$", "").replace(",", "")
    try:
        cleaned_amount = float(amount_text)
    except (TypeError, ValueError) as exc:
        raise ValueError("amount must be a positive number") from exc
    if cleaned_amount <= 0 or not math.isfinite(cleaned_amount):
        raise ValueError("amount must be a positive number")

    return cleaned_date, cleaned_category, cleaned_amount, str(description).strip()


def add_expense(
    expense_date: str,
    category: str,
    amount: Any,
    description: str = "",
    db_path: str | Path = DB_PATH,
) -> int:
    """Add an expense and return its database ID."""
    cleaned = _clean_expense(expense_date, category, amount, description)
    with closing(connect_db(db_path)) as connection, connection:
        cursor = connection.execute(
            """
            INSERT INTO expenses (date, category, amount, description)
            VALUES (?, ?, ?, ?)
            """,
            cleaned,
        )
        return int(cursor.lastrowid)


def get_all(db_path: str | Path = DB_PATH) -> list[sqlite3.Row]:
    """Return all expenses in date and insertion order."""
    with closing(connect_db(db_path)) as connection, connection:
        return connection.execute(
            """
            SELECT id, date, category, amount, description
            FROM expenses
            ORDER BY date, id
            """
        ).fetchall()


def totals_by_category(
    month: str | None = None, db_path: str | Path = DB_PATH
) -> list[tuple[str, float]]:
    """Return expense totals grouped by category, optionally for one month."""
    with closing(connect_db(db_path)) as connection, connection:
        if month is None:
            rows = connection.execute(
                """
                SELECT category, SUM(amount) AS total
                FROM expenses
                GROUP BY category
                ORDER BY category
                """
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT category, SUM(amount) AS total
                FROM expenses
                WHERE date LIKE ?
                GROUP BY category
                ORDER BY category
                """,
                (f"{month}-%",),
            ).fetchall()
    return [(row["category"], row["total"]) for row in rows]


def _import_key(expense: tuple[str, str, float, str]) -> str:
    serialized = json.dumps(expense, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def import_csv(path: str | Path, db_path: str | Path = DB_PATH) -> tuple[int, int]:
    """Import CSV rows; return (inserted, skipped duplicate) counts."""
    source_path = Path(path)
    imported_rows: list[tuple[str, str, float, str, str]] = []
    try:
        with source_path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            if not reader.fieldnames:
                raise ValueError("CSV file is empty or has no header row")

            normalized_headers = {
                header.strip().lower(): header for header in reader.fieldnames if header
            }
            missing = REQUIRED_CSV_COLUMNS - normalized_headers.keys()
            if missing:
                raise ValueError(
                    "CSV is missing required columns: " + ", ".join(sorted(missing))
                )

            for line_number, row in enumerate(reader, start=2):
                if None in row:
                    raise ValueError(f"CSV row {line_number} has extra columns")
                try:
                    cleaned = _clean_expense(
                        row.get(normalized_headers["date"], ""),
                        row.get(normalized_headers["category"], ""),
                        row.get(normalized_headers["amount"], ""),
                        row.get(normalized_headers.get("description", ""), ""),
                    )
                except ValueError as exc:
                    raise ValueError(f"CSV row {line_number}: {exc}") from exc
                imported_rows.append((*cleaned, _import_key(cleaned)))
    except OSError as exc:
        raise ValueError(f"cannot read '{source_path}': {exc.strerror or exc}") from exc
    except csv.Error as exc:
        raise ValueError(f"invalid CSV file: {exc}") from exc

    with closing(connect_db(db_path)) as connection, connection:
        before = connection.total_changes
        connection.executemany(
            """
            INSERT OR IGNORE INTO expenses
                (date, category, amount, description, import_key)
            VALUES (?, ?, ?, ?, ?)
            """,
            imported_rows,
        )
        inserted = connection.total_changes - before
    return inserted, len(imported_rows) - inserted


def validate_month(month: str) -> str:
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise ValueError("month must use YYYY-MM format")
    return month
