from fastapi.testclient import TestClient

from valscout.api.app import app
from valscout.api.dependencies import get_db


def test_operator_profile_counts_observed_rounds(scout_connection) -> None:
    scout_connection.execute("""
        CREATE OR REPLACE TABLE weapon_holdings AS SELECT
            'kill-operator' AS event_id, series_id, game_id, round_no, team_id,
            'p1' AS player_id, 'Player One' AS player_name, 'Jett' AS agent,
            'operator' AS weapon, 'kill' AS acquired_via, 20.0 AS setup_t_s,
            100.0 AS setup_x, 200.0 AS setup_y, 'A Main' AS callout
        FROM rounds WHERE team_id = 't1' AND map = 'Ascent' LIMIT 1
    """)
    app.dependency_overrides[get_db] = lambda: scout_connection
    try:
        with TestClient(app) as client:
            response = client.post("/api/operator/profile", json={"team": "t1", "map": "Ascent"})
            assert response.status_code == 200
            profile = response.json()
            assert profile["observed_possession"]["rounds"] == 1
            assert profile["recorded_purchases"]["rounds"] == 0
            assert profile["kill_timings"]["20–40s"]["rounds"] == 1
            assert profile["holders"][0]["share_pct"] == 100
            assert profile["positions"][0]["source"] == "kill"
    finally:
        app.dependency_overrides.pop(get_db)
