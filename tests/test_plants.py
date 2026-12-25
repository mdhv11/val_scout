from __future__ import annotations

from valscout.analytics.plants import plant_profile
from valscout.api.schemas import ScoutFilter


def test_profile_reports_plant_rate_and_site_share(scout_connection) -> None:
    profile = plant_profile(scout_connection, ScoutFilter(team="t1", map="Ascent"))

    assert profile["plant_rate"]["rounds"] == 2
    assert profile["plant_rate"]["total_rounds"] == 2
    assert profile["plant_rate"]["pct"] == 100.0
    assert [(row["site"], row["rounds"], row["share_pct"]) for row in profile["sites"]] == [("A", 2, 100.0)]
    assert profile["defuses"] == 1


def test_profile_bins_and_tendencies_carry_evidence(scout_connection) -> None:
    profile = plant_profile(scout_connection, ScoutFilter(team="t1", map="Ascent"))

    assert len(profile["bins"]) == 1
    assert profile["bins"][0]["count"] == 2
    assert profile["bins"][0]["callouts"] == {"A Main": 2}
    tendency = profile["tendencies"][0]
    assert tendency["callout"] == "A Main"
    assert "A Main" in tendency["text"]
    assert tendency["evidence"]["rounds"] == 2
    assert tendency["median_time_s"] == 25.0


def test_profile_splits_plants_into_timing_buckets(scout_connection) -> None:
    profile = plant_profile(scout_connection, ScoutFilter(team="t1", map="Ascent"))

    buckets = {row["bucket"]: row["share_pct"] for row in profile["timing"]}
    assert buckets == {"0–20s": 50.0, "20–40s": 50.0}


def test_profile_respects_player_and_time_filters(scout_connection) -> None:
    profile = plant_profile(scout_connection, ScoutFilter(team="t1", map="Ascent", players=["p2"]))

    assert profile["plant_rate"]["rounds"] == 1
    assert [row["bucket"] for row in profile["timing"]] == ["0–20s"]

    windowed = plant_profile(scout_connection, ScoutFilter(team="t1", map="Ascent", t_from=0, t_to=20))

    assert windowed["plant_rate"]["rounds"] == 1


def test_profile_returns_empty_payload_without_matching_rounds(scout_connection) -> None:
    profile = plant_profile(scout_connection, ScoutFilter(team="unknown"))

    assert profile["sites"] == []
    assert profile["bins"] == []
    assert profile["tendencies"] == []
    assert profile["plant_rate"]["rounds"] == 0
