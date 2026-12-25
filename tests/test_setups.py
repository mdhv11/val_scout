from __future__ import annotations

from valscout.spatial.maps import choke_point, site_anchor
from valscout.spatial.setups import map_sites, nearest_site, setup_aggression


def test_map_sites_and_nearest_site_use_anchor_callouts() -> None:
    assert map_sites("Ascent") == ["A", "B"]
    anchor = site_anchor("Ascent", "B")
    assert nearest_site("Ascent", *anchor) == "B"


def test_position_on_the_site_anchor_is_passive() -> None:
    placement = setup_aggression("Ascent", *site_anchor("Ascent", "A"))

    assert placement["site"] == "A"
    assert placement["aggression"] == "passive"
    assert placement["advance"] == 0.0


def test_position_at_the_choke_is_aggressive() -> None:
    placement = setup_aggression("Ascent", *choke_point("Ascent", "A"))

    assert (placement["site"], placement["aggression"]) == ("A", "aggressive")
    assert placement["advance"] == 1.0


def test_position_between_anchor_and_choke_stays_unknown() -> None:
    anchor = site_anchor("Ascent", "A")
    choke = choke_point("Ascent", "A")
    midpoint = ((anchor[0] + choke[0]) / 2, (anchor[1] + choke[1]) / 2)

    assert setup_aggression("Ascent", *midpoint)["aggression"] == "unknown"


def test_unknown_map_or_missing_position_stays_unknown() -> None:
    assert setup_aggression("Not A Map", 1.0, 2.0) == {"site": None, "aggression": "unknown", "advance": None}
    assert setup_aggression("Ascent", None, None)["aggression"] == "unknown"
