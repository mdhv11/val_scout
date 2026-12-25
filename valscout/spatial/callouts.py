from __future__ import annotations

from dataclasses import dataclass
from math import hypot
from typing import Any

from valscout.spatial.maps import game_to_uv, get_map_definition


@dataclass(frozen=True)
class CalloutPoint:
    name: str
    x: float
    y: float
    u: float
    v: float


def callouts_for_map(map_name: Any) -> list[CalloutPoint]:
    definition = get_map_definition(map_name)
    if definition is None:
        return []
    points = []
    for callout in definition.get("callouts", []):
        if not isinstance(callout, list) or len(callout) != 3:
            continue
        name, x, y = callout
        uv = game_to_uv(map_name, x, y)
        if uv is not None:
            points.append(CalloutPoint(str(name), float(x), float(y), uv[0], uv[1]))
    return points


def nearest_callout(map_name: Any, x: float | None, y: float | None) -> CalloutPoint | None:
    if x is None or y is None or game_to_uv(map_name, x, y) is None:
        return None
    points = callouts_for_map(map_name)
    if not points:
        return None
    game_x = float(x)
    game_y = float(y)
    return min(points, key=lambda point: hypot(point.x - game_x, point.y - game_y))