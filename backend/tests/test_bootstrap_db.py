from pathlib import Path

import pytest

from scripts import bootstrap_db


class FakeResult:
    def __init__(self, value):
        self.value = value

    def fetchone(self):
        return (self.value,)


class FakeConnection:
    def __init__(self, existing_schema=None):
        self.existing_schema = existing_schema
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, statement):
        self.statements.append(statement)
        if statement == "SELECT to_regclass('public.cities')":
            return FakeResult(self.existing_schema)
        return FakeResult(None)


def test_bootstrap_applies_base_schema_then_all_migrations(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(bootstrap_db, "connect", lambda _url: connection)

    bootstrap_db.main()

    db_dir = Path(bootstrap_db.__file__).resolve().parents[1] / "db"
    migrations = sorted((db_dir / "migrations").glob("*.sql"))
    assert connection.statements[0] == "SELECT to_regclass('public.cities')"
    assert connection.statements[1] == (db_dir / "schema.sql").read_text(encoding="utf-8")
    assert connection.statements[2:] == [
        migration.read_text(encoding="utf-8") for migration in migrations
    ]


def test_bootstrap_refuses_an_existing_schema(monkeypatch):
    connection = FakeConnection(existing_schema="cities")
    monkeypatch.setattr(bootstrap_db, "connect", lambda _url: connection)

    with pytest.raises(RuntimeError, match="already has a Safar Express schema"):
        bootstrap_db.main()

    assert len(connection.statements) == 1
