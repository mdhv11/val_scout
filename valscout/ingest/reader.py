from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator


def _open_zstd_text(path: Path):
    try:
        import zstandard
    except ImportError:
        try:
            from compression import zstd
        except ImportError as exc:
            raise RuntimeError(
                "Reading GRID .zst files requires Python 3.14+ or the 'zstandard' package"
            ) from exc
        return zstd.open(path, "rt", encoding="utf-8")
    return zstandard.open(path, "rt", encoding="utf-8")


def iter_jsonl_zst(path: str | Path) -> Iterator[dict[str, Any]]:
    """Yield JSON objects from a zstd-compressed UTF-8 JSON Lines file."""
    source = Path(path)
    with _open_zstd_text(source) as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON in {source} at line {line_number}: {exc.msg}") from exc
            if not isinstance(value, dict):
                raise ValueError(f"Expected a JSON object in {source} at line {line_number}")
            yield value