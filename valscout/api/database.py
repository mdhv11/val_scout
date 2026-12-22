from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb

from valscout.config import DEFAULT_PROCESSED_DIR
from valscout.ingest.normalize import TABLE_COLUMNS


def connect_store(data_dir: str | Path | None = None) -> Any:
    """Open an in-memory DuckDB connection over per-series Parquet partitions."""
    root = Path(data_dir or DEFAULT_PROCESSED_DIR)
    connection = duckdb.connect(database=":memory:")
    for table_name in TABLE_COLUMNS:
        partitions = sorted(root.glob(f"*/{table_name}.parquet")) if root.is_dir() else []
        if not partitions:
            continue
        paths = ", ".join("'" + str(path.resolve()).replace("'", "''") + "'" for path in partitions)
        connection.execute(
            f"CREATE VIEW {table_name} AS SELECT * FROM read_parquet([{paths}], union_by_name = true)"
        )
    return connection