"""Apply the SQL migrations that upgrade a previously initialized database."""

from pathlib import Path

from psycopg import connect

from app.config import settings


def main() -> None:
    migrations = Path(__file__).resolve().parents[1] / "db" / "migrations"
    with connect(settings.DATABASE_URL) as conn:
        for migration in sorted(migrations.glob("*.sql")):
            conn.execute(migration.read_text(encoding="utf-8"))
            print(f"Applied {migration.name}")


if __name__ == "__main__":
    main()
