from __future__ import annotations

import json
from pathlib import Path

import pyarrow.parquet as pq

from valscout.api.database import connect_store
from valscout.ingest.pipeline import ingest_dataset


FIXTURES = Path(__file__).parent / "fixtures"


def _compress_jsonl(source: Path, destination: Path) -> None:
    import zstandard

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(zstandard.ZstdCompressor().compress(source.read_bytes()))


def test_ingest_writes_parquet_and_skips_unchanged_series(tmp_path: Path) -> None:
    raw = tmp_path / "starter"
    (raw / "val").mkdir(parents=True)
    (raw / "val" / "series.csv").write_text("series_id\n42\n", encoding="utf-8")
    _compress_jsonl(FIXTURES / "events.jsonl", raw / "val" / "events_42_grid.jsonl.zst")
    _compress_jsonl(FIXTURES / "supplement.jsonl", raw / "val-ability-supplements" / "42.jsonl.zst")
    output = tmp_path / "processed"

    first = ingest_dataset(raw, output)
    second = ingest_dataset(raw, output)

    assert first == {"processed": 1, "skipped": 0, "missing": 0}
    assert second == {"processed": 0, "skipped": 1, "missing": 0}
    cast = pq.read_table(output / "42" / "ability_casts.parquet").to_pylist()[0]
    assert cast["x"] == 125.0
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["series"]["42"]["row_counts"]["rounds"] == 2
    connection = connect_store(output)
    try:
        assert connection.execute("SELECT count(*) FROM rounds").fetchone()[0] == 2
        assert connection.execute("SELECT count(*) FROM ability_casts").fetchone()[0] == 1
    finally:
        connection.close()