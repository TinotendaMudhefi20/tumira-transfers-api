"""Create the local SQLite database from db/sqlite/schema.sql and add the sample data."""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

SQLITE_DIR = Path(settings.BASE_DIR) / "db" / "sqlite"


class Command(BaseCommand):
    help = "Create the local SQLite database (schema + sample data). PostgreSQL uses db/schema.sql."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset", action="store_true", help="Delete the database and start over."
        )
        parser.add_argument("--no-seed", action="store_true", help="Create the tables only.")

    def handle(self, *args, **options):
        if connection.vendor != "sqlite":
            raise CommandError(
                "This command is for DATABASE_ENGINE=sqlite. "
                "With PostgreSQL, load db/schema.sql and db/seed.sql (Docker does this for you)."
            )

        path = Path(settings.DATABASES["default"]["NAME"])
        if options["reset"]:
            connection.close()
            path.unlink(missing_ok=True)

        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'customers'"
            )
            if cursor.fetchone():
                raise CommandError(f"{path.name} already exists. Use --reset to recreate it.")

        raw = connection.connection  # the underlying sqlite3 connection; it runs whole scripts
        raw.executescript((SQLITE_DIR / "schema.sql").read_text(encoding="utf-8"))
        if not options["no_seed"]:
            raw.executescript((SQLITE_DIR / "seed.sql").read_text(encoding="utf-8"))

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {path.name}" + ("" if options["no_seed"] else " with sample data.")
            )
        )
