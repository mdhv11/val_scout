from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any


# Minimap margin, in UV units, allowed for positions just outside the drawn image.
UV_TOLERANCE = 0.02


def _static_maps_path() -> Path:
    return Path(__file__).resolve().parents[1] / "static" / "maps.json"


def _map_key(value: Any) -> str:
    if isinstance(value, dict):
        value = value.get("displayName", value.get("name", value.get("id", "")))
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


@lru_cache(maxsize=4)
def load_map_catalog(path: str | None = None) -> dict[str, dict[str, Any]]:
    source = Path(path) if path else _static_maps_path()
    payload = json.loads(source.read_text(encoding="utf-8"))
    maps = payload.get("maps", {})
    aliases: dict[str, dict[str, Any]] = {}
    for key, definition in maps.items():
        for alias in (key, definition.get("name"), definition.get("uuid"), definition.get("map_url")):
            normalized = _map_key(alias)
            if normalized:
                aliases[normalized] = definition
        map_url = str(definition.get("map_url", "")).rstrip("/").split("/")[-1]
        if map_url:
            aliases[_map_key(map_url)] = definition
    return aliases


def get_map_definition(map_name: Any) -> dict[str, Any] | None:
    return load_map_catalog().get(_map_key(map_name))


def known_maps() -> list[str]:
    unique = {definition["name"] for definition in load_map_catalog().values()}
    return sorted(unique)


def game_to_uv(map_name: Any, x: float | None, y: float | None) -> tuple[float, float] | None:
    definition = get_map_definition(map_name)
    if definition is None or x is None or y is None:
        return None
    try:
        game_x = float(x)
        game_y = float(y)
        transform = definition["transform"]
        # VALORANT map data stores image X from game Y, and image Y from game X.
        u = game_y * transform["x_multiplier"] + transform["x_scalar_to_add"]
        v = game_x * transform["y_multiplier"] + transform["y_scalar_to_add"]
        # A point outside the minimap belongs to another map, so it is dropped instead of
        # being drawn next to the image.
        if not (-UV_TOLERANCE <= u <= 1 + UV_TOLERANCE and -UV_TOLERANCE <= v <= 1 + UV_TOLERANCE):
            return None
        return u, v
    except (KeyError, TypeError, ValueError):
        return None


def uv_to_game(map_name: Any, u: float | None, v: float | None) -> tuple[float, float] | None:
    definition = get_map_definition(map_name)
    if definition is None or u is None or v is None:
        return None
    try:
        transform = definition["transform"]
        game_x = (float(v) - transform["y_scalar_to_add"]) / transform["y_multiplier"]
        game_y = (float(u) - transform["x_scalar_to_add"]) / transform["x_multiplier"]
        return game_x, game_y
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def named_map_point(map_name: Any, label: str, point_group: str) -> tuple[float, float] | None:
    definition = get_map_definition(map_name)
    if definition is None:
        return None
    label = definition.get(point_group, {}).get(str(label).upper())
    if not label:
        return None
    for name, x, y in definition.get("callouts", []):
        if name.casefold() == label.casefold():
            return float(x), float(y)
    return None


def site_anchor(map_name: Any, site: str) -> tuple[float, float] | None:
    return named_map_point(map_name, site, "site_anchors")


def choke_point(map_name: Any, site: str) -> tuple[float, float] | None:
    return named_map_point(map_name, site, "chokes")