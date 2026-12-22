from __future__ import annotations

import pytest

from valscout.analytics.utility import utility_heatmap
from valscout.api.schemas import ScoutFilter


def test_utility_heatmap_counts_round_occurrence_and_hex_bins(scout_connection) -> None:
    response = utility_heatmap(
        scout_connection,
        ScoutFilter(team="t1", map="Ascent", side="def", categories=["placeable"], t_from=0, t_to=20),
    )

    assert len(response["bins"]) == 1
    assert response["bins"][0]["map"] == "Ascent"
    assert response["bins"][0]["count"] == 2
    assert response["bins"][0]["rounds"] == 1
    cell = response["bins"][0]
    assert cell["radius"] == pytest.approx(0.035)
    assert len(cell["points"]) == 2
    for point in cell["points"]:
        assert point == pytest.approx((0.484186082, 0.200728558))
    tendency = response["tendencies"][0]
    assert tendency["callout"] == "A Main"
    assert tendency["evidence"]["rounds"] == 1
    assert tendency["evidence"]["total_rounds"] == 2
    assert tendency["evidence"]["pct"] == 50.0
    assert tendency["evidence"]["confidence"] == "low"
    assert response["evidence"]["rounds"] == 1


def test_utility_empty_filter_returns_zero_evidence_not_an_error(scout_connection) -> None:
    response = utility_heatmap(
        scout_connection,
        ScoutFilter(team="t1", map="Ascent", players=["missing-player"]),
    )

    assert response["bins"] == []
    assert response["tendencies"] == []
    assert response["evidence"]["rounds"] == 0
    assert response["evidence"]["total_rounds"] == 2
    assert response["evidence"]["pct"] == 0.0


def test_estimated_landing_is_explicitly_labelled(scout_connection) -> None:
    response = utility_heatmap(
        scout_connection,
        ScoutFilter(team="t1", map="Ascent", categories=["placeable"], estimate_landing=True),
    )

    assert response["tendencies"]
    assert all(item["estimated"] for item in response["tendencies"])
    assert all(0 <= item["u"] <= 1 and 0 <= item["v"] <= 1 for item in response["tendencies"])


def test_confidence_tiers_use_total_sample_size() -> None:
    from valscout.analytics.evidence import confidence_for

    assert confidence_for(9) == "low"
    assert confidence_for(10) == "medium"
    assert confidence_for(24) == "medium"
    assert confidence_for(25) == "high"

def test_abilities_are_grouped_by_hex_not_callout(scout_connection) -> None:
    scout_connection.execute("""
        UPDATE ability_casts SET x = 5321.6206, y = -4710.1274 WHERE event_id = 'c3'
    """)
    result = utility_heatmap(scout_connection, ScoutFilter(team="t1", map="Ascent"))
    assert len(result["bins"]) == 1
    cell = result["bins"][0]
    assert cell["count"] == 3
    assert cell["rounds"] == 2
    assert cell["abilities"] == [
        {"ability": "trapwire", "agent": "Cypher", "casts": 2},
        {"ability": "dark-cover", "agent": "Omen", "casts": 1},
    ]
