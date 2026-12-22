from __future__ import annotations

import pytest

from valscout.spatial.abilities import categorize_ability
from valscout.spatial.callouts import callouts_for_map, nearest_callout
from valscout.spatial.maps import game_to_uv, get_map_definition, known_maps, site_anchor, uv_to_game


def test_coordinate_transform_matches_valorant_map_coordinates() -> None:
    uv = game_to_uv("Ascent", 3980.9062, -5938.758)

    assert uv == pytest.approx((0.39818194, 0.294578566))
    assert uv_to_game("Ascent", *uv) == pytest.approx((3980.9062, -5938.758))


def test_callout_assignment_and_site_anchors() -> None:
    callout = nearest_callout("Ascent", 5321.6206, -4710.1274)

    assert callout is not None
    assert callout.name == "A Main"
    assert site_anchor("Ascent", "A") == pytest.approx((6153.585, -6626.2114))
    assert len(callouts_for_map("Bind")) > 10


def test_unknown_map_and_ability_fall_back_safely() -> None:
    assert get_map_definition("unreleased-map") is None
    assert game_to_uv("unreleased-map", 0, 0) is None
    assert nearest_callout("unreleased-map", 0, 0) is None
    assert categorize_ability("trapwire") == "placeable"
    assert categorize_ability("toxic screen") == "smoke"
    assert categorize_ability("not-a-real-ability") == "other"
    assert len(known_maps()) >= 10