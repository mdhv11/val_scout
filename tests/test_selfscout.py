from __future__ import annotations

from collections import Counter

from fastapi.testclient import TestClient

from valscout.analytics.selfscout import predictability, predictability_scores, selfscout_report
from valscout.api.app import app
from valscout.api.dependencies import get_db
from valscout.api.schemas import ScoutFilter


def test_predictability_rewards_concentrated_locations() -> None:
    assert predictability(Counter()) == 0.0
    assert predictability(Counter({"A Main": 8})) == 1.0
    assert predictability(Counter({"A Main": 5, "B Main": 5})) == 0.0
    assert 0.0 < predictability(Counter({"A Main": 9, "B Main": 1})) < 1.0


def test_scores_describe_the_favourite_callout(scout_connection) -> None:
    scores = predictability_scores(scout_connection, ScoutFilter(team="t1", map="Ascent"), min_casts=1)

    trapwire = next(row for row in scores if row["ability"] == "trapwire")
    assert trapwire["top_callout"] == "A Main"
    assert trapwire["top_callout_pct"] == 100.0
    assert trapwire["score"] == 1.0
    assert trapwire["casts"] == 2
    assert trapwire["rounds"] == 1
    assert trapwire["confidence"] == "low"
    assert "A Main" in trapwire["text"]


def test_thin_samples_are_left_out_of_the_scores(scout_connection) -> None:
    assert predictability_scores(scout_connection, ScoutFilter(team="t1")) == []


def test_report_combines_views_with_predictability(scout_connection) -> None:
    report = selfscout_report(scout_connection, ScoutFilter(team="t1"))

    assert set(report) == {"utility", "operator", "predictability", "suggestions"}
    assert all(0.0 <= row["score"] <= 1.0 for row in report["predictability"])


def test_selfscout_endpoint_returns_our_tendencies(scout_connection) -> None:
    app.dependency_overrides[get_db] = lambda: scout_connection
    try:
        with TestClient(app) as client:
            response = client.post("/api/selfscout", json={"team": "t1"})
    finally:
        app.dependency_overrides.pop(get_db)

    assert response.status_code == 200
    payload = response.json()
    assert payload["utility"]["evidence"]["total_rounds"] == 3
    assert isinstance(payload["predictability"], list)
