"""Report local environment health without network access."""

import platform
import sys
from importlib.metadata import PackageNotFoundError, version

import duckdb

from tcg_intelligence.config import Settings


def main() -> None:
    settings = Settings()
    print(f"Python: {platform.python_version()} ({sys.executable})")
    for package in (
        "httpx",
        "beautifulsoup4",
        "pydantic",
        "pydantic-settings",
        "pandas",
        "pyarrow",
        "duckdb",
        "python-dotenv",
        "pytest",
        "pytest-cov",
        "ruff",
        "jupyterlab",
        "ipykernel",
    ):
        try:
            print(f"{package}: {version(package)}")
        except PackageNotFoundError:
            print(f"{package}: not installed")
    print(f"Project directory: {settings.project_root}")
    with duckdb.connect(":memory:") as connection:
        print(f"DuckDB in-memory query: {connection.execute('SELECT 1').fetchone()[0]}")
    for name in ("raw", "interim", "processed", "sample"):
        path = getattr(settings, f"{name}_data_dir")
        print(f"{name}: {path} (exists: {path.is_dir()})")


if __name__ == "__main__":
    main()
