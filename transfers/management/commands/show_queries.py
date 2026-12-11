"""Run the three queries from the brief and print the results as tables."""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection


def _table(columns: list[str], rows: list[tuple]) -> str:
    cells = [[str(value) if value is not None else "" for value in row] for row in rows]
    widths = [
        max(len(col), *(len(row[i]) for row in cells)) if cells else len(col)
        for i, col in enumerate(columns)
    ]
    line = "-+-".join("-" * w for w in widths)
    out = [" | ".join(col.ljust(w) for col, w in zip(columns, widths, strict=True)), line]
    out += [
        " | ".join(value.ljust(w) for value, w in zip(row, widths, strict=True)) for row in cells
    ]
    out.append(f"({len(rows)} row{'s' if len(rows) != 1 else ''})")
    return "\n".join(out)


def _title(statement: str) -> str:
    """First line of the comment block sitting directly above the SQL."""
    block: list[str] = []
    for line in statement.splitlines():
        line = line.strip()
        if not line:
            block = []  # a blank line ends the previous block (e.g. the file header)
        elif line.startswith("--"):
            block.append(line.lstrip("- ").strip())
        else:
            break
    return block[0] if block else "Query"


class Command(BaseCommand):
    help = "Run the queries in db/queries.sql (or db/sqlite/queries.sql) and print the results."

    def handle(self, *args, **options):
        db_dir = Path(settings.BASE_DIR) / "db"
        path = db_dir / ("sqlite" if connection.vendor == "sqlite" else "") / "queries.sql"

        for statement in path.read_text(encoding="utf-8").split(";"):
            statement = statement.strip()
            if not statement:
                continue
            title = _title(statement)
            with connection.cursor() as cursor:
                cursor.execute(statement)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            self.stdout.write(self.style.MIGRATE_HEADING(title))
            self.stdout.write(_table(columns, rows) + "\n")
