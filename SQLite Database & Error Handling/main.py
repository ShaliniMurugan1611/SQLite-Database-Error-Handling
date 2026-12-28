"""Command-line interface for the SQLite expense tracker."""

import argparse
from datetime import date
import sqlite3
import sys

from db import DB_PATH, add_expense, import_csv, totals_by_category, validate_month


def _month_argument(value: str) -> str:
    try:
        return validate_month(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Track expenses in a local SQLite database."
    )
    parser.add_argument(
        "--database",
        default=None,
        help="database file path (default: expenses.db next to db.py)",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    import_command = commands.add_parser("import", help="import expenses from a CSV")
    import_command.add_argument("path", help="path to a CSV with date, category, amount")

    summary_command = commands.add_parser("summary", help="show totals by category")
    summary_command.add_argument(
        "--month", type=_month_argument, help="filter by month in YYYY-MM format"
    )

    add_command = commands.add_parser("add", help="add one expense interactively")
    add_command.add_argument(
        "--date", dest="expense_date", help="expense date (YYYY-MM-DD)"
    )
    add_command.add_argument("--category", help="expense category")
    add_command.add_argument("--amount", help="expense amount")
    add_command.add_argument("--description", help="optional description")
    return parser


def _prompt_expense(args: argparse.Namespace) -> tuple[str, str, str, str]:
    today = date.today().isoformat()
    interactive = (
        args.expense_date is None or args.category is None or args.amount is None
    )
    expense_date = args.expense_date
    if expense_date is None:
        expense_date = input(f"Date [{today}]: ").strip() or today
    category = args.category
    if category is None:
        category = input("Category: ").strip()
    amount = args.amount
    if amount is None:
        amount = input("Amount: ").strip()
    description = args.description
    if description is None:
        description = input("Description (optional): ").strip() if interactive else ""
    return expense_date, category, amount, description


def _show_summary(month: str | None, database: str | None) -> None:
    totals = totals_by_category(month=month, db_path=database)
    if not totals:
        period = f" for {month}" if month else ""
        print(f"No expenses found{period}.")
        return

    period = f" ({month})" if month else ""
    print(f"Expense summary{period}:")
    for category, total in totals:
        print(f"{category}: ${total:.2f}")
    print(f"Total: ${sum(total for _, total in totals):.2f}")


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    database = args.database or DB_PATH

    try:
        if args.command == "import":
            imported, skipped = import_csv(args.path, db_path=database)
            print(f"Imported {imported} expense(s); skipped {skipped} duplicate(s).")
        elif args.command == "summary":
            _show_summary(args.month, database)
        else:
            expense_date, category, amount, description = _prompt_expense(args)
            expense_id = add_expense(
                expense_date, category, amount, description, db_path=database
            )
            print(f"Added expense #{expense_id}.")
    except (ValueError, sqlite3.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except (EOFError, KeyboardInterrupt):
        print("\nError: expense entry cancelled.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
