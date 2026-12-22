from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW_DIR = Path(os.environ.get("STL_DATA_DIR", PROJECT_ROOT / "data" / "raw"))
DEFAULT_PROCESSED_DIR = Path(os.environ.get("VALSCOUT_DATA_DIR", PROJECT_ROOT / "data" / "processed"))
ROUND_TIME_BUCKETS = ((0, 20, "0–20s"), (20, 40, "20–40s"), (40, None, "40s+"))
ANTISTRAT_MIN_PCT = 40.0
ANTISTRAT_MIN_ROUNDS = 8