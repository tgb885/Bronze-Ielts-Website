"""Shows what is saved in the SQL database (bronze.db). It only reads, it never changes anything.

Run it in the VS Code terminal:  .venv\\Scripts\\python show_data.py
"""
import sqlite3
import sys
from pathlib import Path

FILE = Path(__file__).parent / "bronze.db"
QUESTIONS = {
    "Users": "SELECT id, name, username, email, country FROM users ORDER BY id",
    "Goals (Customization page)": """
        SELECT users.username, settings.goal, settings.style
        FROM settings JOIN users ON users.id = settings.user_id""",
    "Preparatory exam results": """
        SELECT users.username, tests.section, tests.band, datetime(tests.finished, 'unixepoch', 'localtime') AS finished
        FROM tests JOIN users ON users.id = tests.user_id
        WHERE tests.finished IS NOT NULL ORDER BY tests.finished""",
    "Mock test results": """
        SELECT users.username, attempts.kind, attempts.test, attempts.band,
               datetime(attempts.finished, 'unixepoch', 'localtime') AS finished
        FROM attempts JOIN users ON users.id = attempts.user_id
        WHERE attempts.finished IS NOT NULL ORDER BY attempts.finished""",
}


def show(title, cursor):
    names = [column[0] for column in cursor.description]
    rows = [["" if value is None else str(value) for value in row] for row in cursor]
    widths = [max(map(len, column)) for column in zip(names, *rows)]
    print(f"\n== {title}: {len(rows)} ==")
    for row in [names, ["-" * w for w in widths], *rows]:
        print("  ".join(value.ljust(w) for value, w in zip(row, widths)))


if not FILE.exists():
    sys.exit("There is no bronze.db yet. Start the website first: it makes the file by itself.")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
db = sqlite3.connect(f"{FILE.as_uri()}?mode=ro", uri=True)
for title, sql in QUESTIONS.items():
    show(title, db.execute(sql))
db.close()
