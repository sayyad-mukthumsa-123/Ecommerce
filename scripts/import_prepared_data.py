"""Import the validated prepared CSV files into the ecommerce database.

Run from the project root after creating the database tables:

    .venv\\Scripts\\python.exe script\\import_prepared_data.py

The script reads DATABASE_URL from the project-root .env file, validates each
CSV header against the SQLAlchemy table definition, and inserts rows in batches.
It does not drop tables or delete existing rows.
"""

from __future__ import annotations

import csv
from datetime import date, datetime
import argparse
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import Date, DateTime, Float, Integer, MetaData, Numeric, Table, create_engine
from sqlalchemy.engine import Engine


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PREPARED_DIR = PROJECT_ROOT / "data" / "prepared"
BATCH_SIZE = 500

FILES_AND_TABLES = (
    ("category_translation_prepared.csv", "category_translation"),
    ("geolocation_prepared_mysql_normalized.csv", "geolocation"),
    ("customers_prepared.csv", "customers"),
    ("sellers_prepared.csv", "sellers"),
    ("products_prepared.csv", "products"),
    ("orders_prepared.csv", "orders"),
    ("order_items_prepared.csv", "order_items"),
    ("payments_prepared.csv", "payments"),
    ("reviews_prepared_mysql_binary.csv", "reviews"),
)


def load_engine() -> Engine:
    """Load the project environment and return the configured database engine."""

    load_dotenv(PROJECT_ROOT / ".env")
    import os

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is missing from the project .env file")
    return create_engine(database_url, pool_pre_ping=True, pool_recycle=300)


def convert_value(value: str | None, column: Any) -> Any:
    """Convert a CSV value according to the SQLAlchemy column's Python type."""

    if value is None or value in {"", r"\N"}:
        return None

    python_type = column.type.python_type
    if python_type is int:
        return int(value)
    if python_type is float:
        return float(value)
    if python_type is datetime:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=None) if parsed.tzinfo else parsed
    if python_type is date:
        return date.fromisoformat(value)
    if python_type is Numeric:
        return value
    return value


def import_file(engine: Engine, metadata: MetaData, filename: str, table_name: str) -> int:
    """Validate and import one prepared CSV file."""

    csv_path = PREPARED_DIR / filename
    if not csv_path.exists():
        raise FileNotFoundError(f"Prepared file not found: {csv_path}")

    table = Table(table_name, metadata, autoload_with=engine)
    expected_columns = [column.name for column in table.columns]

    with csv_path.open("r", newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        actual_columns = reader.fieldnames or []
        missing = [column for column in expected_columns if column not in actual_columns]
        unexpected = [column for column in actual_columns if column not in expected_columns]
        if missing or unexpected:
            raise ValueError(
                f"Header mismatch for {filename}: missing={missing}, unexpected={unexpected}"
            )

        inserted = 0
        with engine.begin() as connection:
            batch: list[dict[str, Any]] = []
            for row in reader:
                batch.append(
                    {
                        column: convert_value(row.get(column), table.c[column])
                        for column in expected_columns
                    }
                )
                if len(batch) >= BATCH_SIZE:
                    connection.execute(table.insert(), batch)
                    inserted += len(batch)
                    batch.clear()

            if batch:
                connection.execute(table.insert(), batch)
                inserted += len(batch)

    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--start-table",
        choices=[table_name for _, table_name in FILES_AND_TABLES],
        help="Resume from this table; earlier tables are assumed to be complete.",
    )
    args = parser.parse_args()

    engine = load_engine()
    metadata = MetaData()

    print(f"Importing prepared CSV files from {PREPARED_DIR}")
    started = args.start_table is None
    for filename, table_name in FILES_AND_TABLES:
        if not started:
            if table_name == args.start_table:
                started = True
            else:
                continue
        count = import_file(engine, metadata, filename, table_name)
        print(f"{table_name}: imported {count:,} rows")
    print("All prepared data imported successfully.")


if __name__ == "__main__":
    main()
