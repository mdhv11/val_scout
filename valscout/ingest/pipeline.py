from __future__ import annotations

import csv
import json
import logging
import os
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Iterable

import pyarrow as pa
import pyarrow.parquet as pq

from valscout.ingest.normalize import TABLE_COLUMNS, load_metadata, normalize_series
from valscout.ingest.reader import iter_jsonl_zst

logger = logging.getLogger(__name__)
NORMALIZATION_VERSION = 4

_STRING = pa.string()
_FLOAT = pa.float64()
_INT = pa.int64()
_BOOL = pa.bool_()

_COLUMN_TYPES: dict[str, dict[str, pa.DataType]] = {
    "rounds": {"round_no": _INT, "won": _BOOL},
    "ability_casts": {"round_no": _INT, "t_round_s": _FLOAT, "x": _FLOAT, "y": _FLOAT, "z": _FLOAT, "aim_x": _FLOAT, "aim_y": _FLOAT},
    "kills": {"round_no": _INT, "t_round_s": _FLOAT, "kx": _FLOAT, "ky": _FLOAT, "vx": _FLOAT, "vy": _FLOAT},
    "purchases": {"round_no": _INT, "t_round_s": _FLOAT},
    "weapon_holdings": {"round_no": _INT, "setup_x": _FLOAT, "setup_y": _FLOAT, "setup_t_s": _FLOAT},
    "bomb_events": {"round_no": _INT, "t_round_s": _FLOAT, "x": _FLOAT, "y": _FLOAT},
}


def _schema_for(table: str) -> pa.Schema:
    numeric = _COLUMN_TYPES.get(table, {})
    return pa.schema([pa.field(column, numeric.get(column, _STRING)) for column in TABLE_COLUMNS[table]])


def _series_id(row: dict[str, Any]) -> str | None:
    normalized = {"".join(char.lower() for char in key if char.isalnum()): value for key, value in row.items()}
    for key in ("seriesid", "id"):
        value = normalized.get(key)
        if value not in (None, ""):
            return str(value)
    return None


def _series_index(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise FileNotFoundError(f"GRID series index not found: {path}")
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if rows and not any(_series_id(row) for row in rows):
        raise ValueError(f"No series ID column found in {path}")
    return rows


def _file_fingerprint(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.is_file():
        return None
    stat = path.stat()
    return {"path": str(path.resolve()), "size": stat.st_size, "mtime_ns": stat.st_mtime_ns}


def _fingerprint(events_path: Path, supplement_path: Path | None, series_index: Path, meta_dir: Path) -> dict[str, Any]:
    return {
        "normalization_version": NORMALIZATION_VERSION,
        "events": _file_fingerprint(events_path),
        "supplement": _file_fingerprint(supplement_path),
        "series_index": _file_fingerprint(series_index),
        "metadata": {
            path.name: _file_fingerprint(path)
            for path in sorted(meta_dir.glob("*.csv"))
        } if meta_dir.is_dir() else {},
    }


def _write_partition(path: Path, table_name: str, rows: Iterable[dict[str, Any]]) -> None:
    table = pa.Table.from_pylist(list(rows), schema=_schema_for(table_name))
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".parquet.tmp", delete=False) as temporary:
        temporary_path = Path(temporary.name)
    try:
        pq.write_table(table, temporary_path, compression="zstd")
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


def _read_manifest(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"version": 1, "series": {}}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Unable to read ingest manifest {path}: {exc}") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("series"), dict):
        raise ValueError(f"Invalid ingest manifest format: {path}")
    return payload


def _write_manifest(path: Path, manifest: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
        temporary_path = Path(temporary.name)
        json.dump(manifest, temporary, indent=2, sort_keys=True)
        temporary.write("\n")
    try:
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


_WORKER_METADATA: dict[str, Any] = {}


def _worker_init(meta_dir: str) -> None:
    _WORKER_METADATA["metadata"] = load_metadata(Path(meta_dir))


def _normalize_and_write(job: dict[str, Any]) -> dict[str, Any]:
    """Normalize one series and write its partitions, returning its manifest entry."""
    metadata = job.get("metadata") or _WORKER_METADATA["metadata"]
    events_path = Path(job["events_path"])
    supplement_path = Path(job["supplement_path"]) if job["supplement_path"] else None
    outputs = {name: Path(path) for name, path in job["outputs"].items()}
    supplements = iter_jsonl_zst(supplement_path) if supplement_path is not None else ()
    tables = normalize_series(
        iter_jsonl_zst(events_path),
        supplements,
        series_id=job["series_id"],
        metadata=metadata,
    )
    for table_name, rows in tables.items():
        _write_partition(outputs[table_name], table_name, rows)
    output_root = Path(job["output_root"])
    return {
        "series_id": job["series_id"],
        "entry": {
            "fingerprint": job["fingerprint"],
            "tables": {name: str(path.relative_to(output_root)) for name, path in outputs.items()},
            "row_counts": {name: len(rows) for name, rows in tables.items()},
        },
        "rows": sum(map(len, tables.values())),
    }


def _run_jobs(
    jobs: list[dict[str, Any]],
    metadata: Any,
    meta_dir: Path,
    workers: int,
) -> Iterable[dict[str, Any]]:
    """Normalize the queued series, in parallel processes when more than one worker is asked for."""
    if workers <= 1 or len(jobs) <= 1:
        for job in jobs:
            yield _normalize_and_write({**job, "metadata": metadata})
        return
    with ProcessPoolExecutor(
        max_workers=min(workers, len(jobs)),
        initializer=_worker_init,
        initargs=(str(meta_dir),),
    ) as pool:
        futures = [pool.submit(_normalize_and_write, job) for job in jobs]
        for future in as_completed(futures):
            yield future.result()


def ingest_dataset(
    raw_dir: str | Path,
    output_dir: str | Path,
    *,
    series_ids: Iterable[str] | None = None,
    workers: int = 1,
) -> dict[str, int]:
    """Normalize indexed VAL series into per-series Parquet tables."""
    raw_root = Path(raw_dir)
    val_dir = raw_root / "val"
    series_index_path = val_dir / "series.csv"
    meta_dir = raw_root / "meta"
    supplement_dir = raw_root / "val-ability-supplements"
    if not val_dir.is_dir():
        raise FileNotFoundError(f"Expected a GRID starter root containing val/: {raw_root}")

    index = _series_index(series_index_path)
    requested = [str(value) for value in series_ids] if series_ids is not None else None
    indexed_ids = {_series_id(row) for row in index}
    if requested is None:
        selected = [value for value in (_series_id(row) for row in index) if value is not None]
    else:
        unknown = set(requested) - indexed_ids
        selected = list(dict.fromkeys(requested))
        if unknown:
            logger.warning("Requested series IDs absent from series.csv: %s", ", ".join(sorted(unknown)))

    metadata = load_metadata(meta_dir)
    output_root = Path(output_dir)
    manifest_path = output_root / "manifest.json"
    manifest = _read_manifest(manifest_path)
    processed = 0
    skipped = 0
    missing = 0

    jobs: list[dict[str, Any]] = []
    for sid in selected:
        events_path = val_dir / f"events_{sid}_grid.jsonl.zst"
        supplement_path = supplement_dir / f"{sid}.jsonl.zst"
        if not events_path.is_file():
            missing += 1
            logger.warning("No event feed for indexed series %s; skipping", sid)
            continue
        if not supplement_path.is_file():
            supplement_path = None
            logger.info("No ability supplement for series %s", sid)

        fingerprint = _fingerprint(events_path, supplement_path, series_index_path, meta_dir)
        partition_dir = output_root / sid
        outputs = {name: partition_dir / f"{name}.parquet" for name in TABLE_COLUMNS}
        previous = manifest["series"].get(sid, {})
        if previous.get("fingerprint") == fingerprint and all(path.is_file() for path in outputs.values()):
            skipped += 1
            continue

        jobs.append({
            "series_id": sid,
            "events_path": str(events_path),
            "supplement_path": str(supplement_path) if supplement_path is not None else None,
            "fingerprint": fingerprint,
            "outputs": {name: str(path) for name, path in outputs.items()},
            "output_root": str(output_root),
        })

    for result in _run_jobs(jobs, metadata, meta_dir, workers):
        manifest["series"][result["series_id"]] = result["entry"]
        _write_manifest(manifest_path, manifest)
        processed += 1
        logger.info(
            "Ingested series %s (%s normalized rows, %d/%d)",
            result["series_id"], result["rows"], processed, len(jobs),
        )

    _write_manifest(manifest_path, manifest)
    result = {"processed": processed, "skipped": skipped, "missing": missing}
    logger.info("Ingest complete: %d processed, %d unchanged, %d missing feeds", processed, skipped, missing)
    return result