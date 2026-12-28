# SQLite Expense Tracker

A small command-line expense tracker using Python's built-in `sqlite3` module.
The database is created as `expenses.db` in the project directory on first use.
No third-party packages are required.

## Run

```powershell
python main.py --help
python main.py import data/expenses.csv
python main.py summary
python main.py summary --month 2025-03
python main.py add
```

`add` prompts for the date, category, amount, and an optional description. To
add without prompts, supply the required values:

```powershell
python main.py add --date 2025-03-16 --category Food --amount 12.50 --description Lunch
```

CSV files need `date`, `category`, and `amount` columns; `description` is
optional. Dates use `YYYY-MM-DD`. Amounts may include a dollar sign or grouping
commas. Re-imported rows are skipped, so importing the same file more than once
does not add duplicates.

Use `--database PATH` before the subcommand to select another database file,
for example `python main.py --database test.db summary`.

## Tests

```powershell
python -m unittest -v
```
