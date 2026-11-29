"""Initialize a fresh PostgreSQL database with the base schema and migrations."""

from pathlib import Path

from psycopg import connect

from app.config import settings


def main() -> None:
    db_dir = Path(__file__).resolve().parents[1] / "db"
    migrations = sorted((db_dir / "migrations").glob("*.sql"))

    with connect(settings.DATABASE_URL) as conn:
        initialized = conn.execute(
            "SELECT to_regclass('public.cities')"
        ).fetchone()[0]
        if initialized is not None:
            raise RuntimeError(
                "The database already has a Safar Express schema; "
                "use python -m scripts.migrate for schema upgrades."
            )

        conn.execute((db_dir / "schema.sql").read_text(encoding="utf-8"))
        for migration in migrations:
            conn.execute(migration.read_text(encoding="utf-8"))
            print(f"Applied {migration.name}")

    print("Base schema initialized.")


if __name__ == "__main__":
    main()
