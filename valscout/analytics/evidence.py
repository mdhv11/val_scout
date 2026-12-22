from __future__ import annotations

from datetime import date, datetime
from typing import Any, Iterable


def confidence_for(round_count: int) -> str:
    if round_count < 10:
        return "low"
    if round_count < 25:
        return "medium"
    return "high"


def _date(value: Any) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, (date, datetime)):
        return value.date().isoformat() if isinstance(value, datetime) else value.isoformat()
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return None


def evidence_for(
    analysed_rounds: Iterable[dict[str, Any]],
    occurrence_keys: set[tuple[str | None, str | None, int | None]] | None = None,
) -> dict[str, Any]:
    rounds = list(analysed_rounds)
    keys = {
        (row.get("series_id"), row.get("game_id"), row.get("round_no"))
        for row in rounds
    }
    observed = len(keys if occurrence_keys is None else keys & occurrence_keys)
    total = len(keys)
    dates = sorted(value for value in (_date(row.get("start_ts")) for row in rounds) if value)
    patches = sorted({str(row["patch"]) for row in rounds if row.get("patch") not in (None, "")})
    return {
        "rounds": observed,
        "total_rounds": total,
        "matches": len({row.get("series_id") for row in rounds if row.get("series_id") is not None}),
        "pct": round(observed * 100.0 / total, 1) if total else 0.0,
        "confidence": confidence_for(total),
        "date_range": (dates[0], dates[-1]) if dates else ("", ""),
        "patch_range": (patches[0], patches[-1]) if patches else ("", ""),
    }