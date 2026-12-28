import csv
from pathlib import Path
import tempfile
import unittest

from db import add_expense, get_all, import_csv, totals_by_category


class ExpenseDatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp_dir.name)
        self.database = self.directory / "test-expenses.db"

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_import_is_repeatable_and_month_summary_filters(self) -> None:
        csv_path = self.directory / "expenses.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["date", "category", "amount", "description"])
            writer.writerow(["2025-03-01", "Food", "12.50", "Lunch"])
            writer.writerow(["2025-03-02", "Travel", "8", "Bus"])
            writer.writerow(["2025-04-01", "Food", "5", "Snack"])

        self.assertEqual(import_csv(csv_path, self.database), (3, 0))
        self.assertEqual(import_csv(csv_path, self.database), (0, 3))
        self.assertEqual(
            totals_by_category("2025-03", self.database),
            [("Food", 12.5), ("Travel", 8.0)],
        )
        self.assertEqual(len(get_all(self.database)), 3)

    def test_invalid_csv_does_not_partially_import(self) -> None:
        csv_path = self.directory / "invalid.csv"
        csv_path.write_text(
            "date,category,amount\n2025-03-01,Food,10\n2025-03-02,Travel,not-money\n",
            encoding="utf-8",
        )

        with self.assertRaisesRegex(ValueError, "CSV row 3"):
            import_csv(csv_path, self.database)
        self.assertEqual(get_all(self.database), [])

    def test_add_rejects_bad_amount_and_keeps_category_as_data(self) -> None:
        with self.assertRaisesRegex(ValueError, "positive number"):
            add_expense("2025-03-01", "Food", "nan", db_path=self.database)

        add_expense(
            "2025-03-01",
            "Food'); DROP TABLE expenses;--",
            "4.25",
            db_path=self.database,
        )
        self.assertEqual(len(get_all(self.database)), 1)


if __name__ == "__main__":
    unittest.main()
