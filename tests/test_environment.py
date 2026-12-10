"""Basic package and offline database checks."""

import duckdb

import tcg_intelligence


def test_package_import() -> None:
    assert tcg_intelligence.__name__ == "tcg_intelligence"


def test_duckdb_in_memory() -> None:
    with duckdb.connect(":memory:") as connection:
        assert connection.execute("SELECT 1").fetchone() == (1,)
