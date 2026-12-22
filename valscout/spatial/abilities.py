from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml


def _static_abilities_path() -> Path:
    return Path(__file__).resolve().parents[1] / "static" / "abilities.yaml"


def _ability_key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


@lru_cache(maxsize=2)
def _category_aliases(path: str | None = None) -> dict[str, str]:
    source = Path(path) if path else _static_abilities_path()
    payload = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
    aliases = {}
    for category, values in payload.items():
        if not isinstance(values, list):
            continue
        for value in values:
            key = _ability_key(value)
            if key:
                aliases[key] = str(category)
    return aliases


def categorize_ability(ability: str | None) -> str:
    key = _ability_key(ability)
    if not key:
        return "other"
    aliases = _category_aliases()
    if key in aliases:
        return aliases[key]
    for alias in sorted(aliases, key=len, reverse=True):
        if key.endswith(alias):
            return aliases[alias]
    return "other"