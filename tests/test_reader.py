from __future__ import annotations

import json
from pathlib import Path

import pytest

from valscout.ingest.reader import iter_jsonl_zst


def _compress(data: bytes) -> bytes:
    try:
        import zstandard
    except ImportError:
        from compression import zstd

        return zstd.compress(data)
    return zstandard.ZstdCompressor().compress(data)


def test_reader_streams_json_objects(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl.zst"
    path.write_bytes(_compress(b'{"a":1}\n\n{"b":2}\n'))

    assert list(iter_jsonl_zst(path)) == [{"a": 1}, {"b": 2}]


def test_reader_reports_malformed_json_with_line_number(tmp_path: Path) -> None:
    path = tmp_path / "broken.jsonl.zst"
    path.write_bytes(_compress(b'{"ok":true}\nnot-json\n'))

    with pytest.raises(ValueError, match=r"broken.jsonl.zst at line 2"):
        list(iter_jsonl_zst(path))


def test_reader_accepts_only_json_objects(tmp_path: Path) -> None:
    path = tmp_path / "array.jsonl.zst"
    path.write_bytes(_compress((json.dumps([1, 2]) + "\n").encode()))

    with pytest.raises(ValueError, match="Expected a JSON object"):
        list(iter_jsonl_zst(path))