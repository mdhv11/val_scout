from __future__ import annotations

from math import hypot
from typing import Any

from valscout.config import OPERATOR_AGGRESSIVE_RATIO, OPERATOR_PASSIVE_RATIO
from valscout.spatial.maps import choke_point, get_map_definition, site_anchor


def map_sites(map_name: Any) -> list[str]:
    definition = get_map_definition(map_name)
    if definition is None:
        return []
    return sorted(definition.get("site_anchors", {}))


def nearest_site(map_name: Any, x: float | None, y: float | None) -> str | None:
    """Return the site whose anchor callout sits closest to a game position."""
    if x is None or y is None:
        return None
    distances = []
    for site in map_sites(map_name):
        anchor = site_anchor(map_name, site)
        if anchor is not None:
            distances.append((hypot(anchor[0] - float(x), anchor[1] - float(y)), site))
    return min(distances)[1] if distances else None


def setup_aggression(map_name: Any, x: float | None, y: float | None) -> dict[str, Any]:
    """Classify a defensive position as aggressive or passive relative to its site choke.

    The position is projected onto the vector running from the site anchor to the site
    choke, so the result stays comparable across maps. Positions in the middle band, or
    on maps without anchor data, stay unknown rather than being guessed.
    """
    unknown = {"site": None, "aggression": "unknown", "advance": None}
    site = nearest_site(map_name, x, y)
    if site is None:
        return unknown
    anchor = site_anchor(map_name, site)
    choke = choke_point(map_name, site)
    if anchor is None or choke is None:
        return {**unknown, "site": site}
    toward_x, toward_y = choke[0] - anchor[0], choke[1] - anchor[1]
    span = toward_x * toward_x + toward_y * toward_y
    if span == 0:
        return {**unknown, "site": site}
    advance = ((float(x) - anchor[0]) * toward_x + (float(y) - anchor[1]) * toward_y) / span
    if advance >= OPERATOR_AGGRESSIVE_RATIO:
        aggression = "aggressive"
    elif advance <= OPERATOR_PASSIVE_RATIO:
        aggression = "passive"
    else:
        aggression = "unknown"
    return {"site": site, "aggression": aggression, "advance": round(advance, 3)}
