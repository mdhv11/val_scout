from __future__ import annotations

from fastapi.testclient import TestClient

from valscout.api.app import app
from valscout.api.dependencies import get_db


def test_utility_and_metadata_api_contract(scout_connection) -> None:
    app.dependency_overrides[get_db] = lambda: scout_connection
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/utility/heatmap",
                json={"team": "t1", "map": "Ascent", "side": "def", "categories": ["placeable"], "t_from": 0, "t_to": 20},
            )
            assert response.status_code == 200
            payload = response.json()
            assert payload["bins"][0]["count"] == 2
            assert payload["bins"][0]["abilities"] == [{"ability": "trapwire", "agent": "Cypher", "casts": 2}]
            assert len(payload["bins"][0]["points"]) == 2
            assert payload["bins"][0]["radius"] == 0.035
            assert payload["tendencies"][0]["casts"] == 2
            assert payload["tendencies"][0]["median_time_s"] == 6.5
            assert payload["tendencies"][0]["evidence"]["pct"] == 50.0
            assert payload["evidence"]["total_rounds"] == 2

            options = client.get("/api/meta/options", params={"team": "t1", "map": "Ascent"})
            assert options.status_code == 200
            assert options.json()["maps"] == ["Ascent", "Bind"]
            assert options.json()["players"] == [{"id": "p1", "name": "Player One"}]
            assert "Cypher" in options.json()["agents"]

            no_data = client.post("/api/utility/heatmap", json={"team": "unknown-team", "map": "Ascent"})
            assert no_data.status_code == 200
            assert no_data.json()["bins"] == []
            assert no_data.json()["evidence"]["total_rounds"] == 0
    finally:
        app.dependency_overrides.clear()


def test_plant_api_contract(scout_connection) -> None:
    app.dependency_overrides[get_db] = lambda: scout_connection
    try:
        with TestClient(app) as client:
            response = client.post("/api/plants/profile", json={"team": "t1", "map": "Ascent"})
            assert response.status_code == 200
            payload = response.json()
            assert payload["plant_rate"]["rounds"] == 2
            assert payload["sites"][0]["site"] == "A"
            assert payload["bins"][0]["count"] == 2
            assert payload["tendencies"][0]["callout"] == "A Main"

            no_data = client.post("/api/plants/profile", json={"team": "unknown-team"})
            assert no_data.status_code == 200
            assert no_data.json()["sites"] == []
    finally:
        app.dependency_overrides.clear()


def test_filter_rejects_reversed_time_range() -> None:
    response = TestClient(app).post(
        "/api/utility/heatmap",
        json={"team": "t1", "t_from": 20, "t_to": 10},
    )

    assert response.status_code == 422